"use client";

import { Button } from "@/components/ui/Button";
import type { SubQuestion } from "@/lib/sse";

const SPECIALISTS: SubQuestion["specialist"][] = ["web", "academic"];

function newId(): string {
  return `sq_${Math.random().toString(16).slice(2, 10)}`;
}

export function PlanEditor({
  plan,
  editing,
  onChange,
}: {
  plan: SubQuestion[];
  editing: boolean;
  onChange: (plan: SubQuestion[]) => void;
}) {
  const update = (i: number, patch: Partial<SubQuestion>) => {
    onChange(plan.map((sq, idx) => (idx === i ? { ...sq, ...patch } : sq)));
  };
  const remove = (i: number) => onChange(plan.filter((_, idx) => idx !== i));
  const add = () =>
    onChange([...plan, { id: newId(), question: "", rationale: "", specialist: "web" }]);

  if (!editing) {
    return (
      <div className="flex flex-col gap-2">
        {plan.map((sq, i) => (
          <div key={sq.id} className="field-value">
            <div className="flex items-baseline gap-2">
              <span className="shrink-0 font-semibold text-accent">{i + 1}</span>
              <span className="flex-1 text-ink">{sq.question}</span>
              <span className="shrink-0 rounded-[var(--radius-xs)] bg-surface-3 px-1.5 py-0.5 text-[10px] uppercase tracking-[0.06em] text-ink-muted">
                {sq.specialist}
              </span>
            </div>
            {sq.rationale ? (
              <div className="mt-1.5 border-t border-border pl-4 pt-1.5 text-ink-muted">
                {sq.rationale}
              </div>
            ) : null}
          </div>
        ))}
      </div>
    );
  }

  return (
    <div className="flex flex-col gap-3">
      {plan.map((sq, i) => (
        <div
          key={sq.id}
          className="rounded-[var(--radius-md)] border border-border bg-surface-2 p-2.5"
        >
          <div className="mb-2 flex items-center justify-between">
            <span className="eyebrow">sub-question {i + 1}</span>
            <button
              type="button"
              onClick={() => remove(i)}
              className="font-mono text-[11px] text-ink-muted transition-colors hover:text-error"
            >
              remove
            </button>
          </div>
          <textarea
            value={sq.question}
            onChange={(e) => update(i, { question: e.target.value })}
            rows={2}
            aria-label={`Sub-question ${i + 1}`}
            className="field-value is-editing mb-1.5 w-full resize-none"
          />
          <input
            value={sq.rationale}
            onChange={(e) => update(i, { rationale: e.target.value })}
            placeholder="rationale"
            aria-label={`Rationale ${i + 1}`}
            className="field-value is-editing mb-2 w-full"
          />
          <label className="flex items-center gap-2 font-mono text-[11px] uppercase tracking-[0.06em] text-ink-muted">
            specialist
            <select
              value={sq.specialist}
              onChange={(e) => update(i, { specialist: e.target.value as SubQuestion["specialist"] })}
              className="rounded-[var(--radius-sm)] border border-border bg-surface px-2 py-1 font-mono text-[11px] normal-case tracking-normal text-ink"
            >
              {SPECIALISTS.map((s) => (
                <option key={s} value={s}>
                  {s}
                </option>
              ))}
            </select>
          </label>
        </div>
      ))}
      <Button size="sm" variant="secondary" onClick={add} className="self-start">
        + Add sub-question
      </Button>
    </div>
  );
}
