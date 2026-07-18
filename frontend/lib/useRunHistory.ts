"use client";

import { useSyncExternalStore } from "react";

import {
  clearAll,
  deleteRun,
  getServerSnapshot,
  getSnapshot,
  subscribe,
  type PersistedRun,
} from "@/lib/runStorage";

export interface RunHistory {
  /** Saved runs, newest-first. */
  runs: PersistedRun[];
  /** Remove one saved run. */
  remove: (threadId: string) => void;
  /** Remove all saved runs. */
  clear: () => void;
}

/** Live view of the locally-saved run history; stays in sync across tabs. */
export function useRunHistory(): RunHistory {
  const runs = useSyncExternalStore(subscribe, getSnapshot, getServerSnapshot);
  return { runs, remove: deleteRun, clear: clearAll };
}
