"use client";

import { HitlCard } from "@/components/hitl/HitlCard";
import { MetricsPanel } from "@/components/inspector/MetricsPanel";
import { StateInspector } from "@/components/inspector/StateInspector";
import { CheckpointTimeline } from "@/components/timeline/CheckpointTimeline";
import { Pill, type PillTone } from "@/components/ui/Pill";
import { RegionHead } from "@/components/ui/RegionHead";
import { shortCheckpointId } from "@/lib/graph-model";
import type { CheckpointInfo } from "@/lib/sse";
import type { ResearchRun } from "@/lib/useResearchRun";

function controlStatus(run: ResearchRun): { tone: PillTone; label: string } {
  if (run.phase === "awaiting") return { tone: "interrupt", label: "needs you" };
  if (run.phase === "running") return { tone: "running", label: "live" };
  if (run.phase === "error") return { tone: "error", label: "error" };
  if (run.phase === "done") return { tone: "done", label: "done" };
  return { tone: "idle", label: "idle" };
}

export function ControlPanel({
  run,
  selectedCheckpoint,
  onSelectCheckpoint,
  onFork,
}: {
  run: ResearchRun;
  selectedCheckpoint: CheckpointInfo | null;
  onSelectCheckpoint: (ck: CheckpointInfo | null) => void;
  onFork: (ck: CheckpointInfo) => void;
}) {
  const status = controlStatus(run);

  const inspectorValue = selectedCheckpoint
    ? (selectedCheckpoint.values ?? null)
    : (run.liveState ?? null);
  const inspectorLive = !selectedCheckpoint && (run.phase === "running" || run.phase === "awaiting");
  const inspectorNote = selectedCheckpoint
    ? `viewing ${shortCheckpointId(selectedCheckpoint.checkpoint_id)}`
    : undefined;

  return (
    <section className="flex min-h-0 min-w-0 flex-1 flex-col bg-surface">
      <RegionHead label="Control">
        <Pill tone={status.tone}>{status.label}</Pill>
      </RegionHead>

      <div className="flex min-h-0 flex-1 flex-col gap-3.5 overflow-auto p-3.5 [&>*]:shrink-0">
        {run.interrupt ? (
          <HitlCard
            key={`${run.interrupt.node}-${run.interrupt.kind}`}
            interrupt={run.interrupt}
            checkpointId={run.liveState?.checkpoint_id ?? null}
            busy={run.isBusy}
            onResume={run.resume}
          />
        ) : null}

        {selectedCheckpoint ? (
          <button
            type="button"
            onClick={() => onSelectCheckpoint(null)}
            className="inline-flex items-center gap-1 self-start font-mono text-[11px] text-accent transition-colors hover:text-accent-hover hover:underline"
          >
            <span aria-hidden="true">←</span> Back to live state
          </button>
        ) : null}

        <StateInspector value={inspectorValue} live={inspectorLive} note={inspectorNote} />

        <MetricsPanel metrics={run.metrics} />

        <CheckpointTimeline
          threadId={run.threadId}
          selectedId={selectedCheckpoint?.checkpoint_id ?? null}
          busy={run.isBusy}
          onSelect={(ck) =>
            onSelectCheckpoint(ck.checkpoint_id === selectedCheckpoint?.checkpoint_id ? null : ck)
          }
          onFork={onFork}
        />
      </div>
    </section>
  );
}
