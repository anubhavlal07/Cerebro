import type { GraphTopology } from "@/lib/sse";

export interface PositionedNode {
  id: string;
  x: number;
  y: number;
}

export interface LayoutResult {
  nodes: PositionedNode[];
  /** Set of "edge keys" (`source->target`) that loop backward (revise paths). */
  backEdges: ReadonlySet<string>;
  /** Left-routing lane index per back-edge key, so nested loops never overlap. */
  loopLanes: ReadonlyMap<string, number>;
  width: number;
  height: number;
}

const ROW_GAP = 74;
const COL_GAP = 184;
const NODE_W = 156;
const PAD_Y = 16;

const edgeKey = (s: string, t: string): string => `${s}->${t}`;

/**
 * Layered top-to-bottom layout for the research graph.
 *
 * The topology is a DAG with a few conditional back-edges (revise loops). We
 * classify back-edges with a DFS, rank nodes by longest forward path, then
 * spread same-rank nodes horizontally. The result is a clean vertical spine
 * that fits the narrow graph column, with loop edges drawn as returns.
 */
export function layoutTopology(topology: GraphTopology | undefined): LayoutResult {
  const nodes = topology?.nodes ?? [];
  const edges = topology?.edges ?? [];
  const ids = nodes.map((n) => n.id);

  if (ids.length === 0) {
    return { nodes: [], backEdges: new Set(), loopLanes: new Map(), width: NODE_W, height: ROW_GAP };
  }

  const forward = new Map<string, string[]>();
  for (const id of ids) forward.set(id, []);
  for (const e of edges) {
    if (forward.has(e.source)) forward.get(e.source)!.push(e.target);
  }

  // Classify back-edges (target currently on the DFS stack) so ranking uses a
  // pure DAG. Start from a source-like node when present.
  const backEdges = new Set<string>();
  const color = new Map<string, 0 | 1 | 2>(); // 0 white, 1 gray, 2 black
  for (const id of ids) color.set(id, 0);

  const dfs = (u: string): void => {
    color.set(u, 1);
    for (const v of forward.get(u) ?? []) {
      const c = color.get(v);
      if (c === 1) backEdges.add(edgeKey(u, v));
      else if (c === 0) dfs(v);
    }
    color.set(u, 2);
  };
  const roots = ids.filter((id) => !edges.some((e) => e.target === id));
  for (const r of roots.length ? roots : ids) if (color.get(r) === 0) dfs(r);
  for (const id of ids) if (color.get(id) === 0) dfs(id);

  // Longest-path ranking over forward (non-back) edges.
  const indeg = new Map<string, number>();
  for (const id of ids) indeg.set(id, 0);
  for (const e of edges) {
    if (backEdges.has(edgeKey(e.source, e.target))) continue;
    if (indeg.has(e.target)) indeg.set(e.target, (indeg.get(e.target) ?? 0) + 1);
  }

  const rank = new Map<string, number>();
  for (const id of ids) rank.set(id, 0);
  const queue = ids.filter((id) => (indeg.get(id) ?? 0) === 0);
  const workIndeg = new Map(indeg);
  while (queue.length) {
    const u = queue.shift() as string;
    const ru = rank.get(u) ?? 0;
    for (const v of forward.get(u) ?? []) {
      if (backEdges.has(edgeKey(u, v))) continue;
      rank.set(v, Math.max(rank.get(v) ?? 0, ru + 1));
      const nd = (workIndeg.get(v) ?? 0) - 1;
      workIndeg.set(v, nd);
      if (nd === 0) queue.push(v);
    }
  }

  // Group by rank preserving topology order for stable horizontal placement.
  const byRank = new Map<number, string[]>();
  for (const id of ids) {
    const r = rank.get(id) ?? 0;
    if (!byRank.has(r)) byRank.set(r, []);
    byRank.get(r)!.push(id);
  }

  const maxCount = Math.max(...[...byRank.values()].map((g) => g.length));
  const centerX = ((maxCount - 1) * COL_GAP) / 2;

  const positioned: PositionedNode[] = [];
  for (const [r, group] of [...byRank.entries()].sort((a, b) => a[0] - b[0])) {
    const startX = centerX - ((group.length - 1) * COL_GAP) / 2;
    group.forEach((id, i) => {
      positioned.push({ id, x: startX + i * COL_GAP, y: PAD_Y + r * ROW_GAP });
    });
  }

  // Assign each back-edge a left-routing lane. Loops whose vertical spans
  // overlap must sit in different lanes, or their return buses would draw on
  // top of each other. Shorter loops take the innermost lanes (closest to the
  // spine); longer ones bow further out.
  const rankOf = (id: string): number => rank.get(id) ?? 0;
  const loops = [...backEdges]
    .map((key) => {
      const [source, target] = key.split("->");
      return { key, lo: Math.min(rankOf(source), rankOf(target)), hi: Math.max(rankOf(source), rankOf(target)) };
    })
    .sort((a, b) => a.hi - a.lo - (b.hi - b.lo));

  const loopLanes = new Map<string, number>();
  const laneSpans: Array<Array<[number, number]>> = [];
  for (const loop of loops) {
    let lane = 0;
    while ((laneSpans[lane] ?? []).some(([lo, hi]) => loop.lo < hi && lo < loop.hi)) lane += 1;
    (laneSpans[lane] ??= []).push([loop.lo, loop.hi]);
    loopLanes.set(loop.key, lane);
  }

  const maxRank = Math.max(...[...rank.values()]);
  return {
    nodes: positioned,
    backEdges,
    loopLanes,
    width: maxCount * COL_GAP + NODE_W,
    height: PAD_Y * 2 + maxRank * ROW_GAP + 80,
  };
}
