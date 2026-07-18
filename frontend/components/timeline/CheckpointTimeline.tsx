"use client";

import clsx from "clsx";

import { EmptyState } from "@/components/ui/EmptyState";
import { Pill } from "@/components/ui/Pill";
import { checkpointLabel, formatClockTime, shortCheckpointId } from "@/lib/graph-model";
import { useThreadHistory } from "@/lib/queries";
import type { CheckpointInfo } from "@/lib/sse";

export function CheckpointTimeline({
  threadId,
  selectedId,
  busy,
  onSelect,
  onFork,
}: {
  threadId: string | null;
  selectedId: string | null;
  busy: boolean;
  onSelect: (ck: CheckpointInfo) => void;
  onFork: (ck: CheckpointInfo) => void;
}) {
  const { data, isLoading } = useThreadHistory(threadId);
  const checkpoints = data?.checkpoints ?? [];

  if (!threadId) {
    return (
      <div className="glass rounded-[var(--radius-lg)] border border-border p-3.5">
        <EmptyState eyebrow="Checkpoints" title="No history yet">
          Checkpoints appear as the run commits each step &mdash; fork any of them to branch a new
          line of inquiry.
        </EmptyState>
      </div>
    );
  }

  return (
    <div className="glass overflow-hidden rounded-[var(--radius-lg)] border border-border">
      <div className="flex items-center gap-2 border-b border-border px-3 py-2">
        <span className="eyebrow">Checkpoints</span>
        {checkpoints.length > 0 ? (
          <span className="ml-auto font-mono text-[11px] tabular-nums text-ink-muted">
            {checkpoints.length}
          </span>
        ) : null}
      </div>

      <div className="p-3.5">
        {isLoading && checkpoints.length === 0 ? (
          <div className="flex flex-col gap-2">
            <div className="skeleton w-4/5" />
            <div className="skeleton w-3/5" />
          </div>
        ) : checkpoints.length === 0 ? (
          <p className="font-mono text-[11px] text-ink-muted">
            No checkpoints yet &mdash; the run hasn&rsquo;t committed a step.
          </p>
        ) : (
          <ol className="relative">
            {checkpoints.map((ck, i) => {
              const isHead = i === 0;
              const isSelected = ck.checkpoint_id === selectedId;
              const done = !ck.awaiting_input;
              return (
                <li key={ck.checkpoint_id} className="relative pb-3 pl-6 last:pb-0">
                  {i < checkpoints.length - 1 ? (
                    <span
                      aria-hidden="true"
                      className="absolute left-[5px] top-4 h-full w-px bg-border"
                    />
                  ) : null}
                  <span
                    aria-hidden="true"
                    className={clsx(
                      "absolute left-0 top-1 h-3 w-3 rounded-full border-2 bg-surface",
                      isHead
                        ? "border-accent shadow-[0_0_0_3px_var(--ring)]"
                        : done
                          ? "border-done bg-done"
                          : "border-idle",
                    )}
                  />
                  <button
                    type="button"
                    onClick={() => onSelect(ck)}
                    className={clsx(
                      "block w-full rounded-[var(--radius-sm)] px-1.5 py-1 text-left transition-colors hover:bg-surface-2",
                      isSelected && "bg-surface-2",
                    )}
                  >
                    <span className="flex items-baseline gap-2">
                      <span className="font-mono text-[12px] text-ink">
                        {shortCheckpointId(ck.checkpoint_id)}
                      </span>
                      {ck.awaiting_input ? (
                        <Pill tone="interrupt" className="!px-1.5 !py-0">
                          awaiting
                        </Pill>
                      ) : null}
                      <span className="ml-auto font-mono text-[11px] tabular-nums text-ink-muted">
                        {formatClockTime(ck.created_at)}
                      </span>
                    </span>
                    <span className="mt-0.5 block text-[13px] text-ink">{checkpointLabel(ck)}</span>
                  </button>
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() => onFork(ck)}
                    className="ml-1.5 mt-0.5 font-mono text-[11px] text-accent hover:underline disabled:cursor-not-allowed disabled:opacity-50"
                  >
                    Fork from here
                  </button>
                </li>
              );
            })}
          </ol>
        )}
      </div>
    </div>
  );
}
