"use client";

import { Pill } from "@/components/ui/Pill";
import type { Critique } from "@/lib/sse";

export function FinalReview({ report, critique }: { report: string; critique: Critique | null }) {
  return (
    <div className="flex flex-col gap-3">
      {critique ? (
        <div className="flex flex-col gap-1.5">
          <span className="eyebrow">verification</span>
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
          {critique.notes ? (
            <p className="text-[13px] leading-5 text-ink-muted">{critique.notes}</p>
          ) : null}
        </div>
      ) : null}
      <div className="flex flex-col gap-1.5">
        <span className="eyebrow">final report</span>
        <div className="field-value whitespace-pre-wrap leading-[19px]">{report}</div>
      </div>
    </div>
  );
}
