from __future__ import annotations

import json
import sqlite3
from dataclasses import asdict
from typing import Any

from deepagents import create_deep_agent
from langchain.messages import AIMessage, HumanMessage, ToolMessage
from langchain_openrouter import ChatOpenRouter
from langgraph.checkpoint.sqlite import SqliteSaver

from .config.config import get_settings
from .tools import SearchResult, TavilySearch, WebSearchTool


SYSTEM_PROMPT = """Bạn là trợ lý nghiên cứu web chuyên sâu.
Luôn dùng công cụ tavily_search khi câu hỏi cần thông tin từ web hoặc thông tin mới.
Tổng hợp chính xác, nêu rõ giới hạn nguồn và trích dẫn bằng URL hoặc số thứ tự nguồn.
Trả lời bằng ngôn ngữ của người dùng."""


class DeepWebAgent:
	def __init__(self, search_tool: WebSearchTool | None = None):
		settings = get_settings()
		settings.DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)
		self.search_tool = search_tool or TavilySearch()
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
			checkpointer=self.checkpointer,
		)

	def ask(self, query: str, session_id: str) -> dict[str, Any]:
		state = self.graph.invoke(
			{"messages": [{"role": "user", "content": query}]},
			config={"configurable": {"thread_id": session_id}},
		)
		messages = state.get("messages", [])
		turn_messages = self._current_turn(messages)
		answer = self._last_answer(turn_messages)
		return {"answer": answer, "results": self._sources(turn_messages)}

	def clear_thread(self, session_id: str) -> None:
		self.checkpointer.delete_thread(session_id)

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
