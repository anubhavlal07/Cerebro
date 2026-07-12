import { useQuery } from "@tanstack/react-query";

import {
  getGraphTopology,
  getThreadHistory,
  getThreadState,
  type GraphTopology,
  type HistoryResponse,
  type StateResponse,
} from "@/lib/client";

export const queryKeys = {
  topology: ["graph-topology"] as const,
  state: (threadId: string) => ["thread-state", threadId] as const,
  history: (threadId: string) => ["thread-history", threadId] as const,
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

/** Snapshot state for a thread. Live updates arrive via SSE `state` events; this
 *  is the fallback/initial fetch and the source when no run is active. */
export function useThreadState(threadId: string | null) {
  return useQuery<StateResponse>({
    queryKey: queryKeys.state(threadId ?? "none"),
    queryFn: ({ signal }) => getThreadState(threadId as string, signal),
    enabled: Boolean(threadId),
  });
}

/** Checkpoint history (newest first). Invalidated by the run controller on
 *  every `state` / `interrupt` / `done` event so the timeline stays current. */
export function useThreadHistory(threadId: string | null) {
  return useQuery<HistoryResponse>({
    queryKey: queryKeys.history(threadId ?? "none"),
    queryFn: ({ signal }) => getThreadHistory(threadId as string, signal),
    enabled: Boolean(threadId),
  });
}
