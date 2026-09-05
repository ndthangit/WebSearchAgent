from __future__ import annotations

from typing import Any

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_openai import ChatOpenAI
from langchain_openrouter import ChatOpenRouter


def create_chat_model(settings: Any) -> BaseChatModel:
	"""Create the chat model selected by the application settings."""
	if settings.LLM_PROVIDER == "openai_compatible":
		return _create_openai_compatible_model(settings)
	return _create_openrouter_model(settings)


def _create_openai_compatible_model(settings: Any) -> ChatOpenAI:
	base_url = settings.OPENAI_COMPATIBLE_BASE_URL.strip()
	model = settings.OPENAI_COMPATIBLE_MODEL.strip()
	if not base_url or not model:
		raise RuntimeError(
			"OPENAI_COMPATIBLE_BASE_URL and OPENAI_COMPATIBLE_MODEL are required "
			"when LLM_PROVIDER=openai_compatible"
		)
	return ChatOpenAI(
		model=model,
		base_url=base_url,
		api_key=settings.OPENAI_COMPATIBLE_API_KEY.strip() or "not-needed",
		temperature=settings.OPENAI_COMPATIBLE_TEMPERATURE,
	)


def _create_openrouter_model(settings: Any) -> ChatOpenRouter:
	if not settings.OPENROUTER_API_KEY.strip():
		raise RuntimeError("Missing required configuration: OPENROUTER_API_KEY")
	return ChatOpenRouter(
		model=settings.OPENROUTER_MODEL,
		api_key=settings.OPENROUTER_API_KEY,
		base_url=settings.OPENROUTER_BASE_URL,
		temperature=settings.OPENROUTER_TEMPERATURE,
		app_url=settings.OPENROUTER_HTTP_REFERER,
		app_title=settings.OPENROUTER_APP_NAME,
	)
