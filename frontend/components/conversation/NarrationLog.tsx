"use client";

import { nodeTitle } from "@/lib/graph-model";
import type { NarrationEntry } from "@/lib/useResearchRun";

export function NarrationLog({ entries }: { entries: NarrationEntry[] }) {
  if (entries.length === 0) return null;
  // Newest last; cap the visible window so the panel stays dense, not endless.
  const shown = entries.slice(-8);

  return (
    <div className="rounded-[var(--radius-md)] border border-border bg-surface">
      <div className="border-b border-border px-3 py-2">
        <span className="eyebrow">Working notes</span>
      </div>
      <ul className="max-h-40 overflow-auto px-3 py-2">
        {shown.map((e) => (
          <li key={e.id} className="flex items-baseline gap-2 py-0.5">
            <span className="shrink-0 font-mono text-[11px] uppercase tracking-[0.04em] text-ink-muted">
              {nodeTitle(e.node)}
            </span>
            <span className="min-w-0 flex-1 truncate text-[13px] text-ink" title={e.message}>
              {e.message}
            </span>
          </li>
        ))}
      </ul>
    </div>
  );
}
