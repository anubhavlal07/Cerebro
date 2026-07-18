"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import { Pill, type PillTone } from "@/components/ui/Pill";
import { RegionHead } from "@/components/ui/RegionHead";
import { reportDownloadUrl } from "@/lib/client";
import type { ScopeChoice } from "@/lib/documents";
import type { ResearchRun } from "@/lib/useResearchRun";

import { Findings } from "./Findings";
import { NarrationLog } from "./NarrationLog";
import { QuestionComposer } from "./QuestionComposer";
import { Report } from "./Report";

function conversationStatus(run: ResearchRun): { tone: PillTone; label: string } {
  if (run.error) return { tone: "error", label: "error" };
  if (run.isStreamingReport) return { tone: "running", label: "streaming" };
  if (run.phase === "awaiting") return { tone: "interrupt", label: "paused" };
  if (run.phase === "running") return { tone: "running", label: "working" };
  if (run.phase === "done") return { tone: "done", label: "final" };
  return { tone: "idle", label: "idle" };
}

function reportMeta(run: ResearchRun): string {
  const total = run.findings.length;
  const verified = run.critique
    ? Math.max(0, total - (run.critique.unsupported_claims?.length ?? 0))
    : run.findings.filter((f) => f.confidence >= 0.66).length;
  let word = "draft";
  if (run.isStreamingReport) word = "streaming";
  else if (run.phase === "awaiting" && run.interrupt?.kind === "final") word = "final review";
  else if (run.phase === "done") word = "final";
  const base = `${word} · ${total} sources · verified ${verified}/${total}`;
  const corpus = run.findings.filter((f) => f.source_type === "corpus").length;
  return corpus > 0 ? `${base} · ${corpus} from your docs` : base;
}

export function Conversation({ run }: { run: ResearchRun }) {
  const [highlighted, setHighlighted] = useState<number | null>(null);
  const [scope, setScope] = useState<ScopeChoice>("web-docs");
  const clearRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  const onCite = useCallback((n: number) => {
    setHighlighted(n);
    document.getElementById(`finding-${n}`)?.scrollIntoView({ behavior: "smooth", block: "center" });
    if (clearRef.current) clearTimeout(clearRef.current);
    clearRef.current = setTimeout(() => setHighlighted(null), 2200);
  }, []);

  useEffect(() => () => (clearRef.current ? clearTimeout(clearRef.current) : undefined), []);

  const status = useMemo(() => conversationStatus(run), [run]);
  const hasRun = run.question !== null;
  const showReport = run.reportText.length > 0;

  return (
    <section className="flex min-h-0 min-w-0 flex-1 flex-col bg-surface">
      <RegionHead label="Conversation">
        <Pill tone={status.tone}>{status.label}</Pill>
      </RegionHead>

      <div className="min-h-0 flex-1 overflow-auto p-3.5">
        {!hasRun ? (
          <div className="mx-auto flex min-h-full max-w-xl flex-col justify-center gap-8 py-10">
            <div className="flex flex-col gap-4">
              <span className="eyebrow">Deep research agent</span>
              <h1 className="text-3xl font-semibold leading-[1.08] tracking-[-0.02em] text-ink sm:text-4xl">
                An instrument for thinking.
              </h1>
              <p className="max-w-[46ch] text-md leading-7 text-ink-muted">
                Ask a question. Cerebro plans the work, sends a team of specialist agents to
                gather evidence, and drafts a cited report — pausing for your approval at every
                gate.
              </p>
            </div>
            <QuestionComposer
              onSubmit={run.start}
              busy={run.isBusy}
              scope={scope}
              onScopeChange={setScope}
            />
          </div>
        ) : (
          <div className="mx-auto flex max-w-2xl flex-col gap-4">
            <div>
              <div className="mb-1 font-mono text-[11px] uppercase tracking-[0.06em] text-ink-muted">
                You
              </div>
              <div className="rounded-[var(--radius-md)] border border-border bg-surface-2 px-3 py-2.5 text-sm text-ink">
                {run.question}
              </div>
            </div>

            {run.error ? (
              <div className="flex items-start gap-3 rounded-[var(--radius-md)] border border-[color-mix(in_oklab,var(--error)_45%,var(--border))] bg-error-tint px-3.5 py-3">
                <span
                  aria-hidden="true"
                  className="mt-px flex h-[18px] w-[18px] flex-none items-center justify-center rounded-full bg-error text-[12px] font-bold text-[var(--surface)]"
                >
                  !
                </span>
                <div className="min-w-0">
                  <div className="text-[13px] font-semibold text-ink">The run stopped</div>
                  <p className="mb-2 mt-0.5 text-[13px] text-ink-muted">{run.error}</p>
                  <button
                    type="button"
                    onClick={() => run.question && run.start(run.question)}
                    className="rounded-[var(--radius-sm)] border border-border bg-surface px-[9px] py-1 text-xs font-semibold text-ink hover:bg-surface-2"
                  >
                    Run it again
                  </button>
                </div>
              </div>
            ) : null}

            <NarrationLog entries={run.narration} />

            {showReport ? (
              <div>
                <div className="mb-1 flex items-center justify-between gap-2">
                  <span className="font-mono text-[11px] uppercase tracking-[0.06em] text-ink-muted">
                    Cerebro · report
                  </span>
                  {run.threadId && !run.isStreamingReport ? (
                    <div className="flex items-center gap-1.5">
                      <span className="font-mono text-[10px] uppercase tracking-[0.08em] text-ink-muted">
                        Download
                      </span>
                      <a
                        href={reportDownloadUrl(run.threadId, "pdf")}
                        download
                        className="rounded-[var(--radius-sm)] border border-border bg-surface px-2 py-1 text-[11px] font-semibold text-ink transition-colors hover:border-accent hover:bg-surface-2"
                      >
                        PDF
                      </a>
                      <a
                        href={reportDownloadUrl(run.threadId, "docx")}
                        download
                        className="rounded-[var(--radius-sm)] border border-border bg-surface px-2 py-1 text-[11px] font-semibold text-ink transition-colors hover:border-accent hover:bg-surface-2"
                      >
                        Word
                      </a>
                    </div>
                  ) : null}
                </div>
                <Report
                  reportText={run.reportText}
                  findings={run.findings}
                  critique={run.critique}
                  isStreaming={run.isStreamingReport}
                  metaLabel={reportMeta(run)}
                  onCite={onCite}
                />
                <Findings findings={run.findings} highlighted={highlighted} />
              </div>
            ) : run.phase === "running" ? (
              <div className="rounded-[var(--radius-md)] border border-border bg-surface px-5 py-[18px]">
                <div className="mb-2.5">
                  <Pill tone="running">planning the run</Pill>
                </div>
                <div className="skeleton mb-2.5 w-3/5" />
                <div className="skeleton mb-2.5 w-11/12" />
                <div className="skeleton w-4/5" />
              </div>
            ) : null}

            {(run.phase === "done" || run.phase === "error") && (
              <div className="border-t border-border pt-4">
                <QuestionComposer
                  onSubmit={run.start}
                  busy={run.isBusy}
                  compact
                  scope={scope}
                  onScopeChange={setScope}
                />
              </div>
            )}
          </div>
        )}
      </div>
    </section>
  );
}
