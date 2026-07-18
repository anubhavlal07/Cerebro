import clsx from "clsx";
import { forwardRef } from "react";

type Variant = "primary" | "secondary" | "ghost" | "danger";
type Size = "md" | "sm";

const VARIANTS: Record<Variant, string> = {
  primary:
    "bg-accent text-accent-fg border-transparent shadow-sm hover:bg-accent-hover active:translate-y-px",
  secondary: "bg-surface text-ink border-border hover:bg-surface-2 hover:border-border-strong",
  ghost: "bg-transparent text-ink-muted border-transparent hover:bg-error-tint hover:text-error",
  danger:
    "bg-error-tint text-error border-[color-mix(in_oklab,var(--error)_45%,var(--border))] hover:bg-[color-mix(in_oklab,var(--error)_20%,var(--surface))]",
};

const SIZES: Record<Size, string> = {
  md: "px-3.5 py-[7px] text-[13px]",
  sm: "px-[9px] py-1 text-xs",
};

export interface ButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: Variant;
  size?: Size;
}

export const Button = forwardRef<HTMLButtonElement, ButtonProps>(function Button(
  { variant = "secondary", size = "md", className, type = "button", ...props },
  ref,
) {
  return (
    <button
      ref={ref}
      type={type}
      className={clsx(
        "inline-flex items-center justify-center whitespace-nowrap rounded-[var(--radius-sm)] border font-semibold transition-[background-color,border-color,transform,box-shadow] duration-[var(--duration-fast)] disabled:cursor-not-allowed disabled:opacity-50",
        VARIANTS[variant],
        SIZES[size],
        className,
      )}
      {...props}
    />
  );
});
