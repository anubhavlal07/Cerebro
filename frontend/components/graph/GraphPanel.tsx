"use client";

import { useMemo, useState } from "react";

import { Modal } from "@/components/ui/Modal";
import { Pill, type PillTone } from "@/components/ui/Pill";
import { RegionHead } from "@/components/ui/RegionHead";
import type { LayoutResult } from "@/lib/graph-layout";
import { runProgress, type NodeState, type NodeStateMap } from "@/lib/graph-model";
import type { GraphTopology } from "@/lib/sse";

import { GraphView } from "./GraphView";

interface GraphPanelProps {
  topology: GraphTopology | undefined;
  layout: LayoutResult;
  nodeStates: NodeStateMap;
  nodeMessages: Record<string, string>;
  hasRun: boolean;
}

function summarize(states: NodeStateMap): { tone: PillTone; label: string } {
  const counts: Record<NodeState, number> = {
    idle: 0,
    queued: 0,
    running: 0,
    interrupted: 0,
    done: 0,
    error: 0,
  };
  for (const s of Object.values(states)) counts[s] += 1;

  if (counts.interrupted > 0) return { tone: "interrupt", label: "needs you" };
  if (counts.running > 0) return { tone: "running", label: `${counts.running} running` };
  if (counts.error > 0) return { tone: "error", label: "error" };
  if (counts.done > 0) return { tone: "done", label: "done" };
  return { tone: "idle", label: "idle" };
}

export function GraphPanel({ topology, layout, nodeStates, nodeMessages, hasRun }: GraphPanelProps) {
  const [expanded, setExpanded] = useState(false);
  const status = useMemo(() => summarize(nodeStates), [nodeStates]);
  const progress = useMemo(() => runProgress(nodeStates), [nodeStates]);

  return (
    <section className="flex min-h-0 min-w-0 flex-1 flex-col bg-surface">
      <RegionHead label="Graph">
        <Pill tone={hasRun ? status.tone : "idle"}>{hasRun ? status.label : "idle"}</Pill>
      </RegionHead>

      {hasRun ? (
        <div
          className="graph-progress"
          role="progressbar"
          aria-valuenow={progress.pct}
          aria-valuemin={0}
          aria-valuemax={100}
          aria-label={`Run progress: ${progress.done} of ${progress.total} steps done`}
        >
          <div className="graph-progress__fill" data-tone={status.tone} style={{ width: `${progress.pct}%` }} />
        </div>
      ) : null}

      <div className="relative min-h-0 flex-1">
        {topology ? (
          <>
            <GraphView
              topology={topology}
              layout={layout}
              nodeStates={nodeStates}
              nodeMessages={nodeMessages}
              interactive
              showControls
              showLegend
            />
            <button
              type="button"
              onClick={() => setExpanded(true)}
              className="absolute right-2.5 top-2.5 z-10 rounded-[var(--radius-sm)] border border-border bg-surface px-2.5 py-1 font-mono text-[11px] tracking-[0.02em] text-ink-muted shadow-sm transition-colors hover:border-border-strong hover:bg-surface-2 hover:text-ink"
            >
              Expand topology
            </button>
          </>
        ) : (
          <div className="flex h-full items-center justify-center p-4 text-center font-mono text-[11px] text-ink-muted">
            Loading topology…
          </div>
        )}
      </div>

      <Modal open={expanded} onClose={() => setExpanded(false)} title="Full graph topology">
        {topology ? (
          <div className="h-full w-full">
            <GraphView
              topology={topology}
              layout={layout}
              nodeStates={nodeStates}
              nodeMessages={nodeMessages}
              interactive
              showControls
              showLegend
              padding={0.24}
            />
          </div>
        ) : null}
      </Modal>
    </section>
  );
}
