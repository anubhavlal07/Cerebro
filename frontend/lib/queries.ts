import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import {
  deleteDocument,
  getExampleQuestions,
  getGraphTopology,
  getThreadHistory,
  getThreadState,
  listDocuments,
  reingestDocument,
  uploadDocuments,
  type DocumentListResponse,
  type DocumentModel,
  type ExampleQuestions,
  type GraphTopology,
  type HistoryResponse,
  type StateResponse,
} from "@/lib/client";
import { isProcessingStatus } from "@/lib/documents";

export const queryKeys = {
  topology: ["graph-topology"] as const,
  examples: ["example-questions"] as const,
  state: (threadId: string) => ["thread-state", threadId] as const,
  history: (threadId: string) => ["thread-history", threadId] as const,
  documents: ["documents"] as const,
};

/** The real graph topology from /meta/graph. Static for the app's lifetime. */
export function useGraphTopology() {
  return useQuery<GraphTopology>({
    queryKey: queryKeys.topology,
    queryFn: ({ signal }) => getGraphTopology(signal),
    staleTime: Infinity,
    gcTime: Infinity,
  });
}

/** Starter questions for the composer — the backend samples a fresh set per request,
 *  so refetch on every mount to keep the "Try one" prompts new each visit. */
export function useExampleQuestions(enabled = true) {
  return useQuery<ExampleQuestions>({
    queryKey: queryKeys.examples,
    queryFn: ({ signal }) => getExampleQuestions(4, signal),
    enabled,
    staleTime: 0,
    refetchOnMount: "always",
  });
}

/** Snapshot state for a thread; fallback/initial fetch, updated live via SSE `state` events. */
export function useThreadState(threadId: string | null) {
  return useQuery<StateResponse>({
    queryKey: queryKeys.state(threadId ?? "none"),
    queryFn: ({ signal }) => getThreadState(threadId as string, signal),
    enabled: Boolean(threadId),
  });
}

/** Checkpoint history (newest first); invalidated by the run controller so the timeline stays current. */
export function useThreadHistory(threadId: string | null) {
  return useQuery<HistoryResponse>({
    queryKey: queryKeys.history(threadId ?? "none"),
    queryFn: ({ signal }) => getThreadHistory(threadId as string, signal),
    enabled: Boolean(threadId),
  });
}

/** The corpus list; polls on a short interval only while some document is still ingesting. */
export function useDocuments() {
  return useQuery<DocumentListResponse>({
    queryKey: queryKeys.documents,
    queryFn: ({ signal }) => listDocuments(signal),
    refetchInterval: (query) => {
      const docs = query.state.data?.documents ?? [];
      return docs.some((d) => isProcessingStatus(d.status)) ? 1500 : false;
    },
  });
}

/** Upload a batch of files; optimistically shows "queued" rows, rolls back on failure. */
export function useUploadDocuments() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (files: File[]) => uploadDocuments(files),
    onMutate: async (files) => {
      await queryClient.cancelQueries({ queryKey: queryKeys.documents });
      const previous = queryClient.getQueryData<DocumentListResponse>(queryKeys.documents);
      const now = new Date().toISOString();
      const optimistic: DocumentModel[] = files.map((file, i) => ({
        id: `optimistic-${now}-${i}`,
        filename: file.name,
        mime_type: file.type || "application/octet-stream",
        size_bytes: file.size,
        status: "pending",
        error: null,
        page_count: null,
        chunk_count: null,
        created_at: now,
        updated_at: now,
      }));
      queryClient.setQueryData<DocumentListResponse>(queryKeys.documents, (old) => ({
        documents: [...optimistic, ...(old?.documents ?? [])],
      }));
      return { previous };
    },
    onError: (_err, _files, ctx) => {
      if (ctx?.previous) queryClient.setQueryData(queryKeys.documents, ctx.previous);
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: queryKeys.documents });
    },
  });
}

/** Delete a document; invalidates the corpus on success. */
export function useDeleteDocument() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (documentId: string) => deleteDocument(documentId),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: queryKeys.documents });
    },
  });
}

/** Re-ingest (retry) a document; optimistically returns the row to "queued". */
export function useReingestDocument() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (documentId: string) => reingestDocument(documentId),
    onMutate: async (documentId) => {
      await queryClient.cancelQueries({ queryKey: queryKeys.documents });
      const previous = queryClient.getQueryData<DocumentListResponse>(queryKeys.documents);
      queryClient.setQueryData<DocumentListResponse>(queryKeys.documents, (old) => ({
        documents: (old?.documents ?? []).map((d) =>
          d.id === documentId
            ? { ...d, status: "pending", error: null, page_count: null, chunk_count: null }
            : d,
        ),
      }));
      return { previous };
    },
    onError: (_err, _id, ctx) => {
      if (ctx?.previous) queryClient.setQueryData(queryKeys.documents, ctx.previous);
    },
    onSettled: () => {
      void queryClient.invalidateQueries({ queryKey: queryKeys.documents });
    },
  });
}
