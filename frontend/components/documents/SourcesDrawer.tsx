"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useRef,
  useState,
} from "react";

import { Button } from "@/components/ui/Button";
import { Pill } from "@/components/ui/Pill";
import { useDocuments } from "@/lib/queries";
import { summarizeCorpus } from "@/lib/documents";

import { DocumentList } from "./DocumentList";
import { Uploader } from "./Uploader";

interface DrawerCtx {
  isOpen: boolean;
  open: () => void;
  close: () => void;
}
const SourcesDrawerContext = createContext<DrawerCtx | null>(null);

export function useSourcesDrawer(): DrawerCtx {
  const ctx = useContext(SourcesDrawerContext);
  if (!ctx) throw new Error("useSourcesDrawer must be used within <SourcesDrawerProvider>");
  return ctx;
}

export function SourcesDrawerProvider({ children }: { children: React.ReactNode }) {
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
    <SourcesDrawerContext.Provider value={{ isOpen, open, close }}>
      {children}
      <SourcesDrawer open={isOpen} onClose={close} />
    </SourcesDrawerContext.Provider>
  );
}

const FOCUSABLE =
  'a[href],button:not([disabled]),textarea:not([disabled]),input:not([disabled]),select:not([disabled]),[tabindex]:not([tabindex="-1"])';

function SourcesDrawer({ open, onClose }: { open: boolean; onClose: () => void }) {
  const panelRef = useRef<HTMLDivElement>(null);
  const closeRef = useRef<HTMLButtonElement>(null);
  const [render, setRender] = useState(open);
  const [shown, setShown] = useState(false);

  const { data, isLoading } = useDocuments();
  const docs = data?.documents ?? [];
  const summary = isLoading ? { tone: "idle" as const, label: "loading" } : summarizeCorpus(docs);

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
        aria-label="Sources and corpus"
        className={
          "absolute right-0 top-[56px] bottom-0 flex w-[min(440px,92vw)] flex-col border-l border-border bg-surface shadow-lg [box-shadow:inset_1px_1px_0_0_var(--glass-hi),var(--elevation-lg)] transition-transform duration-[var(--duration-base)] ease-[cubic-bezier(0,0,0.2,1)] max-lg:w-full " +
          (shown ? "translate-x-0" : "translate-x-full")
        }
      >
        <div className="flex flex-none items-center gap-2 border-b border-border bg-[color-mix(in_oklab,var(--surface)_60%,var(--canvas))] px-3.5 py-2.5">
          <span className="eyebrow">Sources / Corpus</span>
          <span className="ml-auto flex items-center gap-2">
            <Pill tone={summary.tone}>{summary.label}</Pill>
            <Button ref={closeRef} size="sm" variant="secondary" onClick={onClose}>
              Close
            </Button>
          </span>
        </div>

        <div className="flex min-h-0 flex-1 flex-col gap-3.5 overflow-auto p-3.5">
          <Uploader />
          <DocumentList />
        </div>
      </div>
    </div>
  );
}
