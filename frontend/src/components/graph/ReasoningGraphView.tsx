"use client";

import { useMemo, useCallback } from "react";
import ReactFlow, {
  Background,
  Controls,
  MiniMap,
  useNodesState,
  useEdgesState,
  type Node,
  type Edge,
  Position,
  MarkerType,
} from "reactflow";
import "reactflow/dist/style.css";
import { type GraphData, type RiskReport, type PropagationReport } from "@/lib/api";
import { usePipelineStore, useUIStore } from "@/lib/store";
import { getRiskBadgeClass, getRiskLevel, truncate } from "@/lib/utils";
import { AlertTriangle, CheckCircle2, ShieldAlert } from "lucide-react";

interface ReasoningGraphViewProps {
  graphData: GraphData;
  riskReport: RiskReport | null;
  propagationReport: PropagationReport | null;
}

export function ReasoningGraphView({
  graphData,
  riskReport,
  propagationReport,
}: ReasoningGraphViewProps) {
  const { setSelectedHop } = usePipelineStore();
  const { setRightPanel } = useUIStore();

  const hallucinatedSet = useMemo(() => {
    return new Set(riskReport?.hallucinated_hops || []);
  }, [riskReport]);

  const propagationOriginSet = useMemo(() => {
    if (!propagationReport) return new Set<string>();
    return new Set(propagationReport.propagation_results.map((r) => r.origin_hop_id));
  }, [propagationReport]);

  const affectedHopsSet = useMemo(() => {
    if (!propagationReport) return new Set<string>();
    const affected = new Set<string>();
    propagationReport.propagation_results.forEach((r) => {
      r.affected_hop_ids.forEach((id) => affected.add(id));
    });
    return affected;
  }, [propagationReport]);

  const initialNodes: Node[] = useMemo(() => {
    return graphData.nodes.map((node) => {
      const isHallucinated = hallucinatedSet.has(node.id) || node.is_hallucinated;
      const isOrigin = propagationOriginSet.has(node.id);
      const isAffected = affectedHopsSet.has(node.id);

      let borderClass = "border-border";
      if (isHallucinated) borderClass = "border-red-500 bg-red-950/20";
      else if (isOrigin) borderClass = "border-amber-500 bg-amber-950/20";
      else if (isAffected) borderClass = "border-orange-500 bg-orange-950/10";
      else borderClass = "border-emerald-500/40 bg-emerald-950/10";

      return {
        id: node.id,
        position: { x: node.x ?? 100, y: node.y ?? 100 },
        data: {
          label: (
            <div className="p-3 max-w-xs flex flex-col gap-1.5">
              <div className="flex items-center justify-between gap-2">
                <span className="text-[10px] uppercase font-bold text-muted-foreground tracking-wider">
                  Hop #{node.hop_index + 1}
                </span>
                <span className={getRiskBadgeClass(node.risk_score)}>
                  {(node.risk_score * 100).toFixed(0)}% Risk
                </span>
              </div>
              <p className="text-xs font-medium text-foreground line-clamp-2">
                {node.statement}
              </p>
              <div className="flex items-center justify-between text-[10px] text-muted-foreground pt-1 border-t border-white/5">
                <span className="capitalize">{node.hop_type}</span>
                {isHallucinated ? (
                  <span className="flex items-center gap-1 text-red-400 font-semibold">
                    <ShieldAlert className="w-3 h-3" /> Hallucinated
                  </span>
                ) : (
                  <span className="flex items-center gap-1 text-emerald-400">
                    <CheckCircle2 className="w-3 h-3" /> Valid
                  </span>
                )}
              </div>
            </div>
          ),
          rawNode: node,
        },
        className: `rounded-xl glass-card transition-all cursor-pointer ${borderClass}`,
        sourcePosition: Position.Right,
        targetPosition: Position.Left,
      };
    });
  }, [graphData, hallucinatedSet, propagationOriginSet, affectedHopsSet]);

  const initialEdges: Edge[] = useMemo(() => {
    return graphData.edges.map((edge) => ({
      id: edge.id,
      source: edge.source,
      target: edge.target,
      animated: edge.dependency_strength > 0.7,
      style: { stroke: "#3b82f6", strokeWidth: Math.max(1.5, edge.dependency_strength * 3) },
      markerEnd: { type: MarkerType.ArrowClosed, color: "#3b82f6" },
    }));
  }, [graphData]);

  const [nodes, , onNodesChange] = useNodesState(initialNodes);
  const [edges, , onEdgesChange] = useEdgesState(initialEdges);

  const onNodeClick = useCallback(
    (_: React.MouseEvent, node: Node) => {
      setSelectedHop(node.id);
      setRightPanel(true, "node-detail");
    },
    [setSelectedHop, setRightPanel]
  );

  return (
    <div className="w-full h-full min-h-[500px] relative rounded-2xl overflow-hidden">
      <ReactFlow
        nodes={nodes}
        edges={edges}
        onNodesChange={onNodesChange}
        onEdgesChange={onEdgesChange}
        onNodeClick={onNodeClick}
        fitView
        className="bg-transparent"
      >
        <Background color="#334155" gap={16} size={1} />
        <Controls className="glass-card text-foreground" />
        <MiniMap
          nodeColor={(node) => {
            if (node.className?.includes("border-red-500")) return "#ef4444";
            if (node.className?.includes("border-amber-500")) return "#f59e0b";
            return "#10b981";
          }}
          className="glass-card"
        />
      </ReactFlow>
    </div>
  );
}
