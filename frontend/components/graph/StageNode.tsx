import { Handle, NodeToolbar, Position, type Node, type NodeProps } from "@xyflow/react";
import clsx from "clsx";
import { useState } from "react";

import type { NodeState } from "@/lib/graph-model";
import { isGateNode, nodeDescription, stateBadge } from "@/lib/graph-model";

export interface StageNodeData extends Record<string, unknown> {
  title: string;
  state: NodeState;
  meta: string;
}
export type StageNodeType = Node<StageNodeData, "stage">;

const STATE_CLASS: Record<NodeState, string> = {
  idle: "",
  queued: "is-queued",
  running: "is-running",
  interrupted: "is-interrupted",
  done: "is-done",
  error: "is-error",
};

const STATE_LABEL: Record<NodeState, string> = {
  idle: "idle",
  queued: "queued",
  running: "running",
  interrupted: "needs your input",
  done: "done",
  error: "error",
};

const HANDLE_STYLE = { opacity: 0, width: 1, height: 1, border: "none", background: "transparent" };

export function StageNode({ id, data }: NodeProps<StageNodeType>) {
  const badge = stateBadge(data.state);
  const gate = isGateNode(id);
  const [hovered, setHovered] = useState(false);
  return (
    <div
      className={clsx("graph-node", STATE_CLASS[data.state], gate && "is-gate")}
      tabIndex={0}
      role="listitem"
      aria-label={`${data.title} — ${STATE_LABEL[data.state]}${gate ? ", your input" : ""}. ${data.meta}`}
      onMouseEnter={() => setHovered(true)}
      onMouseLeave={() => setHovered(false)}
      onFocus={() => setHovered(true)}
      onBlur={() => setHovered(false)}
    >
      <NodeToolbar isVisible={hovered} position={Position.Top} offset={10} className="graph-tooltip">
        <div className="graph-tooltip__title">
          {data.title}
          {gate ? <span className="graph-tooltip__tag">human gate</span> : null}
        </div>
        <p className="graph-tooltip__body">{nodeDescription(id)}</p>
      </NodeToolbar>
      {gate ? <span className="graph-node__gatebar" aria-hidden="true" /> : null}
      <Handle id="t" type="target" position={Position.Top} style={HANDLE_STYLE} isConnectable={false} />
      <Handle id="lt" type="target" position={Position.Left} style={HANDLE_STYLE} isConnectable={false} />
      <div className="flex items-center gap-[7px]">
        <span className="graph-node__dot" aria-hidden="true" />
        <span className="min-w-0 flex-1 truncate font-mono text-[12px] font-medium leading-4 tracking-[-0.01em] text-ink">
          {data.title}
        </span>
      </div>
      <div className="mt-[5px] flex items-center gap-2">
        <span className="min-w-0 flex-1 truncate font-mono text-[11px] leading-4 text-ink-muted">
          {data.meta}
        </span>
        {badge ? <span className="graph-node__badge shrink-0">{badge}</span> : null}
      </div>
      <Handle id="b" type="source" position={Position.Bottom} style={HANDLE_STYLE} isConnectable={false} />
      <Handle id="ls" type="source" position={Position.Left} style={HANDLE_STYLE} isConnectable={false} />
    </div>
  );
}
