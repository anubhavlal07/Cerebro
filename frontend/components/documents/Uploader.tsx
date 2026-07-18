"use client";

import clsx from "clsx";
import { useRef, useState } from "react";

import { Button } from "@/components/ui/Button";
import { useUploadDocuments } from "@/lib/queries";
import { DROPZONE_HINT, UPLOAD_ACCEPT_ATTR, validateFiles } from "@/lib/documents";

/** Drag-drop zone + file picker + client-side validation. */
export function Uploader() {
  const upload = useUploadDocuments();
  const inputRef = useRef<HTMLInputElement>(null);
  const [dragOver, setDragOver] = useState(false);
  const [rejections, setRejections] = useState<string[]>([]);
  const [batchError, setBatchError] = useState<string | null>(null);
  const [failedBatch, setFailedBatch] = useState<File[] | null>(null);

  const send = (files: File[]) => {
    upload.mutate(files, {
      onError: () => setFailedBatch(files),
      onSuccess: () => setFailedBatch(null),
    });
  };

  const accept = (files: File[]) => {
    const { accepted, rejections: rej, batchError: batch } = validateFiles(files);
    setRejections(rej.map((r) => r.reason));
    setBatchError(batch);
    if (accepted.length > 0) send(accepted);
  };

  const onPick = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files) accept(Array.from(e.target.files));
    e.target.value = "";
  };

  const onDrop = (e: React.DragEvent) => {
    e.preventDefault();
    setDragOver(false);
    if (e.dataTransfer.files?.length) accept(Array.from(e.dataTransfer.files));
  };

  return (
    <div className="flex flex-col gap-2">
      <div
        onDragOver={(e) => {
          e.preventDefault();
          setDragOver(true);
        }}
        onDragLeave={() => setDragOver(false)}
        onDrop={onDrop}
        data-dragover={dragOver}
        className={clsx(
          "flex flex-col items-center gap-2 rounded-[var(--radius-md)] border border-dashed px-4 py-6 text-center transition-colors",
          dragOver
            ? "border-accent bg-accent-tint shadow-[0_0_0_3px_var(--ring)]"
            : "border-border-strong bg-surface-2 hover:border-accent hover:bg-accent-tint",
        )}
      >
        <input
          ref={inputRef}
          type="file"
          multiple
          accept={UPLOAD_ACCEPT_ATTR}
          onChange={onPick}
          className="sr-only"
          aria-label="Choose files to add to your corpus"
        />
        <p className="text-sm font-medium text-ink" aria-live="polite">
          {dragOver ? "Release to add to your corpus" : "Drop files here or choose files"}
        </p>
        <p className="font-mono text-[11px] text-ink-muted">{DROPZONE_HINT}</p>
        <Button variant="primary" onClick={() => inputRef.current?.click()} className="mt-0.5">
          {upload.isPending ? (
            <span
              className="mr-1.5 h-[7px] w-[7px] rounded-full bg-[var(--accent-fg)]"
              aria-hidden="true"
            />
          ) : null}
          Choose files
        </Button>
      </div>

      {batchError ? (
        <p className="font-mono text-[12px] leading-4 text-error">{batchError}</p>
      ) : null}
      {rejections.map((reason) => (
        <p key={reason} className="font-mono text-[12px] leading-4 text-error">
          {reason}
        </p>
      ))}

      {failedBatch ? (
        <div className="flex items-center justify-between gap-2 rounded-[var(--radius-sm)] border border-[color-mix(in_oklab,var(--error)_45%,var(--border))] bg-error-tint px-2.5 py-1.5">
          <span className="font-mono text-[12px] leading-4 text-error">Upload didn&apos;t finish.</span>
          <Button size="sm" variant="secondary" onClick={() => send(failedBatch)} disabled={upload.isPending}>
            Re-ingest
          </Button>
        </div>
      ) : null}
    </div>
  );
}
