"""HopTrace Analytics API"""
from __future__ import annotations
from datetime import datetime, timezone, timedelta
from typing import Any
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, desc
from backend.core.database import get_db
from backend.core.logging import get_logger
from backend.models.models import Query as QueryModel, HallucinationScore, Experiment

logger = get_logger(__name__)
router = APIRouter()


@router.get("/overview", summary="Dashboard overview metrics")
async def get_overview(db: AsyncSession = Depends(get_db)) -> dict[str, Any]:
    try:
        total_queries = (await db.execute(select(func.count(QueryModel.id)))).scalar() or 0
        total_experiments = (await db.execute(select(func.count(Experiment.id)))).scalar() or 0
        total_hallucinations = (
            await db.execute(select(func.count(HallucinationScore.id)).where(
                HallucinationScore.is_hallucinated == True  # noqa
            ))
        ).scalar() or 0
        avg_risk = (
            await db.execute(select(func.avg(HallucinationScore.composite_risk_score)))
        ).scalar() or 0.0
        avg_latency = (
            await db.execute(select(func.avg(QueryModel.latency_ms)))
        ).scalar() or 0.0

        return {
            "total_queries": total_queries,
            "total_experiments": total_experiments,
            "total_hallucinations_detected": total_hallucinations,
            "avg_risk_score": round(float(avg_risk), 4),
            "avg_latency_ms": round(float(avg_latency), 2),
        }
    except Exception as exc:
        logger.error("overview_error", error=str(exc))
        return {
            "total_queries": 0, "total_experiments": 0,
            "total_hallucinations_detected": 0, "avg_risk_score": 0.0, "avg_latency_ms": 0.0,
        }


@router.get("/timeseries", summary="Time-series metrics for charts")
async def get_timeseries(
    days: int = Query(default=30, ge=1, le=365),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    try:
        stmt = (
            select(
                func.date_trunc("day", QueryModel.created_at).label("day"),
                func.count(QueryModel.id).label("count"),
                func.avg(QueryModel.overall_risk_score).label("avg_risk"),
                func.avg(QueryModel.latency_ms).label("avg_latency"),
            )
            .where(QueryModel.created_at >= cutoff)
            .group_by("day")
            .order_by("day")
        )
        rows = (await db.execute(stmt)).all()
        return {
            "period_days": days,
            "series": [
                {
                    "date": str(r.day)[:10] if r.day else None,
                    "query_count": r.count or 0,
                    "avg_risk_score": round(float(r.avg_risk or 0), 4),
                    "avg_latency_ms": round(float(r.avg_latency or 0), 2),
                }
                for r in rows
            ],
        }
    except Exception as exc:
        return {"period_days": days, "series": [], "error": str(exc)}


@router.get("/provider-comparison", summary="Compare metrics across providers")
async def provider_comparison(db: AsyncSession = Depends(get_db)) -> dict[str, Any]:
    try:
        stmt = (
            select(
                Experiment.config["provider"].astext.label("provider"),
                func.count(Experiment.id).label("count"),
                func.avg(func.cast(Experiment.results["accuracy"].astext, type_=func.Float)).label("avg_acc"),
            )
            .where(Experiment.status == "completed")
            .group_by("provider")
        )
        rows = (await db.execute(stmt)).all()
        return {
            "providers": [
                {"provider": r.provider, "experiment_count": r.count}
                for r in rows
            ]
        }
    except Exception as exc:
        return {"providers": [], "error": str(exc)}


@router.get("/hallucination-heatmap", summary="Hop-level hallucination heat map data")
async def hallucination_heatmap(
    limit: int = Query(default=500, le=2000),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    stmt = (
        select(
            HallucinationScore.hop_label,
            HallucinationScore.composite_risk_score,
            HallucinationScore.is_hallucinated,
            HallucinationScore.hallucination_type,
        )
        .order_by(desc(HallucinationScore.created_at))
        .limit(limit)
    )
    try:
        rows = (await db.execute(stmt)).all()
        return {
            "data": [
                {
                    "hop_label": r.hop_label,
                    "risk_score": r.composite_risk_score,
                    "is_hallucinated": r.is_hallucinated,
                    "type": r.hallucination_type,
                }
                for r in rows
            ]
        }
    except Exception as exc:
        return {"data": [], "error": str(exc)}
