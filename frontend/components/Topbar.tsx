import { SourcesButton } from "@/components/documents/SourcesButton";
import { HistoryButton } from "@/components/history/HistoryButton";
import { ThemeToggle } from "@/components/ThemeToggle";

/** A precision-instrument aperture: crosshair + a live signal dot at center. */
function BrandMark() {
  return (
    <span
      aria-hidden="true"
      className="relative grid h-[26px] w-[26px] place-items-center rounded-[var(--radius-sm)] border border-border-strong bg-surface-2 shadow-sm"
    >
      <svg viewBox="0 0 24 24" className="h-[22px] w-[22px]">
        <line x1="12" y1="3" x2="12" y2="8.5" stroke="var(--ink-muted)" strokeWidth="1.25" />
        <line x1="12" y1="15.5" x2="12" y2="21" stroke="var(--ink-muted)" strokeWidth="1.25" />
        <line x1="3" y1="12" x2="8.5" y2="12" stroke="var(--ink-muted)" strokeWidth="1.25" />
        <line x1="15.5" y1="12" x2="21" y2="12" stroke="var(--ink-muted)" strokeWidth="1.25" />
        <circle cx="12" cy="12" r="4.5" fill="none" stroke="var(--ink-muted)" strokeWidth="1.25" />
        <circle cx="12" cy="12" r="2" fill="var(--accent)" />
      </svg>
    </span>
  );
}

export function Topbar() {
  return (
    <header className="sticky top-0 z-20 flex h-[56px] items-center gap-3 border-b border-border bg-[color-mix(in_oklab,var(--surface)_86%,transparent)] px-4 backdrop-blur-md backdrop-saturate-150 sm:px-5">
      <div className="flex items-center gap-2.5">
        <BrandMark />
        <span className="text-[17px] font-semibold leading-none tracking-[-0.01em] text-ink">
          Cerebro
        </span>
      </div>
      <span className="hidden rounded-full border border-border bg-surface-2 px-2 py-0.5 font-mono text-[10.5px] uppercase tracking-[0.08em] text-ink-muted sm:inline">
        research workspace
      </span>
      <span className="flex-1" />
      <span className="hidden font-mono text-[11px] tracking-[0.02em] text-ink-faint md:inline">
        an instrument for thinking
      </span>
      <HistoryButton />
      <SourcesButton />
      <ThemeToggle />
    </header>
  );
}
