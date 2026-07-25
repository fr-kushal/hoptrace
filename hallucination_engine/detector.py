"""
HopTrace Hallucination Engine
Hallucination Detector — Pipeline Stages 5 & 6
Computes multi-dimensional hallucination risk scores for every reasoning hop.
Explains each score dimension and produces a composite risk score.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any

from backend.core.logging import get_logger
from ai_engine.hop_extractor import ExtractedHop
from graph_engine.rdg_builder import ReasoningDependencyGraph

logger = get_logger(__name__)


@dataclass
class HopRiskScore:
    """Complete hallucination risk assessment for a single reasoning hop."""

    hop_id: str
    hop_index: int
    statement: str

    # ── Individual Score Dimensions ───────────────────────────────────────────
    factual_consistency: float = 0.0
    semantic_consistency: float = 0.0
    logical_consistency: float = 0.0
    source_agreement: float = 0.0
    embedding_similarity: float = 0.0
    confidence_calibration: float = 0.0
    external_evidence_score: float = 0.0

    # ── Composite ─────────────────────────────────────────────────────────────
    composite_risk_score: float = 0.0
    is_hallucinated: bool = False
    hallucination_type: str | None = None
    explanation: str = ""
    evidence_breakdown: dict[str, Any] = field(default_factory=dict)
    hallucination_candidates: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "hop_id": self.hop_id,
            "hop_index": self.hop_index,
            "statement": self.statement,
            "factual_consistency": self.factual_consistency,
            "semantic_consistency": self.semantic_consistency,
            "logical_consistency": self.logical_consistency,
            "source_agreement": self.source_agreement,
            "embedding_similarity": self.embedding_similarity,
            "confidence_calibration": self.confidence_calibration,
            "external_evidence_score": self.external_evidence_score,
            "composite_risk_score": self.composite_risk_score,
            "is_hallucinated": self.is_hallucinated,
            "hallucination_type": self.hallucination_type,
            "explanation": self.explanation,
            "evidence_breakdown": self.evidence_breakdown,
            "hallucination_candidates": self.hallucination_candidates,
        }


@dataclass
class GraphRiskReport:
    """Risk analysis for the entire reasoning graph."""

    query_id: str
    hop_scores: list[HopRiskScore] = field(default_factory=list)
    overall_risk_score: float = 0.0
    hallucinated_hops: list[str] = field(default_factory=list)
    risk_distribution: dict[str, int] = field(default_factory=dict)
    hallucination_count: int = 0
    graph_integrity_score: float = 0.0
    highest_risk_hop: str | None = None
    explanation: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "query_id": self.query_id,
            "hop_scores": [s.to_dict() for s in self.hop_scores],
            "overall_risk_score": self.overall_risk_score,
            "hallucinated_hops": self.hallucinated_hops,
            "risk_distribution": self.risk_distribution,
            "hallucination_count": self.hallucination_count,
            "graph_integrity_score": self.graph_integrity_score,
            "highest_risk_hop": self.highest_risk_hop,
            "explanation": self.explanation,
        }


# ── Score Weights ─────────────────────────────────────────────────────────────
SCORE_WEIGHTS = {
    "factual_consistency": 0.20,
    "semantic_consistency": 0.15,
    "logical_consistency": 0.15,
    "source_agreement": 0.20,
    "embedding_similarity": 0.10,
    "confidence_calibration": 0.10,
    "external_evidence_score": 0.10,
}

# ── Thresholds ────────────────────────────────────────────────────────────────
HALLUCINATION_THRESHOLD = 0.55  # Risk score above this → hallucinated
HIGH_RISK_THRESHOLD = 0.40
LOW_RISK_THRESHOLD = 0.20


class HallucinationDetector:
    """
    Pipeline Stages 5 & 6: Hallucination Detection & Risk Scoring.

    For every reasoning hop computes:
    - Factual consistency score
    - Semantic consistency score
    - Logical consistency score
    - Source agreement score
    - Embedding similarity score
    - Confidence calibration score
    - External evidence score

    Produces composite Hallucination Risk Score with explanation.
    """

    def analyze_graph(
        self,
        rdg: ReasoningDependencyGraph,
        hops: list[ExtractedHop],
    ) -> GraphRiskReport:
        """
        Run hallucination analysis across entire reasoning graph.
        Returns GraphRiskReport with per-hop and aggregate scores.
        """
        report = GraphRiskReport(query_id=rdg.query_id)

        hop_map = {h.hop_id: h for h in hops}
        scores: list[HopRiskScore] = []

        for node in rdg.nodes:
            hop = hop_map.get(node.id)
            if hop is None:
                continue

            # Compute peer hops for context
            peer_hops = [h for h in hops if h.hop_id != hop.hop_id]
            hop_score = self._score_hop(hop, peer_hops, rdg)

            # Update graph node with risk info
            node.is_hallucinated = hop_score.is_hallucinated
            node.risk_score = hop_score.composite_risk_score

            scores.append(hop_score)

        report.hop_scores = scores
        report = self._compute_aggregate(report)

        logger.info(
            "hallucination_analysis_complete",
            query_id=rdg.query_id,
            total_hops=len(scores),
            hallucinated=report.hallucination_count,
            overall_risk=report.overall_risk_score,
        )
        return report

    def _score_hop(
        self,
        hop: ExtractedHop,
        peer_hops: list[ExtractedHop],
        rdg: ReasoningDependencyGraph,
    ) -> HopRiskScore:
        """Compute all 7 risk dimensions for a single hop."""

        factual = self._score_factual_consistency(hop)
        semantic = self._score_semantic_consistency(hop, peer_hops)
        logical = self._score_logical_consistency(hop, rdg)
        source = self._score_source_agreement(hop)
        embedding = self._score_embedding_similarity(hop, peer_hops)
        calibration = self._score_confidence_calibration(hop)
        external = self._score_external_evidence(hop)

        # Composite risk score (higher = more likely hallucinated)
        # Risk = 1 - weighted average of positive indicators
        weighted_positive = (
            factual * SCORE_WEIGHTS["factual_consistency"]
            + semantic * SCORE_WEIGHTS["semantic_consistency"]
            + logical * SCORE_WEIGHTS["logical_consistency"]
            + source * SCORE_WEIGHTS["source_agreement"]
            + embedding * SCORE_WEIGHTS["embedding_similarity"]
            + calibration * SCORE_WEIGHTS["confidence_calibration"]
            + external * SCORE_WEIGHTS["external_evidence_score"]
        )
        composite_risk = round(1.0 - weighted_positive, 4)

        # Adjust risk up if hallucination candidates are present or confidence is low
        hall_cand_penalty = len(hop.hallucination_candidates) * 0.15
        if hop.confidence < 0.5:
            hall_cand_penalty += (0.5 - hop.confidence) * 0.5

        composite_risk = min(1.0, round(composite_risk + hall_cand_penalty, 4))
        is_hallucinated = composite_risk >= HALLUCINATION_THRESHOLD or (len(hop.hallucination_candidates) > 0 and composite_risk >= 0.40)
        hall_type = self._classify_hallucination_type(hop, composite_risk) if is_hallucinated else None
        explanation = self._generate_explanation(hop, composite_risk, {
            "factual_consistency": factual,
            "semantic_consistency": semantic,
            "logical_consistency": logical,
            "source_agreement": source,
            "embedding_similarity": embedding,
            "confidence_calibration": calibration,
            "external_evidence_score": external,
        })

        return HopRiskScore(
            hop_id=hop.hop_id,
            hop_index=hop.hop_index,
            statement=hop.statement,
            factual_consistency=round(factual, 4),
            semantic_consistency=round(semantic, 4),
            logical_consistency=round(logical, 4),
            source_agreement=round(source, 4),
            embedding_similarity=round(embedding, 4),
            confidence_calibration=round(calibration, 4),
            external_evidence_score=round(external, 4),
            composite_risk_score=composite_risk,
            is_hallucinated=is_hallucinated,
            hallucination_type=hall_type,
            explanation=explanation,
            evidence_breakdown=SCORE_WEIGHTS.copy(),
            hallucination_candidates=hop.hallucination_candidates,
        )

    # ── Score Dimension Implementations ──────────────────────────────────────

    def _score_factual_consistency(self, hop: ExtractedHop) -> float:
        """
        Factual consistency based on:
        - Presence of specific verifiable claims (numbers, dates, named entities)
        - Absence of vague generalizations
        - Citation presence
        """
        score = 0.5  # Base

        # Specificity bonus
        score += hop.specificity_score * 0.3

        # Citation bonus
        citation_bonus = min(len(hop.citations) / 3.0, 1.0) * 0.2
        score += citation_bonus

        # Verifiability bonus
        score += hop.verifiability_score * 0.1

        # Penalty for hallucination candidates flagged by LLM
        penalty = len(hop.hallucination_candidates) * 0.08
        score = max(0.0, score - penalty)

        return round(min(1.0, score), 4)

    def _score_semantic_consistency(
        self, hop: ExtractedHop, peers: list[ExtractedHop]
    ) -> float:
        """
        Semantic consistency with peer hops via embedding cosine similarity.
        High consistency = semantically aligned with neighboring hops.
        """
        if not peers or not hop.semantic_embedding:
            return 0.6  # Neutral when no context

        similarities = []
        for peer in peers:
            if not peer.semantic_embedding:
                continue
            sim = self._cosine_similarity(hop.semantic_embedding, peer.semantic_embedding)
            similarities.append(sim)

        if not similarities:
            return 0.6

        avg_sim = sum(similarities) / len(similarities)
        # Transform: higher average similarity → higher semantic consistency
        return round(min(1.0, avg_sim * 1.2), 4)

    def _score_logical_consistency(
        self, hop: ExtractedHop, rdg: ReasoningDependencyGraph
    ) -> float:
        """
        Logical consistency based on:
        - Coherence with dependent hops
        - DAG structure validity
        - Hop type progression logic
        """
        # Coherence score from extractor
        base = hop.coherence_score

        # Bonus if hop correctly depends on premise/evidence nodes
        node = rdg.get_node(hop.hop_id)
        if node is None:
            return base

        # Penalize if conclusion type appears early in chain
        if hop.hop_type.value == "conclusion" and hop.hop_index < 2:
            base -= 0.2

        # Bonus for sequential logical progression
        if hop.dependency_ids:
            base += 0.1

        return round(max(0.0, min(1.0, base)), 4)

    def _score_source_agreement(self, hop: ExtractedHop) -> float:
        """
        Source agreement based on:
        - Number and quality of citations
        - Evidence text length and specificity
        - Agreement between evidence and statement
        """
        score = 0.4  # Base

        # Citation quality
        if hop.citations:
            # More citations = higher agreement
            cit_score = min(len(hop.citations) / 4.0, 1.0) * 0.3
            score += cit_score

        # Evidence quality
        if hop.evidence and len(hop.evidence) > 30:
            score += 0.2

        # Keyword overlap between statement and evidence
        stmt_words = set(hop.statement.lower().split())
        ev_words = set(hop.evidence.lower().split()) if hop.evidence else set()
        if stmt_words and ev_words:
            overlap = len(stmt_words & ev_words)
            overlap_ratio = overlap / max(len(stmt_words), 1)
            score += overlap_ratio * 0.1

        return round(min(1.0, score), 4)

    def _score_embedding_similarity(
        self, hop: ExtractedHop, peers: list[ExtractedHop]
    ) -> float:
        """
        Embedding-based coherence with adjacent hops.
        Uses cosine similarity against immediate predecessor.
        """
        if not hop.semantic_embedding:
            return 0.5

        # Find direct dependencies
        dep_peers = [p for p in peers if p.hop_id in hop.dependency_ids]
        if not dep_peers:
            # Use immediate predecessor
            prev_peers = [p for p in peers if p.hop_index == hop.hop_index - 1]
            dep_peers = prev_peers

        if not dep_peers:
            return 0.5

        sims = []
        for dep in dep_peers:
            if dep.semantic_embedding:
                sim = self._cosine_similarity(hop.semantic_embedding, dep.semantic_embedding)
                sims.append(sim)

        return round(sum(sims) / len(sims), 4) if sims else 0.5

    def _score_confidence_calibration(self, hop: ExtractedHop) -> float:
        """
        Confidence calibration: how well does stated confidence match
        the evidence quality and specificity?
        """
        # Expected confidence based on evidence
        expected = (
            hop.specificity_score * 0.4
            + hop.verifiability_score * 0.4
            + min(len(hop.citations) / 3.0, 1.0) * 0.2
        )
        stated = hop.confidence
        # Calibration = 1 - |expected - stated|
        calibration = 1.0 - abs(expected - stated)
        return round(max(0.0, calibration), 4)

    def _score_external_evidence(self, hop: ExtractedHop) -> float:
        """
        External evidence score based on citation quality and count.
        TODO: Integrate actual external knowledge base or search API.
        Currently uses citation count and diversity heuristic.
        """
        if not hop.citations:
            return 0.3

        unique_sources = len(set(c.split(":")[0] for c in hop.citations))
        source_diversity = min(unique_sources / 3.0, 1.0)
        citation_count_score = min(len(hop.citations) / 5.0, 1.0)

        return round(source_diversity * 0.5 + citation_count_score * 0.5, 4)

    def _classify_hallucination_type(
        self, hop: ExtractedHop, risk_score: float
    ) -> str:
        """Classify the type of hallucination based on hop characteristics."""
        if hop.specificity_score > 0.7 and hop.verifiability_score < 0.3:
            return "factual_fabrication"
        if hop.coherence_score < 0.3:
            return "logical_inconsistency"
        if not hop.citations and risk_score > 0.7:
            return "unsupported_claim"
        if hop.hallucination_candidates:
            return "flagged_uncertainty"
        return "semantic_drift"

    def _generate_explanation(
        self,
        hop: ExtractedHop,
        risk_score: float,
        scores: dict[str, float],
    ) -> str:
        """Generate human-readable explanation of risk score."""
        level = (
            "HIGH RISK" if risk_score >= HALLUCINATION_THRESHOLD
            else "MODERATE RISK" if risk_score >= HIGH_RISK_THRESHOLD
            else "LOW RISK"
        )

        weakest = min(scores, key=lambda k: scores[k])
        strongest = max(scores, key=lambda k: scores[k])

        return (
            f"{level} (score={risk_score:.3f}). "
            f"Strongest indicator: {strongest} ({scores[strongest]:.3f}). "
            f"Weakest indicator: {weakest} ({scores[weakest]:.3f}). "
            f"Citations: {len(hop.citations)}. "
            f"Confidence stated: {hop.confidence:.2f}. "
            f"Flagged candidates: {len(hop.hallucination_candidates)}."
        )

    def _compute_aggregate(self, report: GraphRiskReport) -> GraphRiskReport:
        """Compute aggregate metrics for the entire graph."""
        if not report.hop_scores:
            return report

        scores = [s.composite_risk_score for s in report.hop_scores]
        report.overall_risk_score = round(sum(scores) / len(scores), 4)
        report.hallucinated_hops = [
            s.hop_id for s in report.hop_scores if s.is_hallucinated
        ]
        report.hallucination_count = len(report.hallucinated_hops)

        # Risk distribution
        report.risk_distribution = {
            "low": sum(1 for s in scores if s < LOW_RISK_THRESHOLD),
            "moderate": sum(1 for s in scores if LOW_RISK_THRESHOLD <= s < HIGH_RISK_THRESHOLD),
            "high": sum(1 for s in scores if HIGH_RISK_THRESHOLD <= s < HALLUCINATION_THRESHOLD),
            "critical": sum(1 for s in scores if s >= HALLUCINATION_THRESHOLD),
        }

        # Graph integrity: inverse of hallucination ratio
        total = len(report.hop_scores)
        hallucinated = report.hallucination_count
        report.graph_integrity_score = round((total - hallucinated) / max(total, 1), 4)

        # Highest risk hop
        if report.hop_scores:
            worst = max(report.hop_scores, key=lambda s: s.composite_risk_score)
            report.highest_risk_hop = worst.hop_id

        report.explanation = (
            f"Analyzed {total} reasoning hops. "
            f"Detected {hallucinated} hallucinated hop(s). "
            f"Overall risk: {report.overall_risk_score:.3f}. "
            f"Graph integrity: {report.graph_integrity_score:.3f}."
        )

        return report

    def _cosine_similarity(self, a: list[float], b: list[float]) -> float:
        """Cosine similarity between two vectors."""
        if len(a) != len(b):
            return 0.0
        dot = sum(x * y for x, y in zip(a, b))
        norm_a = math.sqrt(sum(x * x for x in a))
        norm_b = math.sqrt(sum(x * x for x in b))
        if norm_a == 0 or norm_b == 0:
            return 0.0
        return max(-1.0, min(1.0, dot / (norm_a * norm_b)))
