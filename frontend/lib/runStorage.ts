/**
 * Persist research runs to localStorage so progress and generated data survive a reload.
 *
 * Stores a bounded, newest-first history under a single versioned key. All access is
 * SSR-guarded and never throws — corrupt / incompatible data is treated as "no history".
 * A tiny subscribe/emit layer (plus the cross-tab `storage` event) drives `useRunHistory`.
 */
import type { NodeStateMap } from "@/lib/graph-model";
import type { Critique, Finding, InterruptEvent, RunMetrics } from "@/lib/sse";
import type { NarrationEntry, RunPhase } from "@/lib/useResearchRun";

export const RUN_STORAGE_VERSION = 1;
const STORAGE_KEY = "cerebro:runs:v1";
const MAX_RUNS = 10;
const MAX_BYTES = 4_000_000; // ~4MB, comfortably under the ~5MB localStorage ceiling

/** The serializable subset of a run's UI state, plus when it was saved. Keyed by threadId. */
export interface PersistedRun {
  threadId: string;
  question: string;
  phase: RunPhase;
  nodeStates: NodeStateMap;
  nodeMessages: Record<string, string>;
  findings: Finding[];
  reportText: string;
  critique: Critique | null;
  interrupt: InterruptEvent | null;
  narration: NarrationEntry[];
  metrics: RunMetrics | null;
  lastCheckpointId: string | null;
  savedAt: string; // ISO timestamp
}

interface Envelope {
  version: number;
  runs: PersistedRun[];
}

const EMPTY: PersistedRun[] = [];
const isBrowser = (): boolean => typeof window !== "undefined" && !!window.localStorage;

// --- reactive layer: cached snapshot for useSyncExternalStore + cross-tab sync ----------

const listeners = new Set<() => void>();
let cache: PersistedRun[] | null = null;

function refreshCache(): void {
  cache = readEnvelope().runs;
}
function emit(): void {
  for (const listener of listeners) listener();
}
function onStorage(event: StorageEvent): void {
  if (event.key === STORAGE_KEY) {
    refreshCache();
    emit();
  }
}

export function subscribe(listener: () => void): () => void {
  listeners.add(listener);
  if (isBrowser() && listeners.size === 1) window.addEventListener("storage", onStorage);
  return () => {
    listeners.delete(listener);
    if (isBrowser() && listeners.size === 0) window.removeEventListener("storage", onStorage);
  };
}

/** Stable reference between changes — required by useSyncExternalStore. */
export function getSnapshot(): PersistedRun[] {
  if (cache === null) refreshCache();
  return cache ?? EMPTY;
}
export function getServerSnapshot(): PersistedRun[] {
  return EMPTY;
}

// --- storage read/write -----------------------------------------------------------------

function readEnvelope(): Envelope {
  if (!isBrowser()) return { version: RUN_STORAGE_VERSION, runs: [] };
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY);
    if (!raw) return { version: RUN_STORAGE_VERSION, runs: [] };
    const parsed = JSON.parse(raw) as Partial<Envelope> | null;
    if (!parsed || typeof parsed !== "object" || parsed.version !== RUN_STORAGE_VERSION || !Array.isArray(parsed.runs)) {
      return { version: RUN_STORAGE_VERSION, runs: [] };
    }
    const runs = parsed.runs.filter(
      (r): r is PersistedRun =>
        !!r && typeof r === "object" && typeof (r as PersistedRun).threadId === "string",
    );
    return { version: RUN_STORAGE_VERSION, runs };
  } catch {
    return { version: RUN_STORAGE_VERSION, runs: [] };
  }
}

/** Write newest-first, capped to MAX_RUNS and the byte budget; evict oldest on quota errors. */
function writeEnvelope(runs: PersistedRun[]): void {
  if (!isBrowser()) return;
  let list = runs.slice(0, MAX_RUNS);
  for (;;) {
    const payload = JSON.stringify({ version: RUN_STORAGE_VERSION, runs: list });
    if (payload.length > MAX_BYTES && list.length > 1) {
      list = list.slice(0, -1); // too big — drop the oldest and re-measure
      continue;
    }
    try {
      window.localStorage.setItem(STORAGE_KEY, payload);
      refreshCache();
      emit();
      return;
    } catch {
      // QuotaExceededError or similar: evict the oldest run and retry, else give up quietly.
      if (list.length <= 1) return;
      list = list.slice(0, -1);
    }
  }
}

// --- public API -------------------------------------------------------------------------

export function loadRuns(): PersistedRun[] {
  return readEnvelope().runs;
}

export function loadRun(threadId: string): PersistedRun | null {
  return readEnvelope().runs.find((r) => r.threadId === threadId) ?? null;
}

/** Upsert by threadId, moving the run to the front (newest-first). */
export function saveRun(snapshot: PersistedRun): void {
  const rest = readEnvelope().runs.filter((r) => r.threadId !== snapshot.threadId);
  writeEnvelope([snapshot, ...rest]);
}

export function deleteRun(threadId: string): void {
  writeEnvelope(readEnvelope().runs.filter((r) => r.threadId !== threadId));
}

export function clearAll(): void {
  if (isBrowser()) {
    try {
      window.localStorage.removeItem(STORAGE_KEY);
    } catch {
      /* ignore */
    }
  }
  refreshCache();
  emit();
}
