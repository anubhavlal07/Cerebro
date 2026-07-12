"use client";

import { useState } from "react";

import { Button } from "@/components/ui/Button";

const EXAMPLES = [
  "How does speculative decoding speed up LLM inference?",
  "What are the trade-offs of GraphRAG vs. vanilla RAG?",
  "How do rotary position embeddings work?",
  "When does FlashAttention-2 beat PagedAttention for long-context serving?",
];

export function QuestionComposer({
  onSubmit,
  busy,
  compact = false,
}: {
  onSubmit: (question: string) => void;
  busy: boolean;
  compact?: boolean;
}) {
  const [value, setValue] = useState("");

  const submit = () => {
    const q = value.trim();
    if (!q || busy) return;
    onSubmit(q);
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
        <div className="flex items-center justify-between border-t border-border px-3 py-2">
          <span className="font-mono text-[11px] text-ink-muted">⌘/Ctrl + ↵ to run</span>
          <Button variant="primary" onClick={submit} disabled={busy || !value.trim()}>
            {busy ? "Running…" : "Start research"}
          </Button>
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
                onClick={() => onSubmit(q)}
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
