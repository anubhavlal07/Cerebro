"use client";

import { useState } from "react";

import { SourceScope } from "@/components/documents/SourceScope";
import { Button } from "@/components/ui/Button";
import { isReadyStatus, scopeToDocumentIds, type ScopeChoice } from "@/lib/documents";
import { useDocuments } from "@/lib/queries";

const EXAMPLES = [
  "Is intermittent fasting actually good for you?",
  "Do electric cars really help the environment?",
  "How much sleep do adults actually need?",
  "Does working from home make people more productive?",
];

export function QuestionComposer({
  onSubmit,
  busy,
  compact = false,
  scope,
  onScopeChange,
}: {
  onSubmit: (question: string, documentIds: string[] | null) => void;
  busy: boolean;
  compact?: boolean;
  scope: ScopeChoice;
  onScopeChange: (scope: ScopeChoice) => void;
}) {
  const [value, setValue] = useState("");
  const { data } = useDocuments();
  const documents = data?.documents ?? [];

  const resolveDocumentIds = (): string[] | null =>
    scopeToDocumentIds(
      scope,
      documents.filter((d) => isReadyStatus(d.status)).map((d) => d.id),
    );

  const run = (question: string) => {
    const q = question.trim();
    if (!q || busy) return;
    onSubmit(q, resolveDocumentIds());
  };

  const submit = () => {
    run(value);
    setValue("");
  };

  return (
    <div className="flex flex-col gap-3">
      <div className="rounded-[var(--radius-md)] border border-border bg-surface-2 focus-within:border-accent focus-within:shadow-[0_0_0_3px_var(--ring)]">
        <textarea
          value={value}
          onChange={(e) => setValue(e.target.value)}
          onKeyDown={(e) => {
            if ((e.metaKey || e.ctrlKey) && e.key === "Enter") {
              e.preventDefault();
              submit();
            }
          }}
          rows={compact ? 2 : 3}
          placeholder="Ask a research question…"
          aria-label="Research question"
          className="w-full resize-none bg-transparent px-3 py-2.5 text-sm text-ink outline-none placeholder:text-ink-muted"
        />
        <div className="flex items-center justify-between gap-3 border-t border-border px-3 py-2">
          <SourceScope
            value={scope}
            onChange={onScopeChange}
            documents={documents}
            busy={busy}
          />
          <div className="flex flex-none items-center gap-3">
            <span className="hidden font-mono text-[11px] text-ink-muted sm:inline">
              ⌘/Ctrl + ↵ to run
            </span>
            <Button variant="primary" onClick={submit} disabled={busy || !value.trim()}>
              {busy ? "Running…" : "Start research"}
            </Button>
          </div>
        </div>
      </div>

      {!compact ? (
        <div className="flex flex-col gap-1.5">
          <span className="eyebrow">Try one</span>
          <div className="flex flex-wrap gap-2">
            {EXAMPLES.map((q) => (
              <button
                key={q}
                type="button"
                disabled={busy}
                onClick={() => run(q)}
                className="rounded-[var(--radius-sm)] border border-border bg-surface px-2.5 py-1.5 text-left text-[13px] text-ink transition-colors hover:border-accent hover:bg-surface-2 disabled:cursor-not-allowed disabled:opacity-50"
              >
                {q}
              </button>
            ))}
          </div>
        </div>
      ) : null}
    </div>
  );
}
