"use client";

import { useEffect, useRef } from "react";

import { Button } from "@/components/ui/Button";

export function Modal({
  open,
  onClose,
  title,
  size = "lg",
  children,
}: {
  open: boolean;
  onClose: () => void;
  title: string;
  /** "lg" = large content viewer (default); "sm" = compact confirm/dialog. */
  size?: "lg" | "sm";
  children: React.ReactNode;
}) {
  const closeRef = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    document.addEventListener("keydown", onKey);
    closeRef.current?.focus();
    return () => document.removeEventListener("keydown", onKey);
  }, [open, onClose]);

  if (!open) return null;

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-[color-mix(in_oklab,var(--canvas)_55%,transparent)] p-6 backdrop-blur-sm"
      onMouseDown={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-label={title}
        className={
          size === "sm"
            ? "flex max-h-[80vh] w-full max-w-md flex-col overflow-hidden rounded-[var(--radius-lg)] border border-border bg-surface shadow-lg [box-shadow:inset_0_1px_0_0_var(--glass-hi),var(--elevation-lg)]"
            : "flex h-[80vh] w-full max-w-4xl flex-col overflow-hidden rounded-[var(--radius-xl)] border border-border bg-surface shadow-lg [box-shadow:inset_0_1px_0_0_var(--glass-hi),var(--elevation-lg)]"
        }
      >
        <div className="flex items-center justify-between border-b border-border bg-[color-mix(in_oklab,var(--surface)_60%,var(--canvas))] px-4 py-3">
          <span className="eyebrow">{title}</span>
          <Button ref={closeRef} size="sm" variant="secondary" onClick={onClose}>
            Close
          </Button>
        </div>
        <div className="min-h-0 flex-1">{children}</div>
      </div>
    </div>
  );
}
