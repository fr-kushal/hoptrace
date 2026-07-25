"use client";

import { type PropagationReport } from "@/lib/api";
import { formatPercentage } from "@/lib/utils";
import { Zap, AlertTriangle, GitCommit, ShieldAlert } from "lucide-react";

interface PropagationViewProps {
  propagationReport: PropagationReport;
}

export function PropagationView({ propagationReport }: PropagationViewProps) {
  return (
    <div className="flex flex-col gap-6 p-6 overflow-y-auto h-full">
      {/* Overview Cards */}
      <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
        <div className="glass-card p-4 flex flex-col gap-1">
          <span className="text-xs text-muted-foreground">Affected Hops</span>
          <span className="text-2xl font-bold text-orange-400">
            {propagationReport.total_affected_nodes} Hops
          </span>
        </div>
        <div className="glass-card p-4 flex flex-col gap-1">
          <span className="text-xs text-muted-foreground">Max Depth</span>
          <span className="text-2xl font-bold text-amber-400">
            {propagationReport.max_propagation_depth} Levels
          </span>
        </div>
        <div className="glass-card p-4 flex flex-col gap-1">
          <span className="text-xs text-muted-foreground">Risk Amplification</span>
          <span className="text-2xl font-bold text-red-400">
            {propagationReport.total_risk_amplification.toFixed(2)}x
          </span>
        </div>
        <div className="glass-card p-4 flex flex-col gap-1">
          <span className="text-xs text-muted-foreground">Graph Damage Score</span>
          <span className="text-2xl font-bold text-purple-400">
            {formatPercentage(propagationReport.graph_damage_score)}
          </span>
        </div>
      </div>

      {/* Summary */}
      {propagationReport.propagation_summary && (
        <div className="glass-card p-4 border-orange-500/20 bg-orange-950/10">
          <h4 className="text-xs font-semibold text-orange-400 uppercase tracking-wider mb-1 flex items-center gap-1.5">
            <Zap className="w-4 h-4" /> Propagation Summary
          </h4>
          <p className="text-xs text-muted-foreground leading-relaxed">
            {propagationReport.propagation_summary}
          </p>
        </div>
      )}

      {/* Propagation Details per Origin */}
      <div className="glass-card overflow-hidden">
        <div className="p-4 border-b border-border/50">
          <h3 className="text-sm font-semibold">Origin Hops & Downstream Cascade Impact</h3>
        </div>
        <div className="divide-y divide-border/30">
          {propagationReport.propagation_results.map((res) => (
            <div key={res.origin_hop_id} className="p-4 flex flex-col gap-3">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <ShieldAlert className="w-4 h-4 text-red-400" />
                  <span className="text-sm font-bold text-foreground">
                    Origin Hop #{res.origin_hop_id}
                  </span>
                </div>
                <span className="text-xs font-semibold text-red-400 bg-red-500/10 px-2.5 py-1 rounded-full border border-red-500/20">
                  Amplification: {res.risk_amplification.toFixed(2)}x
                </span>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-3 gap-3 text-xs">
                <div className="glass-card p-3">
                  <span className="text-muted-foreground block mb-1">Affected Descendants</span>
                  <span className="font-semibold text-foreground">
                    {res.affected_node_count} downstream hops ({res.affected_hop_ids.join(", ")})
                  </span>
                </div>
                <div className="glass-card p-3">
                  <span className="text-muted-foreground block mb-1">Cascade Depth</span>
                  <span className="font-semibold text-foreground">{res.propagation_depth} Hops</span>
                </div>
                <div className="glass-card p-3">
                  <span className="text-muted-foreground block mb-1">Max Edge Coupling</span>
                  <span className="font-semibold text-foreground">
                    {formatPercentage(res.max_dependency_strength)}
                  </span>
                </div>
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
