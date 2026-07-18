import type { components } from "@/lib/api-types";
import { apiUrl } from "@/lib/config";

type S = components["schemas"];

export type CreateThreadResponse = S["CreateThreadResponse"];
export type StateResponse = S["StateResponse"];
export type HistoryResponse = S["HistoryResponse"];
export type GraphTopology = S["GraphTopology"];
export type ExampleQuestions = S["ExampleQuestions"];
export type ResumeRequest = S["ResumeRequest"];
export type ForkRequest = S["ForkRequest"];
export type RunRequest = S["RunRequest"];
export type DocumentModel = S["DocumentModel"];
export type DocumentListResponse = S["DocumentListResponse"];
export type UploadResponse = S["UploadResponse"];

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

/** GET /meta/examples → a fresh, randomly-sampled set of starter questions. */
export const getExampleQuestions = (count = 4, signal?: AbortSignal): Promise<ExampleQuestions> =>
  getJson<ExampleQuestions>(`/meta/examples?count=${count}`, signal);

export const getThreadState = (threadId: string, signal?: AbortSignal): Promise<StateResponse> =>
  getJson<StateResponse>(`/threads/${threadId}/state`, signal);

export const getThreadHistory = (threadId: string, signal?: AbortSignal): Promise<HistoryResponse> =>
  getJson<HistoryResponse>(`/threads/${threadId}/history`, signal);

export const runUrl = (threadId: string): string => apiUrl(`/threads/${threadId}/runs`);
export const resumeUrl = (threadId: string): string => apiUrl(`/threads/${threadId}/resume`);
export const forkUrl = (threadId: string): string => apiUrl(`/threads/${threadId}/fork`);

/** Direct-download URL for the report (browser handles it via Content-Disposition). */
export const reportDownloadUrl = (threadId: string, format: "pdf" | "docx"): string =>
  apiUrl(`/threads/${threadId}/report.${format}`);

/** GET /documents → the corpus, newest first. */
export const listDocuments = (signal?: AbortSignal): Promise<DocumentListResponse> =>
  getJson<DocumentListResponse>("/documents", signal);

/** GET /documents/{id} → one document, or throws on 404. */
export const getDocument = (documentId: string, signal?: AbortSignal): Promise<DocumentModel> =>
  getJson<DocumentModel>(`/documents/${documentId}`, signal);

/** POST /documents (multipart) → accept one or more files and enqueue ingestion. */
export async function uploadDocuments(
  files: File[],
  signal?: AbortSignal,
): Promise<UploadResponse> {
  const form = new FormData();
  for (const file of files) form.append("files", file);
  // Note: do NOT set Content-Type — the browser sets the multipart boundary.
  const res = await fetch(apiUrl("/documents"), {
    method: "POST",
    headers: { Accept: "application/json" },
    body: form,
    signal,
  });
  if (!res.ok) {
    throw new Error(`POST /documents failed: ${res.status} ${res.statusText}`);
  }
  return (await res.json()) as UploadResponse;
}

/** DELETE /documents/{id} → remove a document and cascade its chunks. */
export async function deleteDocument(documentId: string, signal?: AbortSignal): Promise<void> {
  const res = await fetch(apiUrl(`/documents/${documentId}`), {
    method: "DELETE",
    headers: { Accept: "application/json" },
    signal,
  });
  if (!res.ok) {
    throw new Error(`DELETE /documents/${documentId} failed: ${res.status} ${res.statusText}`);
  }
}

/** POST /documents/{id}/reingest → reset to pending and re-enqueue ingestion. */
export async function reingestDocument(
  documentId: string,
  signal?: AbortSignal,
): Promise<DocumentModel> {
  const res = await fetch(apiUrl(`/documents/${documentId}/reingest`), {
    method: "POST",
    headers: { Accept: "application/json" },
    signal,
  });
  if (!res.ok) {
    throw new Error(
      `POST /documents/${documentId}/reingest failed: ${res.status} ${res.statusText}`,
    );
  }
  return (await res.json()) as DocumentModel;
}
