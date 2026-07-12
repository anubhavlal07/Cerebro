"""Typed application configuration.

All configuration flows through a single :class:`Settings` instance built from the
environment (and an optional ``.env`` file). Import the module-level ``settings``
singleton everywhere; never call ``os.getenv`` directly.

Design goals:
* **Provider-agnostic.** The graph asks for a model *by role* (see :mod:`cerebro.models`).
  Which concrete provider answers is decided here, from whichever API keys are present.
* **Runs with zero keys.** When no provider/search key is configured the app degrades
  to a deterministic offline mock, so the whole research loop still runs for a demo.
"""

from __future__ import annotations

import sys
from enum import StrEnum
from functools import lru_cache
from typing import Literal

from pydantic import Field, ValidationError, computed_field
from pydantic_settings import BaseSettings, SettingsConfigDict

Provider = Literal["google", "anthropic", "mock"]
ProviderChoice = Literal["auto", "google", "anthropic", "mock"]
ModelRole = Literal["planner", "lead", "specialist", "synthesizer", "critic"]


class Environment(StrEnum):
    """Deployment environment."""

    LOCAL = "local"
    STAGING = "staging"
    PRODUCTION = "production"


class Settings(BaseSettings):
    """Cerebro backend settings, sourced from the environment / ``.env``."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        env_nested_delimiter="__",
        extra="ignore",
    )

    environment: Environment = Environment.LOCAL

    # --- Provider credentials (all optional; presence drives provider selection) ---
    google_api_key: str | None = Field(default=None, alias="GOOGLE_API_KEY")
    anthropic_api_key: str | None = Field(default=None, alias="ANTHROPIC_API_KEY")
    tavily_api_key: str | None = Field(default=None, alias="TAVILY_API_KEY")

    # --- Provider selection ---
    # PROVIDER=auto (default) picks a provider by which key is set; "mock" forces the
    # offline deterministic model even when keys are present; "google"/"anthropic" pin one.
    provider_override: ProviderChoice = Field(default="auto", alias="PROVIDER")
    # Order tried in "auto" mode.
    provider_priority: list[Provider] = Field(default=["google", "anthropic"])

    # --- Per-role model ids. A stronger tier for planning/criticism, a faster tier
    #     for the fan-out workers and drafting. Override any of them via env. ---
    google_model_strong: str = "gemini-2.5-pro"
    google_model_fast: str = "gemini-2.5-flash"
    anthropic_model_strong: str = "claude-sonnet-5"
    anthropic_model_fast: str = "claude-haiku-4-5-20251001"
    model_temperature: float = 0.0

    # --- Search tool ---
    search_max_results: int = 5
    academic_max_results: int = 4
    enable_academic_tool: bool = True

    # --- Checkpointer ---
    checkpointer: Literal["sqlite", "postgres", "memory"] = "sqlite"
    sqlite_path: str = "cerebro_checkpoints.sqlite"
    postgres_dsn: str | None = Field(default=None, alias="POSTGRES_DSN")

    # --- Graph behaviour ---
    max_revisions: int = 2  # critic loop bound (no infinite revision cycles)

    # --- API ---
    cors_origins: list[str] = Field(default=["http://localhost:3000", "http://127.0.0.1:3000"])
    api_host: str = "127.0.0.1"
    api_port: int = 8000

    # --- Observability (LangSmith tracing is opt-in via these standard vars) ---
    langsmith_tracing: bool = Field(default=False, alias="LANGCHAIN_TRACING_V2")
    log_json: bool = False  # human-readable logs locally, JSON in prod (see is_production)

    @computed_field  # type: ignore[prop-decorator]
    @property
    def is_production(self) -> bool:
        return self.environment is Environment.PRODUCTION

    @computed_field  # type: ignore[prop-decorator]
    @property
    def has_google(self) -> bool:
        return bool(self.google_api_key)

    @computed_field  # type: ignore[prop-decorator]
    @property
    def has_anthropic(self) -> bool:
        return bool(self.anthropic_api_key)

    @computed_field  # type: ignore[prop-decorator]
    @property
    def has_tavily(self) -> bool:
        return bool(self.tavily_api_key)

    @computed_field  # type: ignore[prop-decorator]
    @property
    def active_provider(self) -> Provider:
        """The resolved LLM provider.

        Honors the ``PROVIDER`` override when it isn't ``"auto"``: ``"mock"`` forces the
        offline model even with keys present; ``"google"``/``"anthropic"`` pin that
        provider, falling back to the mock if its key is missing. ``"auto"`` picks the
        first provider whose key is set (see ``provider_priority``), else the mock.
        """
        override = self.provider_override
        if override == "mock":
            return "mock"
        if override == "google":
            return "google" if self.has_google else "mock"
        if override == "anthropic":
            return "anthropic" if self.has_anthropic else "mock"
        # auto: detect by key presence
        for provider in self.provider_priority:
            if provider == "google" and self.has_google:
                return "google"
            if provider == "anthropic" and self.has_anthropic:
                return "anthropic"
        return "mock"

    @computed_field  # type: ignore[prop-decorator]
    @property
    def degraded_mode(self) -> bool:
        """True when running with no LLM provider key (offline demo mode)."""
        return self.active_provider == "mock"


@lru_cache(maxsize=1)
def _load_settings() -> Settings:
    """Build the settings singleton, failing fast with a clear message."""
    try:
        return Settings()
    except ValidationError as exc:  # pragma: no cover - startup guard
        print("FATAL: invalid Cerebro configuration:\n", exc, file=sys.stderr)
        raise SystemExit(1) from exc


settings: Settings = _load_settings()
