from __future__ import annotations

import atexit
import base64
import json
import os
import sqlite3
import sys
import threading
from dataclasses import asdict
from functools import lru_cache
from pathlib import Path
from typing import Any

from deepagents import create_deep_agent
from deepagents.backends import CompositeBackend, ContextHubBackend, LocalShellBackend
from langchain.messages import AIMessage, HumanMessage, ToolMessage
from langchain_openrouter import ChatOpenRouter
from langgraph.checkpoint.sqlite import SqliteSaver

from .backend import WorkspaceShellBackend
from .config.config import get_settings
from .llm_trace import JsonlLlmTraceHandler
from .prompt import DEEP_AGENT_SYSTEM_PROMPT
from .tools import SearchResult, TavilySearch, WebSearchTool

CONTEXT_HUB_MOUNT = "/.myagent/"
CONTEXT_HUB_MEMORY = f"{CONTEXT_HUB_MOUNT}AGENTS.md"
CONTEXT_HUB_SKILLS = f"{CONTEXT_HUB_MOUNT}skills/"
LOCAL_AGENT_MEMORY = "/AGENTS.md"


def _create_backend(settings: Any) -> LocalShellBackend | CompositeBackend:
	"""Create the workspace backend and optionally mount Context Hub config."""
	workspace_path = settings.AGENT_WORKSPACE_PATH.resolve()
	context_hub_agent = settings.CONTEXT_HUB_AGENT.strip()
	local_backend = WorkspaceShellBackend(
		root_dir=workspace_path,
		virtual_mode=True,
		timeout=120,
		max_output_bytes=100_000,
		env={"PATH": f"{os.path.dirname(sys.executable)}{os.pathsep}{os.environ.get('PATH', '')}"},
		inherit_env=True,
	)
	if not context_hub_agent:
		return local_backend
	return CompositeBackend(
		default=local_backend,
		routes={CONTEXT_HUB_MOUNT: ContextHubBackend(context_hub_agent)},
	)


def _context_hub_sources(settings: Any) -> tuple[list[str] | None, list[str] | None]:
	"""Return startup context sources exposed by the mounted Context Hub repo."""
	if not settings.CONTEXT_HUB_AGENT.strip():
		return [LOCAL_AGENT_MEMORY], None
	return [LOCAL_AGENT_MEMORY, CONTEXT_HUB_MEMORY], [CONTEXT_HUB_SKILLS]


class DeepWebAgent:
	def __init__(self, search_tool: WebSearchTool | None = None):
		settings = get_settings()
		missing_keys = [
			name
			for name, value in (
				("OPENROUTER_API_KEY", settings.OPENROUTER_API_KEY),
				("TAVILY_API_KEY", settings.TAVILY_API_KEY),
			)
			if not value
		]
		if missing_keys:
			raise RuntimeError(
				"Missing required configuration: " + ", ".join(missing_keys)
			)
		settings.DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)
		settings.AGENT_WORKSPACE_PATH.mkdir(parents=True, exist_ok=True)
		self.search_tool = search_tool or TavilySearch()
		self.workspace_path = settings.AGENT_WORKSPACE_PATH.resolve()
		self.backend = _create_backend(settings)
		self._session_locks: dict[str, threading.Lock] = {}
		self._session_locks_guard = threading.Lock()
		self.connection = sqlite3.connect(settings.DATABASE_PATH, check_same_thread=False)
		self.checkpointer = SqliteSaver(self.connection)
		self.trace_handler = (
			JsonlLlmTraceHandler(Path(settings.LLM_TRACE_PATH).expanduser().resolve())
			if settings.LLM_TRACE_PATH.strip()
			else None
		)
		self._closed = False
		memory, skills = _context_hub_sources(settings)
		model = ChatOpenRouter(
			model=settings.OPENROUTER_MODEL,
			api_key=settings.OPENROUTER_API_KEY,
			temperature=settings.OPENROUTER_TEMPERATURE,
			app_url=settings.OPENROUTER_HTTP_REFERER,
			app_title=settings.OPENROUTER_APP_NAME,
		)

		def tavily_search(query: str, max_results: int = 5) -> str:
			"""Search the live web with Tavily and return normalized sources as JSON."""
			results = self.search_tool.search(query, max_results=max_results)
			return json.dumps([asdict(result) for result in results], ensure_ascii=False)

		self.graph = create_deep_agent(
			model=model,
			tools=[tavily_search],
			system_prompt=DEEP_AGENT_SYSTEM_PROMPT,
			memory=memory,
			skills=skills,
			backend=self.backend,
			checkpointer=self.checkpointer,
		)

	def ask(self, query: str, session_id: str) -> dict[str, Any]:
		with self._get_session_lock(session_id):
			config: dict[str, Any] = {"configurable": {"thread_id": session_id}}
			if self.trace_handler:
				config["callbacks"] = [self.trace_handler]
			state = self.graph.invoke(
				{"messages": [{"role": "user", "content": query}]},
				config=config,
			)
		messages = state.get("messages", [])
		turn_messages = self._current_turn(messages)
		answer = self._last_answer(turn_messages)
		return {"answer": answer, "results": self._sources(turn_messages)}

	def clear_thread(self, session_id: str) -> None:
		with self._get_session_lock(session_id):
			self.checkpointer.delete_thread(session_id)

	def add_file(self, session_id: str, path: str, content: str, encoding: str) -> None:
		with self._get_session_lock(session_id):
			target = (self.workspace_path / path.lstrip("/")).resolve()
			try:
				target.relative_to(self.workspace_path)
			except ValueError:
				raise ValueError("File path is outside the agent workspace") from None
			target.parent.mkdir(parents=True, exist_ok=True)
			if encoding == "base64":
				target.write_bytes(base64.b64decode(content))
			else:
				target.write_text(content, encoding="utf-8")

	def close(self) -> None:
		if not self._closed:
			self.connection.close()
			self._closed = True

	def _get_session_lock(self, session_id: str) -> threading.Lock:
		with self._session_locks_guard:
			return self._session_locks.setdefault(session_id, threading.Lock())

	@staticmethod
	def _current_turn(messages: list[Any]) -> list[Any]:
		for index in range(len(messages) - 1, -1, -1):
			if isinstance(messages[index], HumanMessage):
				return messages[index:]
		return messages

	@staticmethod
	def _last_answer(messages: list[Any]) -> str:
		for message in reversed(messages):
			if isinstance(message, AIMessage) and message.content:
				if isinstance(message.content, str):
					return message.content.strip()
				return "\n".join(
					str(block.get("text", "")) if isinstance(block, dict) else str(block)
					for block in message.content
				).strip()
		raise RuntimeError("Deep Agent returned no answer")

	@staticmethod
	def _sources(messages: list[Any]) -> list[SearchResult]:
		sources: list[SearchResult] = []
		seen: set[str] = set()
		for message in messages:
			if not isinstance(message, ToolMessage) or message.name != "tavily_search":
				continue
			try:
				items = json.loads(str(message.content))
			except (TypeError, ValueError, json.JSONDecodeError):
				continue
			for item in items if isinstance(items, list) else []:
				url = str(item.get("url", ""))
				if not url or url in seen:
					continue
				seen.add(url)
				sources.append(SearchResult(str(item.get("title", "")), url, str(item.get("snippet", ""))))
		return sources


@lru_cache(maxsize=1)
def get_agent() -> DeepWebAgent:
	return DeepWebAgent()


def close_agent() -> None:
	if get_agent.cache_info().currsize:
		get_agent().close()
		get_agent.cache_clear()


def ask_agent(query: str, session_id: str) -> dict[str, Any]:
	return get_agent().ask(query, session_id)


def clear_agent_session(session_id: str) -> None:
	get_agent().clear_thread(session_id)


def upload_agent_file(session_id: str, path: str, content: str, encoding: str) -> None:
	get_agent().add_file(session_id, path, content, encoding)


atexit.register(close_agent)
