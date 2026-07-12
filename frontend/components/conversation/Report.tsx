"use client";

import { Children, isValidElement, useMemo, type ReactNode } from "react";
import Markdown from "react-markdown";
import type { Components } from "react-markdown";
import remarkGfm from "remark-gfm";

import type { Critique, Finding } from "@/lib/sse";

interface ReportProps {
  reportText: string;
  findings: Finding[];
  critique: Critique | null;
  isStreaming: boolean;
  metaLabel: string;
  onCite: (n: number) => void;
}

const CITE_RE = /\[(\d+)\]/g;

/** Turn string segments like "…work [3]." into clickable accent superscripts. */
function injectCitations(children: ReactNode, onCite: (n: number) => void): ReactNode {
  return Children.map(children, (child) => {
    if (typeof child !== "string") return child;
    const parts: ReactNode[] = [];
    let last = 0;
    let match: RegExpExecArray | null;
    CITE_RE.lastIndex = 0;
    while ((match = CITE_RE.exec(child)) !== null) {
      const n = Number(match[1]);
      if (match.index > last) parts.push(child.slice(last, match.index));
      parts.push(
        <button
          key={`${match.index}-${n}`}
          type="button"
          className="report-cite"
          onClick={() => onCite(n)}
          aria-label={`Jump to source ${n}`}
        >
          [{n}]
        </button>,
      );
      last = match.index + match[0].length;
    }
    if (last < child.length) parts.push(child.slice(last));
    return parts.length ? parts : child;
  });
}

function splitTitle(text: string): { title: string | null; body: string } {
  const trimmed = text.replace(/^\s+/, "");
  if (trimmed.startsWith("# ")) {
    const nl = trimmed.indexOf("\n");
    if (nl === -1) return { title: trimmed.slice(2).trim(), body: "" };
    return { title: trimmed.slice(2, nl).trim(), body: trimmed.slice(nl + 1) };
  }
  return { title: null, body: text };
}

export function Report({ reportText, isStreaming, metaLabel, onCite }: ReportProps) {
  const { title, body } = useMemo(() => splitTitle(reportText), [reportText]);

  const components = useMemo<Components>(
    () => ({
      p: ({ children }) => <p>{injectCitations(children, onCite)}</p>,
      li: ({ children }) => <li>{injectCitations(children, onCite)}</li>,
      // Report headings render through the .report-prose scale; drop any
      // duplicate top-level h1 (we render the title ourselves).
      h1: ({ children }) => <h2>{children}</h2>,
      a: ({ children, href }) => {
        if (!isValidElement(children) && typeof children === "string" && /^\d+$/.test(children.trim())) {
          return (
            <button type="button" className="report-cite" onClick={() => onCite(Number(children))}>
              [{children}]
            </button>
          );
        }
        return (
          <a href={href} target="_blank" rel="noreferrer">
            {children}
          </a>
        );
      },
    }),
    [onCite],
  );

  return (
    <div className="rounded-[var(--radius-md)] border border-border bg-surface px-5 py-[18px]">
      {title ? (
        <h1 className="report-prose mb-1 !text-[22px] font-semibold leading-7 tracking-[-0.01em]">
          {title}
        </h1>
      ) : null}
      <div className="mb-3.5 font-mono text-[11px] text-ink-muted">{metaLabel}</div>
      <div className="report-prose">
        <Markdown remarkPlugins={[remarkGfm]} components={components}>
          {body}
        </Markdown>
        {isStreaming ? <span className="stream-caret" aria-hidden="true" /> : null}
      </div>
    </div>
  );
}
