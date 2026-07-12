"use client";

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
  return (
    <div className="overflow-hidden rounded-[var(--radius-md)] border border-border bg-surface">
      <div className="flex items-center gap-2 border-b border-border px-3 py-2">
        <span className="font-mono text-[11px] uppercase tracking-[0.06em] text-ink-muted">State</span>
        {note ? <span className="font-mono text-[11px] text-ink-muted">{note}</span> : null}
        <span className="ml-auto">
          <Pill tone={live ? "running" : "idle"}>{live ? "live" : "static"}</Pill>
        </span>
      </div>
      {value ? (
        <JsonView value={value} />
      ) : (
        <p className="px-3 py-4 font-mono text-[11px] text-ink-muted">
          No state yet. Start a run to watch the graph channels resolve here.
        </p>
      )}
    </div>
  );
}
