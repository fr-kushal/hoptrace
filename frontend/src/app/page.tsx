"use client";

import { motion } from "framer-motion";
import Link from "next/link";
import {
  Brain,
  GitBranch,
  ShieldAlert,
  Zap,
  BarChart3,
  Database,
  ArrowRight,
  Sparkles,
  Activity,
  CheckCircle2,
  FlaskConical,
} from "lucide-react";

const features = [
  {
    icon: Brain,
    title: "9-Stage Research Pipeline",
    description:
      "Complete pipeline from query to verified answer: CoT generation, hop extraction, RDG construction, hallucination detection, propagation analysis, and selective self-correction.",
    gradient: "from-blue-500 to-cyan-500",
  },
  {
    icon: GitBranch,
    title: "Interactive Reasoning Graphs",
    description:
      "Visualize reasoning dependency graphs with React Flow. Zoom, pan, filter, and explore hop dependencies, confidence gradients, and hallucination heat maps.",
    gradient: "from-purple-500 to-pink-500",
  },
  {
    icon: ShieldAlert,
    title: "7-Dimensional Hallucination Detection",
    description:
      "Compute factual consistency, semantic coherence, logical consistency, source agreement, embedding similarity, confidence calibration, and external evidence scores.",
    gradient: "from-red-500 to-orange-500",
  },
  {
    icon: Zap,
    title: "Propagation Analysis",
    description:
      "Trace how hallucinated hops propagate through the reasoning DAG. Measure origin, affected descendants, depth, risk amplification, and graph damage scores.",
    gradient: "from-amber-500 to-yellow-500",
  },
  {
    icon: CheckCircle2,
    title: "Selective Self-Correction",
    description:
      "Correct only hallucinated reasoning hops without regenerating the full chain. Compare before/after states with delta visualization.",
    gradient: "from-green-500 to-emerald-500",
  },
  {
    icon: BarChart3,
    title: "Experiment Engine",
    description:
      "Run experiments across HotpotQA, FEVER, MuSiQue, StrategyQA, and 2WikiMultiHopQA. Compare providers with leaderboards, export reports and research figures.",
    gradient: "from-indigo-500 to-blue-500",
  },
  {
    icon: Database,
    title: "5 Research Datasets",
    description:
      "Auto-download and preprocess HotpotQA, FEVER, MuSiQue, StrategyQA, and 2WikiMultiHopQA with unified sample schema, statistics, and batch runners.",
    gradient: "from-teal-500 to-cyan-500",
  },
  {
    icon: FlaskConical,
    title: "Multi-Provider Support",
    description:
      "Plug-and-play LLM provider interface supporting Mock (deterministic), OpenAI, Claude, Gemini, and Ollama. Switch via single environment variable.",
    gradient: "from-violet-500 to-purple-500",
  },
];

const stats = [
  { label: "Pipeline Stages", value: "9" },
  { label: "Hallucination Dimensions", value: "7" },
  { label: "Supported Datasets", value: "5" },
  { label: "LLM Providers", value: "5" },
];

export default function HomePage() {
  return (
    <main className="min-h-screen bg-background overflow-hidden">
      {/* ── Hero Section ──────────────────────────────────────────────────── */}
      <section className="relative min-h-screen flex items-center justify-center px-6">
        {/* Background mesh gradient */}
        <div
          className="absolute inset-0 pointer-events-none"
          style={{
            background:
              "radial-gradient(ellipse 70% 60% at 50% 0%, rgba(10,122,255,0.12) 0%, transparent 60%), radial-gradient(ellipse 40% 40% at 80% 60%, rgba(124,58,237,0.08) 0%, transparent 50%)",
          }}
        />

        {/* Animated background orbs */}
        <motion.div
          className="absolute top-20 left-10 w-96 h-96 rounded-full"
          style={{
            background:
              "radial-gradient(circle, rgba(10,122,255,0.06) 0%, transparent 70%)",
          }}
          animate={{ scale: [1, 1.2, 1], opacity: [0.5, 0.8, 0.5] }}
          transition={{ duration: 8, repeat: Infinity, ease: "easeInOut" }}
        />
        <motion.div
          className="absolute bottom-20 right-10 w-80 h-80 rounded-full"
          style={{
            background:
              "radial-gradient(circle, rgba(124,58,237,0.06) 0%, transparent 70%)",
          }}
          animate={{ scale: [1.2, 1, 1.2], opacity: [0.5, 0.8, 0.5] }}
          transition={{ duration: 10, repeat: Infinity, ease: "easeInOut" }}
        />

        <div className="relative z-10 max-w-6xl mx-auto text-center">
          {/* Badge */}
          <motion.div
            initial={{ opacity: 0, y: -20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.6 }}
            className="inline-flex items-center gap-2 px-4 py-2 rounded-full glass-card mb-8 text-sm font-medium text-brand-300"
          >
            <Sparkles className="w-4 h-4" />
            Research Platform for Multi-Hop Reasoning Analysis
          </motion.div>

          {/* Title */}
          <motion.h1
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.7, delay: 0.1 }}
            className="text-6xl md:text-8xl font-bold mb-6 leading-none tracking-tight"
          >
            <span className="gradient-text">HopTrace</span>
          </motion.h1>

          {/* Subtitle */}
          <motion.p
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.7, delay: 0.2 }}
            className="text-xl md:text-2xl text-muted-foreground max-w-3xl mx-auto mb-4 leading-relaxed"
          >
            Detect, trace, and correct hallucinations in multi-hop reasoning chains.
            Interactive Reasoning Dependency Graph visualization with propagation analysis
            and selective self-correction.
          </motion.p>

          <motion.p
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            transition={{ duration: 0.7, delay: 0.3 }}
            className="text-base text-muted-foreground/70 mb-12"
          >
            Suitable for academic publication · Conference demonstrations · Research evaluation
          </motion.p>

          {/* CTA Buttons */}
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.7, delay: 0.4 }}
            className="flex flex-wrap items-center justify-center gap-4"
          >
            <Link
              href="/dashboard"
              className="group flex items-center gap-2 px-8 py-4 rounded-xl bg-brand-500 hover:bg-brand-400 text-white font-semibold text-lg shadow-glow-brand transition-all duration-200"
            >
              <Brain className="w-5 h-5" />
              Open User Dashboard
              <ArrowRight className="w-4 h-4 group-hover:translate-x-1 transition-transform" />
            </Link>
            <Link
              href="/admin"
              className="flex items-center gap-2 px-8 py-4 rounded-xl glass-card hover:border-white/20 text-foreground font-semibold text-lg transition-all duration-200"
            >
              <Activity className="w-5 h-5 text-brand-400" />
              Admin Dashboard
            </Link>
          </motion.div>

          {/* Stats Row */}
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            transition={{ duration: 0.8, delay: 0.7 }}
            className="mt-20 grid grid-cols-2 md:grid-cols-4 gap-6 max-w-2xl mx-auto"
          >
            {stats.map((stat, i) => (
              <motion.div
                key={stat.label}
                initial={{ opacity: 0, y: 20 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ delay: 0.7 + i * 0.1 }}
                className="glass-card p-4 text-center"
              >
                <div className="text-3xl font-bold gradient-text">{stat.value}</div>
                <div className="text-xs text-muted-foreground mt-1">{stat.label}</div>
              </motion.div>
            ))}
          </motion.div>
        </div>
      </section>

      {/* ── Features Grid ─────────────────────────────────────────────────── */}
      <section className="py-24 px-6">
        <div className="max-w-7xl mx-auto">
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true }}
            className="text-center mb-16"
          >
            <h2 className="text-4xl font-bold mb-4">
              Complete Research Platform
            </h2>
            <p className="text-muted-foreground text-lg max-w-2xl mx-auto">
              Every component designed for academic rigor, production quality, and
              conference-ready demonstration.
            </p>
          </motion.div>

          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
            {features.map((feature, i) => (
              <motion.div
                key={feature.title}
                initial={{ opacity: 0, y: 30 }}
                whileInView={{ opacity: 1, y: 0 }}
                viewport={{ once: true }}
                transition={{ delay: i * 0.05 }}
                whileHover={{ y: -4, transition: { duration: 0.2 } }}
                className="glass-card p-6 group cursor-default"
              >
                <div
                  className={`w-10 h-10 rounded-xl bg-gradient-to-br ${feature.gradient} flex items-center justify-center mb-4 shadow-lg`}
                >
                  <feature.icon className="w-5 h-5 text-white" />
                </div>
                <h3 className="font-semibold text-sm mb-2">{feature.title}</h3>
                <p className="text-xs text-muted-foreground leading-relaxed">
                  {feature.description}
                </p>
              </motion.div>
            ))}
          </div>
        </div>
      </section>

      {/* ── Pipeline Visualization ─────────────────────────────────────────── */}
      <section className="py-24 px-6 border-t border-border/50">
        <div className="max-w-5xl mx-auto text-center">
          <motion.h2
            initial={{ opacity: 0 }}
            whileInView={{ opacity: 1 }}
            viewport={{ once: true }}
            className="text-3xl font-bold mb-12"
          >
            The 9-Stage Research Pipeline
          </motion.h2>
          <div className="flex flex-wrap justify-center gap-3">
            {[
              "User Query",
              "Chain of Thought",
              "Hop Extraction",
              "Reasoning Graph",
              "Hallucination Detection",
              "Risk Scoring",
              "Propagation Analysis",
              "Self-Correction",
              "Verified Answer",
            ].map((stage, i) => (
              <motion.div
                key={stage}
                initial={{ opacity: 0, scale: 0.8 }}
                whileInView={{ opacity: 1, scale: 1 }}
                viewport={{ once: true }}
                transition={{ delay: i * 0.08 }}
                className="flex items-center gap-2"
              >
                <div className="glass-card px-4 py-2 text-sm font-medium flex items-center gap-2">
                  <span className="text-brand-400 font-bold">{i + 1}</span>
                  {stage}
                </div>
                {i < 8 && (
                  <ArrowRight className="w-4 h-4 text-muted-foreground/50 hidden sm:block" />
                )}
              </motion.div>
            ))}
          </div>
        </div>
      </section>

      {/* ── CTA Footer ────────────────────────────────────────────────────── */}
      <section className="py-20 px-6 border-t border-border/50">
        <motion.div
          initial={{ opacity: 0 }}
          whileInView={{ opacity: 1 }}
          viewport={{ once: true }}
          className="max-w-2xl mx-auto text-center"
        >
          <h2 className="text-3xl font-bold mb-4">
            Ready to analyze multi-hop reasoning?
          </h2>
          <p className="text-muted-foreground mb-8">
            Start with the Mock provider instantly — no API keys required.
          </p>
          <Link
            href="/dashboard"
            className="inline-flex items-center gap-2 px-8 py-4 rounded-xl bg-brand-500 hover:bg-brand-400 text-white font-semibold text-lg shadow-glow-brand transition-all duration-200"
          >
            Get Started
            <ArrowRight className="w-5 h-5" />
          </Link>
        </motion.div>
      </section>
    </main>
  );
}
