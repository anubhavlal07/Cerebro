import { BaseEdge, EdgeLabelRenderer, type Edge, type EdgeProps } from "@xyflow/react";

export interface LoopEdgeData extends Record<string, unknown> {
  /** Left-routing lane (0 = innermost). Set by the layout. */
  lane: number;
  /** Short plain-language label for the loop (e.g. "revise"). */
  loopLabel?: string;
}
export type LoopEdgeType = Edge<LoopEdgeData, "loop">;

/** How far left the innermost lane bows, and the gap added per outer lane. */
const BASE_OFFSET = 26;
const LANE_GAP = 22;
const CORNER = 9;

/**
 * A back-edge (revision loop) drawn as a rounded "return bus" that bows out to
 * the left of the vertical spine, so conditional loops are visible instead of
 * collapsing onto the forward edges. Both endpoints attach to the nodes' left
 * handles; the bus routes further left the higher its lane.
 */
export function LoopEdge({
  id,
  sourceX,
  sourceY,
  targetX,
  targetY,
  markerEnd,
  style,
  data,
  label,
}: EdgeProps<LoopEdgeType>) {
  const lane = data?.lane ?? 0;
  const bowX = Math.min(sourceX, targetX) - (BASE_OFFSET + lane * LANE_GAP);

  // Clamp the corner radius so short loops still round cleanly.
  const r = Math.min(CORNER, Math.abs(targetY - sourceY) / 2, Math.abs(sourceX - bowX) / 2);
  const vSign = targetY < sourceY ? -1 : 1;

  const path = [
    `M ${sourceX} ${sourceY}`,
    `L ${bowX + r} ${sourceY}`,
    `Q ${bowX} ${sourceY} ${bowX} ${sourceY + vSign * r}`,
    `L ${bowX} ${targetY - vSign * r}`,
    `Q ${bowX} ${targetY} ${bowX + r} ${targetY}`,
    `L ${targetX} ${targetY}`,
  ].join(" ");

  const labelText = data?.loopLabel ?? (typeof label === "string" ? label : undefined);
  const midY = (sourceY + targetY) / 2;

  return (
    <>
      <BaseEdge id={id} path={path} markerEnd={markerEnd} style={style} />
      {labelText ? (
        <EdgeLabelRenderer>
          <div
            className="graph-loop-label nodrag nopan"
            style={{ transform: `translate(-50%, -50%) translate(${bowX}px, ${midY}px)` }}
          >
            {labelText}
          </div>
        </EdgeLabelRenderer>
      ) : null}
    </>
  );
}
