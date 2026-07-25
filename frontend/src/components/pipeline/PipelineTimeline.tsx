"use client";

import { formatLatency } from "@/lib/utils";
import { CheckCircle2, Clock, Zap, Brain, ShieldAlert, GitBranch } from "lucide-react";

interface PipelineTimelineProps {
  stageTimings: Record<string, number>;
  totalHops: number;
  hallucinationCount: number;
}

const STAGES = [
  { key: "cot_generation", name: "1. Chain of Thought Generation", icon: Brain },
  { key: "hop_extraction", name: "2. Atomic Hop Extraction", icon: GitBranch },
  { key: "graph_construction", name: "3. Reasoning Dependency Graph", icon: GitBranch },
  { key: "hallucination_detection", name: "4. 7-Dimensional Hallucination Detection", icon: ShieldAlert },
  { key: "propagation_analysis", name: "5. Dependency Propagation Analysis", icon: Zap },
  { key: "self_correction", name: "6. Selective Self-Correction", icon: CheckCircle2 },
];

export function PipelineTimeline({
  stageTimings,
  totalHops,
  hallucinationCount,
}: PipelineTimelineProps) {
  const totalMs = Object.values(stageTimings || {}).reduce((acc, curr) => acc + curr, 0);

  return (
    <div className="flex flex-col gap-6 p-6 overflow-y-auto h-full">
      {/* Header */}
      <div className="glass-card p-4 flex items-center justify-between">
        <div className="flex items-center gap-3">
          <Clock className="w-5 h-5 text-brand-400" />
          <div>
            <h3 className="text-sm font-semibold">Pipeline Stage Timings</h3>
            <p className="text-xs text-muted-foreground">
              Total Execution Time: <span className="text-brand-300 font-bold">{formatLatency(totalMs)}</span>
            </p>
          </div>
        </div>
        <div className="flex items-center gap-4 text-xs">
          <div className="glass-card px-3 py-1.5">
            <span className="text-muted-foreground">Extracted Hops: </span>
            <span className="font-bold text-foreground">{totalHops}</span>
          </div>
          <div className="glass-card px-3 py-1.5">
            <span className="text-muted-foreground">Hallucinations: </span>
            <span className="font-bold text-red-400">{hallucinationCount}</span>
          </div>
        </div>
      </div>

      {/* Stage cards */}
      <div className="space-y-3">
        {STAGES.map((stage, idx) => {
          const latency = stageTimings?.[stage.key] ?? 0;
          const percentage = totalMs > 0 ? (latency / totalMs) * 100 : 0;
          const Icon = stage.icon;

          return (
            <div
              key={stage.key}
              className="glass-card p-4 flex flex-col gap-2 hover:border-white/20 transition-colors"
            >
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-3">
                  <div className="w-8 h-8 rounded-lg bg-brand-500/10 border border-brand-500/20 flex items-center justify-center">
                    <Icon className="w-4 h-4 text-brand-400" />
                  </div>
                  <span className="text-sm font-medium">{stage.name}</span>
                </div>
                <div className="flex items-center gap-3 text-xs">
                  <span className="text-muted-foreground">{percentage.toFixed(1)}%</span>
                  <span className="font-mono font-bold text-brand-300">
                    {formatLatency(latency)}
                  </span>
                </div>
              </div>

              {/* Progress bar */}
              <div className="w-full h-1.5 bg-surface-950/60 rounded-full overflow-hidden border border-white/5">
                <div
                  className="h-full bg-gradient-to-r from-brand-500 to-cyan-400 rounded-full transition-all duration-500"
                  style={{ width: `${percentage}%` }}
                />
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
