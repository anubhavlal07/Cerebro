import { Handle, NodeToolbar, Position, type Node, type NodeProps } from "@xyflow/react";
import clsx from "clsx";
import { useState } from "react";

import { nodeDescription, type NodeState } from "@/lib/graph-model";

export interface TerminalNodeData extends Record<string, unknown> {
  label: string;
  state: NodeState;
}
export type TerminalNodeType = Node<TerminalNodeData, "terminal">;

const HANDLE_STYLE = { opacity: 0, width: 1, height: 1, border: "none", background: "transparent" };

export function TerminalNode({ id, data }: NodeProps<TerminalNodeType>) {
  const [hovered, setHovered] = useState(false);
  return (
    <div
      className={clsx("graph-terminal", data.state === "done" && "is-done")}
      aria-label={data.label}
      tabIndex={0}
      onMouseEnter={() => setHovered(true)}
      onMouseLeave={() => setHovered(false)}
      onFocus={() => setHovered(true)}
      onBlur={() => setHovered(false)}
    >
      <NodeToolbar isVisible={hovered} position={Position.Top} offset={10} className="graph-tooltip">
        <div className="graph-tooltip__title">{data.label}</div>
        <p className="graph-tooltip__body">{nodeDescription(id)}</p>
      </NodeToolbar>
      <Handle id="t" type="target" position={Position.Top} style={HANDLE_STYLE} isConnectable={false} />
      <span
        aria-hidden="true"
        className={clsx(
          "h-[7px] w-[7px] rounded-full",
          data.state === "done" ? "bg-done shadow-[0_0_0_3px_var(--done-tint)]" : "bg-idle",
        )}
      />
      {data.label}
      <Handle id="b" type="source" position={Position.Bottom} style={HANDLE_STYLE} isConnectable={false} />
    </div>
  );
}
