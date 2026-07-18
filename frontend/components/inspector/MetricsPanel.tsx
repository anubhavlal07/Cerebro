"use client";

import { Fragment, useState } from "react";

import { EmptyState } from "@/components/ui/EmptyState";
import { Pill } from "@/components/ui/Pill";
import { nodeTitle } from "@/lib/graph-model";
import type { RunMetrics } from "@/lib/sse";

const formatTokens = (n: number): string => Math.max(0, Math.round(n)).toLocaleString("en-US");

/** USD to 4 dp so sub-cent estimates stay legible (e.g. $0.0041). */
const formatUsd = (n: number): string => `$${(n < 0 ? 0 : n).toFixed(4)}`;

/** Sub-second reads in ms, then switches to seconds (e.g. 830 ms → 2.3 s). */
const formatLatency = (ms: number): string => {
  const v = ms < 0 ? 0 : ms;
  return v < 1000 ? `${Math.round(v)} ms` : `${(v / 1000).toFixed(1)} s`;
};

/** A single calibrated gauge: prominent mono figure over a faint label. */
function Gauge({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex min-w-0 flex-col items-start gap-1.5 px-3 py-3">
      <span
        className="w-full truncate font-mono text-lg leading-none tabular-nums text-ink"
        title={value}
      >
        {value}
      </span>
      <span className="eyebrow">{label}</span>
    </div>
  );
}

export function MetricsPanel({ metrics }: { metrics: RunMetrics | null }) {
  const [expanded, setExpanded] = useState(false);
  const perNode = metrics?.per_node ?? [];

  if (!metrics) {
    return (
      <div className="glass rounded-[var(--radius-lg)] border border-border p-3.5">
        <EmptyState eyebrow="Metrics" title="Nothing to measure yet">
          Cost, tokens, and latency stream in as the run works.
        </EmptyState>
      </div>
    );
  }

  return (
    <div className="glass overflow-hidden rounded-[var(--radius-lg)] border border-border">
      <div className="flex items-center gap-2 border-b border-border px-3 py-2">
        <span className="eyebrow">Metrics</span>
        {metrics.estimated ? (
          <span className="ml-auto">
            <Pill tone="idle">estimated (mock)</Pill>
          </span>
        ) : null}
      </div>

      <div className="grid grid-cols-3 divide-x divide-border">
        <Gauge label="Tokens" value={formatTokens(metrics.tokens_in + metrics.tokens_out)} />
        <Gauge label="Est. cost" value={formatUsd(metrics.est_cost_usd)} />
        <Gauge label="Latency" value={formatLatency(metrics.latency_ms)} />
      </div>

      <div className="flex items-center justify-between gap-2 border-t border-border bg-[color-mix(in_oklab,var(--surface-2)_45%,var(--surface))] px-3 py-1.5">
        <span className="eyebrow">In / out</span>
        <span className="font-mono text-[11px] tabular-nums text-ink-muted">
          {formatTokens(metrics.tokens_in)} / {formatTokens(metrics.tokens_out)}
        </span>
      </div>

      {perNode.length > 0 ? (
        <div className="border-t border-border">
          <button
            type="button"
            onClick={() => setExpanded((v) => !v)}
            aria-expanded={expanded}
            className="flex w-full items-center gap-1.5 px-3 py-1.5 text-left font-mono text-[11px] text-ink-muted transition-colors hover:text-ink"
          >
            <span aria-hidden="true" className="inline-block w-2 text-[9px]">
              {expanded ? "▾" : "▸"}
            </span>
            per-node · {perNode.length}
          </button>

          {expanded ? (
            <div className="border-t border-border bg-[color-mix(in_oklab,var(--surface-2)_45%,var(--surface))] px-3 py-2">
              <div className="grid grid-cols-[1fr_auto_auto] items-baseline gap-x-3 gap-y-1">
                <span className="eyebrow">node</span>
                <span className="eyebrow text-right">tok in / out</span>
                <span className="eyebrow text-right">latency</span>
                {perNode.map((n, i) => (
                  <Fragment key={`${n.node}-${i}`}>
                    <span className="truncate text-[12px] text-ink" title={nodeTitle(n.node)}>
                      {nodeTitle(n.node)}
                    </span>
                    <span className="text-right font-mono text-[12px] tabular-nums text-ink-muted">
                      {formatTokens(n.tokens_in)} / {formatTokens(n.tokens_out)}
                    </span>
                    <span className="text-right font-mono text-[12px] tabular-nums text-ink-muted">
                      {formatLatency(n.latency_ms)}
                    </span>
                  </Fragment>
                ))}
              </div>
            </div>
          ) : null}
        </div>
      ) : null}
    </div>
  );
}
