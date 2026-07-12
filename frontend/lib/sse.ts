import type { components } from "@/lib/api-types";

/* ---------------------------------------------------------------------------
 * Event types — the discriminated union the backend streams over SSE.
 * Derived from the generated OpenAPI schemas so they stay in lockstep with the
 * backend contract. Discriminated on `type`.
 * ------------------------------------------------------------------------- */
type S = components["schemas"];

export type RunStartedEvent = S["RunStartedEvent"];
export type NodeStatusEvent = S["NodeStatusEvent"];
export type NodeEvent = S["NodeEvent"];
export type FindingEvent = S["FindingEvent"];
export type TokenEvent = S["TokenEvent"];
export type CritiqueEvent = S["CritiqueEvent"];
export type InterruptEvent = S["InterruptEvent"];
export type StateEvent = S["StateEvent"];
export type DoneEvent = S["DoneEvent"];
export type ErrorEvent = S["ErrorEvent"];

export type RunEvent =
  | RunStartedEvent
  | NodeStatusEvent
  | NodeEvent
  | FindingEvent
  | TokenEvent
  | CritiqueEvent
  | InterruptEvent
  | StateEvent
  | DoneEvent
  | ErrorEvent;

export type RunEventType = RunEvent["type"];

/* Shared model aliases used across the UI. */
export type Finding = S["FindingModel"];
export type SubQuestion = S["SubQuestionModel"];
export type Critique = S["CritiqueModel"];
export type StateResponse = S["StateResponse"];
export type CheckpointInfo = S["CheckpointInfo"];
export type GraphTopology = S["GraphTopology"];

/* ---------------------------------------------------------------------------
 * Narrowed interrupt payloads. The generated `payload` is an opaque record;
 * these helpers narrow it by the interrupt `kind` so callers get real types.
 * ------------------------------------------------------------------------- */
export interface PlanInterruptPayload {
  kind: "plan";
  question: string;
  plan: SubQuestion[];
  options: string[];
}
export interface DraftInterruptPayload {
  kind: "draft";
  question: string;
  draft: string;
  options: string[];
}
export interface FinalInterruptPayload {
  kind: "final";
  question: string;
  report: string;
  critique: Critique | null;
  options: string[];
}

export const asPlanPayload = (e: InterruptEvent): PlanInterruptPayload =>
  e.payload as unknown as PlanInterruptPayload;
export const asDraftPayload = (e: InterruptEvent): DraftInterruptPayload =>
  e.payload as unknown as DraftInterruptPayload;
export const asFinalPayload = (e: InterruptEvent): FinalInterruptPayload =>
  e.payload as unknown as FinalInterruptPayload;

/* ---------------------------------------------------------------------------
 * streamRun — POST an SSE stream and dispatch typed frames.
 *
 * These endpoints are POST streams, so EventSource (GET-only) can't be used.
 * We read the raw byte stream, decode it, buffer, split on the blank-line frame
 * delimiter, and parse each frame's `event:` / `data:` lines. Abortable via the
 * passed AbortSignal.
 * ------------------------------------------------------------------------- */
export interface StreamHandlers {
  onEvent: (event: RunEvent) => void;
  /** Fired once the stream closes cleanly (server ended the response). */
  onClose?: () => void;
  /** Fired on transport/parse failure (never on a deliberate abort). */
  onError?: (error: unknown) => void;
}

function parseFrame(frame: string): RunEvent | null {
  // A frame is a set of lines; we care about `event:` and `data:` (data may
  // span multiple lines per the SSE spec — concatenate them).
  let dataLines: string[] = [];
  for (const rawLine of frame.split("\n")) {
    const line = rawLine.replace(/\r$/, "");
    if (line.startsWith("data:")) {
      dataLines.push(line.slice(5).replace(/^ /, ""));
    }
    // `event:` and `id:`/`:` comments are ignored — the JSON payload carries
    // its own discriminant `type`, which is what we key on.
  }
  if (dataLines.length === 0) return null;
  const data = dataLines.join("\n");
  if (data === "" || data === "[DONE]") return null;
  try {
    return JSON.parse(data) as RunEvent;
  } catch {
    return null;
  }
}

export async function streamRun(
  url: string,
  body: unknown,
  signal: AbortSignal,
  handlers: StreamHandlers,
): Promise<void> {
  try {
    const response = await fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/json", Accept: "text/event-stream" },
      body: JSON.stringify(body),
      signal,
    });

    if (!response.ok || !response.body) {
      throw new Error(`Stream request failed: ${response.status} ${response.statusText}`);
    }

    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";

    // Frames are delimited by a blank line, which servers emit as either "\n\n"
    // or "\r\n\r\n" (sse-starlette uses CRLF) — match both.
    const FRAME_DELIMITER = /\r?\n\r?\n/;

    for (;;) {
      const { done, value } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });

      const frames = buffer.split(FRAME_DELIMITER);
      buffer = frames.pop() ?? ""; // trailing element is the incomplete remainder
      for (const frame of frames) {
        const event = parseFrame(frame);
        if (event) handlers.onEvent(event);
      }
    }

    // Flush any trailing frame that wasn't delimiter-terminated.
    const tail = parseFrame(buffer);
    if (tail) handlers.onEvent(tail);

    handlers.onClose?.();
  } catch (error) {
    if (signal.aborted) return; // deliberate cancellation is not an error
    handlers.onError?.(error);
  }
}
