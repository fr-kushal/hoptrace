"""
HopTrace Queries API
Executes multi-hop reasoning research pipeline.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, AsyncGenerator

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc, func
import orjson

from backend.core.database import get_db
from backend.core.logging import get_logger
from backend.core.redis_client import cache_get, cache_set
from backend.models.models import Query as QueryModel, ReasoningGraph as GraphModel
from ai_engine.pipeline import PipelineConfig, PipelineResult, ResearchPipeline

logger = get_logger(__name__)
router = APIRouter()


# ── Request / Response Schemas ────────────────────────────────────────────────
class QueryRequest(BaseModel):
    question: str = Field(..., min_length=5, max_length=2000)
    provider: str | None = Field(default=None, description="LLM provider override")
    apply_correction: bool = True
    enable_propagation: bool = True
    context: str = ""
    metadata: dict[str, Any] = Field(default_factory=dict)


class QueryResponse(BaseModel):
    query_id: str
    status: str
    question: str
    provider: str
    model: str
    final_answer: str
    corrected_answer: str
    total_hops: int
    hallucination_count: int
    overall_risk_score: float
    correction_applied: bool
    latency_ms: float
    stage_timings: dict[str, float]
    reasoning_graph: dict[str, Any] | None
    risk_report: dict[str, Any] | None
    propagation_report: dict[str, Any] | None
    correction_result: dict[str, Any] | None
    created_at: str


class QueryListItem(BaseModel):
    query_id: str
    question: str
    status: str
    provider: str | None
    total_hops: int
    overall_risk_score: float
    correction_applied: bool
    latency_ms: float | None
    created_at: str


class PaginatedQueryList(BaseModel):
    items: list[QueryListItem]
    total: int
    page: int
    page_size: int
    pages: int


# ── Endpoints ─────────────────────────────────────────────────────────────────
@router.post(
    "",
    response_model=QueryResponse,
    summary="Execute research pipeline",
    description="Run all 9 pipeline stages for a question and return complete analysis.",
)
async def execute_query(
    request: QueryRequest,
    db: AsyncSession = Depends(get_db),
    background_tasks: BackgroundTasks = BackgroundTasks(),
) -> QueryResponse:
    """Execute the full 9-stage research pipeline."""
    query_id = str(uuid.uuid4())

    # Check cache
    cache_key = f"query:{request.provider or 'default'}:{hash(request.question)}"
    cached = await cache_get(cache_key)
    if cached and isinstance(cached, dict) and cached.get("total_hops", 0) > 0 and cached.get("final_answer"):
        logger.info("query_cache_hit", query_id=query_id)
        try:
            return QueryResponse(**cached)
        except Exception:
            pass

    config = PipelineConfig(
        provider_name=request.provider,
        apply_correction=request.apply_correction,
        enable_propagation=request.enable_propagation,
        context=request.context,
        metadata=request.metadata,
    )

    pipeline = ResearchPipeline(config=config)
    result: PipelineResult = await pipeline.run(
        question=request.question,
        query_id=query_id,
    )

    # Persist to database
    background_tasks.add_task(
        _persist_result_to_db, result=result, db_session_factory=None
    )

    response_data = _result_to_response(result)

    # Cache valid completed results only
    if result.status == "completed" and result.total_hops > 0 and result.final_answer:
        await cache_set(cache_key, response_data.dict(), ttl=1800)

    return response_data


@router.post(
    "/stream",
    summary="Stream research pipeline",
    description="Execute pipeline and stream stage-by-stage updates via SSE.",
)
async def stream_query(request: QueryRequest) -> StreamingResponse:
    """Stream pipeline execution with Server-Sent Events."""
    query_id = str(uuid.uuid4())
    config = PipelineConfig(
        provider_name=request.provider,
        apply_correction=request.apply_correction,
        enable_propagation=request.enable_propagation,
        context=request.context,
    )
    pipeline = ResearchPipeline(config=config)

    async def event_generator() -> AsyncGenerator[str, None]:
        async for event in pipeline.stream_run(
            question=request.question, query_id=query_id
        ):
            data = orjson.dumps(event).decode()
            yield f"data: {data}\n\n"
        yield "data: [DONE]\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


@router.get(
    "",
    response_model=PaginatedQueryList,
    summary="List queries",
)
async def list_queries(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    status: str | None = Query(default=None),
    dataset: str | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
) -> PaginatedQueryList:
    """List all queries with pagination and filtering."""
    try:
        stmt = select(QueryModel).order_by(desc(QueryModel.created_at))
        if status:
            stmt = stmt.where(QueryModel.status == status)
        if dataset:
            stmt = stmt.where(QueryModel.dataset_name == dataset)

        count_stmt = select(func.count()).select_from(stmt.subquery())
        total = (await db.execute(count_stmt)).scalar() or 0

        stmt = stmt.offset((page - 1) * page_size).limit(page_size)
        rows = (await db.execute(stmt)).scalars().all()

        items = [
            QueryListItem(
                query_id=str(row.id),
                question=row.question[:200],
                status=row.status,
                provider=str(row.provider_id) if row.provider_id else None,
                total_hops=row.total_hops,
                overall_risk_score=row.overall_risk_score,
                correction_applied=row.correction_applied,
                latency_ms=row.latency_ms,
                created_at=row.created_at.isoformat(),
            )
            for row in rows
        ]

        return PaginatedQueryList(
            items=items,
            total=total,
            page=page,
            page_size=page_size,
            pages=-(-total // page_size),  # Ceiling division
        )
    except Exception as exc:
        logger.error("list_queries_error", error=str(exc))
        # Return empty on DB error
        return PaginatedQueryList(items=[], total=0, page=page, page_size=page_size, pages=0)


@router.get(
    "/{query_id}",
    response_model=QueryResponse,
    summary="Get query by ID",
)
async def get_query(
    query_id: str,
    db: AsyncSession = Depends(get_db),
) -> QueryResponse:
    """Get a specific query and its complete pipeline results."""
    cached = await cache_get(f"query_result:{query_id}")
    if cached:
        return QueryResponse(**cached)

    try:
        row = await db.get(QueryModel, uuid.UUID(query_id))
        if not row:
            raise HTTPException(status_code=404, detail=f"Query {query_id} not found")
        # Return stored data from DB
        return QueryResponse(
            query_id=str(row.id),
            status=row.status,
            question=row.question,
            provider="",
            model="",
            final_answer=row.final_answer or "",
            corrected_answer=row.corrected_answer or "",
            total_hops=row.total_hops,
            hallucination_count=row.hallucination_count,
            overall_risk_score=row.overall_risk_score,
            correction_applied=row.correction_applied,
            latency_ms=row.latency_ms or 0.0,
            stage_timings={},
            reasoning_graph=None,
            risk_report=None,
            propagation_report=None,
            correction_result=None,
            created_at=row.created_at.isoformat(),
        )
    except HTTPException:
        raise
    except Exception as exc:
        logger.error("get_query_error", query_id=query_id, error=str(exc))
        raise HTTPException(status_code=500, detail=str(exc))


@router.delete("/{query_id}", summary="Delete query")
async def delete_query(
    query_id: str,
    db: AsyncSession = Depends(get_db),
) -> dict[str, str]:
    """Delete a query and all associated data."""
    try:
        row = await db.get(QueryModel, uuid.UUID(query_id))
        if not row:
            raise HTTPException(status_code=404, detail="Query not found")
        await db.delete(row)
        await db.commit()
        return {"message": f"Query {query_id} deleted"}
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


# ── Helper Functions ──────────────────────────────────────────────────────────
def _result_to_response(result: PipelineResult) -> QueryResponse:
    return QueryResponse(
        query_id=result.query_id,
        status=result.status,
        question=result.question,
        provider=result.provider,
        model=result.model,
        final_answer=result.final_answer,
        corrected_answer=result.corrected_answer,
        total_hops=result.total_hops,
        hallucination_count=result.hallucination_count,
        overall_risk_score=result.overall_risk_score,
        correction_applied=result.correction_applied,
        latency_ms=result.latency_ms,
        stage_timings=result.stage_timings,
        reasoning_graph=result.reasoning_graph.to_dict() if result.reasoning_graph else None,
        risk_report=result.risk_report.to_dict() if result.risk_report else None,
        propagation_report=result.propagation_report.to_dict() if result.propagation_report else None,
        correction_result=result.correction_result.to_dict() if result.correction_result else None,
        created_at=result.created_at.isoformat(),
    )


async def _persist_result_to_db(
    result: PipelineResult, db_session_factory: Any
) -> None:
    """Persist pipeline result to database in background."""
    try:
        from backend.core.database import get_db_session
        from backend.models.models import (
            Query as QueryModel,
            ReasoningGraph as GraphModel,
            HallucinationScore,
            Propagation,
            Correction,
        )

        async with get_db_session() as session:
            query = QueryModel(
                id=uuid.UUID(result.query_id),
                question=result.question,
                status=result.status,
                final_answer=result.final_answer,
                corrected_answer=result.corrected_answer,
                total_hops=result.total_hops,
                hallucination_count=result.hallucination_count,
                overall_risk_score=result.overall_risk_score,
                correction_applied=result.correction_applied,
                latency_ms=result.latency_ms,
                token_count_input=result.llm_response.token_count_input if result.llm_response else 0,
                token_count_output=result.llm_response.token_count_output if result.llm_response else 0,
                cost_usd=result.llm_response.cost_usd if result.llm_response else 0.0,
                completed_at=datetime.now(timezone.utc),
                query_metadata=result.pipeline_metadata,
            )
            session.add(query)
            await session.flush()

            # Persist reasoning graph summary
            if result.reasoning_graph:
                rdg = result.reasoning_graph
                graph = GraphModel(
                    query_id=uuid.UUID(result.query_id),
                    node_count=rdg.node_count,
                    edge_count=rdg.edge_count,
                    max_depth=rdg.max_depth,
                    graph_data=rdg.to_dict(),
                    is_dag=rdg.is_dag,
                    density=rdg.density,
                    avg_confidence=rdg.avg_confidence,
                    avg_risk_score=rdg.avg_risk_score,
                )
                session.add(graph)

    except Exception as exc:
        logger.error("persist_result_error", query_id=result.query_id, error=str(exc))
