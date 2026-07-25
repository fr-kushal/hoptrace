"use client";

import { DashboardLayout } from "@/components/layout/DashboardLayout";
import { usePipelineStore } from "@/lib/store";
import { History, Brain, AlertCircle, Zap, ArrowRight, Trash2 } from "lucide-react";
import { formatPercentage, timeAgo } from "@/lib/utils";
import { useRouter } from "next/navigation";

export default function QueryHistoryPage() {
  const { queryHistory, setCurrentQuery, clearHistory } = usePipelineStore();
  const router = useRouter();

  const handleSelectQuery = (query: any) => {
    setCurrentQuery(query);
    router.push("/dashboard");
  };

  return (
    <DashboardLayout>
      <div className="flex flex-col gap-6 p-6 max-w-7xl mx-auto w-full">
        {/* Header */}
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-amber-500/20 border border-amber-500/30 flex items-center justify-center">
              <History className="w-6 h-6 text-amber-400" />
            </div>
            <div>
              <h1 className="text-2xl font-bold">Query History</h1>
              <p className="text-xs text-muted-foreground">
                Review past multi-hop reasoning graph analyses, hallucination scores, and corrections
              </p>
            </div>
          </div>

          {queryHistory.length > 0 && (
            <button
              onClick={() => clearHistory()}
              className="flex items-center gap-2 px-3 py-2 rounded-lg glass-card text-xs text-red-400 hover:border-red-500/30 transition-colors"
            >
              <Trash2 className="w-3.5 h-3.5" /> Clear History
            </button>
          )}
        </div>

        {/* History List */}
        {queryHistory.length === 0 ? (
          <div className="glass-panel p-12 text-center flex flex-col items-center gap-3">
            <Brain className="w-12 h-12 text-muted-foreground/30" />
            <h3 className="text-base font-semibold">No History Recorded</h3>
            <p className="text-xs text-muted-foreground max-w-sm">
              Run a query on the dashboard to analyze multi-hop reasoning chains and save results here.
            </p>
          </div>
        ) : (
          <div className="space-y-3">
            {queryHistory.map((q) => (
              <div
                key={q.query_id}
                onClick={() => handleSelectQuery(q)}
                className="glass-card p-4 flex flex-col md:flex-row items-start md:items-center justify-between gap-4 hover:border-brand-500/40 cursor-pointer transition-all"
              >
                <div className="flex items-start gap-3 max-w-2xl">
                  <div className="w-8 h-8 rounded-lg bg-brand-500/10 border border-brand-500/20 flex items-center justify-center shrink-0 mt-0.5">
                    <Brain className="w-4 h-4 text-brand-400" />
                  </div>
                  <div>
                    <h4 className="text-sm font-medium line-clamp-1">{q.question}</h4>
                    <p className="text-xs text-muted-foreground line-clamp-1 mt-0.5">
                      Answer: {q.final_answer}
                    </p>
                  </div>
                </div>

                <div className="flex items-center gap-4 text-xs shrink-0 self-end md:self-center">
                  <div className="glass-card px-2.5 py-1">
                    <span className="text-muted-foreground">Hops: </span>
                    <span className="font-bold text-foreground">{q.total_hops}</span>
                  </div>

                  <div className="glass-card px-2.5 py-1">
                    <span className="text-muted-foreground">Hallucinations: </span>
                    <span className="font-bold text-red-400">{q.hallucination_count}</span>
                  </div>

                  <div className="glass-card px-2.5 py-1">
                    <span className="text-muted-foreground">Risk: </span>
                    <span className="font-bold text-amber-400">
                      {formatPercentage(q.overall_risk_score)}
                    </span>
                  </div>

                  <ArrowRight className="w-4 h-4 text-muted-foreground" />
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </DashboardLayout>
  );
}
