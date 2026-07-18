"use client";

import { createContext, useCallback, useContext, useEffect, useRef, useState } from "react";

import { Button } from "@/components/ui/Button";
import { EmptyState } from "@/components/ui/EmptyState";
import { Pill } from "@/components/ui/Pill";
import type { PersistedRun } from "@/lib/runStorage";
import { useRunHistory } from "@/lib/useRunHistory";

import { HistoryRow } from "./HistoryRow";

interface DrawerCtx {
  isOpen: boolean;
  open: () => void;
  close: () => void;
}
const HistoryDrawerContext = createContext<DrawerCtx | null>(null);

export function useHistoryDrawer(): DrawerCtx {
  const ctx = useContext(HistoryDrawerContext);
  if (!ctx) throw new Error("useHistoryDrawer must be used within <HistoryDrawerProvider>");
  return ctx;
}

export function HistoryDrawerProvider({
  onReopen,
  children,
}: {
  onReopen: (run: PersistedRun) => void;
  children: React.ReactNode;
}) {
  const [isOpen, setIsOpen] = useState(false);
  const triggerRef = useRef<HTMLElement | null>(null);

  const open = useCallback(() => {
    triggerRef.current = document.activeElement as HTMLElement | null;
    setIsOpen(true);
  }, []);
  const close = useCallback(() => {
    setIsOpen(false);
    triggerRef.current?.focus?.();
  }, []);

  return (
    <HistoryDrawerContext.Provider value={{ isOpen, open, close }}>
      {children}
      <HistoryDrawer open={isOpen} onClose={close} onReopen={onReopen} />
    </HistoryDrawerContext.Provider>
  );
}

const FOCUSABLE =
  'a[href],button:not([disabled]),textarea:not([disabled]),input:not([disabled]),select:not([disabled]),[tabindex]:not([tabindex="-1"])';

function HistoryDrawer({
  open,
  onClose,
  onReopen,
}: {
  open: boolean;
  onClose: () => void;
  onReopen: (run: PersistedRun) => void;
}) {
  const panelRef = useRef<HTMLDivElement>(null);
  const closeRef = useRef<HTMLButtonElement>(null);
  const [render, setRender] = useState(open);
  const [shown, setShown] = useState(false);

  const { runs, remove, clear } = useRunHistory();

  useEffect(() => {
    if (open) {
      setRender(true);
      const id = requestAnimationFrame(() => setShown(true));
      return () => cancelAnimationFrame(id);
    }
    setShown(false);
    const t = setTimeout(() => setRender(false), 200);
    return () => clearTimeout(t);
  }, [open]);

  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        onClose();
        return;
      }
      if (e.key !== "Tab") return;
      const panel = panelRef.current;
      if (!panel) return;
      const focusable = Array.from(panel.querySelectorAll<HTMLElement>(FOCUSABLE));
      if (focusable.length === 0) return;
      const first = focusable[0];
      const last = focusable[focusable.length - 1];
      const active = document.activeElement as HTMLElement | null;
      if (e.shiftKey && active === first) {
        e.preventDefault();
        last.focus();
      } else if (!e.shiftKey && active === last) {
        e.preventDefault();
        first.focus();
      }
    };
    document.addEventListener("keydown", onKey);
    closeRef.current?.focus();
    return () => document.removeEventListener("keydown", onKey);
  }, [open, onClose]);

  const reopen = (run: PersistedRun) => {
    onReopen(run);
    onClose();
  };

  if (!render) return null;

  return (
    <div className="fixed inset-0 z-50">
      <div
        onMouseDown={onClose}
        className={
          "absolute inset-0 bg-[color-mix(in_oklab,var(--ink)_38%,transparent)] backdrop-blur-sm transition-opacity duration-[var(--duration-base)] " +
          (shown ? "opacity-100" : "opacity-0")
        }
      />

      <div
        ref={panelRef}
        role="dialog"
        aria-modal="true"
        aria-label="Saved run history"
        className={
          "absolute right-0 top-[56px] bottom-0 flex w-[min(440px,92vw)] flex-col border-l border-border bg-surface shadow-lg [box-shadow:inset_1px_1px_0_0_var(--glass-hi),var(--elevation-lg)] transition-transform duration-[var(--duration-base)] ease-[cubic-bezier(0,0,0.2,1)] max-lg:w-full " +
          (shown ? "translate-x-0" : "translate-x-full")
        }
      >
        <div className="flex flex-none items-center gap-2 border-b border-border bg-[color-mix(in_oklab,var(--surface)_60%,var(--canvas))] px-3.5 py-2.5">
          <span className="eyebrow">Run history</span>
          <span className="ml-auto flex items-center gap-2">
            <Pill tone="idle">{`${runs.length} saved`}</Pill>
            <Button ref={closeRef} size="sm" variant="secondary" onClick={onClose}>
              Close
            </Button>
          </span>
        </div>

        <div className="flex min-h-0 flex-1 flex-col gap-2.5 overflow-auto p-3.5">
          {runs.length === 0 ? (
            <EmptyState eyebrow="Nothing saved yet" title="Your runs are kept on this device">
              Every run autosaves here as it works. Reopen one to pick up its report, findings, and
              graph state — even after a reload.
            </EmptyState>
          ) : (
            runs.map((run) => (
              <HistoryRow
                key={run.threadId}
                run={run}
                onReopen={() => reopen(run)}
                onDelete={() => remove(run.threadId)}
              />
            ))
          )}
        </div>

        {runs.length > 0 ? (
          <div className="flex flex-none items-center justify-between gap-2 border-t border-border bg-[color-mix(in_oklab,var(--surface)_55%,var(--canvas))] px-3.5 py-3">
            <span className="font-mono text-[11px] text-ink-faint">Saved on this device</span>
            <Button size="sm" variant="danger" onClick={clear}>
              Clear all
            </Button>
          </div>
        ) : null}
      </div>
    </div>
  );
}
