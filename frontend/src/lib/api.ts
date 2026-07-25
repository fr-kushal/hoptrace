import axios from "axios";

const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export const api = axios.create({
  baseURL: `${API_BASE_URL}/api/v1`,
  headers: {
    "Content-Type": "application/json",
  },
  timeout: 120000,
});

// Request interceptor
api.interceptors.request.use((config) => {
  const token = typeof window !== "undefined" ? localStorage.getItem("auth_token") : null;
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

// Response interceptor
api.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 401) {
      if (typeof window !== "undefined") {
        localStorage.removeItem("auth_token");
        window.location.href = "/login";
      }
    }
    return Promise.reject(error);
  }
);

// ── API Functions ─────────────────────────────────────────────────────────────

export interface QueryRequest {
  question: string;
  provider?: string;
  apply_correction?: boolean;
  enable_propagation?: boolean;
  context?: string;
  metadata?: Record<string, unknown>;
}

export interface QueryResponse {
  query_id: string;
  status: string;
  question: string;
  provider: string;
  model: string;
  final_answer: string;
  corrected_answer: string;
  total_hops: number;
  hallucination_count: number;
  overall_risk_score: number;
  correction_applied: boolean;
  latency_ms: number;
  stage_timings: Record<string, number>;
  reasoning_graph: GraphData | null;
  risk_report: RiskReport | null;
  propagation_report: PropagationReport | null;
  correction_result: CorrectionResult | null;
  created_at: string;
}

export interface GraphData {
  query_id: string;
  node_count: number;
  edge_count: number;
  max_depth: number;
  is_dag: boolean;
  density: number;
  avg_confidence: number;
  avg_risk_score: number;
  nodes: GraphNode[];
  edges: GraphEdge[];
}

export interface GraphNode {
  id: string;
  label: string;
  hop_index: number;
  statement: string;
  evidence: string;
  citations: string[];
  confidence: number;
  hop_type: string;
  is_hallucinated: boolean;
  risk_score: number;
  verifiability_score: number;
  specificity_score: number;
  coherence_score: number;
  claim_type: string;
  keywords: string[];
  entities: string[];
  x: number;
  y: number;
  metadata: Record<string, unknown>;
}

export interface GraphEdge {
  id: string;
  source: string;
  target: string;
  dependency_strength: number;
  semantic_similarity: number;
  edge_type: string;
}

export interface HopRiskScore {
  hop_id: string;
  hop_index: number;
  statement: string;
  factual_consistency: number;
  semantic_consistency: number;
  logical_consistency: number;
  source_agreement: number;
  embedding_similarity: number;
  confidence_calibration: number;
  external_evidence_score: number;
  composite_risk_score: number;
  is_hallucinated: boolean;
  hallucination_type: string | null;
  explanation: string;
  hallucination_candidates: string[];
}

export interface RiskReport {
  query_id: string;
  hop_scores: HopRiskScore[];
  overall_risk_score: number;
  hallucinated_hops: string[];
  risk_distribution: Record<string, number>;
  hallucination_count: number;
  graph_integrity_score: number;
  highest_risk_hop: string | null;
  explanation: string;
}

export interface PropagationReport {
  query_id: string;
  propagation_results: PropagationResult[];
  total_affected_nodes: number;
  max_propagation_depth: number;
  total_risk_amplification: number;
  graph_damage_score: number;
  propagation_summary: string;
}

export interface PropagationResult {
  origin_hop_id: string;
  origin_risk_score: number;
  affected_hop_ids: string[];
  propagation_depth: number;
  affected_node_count: number;
  max_dependency_strength: number;
  risk_amplification: number;
  graph_damage_score: number;
}

export interface CorrectionResult {
  query_id: string;
  original_answer: string;
  corrected_answer: string;
  corrections_count: number;
  overall_improvement: number;
  correction_latency_ms: number;
  correction_summary: string;
  hop_deltas: HopDelta[];
}

export interface HopDelta {
  hop_id: string;
  original_statement: string;
  corrected_statement: string;
  original_risk_score: number;
  corrected_risk_score: number;
  delta_score: number;
  improvement: boolean;
}

// Queries
export const queriesApi = {
  execute: (req: QueryRequest) => api.post<QueryResponse>("/queries", req),
  list: (params: { page?: number; page_size?: number; status?: string }) =>
    api.get("/queries", { params }),
  get: (queryId: string) => api.get<QueryResponse>(`/queries/${queryId}`),
  delete: (queryId: string) => api.delete(`/queries/${queryId}`),
};

// Graphs
export const graphsApi = {
  get: (queryId: string) => api.get<GraphData>(`/graphs/${queryId}`),
  list: (params?: { page?: number }) => api.get("/graphs", { params }),
  exportGraphML: (queryId: string) =>
    api.get(`/graphs/${queryId}/graphml`, { responseType: "blob" }),
  getAdjacency: (queryId: string) => api.get(`/graphs/${queryId}/adjacency`),
};

// Hallucination
export const hallucinationApi = {
  getScores: (queryId: string) => api.get(`/hallucination/${queryId}`),
  getDistribution: () => api.get("/hallucination/analytics/distribution"),
};

// Experiments
export interface CreateExperimentRequest {
  name: string;
  description?: string;
  dataset_name: string;
  provider_name: string;
  num_samples: number;
  apply_correction: boolean;
}

export const experimentsApi = {
  create: (req: CreateExperimentRequest) => api.post("/experiments", req),
  list: (params?: { page?: number; status?: string }) =>
    api.get("/experiments", { params }),
  get: (id: string) => api.get(`/experiments/${id}`),
  getResults: (id: string) => api.get(`/experiments/${id}/results`),
  delete: (id: string) => api.delete(`/experiments/${id}`),
};

// Datasets
export const datasetsApi = {
  list: () => api.get("/datasets"),
  download: (name: string) => api.post(`/datasets/${name}/download`),
  getSamples: (name: string, params?: { split?: string; limit?: number; offset?: number }) =>
    api.get(`/datasets/${name}/samples`, { params }),
  getStats: (name: string, split?: string) =>
    api.get(`/datasets/${name}/stats`, { params: { split } }),
};

// Providers
export const providersApi = {
  list: () => api.get("/providers"),
  health: (name: string) => api.get(`/providers/${name}/health`),
  test: (name: string) => api.get(`/providers/${name}/test`),
};

// Analytics
export const analyticsApi = {
  overview: () => api.get("/analytics/overview"),
  timeseries: (days?: number) => api.get("/analytics/timeseries", { params: { days } }),
  providerComparison: () => api.get("/analytics/provider-comparison"),
  hallucinationHeatmap: () => api.get("/analytics/hallucination-heatmap"),
};

// Admin
export const adminApi = {
  system: () => api.get("/admin/system"),
  stats: () => api.get("/admin/stats"),
  logs: (params?: { limit?: number; level?: string }) =>
    api.get("/admin/logs", { params }),
  auditLogs: () => api.get("/admin/audit-logs"),
  redisInfo: () => api.get("/admin/redis-info"),
};

// Health
export const healthApi = {
  check: () => axios.get(`${API_BASE_URL}/health`),
};
