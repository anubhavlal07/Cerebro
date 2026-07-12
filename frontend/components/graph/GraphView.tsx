"use client";

import {
  Background,
  BackgroundVariant,
  Controls,
  MarkerType,
  ReactFlow,
  useEdgesState,
  useNodesState,
  type Edge,
} from "@xyflow/react";
import { useEffect, useMemo } from "react";

import type { LayoutResult } from "@/lib/graph-layout";
import { isTerminalNode, nodeRole, nodeTitle, type NodeStateMap } from "@/lib/graph-model";
import type { GraphTopology } from "@/lib/sse";

import { StageNode, type StageNodeType } from "./StageNode";
import { TerminalNode, type TerminalNodeType } from "./TerminalNode";

type AppNode = StageNodeType | TerminalNodeType;

// Registered once at module scope — React Flow requires stable identities.
const nodeTypes = { stage: StageNode, terminal: TerminalNode };

interface GraphViewProps {
  topology: GraphTopology;
  layout: LayoutResult;
  nodeStates: NodeStateMap;
  nodeMessages: Record<string, string>;
  interactive?: boolean;
  showControls?: boolean;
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
    const isBack = layout.backEdges.has(`${e.source}->${e.target}`);
    return {
      id: `${e.source}->${e.target}`,
      source: e.source,
      target: e.target,
      type: "smoothstep",
      label: e.label ?? undefined,
      labelShowBg: true,
      labelBgStyle: { fill: "var(--surface)" },
      labelStyle: { fill: "var(--ink-muted)", fontFamily: "var(--font-mono)", fontSize: 10 },
      data: { back: isBack },
    } satisfies Edge;
  });
}

function decorate(edge: Edge, states: NodeStateMap): Edge {
  const active = states[edge.source] === "running" || states[edge.target] === "running";
  const isBack = edge.data?.back === true;
  return {
    ...edge,
    animated: active,
    style: {
      stroke: active ? "var(--running)" : "var(--border)",
      strokeWidth: active ? 2 : 1.5,
      strokeDasharray: isBack ? "4 4" : undefined,
    },
    markerEnd: {
      type: MarkerType.ArrowClosed,
      width: 14,
      height: 14,
      color: active ? "var(--running)" : "var(--ink-muted)",
    },
  };
}

export function GraphView({
  topology,
  layout,
  nodeStates,
  nodeMessages,
  interactive = false,
  showControls = false,
  padding = 0.18,
}: GraphViewProps) {
  const [nodes, setNodes, onNodesChange] = useNodesState<AppNode>(
    // Positions are static; node data is synced by the effect below.
    useMemo(() => buildNodes(layout, nodeStates, nodeMessages), [layout]), // eslint-disable-line react-hooks/exhaustive-deps
  );
  const [edges, setEdges, onEdgesChange] = useEdgesState<Edge>(
    useMemo(() => buildEdges(topology, layout).map((e) => decorate(e, nodeStates)), [topology, layout]), // eslint-disable-line react-hooks/exhaustive-deps
  );

  // Sync node data (state + meta) in place so measured dimensions are kept.
  useEffect(() => {
    setNodes((prev) =>
      prev.map((n) => {
        const state = nodeStates[n.id] ?? "idle";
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
      onNodesChange={onNodesChange}
      onEdgesChange={onEdgesChange}
      fitView
      fitViewOptions={{ padding }}
      minZoom={0.3}
      maxZoom={1.6}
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
    </ReactFlow>
  );
}
