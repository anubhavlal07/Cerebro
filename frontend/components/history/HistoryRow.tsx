"use client";

import { Button } from "@/components/ui/Button";
import { Pill, type PillTone } from "@/components/ui/Pill";
import type { PersistedRun } from "@/lib/runStorage";
import type { RunPhase } from "@/lib/useResearchRun";

const PHASE_PILL: Record<RunPhase, { tone: PillTone; label: string }> = {
  idle: { tone: "idle", label: "saved" },
  running: { tone: "running", label: "in progress" },
  awaiting: { tone: "interrupt", label: "paused" },
  done: { tone: "done", label: "final" },
  error: { tone: "error", label: "error" },
};

function timeAgo(iso: string): string {
  const then = new Date(iso).getTime();
  if (Number.isNaN(then)) return "saved";
  const secs = Math.max(0, Math.round((Date.now() - then) / 1000));
  if (secs < 45) return "just now";
  const mins = Math.round(secs / 60);
  if (mins < 60) return `${mins}m ago`;
  const hrs = Math.round(mins / 60);
  if (hrs < 24) return `${hrs}h ago`;
  return `${Math.round(hrs / 24)}d ago`;
}

export function HistoryRow({
  run,
  onReopen,
  onDelete,
}: {
  run: PersistedRun;
  onReopen: () => void;
  onDelete: () => void;
}) {
  const pill = PHASE_PILL[run.phase] ?? PHASE_PILL.idle;
  const sources = run.findings.length;

  return (
    <div className="flex flex-col gap-2 rounded-[var(--radius-md)] border border-border bg-surface p-3 shadow-sm transition-colors hover:border-border-strong">
      <div className="flex items-start gap-2">
        <button
          type="button"
          onClick={onReopen}
          className="min-w-0 flex-1 rounded-[var(--radius-xs)] text-left"
        >
          <span className="line-clamp-2 text-[13px] font-medium leading-5 text-ink">
            {run.question}
          </span>
        </button>
        <Pill tone={pill.tone}>{pill.label}</Pill>
      </div>
      <div className="flex items-center gap-2 font-mono text-[11px] text-ink-faint">
        <span>{timeAgo(run.savedAt)}</span>
        {sources > 0 ? <span>· {sources} sources</span> : null}
        <span className="ml-auto flex items-center gap-1.5">
          <Button size="sm" variant="secondary" onClick={onReopen}>
            Reopen
          </Button>
          <Button size="sm" variant="danger" onClick={onDelete} aria-label={`Delete saved run: ${run.question}`}>
            Delete
          </Button>
        </span>
      </div>
    </div>
  );
}
