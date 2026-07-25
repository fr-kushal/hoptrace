"use client";

import { getRiskBadgeClass, formatPercentage } from "@/lib/utils";

interface RiskMeterProps {
  score: number;
  label?: string;
}

export function RiskMeter({ score, label }: RiskMeterProps) {
  const percentage = Math.min(100, Math.max(0, score * 100));

  let barColor = "bg-green-500";
  if (percentage >= 50) barColor = "bg-purple-500";
  else if (percentage >= 35) barColor = "bg-red-500";
  else if (percentage >= 20) barColor = "bg-amber-500";

  return (
    <div className="flex flex-col gap-1 w-full">
      {label && (
        <div className="flex justify-between text-xs text-muted-foreground">
          <span>{label}</span>
          <span className="font-semibold text-foreground">{formatPercentage(score)}</span>
        </div>
      )}
      <div className="w-full h-2 bg-surface-950/60 rounded-full overflow-hidden border border-white/5">
        <div
          className={`h-full rounded-full transition-all duration-500 ${barColor}`}
          style={{ width: `${percentage}%` }}
        />
      </div>
    </div>
  );
}
