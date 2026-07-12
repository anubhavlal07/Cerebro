import type { CheckpointInfo } from "@/lib/sse";

/* ---------------------------------------------------------------------------
 * The graph's visual state language (see DESIGN.md §Graph). Every node in the
 * topology is in exactly one of these at any moment during a run.
 * ------------------------------------------------------------------------- */
export type NodeState = "idle" | "queued" | "running" | "interrupted" | "done" | "error";

export type NodeStateMap = Record<string, NodeState>;

/** Human-readable titles for graph node ids (topology + research sub-nodes). */
const NODE_TITLES: Record<string, string> = {
  __start__: "Start",
  planner: "Planner",
  plan_gate: "Plan gate",
  research_team: "Research team",
  lead: "Lead",
  web_search_agent: "Web search",
  academic_agent: "Academic search",
  reduce: "Reduce",
  synthesizer: "Synthesizer",
  draft_gate: "Draft gate",
  critic: "Critic",
  finalize: "Finalize",
  __end__: "End",
};

/** Short role descriptors shown as the node meta line when idle. */
const NODE_ROLES: Record<string, string> = {
  __start__: "entry",
  planner: "decomposes the question",
  plan_gate: "human · approve plan",
  research_team: "parallel specialists",
  synthesizer: "drafts the report",
  draft_gate: "human · review draft",
  critic: "verifies claims",
  finalize: "human · approve report",
  __end__: "complete",
};

export const nodeTitle = (id: string): string => NODE_TITLES[id] ?? prettify(id);
export const nodeRole = (id: string): string => NODE_ROLES[id] ?? "";

/** Human-in-the-loop checkpoints — the nodes where a run pauses for your call. */
const GATE_NODES = new Set(["plan_gate", "draft_gate", "finalize"]);
export const isGateNode = (id: string): boolean => GATE_NODES.has(id);

/**
 * Plain-language labels for the conditional revision loops (the graph's
 * back-edges). Falls back to any label the topology already carries.
 */
const LOOP_LABELS: Record<string, string> = {
  "plan_gate->planner": "revise plan",
  "draft_gate->research_team": "dig deeper",
  "critic->synthesizer": "revise",
  "finalize->synthesizer": "changes",
};
export const loopLabel = (source: string, target: string, fallback?: string | null): string =>
  LOOP_LABELS[`${source}->${target}`] ?? fallback ?? "loop";

/** Overall run progress from the node-state map (terminals included). */
export function runProgress(states: NodeStateMap): { done: number; total: number; pct: number } {
  const values = Object.values(states);
  const total = values.length;
  if (total === 0) return { done: 0, total: 0, pct: 0 };
  const done = values.filter((s) => s === "done").length;
  return { done, total, pct: Math.round((done / total) * 100) };
}

function prettify(id: string): string {
  return id
    .replace(/^__|__$/g, "")
    .replace(/_/g, " ")
    .replace(/\b\w/g, (c) => c.toUpperCase());
}

/** The two collapsed terminal nodes get a distinct, minimal treatment. */
export const isTerminalNode = (id: string): boolean => id === "__start__" || id === "__end__";

/**
 * Map an SSE event's node id to the canonical topology node it belongs to.
 * The research subgraph emits internal node ids (`lead`, `web_search_agent`,
 * `academic_agent`, `reduce`) — all of which roll up to `research_team`.
 */
export function canonicalNode(id: string, topologyIds: ReadonlySet<string>): string {
  if (topologyIds.has(id)) return id;
  return "research_team";
}

/** Badge label per state (empty string = no badge, e.g. idle). */
export function stateBadge(state: NodeState): string {
  switch (state) {
    case "queued":
      return "queued";
    case "running":
      return "running";
    case "interrupted":
      return "needs you";
    case "done":
      return "done";
    case "error":
      return "error";
    default:
      return "";
  }
}

/* ---------------------------------------------------------------------------
 * Checkpoint labelling for the timeline. The backend gives us `next` (the
 * pending node) and `awaiting_input`; we turn that into plain language.
 * ------------------------------------------------------------------------- */
const CHECKPOINT_LABELS: Record<string, string> = {
  planner: "Planning the run",
  plan_gate: "Paused — approve plan",
  research_team: "Researching sub-questions",
  synthesizer: "Drafting the report",
  draft_gate: "Paused — review draft",
  critic: "Verifying claims",
  finalize: "Paused — approve report",
  __end__: "Run complete",
};

export function checkpointLabel(ck: CheckpointInfo): string {
  const next = ck.next?.[0];
  if (!next) return "Run complete";
  return CHECKPOINT_LABELS[next] ?? `Next: ${nodeTitle(next)}`;
}

/** Short checkpoint id for display (mono), e.g. `ckpt_1f17d70f`. */
export function shortCheckpointId(id: string): string {
  const head = id.split("-")[0] ?? id;
  return `ckpt_${head.slice(0, 8)}`;
}

export function formatClockTime(iso: string | null | undefined): string {
  if (!iso) return "--:--:--";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "--:--:--";
  return d.toLocaleTimeString([], {
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
    hour12: false,
  });
}
