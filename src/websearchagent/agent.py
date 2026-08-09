from __future__ import annotations

import json
import sqlite3
import threading
import base64
import os
import sys
from dataclasses import asdict
from typing import Any

from deepagents import create_deep_agent
from deepagents.backends import LocalShellBackend
from langchain.messages import AIMessage, HumanMessage, ToolMessage
from langchain_openrouter import ChatOpenRouter
from langgraph.checkpoint.sqlite import SqliteSaver

from .config.config import get_settings
from .tools import SearchResult, TavilySearch, WebSearchTool


SYSTEM_PROMPT = """Bạn là trợ lý nghiên cứu web chuyên sâu.
Luôn dùng công cụ tavily_search khi câu hỏi cần thông tin từ web hoặc thông tin mới.
Bạn có một workspace coding vật lý và các công cụ đọc, ghi, sửa, tìm file và chạy shell.
Khi làm tác vụ lập trình, hãy kiểm tra file hiện có, thực hiện thay đổi trong workspace và chạy kiểm thử phù hợp.
File người dùng tải lên nằm dưới /sessions/<session_id>/uploads/.
Tổng hợp chính xác, nêu rõ giới hạn nguồn và trích dẫn bằng URL hoặc số thứ tự nguồn.
Trả lời bằng ngôn ngữ của người dùng."""


class DeepWebAgent:
	def __init__(self, search_tool: WebSearchTool | None = None):
		settings = get_settings()
		settings.DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)
		settings.AGENT_WORKSPACE_PATH.mkdir(parents=True, exist_ok=True)
		self.search_tool = search_tool or TavilySearch()
		self.workspace_path = settings.AGENT_WORKSPACE_PATH.resolve()
		self.backend = LocalShellBackend(
			root_dir=self.workspace_path,
			virtual_mode=True,
			timeout=120,
			max_output_bytes=100_000,
			env={"PATH": f"{os.path.dirname(sys.executable)}{os.pathsep}{os.environ.get('PATH', '')}"},
			inherit_env=True,
		)
		self._session_locks: dict[str, threading.Lock] = {}
		self._session_locks_guard = threading.Lock()
		self.connection = sqlite3.connect(settings.DATABASE_PATH, check_same_thread=False)
		self.checkpointer = SqliteSaver(self.connection)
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
			system_prompt=SYSTEM_PROMPT,
			backend=self.backend,
			checkpointer=self.checkpointer,
		)

	def ask(self, query: str, session_id: str) -> dict[str, Any]:
		with self._get_session_lock(session_id):
			state = self.graph.invoke(
				{"messages": [{"role": "user", "content": query}]},
				config={"configurable": {"thread_id": session_id}},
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


DEEP_AGENT = DeepWebAgent()


def ask_agent(query: str, session_id: str) -> dict[str, Any]:
	return DEEP_AGENT.ask(query, session_id)


def clear_agent_session(session_id: str) -> None:
	DEEP_AGENT.clear_thread(session_id)


def upload_agent_file(session_id: str, path: str, content: str, encoding: str) -> None:
	DEEP_AGENT.add_file(session_id, path, content, encoding)
