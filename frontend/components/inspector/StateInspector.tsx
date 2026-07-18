"use client";

import { EmptyState } from "@/components/ui/EmptyState";
import { Pill } from "@/components/ui/Pill";

import { JsonView } from "./JsonView";

export function StateInspector({
  value,
  live,
  note,
}: {
  value: unknown;
  live: boolean;
  note?: string;
}) {
  if (!value) {
    return (
      <div className="glass rounded-[var(--radius-lg)] border border-border p-3.5">
        <EmptyState eyebrow="State" title="No state yet">
          Start a run and the graph&rsquo;s channels resolve here, live.
        </EmptyState>
      </div>
    );
  }

  return (
    <div className="glass overflow-hidden rounded-[var(--radius-lg)] border border-border">
      <div className="flex items-center gap-2 border-b border-border px-3 py-2">
        <span className="eyebrow">State</span>
        {note ? <span className="font-mono text-[11px] text-ink-muted">{note}</span> : null}
        <span className="ml-auto">
          <Pill tone={live ? "running" : "idle"}>{live ? "live" : "static"}</Pill>
        </span>
      </div>
      <JsonView value={value} />
    </div>
  );
}
