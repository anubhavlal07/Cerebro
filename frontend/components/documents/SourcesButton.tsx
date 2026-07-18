"use client";

import { Button } from "@/components/ui/Button";
import { useDocuments } from "@/lib/queries";
import { isProcessingStatus } from "@/lib/documents";

import { useSourcesDrawer } from "./SourcesDrawer";

/** Topbar trigger: opens the corpus drawer, showing the doc count and a live ingest dot. */
export function SourcesButton() {
  const { open } = useSourcesDrawer();
  const { data } = useDocuments();
  const docs = data?.documents ?? [];
  const count = docs.length;
  const ingesting = docs.some((d) => isProcessingStatus(d.status));

  return (
    <Button
      size="sm"
      variant="secondary"
      onClick={open}
      aria-label="Open sources and corpus"
      className="gap-1.5"
    >
      {ingesting ? (
        <span className="h-[7px] w-[7px] rounded-full bg-running" aria-hidden="true" />
      ) : null}
      <span>Sources</span>
      <span className="inline-flex min-w-[18px] justify-center rounded-full bg-surface-2 px-1.5 font-mono text-[11px] font-medium leading-4 text-ink-muted">
        {count}
      </span>
    </Button>
  );
}
