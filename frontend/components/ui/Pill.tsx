import clsx from "clsx";

export type PillTone = "idle" | "running" | "interrupt" | "done" | "error";

const TONE_CLASSES: Record<PillTone, string> = {
  idle: "text-ink-muted bg-idle-tint",
  running: "text-running bg-running-tint",
  interrupt: "text-accent bg-interrupt-tint",
  done: "text-done bg-done-tint",
  error: "text-error bg-error-tint",
};

const DOT_CLASSES: Record<PillTone, string> = {
  idle: "bg-idle",
  running: "bg-running",
  interrupt: "bg-interrupt",
  done: "bg-done",
  error: "bg-error",
};

export function Pill({
  tone,
  children,
  className,
}: {
  tone: PillTone;
  children: React.ReactNode;
  className?: string;
}) {
  return (
    <span
      className={clsx(
        "inline-flex items-center gap-1.5 rounded-full px-2 py-0.5 font-mono text-[11px] font-medium leading-4",
        TONE_CLASSES[tone],
        className,
      )}
    >
      <span className={clsx("h-[7px] w-[7px] rounded-full", DOT_CLASSES[tone])} aria-hidden="true" />
      {children}
    </span>
  );
}
