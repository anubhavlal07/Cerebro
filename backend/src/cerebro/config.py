"""Typed application configuration."""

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

EmbeddingProviderChoice = Literal["auto", "google", "mock"]
EmbeddingProvider = Literal["google", "mock"]
VectorStoreChoice = Literal["auto", "pgvector", "memory"]
CorpusBackend = Literal["pgvector", "memory"]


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

    google_api_key: str | None = Field(default=None, alias="GOOGLE_API_KEY")
    anthropic_api_key: str | None = Field(default=None, alias="ANTHROPIC_API_KEY")
    tavily_api_key: str | None = Field(default=None, alias="TAVILY_API_KEY")

    provider_override: ProviderChoice = Field(default="auto", alias="PROVIDER")
    provider_priority: list[Provider] = Field(default=["google", "anthropic"])

    google_model_strong: str = "gemini-3.5-flash"
    google_model_fast: str = "gemini-3.5-flash"
    anthropic_model_strong: str = "claude-sonnet-5"
    anthropic_model_fast: str = "claude-haiku-4-5-20251001"
    model_temperature: float = 0.0

    search_max_results: int = 8
    academic_max_results: int = 6
    enable_academic_tool: bool = True

    embedding_provider: EmbeddingProviderChoice = Field(default="auto", alias="EMBEDDING_PROVIDER")
    embedding_model: str = "gemini-embedding-001"
    embedding_dim: int = 768

    enable_corpus_tool: bool = True
    database_url: str | None = Field(default=None, alias="DATABASE_URL")
    vector_store: VectorStoreChoice = "auto"
    retrieval_top_k: int = 6
    rerank_enabled: bool = False

    hnsw_m: int = 16
    hnsw_ef_construction: int = 64
    hnsw_ef_search: int = 40

    chunk_size_tokens: int = 512
    chunk_overlap_tokens: int = 64

    upload_dir: str = "cerebro_uploads"
    upload_max_bytes: int = 25_000_000
    upload_max_files: int = 50
    upload_allowed_mime: list[str] = Field(
        default=[
            "application/pdf",
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            "text/plain",
            "text/markdown",
        ]
    )

    checkpointer: Literal["sqlite", "postgres", "memory"] = "sqlite"
    sqlite_path: str = "cerebro_checkpoints.sqlite"
    postgres_dsn: str | None = Field(default=None, alias="POSTGRES_DSN")

    max_revisions: int = 2
    run_limit_per_day: int = 0

    # Starter questions offered in the composer. The /meta/examples endpoint samples a
    # fresh subset per request, so the "Try one" prompts vary each visit. Override with
    # the EXAMPLE_QUESTIONS env var (a JSON array).
    example_questions: list[str] = Field(
        default=[
            "Is intermittent fasting actually good for you?",
            "Do electric cars really help the environment?",
            "How much sleep do adults actually need?",
            "Does working from home make people more productive?",
            "Is nuclear power a safe path to clean energy?",
            "Do standing desks meaningfully improve health?",
            "How effective are four-day work weeks?",
            "Does meditation measurably reduce stress?",
            "Are microplastics a serious threat to human health?",
            "Is generative AI making software developers more productive?",
            "Does a Mediterranean diet extend lifespan?",
            "How well do carbon offsets actually work?",
        ]
    )

    cors_origins: list[str] = Field(default=["http://localhost:3000", "http://127.0.0.1:3000"])
    api_host: str = "127.0.0.1"
    api_port: int = 8000

    langsmith_tracing: bool = Field(default=False, alias="LANGCHAIN_TRACING_V2")
    log_json: bool = False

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
        """The resolved LLM provider."""
        override = self.provider_override
        if override == "mock":
            return "mock"
        if override == "google":
            return "google" if self.has_google else "mock"
        if override == "anthropic":
            return "anthropic" if self.has_anthropic else "mock"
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

    @computed_field  # type: ignore[prop-decorator]
    @property
    def active_embedding_provider(self) -> EmbeddingProvider:
        """The resolved embedding provider."""
        override = self.embedding_provider
        if override == "mock":
            return "mock"
        if override == "google":
            return "google" if self.has_google else "mock"
        return "google" if self.has_google else "mock"

    @computed_field  # type: ignore[prop-decorator]
    @property
    def corpus_backend(self) -> CorpusBackend:
        """The resolved vector-store backend."""
        if self.database_url and self.vector_store != "memory":
            return "pgvector"
        return "memory"


@lru_cache(maxsize=1)
def _load_settings() -> Settings:
    """Build the settings singleton, failing fast with a clear message."""
    try:
        return Settings()
    except ValidationError as exc:  # pragma: no cover - startup guard
        print("FATAL: invalid Cerebro configuration:\n", exc, file=sys.stderr)
        raise SystemExit(1) from exc


settings: Settings = _load_settings()
