import { Pill } from "@/components/ui/Pill";
import { INGEST_PRESENTATION, type IngestionStatus } from "@/lib/documents";

/** Pure mapping: ingest phase -> PillTone + label. */
export function IngestStatus({
  status,
  className,
}: {
  status: IngestionStatus;
  className?: string;
}) {
  const { tone, label } = INGEST_PRESENTATION[status];
  return (
    <Pill tone={tone} className={className}>
      {label}
    </Pill>
  );
}
