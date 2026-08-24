from __future__ import annotations

import json
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import UUID

from langchain_core.callbacks import BaseCallbackHandler
from langchain_core.messages import BaseMessage, message_to_dict
from langchain_core.outputs import LLMResult


class JsonlLlmTraceHandler(BaseCallbackHandler):
	"""Write each chat-model request and response to a local JSONL file."""

	def __init__(self, path: Path):
		self.path = path
		self.path.parent.mkdir(parents=True, exist_ok=True)
		self._lock = threading.Lock()

	def _write(self, payload: dict[str, Any]) -> None:
		payload["timestamp"] = datetime.now(timezone.utc).isoformat()
		line = json.dumps(payload, ensure_ascii=False, default=str)
		with self._lock:
			with self.path.open("a", encoding="utf-8") as trace_file:
				trace_file.write(line + "\n")

	def on_chat_model_start(
		self,
		serialized: dict[str, Any],
		messages: list[list[BaseMessage]],
		*,
		run_id: UUID,
		parent_run_id: UUID | None = None,
		**kwargs: Any,
	) -> None:
		self._write(
			{
				"event": "llm_start",
				"run_id": str(run_id),
				"parent_run_id": str(parent_run_id) if parent_run_id else None,
				"model": serialized,
				"messages": [
					[message_to_dict(message) for message in batch]
					for batch in messages
				],
			}
		)

	def on_llm_end(
		self,
		response: LLMResult,
		*,
		run_id: UUID,
		parent_run_id: UUID | None = None,
		**kwargs: Any,
	) -> None:
		self._write(
			{
				"event": "llm_end",
				"run_id": str(run_id),
				"parent_run_id": str(parent_run_id) if parent_run_id else None,
				"response": response.model_dump(mode="json"),
			}
		)

	def on_llm_error(
		self,
		error: BaseException,
		*,
		run_id: UUID,
		parent_run_id: UUID | None = None,
		**kwargs: Any,
	) -> None:
		self._write(
			{
				"event": "llm_error",
				"run_id": str(run_id),
				"parent_run_id": str(parent_run_id) if parent_run_id else None,
				"error_type": type(error).__name__,
				"error": str(error),
			}
		)
