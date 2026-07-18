"use client";

import clsx from "clsx";

import { Button } from "@/components/ui/Button";
import { Pill } from "@/components/ui/Pill";
import { useReingestDocument } from "@/lib/queries";
import {
  DEFAULT_FAIL_REASON,
  INGEST_PRESENTATION,
  docTypeLabel,
  formatBytes,
  isFailedStatus,
  isReadyStatus,
  type DocumentModel,
} from "@/lib/documents";

import { IngestStatus } from "./IngestStatus";

/** One document row: type glyph, filename, status pill, mono meta line, and conditional line 3. */
export function DocumentRow({
  doc,
  isRemoving,
  onRequestDelete,
}: {
  doc: DocumentModel;
  isRemoving: boolean;
  onRequestDelete: (doc: DocumentModel) => void;
}) {
  const reingest = useReingestDocument();
  const presentation = INGEST_PRESENTATION[doc.status];
  const typeLabel = docTypeLabel(doc);
  const size = formatBytes(doc.size_bytes);
  const ready = isReadyStatus(doc.status);
  const failed = isFailedStatus(doc.status);
  const showBar = presentation.tone === "running" && presentation.progress !== null;

  const onReingest = () => reingest.mutate(doc.id);

  return (
    <li
      className={clsx(
        "group relative border-b border-border bg-surface px-3.5 py-2.5",
        ready && "animate-settle",
      )}
    >
      <div className="flex items-start gap-2.5">
        <span className="mt-0.5 flex-none rounded-[var(--radius-xs)] border border-border bg-surface-3 px-1.5 py-0.5 font-mono text-[10px] font-medium tracking-[0.04em] text-ink-muted">
          {typeLabel}
        </span>

        <div className="min-w-0 flex-1">
          <div className="truncate text-sm font-medium leading-5 text-ink" title={doc.filename}>
            {doc.filename}
          </div>

          <div className="mt-0.5 flex min-w-0 items-center gap-1.5 font-mono text-[12px] leading-4 text-ink-muted">
            <span className="whitespace-nowrap">
              {typeLabel} · {size}
            </span>
            {ready ? (
              <span className="truncate">
                · {doc.page_count ?? 0} pages · {doc.chunk_count ?? 0} chunks
              </span>
            ) : failed ? null : (
              <>
                <span className="truncate">· {presentation.note}</span>
                {presentation.tone === "running" ? (
                  <span className="skeleton h-3 w-12 flex-none" aria-hidden="true" />
                ) : null}
              </>
            )}
          </div>

          {failed ? (
            <div className="mt-1.5 flex flex-wrap items-center gap-2">
              <span className="min-w-0 flex-1 font-mono text-[12px] leading-4 text-error">
                {doc.error || DEFAULT_FAIL_REASON}
              </span>
              <Button size="sm" variant="secondary" onClick={onReingest} disabled={reingest.isPending}>
                Re-ingest
              </Button>
              <Button size="sm" variant="ghost" onClick={() => onRequestDelete(doc)}>
                Remove
              </Button>
            </div>
          ) : null}
        </div>

        <div className="flex flex-none flex-col items-end gap-1.5">
          {isRemoving ? <Pill tone="idle">removing</Pill> : <IngestStatus status={doc.status} />}
          {!failed ? (
            <div
              className="flex items-center gap-1.5 opacity-0 transition-opacity group-hover:opacity-100 group-focus-within:opacity-100 max-lg:opacity-100"
            >
              {ready ? (
                <Button
                  size="sm"
                  variant="secondary"
                  onClick={onReingest}
                  disabled={reingest.isPending}
                >
                  Re-ingest
                </Button>
              ) : null}
              <Button
                size="sm"
                variant="ghost"
                onClick={() => onRequestDelete(doc)}
                disabled={isRemoving}
              >
                Remove
              </Button>
            </div>
          ) : null}
        </div>
      </div>

      {showBar ? (
        <div
          className="graph-progress mt-2"
          role="progressbar"
          aria-valuenow={presentation.progress ?? 0}
          aria-valuemin={0}
          aria-valuemax={100}
          aria-label={`Ingesting ${doc.filename}: ${presentation.label}`}
        >
          <div
            className="graph-progress__fill"
            data-tone="running"
            style={{ width: `${presentation.progress ?? 0}%` }}
          />
        </div>
      ) : null}
    </li>
  );
}
