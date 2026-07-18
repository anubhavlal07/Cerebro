"use client";

import { useCallback, useEffect, useMemo, useReducer, useRef } from "react";
import { useQueryClient } from "@tanstack/react-query";

import {
  createThread,
  forkUrl,
  resumeUrl,
  runUrl,
  type ResumeRequest,
  type RunRequest,
} from "@/lib/client";
import { queryKeys } from "@/lib/queries";
import {
  asDraftPayload,
  asFinalPayload,
  streamRun,
  type Critique,
  type Finding,
  type GraphTopology,
  type InterruptEvent,
  type RunEvent,
  type RunMetrics,
  type StateResponse,
} from "@/lib/sse";
import { canonicalNode, type NodeStateMap } from "@/lib/graph-model";
import { loadRuns, saveRun, type PersistedRun } from "@/lib/runStorage";

export type RunPhase = "idle" | "running" | "awaiting" | "done" | "error";

export interface NarrationEntry {
  id: number;
  node: string;
  message: string;
}

interface RunState {
  threadId: string | null;
  question: string | null;
  phase: RunPhase;
  nodeStates: NodeStateMap;
  nodeMessages: Record<string, string>;
  findings: Finding[];
  reportText: string;
  isStreamingReport: boolean;
  critique: Critique | null;
  interrupt: InterruptEvent | null;
  narration: NarrationEntry[];
  liveState: StateResponse | null;
  metrics: RunMetrics | null;
  error: string | null;
  lastCheckpointId: string | null;
}

type Action =
  | { type: "reset-run"; threadId: string; question: string; ids: string[] }
  | { type: "reset-branch"; ids: string[] }
  | { type: "resume-begin" }
  | { type: "node-running"; node: string; message?: string }
  | { type: "node-done"; node: string }
  | { type: "node-error"; node: string }
  | { type: "finding"; finding: Finding }
  | { type: "sync-findings"; findings: Finding[] }
  | { type: "token"; text: string }
  | { type: "critique"; critique: Critique }
  | { type: "narrate"; node: string; message: string }
  | { type: "interrupt"; event: InterruptEvent }
  | { type: "state"; state: StateResponse }
  | { type: "metrics"; metrics: RunMetrics }
  | { type: "done"; checkpointId: string | null }
  | { type: "error"; message: string }
  | { type: "hydrate"; snapshot: PersistedRun };

const idleStates = (ids: string[]): NodeStateMap =>
  Object.fromEntries(ids.map((id) => [id, "idle" as const]));

const initialState: RunState = {
  threadId: null,
  question: null,
  phase: "idle",
  nodeStates: {},
  nodeMessages: {},
  findings: [],
  reportText: "",
  isStreamingReport: false,
  critique: null,
  interrupt: null,
  narration: [],
  liveState: null,
  metrics: null,
  error: null,
  lastCheckpointId: null,
};

let narrationSeq = 0;

function reducer(state: RunState, action: Action): RunState {
  switch (action.type) {
    case "reset-run": {
      const nodeStates = idleStates(action.ids);
      if ("__start__" in nodeStates) nodeStates.__start__ = "done";
      return {
        ...initialState,
        threadId: action.threadId,
        question: action.question,
        phase: "running",
        nodeStates,
      };
    }
    case "reset-branch": {
      const nodeStates = idleStates(action.ids);
      if ("__start__" in nodeStates) nodeStates.__start__ = "done";
      return {
        ...state,
        phase: "running",
        nodeStates,
        nodeMessages: {},
        findings: [],
        reportText: "",
        isStreamingReport: false,
        critique: null,
        interrupt: null,
        narration: [],
        metrics: null,
        error: null,
      };
    }
    case "resume-begin":
      return { ...state, phase: "running", interrupt: null, error: null, isStreamingReport: false };

    case "node-running":
      return {
        ...state,
        nodeStates: { ...state.nodeStates, [action.node]: "running" },
        nodeMessages: action.message
          ? { ...state.nodeMessages, [action.node]: action.message }
          : state.nodeMessages,
      };
    case "node-done":
      return { ...state, nodeStates: { ...state.nodeStates, [action.node]: "done" } };
    case "node-error":
      return { ...state, nodeStates: { ...state.nodeStates, [action.node]: "error" } };

    case "finding":
      return state.findings.some((f) => f.id === action.finding.id)
        ? state
        : { ...state, findings: [...state.findings, action.finding] };
    case "sync-findings":
      return action.findings.length >= state.findings.length
        ? { ...state, findings: action.findings }
        : state;

    case "token":
      return {
        ...state,
        phase: "running",
        isStreamingReport: true,
        reportText: (state.isStreamingReport ? state.reportText : "") + action.text,
      };
    case "critique":
      return { ...state, critique: action.critique };
    case "metrics":
      return { ...state, metrics: action.metrics };

    case "narrate":
      return {
        ...state,
        narration: [
          ...state.narration,
          { id: narrationSeq++, node: action.node, message: action.message },
        ],
      };

    case "interrupt": {
      const ev = action.event;
      let reportText = state.reportText;
      let critique = state.critique;
      if (ev.kind === "draft") reportText = asDraftPayload(ev).draft;
      if (ev.kind === "final") {
        const p = asFinalPayload(ev);
        reportText = p.report;
        critique = p.critique ?? critique;
      }
      return {
        ...state,
        phase: "awaiting",
        interrupt: ev,
        isStreamingReport: false,
        reportText,
        critique,
        nodeStates: { ...state.nodeStates, [ev.node]: "interrupted" },
      };
    }

    case "state": {
      const values = action.state.values;
      const findings = values?.findings ?? state.findings;
      let reportText = state.reportText;
      if (!state.isStreamingReport && !reportText && values?.draft_report) {
        reportText = values.draft_report;
      }
      return {
        ...state,
        liveState: action.state,
        findings: findings.length >= state.findings.length ? findings : state.findings,
        question: state.question ?? values?.research_question ?? null,
        reportText,
      };
    }

    case "done": {
      const nodeStates: NodeStateMap = { ...state.nodeStates };
      for (const [id, s] of Object.entries(nodeStates)) {
        if (s === "running" || s === "interrupted") nodeStates[id] = "done";
      }
      if ("__end__" in nodeStates) nodeStates.__end__ = "done";
      return {
        ...state,
        phase: "done",
        interrupt: null,
        isStreamingReport: false,
        lastCheckpointId: action.checkpointId,
        nodeStates,
      };
    }

    case "error": {
      const nodeStates: NodeStateMap = { ...state.nodeStates };
      for (const [id, s] of Object.entries(nodeStates)) {
        if (s === "running") nodeStates[id] = "error";
      }
      return { ...state, phase: "error", error: action.message, isStreamingReport: false, nodeStates };
    }

    case "hydrate": {
      // Restore a saved run. Normalize phase so a run saved mid-stream never renders as
      // "running" forever: awaiting if a gate is pending, keep done/error, else idle-with-data.
      const s = action.snapshot;
      const phase: RunPhase = s.interrupt
        ? "awaiting"
        : s.phase === "done" || s.phase === "error"
          ? s.phase
          : "idle";
      return {
        ...initialState,
        threadId: s.threadId,
        question: s.question,
        phase,
        nodeStates: s.nodeStates ?? {},
        nodeMessages: s.nodeMessages ?? {},
        findings: s.findings ?? [],
        reportText: s.reportText ?? "",
        isStreamingReport: false,
        critique: s.critique ?? null,
        interrupt: s.interrupt ?? null,
        narration: s.narration ?? [],
        metrics: s.metrics ?? null,
        lastCheckpointId: s.lastCheckpointId ?? null,
      };
    }

    default:
      return state;
  }
}

export interface ResearchRun extends RunState {
  start: (question: string, documentIds?: string[] | null) => Promise<void>;
  resume: (request: ResumeRequest) => Promise<void>;
  fork: (request: {
    checkpoint_id: string;
    values?: Record<string, unknown>;
    as_node?: string | null;
    decision?: ResumeRequest | null;
  }) => Promise<void>;
  cancel: () => void;
  /** Reopen a saved run from localStorage into the workspace. */
  hydrate: (snapshot: PersistedRun) => void;
  isBusy: boolean;
}

export function useResearchRun(topology: GraphTopology | undefined): ResearchRun {
  const [state, dispatch] = useReducer(reducer, initialState);
  const queryClient = useQueryClient();

  const abortRef = useRef<AbortController | null>(null);
  const threadIdRef = useRef<string | null>(null);
  const ids = useMemo(() => (topology?.nodes ?? []).map((n) => n.id), [topology]);
  const idsRef = useRef<string[]>(ids);
  idsRef.current = ids;
  const idSet = useMemo(() => new Set(ids), [ids]);
  const idSetRef = useRef<ReadonlySet<string>>(idSet);
  idSetRef.current = idSet;

  const invalidateThread = useCallback(
    (threadId: string) => {
      void queryClient.invalidateQueries({ queryKey: queryKeys.history(threadId) });
      void queryClient.invalidateQueries({ queryKey: queryKeys.state(threadId) });
    },
    [queryClient],
  );

  const handleEvent = useCallback(
    (event: RunEvent) => {
      const topologyIds = idSetRef.current;
      switch (event.type) {
        case "run_started":
          break;
        case "node_status": {
          const canon = canonicalNode(event.node, topologyIds);
          dispatch({ type: "node-running", node: canon, message: event.message });
          dispatch({ type: "narrate", node: event.node, message: event.message });
          break;
        }
        case "node": {
          const canon = canonicalNode(event.node, topologyIds);
          const isSubgraphStep = (event.namespace?.length ?? 0) > 0;
          dispatch(isSubgraphStep ? { type: "node-running", node: canon } : { type: "node-done", node: canon });
          break;
        }
        case "finding":
          dispatch({ type: "finding", finding: event.finding });
          break;
        case "token":
          dispatch({ type: "token", text: event.text });
          break;
        case "critique":
          dispatch({ type: "critique", critique: event.critique });
          if (event.critique.verdict === "revise") {
            dispatch({
              type: "narrate",
              node: "critic",
              message: event.critique.notes || "Sending the draft back for another pass.",
            });
          }
          break;
        case "interrupt":
          dispatch({ type: "interrupt", event });
          if (threadIdRef.current) invalidateThread(threadIdRef.current);
          break;
        case "run_metrics":
          dispatch({ type: "metrics", metrics: event.metrics });
          break;
        case "state":
          dispatch({ type: "state", state: event.state });
          if (threadIdRef.current) invalidateThread(threadIdRef.current);
          break;
        case "done":
          dispatch({ type: "done", checkpointId: event.checkpoint_id ?? null });
          if (threadIdRef.current) invalidateThread(threadIdRef.current);
          break;
        case "error":
          dispatch({ type: "error", message: event.message });
          break;
      }
    },
    [invalidateThread],
  );

  const openStream = useCallback(
    (url: string, body: unknown) => {
      abortRef.current?.abort();
      const controller = new AbortController();
      abortRef.current = controller;
      return streamRun(url, body, controller.signal, {
        onEvent: handleEvent,
        onError: (err) => dispatch({ type: "error", message: describeError(err) }),
      });
    },
    [handleEvent],
  );

  const start = useCallback(
    async (question: string, documentIds?: string[] | null) => {
      const trimmed = question.trim();
      if (!trimmed) return;
      abortRef.current?.abort();
      try {
        const controller = new AbortController();
        const threadId = await createThread(controller.signal);
        threadIdRef.current = threadId;
        dispatch({ type: "reset-run", threadId, question: trimmed, ids: idsRef.current });
        const body: RunRequest = { question: trimmed, document_ids: documentIds ?? null };
        await openStream(runUrl(threadId), body);
      } catch (err) {
        dispatch({ type: "error", message: describeError(err) });
      }
    },
    [openStream],
  );

  const resume = useCallback(
    async (request: ResumeRequest) => {
      const threadId = threadIdRef.current;
      if (!threadId) return;
      dispatch({ type: "resume-begin" });
      await openStream(resumeUrl(threadId), request);
    },
    [openStream],
  );

  const fork = useCallback(
    async (request: {
      checkpoint_id: string;
      values?: Record<string, unknown>;
      as_node?: string | null;
      decision?: ResumeRequest | null;
    }) => {
      const threadId = threadIdRef.current;
      if (!threadId) return;
      dispatch({ type: "reset-branch", ids: idsRef.current });
      await openStream(forkUrl(threadId), request);
    },
    [openStream],
  );

  const cancel = useCallback(() => {
    abortRef.current?.abort();
    abortRef.current = null;
  }, []);

  const hydrate = useCallback(
    (snapshot: PersistedRun) => {
      abortRef.current?.abort();
      threadIdRef.current = snapshot.threadId;
      const maxId = snapshot.narration.reduce((m, n) => Math.max(m, n.id), -1);
      narrationSeq = Math.max(narrationSeq, maxId + 1);
      dispatch({ type: "hydrate", snapshot });
      // If the backend still has this thread (SQLite checkpointer), refetch its live
      // state + checkpoint history so the timeline/inspector reconnect and resume works.
      invalidateThread(snapshot.threadId);
    },
    [invalidateThread],
  );

  // Autosave the run to localStorage (debounced to coalesce token streaming).
  const saveTimer = useRef<ReturnType<typeof setTimeout> | null>(null);
  useEffect(() => {
    if (!state.threadId || !state.question) return;
    const snapshot: PersistedRun = {
      threadId: state.threadId,
      question: state.question,
      phase: state.phase,
      nodeStates: state.nodeStates,
      nodeMessages: state.nodeMessages,
      findings: state.findings,
      reportText: state.reportText,
      critique: state.critique,
      interrupt: state.interrupt,
      narration: state.narration,
      metrics: state.metrics,
      lastCheckpointId: state.lastCheckpointId,
      savedAt: new Date().toISOString(),
    };
    if (saveTimer.current) clearTimeout(saveTimer.current);
    saveTimer.current = setTimeout(() => saveRun(snapshot), 600);
    return () => {
      if (saveTimer.current) clearTimeout(saveTimer.current);
    };
  }, [state]);

  // On first mount, restore the most recent saved run so a reload picks up where it left off.
  const restoredRef = useRef(false);
  useEffect(() => {
    if (restoredRef.current) return;
    restoredRef.current = true;
    const runs = loadRuns();
    if (runs.length > 0) hydrate(runs[0]);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => () => abortRef.current?.abort(), []);

  return {
    ...state,
    start,
    resume,
    fork,
    cancel,
    hydrate,
    isBusy: state.phase === "running",
  };
}

function describeError(err: unknown): string {
  if (err instanceof Error) return err.message;
  return "The run stream failed. The backend may be unreachable.";
}
