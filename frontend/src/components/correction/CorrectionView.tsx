"use client";

import { useState } from "react";
import { type CorrectionResult, type GraphData } from "@/lib/api";
import { formatPercentage } from "@/lib/utils";
import {
  CheckCircle2,
  ShieldCheck,
  Sparkles,
  AlertTriangle,
  Table as TableIcon,
  LayoutList,
} from "lucide-react";

interface CorrectionViewProps {
  correctionResult: CorrectionResult;
  graphData?: GraphData | null;
}

export function CorrectionView({ correctionResult, graphData }: CorrectionViewProps) {
  const [viewMode, setViewMode] = useState<"table" | "cards">("table");

  // Build a lookup map of hop deltas with multiple fallback keys for robust matching
  const deltaMap = new Map<string, any>();
  (correctionResult.hop_deltas || []).forEach((d) => {
    const rawId = String(d.hop_id);
    deltaMap.set(rawId, d);
    // Also store normalized keys (e.g. "hop_1", "1")
    const numericPart = rawId.replace(/\D/g, "");
    if (numericPart) {
      deltaMap.set(numericPart, d);
      deltaMap.set(`hop_${numericPart}`, d);
    }
  });

  // Extract all hops from graphData, or fall back to corrected_hops / hop_deltas
  const rawNodes = graphData?.nodes || [];
  const fallbackHops: any[] = (correctionResult as any).corrected_hops || [];

  const allNodes: Array<{
    id: string;
    hop_index: number;
    hop_type: string;
    statement: string;
    is_hallucinated?: boolean;
    risk_score?: number;
  }> =
    rawNodes.length > 0
      ? rawNodes
      : fallbackHops.length > 0
      ? fallbackHops.map((h, idx) => ({
          id: h.hop_id || `hop_${idx + 1}`,
          hop_index: h.hop_index ?? idx,
          hop_type: h.hop_type || "reasoning",
          statement: h.statement || "",
          is_hallucinated: false,
          risk_score: 0.1,
        }))
      : (correctionResult.hop_deltas || []).map((d, idx) => ({
          id: d.hop_id || `hop_${idx + 1}`,
          hop_index: idx,
          hop_type: "correction",
          statement: d.original_statement,
          is_hallucinated: true,
          risk_score: d.original_risk_score,
        }));

  return (
    <div className="flex flex-col gap-6 p-6 overflow-y-auto h-full">
      {/* ── Metrics Header ───────────────────────────────────────────────── */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <div className="glass-card p-4 flex flex-col gap-1">
          <span className="text-xs text-muted-foreground">Total Hops Corrected</span>
          <span className="text-2xl font-bold text-emerald-400">
            {correctionResult.corrections_count} Hops
          </span>
        </div>
        <div className="glass-card p-4 flex flex-col gap-1">
          <span className="text-xs text-muted-foreground font-medium">Overall Improvement</span>
          <span className="text-2xl font-bold text-brand-300">
            +{formatPercentage(correctionResult.overall_improvement)}
          </span>
        </div>
        <div className="glass-card p-4 flex flex-col gap-1">
          <span className="text-xs text-muted-foreground">Correction Latency</span>
          <span className="text-2xl font-bold text-cyan-400">
            {correctionResult.correction_latency_ms}ms
          </span>
        </div>
      </div>

      {/* ── Prominent Final Answer Comparison ────────────────────────────── */}
      <div className="glass-card p-5 border-brand-500/20">
        <h3 className="text-sm font-semibold mb-3 flex items-center gap-2">
          <Sparkles className="w-4 h-4 text-brand-400" />
          Final Answer Comparison (Before vs After Selective Correction)
        </h3>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {/* Before Answer */}
          <div className="glass-card p-4 border-red-500/30 bg-red-950/20 flex flex-col gap-2">
            <div className="flex items-center justify-between">
              <span className="text-[11px] font-bold text-red-400 uppercase tracking-wider flex items-center gap-1.5">
                <AlertTriangle className="w-3.5 h-3.5" />
                Original Answer (Before Hops Correction)
              </span>
              <span className="text-[10px] px-2 py-0.5 rounded-full bg-red-500/20 text-red-300 font-medium">
                Uncorrected
              </span>
            </div>
            <p className="text-sm text-foreground/90 leading-relaxed">
              {correctionResult.original_answer}
            </p>
          </div>

          {/* After Answer */}
          <div className="glass-card p-4 border-emerald-500/30 bg-emerald-950/20 flex flex-col gap-2">
            <div className="flex items-center justify-between">
              <span className="text-[11px] font-bold text-emerald-400 uppercase tracking-wider flex items-center gap-1.5">
                <ShieldCheck className="w-3.5 h-3.5" />
                Final Answer (After Selective Correction)
              </span>
              <span className="text-[10px] px-2 py-0.5 rounded-full bg-emerald-500/20 text-emerald-300 font-semibold">
                Verified Answer
              </span>
            </div>
            <p className="text-sm text-foreground leading-relaxed font-medium">
              {correctionResult.corrected_answer}
            </p>
          </div>
        </div>
      </div>

      {/* ── Complete Hop-by-Hop Breakdown (Table & Card Views) ────────────── */}
      <div className="glass-card overflow-hidden flex flex-col min-h-[350px]">
        {/* Table Header & View Mode Switcher */}
        <div className="p-4 border-b border-border/50 flex flex-wrap items-center justify-between gap-3">
          <div>
            <h3 className="text-sm font-semibold">Step-by-Step Reasoning Hops (Before vs After)</h3>
            <p className="text-xs text-muted-foreground mt-0.5">
              Exact hop statements and answers evaluated before and after targeted graph correction.
            </p>
          </div>

          <div className="flex items-center gap-3">
            {/* View Mode Toggle Buttons */}
            <div className="flex gap-1 glass-card p-1 rounded-xl border border-border/50">
              <button
                type="button"
                onClick={() => setViewMode("table")}
                className={`px-3 py-1.5 rounded-lg text-xs flex items-center gap-1.5 transition-all cursor-pointer select-none ${
                  viewMode === "table"
                    ? "bg-brand-500/20 text-brand-300 border border-brand-500/30 font-bold shadow-sm"
                    : "text-muted-foreground hover:text-foreground hover:bg-white/5"
                }`}
              >
                <TableIcon className="w-3.5 h-3.5" />
                Table View
              </button>
              <button
                type="button"
                onClick={() => setViewMode("cards")}
                className={`px-3 py-1.5 rounded-lg text-xs flex items-center gap-1.5 transition-all cursor-pointer select-none ${
                  viewMode === "cards"
                    ? "bg-brand-500/20 text-brand-300 border border-brand-500/30 font-bold shadow-sm"
                    : "text-muted-foreground hover:text-foreground hover:bg-white/5"
                }`}
              >
                <LayoutList className="w-3.5 h-3.5" />
                Card View
              </button>
            </div>

            <span className="text-xs font-semibold px-3 py-1.5 rounded-full bg-brand-500/10 text-brand-300 border border-brand-500/20">
              {allNodes.length} Reasoning Hops Total
            </span>
          </div>
        </div>

        {/* ── TABLE VIEW ──────────────────────────────────────────────────── */}
        {viewMode === "table" ? (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs border-collapse">
              <thead className="bg-surface-950/80 border-b border-border/50 text-muted-foreground uppercase text-[10px] tracking-wider font-semibold">
                <tr>
                  <th className="p-3.5 w-20">Hop</th>
                  <th className="p-3.5 w-24">Type</th>
                  <th className="p-3.5 min-w-[280px]">Before Hop Statement / Answer</th>
                  <th className="p-3.5 min-w-[280px]">After Hop Statement / Answer</th>
                  <th className="p-3.5 w-28">Risk Δ</th>
                  <th className="p-3.5 w-28">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border/30 font-mono">
                {allNodes.length > 0 ? (
                  allNodes.map((node) => {
                    const nodeNum = String(node.hop_index + 1);
                    const delta =
                      deltaMap.get(node.id) ||
                      deltaMap.get(nodeNum) ||
                      deltaMap.get(`hop_${nodeNum}`);
                    const isCorrected = Boolean(delta);

                    return (
                      <tr key={node.id} className="hover:bg-white/[0.02] transition-colors">
                        {/* Hop Index */}
                        <td className="p-3.5 font-bold text-brand-300 whitespace-nowrap font-sans">
                          Hop #{node.hop_index + 1}
                        </td>

                        {/* Hop Type */}
                        <td className="p-3.5 text-muted-foreground capitalize font-sans whitespace-nowrap">
                          {node.hop_type}
                        </td>

                        {/* Before Statement */}
                        <td className={`p-3.5 ${isCorrected ? "bg-red-950/20 text-red-200 border-l-2 border-red-500" : "text-muted-foreground"}`}>
                          <p className="leading-relaxed whitespace-pre-wrap">
                            {delta ? delta.original_statement : node.statement}
                          </p>
                          {delta && (
                            <span className="text-[10px] text-red-400 block mt-1.5 font-sans font-semibold">
                              Original Risk: {(delta.original_risk_score * 100).toFixed(0)}%
                            </span>
                          )}
                        </td>

                        {/* After Statement */}
                        <td className={`p-3.5 ${isCorrected ? "bg-emerald-950/20 text-emerald-200 border-l-2 border-emerald-500 font-medium" : "text-foreground"}`}>
                          <p className="leading-relaxed whitespace-pre-wrap">
                            {delta ? delta.corrected_statement : node.statement}
                          </p>
                          {delta && (
                            <span className="text-[10px] text-emerald-400 block mt-1.5 font-sans font-semibold">
                              Corrected Risk: {(delta.corrected_risk_score * 100).toFixed(0)}%
                            </span>
                          )}
                        </td>

                        {/* Risk Delta */}
                        <td className="p-3.5 font-sans whitespace-nowrap">
                          {isCorrected ? (
                            <span className="text-emerald-400 font-bold text-[11px]">
                              {(delta.original_risk_score * 100).toFixed(0)}% → {(delta.corrected_risk_score * 100).toFixed(0)}%
                            </span>
                          ) : (
                            <span className="text-muted-foreground text-[11px]">—</span>
                          )}
                        </td>

                        {/* Status Badge */}
                        <td className="p-3.5 font-sans whitespace-nowrap">
                          {isCorrected ? (
                            <span className="px-2.5 py-0.5 rounded-full text-[10px] font-semibold bg-emerald-500/10 text-emerald-300 border border-emerald-500/20">
                              Corrected
                            </span>
                          ) : node.is_hallucinated ? (
                            <span className="px-2.5 py-0.5 rounded-full text-[10px] font-medium bg-amber-500/10 text-amber-300 border border-amber-500/20">
                              Flagged
                            </span>
                          ) : (
                            <span className="px-2.5 py-0.5 rounded-full text-[10px] bg-emerald-500/5 text-emerald-400/80 border border-emerald-500/10">
                              Verified
                            </span>
                          )}
                        </td>
                      </tr>
                    );
                  })
                ) : (
                  <tr>
                    <td colSpan={6} className="p-8 text-center text-muted-foreground font-sans">
                      No reasoning hop data available for display.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        ) : (
          /* ── CARD VIEW ────────────────────────────────────────────────────── */
          <div className="divide-y divide-border/30">
            {allNodes.map((node) => {
              const nodeNum = String(node.hop_index + 1);
              const delta =
                deltaMap.get(node.id) ||
                deltaMap.get(nodeNum) ||
                deltaMap.get(`hop_${nodeNum}`);
              const isCorrected = Boolean(delta);

              return (
                <div key={node.id} className="p-4 flex flex-col gap-3 hover:bg-white/[0.01] transition-colors">
                  <div className="flex items-center justify-between text-xs">
                    <div className="flex items-center gap-2">
                      <span className="font-bold text-brand-300 text-sm">
                        Hop #{node.hop_index + 1}
                      </span>
                      <span className="text-[11px] text-muted-foreground capitalize bg-surface-950/60 px-2 py-0.5 rounded border border-border/40">
                        {node.hop_type}
                      </span>
                    </div>

                    {isCorrected ? (
                      <span className="text-emerald-400 font-semibold bg-emerald-500/10 px-2.5 py-0.5 rounded-full border border-emerald-500/20 text-[11px] flex items-center gap-1">
                        <CheckCircle2 className="w-3 h-3" />
                        Corrected: Risk {(delta.original_risk_score * 100).toFixed(0)}% → {(delta.corrected_risk_score * 100).toFixed(0)}%
                      </span>
                    ) : node.is_hallucinated ? (
                      <span className="text-amber-400 font-medium bg-amber-500/10 px-2.5 py-0.5 rounded-full border border-amber-500/20 text-[11px]">
                        Flagged Risk ({((node.risk_score || 0) * 100).toFixed(0)}%)
                      </span>
                    ) : (
                      <span className="text-emerald-400/80 font-normal bg-emerald-500/5 px-2.5 py-0.5 rounded-full border border-emerald-500/10 text-[11px]">
                        ✓ Verified Valid (Unchanged)
                      </span>
                    )}
                  </div>

                  <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
                    {/* Before Hop Statement/Answer */}
                    <div className={`p-3 rounded-xl border transition-all ${
                      isCorrected
                        ? "bg-red-950/20 border-red-500/30 text-red-200"
                        : "bg-surface-950/40 border-border/60 text-muted-foreground"
                    }`}>
                      <span className="text-[10px] uppercase font-bold text-red-400 tracking-wider block mb-1.5">
                        Before Hop Statement / Claim:
                      </span>
                      <p className="text-xs leading-relaxed font-mono text-foreground/90 whitespace-pre-wrap">
                        {delta ? delta.original_statement : node.statement}
                      </p>
                    </div>

                    {/* After Hop Statement/Answer */}
                    <div className={`p-3 rounded-xl border transition-all ${
                      isCorrected
                        ? "bg-emerald-950/20 border-emerald-500/30 text-emerald-200"
                        : "bg-surface-950/40 border-border/60 text-foreground/90"
                    }`}>
                      <span className="text-[10px] uppercase font-bold text-emerald-400 tracking-wider block mb-1.5">
                        After Hop Statement / Claim:
                      </span>
                      <p className="text-xs leading-relaxed font-mono text-foreground whitespace-pre-wrap">
                        {delta ? delta.corrected_statement : node.statement}
                      </p>
                    </div>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>
    </div>
  );
}
