"use client";

import { type RiskReport } from "@/lib/api";
import { RiskMeter } from "./RiskMeter";
import { getRiskBadgeClass, formatPercentage } from "@/lib/utils";
import { ShieldAlert, CheckCircle2, AlertTriangle } from "lucide-react";

interface HallucinationPanelProps {
  riskReport: RiskReport;
}

export function HallucinationPanel({ riskReport }: HallucinationPanelProps) {
  return (
    <div className="flex flex-col gap-6 p-6 overflow-y-auto h-full">
      {/* Overview header */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <div className="glass-card p-4 flex flex-col gap-2">
          <span className="text-xs text-muted-foreground">Overall Graph Risk</span>
          <RiskMeter score={riskReport.overall_risk_score} />
        </div>
        <div className="glass-card p-4 flex flex-col justify-center">
          <span className="text-xs text-muted-foreground">Graph Integrity</span>
          <span className="text-2xl font-bold text-emerald-400">
            {formatPercentage(riskReport.graph_integrity_score ?? (1 - riskReport.overall_risk_score))}
          </span>
        </div>
        <div className="glass-card p-4 flex flex-col justify-center">
          <span className="text-xs text-muted-foreground">Detected Hallucinations</span>
          <span className="text-2xl font-bold text-red-400">
            {riskReport.hallucination_count} / {riskReport.hop_scores.length} Hops
          </span>
        </div>
      </div>

      {/* Summary explanation */}
      {riskReport.explanation && (
        <div className="glass-card p-4 border-brand-500/20 bg-brand-500/5">
          <h4 className="text-xs font-semibold text-brand-300 uppercase tracking-wider mb-1">
            Detector Analysis
          </h4>
          <p className="text-xs text-muted-foreground leading-relaxed">
            {riskReport.explanation}
          </p>
        </div>
      )}

      {/* Detailed hop risk table */}
      <div className="glass-card overflow-hidden">
        <div className="p-4 border-b border-border/50 flex items-center justify-between">
          <h3 className="text-sm font-semibold">7-Dimensional Risk Breakdown</h3>
          <span className="text-xs text-muted-foreground">
            Per-hop multi-dimensional hallucination metrics
          </span>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-surface-950/50 border-b border-border/50 text-muted-foreground">
              <tr>
                <th className="p-3 font-medium">Hop</th>
                <th className="p-3 font-medium">Statement</th>
                <th className="p-3 font-medium">Status</th>
                <th className="p-3 font-medium">Composite Risk</th>
                <th className="p-3 font-medium">Factual</th>
                <th className="p-3 font-medium">Coherence</th>
                <th className="p-3 font-medium">Agreement</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border/30">
              {riskReport.hop_scores.map((score) => (
                <tr key={score.hop_id} className="hover:bg-white/5 transition-colors">
                  <td className="p-3 font-bold text-brand-300 whitespace-nowrap">
                    Hop #{score.hop_index + 1}
                  </td>
                  <td className="p-3 max-w-sm">
                    <p className="truncate font-medium">{score.statement}</p>
                    {score.explanation && (
                      <p className="text-[10px] text-muted-foreground truncate mt-0.5">
                        {score.explanation}
                      </p>
                    )}
                  </td>
                  <td className="p-3 whitespace-nowrap">
                    {score.is_hallucinated ? (
                      <span className="inline-flex items-center gap-1 text-red-400 font-semibold bg-red-500/10 px-2 py-0.5 rounded-full border border-red-500/20">
                        <ShieldAlert className="w-3 h-3" /> Hallucinated
                      </span>
                    ) : (
                      <span className="inline-flex items-center gap-1 text-emerald-400 bg-emerald-500/10 px-2 py-0.5 rounded-full border border-emerald-500/20">
                        <CheckCircle2 className="w-3 h-3" /> Valid
                      </span>
                    )}
                  </td>
                  <td className="p-3 whitespace-nowrap">
                    <span className={getRiskBadgeClass(score.composite_risk_score)}>
                      {formatPercentage(score.composite_risk_score)}
                    </span>
                  </td>
                  <td className="p-3 whitespace-nowrap text-muted-foreground">
                    {formatPercentage(score.factual_consistency)}
                  </td>
                  <td className="p-3 whitespace-nowrap text-muted-foreground">
                    {formatPercentage(score.logical_consistency)}
                  </td>
                  <td className="p-3 whitespace-nowrap text-muted-foreground">
                    {formatPercentage(score.source_agreement)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
