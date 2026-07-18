"""Provider-agnostic chat models."""

from __future__ import annotations

import re
from collections.abc import AsyncIterator, Iterator, Sequence
from typing import Any

from langchain_core.callbacks import (
    AsyncCallbackManagerForLLMRun,
    CallbackManagerForLLMRun,
)
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, AIMessageChunk, BaseMessage
from langchain_core.outputs import ChatGeneration, ChatGenerationChunk, ChatResult

from cerebro.config import ModelRole, Provider, settings

_STRONG_ROLES: frozenset[ModelRole] = frozenset({"planner", "critic"})


class FakeStreamingChatModel(BaseChatModel):
    """A deterministic chat model that streams a preset ``text`` word-by-word."""

    text: str = ""

    @property
    def _llm_type(self) -> str:
        return "cerebro-fake-streaming"

    def _tokens(self) -> list[str]:
        return re.findall(r"\S+\s*|\s+", self.text) or [self.text]

    def _generate(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: CallbackManagerForLLMRun | None = None,
        **kwargs: Any,
    ) -> ChatResult:
        return ChatResult(generations=[ChatGeneration(message=AIMessage(content=self.text))])

    def _stream(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: CallbackManagerForLLMRun | None = None,
        **kwargs: Any,
    ) -> Iterator[ChatGenerationChunk]:
        for tok in self._tokens():
            chunk = ChatGenerationChunk(message=AIMessageChunk(content=tok))
            if run_manager is not None:
                run_manager.on_llm_new_token(tok, chunk=chunk)
            yield chunk

    async def _astream(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: AsyncCallbackManagerForLLMRun | None = None,
        **kwargs: Any,
    ) -> AsyncIterator[ChatGenerationChunk]:
        for tok in self._tokens():
            chunk = ChatGenerationChunk(message=AIMessageChunk(content=tok))
            if run_manager is not None:
                await run_manager.on_llm_new_token(tok, chunk=chunk)
            yield chunk


def _model_id(provider: Provider, role: ModelRole) -> str:
    strong = role in _STRONG_ROLES
    if provider == "google":
        return settings.google_model_strong if strong else settings.google_model_fast
    return settings.anthropic_model_strong if strong else settings.anthropic_model_fast


def _reference_model_id(role: ModelRole) -> str:
    """The model id a mock run would map to, for representative cost estimates."""
    for provider in settings.provider_priority:
        if provider in ("google", "anthropic"):
            return _model_id(provider, role)
    return _model_id("google", role)


def _observability_metadata(role: ModelRole, model_id: str, *, estimated: bool) -> dict[str, object]:
    """Tag a model so the metrics callback can attribute usage to a role/model."""
    return {"cerebro_role": role, "cerebro_model_id": model_id, "cerebro_estimated": estimated}


def get_model(role: ModelRole, *, text: str = "") -> BaseChatModel:
    """Return a chat model for ``role`` from the active provider."""
    provider = settings.active_provider
    role_tag = f"cerebro_role:{role}"
    if provider == "mock":
        model_id = _reference_model_id(role)
        return FakeStreamingChatModel(
            text=text,
            metadata=_observability_metadata(role, model_id, estimated=True),
            tags=[role_tag],
        )

    model_id = _model_id(provider, role)
    metadata = _observability_metadata(role, model_id, estimated=False)
    if provider == "google":
        from langchain_google_genai import ChatGoogleGenerativeAI

        return ChatGoogleGenerativeAI(
            model=model_id,
            temperature=settings.model_temperature,
            google_api_key=settings.google_api_key,
            metadata=metadata,
            tags=[role_tag],
        )
    from langchain_anthropic import ChatAnthropic

    return ChatAnthropic(
        model=model_id,
        temperature=settings.model_temperature,
        api_key=settings.anthropic_api_key,
        timeout=None,
        stop=None,
        metadata=metadata,
        tags=[role_tag],
    )


async def structured_invoke(role: ModelRole, schema: type, messages: Sequence[BaseMessage]) -> Any:
    """Invoke ``role``'s model with structured output bound to ``schema``."""
    model = get_model(role)
    return await model.with_structured_output(schema).ainvoke(list(messages))
