import type { components } from "@/lib/api-types";
import { apiUrl } from "@/lib/config";

type S = components["schemas"];

export type CreateThreadResponse = S["CreateThreadResponse"];
export type StateResponse = S["StateResponse"];
export type HistoryResponse = S["HistoryResponse"];
export type GraphTopology = S["GraphTopology"];
export type ResumeRequest = S["ResumeRequest"];
export type ForkRequest = S["ForkRequest"];

async function getJson<T>(path: string, signal?: AbortSignal): Promise<T> {
  const res = await fetch(apiUrl(path), {
    headers: { Accept: "application/json" },
    signal,
  });
  if (!res.ok) {
    throw new Error(`GET ${path} failed: ${res.status} ${res.statusText}`);
  }
  return (await res.json()) as T;
}

/** POST /threads → { thread_id } */
export async function createThread(signal?: AbortSignal): Promise<string> {
  const res = await fetch(apiUrl("/threads"), {
    method: "POST",
    headers: { Accept: "application/json" },
    signal,
  });
  if (!res.ok) {
    throw new Error(`POST /threads failed: ${res.status} ${res.statusText}`);
  }
  const body = (await res.json()) as CreateThreadResponse;
  return body.thread_id;
}

export const getGraphTopology = (signal?: AbortSignal): Promise<GraphTopology> =>
  getJson<GraphTopology>("/meta/graph", signal);

export const getThreadState = (threadId: string, signal?: AbortSignal): Promise<StateResponse> =>
  getJson<StateResponse>(`/threads/${threadId}/state`, signal);

export const getThreadHistory = (threadId: string, signal?: AbortSignal): Promise<HistoryResponse> =>
  getJson<HistoryResponse>(`/threads/${threadId}/history`, signal);

/* Stream endpoint URLs — consumed by streamRun (POST + ReadableStream). */
export const runUrl = (threadId: string): string => apiUrl(`/threads/${threadId}/runs`);
export const resumeUrl = (threadId: string): string => apiUrl(`/threads/${threadId}/resume`);
export const forkUrl = (threadId: string): string => apiUrl(`/threads/${threadId}/fork`);

/** Direct-download URL for the report (browser handles it via Content-Disposition). */
export const reportDownloadUrl = (threadId: string, format: "pdf" | "docx"): string =>
  apiUrl(`/threads/${threadId}/report.${format}`);
