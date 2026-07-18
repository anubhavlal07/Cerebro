"use client";

import clsx from "clsx";
import { useEffect, useRef, useState } from "react";

import {
  isReadyStatus,
  scopeClause,
  type DocumentModel,
  type ScopeChoice,
} from "@/lib/documents";

import { useSourcesDrawer } from "./SourcesDrawer";

const OPTIONS: { value: ScopeChoice; label: string; needsDocs: boolean }[] = [
  { value: "web-docs", label: "Web + your documents", needsDocs: true },
  { value: "docs-only", label: "Your documents only", needsDocs: true },
  { value: "web-only", label: "Web only", needsDocs: false },
];

/** Run-scoping control: mono meta line opening a popover of three radio options. */
export function SourceScope({
  value,
  onChange,
  documents,
  busy,
}: {
  value: ScopeChoice;
  onChange: (scope: ScopeChoice) => void;
  documents: DocumentModel[];
  busy: boolean;
}) {
  const { open: openDrawer } = useSourcesDrawer();
  const [open, setOpen] = useState(false);
  const rootRef = useRef<HTMLDivElement>(null);

  const readyCount = documents.filter((d) => isReadyStatus(d.status)).length;
  const hasReady = readyCount > 0;
  const corpusEmpty = documents.length === 0;
  const shownValue: ScopeChoice = hasReady ? value : "web-only";

  useEffect(() => {
    if (!open) return;
    const onDoc = (e: MouseEvent) => {
      if (rootRef.current && !rootRef.current.contains(e.target as Node)) setOpen(false);
    };
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") setOpen(false);
    };
    document.addEventListener("mousedown", onDoc);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("mousedown", onDoc);
      document.removeEventListener("keydown", onKey);
    };
  }, [open]);

  const clause = scopeClause(shownValue, readyCount);

  if (corpusEmpty) {
    return (
      <div className="flex items-center gap-1.5 font-mono text-[12px] leading-4 text-ink-muted">
        <span>Research using: web only</span>
        {!busy ? (
          <button
            type="button"
            onClick={openDrawer}
            className="rounded-[var(--radius-sm)] text-accent hover:underline"
          >
            Add yours
          </button>
        ) : null}
      </div>
    );
  }

  if (busy) {
    return <span className="font-mono text-[12px] leading-4 text-ink-muted">{clause}</span>;
  }

  const select = (scope: ScopeChoice) => {
    onChange(scope);
    setOpen(false);
  };

  return (
    <div ref={rootRef} className="relative">
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        aria-haspopup="true"
        aria-expanded={open}
        className="flex items-center gap-1 rounded-[var(--radius-sm)] px-1 py-0.5 font-mono text-[12px] leading-4 text-ink-muted hover:text-ink"
      >
        <span>
          Research using:{" "}
          <span className="text-ink">{clause.replace("Research using: ", "")}</span>
        </span>
        <span aria-hidden="true" className="text-ink-muted">
          v
        </span>
      </button>

      {open ? (
        <div className="absolute bottom-full left-0 z-30 mb-1 w-64 rounded-[var(--radius-md)] border border-border bg-surface p-1.5 shadow-lg [box-shadow:inset_0_1px_0_0_var(--glass-hi),var(--elevation-lg)] max-lg:fixed max-lg:inset-x-3 max-lg:bottom-3 max-lg:top-auto max-lg:mb-0 max-lg:w-auto">
          <fieldset className="flex flex-col gap-0.5" aria-label="Research scope">
            {OPTIONS.map((opt) => {
              const disabled = opt.needsDocs && !hasReady;
              return (
                <label
                  key={opt.value}
                  className={clsx(
                    "flex cursor-pointer items-center gap-2 rounded-[var(--radius-sm)] px-2 py-1.5 text-[13px]",
                    disabled ? "cursor-not-allowed text-ink-muted opacity-60" : "text-ink hover:bg-surface-2",
                  )}
                >
                  <input
                    type="radio"
                    name="source-scope"
                    className="accent-[var(--accent)]"
                    checked={shownValue === opt.value}
                    disabled={disabled}
                    onChange={() => select(opt.value)}
                  />
                  {opt.label}
                </label>
              );
            })}
          </fieldset>
          {!hasReady ? (
            <p className="px-2 pb-1 pt-0.5 font-mono text-[11px] text-ink-muted">
              No ready documents yet.
            </p>
          ) : null}
          <div className="mt-1 border-t border-border px-2 pb-0.5 pt-1.5">
            <button
              type="button"
              onClick={() => {
                setOpen(false);
                openDrawer();
              }}
              className="rounded-[var(--radius-sm)] font-mono text-[11px] text-accent hover:underline"
            >
              Manage corpus
            </button>
          </div>
        </div>
      ) : null}
    </div>
  );
}
