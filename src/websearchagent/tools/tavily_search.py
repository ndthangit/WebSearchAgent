from __future__ import annotations

import html
import json
import re
from typing import Any
from urllib.error import URLError
from urllib.request import Request, urlopen

from ..config.config import get_settings
from .base import SearchResult, WebSearchTool


class TavilySearch(WebSearchTool):
	endpoint = "https://api.tavily.com/search"

	def search(self, query: str, max_results: int | None = None) -> list[SearchResult]:
		settings = get_settings()
		if not settings.TAVILY_API_KEY:
			raise RuntimeError("Missing TAVILY_API_KEY in environment or .env file")

		result_limit = settings.TAVILY_MAX_RESULTS if max_results is None else max_results
		try:
			data = self._request_json(
				{
					"api_key": settings.TAVILY_API_KEY,
					"query": query,
					"max_results": result_limit,
					"include_answer": settings.TAVILY_INCLUDE_ANSWER,
					"include_raw_content": settings.TAVILY_INCLUDE_RAW_CONTENT,
				}
			)
		except (URLError, ValueError, json.JSONDecodeError, RuntimeError):
			return []

		return [
			SearchResult(
				title=self._clean_text(str(item.get("title", ""))),
				url=self._clean_text(str(item.get("url", ""))),
				snippet=self._clean_text(str(item.get("content", item.get("snippet", "")))),
			)
			for item in data.get("results", [])[:result_limit]
		]

	@staticmethod
	def _clean_text(value: str) -> str:
		return re.sub(r"\s+", " ", html.unescape(value)).strip()

	def _request_json(self, payload: dict[str, Any], timeout: int = 30) -> dict[str, Any]:
		request = Request(
			self.endpoint,
			data=json.dumps(payload).encode("utf-8"),
			headers={"Content-Type": "application/json"},
			method="POST",
		)
		with urlopen(request, timeout=timeout) as response:
			return json.loads(response.read().decode("utf-8", errors="ignore"))

