import type { CheckpointInfo } from "@/lib/sse";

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

/** Fuller, teaching-oriented descriptions shown in each node's hover tooltip. */
const NODE_DESCRIPTIONS: Record<string, string> = {
  __start__: "Entry point — the run begins here.",
  planner: "Supervisor: breaks your question into 4–6 focused sub-questions and routes each to a specialist.",
  plan_gate: "Human gate #1 — the run pauses so you can review, edit, or approve the plan before work starts.",
  research_team:
    "A compiled subgraph: a lead fans the sub-questions out to web / academic / corpus specialists in parallel (Send API), then reduces their findings.",
  lead: "Fans the sub-questions out to the specialists and gathers their findings.",
  web_search_agent: "Web specialist — searches the live web (Tavily) and extracts grounded findings.",
  academic_agent: "Academic specialist — searches papers (arXiv) and extracts grounded findings.",
  corpus_agent: "Corpus specialist — retrieves passages from your uploaded documents (hybrid vector + full-text).",
  reduce: "Merges the specialists' findings back into shared state.",
  synthesizer: "Writes the cited, research-paper-style report from the gathered findings.",
  draft_gate: "Human gate #2 — review or edit the draft before it goes to verification.",
  critic: "Checks every claim against the findings; can send the draft back for a bounded number of revisions.",
  finalize: "Human gate #3 — approve the final report, or request changes for another pass.",
  __end__: "The run is complete and fully checkpointed.",
};
export const nodeDescription = (id: string): string => NODE_DESCRIPTIONS[id] ?? nodeRole(id);

/** Human-in-the-loop checkpoints — the nodes where a run pauses for your call. */
const GATE_NODES = new Set(["plan_gate", "draft_gate", "finalize"]);
export const isGateNode = (id: string): boolean => GATE_NODES.has(id);

/** Plain-language labels for the conditional revision loops (graph back-edges). */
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

/** Map an SSE event's node id to the canonical topology node (research sub-nodes roll up to research_team). */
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
