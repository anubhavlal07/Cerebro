"use client";

import { useEffect, useRef, useState } from "react";

import { Button } from "@/components/ui/Button";
import type { ResumeRequest } from "@/lib/client";
import { shortCheckpointId } from "@/lib/graph-model";
import {
  asDraftPayload,
  asFinalPayload,
  asPlanPayload,
  type InterruptEvent,
  type SubQuestion,
} from "@/lib/sse";

import { DraftEditor } from "./DraftEditor";
import { FinalReview } from "./FinalReview";
import { PlanEditor } from "./PlanEditor";

const COPY: Record<InterruptEvent["kind"], { title: string; why: string }> = {
  plan: {
    title: "Approve the research plan",
    why: "The planner broke your question into sub-questions. Review, edit, or approve them before the team starts.",
  },
  draft: {
    title: "Review the draft report",
    why: "The synthesizer drafted a report from the findings. Edit it or approve it to send for verification.",
  },
  final: {
    title: "Approve the final report",
    why: "Verification is complete. Approve to finish, or request changes to send it back for another pass.",
  },
};

export function HitlCard({
  interrupt,
  checkpointId,
  busy,
  onResume,
}: {
  interrupt: InterruptEvent;
  checkpointId: string | null;
  busy: boolean;
  onResume: (request: ResumeRequest) => void;
}) {
  const [editing, setEditing] = useState(false);
  const [plan, setPlan] = useState<SubQuestion[]>(() =>
    interrupt.kind === "plan" ? asPlanPayload(interrupt).plan : [],
  );
  const [draft, setDraft] = useState<string>(() =>
    interrupt.kind === "draft" ? asDraftPayload(interrupt).draft : "",
  );

  // On a stacked/narrow layout the control column sits below the fold, so bring the
  // approval card into view whenever a new gate appears — the run has paused for the
  // human and the action buttons must be reachable without hunting for them.
  const cardRef = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    cardRef.current?.scrollIntoView({ behavior: reduce ? "auto" : "smooth", block: "nearest" });
  }, []);

  const copy = COPY[interrupt.kind];
  const idLine = `${shortCheckpointId(checkpointId ?? "unknown")} · node.${interrupt.node}`;

  const approveEdited = () => {
    if (interrupt.kind === "plan") onResume({ action: "edit", plan });
    else if (interrupt.kind === "draft") onResume({ action: "edit", draft });
    else onResume({ action: "approve" });
  };

  return (
    <div
      ref={cardRef}
      className="hitl-card overflow-hidden rounded-[var(--radius-lg)] bg-surface shadow-md scroll-mt-3"
    >
      <div className="px-3.5 pb-2.5 pt-3">
        <div className="flex items-center gap-[7px]">
          <span className="h-[7px] w-[7px] rounded-full bg-interrupt" aria-hidden="true" />
          <span className="font-mono text-[11px] font-semibold uppercase tracking-[0.09em] text-accent">
            needs you
          </span>
          <span className="ml-auto font-mono text-[11px] text-ink-muted">{idLine}</span>
        </div>
        <h3 className="mb-0.5 mt-2 text-[15px] font-semibold tracking-[-0.01em] text-ink">
          {copy.title}
        </h3>
        <p className="text-[13px] leading-5 text-ink-muted">{copy.why}</p>
      </div>

      <div className="max-h-[min(52vh,520px)] overflow-auto px-3.5 pb-3">
        {interrupt.kind === "plan" ? (
          <PlanEditor plan={plan} editing={editing} onChange={setPlan} />
        ) : interrupt.kind === "draft" ? (
          <DraftEditor draft={draft} editing={editing} onChange={setDraft} />
        ) : (
          <FinalReview
            report={asFinalPayload(interrupt).report}
            critique={asFinalPayload(interrupt).critique}
          />
        )}
      </div>

      <div className="flex flex-wrap gap-2 border-t border-border bg-[color-mix(in_oklab,var(--surface)_55%,var(--canvas))] px-3.5 py-3">
        {interrupt.kind === "final" ? (
          <>
            <Button variant="primary" disabled={busy} onClick={() => onResume({ action: "approve" })}>
              Approve
            </Button>
            <Button
              variant="secondary"
              disabled={busy}
              onClick={() => onResume({ action: "request_changes" })}
            >
              Request changes
            </Button>
          </>
        ) : editing ? (
          <>
            <Button variant="primary" disabled={busy} onClick={approveEdited}>
              Approve edits
            </Button>
            <Button variant="secondary" disabled={busy} onClick={() => onResume({ action: "approve" })}>
              Approve as-is
            </Button>
            <Button variant="ghost" disabled={busy} onClick={() => onResume({ action: "reject" })}>
              Reject
            </Button>
          </>
        ) : (
          <>
            <Button variant="primary" disabled={busy} onClick={() => onResume({ action: "approve" })}>
              Approve
            </Button>
            <Button variant="secondary" disabled={busy} onClick={() => setEditing(true)}>
              Edit &amp; Approve
            </Button>
            <Button variant="ghost" disabled={busy} onClick={() => onResume({ action: "reject" })}>
              Reject
            </Button>
          </>
        )}
      </div>
    </div>
  );
}
