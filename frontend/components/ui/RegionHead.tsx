export function RegionHead({
  label,
  children,
}: {
  label: string;
  children?: React.ReactNode;
}) {
  return (
    <div className="flex items-center gap-2 border-b border-border bg-[color-mix(in_oklab,var(--surface)_60%,var(--canvas))] px-3.5 py-2.5">
      <span className="eyebrow">{label}</span>
      {children ? <span className="ml-auto">{children}</span> : null}
    </div>
  );
}
