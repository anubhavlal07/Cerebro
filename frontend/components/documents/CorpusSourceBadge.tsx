import clsx from "clsx";

import type { SourceKind } from "@/lib/documents";

/** Provenance chip family: one neutral mono chip distinguished by label + leading marker. */
const LABELS: Record<SourceKind, string> = {
  corpus: "YOUR DOC",
  web: "WEB",
  academic: "PAPER",
};

function Marker({ kind }: { kind: SourceKind }) {
  if (kind === "corpus") {
    return <span aria-hidden="true" className="h-[7px] w-[7px] rounded-[2px] bg-ink" />;
  }
  if (kind === "academic") {
    return (
      <span
        aria-hidden="true"
        className="relative h-[7px] w-[7px] rounded-full border border-ink-muted after:absolute after:left-1/2 after:top-1/2 after:h-[2px] after:w-[2px] after:-translate-x-1/2 after:-translate-y-1/2 after:rounded-full after:bg-ink-muted"
      />
    );
  }
  return <span aria-hidden="true" className="h-[7px] w-[7px] rounded-full border border-ink-muted" />;
}

export function CorpusSourceBadge({ kind, className }: { kind: SourceKind; className?: string }) {
  return (
    <span
      className={clsx(
        "inline-flex items-center gap-1 rounded-full bg-surface-2 px-1.5 py-px font-mono text-[10px] uppercase leading-[14px] tracking-[0.04em] text-ink-muted",
        className,
      )}
    >
      <Marker kind={kind} />
      {LABELS[kind]}
    </span>
  );
}
