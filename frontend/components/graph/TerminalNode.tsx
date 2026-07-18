import { Handle, Position, type Node, type NodeProps } from "@xyflow/react";
import clsx from "clsx";

import type { NodeState } from "@/lib/graph-model";

export interface TerminalNodeData extends Record<string, unknown> {
  label: string;
  state: NodeState;
}
export type TerminalNodeType = Node<TerminalNodeData, "terminal">;

const HANDLE_STYLE = { opacity: 0, width: 1, height: 1, border: "none", background: "transparent" };

export function TerminalNode({ data }: NodeProps<TerminalNodeType>) {
  return (
    <div className={clsx("graph-terminal", data.state === "done" && "is-done")} aria-label={data.label}>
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
