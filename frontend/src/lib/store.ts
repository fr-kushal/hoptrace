import { create } from "zustand";
import { devtools, persist } from "zustand/middleware";
import type { QueryResponse, GraphData } from "@/lib/api";

interface PipelineState {
  // Current query
  currentQuery: QueryResponse | null;
  isRunning: boolean;
  currentStage: string | null;
  stageProgress: Record<string, "pending" | "running" | "done" | "error">;
  streamChunks: string[];

  // History
  queryHistory: QueryResponse[];

  // UI state
  selectedHopId: string | null;
  highlightedHopIds: string[];
  showPropagation: boolean;
  showCorrection: boolean;
  activeView: "graph" | "timeline" | "scores" | "correction" | "propagation";

  // Actions
  setCurrentQuery: (query: QueryResponse | null) => void;
  setRunning: (running: boolean) => void;
  setCurrentStage: (stage: string | null) => void;
  setStageStatus: (stage: string, status: "pending" | "running" | "done" | "error") => void;
  appendStreamChunk: (chunk: string) => void;
  clearStream: () => void;
  setSelectedHop: (hopId: string | null) => void;
  setHighlightedHops: (hopIds: string[]) => void;
  setShowPropagation: (show: boolean) => void;
  setShowCorrection: (show: boolean) => void;
  setActiveView: (view: PipelineState["activeView"]) => void;
  addToHistory: (query: QueryResponse) => void;
  clearHistory: () => void;
  resetPipelineState: () => void;
}

const PIPELINE_STAGES = [
  "cot_generation",
  "hop_extraction",
  "graph_construction",
  "hallucination_detection",
  "propagation_analysis",
  "self_correction",
];

export const usePipelineStore = create<PipelineState>()(
  devtools(
    persist(
      (set) => ({
        currentQuery: null,
        isRunning: false,
        currentStage: null,
        stageProgress: Object.fromEntries(
          PIPELINE_STAGES.map((s) => [s, "pending"])
        ) as Record<string, "pending" | "running" | "done" | "error">,
        streamChunks: [],
        queryHistory: [],
        selectedHopId: null,
        highlightedHopIds: [],
        showPropagation: false,
        showCorrection: false,
        activeView: "graph",

        setCurrentQuery: (query) => set({ currentQuery: query }),
        setRunning: (running) => set({ isRunning: running }),
        setCurrentStage: (stage) =>
          set((s) => ({
            currentStage: stage,
            stageProgress: stage
              ? { ...s.stageProgress, [stage]: "running" }
              : s.stageProgress,
          })),
        setStageStatus: (stage, status) =>
          set((s) => ({
            stageProgress: { ...s.stageProgress, [stage]: status },
          })),
        appendStreamChunk: (chunk) =>
          set((s) => ({ streamChunks: [...s.streamChunks, chunk] })),
        clearStream: () => set({ streamChunks: [] }),
        setSelectedHop: (hopId) => set({ selectedHopId: hopId }),
        setHighlightedHops: (hopIds) => set({ highlightedHopIds: hopIds }),
        setShowPropagation: (show) => set({ showPropagation: show }),
        setShowCorrection: (show) => set({ showCorrection: show }),
        setActiveView: (view) => set({ activeView: view }),
        addToHistory: (query) =>
          set((s) => ({
            queryHistory: [query, ...s.queryHistory].slice(0, 50),
          })),
        clearHistory: () => set({ queryHistory: [] }),
        resetPipelineState: () =>
          set({
            isRunning: false,
            currentStage: null,
            stageProgress: Object.fromEntries(
              PIPELINE_STAGES.map((s) => [s, "pending"])
            ) as Record<string, "pending" | "running" | "done" | "error">,
            streamChunks: [],
            selectedHopId: null,
            highlightedHopIds: [],
            showPropagation: false,
            showCorrection: false,
          }),
      }),
      {
        name: "hoptrace-pipeline",
        partialize: (state) => ({
          queryHistory: state.queryHistory,
          activeView: state.activeView,
        }),
      }
    )
  )
);

// UI Store (non-persistent)
interface UIState {
  sidebarCollapsed: boolean;
  darkMode: boolean;
  rightPanelOpen: boolean;
  rightPanelContent: "node-detail" | "correction" | "evidence" | null;
  setSidebarCollapsed: (collapsed: boolean) => void;
  toggleDarkMode: () => void;
  setRightPanel: (open: boolean, content?: UIState["rightPanelContent"]) => void;
}

export const useUIStore = create<UIState>()(
  devtools(
    persist(
      (set) => ({
        sidebarCollapsed: false,
        darkMode: true,
        rightPanelOpen: false,
        rightPanelContent: null,
        setSidebarCollapsed: (collapsed) => set({ sidebarCollapsed: collapsed }),
        toggleDarkMode: () => set((s) => ({ darkMode: !s.darkMode })),
        setRightPanel: (open, content = null) =>
          set({ rightPanelOpen: open, rightPanelContent: content }),
      }),
      { name: "hoptrace-ui" }
    )
  )
);
