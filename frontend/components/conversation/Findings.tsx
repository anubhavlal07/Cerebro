"use client";

import clsx from "clsx";

import { CorpusSourceBadge } from "@/components/documents/CorpusSourceBadge";
import { Pill, type PillTone } from "@/components/ui/Pill";
import { corpusLocator } from "@/lib/documents";
import type { Finding } from "@/lib/sse";

function confidenceTone(confidence: number): { tone: PillTone; label: string } {
  if (confidence >= 0.66) return { tone: "done", label: "verified" };
  if (confidence >= 0.4) return { tone: "running", label: "partial" };
  return { tone: "idle", label: "low" };
}

export function Findings({
  findings,
  highlighted,
}: {
  findings: Finding[];
  highlighted: number | null;
}) {
  if (findings.length === 0) return null;

  return (
    <div className="mt-3.5 border-t border-border pt-3">
      <div className="eyebrow mb-2">
        Sources · {findings.length}
      </div>
      <ol className="flex flex-col gap-1.5">
        {findings.map((f, i) => {
          const n = i + 1;
          const { tone, label } = confidenceTone(f.confidence);
          const isHot = highlighted === n;
          const isCorpus = f.source_type === "corpus";
          const secondary = isCorpus ? corpusLocator(f) : f.source;
          return (
            <li
              key={f.id}
              id={`finding-${n}`}
              className={clsx(
                "flex items-start gap-2 rounded-[var(--radius-sm)] px-1.5 py-1 font-mono text-xs leading-5 transition-colors",
                isHot && "bg-[color-mix(in_oklab,var(--running)_22%,transparent)]",
              )}
            >
              <span className="shrink-0 text-accent">[{n}]</span>
              <span className="min-w-0 flex-1">
                <span className="block truncate text-ink" title={f.title}>
                  {f.title}
                </span>
                <span className="block truncate text-ink-muted" title={secondary}>
                  {secondary}
                </span>
              </span>
              <CorpusSourceBadge kind={f.source_type} className="mt-0.5 shrink-0" />
              <Pill tone={tone} className="mt-0.5 shrink-0">
                {label} · {(f.confidence * 100).toFixed(0)}%
              </Pill>
            </li>
          );
        })}
      </ol>
    </div>
  );
}
