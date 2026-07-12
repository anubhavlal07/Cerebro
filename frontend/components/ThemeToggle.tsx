"use client";

import { useTheme } from "next-themes";
import { useEffect, useState } from "react";

export function ThemeToggle() {
  const { resolvedTheme, setTheme } = useTheme();
  const [mounted, setMounted] = useState(false);

  // Theme is only known on the client; render a stable placeholder until mount
  // to avoid a hydration mismatch.
  useEffect(() => setMounted(true), []);

  const isDark = resolvedTheme === "dark";

  return (
    <button
      type="button"
      aria-label={mounted ? `Switch to ${isDark ? "light" : "dark"} theme` : "Toggle theme"}
      onClick={() => setTheme(isDark ? "light" : "dark")}
      className="inline-flex items-center gap-2 rounded-[var(--radius-sm)] border border-border bg-surface px-3 py-1.5 font-mono text-xs text-ink transition-colors hover:bg-surface-2"
    >
      <span aria-hidden="true" className="text-[13px] leading-none">
        {mounted ? (isDark ? "☀" : "☾") : "◐"}
      </span>
      <span className="tabular-nums">{mounted ? (isDark ? "light" : "dark") : "theme"}</span>
    </button>
  );
}
