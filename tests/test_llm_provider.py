from types import SimpleNamespace
from unittest.mock import patch

import pytest

from websearchagent.llm import create_chat_model


def test_create_openai_compatible_model_without_api_key() -> None:
	settings = SimpleNamespace(
		LLM_PROVIDER="openai_compatible",
		OPENAI_COMPATIBLE_BASE_URL="http://localhost:8000/v1",
		OPENAI_COMPATIBLE_API_KEY="",
		OPENAI_COMPATIBLE_MODEL="qwen3",
		OPENAI_COMPATIBLE_TEMPERATURE=0.1,
	)

	with patch("websearchagent.llm.provider.ChatOpenAI") as model_class:
		model = create_chat_model(settings)

	assert model is model_class.return_value
	model_class.assert_called_once_with(
		model="qwen3",
		base_url="http://localhost:8000/v1",
		api_key="not-needed",
		temperature=0.1,
	)


def test_create_openrouter_model_uses_configured_base_url() -> None:
	settings = SimpleNamespace(
		LLM_PROVIDER="openrouter",
		OPENROUTER_MODEL="openai/gpt-4o-mini",
		OPENROUTER_API_KEY="secret",
		OPENROUTER_BASE_URL="https://openrouter.ai/api/v1",
		OPENROUTER_TEMPERATURE=0.2,
		OPENROUTER_HTTP_REFERER="http://localhost",
		OPENROUTER_APP_NAME="WebSearchAgent",
	)

	with patch("websearchagent.llm.provider.ChatOpenRouter") as model_class:
		create_chat_model(settings)

	assert model_class.call_args.kwargs["base_url"] == "https://openrouter.ai/api/v1"


def test_openrouter_requires_api_key() -> None:
	settings = SimpleNamespace(LLM_PROVIDER="openrouter", OPENROUTER_API_KEY="")

	with pytest.raises(RuntimeError, match="OPENROUTER_API_KEY"):
		create_chat_model(settings)
