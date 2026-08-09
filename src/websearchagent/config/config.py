from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


load_dotenv()


def repo_root() -> Path:
	return Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
	model_config = SettingsConfigDict(
		env_file=repo_root() / ".env",
		env_file_encoding="utf-8",
		extra="ignore",
	)

	TAVILY_API_KEY: str = Field(default_factory=lambda: os.getenv("TAVILY_API_KEY", ""))
	OPENROUTER_API_KEY: str = Field(default_factory=lambda: os.getenv("OPENROUTER_API_KEY", ""))
	OPENROUTER_MODEL: str = Field(default_factory=lambda: os.getenv("OPENROUTER_MODEL", "openai/gpt-4o-mini"))
	OPENROUTER_BASE_URL: str = Field(
		default_factory=lambda: os.getenv(
			"OPENROUTER_BASE_URL",
			"https://openrouter.ai/api/v1/chat/completions",
		)
	)
	OPENROUTER_HTTP_REFERER: str = Field(default_factory=lambda: os.getenv("OPENROUTER_HTTP_REFERER", "http://localhost"))
	OPENROUTER_APP_NAME: str = Field(default_factory=lambda: os.getenv("OPENROUTER_APP_NAME", "WebSearchAgent"))
	OPENROUTER_TEMPERATURE: float = Field(default=0.2, ge=0.0, le=2.0)
	TAVILY_MAX_RESULTS: int = Field(default=5, ge=1, le=10)
	TAVILY_INCLUDE_ANSWER: bool = Field(default=False)
	TAVILY_INCLUDE_RAW_CONTENT: bool = Field(default=False)
	DATABASE_PATH: Path = Field(default_factory=lambda: repo_root() / "data" / "websearchagent.sqlite3")
	AGENT_WORKSPACE_PATH: Path = Field(default_factory=lambda: repo_root() / "data" / "agent-workspace")


@lru_cache(maxsize=1)
def get_settings() -> Settings:
	return Settings()
