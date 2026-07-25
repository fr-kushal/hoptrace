"""
HopTrace AI Engine
Hop Extractor — Pipeline Stage 3
Extracts, classifies, and structures individual reasoning hops from LLM output.
Produces structured hop nodes ready for graph construction.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

import numpy as np

from backend.core.logging import get_logger
from backend.providers.base import HopType, LLMResponse, ReasoningHopSchema

logger = get_logger(__name__)


@dataclass
class ExtractedHop:
    """Fully processed reasoning hop with enhanced metadata."""

    hop_id: str
    hop_index: int
    statement: str
    evidence: str
    citations: list[str] = field(default_factory=list)
    confidence: float = 0.0
    dependency_ids: list[str] = field(default_factory=list)
    hop_type: HopType = HopType.REASONING
    semantic_embedding: list[float] = field(default_factory=list)
    hallucination_candidates: list[str] = field(default_factory=list)
    # Enhanced extraction fields
    keywords: list[str] = field(default_factory=list)
    entities: list[str] = field(default_factory=list)
    claim_type: str = "factual"
    verifiability_score: float = 0.0
    specificity_score: float = 0.0
    coherence_score: float = 0.0
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "hop_id": self.hop_id,
            "hop_index": self.hop_index,
            "statement": self.statement,
            "evidence": self.evidence,
            "citations": self.citations,
            "confidence": self.confidence,
            "dependency_ids": self.dependency_ids,
            "hop_type": self.hop_type.value,
            "semantic_embedding": self.semantic_embedding,
            "hallucination_candidates": self.hallucination_candidates,
            "keywords": self.keywords,
            "entities": self.entities,
            "claim_type": self.claim_type,
            "verifiability_score": self.verifiability_score,
            "specificity_score": self.specificity_score,
            "coherence_score": self.coherence_score,
            "metadata": self.metadata,
        }


class HopExtractor:
    """
    Pipeline Stage 3: Hop Extraction.
    Transforms raw reasoning hops into richly annotated ExtractedHop objects.
    Performs:
    - Keyword and entity extraction
    - Claim type classification
    - Verifiability scoring
    - Specificity scoring
    - Coherence scoring between consecutive hops
    """

    # Patterns for claim type classification
    FACTUAL_PATTERNS = [
        r"\b(is|was|were|are|has|have|had)\b",
        r"\b(founded|born|died|established|created)\b",
        r"\b\d{4}\b",  # years
        r"\b(located|situated|positioned)\b",
    ]
    CAUSAL_PATTERNS = [
        r"\b(because|therefore|thus|hence|consequently|as a result)\b",
        r"\b(caused|led to|resulted in|triggered|produced)\b",
        r"\b(due to|owing to)\b",
    ]
    COMPARATIVE_PATTERNS = [
        r"\b(more|less|greater|smaller|larger|higher|lower|better|worse)\b",
        r"\b(than|compared to|relative to)\b",
    ]
    INFERENTIAL_PATTERNS = [
        r"\b(suggests|implies|indicates|demonstrates|shows|proves)\b",
        r"\b(likely|probably|presumably|apparently)\b",
    ]

    def extract_all(self, response: LLMResponse) -> list[ExtractedHop]:
        """
        Extract and enrich all hops from an LLM response.
        Returns list of ExtractedHop objects ready for graph construction.
        """
        hops = response.reasoning_hops
        extracted: list[ExtractedHop] = []

        for raw_hop in hops:
            extracted_hop = self._extract_hop(raw_hop)
            extracted.append(extracted_hop)

        # Compute inter-hop coherence scores
        self._compute_coherence(extracted)

        logger.info(
            "hops_extracted",
            count=len(extracted),
            claim_types=list({e.claim_type for e in extracted}),
        )
        return extracted

    def _extract_hop(self, raw: ReasoningHopSchema) -> ExtractedHop:
        """Process a single raw hop into an ExtractedHop."""
        keywords = self._extract_keywords(raw.statement)
        entities = self._extract_entities(raw.statement)
        claim_type = self._classify_claim(raw.statement)
        verifiability = self._score_verifiability(raw)
        specificity = self._score_specificity(raw.statement)

        return ExtractedHop(
            hop_id=raw.hop_id,
            hop_index=raw.hop_index,
            statement=raw.statement,
            evidence=raw.evidence,
            citations=raw.citations,
            confidence=raw.confidence,
            dependency_ids=raw.dependency_ids,
            hop_type=raw.hop_type,
            semantic_embedding=raw.semantic_embedding,
            hallucination_candidates=raw.hallucination_candidates,
            keywords=keywords,
            entities=entities,
            claim_type=claim_type,
            verifiability_score=verifiability,
            specificity_score=specificity,
            coherence_score=0.0,  # Computed in _compute_coherence
            metadata=raw.metadata,
        )

    def _extract_keywords(self, text: str, max_keywords: int = 10) -> list[str]:
        """Simple keyword extraction via stopword filtering and frequency."""
        STOPWORDS = {
            "the", "a", "an", "and", "or", "but", "in", "on", "at", "to", "for",
            "of", "with", "by", "from", "is", "was", "are", "were", "be", "been",
            "has", "have", "had", "this", "that", "which", "who", "it", "its",
        }
        words = re.findall(r"\b[a-zA-Z]{3,}\b", text.lower())
        filtered = [w for w in words if w not in STOPWORDS]
        # Simple frequency-based selection
        freq: dict[str, int] = {}
        for w in filtered:
            freq[w] = freq.get(w, 0) + 1
        sorted_words = sorted(freq.items(), key=lambda x: x[1], reverse=True)
        return [w for w, _ in sorted_words[:max_keywords]]

    def _extract_entities(self, text: str) -> list[str]:
        """Extract potential named entities via capitalization heuristic."""
        # Simplified NER using capitalization patterns
        # In production, replace with spaCy or similar
        pattern = r"\b([A-Z][a-z]+(?:\s+[A-Z][a-z]+)*)\b"
        matches = re.findall(pattern, text)
        # Filter out sentence starters
        entities = [m for m in matches if len(m) > 3 and " " in m or m.isupper()]
        return list(set(entities))[:8]

    def _classify_claim(self, text: str) -> str:
        """Classify the type of claim in a hop statement."""
        text_lower = text.lower()
        for pattern in self.CAUSAL_PATTERNS:
            if re.search(pattern, text_lower):
                return "causal"
        for pattern in self.COMPARATIVE_PATTERNS:
            if re.search(pattern, text_lower):
                return "comparative"
        for pattern in self.INFERENTIAL_PATTERNS:
            if re.search(pattern, text_lower):
                return "inferential"
        for pattern in self.FACTUAL_PATTERNS:
            if re.search(pattern, text_lower):
                return "factual"
        return "descriptive"

    def _score_verifiability(self, hop: ReasoningHopSchema) -> float:
        """
        Score how verifiable a hop is based on:
        - Number of citations
        - Specificity of evidence
        - Confidence level
        - Presence of hallucination candidates
        """
        score = hop.confidence * 0.4
        citation_bonus = min(len(hop.citations) * 0.1, 0.3)
        evidence_bonus = 0.2 if hop.evidence and len(hop.evidence) > 20 else 0.0
        hallucination_penalty = len(hop.hallucination_candidates) * 0.05
        score = min(1.0, score + citation_bonus + evidence_bonus - hallucination_penalty)
        return round(max(0.0, score), 3)

    def _score_specificity(self, text: str) -> float:
        """
        Score how specific a statement is based on:
        - Presence of numbers/dates
        - Named entities
        - Length and detail
        """
        score = 0.0
        if re.search(r"\b\d+\b", text):
            score += 0.3
        if re.search(r"\b\d{4}\b", text):
            score += 0.2
        entities = self._extract_entities(text)
        score += min(len(entities) * 0.1, 0.3)
        length_score = min(len(text) / 200, 0.2)
        score += length_score
        return round(min(1.0, score), 3)

    def _compute_coherence(self, hops: list[ExtractedHop]) -> None:
        """
        Compute coherence between consecutive hops using keyword overlap.
        Updates coherence_score in-place.
        """
        for i, hop in enumerate(hops):
            if i == 0:
                hop.coherence_score = 1.0  # First hop is always coherent
                continue

            prev_keywords = set(hops[i - 1].keywords)
            curr_keywords = set(hop.keywords)

            if not prev_keywords or not curr_keywords:
                hop.coherence_score = 0.5
                continue

            overlap = len(prev_keywords & curr_keywords)
            union = len(prev_keywords | curr_keywords)
            jaccard = overlap / union if union > 0 else 0.0
            hop.coherence_score = round(jaccard * 0.7 + 0.3, 3)  # Baseline 0.3
