"use client";

import { Button } from "@/components/ui/Button";
import { useRunHistory } from "@/lib/useRunHistory";

import { useHistoryDrawer } from "./HistoryDrawer";

/** Topbar trigger: opens the run-history drawer, showing how many runs are saved locally. */
export function HistoryButton() {
  const { open } = useHistoryDrawer();
  const { runs } = useRunHistory();

  return (
    <Button
      size="sm"
      variant="secondary"
      onClick={open}
      aria-label="Open saved run history"
      className="gap-1.5"
    >
      <span>History</span>
      <span className="min-w-[18px] rounded-full bg-surface-2 px-1.5 text-center font-mono text-[11px] font-medium text-ink-muted">
        {runs.length}
      </span>
    </Button>
  );
}
