"use client";

import { motion } from "framer-motion";
import { useState, useRef } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { useMutation } from "@tanstack/react-query";
import { toast } from "sonner";
import {
  Brain,
  Send,
  Loader2,
  Sparkles,
  ChevronDown,
  Settings2,
  AlertCircle,
  CheckCircle2,
  Zap,
  GitBranch,
  ShieldAlert,
} from "lucide-react";
import dynamic from "next/dynamic";
import { queriesApi, type QueryResponse } from "@/lib/api";
import { usePipelineStore } from "@/lib/store";
import { cn, formatLatency, formatPercentage } from "@/lib/utils";
import { DashboardLayout } from "@/components/layout/DashboardLayout";
import { HallucinationPanel } from "@/components/hallucination/HallucinationPanel";
import { PipelineTimeline } from "@/components/pipeline/PipelineTimeline";
import { CorrectionView } from "@/components/correction/CorrectionView";
import { RiskMeter } from "@/components/hallucination/RiskMeter";
import { PropagationView } from "@/components/propagation/PropagationView";
import { EvidencePanel } from "@/components/evidence/EvidencePanel";

const ReasoningGraphView = dynamic(
  () => import("@/components/graph/ReasoningGraphView").then((mod) => mod.ReasoningGraphView),
  {
    ssr: false,
    loading: () => (
      <div className="flex h-full min-h-[400px] w-full items-center justify-center rounded-xl border border-white/10 bg-slate-900/40 p-8 text-center text-sm text-slate-400">
        <div className="flex flex-col items-center gap-2">
          <div className="h-5 w-5 animate-spin rounded-full border-2 border-blue-500 border-t-transparent" />
          <span>Loading interactive reasoning graph...</span>
        </div>
      </div>
    ),
  }
);

const PROVIDERS = ["mock", "openai", "claude", "gemini", "ollama"] as const;

const EXAMPLE_QUESTIONS = [
  "Which country did the founder of Tesla immigrate from, and what famous physicist was born in the same country?",
  "Who wrote the novel that was adapted into the film that won the Academy Award for Best Picture in 1994?",
  "What is the capital city of the country where Marie Curie was born, and what river flows through that city?",
  "Which company acquired the search engine that eventually became Bing, and who was their CEO at the time?",
  "What programming language was created by the same person who invented the World Wide Web?",
];

const querySchema = z.object({
  question: z.string().min(5, "Question must be at least 5 characters").max(2000),
  provider: z.string().default("mock"),
  apply_correction: z.boolean().default(true),
  enable_propagation: z.boolean().default(true),
  context: z.string().default(""),
});

type QueryFormValues = z.infer<typeof querySchema>;

export default function DashboardPage() {
  const [showOptions, setShowOptions] = useState(false);
  const { currentQuery, isRunning, activeView, setCurrentQuery, setRunning, addToHistory, setActiveView, resetPipelineState } = usePipelineStore();

  const { register, handleSubmit, setValue, watch, formState: { errors } } = useForm<QueryFormValues>({
    resolver: zodResolver(querySchema),
    defaultValues: { provider: "mock", apply_correction: true, enable_propagation: true },
  });

  const mutation = useMutation({
    mutationFn: (data: QueryFormValues) =>
      queriesApi.execute({
        question: data.question,
        provider: data.provider,
        apply_correction: data.apply_correction,
        enable_propagation: data.enable_propagation,
        context: data.context,
      }),
    onMutate: () => {
      resetPipelineState();
      setRunning(true);
      toast.loading("Executing research pipeline...", { id: "pipeline" });
    },
    onSuccess: (response) => {
      const result = response.data;
      setCurrentQuery(result);
      addToHistory(result);
      setRunning(false);
      toast.success(
        `Analysis complete — ${result.total_hops} hops, ${result.hallucination_count} hallucinations detected`,
        { id: "pipeline" }
      );
    },
    onError: (error: any) => {
      setRunning(false);
      toast.error(`Pipeline failed: ${error?.response?.data?.detail || error.message}`, { id: "pipeline" });
    },
  });

  const onSubmit = (data: QueryFormValues) => {
    mutation.mutate(data);
  };

  const provider = watch("provider");

  return (
    <DashboardLayout>
      <div className="flex flex-col h-full gap-6 p-6">
        {/* ── Query Input ─────────────────────────────────────────────────── */}
        <motion.div
          initial={{ opacity: 0, y: -10 }}
          animate={{ opacity: 1, y: 0 }}
          className="glass-panel p-6"
        >
          <div className="flex items-center gap-2 mb-4">
            <Brain className="w-5 h-5 text-brand-400" />
            <h1 className="text-lg font-semibold">Multi-Hop Reasoning Analysis</h1>
            <span className="ml-auto text-xs text-muted-foreground">
              Stage 1: User Query
            </span>
          </div>

          <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
            {/* Question textarea */}
            <div className="relative">
              <textarea
                {...register("question")}
                placeholder="Enter a complex, multi-hop question to analyze..."
                rows={3}
                className={cn(
                  "w-full bg-surface-950/50 border rounded-xl px-4 py-3 text-sm",
                  "focus:outline-none focus:ring-2 focus:ring-brand-500/50",
                  "resize-none placeholder:text-muted-foreground/50 transition-all",
                  errors.question ? "border-red-500/50" : "border-border"
                )}
                onKeyDown={(e) => {
                  if (e.key === "Enter" && e.metaKey) handleSubmit(onSubmit)();
                }}
              />
              {errors.question && (
                <p className="text-xs text-red-400 mt-1">{errors.question.message}</p>
              )}
            </div>

            {/* Example questions */}
            <div className="flex flex-wrap gap-2">
              {EXAMPLE_QUESTIONS.slice(0, 3).map((q, i) => (
                <button
                  key={i}
                  type="button"
                  onClick={() => setValue("question", q)}
                  className="text-xs text-muted-foreground hover:text-foreground glass-card px-2 py-1 rounded-lg truncate max-w-[200px] transition-colors"
                >
                  <Sparkles className="inline w-3 h-3 mr-1 text-brand-400" />
                  {q.slice(0, 40)}…
                </button>
              ))}
            </div>

            <div className="flex items-center gap-3 flex-wrap">
              {/* Provider selector */}
              <select
                {...register("provider")}
                className="bg-surface-950/50 border border-border rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-brand-500/50"
              >
                {PROVIDERS.map((p) => (
                  <option key={p} value={p}>
                    {p.charAt(0).toUpperCase() + p.slice(1)}{p === "mock" ? " (Default)" : ""}
                  </option>
                ))}
              </select>

              {/* Options toggle */}
              <button
                type="button"
                onClick={() => setShowOptions(!showOptions)}
                className="flex items-center gap-1 text-xs text-muted-foreground hover:text-foreground glass-card px-3 py-2 rounded-lg transition-colors"
              >
                <Settings2 className="w-3 h-3" />
                Options
                <ChevronDown className={cn("w-3 h-3 transition-transform", showOptions && "rotate-180")} />
              </button>

              {/* Submit */}
              <button
                type="submit"
                disabled={isRunning}
                className={cn(
                  "ml-auto flex items-center gap-2 px-6 py-2.5 rounded-xl font-semibold text-sm transition-all",
                  "bg-brand-500 hover:bg-brand-400 text-white shadow-glow-brand",
                  "disabled:opacity-50 disabled:cursor-not-allowed"
                )}
              >
                {isRunning ? (
                  <><Loader2 className="w-4 h-4 animate-spin" />Analyzing…</>
                ) : (
                  <><Send className="w-4 h-4" />Run Pipeline</>
                )}
              </button>
            </div>

            {/* Options panel */}
            {showOptions && (
              <motion.div
                initial={{ opacity: 0, height: 0 }}
                animate={{ opacity: 1, height: "auto" }}
                className="flex gap-6 p-3 glass-card rounded-xl"
              >
                <label className="flex items-center gap-2 text-sm cursor-pointer">
                  <input type="checkbox" {...register("apply_correction")} className="w-4 h-4 rounded" />
                  <span>Apply Self-Correction</span>
                </label>
                <label className="flex items-center gap-2 text-sm cursor-pointer">
                  <input type="checkbox" {...register("enable_propagation")} className="w-4 h-4 rounded" />
                  <span>Propagation Analysis</span>
                </label>
              </motion.div>
            )}
          </form>
        </motion.div>

        {/* ── Results ─────────────────────────────────────────────────────── */}
        {currentQuery && (
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            className="flex flex-col gap-6 flex-1 min-h-0"
          >
            {/* Metrics Row */}
            <div className="grid grid-cols-2 md:grid-cols-5 gap-4">
              <MetricCard
                label="Total Hops"
                value={String(currentQuery.total_hops)}
                icon={<Brain className="w-4 h-4 text-brand-400" />}
              />
              <MetricCard
                label="Hallucinations"
                value={String(currentQuery.hallucination_count)}
                icon={<AlertCircle className="w-4 h-4 text-red-400" />}
                danger={currentQuery.hallucination_count > 0}
              />
              <MetricCard
                label="Risk Score"
                value={formatPercentage(currentQuery.overall_risk_score)}
                icon={<Zap className="w-4 h-4 text-amber-400" />}
                danger={currentQuery.overall_risk_score > 0.4}
              />
              <MetricCard
                label="Corrected"
                value={currentQuery.correction_applied ? "Yes" : "No"}
                icon={<CheckCircle2 className={cn("w-4 h-4", currentQuery.correction_applied ? "text-green-400" : "text-muted-foreground")} />}
                success={currentQuery.correction_applied}
              />
              <MetricCard
                label="Latency"
                value={formatLatency(currentQuery.latency_ms)}
                icon={<Zap className="w-4 h-4 text-cyan-400" />}
              />
            </div>

            {/* Answer panel (Before vs After) */}
            <div className="glass-panel p-5 space-y-4 border-brand-500/20">
              <div className="flex items-center justify-between">
                <h3 className="text-xs font-bold uppercase tracking-wider text-brand-300 flex items-center gap-2">
                  <Sparkles className="w-4 h-4 text-brand-400" />
                  Generated Answer Comparison (Before vs After Hops Correction)
                </h3>
                {currentQuery.correction_result && (
                  <button
                    type="button"
                    onClick={() => setActiveView("correction")}
                    className="text-xs text-brand-300 hover:text-brand-200 glass-card px-3 py-1 rounded-lg border border-brand-500/30 transition-all flex items-center gap-1.5 cursor-pointer"
                  >
                    View All Hop Answers (Before & After) →
                  </button>
                )}
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                {/* Original Answer Before Correction */}
                <div className="p-4 rounded-xl border border-red-500/25 bg-red-950/20 flex flex-col gap-2">
                  <div className="flex items-center justify-between">
                    <span className="text-[11px] font-bold text-red-400 uppercase tracking-wider">
                      Original Answer (Before Hops Correction)
                    </span>
                    <span className="text-[10px] px-2 py-0.5 rounded-full bg-red-500/20 text-red-300 font-medium">
                      {currentQuery.hallucination_count} Hallucinations
                    </span>
                  </div>
                  <p className="text-sm text-foreground/90 leading-relaxed">
                    {currentQuery.final_answer}
                  </p>
                </div>

                {/* Corrected Answer After Correction */}
                <div className="p-4 rounded-xl border border-emerald-500/30 bg-emerald-950/20 flex flex-col gap-2">
                  <div className="flex items-center justify-between">
                    <span className="text-[11px] font-bold text-emerald-400 uppercase tracking-wider flex items-center gap-1">
                      <CheckCircle2 className="w-3.5 h-3.5" />
                      Corrected Answer (After Hops Correction)
                    </span>
                    <span className="text-[10px] px-2 py-0.5 rounded-full bg-emerald-500/20 text-emerald-300 font-semibold">
                      {currentQuery.correction_applied ? "Verified Corrected" : "Original Valid"}
                    </span>
                  </div>
                  <p className="text-sm text-foreground font-medium leading-relaxed">
                    {currentQuery.corrected_answer || currentQuery.final_answer}
                  </p>
                </div>
              </div>
            </div>

            {/* Tab Navigation */}
            <div className="flex gap-1 glass-card p-1 rounded-xl w-fit">
              {([
                { key: "graph", label: "Reasoning Graph" },
                { key: "timeline", label: "Pipeline Timeline" },
                { key: "scores", label: "Hallucination Scores" },
                { key: "propagation", label: "Propagation" },
                { key: "correction", label: "Correction View" },
              ] as const).map((tab) => (
                <button
                  key={tab.key}
                  type="button"
                  onClick={() => setActiveView(tab.key)}
                  className={cn(
                    "px-4 py-2 rounded-lg text-xs font-medium transition-all duration-150 cursor-pointer select-none",
                    activeView === tab.key
                      ? "bg-brand-500/20 text-brand-300 border border-brand-500/30 shadow-sm"
                      : "text-muted-foreground hover:text-foreground hover:bg-white/5"
                  )}
                >
                  {tab.label}
                </button>
              ))}
            </div>

            {/* Tab Content */}
            <div className="flex-1 min-h-[520px] glass-panel overflow-hidden relative flex flex-col">
              {activeView === "graph" && (
                currentQuery.reasoning_graph ? (
                  <ReasoningGraphView
                    key={currentQuery.query_id}
                    graphData={currentQuery.reasoning_graph}
                    riskReport={currentQuery.risk_report}
                    propagationReport={currentQuery.propagation_report}
                  />
                ) : (
                  <EmptyTabView
                    icon={GitBranch}
                    title="No Reasoning Graph Data"
                    description="Reasoning dependency graph structure is not available for this query."
                  />
                )
              )}
              {activeView === "timeline" && (
                <PipelineTimeline
                  stageTimings={currentQuery.stage_timings}
                  totalHops={currentQuery.total_hops}
                  hallucinationCount={currentQuery.hallucination_count}
                />
              )}
              {activeView === "scores" && (
                currentQuery.risk_report ? (
                  <HallucinationPanel riskReport={currentQuery.risk_report} />
                ) : (
                  <EmptyTabView
                    icon={ShieldAlert}
                    title="No Hallucination Scores"
                    description="7-dimensional risk report was not computed for this query."
                  />
                )
              )}
              {activeView === "propagation" && (
                currentQuery.propagation_report ? (
                  <PropagationView propagationReport={currentQuery.propagation_report} />
                ) : (
                  <EmptyTabView
                    icon={Zap}
                    title="No Propagation Analysis"
                    description="Propagation analysis was either disabled or no hallucinated origin hops were found to propagate."
                  />
                )
              )}
              {activeView === "correction" && (
                currentQuery.correction_result ? (
                  <CorrectionView
                    correctionResult={currentQuery.correction_result}
                    graphData={currentQuery.reasoning_graph}
                  />
                ) : (
                  <EmptyTabView
                    icon={CheckCircle2}
                    title="No Self-Correction Data"
                    description="Selective self-correction was either disabled or no hallucinations required correction."
                  />
                )
              )}
            </div>
          </motion.div>
        )}

        {/* ── Empty state ──────────────────────────────────────────────────── */}
        {!currentQuery && !isRunning && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            className="flex-1 flex items-center justify-center"
          >
            <div className="text-center max-w-md">
              <div className="w-16 h-16 rounded-2xl glass-card flex items-center justify-center mx-auto mb-4">
                <Brain className="w-8 h-8 text-brand-400" />
              </div>
              <h2 className="text-xl font-semibold mb-2">Ready to Analyze</h2>
              <p className="text-sm text-muted-foreground">
                Enter a complex question above to run the full 9-stage research pipeline.
                The Mock provider works instantly without any API keys.
              </p>
            </div>
          </motion.div>
        )}

        {/* ── Running state ─────────────────────────────────────────────────── */}
        {isRunning && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            className="flex-1 flex items-center justify-center"
          >
            <div className="text-center">
              <div className="relative w-20 h-20 mx-auto mb-6">
                <div className="absolute inset-0 rounded-full border-2 border-brand-500/20 animate-ping" />
                <div className="absolute inset-2 rounded-full border-2 border-brand-500/40 animate-ping" style={{ animationDelay: "0.2s" }} />
                <div className="absolute inset-4 rounded-full border-2 border-brand-500 animate-spin" />
                <Brain className="absolute inset-0 m-auto w-8 h-8 text-brand-400" />
              </div>
              <p className="text-lg font-medium mb-2">Pipeline Running</p>
              <p className="text-sm text-muted-foreground">Executing all 9 research stages…</p>
            </div>
          </motion.div>
        )}
      </div>
    </DashboardLayout>
  );
}

function MetricCard({
  label,
  value,
  icon,
  danger = false,
  success = false,
}: {
  label: string;
  value: string;
  icon: React.ReactNode;
  danger?: boolean;
  success?: boolean;
}) {
  return (
    <div className={cn("metric-card", danger && "border-red-500/30", success && "border-green-500/30")}>
      <div className="flex items-center gap-2 mb-1">
        {icon}
        <span className="text-xs text-muted-foreground">{label}</span>
      </div>
      <div className={cn("text-xl font-bold", danger && "text-red-400", success && "text-green-400")}>
        {value}
      </div>
    </div>
  );
}

function EmptyTabView({
  icon: Icon,
  title,
  description,
}: {
  icon: React.ComponentType<{ className?: string }>;
  title: string;
  description: string;
}) {
  return (
    <div className="flex flex-col items-center justify-center p-12 text-center h-full min-h-[400px]">
      <div className="w-12 h-12 rounded-2xl glass-card flex items-center justify-center mb-4">
        <Icon className="w-6 h-6 text-muted-foreground" />
      </div>
      <h4 className="text-sm font-semibold text-foreground mb-1">{title}</h4>
      <p className="text-xs text-muted-foreground max-w-sm leading-relaxed">{description}</p>
    </div>
  );
}
