import type { components } from "@/lib/api-types";

type S = components["schemas"];

export type RunStartedEvent = S["RunStartedEvent"];
export type NodeStatusEvent = S["NodeStatusEvent"];
export type NodeEvent = S["NodeEvent"];
export type FindingEvent = S["FindingEvent"];
export type TokenEvent = S["TokenEvent"];
export type CritiqueEvent = S["CritiqueEvent"];
export type InterruptEvent = S["InterruptEvent"];
export type MetricsEvent = S["MetricsEvent"];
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
  | MetricsEvent
  | StateEvent
  | DoneEvent
  | ErrorEvent;

export type RunEventType = RunEvent["type"];

export type Finding = S["FindingModel"];
export type SubQuestion = S["SubQuestionModel"];
export type Critique = S["CritiqueModel"];
export type RunMetrics = S["RunMetrics"];
export type RunNodeMetrics = S["RunNodeMetrics"];
export type StateResponse = S["StateResponse"];
export type CheckpointInfo = S["CheckpointInfo"];
export type GraphTopology = S["GraphTopology"];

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

export interface StreamHandlers {
  onEvent: (event: RunEvent) => void;
  /** Fired once the stream closes cleanly (server ended the response). */
  onClose?: () => void;
  /** Fired on transport/parse failure (never on a deliberate abort). */
  onError?: (error: unknown) => void;
}

function parseFrame(frame: string): RunEvent | null {
  let dataLines: string[] = [];
  for (const rawLine of frame.split("\n")) {
    const line = rawLine.replace(/\r$/, "");
    if (line.startsWith("data:")) {
      dataLines.push(line.slice(5).replace(/^ /, ""));
    }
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
      const detail = await response
        .json()
        .then((data: { detail?: unknown }) => (typeof data.detail === "string" ? data.detail : ""))
        .catch(() => "");
      throw new Error(detail || `Stream request failed: ${response.status} ${response.statusText}`);
    }

    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";

    const FRAME_DELIMITER = /\r?\n\r?\n/;

    for (;;) {
      const { done, value } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });

      const frames = buffer.split(FRAME_DELIMITER);
      buffer = frames.pop() ?? "";
      for (const frame of frames) {
        const event = parseFrame(frame);
        if (event) handlers.onEvent(event);
      }
    }

    const tail = parseFrame(buffer);
    if (tail) handlers.onEvent(tail);

    handlers.onClose?.();
  } catch (error) {
    if (signal.aborted) return;
    handlers.onError?.(error);
  }
}
