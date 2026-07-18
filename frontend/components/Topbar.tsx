import { SourcesButton } from "@/components/documents/SourcesButton";
import { ThemeToggle } from "@/components/ThemeToggle";

export function Topbar() {
  return (
    <header className="sticky top-0 z-20 flex h-[52px] items-center gap-4 border-b border-border bg-[color-mix(in_oklab,var(--surface)_88%,transparent)] px-5 backdrop-blur-md backdrop-saturate-150">
      <div className="flex items-center gap-2.5 font-semibold tracking-[-0.01em]">
        <span
          aria-hidden="true"
          className="relative h-5 w-5 rounded-[var(--radius-sm)] bg-accent after:absolute after:inset-[5px] after:rounded-[2px] after:border-[1.5px] after:border-accent-fg after:opacity-90"
        />
        Cerebro
      </div>
      <span className="rounded-full border border-border bg-surface-2 px-[7px] py-0.5 font-mono text-[11px] text-ink-muted">
        research workspace
      </span>
      <span className="flex-1" />
      <span className="hidden font-mono text-[11px] tracking-[0.02em] text-ink-muted sm:inline">
        an instrument for thinking
      </span>
      <SourcesButton />
      <ThemeToggle />
    </header>
  );
}
