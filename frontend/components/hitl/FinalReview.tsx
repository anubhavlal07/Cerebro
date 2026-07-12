"use client";

import { Pill } from "@/components/ui/Pill";
import type { Critique } from "@/lib/sse";

export function FinalReview({ report, critique }: { report: string; critique: Critique | null }) {
  return (
    <div className="flex flex-col gap-2.5">
      {critique ? (
        <div className="flex items-center gap-2">
          <Pill tone={critique.verdict === "pass" ? "done" : "running"}>
            {critique.verdict === "pass" ? "critique passed" : "revision suggested"}
          </Pill>
          {critique.unsupported_claims && critique.unsupported_claims.length > 0 ? (
            <span className="font-mono text-[11px] text-ink-muted">
              {critique.unsupported_claims.length} flagged
            </span>
          ) : null}
        </div>
      ) : null}
      {critique?.notes ? <p className="text-[13px] leading-5 text-ink-muted">{critique.notes}</p> : null}
      <div className="field-value max-h-72 overflow-auto whitespace-pre-wrap">{report}</div>
    </div>
  );
}
