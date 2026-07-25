"""
HopTrace Propagation Engine
Propagation Analysis — Pipeline Stage 7
Detects how hallucinated hops affect downstream reasoning in the DAG.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import networkx as nx

from backend.core.logging import get_logger
from graph_engine.rdg_builder import ReasoningDependencyGraph
from hallucination_engine.detector import GraphRiskReport, HopRiskScore

logger = get_logger(__name__)


@dataclass
class PropagationPath:
    """A single propagation path from origin to an affected node."""

    origin_id: str
    target_id: str
    path: list[str]
    path_length: int
    cumulative_strength: float
    risk_amplification: float


@dataclass
class NodePropagationResult:
    """Full propagation analysis for a single hallucinated origin node."""

    origin_hop_id: str
    origin_risk_score: float
    affected_hop_ids: list[str] = field(default_factory=list)
    propagation_depth: int = 0
    affected_node_count: int = 0
    max_dependency_strength: float = 0.0
    risk_amplification: float = 0.0
    graph_damage_score: float = 0.0
    propagation_paths: list[PropagationPath] = field(default_factory=list)
    analysis: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "origin_hop_id": self.origin_hop_id,
            "origin_risk_score": self.origin_risk_score,
            "affected_hop_ids": self.affected_hop_ids,
            "propagation_depth": self.propagation_depth,
            "affected_node_count": self.affected_node_count,
            "max_dependency_strength": self.max_dependency_strength,
            "risk_amplification": self.risk_amplification,
            "graph_damage_score": self.graph_damage_score,
            "propagation_paths": [
                {
                    "origin_id": p.origin_id,
                    "target_id": p.target_id,
                    "path": p.path,
                    "path_length": p.path_length,
                    "cumulative_strength": p.cumulative_strength,
                    "risk_amplification": p.risk_amplification,
                }
                for p in self.propagation_paths
            ],
            "analysis": self.analysis,
        }


@dataclass
class PropagationReport:
    """Complete propagation analysis for all hallucinated nodes."""

    query_id: str
    propagation_results: list[NodePropagationResult] = field(default_factory=list)
    total_affected_nodes: int = 0
    max_propagation_depth: int = 0
    total_risk_amplification: float = 0.0
    graph_damage_score: float = 0.0
    propagation_summary: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "query_id": self.query_id,
            "propagation_results": [r.to_dict() for r in self.propagation_results],
            "total_affected_nodes": self.total_affected_nodes,
            "max_propagation_depth": self.max_propagation_depth,
            "total_risk_amplification": self.total_risk_amplification,
            "graph_damage_score": self.graph_damage_score,
            "propagation_summary": self.propagation_summary,
        }


class PropagationEngine:
    """
    Pipeline Stage 7: Hallucination Propagation Analysis.

    For each detected hallucinated node:
    - Identifies origin node
    - Traces all affected descendants in the DAG
    - Computes propagation depth
    - Measures dependency strength along propagation paths
    - Calculates risk amplification factor
    - Scores overall graph damage
    """

    def analyze(
        self,
        rdg: ReasoningDependencyGraph,
        risk_report: GraphRiskReport,
    ) -> PropagationReport:
        """
        Run propagation analysis for all hallucinated hops.
        Returns PropagationReport with complete propagation data.
        """
        report = PropagationReport(query_id=rdg.query_id)

        hallucinated_scores = [
            s for s in risk_report.hop_scores if s.is_hallucinated
        ]

        if not hallucinated_scores:
            report.propagation_summary = "No hallucinated hops detected. No propagation analysis required."
            return report

        for hop_score in hallucinated_scores:
            result = self._analyze_single_origin(hop_score, rdg)
            report.propagation_results.append(result)

        # Aggregate report-level metrics
        all_affected = set()
        for r in report.propagation_results:
            all_affected.update(r.affected_hop_ids)

        report.total_affected_nodes = len(all_affected)
        report.max_propagation_depth = max(
            (r.propagation_depth for r in report.propagation_results), default=0
        )
        report.total_risk_amplification = round(
            sum(r.risk_amplification for r in report.propagation_results), 4
        )

        # Graph damage = fraction of total nodes affected
        total_nodes = rdg.node_count
        report.graph_damage_score = round(
            report.total_affected_nodes / max(total_nodes, 1), 4
        )

        report.propagation_summary = (
            f"Analyzed {len(hallucinated_scores)} hallucinated hop(s). "
            f"Total affected downstream nodes: {report.total_affected_nodes}. "
            f"Maximum propagation depth: {report.max_propagation_depth}. "
            f"Risk amplification factor: {report.total_risk_amplification:.3f}. "
            f"Graph damage score: {report.graph_damage_score:.3f}."
        )

        logger.info(
            "propagation_analysis_complete",
            query_id=rdg.query_id,
            hallucinated_count=len(hallucinated_scores),
            total_affected=report.total_affected_nodes,
            graph_damage=report.graph_damage_score,
        )
        return report

    def _analyze_single_origin(
        self,
        hop_score: HopRiskScore,
        rdg: ReasoningDependencyGraph,
    ) -> NodePropagationResult:
        """Trace propagation from a single hallucinated origin node."""
        G = rdg.nx_graph
        origin_id = hop_score.hop_id

        result = NodePropagationResult(
            origin_hop_id=origin_id,
            origin_risk_score=hop_score.composite_risk_score,
        )

        if origin_id not in G:
            result.analysis = {"error": "Origin node not found in graph"}
            return result

        # Get all descendants (affected nodes)
        try:
            descendants = list(nx.descendants(G, origin_id))
        except Exception:
            descendants = []

        result.affected_hop_ids = descendants
        result.affected_node_count = len(descendants)

        if not descendants:
            result.analysis = {"note": "No downstream nodes affected"}
            return result

        # Compute propagation depth (longest path from origin to any descendant)
        max_depth = 0
        max_strength = 0.0
        paths: list[PropagationPath] = []

        for target_id in descendants:
            try:
                all_paths = list(nx.all_simple_paths(G, origin_id, target_id, cutoff=10))
                for path in all_paths:
                    depth = len(path) - 1
                    max_depth = max(max_depth, depth)

                    # Cumulative dependency strength along path
                    strength = self._path_strength(G, path)
                    max_strength = max(max_strength, strength)

                    # Risk amplification: origin risk * path strength
                    amp = hop_score.composite_risk_score * strength

                    paths.append(PropagationPath(
                        origin_id=origin_id,
                        target_id=target_id,
                        path=path,
                        path_length=depth,
                        cumulative_strength=round(strength, 4),
                        risk_amplification=round(amp, 4),
                    ))
            except Exception as exc:
                logger.warning("path_analysis_error", error=str(exc), origin=origin_id)

        result.propagation_depth = max_depth
        result.max_dependency_strength = round(max_strength, 4)

        # Risk amplification = average across all paths
        if paths:
            result.risk_amplification = round(
                sum(p.risk_amplification for p in paths) / len(paths), 4
            )
        result.propagation_paths = paths[:20]  # Cap for storage

        # Graph damage for this origin = affected fraction * amplification
        total_nodes = rdg.node_count
        result.graph_damage_score = round(
            (result.affected_node_count / max(total_nodes, 1))
            * (1 + result.risk_amplification), 4
        )

        result.analysis = {
            "origin_id": origin_id,
            "origin_risk": hop_score.composite_risk_score,
            "descendants_count": len(descendants),
            "path_count": len(paths),
            "max_depth": max_depth,
            "max_strength": result.max_dependency_strength,
            "hallucination_type": hop_score.hallucination_type,
        }

        return result

    def _path_strength(self, G: nx.DiGraph, path: list[str]) -> float:
        """
        Compute cumulative dependency strength along a path.
        Uses product of edge weights (geometric mean for normalization).
        """
        if len(path) < 2:
            return 0.0

        strengths = []
        for i in range(len(path) - 1):
            edge_data = G.get_edge_data(path[i], path[i + 1]) or {}
            weight = float(edge_data.get("weight", 0.5))
            strengths.append(weight)

        if not strengths:
            return 0.0

        # Geometric mean of edge weights
        import math
        product = 1.0
        for s in strengths:
            product *= max(s, 0.001)
        return round(product ** (1.0 / len(strengths)), 4)
