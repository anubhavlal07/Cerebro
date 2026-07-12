"""Provider-agnostic chat models.

The graph asks for a model *by role* (``planner``/``critic`` get a stronger tier;
``lead``/``specialist``/``synthesizer`` get a faster one). Which concrete provider
answers is decided from the configured API keys (see :mod:`cerebro.config`).

When no provider key is set the factory returns :class:`FakeStreamingChatModel`, a
deterministic model that still *streams* token-by-token — so the report streaming in
the UI is real even in offline demo mode. Structured-output calls never touch the
fake model: the reasoning layer branches on ``settings.degraded_mode`` first.
"""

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
    """A deterministic chat model that streams a preset ``text`` word-by-word.

    Used only in offline demo mode. It ignores the prompt and emits ``text`` so the
    synthesizer can compute a grounded report locally and still stream it through the
    normal LangGraph token channel.
    """

    text: str = ""

    @property
    def _llm_type(self) -> str:
        return "cerebro-fake-streaming"

    def _tokens(self) -> list[str]:
        # Whitespace-preserving word tokens, so re-joining reproduces ``text`` exactly.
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


def get_model(role: ModelRole, *, text: str = "") -> BaseChatModel:
    """Return a chat model for ``role`` from the active provider.

    Args:
        role: The graph role requesting a model; selects the tier.
        text: Only used in degraded mode — the deterministic text the fake model
            should stream (e.g. a locally-computed report).

    Returns:
        A provider chat model, or a :class:`FakeStreamingChatModel` when no key is set.
    """
    provider = settings.active_provider
    if provider == "mock":
        return FakeStreamingChatModel(text=text)

    model_id = _model_id(provider, role)
    if provider == "google":
        from langchain_google_genai import ChatGoogleGenerativeAI

        return ChatGoogleGenerativeAI(
            model=model_id,
            temperature=settings.model_temperature,
            google_api_key=settings.google_api_key,
        )
    # anthropic
    from langchain_anthropic import ChatAnthropic

    return ChatAnthropic(
        model=model_id,
        temperature=settings.model_temperature,
        api_key=settings.anthropic_api_key,
        timeout=None,
        stop=None,
    )


async def structured_invoke(role: ModelRole, schema: type, messages: Sequence[BaseMessage]) -> Any:
    """Invoke ``role``'s model with structured output bound to ``schema``.

    Never call this in degraded mode — the reasoning layer must branch on
    ``settings.degraded_mode`` and produce a deterministic result instead.
    """
    model = get_model(role)
    return await model.with_structured_output(schema).ainvoke(list(messages))
