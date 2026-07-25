"use client";

import { useQuery } from "@tanstack/react-query";
import { DashboardLayout } from "@/components/layout/DashboardLayout";
import { datasetsApi } from "@/lib/api";
import { Database, Download, FileText, CheckCircle2, Layers } from "lucide-react";

const HARDCODED_DATASETS = [
  {
    name: "HotpotQA",
    description: "Multi-hop question answering dataset over Wikipedia with strong reasoning chains.",
    samples: "112,847",
    hops: "2-4 Hops",
    status: "Ready",
  },
  {
    name: "FEVER",
    description: "Fact extraction and verification dataset requiring multi-step evidence validation.",
    samples: "185,445",
    hops: "1-3 Hops",
    status: "Ready",
  },
  {
    name: "MuSiQue",
    description: "Multi-hop questions with explicitly annotated composition chains and dependencies.",
    samples: "25,000",
    hops: "2-4 Hops",
    status: "Ready",
  },
  {
    name: "StrategyQA",
    description: "Implicit multi-step reasoning requiring commonsense and factual knowledge hops.",
    samples: "2,780",
    hops: "2-5 Hops",
    status: "Ready",
  },
  {
    name: "2WikiMultiHopQA",
    description: "Multi-hop QA dataset over Wikipedia with structured evidence paths and path types.",
    samples: "192,606",
    hops: "2-4 Hops",
    status: "Ready",
  },
];

export default function DatasetsPage() {
  const { data: datasetsRes } = useQuery({
    queryKey: ["datasets-list"],
    queryFn: () => datasetsApi.list(),
  });

  return (
    <DashboardLayout>
      <div className="flex flex-col gap-6 p-6 max-w-7xl mx-auto w-full">
        {/* Header */}
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-xl bg-teal-500/20 border border-teal-500/30 flex items-center justify-center">
            <Database className="w-6 h-6 text-teal-400" />
          </div>
          <div>
            <h1 className="text-2xl font-bold">Research Datasets</h1>
            <p className="text-xs text-muted-foreground">
              Unified multi-hop reasoning datasets with preprocessed schema and automated download pipelines
            </p>
          </div>
        </div>

        {/* Dataset Grid */}
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {HARDCODED_DATASETS.map((ds) => (
            <div key={ds.name} className="glass-card p-5 flex flex-col justify-between gap-4">
              <div>
                <div className="flex items-center justify-between mb-2">
                  <span className="text-xs font-mono font-bold text-brand-300 uppercase">
                    {ds.name}
                  </span>
                  <span className="inline-flex items-center gap-1 text-[10px] px-2 py-0.5 rounded-full bg-emerald-500/10 text-emerald-400 border border-emerald-500/20 font-semibold">
                    <CheckCircle2 className="w-3 h-3" /> {ds.status}
                  </span>
                </div>
                <p className="text-xs text-muted-foreground leading-relaxed">
                  {ds.description}
                </p>
              </div>

              <div className="space-y-2 border-t border-border/40 pt-3 text-xs">
                <div className="flex justify-between text-muted-foreground">
                  <span>Samples</span>
                  <span className="font-semibold text-foreground">{ds.samples}</span>
                </div>
                <div className="flex justify-between text-muted-foreground">
                  <span>Reasoning Complexity</span>
                  <span className="font-semibold text-foreground">{ds.hops}</span>
                </div>
              </div>
            </div>
          ))}
        </div>
      </div>
    </DashboardLayout>
  );
}
