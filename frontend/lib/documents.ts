import type { components } from "@/lib/api-types";
import type { PillTone } from "@/components/ui/Pill";

type S = components["schemas"];

export type DocumentModel = S["DocumentModel"];
/** Backend lifecycle: pending | extracting | chunking | embedding | ready | failed. */
export type IngestionStatus = S["IngestionStatus"];
/** Provenance discriminator carried on every finding. */
export type SourceKind = S["FindingModel"]["source_type"];

export const ACCEPTED_EXTENSIONS = ["pdf", "docx", "txt", "md"] as const;
export const MAX_FILE_BYTES = 25 * 1024 * 1024;
export const MAX_BATCH_COUNT = 20;
export const CORPUS_SOFT_CAP = 200;

/** `accept` attribute for the native file input (extensions + MIME types). */
export const UPLOAD_ACCEPT_ATTR = [
  ".pdf",
  ".docx",
  ".txt",
  ".md",
  "application/pdf",
  "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
  "text/plain",
  "text/markdown",
].join(",");

/** Mono hint shown in the drop zone before a file is picked (spec §2 / §9). */
export const DROPZONE_HINT = "PDF, DOCX, TXT, MD  -  up to 25 MB each, 20 at a time";

/** Default reason when the backend gives no specific extraction error (spec §9). */
export const DEFAULT_FAIL_REASON =
  "Couldn't read this file - it may be scanned or password-protected.";

export interface IngestPresentation {
  tone: PillTone;
  /** Pill label (mono). */
  label: string;
  /** Determinate progress by phase, or null when the bar is hidden. */
  progress: number | null;
  /** Line-2 meta phrase while the doc is not yet ready (spec §5.2). */
  note: string;
}

export const INGEST_PRESENTATION: Record<IngestionStatus, IngestPresentation> = {
  pending: { tone: "idle", label: "queued", progress: null, note: "waiting to start" },
  extracting: { tone: "running", label: "extracting", progress: 33, note: "reading pages" },
  chunking: { tone: "running", label: "chunking", progress: 66, note: "splitting into passages" },
  embedding: { tone: "running", label: "embedding", progress: 90, note: "building vectors" },
  ready: { tone: "done", label: "ready", progress: 100, note: "" },
  failed: { tone: "error", label: "failed", progress: null, note: DEFAULT_FAIL_REASON },
};

const PROCESSING = new Set<IngestionStatus>(["pending", "extracting", "chunking", "embedding"]);

/** True while the doc is still moving through the ingest pipeline (drives polling). */
export const isProcessingStatus = (s: IngestionStatus): boolean => PROCESSING.has(s);
export const isReadyStatus = (s: IngestionStatus): boolean => s === "ready";
export const isFailedStatus = (s: IngestionStatus): boolean => s === "failed";

/** Human-readable size, e.g. "2.4 MB", "41 MB", "812 KB". */
export function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  const kb = bytes / 1024;
  if (kb < 1024) return `${Math.round(kb)} KB`;
  const mb = kb / 1024;
  return mb >= 10 ? `${Math.round(mb)} MB` : `${mb.toFixed(1)} MB`;
}

/** Two/three-letter type monogram for the row glyph and meta line. */
export function docTypeLabel(doc: { filename: string; mime_type: string }): string {
  const ext = doc.filename.split(".").pop()?.toLowerCase() ?? "";
  if (ext === "pdf") return "PDF";
  if (ext === "docx" || ext === "doc") return "DOC";
  if (ext === "md" || ext === "markdown") return "MD";
  if (ext === "txt") return "TXT";
  const m = doc.mime_type;
  if (m.includes("pdf")) return "PDF";
  if (m.includes("word") || m.includes("officedocument")) return "DOC";
  if (m.includes("markdown")) return "MD";
  return "TXT";
}

export function summarizeCorpus(docs: DocumentModel[]): { tone: PillTone; label: string } {
  if (docs.length === 0) return { tone: "idle", label: "empty" };
  const failed = docs.filter((d) => isFailedStatus(d.status)).length;
  if (failed > 0) return { tone: "error", label: `${failed} failed` };
  const ingesting = docs.filter((d) => isProcessingStatus(d.status)).length;
  if (ingesting > 0) return { tone: "running", label: `${ingesting} ingesting` };
  const ready = docs.filter((d) => isReadyStatus(d.status)).length;
  if (ready === docs.length) return { tone: "done", label: `${ready} ready` };
  return { tone: "idle", label: "empty" };
}

export interface FileRejection {
  file: File;
  reason: string;
}
export interface ValidationResult {
  accepted: File[];
  rejections: FileRejection[];
  /** Batch-level error (too many files); when set, nothing is accepted. */
  batchError: string | null;
}

function hasAcceptedExtension(name: string): boolean {
  const ext = name.split(".").pop()?.toLowerCase() ?? "";
  return (ACCEPTED_EXTENSIONS as readonly string[]).includes(ext);
}

export function validateFiles(files: File[]): ValidationResult {
  if (files.length > MAX_BATCH_COUNT) {
    return {
      accepted: [],
      rejections: [],
      batchError: `You dropped ${files.length} files. Add up to ${MAX_BATCH_COUNT} at a time.`,
    };
  }
  const accepted: File[] = [];
  const rejections: FileRejection[] = [];
  for (const file of files) {
    if (!hasAcceptedExtension(file.name)) {
      rejections.push({
        file,
        reason: `${file.name} isn't a supported type. Use PDF, DOCX, TXT, or MD.`,
      });
      continue;
    }
    if (file.size > MAX_FILE_BYTES) {
      rejections.push({
        file,
        reason: `${file.name} is ${formatBytes(file.size)}. The limit is 25 MB per file.`,
      });
      continue;
    }
    accepted.push(file);
  }
  return { accepted, rejections, batchError: null };
}

export type ScopeChoice = "web-docs" | "docs-only" | "web-only";

export function scopeToDocumentIds(
  scope: ScopeChoice,
  readyDocIds: string[],
): string[] | null {
  switch (scope) {
    case "web-docs":
      return null;
    case "docs-only":
      return readyDocIds;
    case "web-only":
      return [];
  }
}

/** The resting scope clause shown on the SourceScope trigger (spec §6.1). */
export function scopeClause(scope: ScopeChoice, readyCount: number): string {
  switch (scope) {
    case "web-docs":
      return `Research using: web + your ${readyCount} document${readyCount === 1 ? "" : "s"}`;
    case "docs-only":
      return `Research using: your ${readyCount} document${readyCount === 1 ? "" : "s"}`;
    case "web-only":
      return "Research using: web only";
  }
}

export function corpusLocator(finding: { source: string; locator?: string | null }): string {
  return finding.locator ? `${finding.source} · ${finding.locator}` : finding.source;
}
