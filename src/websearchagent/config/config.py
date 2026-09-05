from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from platformdirs import user_data_path
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


def repo_root() -> Path:
	return Path(__file__).resolve().parents[3]


def app_data_dir() -> Path:
	return user_data_path("websearchagent", "ndthangit")


class Settings(BaseSettings):
	model_config = SettingsConfigDict(
		env_file=repo_root() / ".env",
		env_file_encoding="utf-8",
		extra="ignore",
	)

	TAVILY_API_KEY: str = ""
	LLM_PROVIDER: Literal["openrouter", "openai_compatible"] = "openrouter"
	OPENROUTER_API_KEY: str = ""
	OPENROUTER_MODEL: str = "openai/gpt-4o-mini"
	OPENROUTER_BASE_URL: str = "https://openrouter.ai/api/v1"
	OPENROUTER_HTTP_REFERER: str = "http://localhost"
	OPENROUTER_APP_NAME: str = "WebSearchAgent"
	OPENROUTER_TEMPERATURE: float = Field(default=0.2, ge=0.0, le=2.0)
	OPENAI_COMPATIBLE_BASE_URL: str = "http://localhost:8000/v1"
	OPENAI_COMPATIBLE_API_KEY: str = ""
	OPENAI_COMPATIBLE_MODEL: str = "local-model"
	OPENAI_COMPATIBLE_TEMPERATURE: float = Field(default=0.2, ge=0.0, le=2.0)
	CONTEXT_HUB_AGENT: str = ""
	TAVILY_MAX_RESULTS: int = Field(default=5, ge=1, le=10)
	TAVILY_INCLUDE_ANSWER: bool = Field(default=False)
	TAVILY_INCLUDE_RAW_CONTENT: bool = Field(default=False)
	DATABASE_PATH: Path = Field(default_factory=lambda: app_data_dir() / "websearchagent.sqlite3")
	AGENT_WORKSPACE_PATH: Path = Field(default_factory=lambda: app_data_dir() / "agent-workspace")
	LLM_TRACE_PATH: str = ""


@lru_cache(maxsize=1)
def get_settings() -> Settings:
	return Settings()
