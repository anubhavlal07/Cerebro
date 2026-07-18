"use client";

import { useMemo, useState } from "react";

import { Conversation } from "@/components/conversation/Conversation";
import { ControlPanel } from "@/components/control/ControlPanel";
import { SourcesDrawerProvider } from "@/components/documents/SourcesDrawer";
import { GraphPanel } from "@/components/graph/GraphPanel";
import { HistoryDrawerProvider } from "@/components/history/HistoryDrawer";
import { Topbar } from "@/components/Topbar";
import { layoutTopology } from "@/lib/graph-layout";
import { useGraphTopology } from "@/lib/queries";
import type { CheckpointInfo } from "@/lib/sse";
import { useResearchRun } from "@/lib/useResearchRun";

export function Workspace() {
  const { data: topology } = useGraphTopology();
  const layout = useMemo(() => layoutTopology(topology), [topology]);
  const run = useResearchRun(topology);

  const [selectedCheckpoint, setSelectedCheckpoint] = useState<CheckpointInfo | null>(null);

  const onFork = (ck: CheckpointInfo) => {
    setSelectedCheckpoint(null);
    void run.fork({
      checkpoint_id: ck.checkpoint_id,
      decision: ck.awaiting_input ? { action: "approve" } : null,
    });
  };

  return (
    <SourcesDrawerProvider>
      <HistoryDrawerProvider onReopen={run.hydrate}>
      <main className="flex h-dvh flex-col bg-canvas text-ink">
        <Topbar />
      <div className="min-h-0 flex-1 overflow-auto p-3 sm:p-4 lg:overflow-hidden">
        <div className="grid min-h-full grid-cols-1 gap-px overflow-hidden rounded-[var(--radius-xl)] border border-border bg-border shadow-md lg:h-full lg:grid-cols-[340px_1fr_340px]">
          <div className="flex min-h-[380px] flex-col lg:min-h-0">
            <GraphPanel
              topology={topology}
              layout={layout}
              nodeStates={run.nodeStates}
              nodeMessages={run.nodeMessages}
              hasRun={run.question !== null}
            />
          </div>
          <div className="flex min-h-[420px] min-w-0 flex-col lg:min-h-0">
            <Conversation run={run} />
          </div>
          <div className="flex min-h-[420px] flex-col lg:min-h-0">
            <ControlPanel
              run={run}
              selectedCheckpoint={selectedCheckpoint}
              onSelectCheckpoint={setSelectedCheckpoint}
              onFork={onFork}
            />
          </div>
        </div>
      </div>
      </main>
      </HistoryDrawerProvider>
    </SourcesDrawerProvider>
  );
}
