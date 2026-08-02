from __future__ import annotations

from dataclasses import dataclass
import json
from typing import Any, TypedDict
from urllib.error import URLError
from urllib.request import Request, urlopen
import html
import re

from langgraph.graph import END, START, StateGraph

from .config.config import get_settings


@dataclass(slots=True)
class SearchResult:
	title: str
	url: str
	snippet: str


class AgentState(TypedDict, total=False):
	query: str
	results: list[SearchResult]
	answer: str
	context: str
	error: str


def _clean_text(value: str) -> str:
	return re.sub(r"\s+", " ", html.unescape(value)).strip()


def _request_json(url: str, payload: dict[str, Any], headers: dict[str, str], timeout: int = 30) -> dict[str, Any]:
	data = json.dumps(payload).encode("utf-8")
	request = Request(url, data=data, headers=headers, method="POST")
	with urlopen(request, timeout=timeout) as response:
		return json.loads(response.read().decode("utf-8", errors="ignore"))


def search_web(query: str, max_results: int = 5) -> list[SearchResult]:
	settings = get_settings()
	api_key = settings.TAVILY_API_KEY
	if not api_key:
		raise RuntimeError("Missing TAVILY_API_KEY in environment or .env file")

	try:
		payload = {
			"api_key": api_key,
			"query": query,
			"max_results": settings.TAVILY_MAX_RESULTS if max_results is None else max_results,
			"include_answer": settings.TAVILY_INCLUDE_ANSWER,
			"include_raw_content": settings.TAVILY_INCLUDE_RAW_CONTENT,
		}
		data = _request_json(
			"https://api.tavily.com/search",
			payload,
			headers={"Content-Type": "application/json"},
		)
	except (URLError, ValueError, json.JSONDecodeError, RuntimeError):
		return []

	results: list[SearchResult] = []
	for item in data.get("results", [])[:max_results]:
		results.append(
			SearchResult(
				title=_clean_text(str(item.get("title", ""))),
				url=_clean_text(str(item.get("url", ""))),
				snippet=_clean_text(str(item.get("content", item.get("snippet", "")))),
			)
		)
	return results


def _format_answer(query: str, results: list[SearchResult]) -> str:
	if not query:
		return "Bạn hãy nhập một truy vấn để bắt đầu."

	if not results:
		return (
			f"Tôi chưa lấy được kết quả web cho: {query}\n"
			"Hãy thử viết lại truy vấn ngắn hơn hoặc kiểm tra kết nối mạng."
		)

	lines = [f"Kết quả cho: {query}", ""]
	for index, result in enumerate(results, start=1):
		lines.append(f"{index}. {result.title}")
		if result.snippet:
			lines.append(f"   {result.snippet}")
		lines.append(f"   {result.url}")
		lines.append("")
	return "\n".join(lines).rstrip()


def _build_context(results: list[SearchResult]) -> str:
	if not results:
		return "No web results available."

	lines = []
	for index, result in enumerate(results, start=1):
		lines.append(f"[{index}] {result.title}")
		if result.snippet:
			lines.append(f"Snippet: {result.snippet}")
		lines.append(f"URL: {result.url}")
		lines.append("")
	return "\n".join(lines).rstrip()


def answer_with_openrouter(query: str, results: list[SearchResult]) -> str:
	settings = get_settings()
	api_key = settings.OPENROUTER_API_KEY
	if not api_key:
		raise RuntimeError("Missing OPENROUTER_API_KEY in environment or .env file")

	model = settings.OPENROUTER_MODEL
	base_url = settings.OPENROUTER_BASE_URL
	context = _build_context(results)

	prompt = (
		"Bạn là trợ lý tìm kiếm web. Hãy trả lời ngắn gọn, chính xác, và ưu tiên thông tin từ nguồn bên dưới. "
		"Nếu nguồn không đủ, nói rõ giới hạn. Trích dẫn nguồn bằng số thứ tự trong ngoặc vuông khi phù hợp.\n\n"
		f"Câu hỏi: {query}\n\n"
		f"Nguồn web:\n{context}"
	)

	payload = {
		"model": model,
		"messages": [
			{"role": "system", "content": "Bạn là một trợ lý nghiên cứu web."},
			{"role": "user", "content": prompt},
		],
		"temperature": 0.2,
	}

	data = _request_json(
		base_url,
		payload,
		headers={
			"Authorization": f"Bearer {api_key}",
			"Content-Type": "application/json",
			"HTTP-Referer": settings.OPENROUTER_HTTP_REFERER,
			"X-Title": settings.OPENROUTER_APP_NAME,
		},
	)

	choices = data.get("choices", [])
	if not choices:
		raise RuntimeError("OpenRouter returned no choices")

	message = choices[0].get("message", {})
	content = str(message.get("content", "")).strip()
	if not content:
		raise RuntimeError("OpenRouter returned an empty message")
	return content


def build_graph():
	graph = StateGraph(AgentState)

	def analyze_query(state: AgentState) -> AgentState:
		return {"query": state.get("query", "").strip()}

	def run_search(state: AgentState) -> AgentState:
		query = state.get("query", "")
		if not query:
			return {"results": []}
		try:
			results = search_web(query, max_results=get_settings().TAVILY_MAX_RESULTS)
			return {"results": results, "context": _build_context(results)}
		except Exception as exc:
			return {"results": [], "context": "No web results available.", "error": str(exc)}

	def compose_answer(state: AgentState) -> AgentState:
		query = state.get("query", "")
		results = state.get("results", [])
		if not query:
			return {"answer": _format_answer(query, results)}
		try:
			return {"answer": answer_with_openrouter(query, results)}
		except Exception as exc:
			fallback = _format_answer(query, results)
			return {
				"answer": f"{fallback}\n\n[OpenRouter fallback] {exc}",
			}

	graph.add_node("analyze_query", analyze_query)
	graph.add_node("run_search", run_search)
	graph.add_node("compose_answer", compose_answer)

	graph.add_edge(START, "analyze_query")
	graph.add_edge("analyze_query", "run_search")
	graph.add_edge("run_search", "compose_answer")
	graph.add_edge("compose_answer", END)

	return graph.compile()


AGENT_GRAPH = build_graph()


def ask_agent(query: str) -> dict[str, Any]:
	return AGENT_GRAPH.invoke({"query": query})
