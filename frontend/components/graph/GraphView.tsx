"use client";

import {
  Background,
  BackgroundVariant,
  Controls,
  MarkerType,
  Panel,
  ReactFlow,
  useEdgesState,
  useNodesState,
  useReactFlow,
  type Edge,
} from "@xyflow/react";
import { useEffect, useMemo, useState } from "react";

import type { LayoutResult } from "@/lib/graph-layout";
import {
  isTerminalNode,
  loopLabel,
  nodeRole,
  nodeTitle,
  type NodeState,
  type NodeStateMap,
} from "@/lib/graph-model";
import type { GraphTopology } from "@/lib/sse";

import { LoopEdge } from "./LoopEdge";
import { StageNode, type StageNodeType } from "./StageNode";
import { TerminalNode, type TerminalNodeType } from "./TerminalNode";

type AppNode = StageNodeType | TerminalNodeType;

// Registered once at module scope — React Flow requires stable identities.
const nodeTypes = { stage: StageNode, terminal: TerminalNode };
const edgeTypes = { loop: LoopEdge };

const NODE_HALF_W = 78; // half of the 156px node, for centering the viewport

interface GraphViewProps {
  topology: GraphTopology;
  layout: LayoutResult;
  nodeStates: NodeStateMap;
  nodeMessages: Record<string, string>;
  interactive?: boolean;
  showControls?: boolean;
  showLegend?: boolean;
  padding?: number;
}

function metaFor(id: string, states: NodeStateMap, messages: Record<string, string>): string {
  if (states[id] === "running" && messages[id]) return messages[id];
  return nodeRole(id);
}

function buildNodes(
  layout: LayoutResult,
  states: NodeStateMap,
  messages: Record<string, string>,
): AppNode[] {
  return layout.nodes.map((pos) => {
    const state = states[pos.id] ?? "idle";
    if (isTerminalNode(pos.id)) {
      return {
        id: pos.id,
        type: "terminal",
        position: { x: pos.x, y: pos.y },
        data: { label: nodeTitle(pos.id), state },
        draggable: false,
        selectable: false,
      } satisfies TerminalNodeType;
    }
    return {
      id: pos.id,
      type: "stage",
      position: { x: pos.x, y: pos.y },
      data: { title: nodeTitle(pos.id), state, meta: metaFor(pos.id, states, messages) },
      draggable: false,
      selectable: false,
    } satisfies StageNodeType;
  });
}

function buildEdges(topology: GraphTopology, layout: LayoutResult): Edge[] {
  return (topology.edges ?? []).map((e) => {
    const key = `${e.source}->${e.target}`;
    const isBack = layout.backEdges.has(key);
    if (isBack) {
      return {
        id: key,
        source: e.source,
        target: e.target,
        sourceHandle: "ls",
        targetHandle: "lt",
        type: "loop",
        data: { back: true, lane: layout.loopLanes.get(key) ?? 0, loopLabel: loopLabel(e.source, e.target, e.label) },
      } satisfies Edge;
    }
    return {
      id: key,
      source: e.source,
      target: e.target,
      sourceHandle: "b",
      targetHandle: "t",
      type: "smoothstep",
      label: e.label ?? undefined,
      labelShowBg: true,
      labelBgStyle: { fill: "var(--surface)" },
      labelStyle: { fill: "var(--ink-muted)", fontFamily: "var(--font-mono)", fontSize: 10 },
      data: { back: false },
    } satisfies Edge;
  });
}

function decorate(edge: Edge, states: NodeStateMap): Edge {
  const active = states[edge.source] === "running" || states[edge.target] === "running";
  const isBack = edge.data?.back === true;
  const stroke = active
    ? "var(--running)"
    : isBack
      ? "color-mix(in oklab, var(--ink-muted) 45%, transparent)"
      : "color-mix(in oklab, var(--ink-muted) 32%, var(--border))";
  return {
    ...edge,
    animated: active,
    className: active ? "rf-edge-active" : undefined,
    style: {
      stroke,
      strokeWidth: active ? 2 : 1.5,
      strokeDasharray: isBack ? "5 4" : undefined,
    },
    markerEnd: {
      type: MarkerType.ArrowClosed,
      width: 15,
      height: 15,
      color: active ? "var(--running)" : "color-mix(in oklab, var(--ink-muted) 60%, var(--border))",
    },
  };
}

/** The node the eye should be on: an interrupt first, else the running frontier. */
function activeNodeId(states: NodeStateMap): string | null {
  let running: string | null = null;
  for (const [id, s] of Object.entries(states)) {
    if (s === "interrupted") return id;
    if (s === "running") running = id;
  }
  return running;
}

/**
 * Gently pans the viewport to keep the active node in view as the run's
 * frontier advances — the "watch it work" signature. Panning only fires when
 * the active node *changes*, so it never fights a user who is exploring.
 */
function FollowController({ activeId, layout }: { activeId: string | null; layout: LayoutResult }) {
  const { setCenter, getZoom } = useReactFlow();
  useEffect(() => {
    if (!activeId) return;
    const pos = layout.nodes.find((n) => n.id === activeId);
    if (!pos) return;
    const reduce =
      typeof window !== "undefined" && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const zoom = Math.min(Math.max(getZoom(), 0.7), 1.5);
    setCenter(pos.x + NODE_HALF_W, pos.y + 24, { zoom, duration: reduce ? 0 : 500 });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [activeId]);
  return null;
}

const LEGEND: Array<{ tone: string; label: string }> = [
  { tone: "running", label: "running" },
  { tone: "interrupt", label: "needs you" },
  { tone: "done", label: "done" },
  { tone: "error", label: "error" },
  { tone: "idle", label: "idle · queued" },
];

function Legend() {
  const [open, setOpen] = useState(false);
  if (!open) {
    return (
      <button type="button" className="graph-legend__toggle" onClick={() => setOpen(true)}>
        Key
      </button>
    );
  }
  return (
    <div className="graph-legend">
      <div className="graph-legend__head">
        <span>State key</span>
        <button type="button" aria-label="Hide key" onClick={() => setOpen(false)}>
          ×
        </button>
      </div>
      {LEGEND.map((row) => (
        <div key={row.tone} className="graph-legend__row">
          <span className="graph-legend__dot" data-tone={row.tone} />
          {row.label}
        </div>
      ))}
      <div className="graph-legend__row">
        <span className="graph-legend__bar" />
        your input
      </div>
    </div>
  );
}

export function GraphView({
  topology,
  layout,
  nodeStates,
  nodeMessages,
  interactive = false,
  showControls = false,
  showLegend = false,
  padding = 0.16,
}: GraphViewProps) {
  const [nodes, setNodes, onNodesChange] = useNodesState<AppNode>(
    // Positions are static; node data is synced by the effect below.
    useMemo(() => buildNodes(layout, nodeStates, nodeMessages), [layout]), // eslint-disable-line react-hooks/exhaustive-deps
  );
  const [edges, setEdges, onEdgesChange] = useEdgesState<Edge>(
    useMemo(() => buildEdges(topology, layout).map((e) => decorate(e, nodeStates)), [topology, layout]), // eslint-disable-line react-hooks/exhaustive-deps
  );

  const activeId = useMemo(() => activeNodeId(nodeStates), [nodeStates]);

  // Sync node data (state + meta) in place so measured dimensions are kept.
  useEffect(() => {
    setNodes((prev) =>
      prev.map((n) => {
        const state: NodeState = nodeStates[n.id] ?? "idle";
        if (n.type === "terminal") {
          return { ...n, data: { ...n.data, state } };
        }
        return { ...n, data: { ...n.data, state, meta: metaFor(n.id, nodeStates, nodeMessages) } };
      }),
    );
  }, [nodeStates, nodeMessages, setNodes]);

  // Re-decorate edges when the running frontier moves.
  useEffect(() => {
    setEdges((prev) => prev.map((e) => decorate(e, nodeStates)));
  }, [nodeStates, setEdges]);

  return (
    <ReactFlow
      className="rf-surface"
      nodes={nodes}
      edges={edges}
      nodeTypes={nodeTypes}
      edgeTypes={edgeTypes}
      onNodesChange={onNodesChange}
      onEdgesChange={onEdgesChange}
      fitView
      fitViewOptions={{ padding }}
      minZoom={0.25}
      maxZoom={2.2}
      nodesDraggable={false}
      nodesConnectable={false}
      elementsSelectable={false}
      panOnDrag={interactive}
      zoomOnScroll={interactive}
      zoomOnPinch={interactive}
      zoomOnDoubleClick={interactive}
      preventScrolling={interactive}
      proOptions={{ hideAttribution: false }}
    >
      <Background variant={BackgroundVariant.Dots} gap={16} size={1} color="color-mix(in oklab, var(--ink) 8%, transparent)" />
      {showControls ? <Controls showInteractive={false} /> : null}
      {showLegend ? (
        <Panel position="top-left" className="graph-legend-panel">
          <Legend />
        </Panel>
      ) : null}
      {interactive ? <FollowController activeId={activeId} layout={layout} /> : null}
    </ReactFlow>
  );
}
