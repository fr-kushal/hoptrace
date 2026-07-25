"use client";

import { type GraphNode } from "@/lib/api";
import { formatPercentage } from "@/lib/utils";
import { FileText, ExternalLink, ShieldCheck, Tag } from "lucide-react";

interface EvidencePanelProps {
  node: GraphNode;
}

export function EvidencePanel({ node }: EvidencePanelProps) {
  return (
    <div className="flex flex-col gap-4 p-4 glass-panel h-full overflow-y-auto">
      <div className="flex items-center justify-between border-b border-border/50 pb-3">
        <h3 className="text-sm font-semibold flex items-center gap-2">
          <FileText className="w-4 h-4 text-brand-400" /> Hop #{node.hop_index + 1} Evidence
        </h3>
        <span className="text-xs text-muted-foreground uppercase">{node.hop_type}</span>
      </div>

      <div className="space-y-3 text-xs">
        <div>
          <span className="text-muted-foreground block mb-1">Statement:</span>
          <p className="font-medium text-foreground bg-surface-950/40 p-3 rounded-lg border border-white/5">
            {node.statement}
          </p>
        </div>

        {node.evidence && (
          <div>
            <span className="text-muted-foreground block mb-1">Supporting Evidence:</span>
            <p className="text-muted-foreground bg-surface-950/40 p-3 rounded-lg border border-white/5 leading-relaxed">
              {node.evidence}
            </p>
          </div>
        )}

        <div className="grid grid-cols-2 gap-2">
          <div className="glass-card p-2.5">
            <span className="text-muted-foreground block text-[10px]">Confidence</span>
            <span className="font-semibold text-brand-300">{formatPercentage(node.confidence)}</span>
          </div>
          <div className="glass-card p-2.5">
            <span className="text-muted-foreground block text-[10px]">Verifiability</span>
            <span className="font-semibold text-cyan-300">{formatPercentage(node.verifiability_score)}</span>
          </div>
        </div>

        {node.keywords && node.keywords.length > 0 && (
          <div>
            <span className="text-muted-foreground block mb-1">Extracted Keywords:</span>
            <div className="flex flex-wrap gap-1">
              {node.keywords.map((kw, i) => (
                <span
                  key={i}
                  className="px-2 py-0.5 rounded-md glass-card text-[10px] text-brand-300"
                >
                  #{kw}
                </span>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
