"use client";

import { useTheme } from "next-themes";
import { useEffect, useState } from "react";

export function ThemeToggle() {
  const { resolvedTheme, setTheme } = useTheme();
  const [mounted, setMounted] = useState(false);

  useEffect(() => setMounted(true), []);

  const isDark = resolvedTheme === "dark";

  return (
    <button
      type="button"
      aria-label={mounted ? `Switch to ${isDark ? "light" : "dark"} theme` : "Toggle theme"}
      onClick={() => setTheme(isDark ? "light" : "dark")}
      className="inline-flex items-center gap-2 rounded-[var(--radius-sm)] border border-border bg-surface px-2.5 py-[7px] font-mono text-xs text-ink-muted transition-colors hover:border-border-strong hover:bg-surface-2 hover:text-ink"
    >
      <span aria-hidden="true" className="text-[13px] leading-none text-ink">
        {mounted ? (isDark ? "☀" : "☾") : "◐"}
      </span>
      <span className="tabular-nums">{mounted ? (isDark ? "light" : "dark") : "theme"}</span>
    </button>
  );
}
