"""HopTrace Hallucination API"""
from __future__ import annotations
from typing import Any
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc, func
from backend.core.database import get_db
from backend.core.logging import get_logger
from backend.models.models import HallucinationScore, Query as QueryModel
import uuid

logger = get_logger(__name__)
router = APIRouter()


@router.get("/{query_id}", summary="Get hallucination scores for a query")
async def get_hallucination_scores(
    query_id: str,
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    stmt = select(HallucinationScore).where(
        HallucinationScore.query_id == uuid.UUID(query_id)
    ).order_by(HallucinationScore.created_at)
    rows = (await db.execute(stmt)).scalars().all()
    return {
        "query_id": query_id,
        "scores": [
            {
                "id": str(r.id),
                "hop_label": r.hop_label,
                "factual_consistency": r.factual_consistency,
                "semantic_consistency": r.semantic_consistency,
                "logical_consistency": r.logical_consistency,
                "source_agreement": r.source_agreement,
                "embedding_similarity": r.embedding_similarity,
                "confidence_calibration": r.confidence_calibration,
                "external_evidence_score": r.external_evidence_score,
                "composite_risk_score": r.composite_risk_score,
                "is_hallucinated": r.is_hallucinated,
                "hallucination_type": r.hallucination_type,
                "explanation": r.explanation,
            }
            for r in rows
        ],
    }


@router.get("/analytics/distribution", summary="Get risk score distribution across all queries")
async def get_risk_distribution(
    limit: int = Query(default=1000, le=5000),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    stmt = select(HallucinationScore.composite_risk_score, HallucinationScore.is_hallucinated)
    rows = (await db.execute(stmt.limit(limit))).all()
    scores = [r[0] for r in rows]
    hallucinated = [r[1] for r in rows]
    if not scores:
        return {"distribution": [], "total_analyzed": 0, "hallucination_rate": 0.0}
    hall_rate = sum(hallucinated) / len(hallucinated) if hallucinated else 0.0
    bins = [0, 0.2, 0.4, 0.55, 0.7, 1.0]
    distribution = []
    for i in range(len(bins) - 1):
        count = sum(1 for s in scores if bins[i] <= s < bins[i + 1])
        distribution.append({
            "range": f"{bins[i]:.1f}-{bins[i+1]:.1f}",
            "count": count,
            "percentage": round(count / len(scores) * 100, 2) if scores else 0.0,
        })
    return {
        "distribution": distribution,
        "total_analyzed": len(scores),
        "hallucination_rate": round(hall_rate, 4),
        "avg_risk_score": round(sum(scores) / len(scores), 4) if scores else 0.0,
    }
