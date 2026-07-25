import { type ClassValue, clsx } from "clsx";
import { twMerge } from "tailwind-merge";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

export function getRiskLevel(score: number): "low" | "moderate" | "high" | "critical" {
  if (score < 0.2) return "low";
  if (score < 0.4) return "moderate";
  if (score < 0.55) return "high";
  return "critical";
}

export function getRiskColor(score: number): string {
  const level = getRiskLevel(score);
  return {
    low: "#22c55e",
    moderate: "#f59e0b",
    high: "#ef4444",
    critical: "#7c3aed",
  }[level];
}

export function getRiskBadgeClass(score: number): string {
  const level = getRiskLevel(score);
  return {
    low: "badge-low",
    moderate: "badge-moderate",
    high: "badge-high",
    critical: "badge-critical",
  }[level];
}

export function getHopTypeColor(hopType: string): string {
  const colors: Record<string, string> = {
    premise: "#60a5fa",
    reasoning: "#a78bfa",
    inference: "#34d399",
    conclusion: "#f59e0b",
    evidence: "#38bdf8",
  };
  return colors[hopType] || "#6b7280";
}

export function formatLatency(ms: number): string {
  if (ms < 1000) return `${Math.round(ms)}ms`;
  return `${(ms / 1000).toFixed(2)}s`;
}

export function formatCost(usd: number): string {
  if (usd === 0) return "Free";
  if (usd < 0.001) return `$${(usd * 1000).toFixed(3)}m`;
  return `$${usd.toFixed(4)}`;
}

export function formatPercentage(value: number, decimals = 1): string {
  return `${(value * 100).toFixed(decimals)}%`;
}

export function truncate(text: string, max = 100): string {
  if (text.length <= max) return text;
  return `${text.slice(0, max)}…`;
}

export function timeAgo(dateStr: string): string {
  const date = new Date(dateStr);
  const now = new Date();
  const diffMs = now.getTime() - date.getTime();
  const diffSec = Math.floor(diffMs / 1000);
  if (diffSec < 60) return `${diffSec}s ago`;
  const diffMin = Math.floor(diffSec / 60);
  if (diffMin < 60) return `${diffMin}m ago`;
  const diffH = Math.floor(diffMin / 60);
  if (diffH < 24) return `${diffH}h ago`;
  const diffD = Math.floor(diffH / 24);
  return `${diffD}d ago`;
}

export function downloadBlob(blob: Blob, filename: string): void {
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.click();
  URL.revokeObjectURL(url);
}

export function exportJson(data: unknown, filename: string): void {
  const json = JSON.stringify(data, null, 2);
  const blob = new Blob([json], { type: "application/json" });
  downloadBlob(blob, filename);
}

export function formatNumber(n: number, decimals = 0): string {
  if (n >= 1_000_000) return `${(n / 1_000_000).toFixed(1)}M`;
  if (n >= 1_000) return `${(n / 1_000).toFixed(1)}K`;
  return n.toFixed(decimals);
}
