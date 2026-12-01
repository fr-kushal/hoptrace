"""
HopTrace Experiments API
Experiment management with Celery background execution.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc, func

from backend.core.database import get_db
from backend.core.logging import get_logger
from backend.models.models import Experiment, Evaluation

logger = get_logger(__name__)
router = APIRouter()


class CreateExperimentRequest(BaseModel):
    name: str = Field(..., min_length=3, max_length=255)
    description: str | None = None
    dataset_name: str = Field(..., description="hotpotqa|fever|musique|strategyqa|2wikimultihopqa")
    provider_name: str = "mock"
    num_samples: int = Field(default=50, ge=1, le=500)
    apply_correction: bool = True
    config: dict[str, Any] = Field(default_factory=dict)


@router.post("", summary="Create and start experiment")
async def create_experiment(
    request: CreateExperimentRequest,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """Create a new experiment and start execution in background."""
    experiment_id = str(uuid.uuid4())

    try:
        experiment = Experiment(
            id=uuid.UUID(experiment_id),
            name=request.name,
            description=request.description,
            dataset_name=request.dataset_name,
            status="running",
            num_samples=request.num_samples,
            config={
                "provider": request.provider_name,
                "apply_correction": request.apply_correction,
                **request.config,
            },
            started_at=datetime.now(timezone.utc),
        )
        db.add(experiment)
        await db.commit()

        background_tasks.add_task(
            _run_experiment_background,
            experiment_id=experiment_id,
            dataset_name=request.dataset_name,
            provider_name=request.provider_name,
            num_samples=request.num_samples,
            apply_correction=request.apply_correction,
        )

        return {
            "experiment_id": experiment_id,
            "status": "running",
            "message": f"Experiment '{request.name}' started with {request.num_samples} samples",
        }
    except Exception as exc:
        logger.error("create_experiment_error", error=str(exc))
        raise HTTPException(status_code=500, detail=str(exc))


@router.get("", summary="List experiments")
async def list_experiments(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    status: str | None = None,
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    stmt = select(Experiment).order_by(desc(Experiment.created_at))
    if status:
        stmt = stmt.where(Experiment.status == status)

    count_stmt = select(func.count()).select_from(stmt.subquery())
    total = (await db.execute(count_stmt)).scalar() or 0
    stmt = stmt.offset((page - 1) * page_size).limit(page_size)
    rows = (await db.execute(stmt)).scalars().all()

    return {
        "items": [
            {
                "experiment_id": str(r.id),
                "name": r.name,
                "description": r.description,
                "dataset_name": r.dataset_name,
                "status": r.status,
                "num_samples": r.num_samples,
                "completed_samples": r.completed_samples,
                "config": r.config,
                "results": r.results,
                "created_at": r.created_at.isoformat(),
                "started_at": r.started_at.isoformat() if r.started_at else None,
                "completed_at": r.completed_at.isoformat() if r.completed_at else None,
            }
            for r in rows
        ],
        "total": total,
        "page": page,
        "pages": -(-total // page_size),
    }


@router.get("/{experiment_id}", summary="Get experiment by ID")
async def get_experiment(
    experiment_id: str,
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    row = await db.get(Experiment, uuid.UUID(experiment_id))
    if not row:
        raise HTTPException(status_code=404, detail="Experiment not found")
    return {
        "experiment_id": str(row.id),
        "name": row.name,
        "description": row.description,
        "dataset_name": row.dataset_name,
        "status": row.status,
        "num_samples": row.num_samples,
        "completed_samples": row.completed_samples,
        "config": row.config,
        "results": row.results,
        "error_message": row.error_message,
        "created_at": row.created_at.isoformat(),
        "started_at": row.started_at.isoformat() if row.started_at else None,
        "completed_at": row.completed_at.isoformat() if row.completed_at else None,
    }


@router.get("/{experiment_id}/results", summary="Get experiment results and metrics")
async def get_experiment_results(
    experiment_id: str,
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    row = await db.get(Experiment, uuid.UUID(experiment_id))
    if not row:
        raise HTTPException(status_code=404, detail="Experiment not found")

    stmt = select(Evaluation).where(
        Evaluation.experiment_id == uuid.UUID(experiment_id)
    )
    eval_rows = (await db.execute(stmt)).scalars().all()

    return {
        "experiment_id": experiment_id,
        "status": row.status,
        "aggregate_metrics": row.results,
        "sample_count": len(eval_rows),
        "samples": [
            {
                "id": str(e.id),
                "question": e.question[:200],
                "predicted": e.predicted_answer,
                "ground_truth": e.ground_truth_answer,
                "exact_match": e.exact_match,
                "f1_score": e.f1_score,
                "avg_risk_score": e.avg_risk_score,
                "correction_rate": e.correction_rate,
                "latency_ms": e.latency_ms,
            }
            for e in eval_rows[:100]
        ],
    }


@router.delete("/{experiment_id}", summary="Delete experiment")
async def delete_experiment(
    experiment_id: str,
    db: AsyncSession = Depends(get_db),
) -> dict[str, str]:
    row = await db.get(Experiment, uuid.UUID(experiment_id))
    if not row:
        raise HTTPException(status_code=404, detail="Experiment not found")
    await db.delete(row)
    await db.commit()
    return {"message": "Experiment deleted"}


async def _run_experiment_background(
    experiment_id: str,
    dataset_name: str,
    provider_name: str,
    num_samples: int,
    apply_correction: bool,
) -> None:
    """Run experiment in background with database updates."""
    from backend.core.database import get_db_session
    from ai_engine.pipeline import PipelineConfig, ResearchPipeline
    from dataset_layer.base import get_dataset_loader
    from evaluation.metrics import EvaluationEngine, MetricsComputer

    logger.info("experiment_background_started", experiment_id=experiment_id)

    try:
        loader = get_dataset_loader(dataset_name)
        samples = loader.load_split("validation", max_samples=num_samples)

        config = PipelineConfig(
            provider_name=provider_name,
            apply_correction=apply_correction,
        )
        pipeline = ResearchPipeline(config=config)
        computer = MetricsComputer()
        engine = EvaluationEngine()

        sample_metrics_list = []
        completed = 0

        import time
        start_time = time.monotonic()

        for sample in samples[:num_samples]:
            try:
                result = await pipeline.run(question=sample.question)
                metrics = computer.compute_sample_metrics(
                    pipeline_result=result,
                    ground_truth=sample.answer,
                    sample_id=sample.id,
                )
                sample_metrics_list.append(metrics)
                completed += 1

                # Update progress every 5 samples
                if completed % 5 == 0:
                    async with get_db_session() as session:
                        exp = await session.get(Experiment, uuid.UUID(experiment_id))
                        if exp:
                            exp.completed_samples = completed
                            await session.commit()

            except Exception as exc:
                logger.error(
                    "experiment_sample_error",
                    experiment_id=experiment_id,
                    sample_id=sample.id,
                    error=str(exc),
                )

        total_time = time.monotonic() - start_time
        report = engine.aggregate(
            experiment_id=experiment_id,
            provider=provider_name,
            dataset_name=dataset_name,
            sample_metrics_list=sample_metrics_list,
            total_time_seconds=total_time,
        )

        async with get_db_session() as session:
            exp = await session.get(Experiment, uuid.UUID(experiment_id))
            if exp:
                exp.status = "completed"
                exp.completed_samples = completed
                exp.results = report.to_dict()
                exp.completed_at = datetime.now(timezone.utc)
                await session.commit()

        logger.info(
            "experiment_completed",
            experiment_id=experiment_id,
            completed=completed,
            accuracy=report.accuracy,
        )

    except Exception as exc:
        logger.error("experiment_background_error", experiment_id=experiment_id, error=str(exc))
        try:
            from backend.core.database import get_db_session
            async with get_db_session() as session:
                exp = await session.get(Experiment, uuid.UUID(experiment_id))
                if exp:
                    exp.status = "failed"
                    exp.error_message = str(exc)
                    await session.commit()
        except Exception:
            pass
