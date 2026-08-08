from __future__ import annotations

from dataclasses import dataclass
import html
import json
import re
from typing import Any
from urllib.error import URLError
from urllib.request import Request, urlopen

from ..config.config import get_settings


@dataclass(slots=True)
class SearchResult:
	title: str
	url: str
	snippet: str


def _clean_text(value: str) -> str:
	return re.sub(r"\s+", " ", html.unescape(value)).strip()


def _request_json(
	url: str,
	payload: dict[str, Any],
	headers: dict[str, str],
	timeout: int = 30,
) -> dict[str, Any]:
	data = json.dumps(payload).encode("utf-8")
	request = Request(url, data=data, headers=headers, method="POST")
	with urlopen(request, timeout=timeout) as response:
		return json.loads(response.read().decode("utf-8", errors="ignore"))


def search_web(query: str, max_results: int | None = 5) -> list[SearchResult]:
	settings = get_settings()
	api_key = settings.TAVILY_API_KEY
	if not api_key:
		raise RuntimeError("Missing TAVILY_API_KEY in environment or .env file")

	result_limit = settings.TAVILY_MAX_RESULTS if max_results is None else max_results
	try:
		data = _request_json(
			"https://api.tavily.com/search",
			{
				"api_key": api_key,
				"query": query,
				"max_results": result_limit,
				"include_answer": settings.TAVILY_INCLUDE_ANSWER,
				"include_raw_content": settings.TAVILY_INCLUDE_RAW_CONTENT,
			},
			headers={"Content-Type": "application/json"},
		)
	except (URLError, ValueError, json.JSONDecodeError, RuntimeError):
		return []

	return [
		SearchResult(
			title=_clean_text(str(item.get("title", ""))),
			url=_clean_text(str(item.get("url", ""))),
			snippet=_clean_text(str(item.get("content", item.get("snippet", "")))),
		)
		for item in data.get("results", [])[:result_limit]
	]
