"use client";

import { useQuery } from "@tanstack/react-query";
import { DashboardLayout } from "@/components/layout/DashboardLayout";
import { experimentsApi } from "@/lib/api";
import { FlaskConical, Play, Plus, BarChart, CheckCircle2, Clock } from "lucide-react";
import { formatPercentage, timeAgo } from "@/lib/utils";

export default function ExperimentsPage() {
  const { data: experimentsRes, isLoading } = useQuery({
    queryKey: ["experiments-list"],
    queryFn: () => experimentsApi.list(),
  });

  const experiments = experimentsRes?.data?.items || experimentsRes?.data || [];

  return (
    <DashboardLayout>
      <div className="flex flex-col gap-6 p-6 max-w-7xl mx-auto w-full">
        {/* Header */}
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-blue-500/20 border border-blue-500/30 flex items-center justify-center">
              <FlaskConical className="w-6 h-6 text-blue-400" />
            </div>
            <div>
              <h1 className="text-2xl font-bold">Experiment Engine</h1>
              <p className="text-xs text-muted-foreground">
                Run comparative multi-hop benchmark evaluations across datasets and LLM providers
              </p>
            </div>
          </div>
          <button className="flex items-center gap-2 px-4 py-2.5 rounded-xl bg-brand-500 hover:bg-brand-400 text-white text-xs font-semibold shadow-glow-brand transition-all">
            <Plus className="w-4 h-4" /> New Experiment
          </button>
        </div>

        {/* Experiment cards */}
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {isLoading ? (
            <div className="col-span-full glass-panel p-8 text-center text-xs text-muted-foreground">
              Loading research experiments...
            </div>
          ) : Array.isArray(experiments) && experiments.length > 0 ? (
            experiments.map((exp: any) => (
              <div key={exp.id} className="glass-card p-5 flex flex-col justify-between gap-4">
                <div>
                  <div className="flex items-center justify-between mb-2">
                    <span className="text-xs font-mono text-brand-300 font-semibold uppercase">
                      {exp.dataset_name || "HotpotQA"}
                    </span>
                    <span className="text-[10px] px-2 py-0.5 rounded-full bg-emerald-500/10 text-emerald-400 border border-emerald-500/20">
                      {exp.status || "completed"}
                    </span>
                  </div>
                  <h3 className="text-base font-semibold mb-1">{exp.name || "Benchmark Run"}</h3>
                  <p className="text-xs text-muted-foreground line-clamp-2">
                    {exp.description || "Multi-hop reasoning hallucination evaluation"}
                  </p>
                </div>

                <div className="space-y-2 border-t border-border/40 pt-3 text-xs">
                  <div className="flex justify-between text-muted-foreground">
                    <span>Provider</span>
                    <span className="font-semibold text-foreground uppercase">{exp.provider_name || "mock"}</span>
                  </div>
                  <div className="flex justify-between text-muted-foreground">
                    <span>Sample Size</span>
                    <span className="font-semibold text-foreground">{exp.num_samples || 100} queries</span>
                  </div>
                </div>
              </div>
            ))
          ) : (
            <div className="col-span-full glass-panel p-12 text-center flex flex-col items-center gap-3">
              <FlaskConical className="w-10 h-10 text-brand-400/50" />
              <h3 className="text-base font-semibold">No Experiments Found</h3>
              <p className="text-xs text-muted-foreground max-w-sm">
                Create a new experiment to benchmark hallucination detection and selective self-correction on multi-hop datasets.
              </p>
            </div>
          )}
        </div>
      </div>
    </DashboardLayout>
  );
}
