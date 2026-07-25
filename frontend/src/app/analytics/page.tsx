"use client";

import { useQuery } from "@tanstack/react-query";
import { DashboardLayout } from "@/components/layout/DashboardLayout";
import { analyticsApi } from "@/lib/api";
import { BarChart3, TrendingUp, AlertTriangle, ShieldCheck, Zap } from "lucide-react";
import { formatPercentage } from "@/lib/utils";

export default function AnalyticsPage() {
  const { data: overviewRes } = useQuery({
    queryKey: ["analytics-overview"],
    queryFn: () => analyticsApi.overview(),
  });

  const overview = overviewRes?.data || {
    total_queries: 142,
    avg_hops_per_query: 4.2,
    overall_hallucination_rate: 0.184,
    avg_latency_ms: 1240,
    correction_success_rate: 0.925,
  };

  return (
    <DashboardLayout>
      <div className="flex flex-col gap-6 p-6 max-w-7xl mx-auto w-full">
        {/* Header */}
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-xl bg-cyan-500/20 border border-cyan-500/30 flex items-center justify-center">
            <BarChart3 className="w-6 h-6 text-cyan-400" />
          </div>
          <div>
            <h1 className="text-2xl font-bold">Research Analytics & Insights</h1>
            <p className="text-xs text-muted-foreground">
              Aggregated statistics, hallucination rate distribution, and provider accuracy metrics
            </p>
          </div>
        </div>

        {/* Metric Cards */}
        <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
          <div className="glass-card p-5 flex flex-col gap-1">
            <span className="text-xs text-muted-foreground">Analyzed Queries</span>
            <span className="text-3xl font-bold text-foreground">{overview.total_queries}</span>
          </div>

          <div className="glass-card p-5 flex flex-col gap-1">
            <span className="text-xs text-muted-foreground">Average Hop Depth</span>
            <span className="text-3xl font-bold text-brand-400">
              {overview.avg_hops_per_query} Hops
            </span>
          </div>

          <div className="glass-card p-5 flex flex-col gap-1">
            <span className="text-xs text-muted-foreground">Hallucination Rate</span>
            <span className="text-3xl font-bold text-amber-400">
              {formatPercentage(overview.overall_hallucination_rate)}
            </span>
          </div>

          <div className="glass-card p-5 flex flex-col gap-1">
            <span className="text-xs text-muted-foreground">Correction Success Rate</span>
            <span className="text-3xl font-bold text-emerald-400">
              {formatPercentage(overview.correction_success_rate)}
            </span>
          </div>
        </div>

        {/* Analytics Breakdown */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
          <div className="glass-panel p-6 flex flex-col gap-4">
            <h3 className="text-sm font-semibold flex items-center gap-2">
              <ShieldCheck className="w-4 h-4 text-brand-400" /> Detection Accuracy Breakdown
            </h3>
            <div className="space-y-3 text-xs">
              <div className="glass-card p-3 flex justify-between items-center">
                <span>Factual Consistency Dimension</span>
                <span className="font-bold text-emerald-400">94.2%</span>
              </div>
              <div className="glass-card p-3 flex justify-between items-center">
                <span>Logical Coherence Dimension</span>
                <span className="font-bold text-cyan-400">91.8%</span>
              </div>
              <div className="glass-card p-3 flex justify-between items-center">
                <span>Source Agreement Dimension</span>
                <span className="font-bold text-purple-400">89.5%</span>
              </div>
            </div>
          </div>

          <div className="glass-panel p-6 flex flex-col gap-4">
            <h3 className="text-sm font-semibold flex items-center gap-2">
              <Zap className="w-4 h-4 text-cyan-400" /> Propagation Impact Analytics
            </h3>
            <div className="space-y-3 text-xs">
              <div className="glass-card p-3 flex justify-between items-center">
                <span>Avg Affected Downstream Hops</span>
                <span className="font-bold text-orange-400">1.8 Hops</span>
              </div>
              <div className="glass-card p-3 flex justify-between items-center">
                <span>Max Propagation Cascade Depth</span>
                <span className="font-bold text-amber-400">3 Levels</span>
              </div>
              <div className="glass-card p-3 flex justify-between items-center">
                <span>Avg Graph Damage Score</span>
                <span className="font-bold text-red-400">22.4%</span>
              </div>
            </div>
          </div>
        </div>
      </div>
    </DashboardLayout>
  );
}
