"""
HopTrace Graph Engine
Reasoning Dependency Graph Builder — Pipeline Stage 4
Constructs a Directed Acyclic Graph (DAG) of reasoning hops using NetworkX.
Provides serialization, layout computation, and graph analytics.
"""

from __future__ import annotations

import math
import uuid
from dataclasses import dataclass, field
from typing import Any

import networkx as nx

from backend.core.logging import get_logger
from ai_engine.hop_extractor import ExtractedHop

logger = get_logger(__name__)


@dataclass
class GraphNode:
    """Node representation for serialization and frontend consumption."""

    id: str
    label: str
    hop_index: int
    statement: str
    evidence: str
    citations: list[str]
    confidence: float
    hop_type: str
    is_hallucinated: bool = False
    risk_score: float = 0.0
    verifiability_score: float = 0.0
    specificity_score: float = 0.0
    coherence_score: float = 0.0
    claim_type: str = "factual"
    keywords: list[str] = field(default_factory=list)
    entities: list[str] = field(default_factory=list)
    x: float = 0.0
    y: float = 0.0
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "label": self.label,
            "hop_index": self.hop_index,
            "statement": self.statement,
            "evidence": self.evidence,
            "citations": self.citations,
            "confidence": self.confidence,
            "hop_type": self.hop_type,
            "is_hallucinated": self.is_hallucinated,
            "risk_score": self.risk_score,
            "verifiability_score": self.verifiability_score,
            "specificity_score": self.specificity_score,
            "coherence_score": self.coherence_score,
            "claim_type": self.claim_type,
            "keywords": self.keywords,
            "entities": self.entities,
            "x": self.x,
            "y": self.y,
            "metadata": self.metadata,
        }


@dataclass
class GraphEdgeData:
    """Edge representation for serialization."""

    id: str
    source: str
    target: str
    dependency_strength: float = 1.0
    semantic_similarity: float = 0.0
    edge_type: str = "dependency"
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "source": self.source,
            "target": self.target,
            "dependency_strength": self.dependency_strength,
            "semantic_similarity": self.semantic_similarity,
            "edge_type": self.edge_type,
            "metadata": self.metadata,
        }


@dataclass
class ReasoningDependencyGraph:
    """Complete RDG with NetworkX backend and serializable frontend representation."""

    query_id: str
    nx_graph: nx.DiGraph = field(default_factory=nx.DiGraph)
    nodes: list[GraphNode] = field(default_factory=list)
    edges: list[GraphEdgeData] = field(default_factory=list)

    @property
    def node_count(self) -> int:
        return len(self.nodes)

    @property
    def edge_count(self) -> int:
        return len(self.edges)

    @property
    def is_dag(self) -> bool:
        return nx.is_directed_acyclic_graph(self.nx_graph)

    @property
    def max_depth(self) -> int:
        if not self.nx_graph.nodes:
            return 0
        try:
            return nx.dag_longest_path_length(self.nx_graph)
        except Exception:
            return 0

    @property
    def density(self) -> float:
        return round(nx.density(self.nx_graph), 4)

    @property
    def avg_confidence(self) -> float:
        if not self.nodes:
            return 0.0
        return round(sum(n.confidence for n in self.nodes) / len(self.nodes), 3)

    @property
    def avg_risk_score(self) -> float:
        if not self.nodes:
            return 0.0
        return round(sum(n.risk_score for n in self.nodes) / len(self.nodes), 3)

    def get_node(self, node_id: str) -> GraphNode | None:
        return next((n for n in self.nodes if n.id == node_id), None)

    def get_descendants(self, node_id: str) -> list[str]:
        """Get all descendant node IDs in the DAG."""
        if node_id not in self.nx_graph:
            return []
        return list(nx.descendants(self.nx_graph, node_id))

    def get_ancestors(self, node_id: str) -> list[str]:
        """Get all ancestor node IDs in the DAG."""
        if node_id not in self.nx_graph:
            return []
        return list(nx.ancestors(self.nx_graph, node_id))

    def get_paths_to(self, target: str) -> list[list[str]]:
        """Get all paths from root nodes to target."""
        roots = [n for n, d in self.nx_graph.in_degree() if d == 0]
        paths = []
        for root in roots:
            try:
                for path in nx.all_simple_paths(self.nx_graph, root, target):
                    paths.append(path)
            except nx.NetworkXNoPath:
                pass
        return paths

    def to_dict(self) -> dict[str, Any]:
        return {
            "query_id": self.query_id,
            "node_count": self.node_count,
            "edge_count": self.edge_count,
            "max_depth": self.max_depth,
            "is_dag": self.is_dag,
            "density": self.density,
            "avg_confidence": self.avg_confidence,
            "avg_risk_score": self.avg_risk_score,
            "nodes": [n.to_dict() for n in self.nodes],
            "edges": [e.to_dict() for e in self.edges],
        }

    def to_graphml(self) -> str:
        """Export as GraphML string."""
        import io
        buf = io.StringIO()
        nx.write_graphml(self.nx_graph, buf)
        return buf.getvalue()

    def to_adjacency_matrix(self) -> list[list[float]]:
        """Return weighted adjacency matrix."""
        node_ids = [n.id for n in self.nodes]
        n = len(node_ids)
        idx_map = {nid: i for i, nid in enumerate(node_ids)}
        matrix = [[0.0] * n for _ in range(n)]
        for edge in self.edges:
            if edge.source in idx_map and edge.target in idx_map:
                i, j = idx_map[edge.source], idx_map[edge.target]
                matrix[i][j] = edge.dependency_strength
        return matrix


class ReasoningGraphBuilder:
    """
    Pipeline Stage 4: Reasoning Dependency Graph Construction.
    Builds a NetworkX DAG from extracted hops with:
    - Node and edge creation with full metadata
    - Layout computation (hierarchical / spring)
    - Semantic similarity edge weights
    - Cycle detection and resolution
    - Graph analytics
    """

    def build(
        self,
        query_id: str,
        hops: list[ExtractedHop],
    ) -> ReasoningDependencyGraph:
        """
        Build a complete RDG from extracted hops.
        Returns ReasoningDependencyGraph with NetworkX backend.
        """
        rdg = ReasoningDependencyGraph(query_id=query_id)
        G = rdg.nx_graph

        # Add nodes
        for hop in hops:
            node = GraphNode(
                id=hop.hop_id,
                label=f"Hop {hop.hop_index + 1}",
                hop_index=hop.hop_index,
                statement=hop.statement,
                evidence=hop.evidence,
                citations=hop.citations,
                confidence=hop.confidence,
                hop_type=hop.hop_type.value,
                verifiability_score=hop.verifiability_score,
                specificity_score=hop.specificity_score,
                coherence_score=hop.coherence_score,
                claim_type=hop.claim_type,
                keywords=hop.keywords,
                entities=hop.entities,
                metadata=hop.metadata,
            )
            rdg.nodes.append(node)
            G.add_node(
                hop.hop_id,
                **node.to_dict(),
            )

        # Add edges from dependency_ids
        hop_id_set = {hop.hop_id for hop in hops}
        for hop in hops:
            for dep_id in hop.dependency_ids:
                if dep_id not in hop_id_set or dep_id == hop.hop_id:
                    continue

                # Check if this edge would create a cycle
                if nx.has_path(G, hop.hop_id, dep_id):
                    logger.warning(
                        "cycle_detected_skipping_edge",
                        source=dep_id,
                        target=hop.hop_id,
                    )
                    continue

                sem_sim = self._compute_semantic_similarity(
                    hops, dep_id, hop.hop_id
                )
                dep_strength = self._compute_dependency_strength(hop, sem_sim)

                edge = GraphEdgeData(
                    id=f"edge_{dep_id}_{hop.hop_id}",
                    source=dep_id,
                    target=hop.hop_id,
                    dependency_strength=dep_strength,
                    semantic_similarity=sem_sim,
                    edge_type="dependency",
                )
                rdg.edges.append(edge)
                G.add_edge(
                    dep_id,
                    hop.hop_id,
                    weight=dep_strength,
                    semantic_similarity=sem_sim,
                    edge_type="dependency",
                )

        # Compute layout positions
        self._compute_layout(rdg)

        logger.info(
            "rdg_built",
            query_id=query_id,
            nodes=rdg.node_count,
            edges=rdg.edge_count,
            is_dag=rdg.is_dag,
            max_depth=rdg.max_depth,
        )
        return rdg

    def _compute_semantic_similarity(
        self,
        hops: list[ExtractedHop],
        source_id: str,
        target_id: str,
    ) -> float:
        """
        Compute cosine similarity between hop embeddings.
        Falls back to keyword overlap if embeddings are unavailable.
        """
        source_hop = next((h for h in hops if h.hop_id == source_id), None)
        target_hop = next((h for h in hops if h.hop_id == target_id), None)

        if source_hop is None or target_hop is None:
            return 0.5

        s_emb = source_hop.semantic_embedding
        t_emb = target_hop.semantic_embedding

        if s_emb and t_emb and len(s_emb) == len(t_emb):
            return round(self._cosine_similarity(s_emb, t_emb), 4)

        # Fallback: keyword overlap Jaccard
        s_kw = set(source_hop.keywords)
        t_kw = set(target_hop.keywords)
        if not s_kw or not t_kw:
            return 0.3
        union = len(s_kw | t_kw)
        return round(len(s_kw & t_kw) / union, 4) if union > 0 else 0.3

    def _cosine_similarity(self, a: list[float], b: list[float]) -> float:
        """Compute cosine similarity between two vectors."""
        dot = sum(x * y for x, y in zip(a, b))
        norm_a = math.sqrt(sum(x * x for x in a))
        norm_b = math.sqrt(sum(x * x for x in b))
        if norm_a == 0 or norm_b == 0:
            return 0.0
        return dot / (norm_a * norm_b)

    def _compute_dependency_strength(
        self, hop: ExtractedHop, sem_sim: float
    ) -> float:
        """Dependency strength combines semantic similarity and hop confidence."""
        return round(sem_sim * 0.5 + hop.confidence * 0.5, 4)

    def _compute_layout(self, rdg: ReasoningDependencyGraph) -> None:
        """
        Compute visual layout positions for all nodes.
        Uses hierarchical layout for DAGs, spring layout fallback.
        Updates x, y coordinates in GraphNode objects.
        """
        G = rdg.nx_graph
        if not G.nodes:
            return

        try:
            # Hierarchical layout via topological sort
            positions = self._hierarchical_layout(G)
        except Exception:
            # Fallback to spring layout
            positions = nx.spring_layout(G, seed=42, k=2.0)

        # Scale positions to 800x600 viewport
        SCALE_X, SCALE_Y = 800.0, 600.0
        node_id_map = {n.id: n for n in rdg.nodes}

        for node_id, (x, y) in positions.items():
            if node_id in node_id_map:
                # Normalize to [0, 1] then scale
                node_id_map[node_id].x = round((x + 1) * SCALE_X / 2, 2)
                node_id_map[node_id].y = round((y + 1) * SCALE_Y / 2, 2)

    def _hierarchical_layout(self, G: nx.DiGraph) -> dict[str, tuple[float, float]]:
        """
        Compute hierarchical layout using BFS layers from roots.
        Returns {node_id: (x, y)} with values in [-1, 1].
        """
        roots = [n for n, d in G.in_degree() if d == 0]
        if not roots:
            # No roots — pick node with highest out-degree
            roots = [max(G.nodes(), key=lambda n: G.out_degree(n))]

        # BFS to assign layers
        layers: dict[str, int] = {}
        queue = [(r, 0) for r in roots]
        while queue:
            node, layer = queue.pop(0)
            if node in layers:
                layers[node] = max(layers[node], layer)
            else:
                layers[node] = layer
            for successor in G.successors(node):
                queue.append((successor, layer + 1))

        # Group nodes by layer
        by_layer: dict[int, list[str]] = {}
        for node, layer in layers.items():
            by_layer.setdefault(layer, []).append(node)

        # Add any nodes not reached by BFS
        for node in G.nodes():
            if node not in layers:
                max_layer = max(layers.values(), default=0) + 1
                layers[node] = max_layer
                by_layer.setdefault(max_layer, []).append(node)

        max_layer = max(layers.values(), default=0)
        positions: dict[str, tuple[float, float]] = {}

        for layer, nodes in by_layer.items():
            y = 1.0 - (2.0 * layer / max(max_layer, 1))
            for i, node in enumerate(sorted(nodes)):
                x = -1.0 + (2.0 * (i + 1) / (len(nodes) + 1))
                positions[node] = (x, y)

        return positions
