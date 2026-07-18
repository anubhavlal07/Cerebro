"use client";

import { useEffect, useRef, useState } from "react";

import { EmptyState } from "@/components/ui/EmptyState";
import { useDeleteDocument, useDocuments } from "@/lib/queries";
import { type DocumentModel, type IngestionStatus } from "@/lib/documents";

import { DeleteDocumentDialog } from "./DeleteDocumentDialog";
import { DocumentRow } from "./DocumentRow";

/** List container: owns loading/empty/error/populated states, the delete-confirm flow, and aria-live announcements. */
export function DocumentList() {
  const { data, isLoading, isError, error, refetch } = useDocuments();
  const docs = data?.documents ?? [];

  const del = useDeleteDocument();
  const [deleteTarget, setDeleteTarget] = useState<DocumentModel | null>(null);
  const removingId = del.isPending ? del.variables : null;

  const [announcement, setAnnouncement] = useState("");
  const prevStatuses = useRef<Map<string, IngestionStatus>>(new Map());

  useEffect(() => {
    const prev = prevStatuses.current;
    const next = new Map<string, IngestionStatus>();
    const messages: string[] = [];
    for (const doc of docs) {
      next.set(doc.id, doc.status);
      const before = prev.get(doc.id);
      if (before && before !== doc.status) {
        if (doc.status === "ready") messages.push(`${doc.filename} is ready.`);
        else if (doc.status === "failed") messages.push(`${doc.filename} failed to ingest.`);
      }
    }
    prevStatuses.current = next;
    if (messages.length) setAnnouncement(messages.join(" "));
  }, [docs]);

  const confirmDelete = () => {
    if (!deleteTarget) return;
    const name = deleteTarget.filename;
    del.mutate(deleteTarget.id, {
      onSuccess: () => {
        setAnnouncement(`Removed ${name}.`);
        setDeleteTarget(null);
      },
    });
  };

  const closeDialog = () => {
    if (del.isPending) return;
    del.reset();
    setDeleteTarget(null);
  };

  return (
    <div className="flex min-h-0 flex-col">
      <div aria-live="polite" className="sr-only">
        {announcement}
      </div>

      {isLoading ? (
        <ul className="flex flex-col">
          {[0, 1, 2, 3].map((i) => (
            <li key={i} className="border-b border-border px-3.5 py-2.5">
              <div className="skeleton mb-2 h-4 w-2/3" />
              <div className="skeleton h-3 w-2/5" />
            </li>
          ))}
        </ul>
      ) : isError ? (
        <div className="flex items-start gap-3 rounded-[var(--radius-md)] border border-[color-mix(in_oklab,var(--error)_45%,var(--border))] bg-error-tint px-3.5 py-3">
          <span
            aria-hidden="true"
            className="mt-px flex h-[18px] w-[18px] flex-none items-center justify-center rounded-full bg-error text-[12px] font-bold text-[var(--surface)]"
          >
            !
          </span>
          <div className="min-w-0">
            <div className="text-[13px] font-semibold text-ink">Couldn&apos;t load your corpus.</div>
            <p className="mb-2 mt-0.5 text-[13px] text-ink-muted">
              {error instanceof Error ? error.message : "The corpus service didn't respond."}
            </p>
            <button
              type="button"
              onClick={() => void refetch()}
              className="rounded-[var(--radius-sm)] border border-border bg-surface px-[9px] py-1 text-xs font-semibold text-ink hover:bg-surface-2"
            >
              Try again
            </button>
          </div>
        </div>
      ) : docs.length === 0 ? (
        <div className="pt-2">
          <EmptyState
            eyebrow="Corpus empty"
            title="Add documents for the research team to draw on."
          >
            Upload PDFs, Word files, or notes. Cerebro extracts, chunks, and embeds them so runs can
            cite your own sources next to the web.
          </EmptyState>
        </div>
      ) : (
        <ul className="flex flex-col border-t border-border">
          {docs.map((doc) => (
            <DocumentRow
              key={doc.id}
              doc={doc}
              isRemoving={removingId === doc.id}
              onRequestDelete={setDeleteTarget}
            />
          ))}
        </ul>
      )}

      <DeleteDocumentDialog
        document={deleteTarget}
        isDeleting={del.isPending}
        isError={del.isError}
        onConfirm={confirmDelete}
        onClose={closeDialog}
      />
    </div>
  );
}
