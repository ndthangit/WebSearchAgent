from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass(slots=True)
class SearchResult:
	title: str
	url: str
	snippet: str


class WebSearchTool(ABC):
	@abstractmethod
	def search(self, query: str, max_results: int | None = None) -> list[SearchResult]:
		"""Search the web and return normalized results."""

