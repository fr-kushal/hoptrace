"use client";

import { useQuery } from "@tanstack/react-query";
import { DashboardLayout } from "@/components/layout/DashboardLayout";
import { adminApi } from "@/lib/api";
import {
  ShieldCheck,
  Activity,
  Cpu,
  HardDrive,
  Database,
  Terminal,
  RefreshCw,
  Server,
} from "lucide-react";
import { formatPercentage } from "@/lib/utils";

export default function AdminPage() {
  const { data: systemRes, isLoading: isSystemLoading, refetch: refetchSystem } = useQuery({
    queryKey: ["admin-system"],
    queryFn: () => adminApi.system(),
    refetchInterval: 10000,
  });

  const { data: statsRes, isLoading: isStatsLoading } = useQuery({
    queryKey: ["admin-stats"],
    queryFn: () => adminApi.stats(),
  });

  const { data: redisRes } = useQuery({
    queryKey: ["admin-redis"],
    queryFn: () => adminApi.redisInfo(),
  });

  const system = systemRes?.data;
  const stats = statsRes?.data;
  const redis = redisRes?.data;

  return (
    <DashboardLayout>
      <div className="flex flex-col gap-6 p-6 max-w-7xl mx-auto w-full">
        {/* Header */}
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-purple-500/20 border border-purple-500/30 flex items-center justify-center">
              <ShieldCheck className="w-6 h-6 text-purple-400" />
            </div>
            <div>
              <h1 className="text-2xl font-bold">Admin & Operations Console</h1>
              <p className="text-xs text-muted-foreground">
                Real-time system health, resource utilization, database stats, and service status
              </p>
            </div>
          </div>
          <button
            onClick={() => refetchSystem()}
            className="flex items-center gap-2 px-3 py-2 rounded-lg glass-card text-xs hover:border-white/20 transition-colors"
          >
            <RefreshCw className="w-3.5 h-3.5 text-brand-400" /> Refresh Health
          </button>
        </div>

        {/* System Services Status */}
        <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
          <div className="glass-card p-4 flex flex-col gap-1">
            <span className="text-xs text-muted-foreground flex items-center gap-1.5">
              <Server className="w-4 h-4 text-brand-400" /> Database Status
            </span>
            <span className="text-xl font-bold text-emerald-400">
              {system?.services?.database === "up" ? "ONLINE" : "OFFLINE"}
            </span>
          </div>

          <div className="glass-card p-4 flex flex-col gap-1">
            <span className="text-xs text-muted-foreground flex items-center gap-1.5">
              <Database className="w-4 h-4 text-cyan-400" /> Redis Cache
            </span>
            <span className="text-xl font-bold text-cyan-400">
              {system?.services?.redis === "up" ? "CONNECTED" : "STANDBY"}
            </span>
          </div>

          <div className="glass-card p-4 flex flex-col gap-1">
            <span className="text-xs text-muted-foreground flex items-center gap-1.5">
              <Activity className="w-4 h-4 text-purple-400" /> Primary LLM Provider
            </span>
            <span className="text-xl font-bold uppercase text-purple-300">
              {system?.services?.provider || "Mock"}
            </span>
          </div>

          <div className="glass-card p-4 flex flex-col gap-1">
            <span className="text-xs text-muted-foreground flex items-center gap-1.5">
              <Terminal className="w-4 h-4 text-amber-400" /> Environment
            </span>
            <span className="text-xl font-bold uppercase text-amber-300">
              {system?.environment || "Development"}
            </span>
          </div>
        </div>

        {/* System Resources */}
        <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
          {/* CPU Card */}
          <div className="glass-panel p-5 flex flex-col gap-3">
            <div className="flex items-center justify-between">
              <span className="text-sm font-semibold flex items-center gap-2">
                <Cpu className="w-4 h-4 text-brand-400" /> CPU Usage
              </span>
              <span className="text-xs font-mono font-bold text-brand-300">
                {system?.cpu?.percent ?? 0}%
              </span>
            </div>
            <div className="w-full h-2 bg-surface-950/60 rounded-full overflow-hidden border border-white/5">
              <div
                className="h-full bg-brand-500 rounded-full transition-all duration-500"
                style={{ width: `${system?.cpu?.percent ?? 0}%` }}
              />
            </div>
            <span className="text-[10px] text-muted-foreground">
              Total Logical Cores: {system?.cpu?.count ?? 1}
            </span>
          </div>

          {/* Memory Card */}
          <div className="glass-panel p-5 flex flex-col gap-3">
            <div className="flex items-center justify-between">
              <span className="text-sm font-semibold flex items-center gap-2">
                <Activity className="w-4 h-4 text-purple-400" /> Memory Usage
              </span>
              <span className="text-xs font-mono font-bold text-purple-300">
                {system?.memory?.percent ?? 0}%
              </span>
            </div>
            <div className="w-full h-2 bg-surface-950/60 rounded-full overflow-hidden border border-white/5">
              <div
                className="h-full bg-purple-500 rounded-full transition-all duration-500"
                style={{ width: `${system?.memory?.percent ?? 0}%` }}
              />
            </div>
            <span className="text-[10px] text-muted-foreground">
              Used: {system?.memory?.used_gb ?? 0} GB / {system?.memory?.total_gb ?? 0} GB
            </span>
          </div>

          {/* Disk Card */}
          <div className="glass-panel p-5 flex flex-col gap-3">
            <div className="flex items-center justify-between">
              <span className="text-sm font-semibold flex items-center gap-2">
                <HardDrive className="w-4 h-4 text-cyan-400" /> Storage Capacity
              </span>
              <span className="text-xs font-mono font-bold text-cyan-300">
                {system?.disk?.percent ?? 0}%
              </span>
            </div>
            <div className="w-full h-2 bg-surface-950/60 rounded-full overflow-hidden border border-white/5">
              <div
                className="h-full bg-cyan-500 rounded-full transition-all duration-500"
                style={{ width: `${system?.disk?.percent ?? 0}%` }}
              />
            </div>
            <span className="text-[10px] text-muted-foreground">
              Used: {system?.disk?.used_gb ?? 0} GB / {system?.disk?.total_gb ?? 0} GB
            </span>
          </div>
        </div>

        {/* Database Stats Breakdown */}
        <div className="glass-panel p-6">
          <h3 className="text-sm font-semibold mb-4">Platform Database Overview</h3>
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4 text-xs">
            <div className="glass-card p-4">
              <span className="text-muted-foreground block mb-1">Total Users</span>
              <span className="text-2xl font-bold text-foreground">{stats?.users ?? 0}</span>
            </div>
            <div className="glass-card p-4">
              <span className="text-muted-foreground block mb-1">Queries Analyzed</span>
              <span className="text-2xl font-bold text-brand-400">{stats?.queries ?? 0}</span>
            </div>
            <div className="glass-card p-4">
              <span className="text-muted-foreground block mb-1">Experiments Created</span>
              <span className="text-2xl font-bold text-purple-400">{stats?.experiments ?? 0}</span>
            </div>
            <div className="glass-card p-4">
              <span className="text-muted-foreground block mb-1">Active Batch Tasks</span>
              <span className="text-2xl font-bold text-emerald-400">{stats?.running_experiments ?? 0}</span>
            </div>
          </div>
        </div>
      </div>
    </DashboardLayout>
  );
}
