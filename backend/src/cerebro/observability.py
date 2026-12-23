"""Per-run observability: token usage, estimated cost, and latency."""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass, field
from typing import Any

from langchain_core.callbacks import BaseCallbackHandler


@dataclass(frozen=True)
class TokenPrice:
    """List price for one model, in USD per 1,000,000 tokens."""

    input_usd_per_mtok: float
    output_usd_per_mtok: float


MODEL_PRICING: dict[str, TokenPrice] = {
    "gemini-3.5-flash": TokenPrice(1.50, 9.00),
    "gemini-3.5-flash-lite": TokenPrice(0.30, 2.50),
    "claude-sonnet-5": TokenPrice(3.00, 15.00),
    "claude-haiku-4-5-20251001": TokenPrice(1.00, 5.00),
}

_FALLBACK_PRICE = TokenPrice(1.00, 5.00)

_CHARS_PER_TOKEN = 4


def estimate_tokens(text: str) -> int:
    """Estimate token count from text length (offline/mock fallback only)."""
    if not text:
        return 0
    return max(1, round(len(text) / _CHARS_PER_TOKEN))


def price_for(model_id: str | None) -> TokenPrice:
    """Return the price for ``model_id``, falling back to a mid-tier estimate."""
    if model_id and model_id in MODEL_PRICING:
        return MODEL_PRICING[model_id]
    return _FALLBACK_PRICE


def cost_usd(model_id: str | None, tokens_in: int, tokens_out: int) -> float:
    """Estimated USD cost for a single call's token counts."""
    price = price_for(model_id)
    return (tokens_in / 1_000_000) * price.input_usd_per_mtok + (tokens_out / 1_000_000) * price.output_usd_per_mtok


@dataclass
class NodeMetrics:
    """Rolling token/latency totals attributed to one graph node."""

    node: str
    tokens_in: int = 0
    tokens_out: int = 0
    latency_ms: float = 0.0
    calls: int = 0


@dataclass
class RunMetricsCollector:
    """Run-scoped accumulator of token usage, cost, and latency."""

    started_at: float = field(default_factory=time.perf_counter)
    per_node: dict[str, NodeMetrics] = field(default_factory=dict)
    tokens_in: int = 0
    tokens_out: int = 0
    est_cost_usd: float = 0.0
    estimated: bool = False

    def record(
        self,
        node: str,
        *,
        model_id: str | None,
        tokens_in: int,
        tokens_out: int,
        latency_ms: float,
        estimated: bool,
    ) -> None:
        """Fold one LLM call's usage into the run totals. Never raises."""
        try:
            nm = self.per_node.get(node)
            if nm is None:
                nm = NodeMetrics(node=node)
                self.per_node[node] = nm
            nm.tokens_in += tokens_in
            nm.tokens_out += tokens_out
            nm.latency_ms += latency_ms
            nm.calls += 1

            self.tokens_in += tokens_in
            self.tokens_out += tokens_out
            self.est_cost_usd += cost_usd(model_id, tokens_in, tokens_out)
            if estimated:
                self.estimated = True
        except Exception:
            self.estimated = True

    def snapshot(self) -> dict[str, Any]:
        """Return a JSON-safe totals + per-node summary (safe to call any time)."""
        try:
            latency_ms = (time.perf_counter() - self.started_at) * 1000.0
            per_node = [
                {
                    "node": nm.node,
                    "tokens_in": nm.tokens_in,
                    "tokens_out": nm.tokens_out,
                    "latency_ms": round(nm.latency_ms, 1),
                }
                for nm in self.per_node.values()
            ]
            return {
                "tokens_in": self.tokens_in,
                "tokens_out": self.tokens_out,
                "est_cost_usd": round(self.est_cost_usd, 6),
                "latency_ms": round(latency_ms, 1),
                "estimated": self.estimated,
                "per_node": per_node,
            }
        except Exception:
            return {
                "tokens_in": 0,
                "tokens_out": 0,
                "est_cost_usd": 0.0,
                "latency_ms": 0.0,
                "estimated": True,
                "per_node": [],
            }


@dataclass
class _Pending:
    """Per-LLM-call state captured at start, resolved at end."""

    node: str
    model_id: str | None
    estimated_hint: bool
    prompt_chars: int
    started_at: float


class MetricsCallbackHandler(BaseCallbackHandler):
    """LangChain callback that feeds per-LLM-call usage into a collector."""

    raise_error = False

    def __init__(self, collector: RunMetricsCollector) -> None:
        super().__init__()
        self._collector = collector
        self._pending: dict[Any, _Pending] = {}

    def on_llm_start(
        self,
        serialized: dict[str, Any] | None,
        prompts: list[str],
        *,
        run_id: Any,
        tags: list[str] | None = None,
        metadata: dict[str, Any] | None = None,
        **kwargs: Any,
    ) -> None:
        try:
            meta = metadata or {}
            node = self._resolve_node(meta, tags)
            model_id = meta.get("cerebro_model_id") or meta.get("ls_model_name")
            estimated_hint = bool(meta.get("cerebro_estimated", False))
            prompt_chars = sum(len(p) for p in (prompts or []))
            self._pending[run_id] = _Pending(
                node=node,
                model_id=model_id,
                estimated_hint=estimated_hint,
                prompt_chars=prompt_chars,
                started_at=time.perf_counter(),
            )
        except Exception:
            pass

    def on_llm_end(self, response: Any, *, run_id: Any, **kwargs: Any) -> None:
        try:
            pending = self._pending.pop(run_id, None)
            node = pending.node if pending else "llm"
            model_id = pending.model_id if pending else None
            started_at = pending.started_at if pending else time.perf_counter()
            latency_ms = (time.perf_counter() - started_at) * 1000.0

            tokens_in, tokens_out, found = _tokens_from_response(response)
            estimated = (not found) or (pending.estimated_hint if pending else False)
            if not found:
                prompt_chars = pending.prompt_chars if pending else 0
                tokens_in = estimate_tokens(" " * prompt_chars) if prompt_chars else 0
                tokens_out = estimate_tokens(_response_text(response))

            self._collector.record(
                node,
                model_id=model_id,
                tokens_in=tokens_in,
                tokens_out=tokens_out,
                latency_ms=latency_ms,
                estimated=estimated,
            )
        except Exception:
            self._collector.estimated = True

    def on_llm_error(self, error: BaseException, *, run_id: Any, **kwargs: Any) -> None:
        try:
            pending = self._pending.pop(run_id, None)
            if pending is None:
                return
            latency_ms = (time.perf_counter() - pending.started_at) * 1000.0
            self._collector.record(
                pending.node,
                model_id=pending.model_id,
                tokens_in=0,
                tokens_out=0,
                latency_ms=latency_ms,
                estimated=True,
            )
        except Exception:
            self._collector.estimated = True

    @staticmethod
    def _resolve_node(metadata: dict[str, Any], tags: list[str] | None) -> str:
        node = metadata.get("langgraph_node")
        if node:
            return str(node)
        role = metadata.get("cerebro_role")
        if role:
            return str(role)
        for tag in tags or []:
            if isinstance(tag, str) and tag.startswith("cerebro_role:"):
                return tag.split(":", 1)[1]
        return "llm"


def _tokens_from_response(response: Any) -> tuple[int, int, bool]:
    """Extract ``(input, output, found)`` token counts from an ``LLMResult``."""
    tokens_in = 0
    tokens_out = 0
    found = False
    try:
        for generations in getattr(response, "generations", None) or []:
            for gen in generations:
                message = getattr(gen, "message", None)
                usage = getattr(message, "usage_metadata", None) if message is not None else None
                if usage:
                    tokens_in += int(usage.get("input_tokens", 0) or 0)
                    tokens_out += int(usage.get("output_tokens", 0) or 0)
                    found = True
        if not found:
            llm_output = getattr(response, "llm_output", None) or {}
            usage = llm_output.get("token_usage") or llm_output.get("usage") or {}
            ti = usage.get("prompt_tokens", usage.get("input_tokens"))
            to = usage.get("completion_tokens", usage.get("output_tokens"))
            if ti is not None or to is not None:
                tokens_in = int(ti or 0)
                tokens_out = int(to or 0)
                found = True
    except Exception:
        return 0, 0, False
    return tokens_in, tokens_out, found


def _response_text(response: Any) -> str:
    """Concatenate all generated text from an ``LLMResult`` (for estimation)."""
    try:
        parts: list[str] = []
        for generations in getattr(response, "generations", None) or []:
            for gen in generations:
                text = getattr(gen, "text", None)
                if text:
                    parts.append(str(text))
        return "".join(parts)
    except Exception:
        return ""


@dataclass
class RunMetricsContext:
    """The clean per-run handle: a collector plus its callback handler."""

    collector: RunMetricsCollector
    handler: MetricsCallbackHandler

    @classmethod
    def create(cls) -> RunMetricsContext:
        collector = RunMetricsCollector()
        return cls(collector=collector, handler=MetricsCallbackHandler(collector))

    def snapshot(self) -> dict[str, Any]:
        return self.collector.snapshot()


@dataclass
class _ThreadTotals:
    """Cumulative totals for one thread, folded from completed run segments."""

    tokens_in: int = 0
    tokens_out: int = 0
    est_cost_usd: float = 0.0
    latency_ms: float = 0.0
    estimated: bool = False
    per_node: dict[str, NodeMetrics] = field(default_factory=dict)
    segments: int = 0


_THREAD_METRICS: dict[str, _ThreadTotals] = {}
_THREAD_METRICS_LOCK = threading.Lock()


def reset_thread_metrics(thread_id: str) -> None:
    """Start the thread's cumulative totals fresh (new run or fork/branch)."""
    try:
        with _THREAD_METRICS_LOCK:
            _THREAD_METRICS[thread_id] = _ThreadTotals()
    except Exception:
        pass


def _get_totals(thread_id: str) -> _ThreadTotals:
    with _THREAD_METRICS_LOCK:
        return _THREAD_METRICS.setdefault(thread_id, _ThreadTotals())


def _merged_node_list(base: dict[str, NodeMetrics], segment: dict[str, NodeMetrics]) -> list[dict[str, Any]]:
    """Merge two per-node maps into a fresh JSON-safe list (no aliasing/mutation)."""
    combined: dict[str, tuple[int, int, float]] = {}
    for source in (base, segment):
        for node, nm in source.items():
            ti, to, lat = combined.get(node, (0, 0, 0.0))
            combined[node] = (ti + nm.tokens_in, to + nm.tokens_out, lat + nm.latency_ms)
    return [
        {"node": node, "tokens_in": ti, "tokens_out": to, "latency_ms": round(lat, 1)}
        for node, (ti, to, lat) in combined.items()
    ]


def cumulative_snapshot(thread_id: str, ctx: RunMetricsContext) -> dict[str, Any]:
    """Thread baseline + the current segment's live totals (non-mutating). Never raises."""
    try:
        segment = ctx.snapshot()
        totals = _get_totals(thread_id)
        with _THREAD_METRICS_LOCK:
            per_node = _merged_node_list(totals.per_node, ctx.collector.per_node)
            return {
                "tokens_in": totals.tokens_in + segment["tokens_in"],
                "tokens_out": totals.tokens_out + segment["tokens_out"],
                "est_cost_usd": round(totals.est_cost_usd + segment["est_cost_usd"], 6),
                "latency_ms": round(totals.latency_ms + segment["latency_ms"], 1),
                "estimated": bool(totals.estimated or segment["estimated"]),
                "per_node": per_node,
            }
    except Exception:
        return {
            "tokens_in": 0,
            "tokens_out": 0,
            "est_cost_usd": 0.0,
            "latency_ms": 0.0,
            "estimated": True,
            "per_node": [],
        }


def commit_segment(thread_id: str, ctx: RunMetricsContext) -> None:
    """Fold this segment's deltas into the thread's cumulative baseline (exactly once)."""
    try:
        segment = ctx.snapshot()
        collector = ctx.collector
        totals = _get_totals(thread_id)
        with _THREAD_METRICS_LOCK:
            totals.tokens_in += collector.tokens_in
            totals.tokens_out += collector.tokens_out
            totals.est_cost_usd += collector.est_cost_usd
            totals.latency_ms += segment["latency_ms"]
            totals.estimated = totals.estimated or collector.estimated
            for node, nm in collector.per_node.items():
                base = totals.per_node.get(node)
                if base is None:
                    base = NodeMetrics(node=node)
                    totals.per_node[node] = base
                base.tokens_in += nm.tokens_in
                base.tokens_out += nm.tokens_out
                base.latency_ms += nm.latency_ms
                base.calls += nm.calls
            totals.segments += 1
    except Exception:
        pass
