"""
HopTrace Research Pipeline
9-stage multi-hop reasoning orchestrator.

Stage 1: User Query
Stage 2: Chain of Thought Generation
Stage 3: Hop Extraction
Stage 4: Reasoning Dependency Graph
Stage 5: Hallucination Detection
Stage 6: Hallucination Risk Score
Stage 7: Propagation Analysis
Stage 8: Selective Self-Correction
Stage 9: Verified Final Answer
"""

from __future__ import annotations

import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, AsyncGenerator

from backend.core.logging import get_logger
from backend.providers.base import LLMResponse
from ai_engine.cot_generator import ChainOfThoughtGenerator
from ai_engine.hop_extractor import ExtractedHop, HopExtractor
from graph_engine.rdg_builder import ReasoningDependencyGraph, ReasoningGraphBuilder
from hallucination_engine.detector import GraphRiskReport, HallucinationDetector
from hallucination_engine.propagation import PropagationEngine, PropagationReport
from correction_engine.corrector import CorrectionResult, SelectiveSelfCorrector

logger = get_logger(__name__)


@dataclass
class PipelineResult:
    """
    Complete result from the 9-stage research pipeline.
    Encapsulates all intermediate and final outputs.
    """

    query_id: str
    question: str
    provider: str
    model: str

    # Stage outputs
    llm_response: LLMResponse | None = None
    extracted_hops: list[ExtractedHop] = field(default_factory=list)
    reasoning_graph: ReasoningDependencyGraph | None = None
    risk_report: GraphRiskReport | None = None
    propagation_report: PropagationReport | None = None
    correction_result: CorrectionResult | None = None

    # Aggregated metrics
    final_answer: str = ""
    corrected_answer: str = ""
    total_hops: int = 0
    hallucination_count: int = 0
    overall_risk_score: float = 0.0
    correction_applied: bool = False
    latency_ms: float = 0.0

    # Stage timing (milliseconds)
    stage_timings: dict[str, float] = field(default_factory=dict)
    pipeline_metadata: dict[str, Any] = field(default_factory=dict)

    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    status: str = "completed"
    error: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "query_id": self.query_id,
            "question": self.question,
            "provider": self.provider,
            "model": self.model,
            "final_answer": self.final_answer,
            "corrected_answer": self.corrected_answer,
            "total_hops": self.total_hops,
            "hallucination_count": self.hallucination_count,
            "overall_risk_score": self.overall_risk_score,
            "correction_applied": self.correction_applied,
            "latency_ms": self.latency_ms,
            "stage_timings": self.stage_timings,
            "reasoning_graph": self.reasoning_graph.to_dict() if self.reasoning_graph else None,
            "risk_report": self.risk_report.to_dict() if self.risk_report else None,
            "propagation_report": self.propagation_report.to_dict() if self.propagation_report else None,
            "correction_result": self.correction_result.to_dict() if self.correction_result else None,
            "status": self.status,
            "error": self.error,
            "created_at": self.created_at.isoformat(),
            "pipeline_metadata": self.pipeline_metadata,
        }


@dataclass
class PipelineConfig:
    """Configuration for a pipeline run."""

    provider_name: str | None = None
    apply_correction: bool = True
    correction_threshold: float = 0.55
    max_hops: int = 10
    enable_propagation: bool = True
    context: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)


class ResearchPipeline:
    """
    End-to-end research pipeline orchestrator.
    Coordinates all 9 stages in sequence with timing and error handling.
    Each stage is independently instrumented and isolated.
    """

    def __init__(self, config: PipelineConfig | None = None) -> None:
        self.config = config or PipelineConfig()
        provider = self.config.provider_name

        # Initialize all stage services
        self.cot_generator = ChainOfThoughtGenerator(provider)
        self.hop_extractor = HopExtractor()
        self.graph_builder = ReasoningGraphBuilder()
        self.hallucination_detector = HallucinationDetector()
        self.propagation_engine = PropagationEngine()
        self.corrector = SelectiveSelfCorrector(provider)

        logger.info(
            "pipeline_initialized",
            provider=self.cot_generator.provider.provider_type.value,
            model=self.cot_generator.provider.model_name,
        )

    async def run(
        self,
        question: str,
        query_id: str | None = None,
    ) -> PipelineResult:
        """
        Execute the full 9-stage pipeline for a question.
        Returns PipelineResult with all stage outputs.
        """
        if not query_id:
            query_id = str(uuid.uuid4())

        pipeline_start = time.monotonic()
        result = PipelineResult(
            query_id=query_id,
            question=question,
            provider=self.cot_generator.provider.provider_type.value,
            model=self.cot_generator.provider.model_name,
        )

        logger.info("pipeline_started", query_id=query_id, question=question[:100])

        try:
            # ── Stage 2: Chain of Thought Generation ────────────────────────
            t = time.monotonic()
            llm_response = await self.cot_generator.generate(
                question=question,
                context=self.config.context,
            )
            result.llm_response = llm_response
            result.stage_timings["cot_generation"] = round((time.monotonic() - t) * 1000, 2)

            # ── Stage 3: Hop Extraction ──────────────────────────────────────
            t = time.monotonic()
            extracted_hops = self.hop_extractor.extract_all(llm_response)
            result.extracted_hops = extracted_hops
            result.total_hops = len(extracted_hops)
            result.stage_timings["hop_extraction"] = round((time.monotonic() - t) * 1000, 2)

            # ── Stage 4: Reasoning Dependency Graph ──────────────────────────
            t = time.monotonic()
            rdg = self.graph_builder.build(
                query_id=query_id,
                hops=extracted_hops,
            )
            result.reasoning_graph = rdg
            result.stage_timings["graph_construction"] = round((time.monotonic() - t) * 1000, 2)

            # ── Stages 5 & 6: Hallucination Detection & Risk Scoring ─────────
            t = time.monotonic()
            risk_report = self.hallucination_detector.analyze_graph(rdg, extracted_hops)
            result.risk_report = risk_report
            result.hallucination_count = risk_report.hallucination_count
            result.overall_risk_score = risk_report.overall_risk_score
            result.stage_timings["hallucination_detection"] = round((time.monotonic() - t) * 1000, 2)

            # ── Stage 7: Propagation Analysis ────────────────────────────────
            if self.config.enable_propagation:
                t = time.monotonic()
                propagation_report = self.propagation_engine.analyze(rdg, risk_report)
                result.propagation_report = propagation_report
                result.stage_timings["propagation_analysis"] = round((time.monotonic() - t) * 1000, 2)

            # ── Stage 8: Selective Self-Correction ───────────────────────────
            if self.config.apply_correction and risk_report.hallucination_count > 0:
                t = time.monotonic()
                correction = await self.corrector.correct(
                    question=question,
                    original_response=llm_response,
                    risk_report=risk_report,
                    propagation_report=result.propagation_report or PropagationReport(query_id=query_id),
                    original_rdg=rdg,
                    original_hops=extracted_hops,
                )
                result.correction_result = correction
                result.correction_applied = True
                result.corrected_answer = correction.corrected_answer
                result.stage_timings["self_correction"] = round((time.monotonic() - t) * 1000, 2)

            # ── Stage 9: Verified Final Answer ────────────────────────────────
            result.final_answer = llm_response.final_answer
            if not result.corrected_answer:
                result.corrected_answer = result.final_answer

            result.latency_ms = round((time.monotonic() - pipeline_start) * 1000, 2)
            result.pipeline_metadata = {
                "stage_count": 9,
                "stages_completed": len(result.stage_timings),
                "provider": result.provider,
                "model": result.model,
                "token_input": llm_response.token_count_input,
                "token_output": llm_response.token_count_output,
                "cost_usd": llm_response.cost_usd,
            }

            logger.info(
                "pipeline_completed",
                query_id=query_id,
                total_hops=result.total_hops,
                hallucination_count=result.hallucination_count,
                correction_applied=result.correction_applied,
                latency_ms=result.latency_ms,
            )

        except Exception as exc:
            result.status = "error"
            result.error = str(exc)
            result.latency_ms = round((time.monotonic() - pipeline_start) * 1000, 2)
            logger.error("pipeline_error", query_id=query_id, error=str(exc), exc_info=True)

        return result

    async def stream_run(
        self, question: str, query_id: str | None = None
    ) -> AsyncGenerator[dict[str, Any], None]:
        """
        Stream pipeline execution stage-by-stage for real-time frontend updates.
        Yields stage progress events.
        """
        if not query_id:
            query_id = str(uuid.uuid4())

        yield {"event": "pipeline_started", "query_id": query_id, "question": question}

        try:
            # Stream CoT generation
            yield {"event": "stage_started", "stage": "cot_generation", "stage_index": 2}
            async for chunk in self.cot_generator.provider.stream(question=question):
                yield {"event": "stream_chunk", "chunk": chunk.dict()}

            # Run remaining stages
            yield {"event": "stage_started", "stage": "hop_extraction", "stage_index": 3}
            result = await self.run(question=question, query_id=query_id)

            yield {"event": "stage_started", "stage": "graph_construction", "stage_index": 4}
            yield {"event": "stage_started", "stage": "hallucination_detection", "stage_index": 5}
            yield {"event": "stage_started", "stage": "propagation_analysis", "stage_index": 7}
            yield {"event": "stage_started", "stage": "self_correction", "stage_index": 8}

            yield {
                "event": "pipeline_complete",
                "query_id": query_id,
                "result": result.to_dict(),
            }

        except Exception as exc:
            yield {"event": "pipeline_error", "query_id": query_id, "error": str(exc)}
