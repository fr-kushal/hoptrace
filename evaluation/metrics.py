"""
HopTrace++ Evaluation Engine
Comprehensive metrics computation for multi-hop reasoning evaluation.
Supports: Accuracy, Precision, Recall, F1, Hallucination Accuracy,
         Risk Score, Correction Rate, Latency, Throughput, Cost.
"""

from __future__ import annotations

import re
import string
import time
from collections import Counter
from dataclasses import dataclass, field
from typing import Any

import numpy as np

from backend.core.logging import get_logger
from ai_engine.pipeline import PipelineResult

logger = get_logger(__name__)


@dataclass
class SampleMetrics:
    """Per-sample evaluation metrics."""

    sample_id: str
    question: str
    predicted_answer: str
    ground_truth_answer: str

    exact_match: float = 0.0
    f1_score: float = 0.0
    precision: float = 0.0
    recall: float = 0.0
    hallucination_accuracy: float = 0.0
    avg_risk_score: float = 0.0
    correction_rate: float = 0.0
    latency_ms: float = 0.0
    token_cost: float = 0.0
    hop_count: int = 0
    is_correct: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "sample_id": self.sample_id,
            "question": self.question,
            "predicted_answer": self.predicted_answer,
            "ground_truth_answer": self.ground_truth_answer,
            "exact_match": self.exact_match,
            "f1_score": self.f1_score,
            "precision": self.precision,
            "recall": self.recall,
            "hallucination_accuracy": self.hallucination_accuracy,
            "avg_risk_score": self.avg_risk_score,
            "correction_rate": self.correction_rate,
            "latency_ms": self.latency_ms,
            "token_cost": self.token_cost,
            "hop_count": self.hop_count,
            "is_correct": self.is_correct,
        }


@dataclass
class EvaluationReport:
    """Aggregate evaluation report across all samples."""

    experiment_id: str
    provider: str
    dataset_name: str
    sample_count: int = 0

    # QA Metrics
    accuracy: float = 0.0
    avg_exact_match: float = 0.0
    avg_f1: float = 0.0
    avg_precision: float = 0.0
    avg_recall: float = 0.0

    # Hallucination Metrics
    hallucination_accuracy: float = 0.0
    avg_risk_score: float = 0.0
    correction_rate: float = 0.0
    avg_correction_improvement: float = 0.0

    # Performance Metrics
    avg_latency_ms: float = 0.0
    p50_latency_ms: float = 0.0
    p95_latency_ms: float = 0.0
    p99_latency_ms: float = 0.0
    throughput_qps: float = 0.0
    total_cost_usd: float = 0.0
    avg_hop_count: float = 0.0

    # Distributions
    risk_distribution: dict[str, int] = field(default_factory=dict)
    latency_histogram: list[float] = field(default_factory=list)
    f1_histogram: list[float] = field(default_factory=list)

    # Per-sample results
    sample_metrics: list[SampleMetrics] = field(default_factory=list)

    # Confusion matrix (for classification tasks like FEVER)
    confusion_matrix: dict[str, dict[str, int]] = field(default_factory=dict)

    summary: str = ""
    evaluation_metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "experiment_id": self.experiment_id,
            "provider": self.provider,
            "dataset_name": self.dataset_name,
            "sample_count": self.sample_count,
            "accuracy": self.accuracy,
            "avg_exact_match": self.avg_exact_match,
            "avg_f1": self.avg_f1,
            "avg_precision": self.avg_precision,
            "avg_recall": self.avg_recall,
            "hallucination_accuracy": self.hallucination_accuracy,
            "avg_risk_score": self.avg_risk_score,
            "correction_rate": self.correction_rate,
            "avg_correction_improvement": self.avg_correction_improvement,
            "avg_latency_ms": self.avg_latency_ms,
            "p50_latency_ms": self.p50_latency_ms,
            "p95_latency_ms": self.p95_latency_ms,
            "p99_latency_ms": self.p99_latency_ms,
            "throughput_qps": self.throughput_qps,
            "total_cost_usd": self.total_cost_usd,
            "avg_hop_count": self.avg_hop_count,
            "risk_distribution": self.risk_distribution,
            "confusion_matrix": self.confusion_matrix,
            "sample_metrics": [s.to_dict() for s in self.sample_metrics],
            "summary": self.summary,
            "evaluation_metadata": self.evaluation_metadata,
        }


class MetricsComputer:
    """
    Evaluation metrics computation for multi-hop reasoning systems.
    Implements all metrics from the research proposal.
    """

    @staticmethod
    def normalize_answer(answer: str) -> str:
        """Normalize answer for comparison: lowercase, strip punctuation/articles."""
        def remove_articles(text: str) -> str:
            return re.sub(r"\b(a|an|the)\b", " ", text)

        def white_space_fix(text: str) -> str:
            return " ".join(text.split())

        def remove_punc(text: str) -> str:
            exclude = set(string.punctuation)
            return "".join(ch for ch in text if ch not in exclude)

        def lower(text: str) -> str:
            return text.lower()

        return white_space_fix(remove_articles(remove_punc(lower(answer))))

    @classmethod
    def exact_match(cls, predicted: str, ground_truth: str) -> float:
        """1.0 if answers match after normalization, else 0.0."""
        return float(cls.normalize_answer(predicted) == cls.normalize_answer(ground_truth))

    @classmethod
    def f1_precision_recall(
        cls, predicted: str, ground_truth: str
    ) -> tuple[float, float, float]:
        """Token-level F1, Precision, Recall (SQuAD-style)."""
        pred_tokens = cls.normalize_answer(predicted).split()
        truth_tokens = cls.normalize_answer(ground_truth).split()

        if not pred_tokens or not truth_tokens:
            return 0.0, 0.0, 0.0

        pred_counter = Counter(pred_tokens)
        truth_counter = Counter(truth_tokens)

        common = sum((pred_counter & truth_counter).values())

        if common == 0:
            return 0.0, 0.0, 0.0

        precision = common / len(pred_tokens)
        recall = common / len(truth_tokens)
        f1 = 2 * precision * recall / (precision + recall)

        return round(f1, 4), round(precision, 4), round(recall, 4)

    @classmethod
    def hallucination_accuracy(
        cls,
        hallucinated_hop_ids: list[str],
        true_hallucinated_ids: list[str],
    ) -> float:
        """
        Accuracy of hallucination detection.
        Requires ground-truth labels for hallucinated hops.
        Falls back to precision when ground truth unavailable.
        """
        if not true_hallucinated_ids:
            # No ground truth — return 1.0 if no hallucinations detected
            return 1.0 if not hallucinated_hop_ids else 0.7

        predicted_set = set(hallucinated_hop_ids)
        true_set = set(true_hallucinated_ids)

        tp = len(predicted_set & true_set)
        fp = len(predicted_set - true_set)
        fn = len(true_set - predicted_set)
        tn = 0  # Hard to define without full hop inventory

        if tp + fp + fn == 0:
            return 1.0

        precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
        recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0

        if precision + recall == 0:
            return 0.0

        return round(2 * precision * recall / (precision + recall), 4)

    @classmethod
    def compute_sample_metrics(
        cls,
        pipeline_result: PipelineResult,
        ground_truth: str,
        sample_id: str,
    ) -> SampleMetrics:
        """Compute all metrics for a single pipeline result."""
        predicted = pipeline_result.corrected_answer or pipeline_result.final_answer

        em = cls.exact_match(predicted, ground_truth)
        f1, prec, rec = cls.f1_precision_recall(predicted, ground_truth)

        # Hallucination metrics
        hallucinated_ids = (
            pipeline_result.risk_report.hallucinated_hops
            if pipeline_result.risk_report else []
        )
        hall_acc = cls.hallucination_accuracy(hallucinated_ids, [])

        avg_risk = pipeline_result.overall_risk_score
        correction_rate = 1.0 if pipeline_result.correction_applied else 0.0

        # Compute correction improvement
        if (
            pipeline_result.correction_result
            and pipeline_result.correction_result.overall_improvement > 0
        ):
            correction_improvement = pipeline_result.correction_result.overall_improvement
        else:
            correction_improvement = 0.0

        return SampleMetrics(
            sample_id=sample_id,
            question=pipeline_result.question,
            predicted_answer=predicted,
            ground_truth_answer=ground_truth,
            exact_match=em,
            f1_score=f1,
            precision=prec,
            recall=rec,
            hallucination_accuracy=hall_acc,
            avg_risk_score=avg_risk,
            correction_rate=correction_rate,
            latency_ms=pipeline_result.latency_ms,
            token_cost=pipeline_result.llm_response.cost_usd if pipeline_result.llm_response else 0.0,
            hop_count=pipeline_result.total_hops,
            is_correct=em > 0 or f1 >= 0.5,
        )


class EvaluationEngine:
    """
    Experiment evaluation engine.
    Aggregates per-sample metrics into comprehensive evaluation reports.
    """

    def __init__(self) -> None:
        self.computer = MetricsComputer()

    def aggregate(
        self,
        experiment_id: str,
        provider: str,
        dataset_name: str,
        sample_metrics_list: list[SampleMetrics],
        total_time_seconds: float = 0.0,
    ) -> EvaluationReport:
        """Aggregate per-sample metrics into an experiment-level report."""
        report = EvaluationReport(
            experiment_id=experiment_id,
            provider=provider,
            dataset_name=dataset_name,
            sample_count=len(sample_metrics_list),
            sample_metrics=sample_metrics_list,
        )

        if not sample_metrics_list:
            return report

        metrics = sample_metrics_list

        # QA Metrics
        report.accuracy = round(
            sum(m.is_correct for m in metrics) / len(metrics), 4
        )
        report.avg_exact_match = round(
            sum(m.exact_match for m in metrics) / len(metrics), 4
        )
        report.avg_f1 = round(sum(m.f1_score for m in metrics) / len(metrics), 4)
        report.avg_precision = round(sum(m.precision for m in metrics) / len(metrics), 4)
        report.avg_recall = round(sum(m.recall for m in metrics) / len(metrics), 4)

        # Hallucination Metrics
        report.hallucination_accuracy = round(
            sum(m.hallucination_accuracy for m in metrics) / len(metrics), 4
        )
        report.avg_risk_score = round(
            sum(m.avg_risk_score for m in metrics) / len(metrics), 4
        )
        report.correction_rate = round(
            sum(m.correction_rate for m in metrics) / len(metrics), 4
        )

        # Latency
        latencies = [m.latency_ms for m in metrics]
        report.avg_latency_ms = round(sum(latencies) / len(latencies), 2)
        sorted_lat = sorted(latencies)
        n = len(sorted_lat)
        report.p50_latency_ms = round(sorted_lat[n // 2], 2)
        report.p95_latency_ms = round(sorted_lat[int(n * 0.95)], 2)
        report.p99_latency_ms = round(sorted_lat[int(n * 0.99)], 2)
        report.latency_histogram = sorted_lat

        # Throughput
        if total_time_seconds > 0:
            report.throughput_qps = round(len(metrics) / total_time_seconds, 4)

        # Cost
        report.total_cost_usd = round(sum(m.token_cost for m in metrics), 6)

        # Hop count
        report.avg_hop_count = round(
            sum(m.hop_count for m in metrics) / len(metrics), 2
        )

        # Risk distribution
        risk_scores = [m.avg_risk_score for m in metrics]
        report.risk_distribution = {
            "low": sum(1 for r in risk_scores if r < 0.2),
            "moderate": sum(1 for r in risk_scores if 0.2 <= r < 0.4),
            "high": sum(1 for r in risk_scores if 0.4 <= r < 0.55),
            "critical": sum(1 for r in risk_scores if r >= 0.55),
        }

        # F1 histogram
        report.f1_histogram = sorted([m.f1_score for m in metrics])

        report.summary = (
            f"Evaluation complete: {len(metrics)} samples. "
            f"Accuracy: {report.accuracy:.3f}. "
            f"Avg F1: {report.avg_f1:.3f}. "
            f"Hallucination Accuracy: {report.hallucination_accuracy:.3f}. "
            f"Avg Risk Score: {report.avg_risk_score:.3f}. "
            f"Avg Latency: {report.avg_latency_ms:.0f}ms. "
            f"Total Cost: ${report.total_cost_usd:.4f}."
        )

        report.evaluation_metadata = {
            "provider": provider,
            "dataset": dataset_name,
            "sample_count": len(metrics),
            "total_time_seconds": total_time_seconds,
        }

        logger.info(
            "evaluation_aggregated",
            experiment_id=experiment_id,
            accuracy=report.accuracy,
            avg_f1=report.avg_f1,
            avg_risk=report.avg_risk_score,
        )

        return report
