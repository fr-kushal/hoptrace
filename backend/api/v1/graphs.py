"""
HopTrace Graphs API
Reasoning Dependency Graph operations.
"""

from __future__ import annotations

import uuid
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc

from backend.core.database import get_db
from backend.core.logging import get_logger
from backend.core.redis_client import cache_get, cache_set
from backend.models.models import ReasoningGraph as GraphModel

logger = get_logger(__name__)
router = APIRouter()


@router.get("/{query_id}", summary="Get reasoning graph for a query")
async def get_graph(
    query_id: str,
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """Get the reasoning dependency graph for a specific query."""
    cache_key = f"graph:{query_id}"
    cached = await cache_get(cache_key)
    if cached:
        return cached

    try:
        stmt = select(GraphModel).where(
            GraphModel.query_id == uuid.UUID(query_id)
        )
        row = (await db.execute(stmt)).scalar_one_or_none()

        if not row:
            raise HTTPException(status_code=404, detail=f"Graph for query {query_id} not found")

        data = {
            "query_id": str(row.query_id),
            "node_count": row.node_count,
            "edge_count": row.edge_count,
            "max_depth": row.max_depth,
            "is_dag": row.is_dag,
            "density": row.density,
            "avg_confidence": row.avg_confidence,
            "avg_risk_score": row.avg_risk_score,
            "graph_data": row.graph_data,
            "layout_data": row.layout_data,
            "created_at": row.created_at.isoformat(),
        }

        await cache_set(cache_key, data, ttl=3600)
        return data
    except HTTPException:
        raise
    except Exception as exc:
        logger.error("get_graph_error", query_id=query_id, error=str(exc))
        raise HTTPException(status_code=500, detail=str(exc))


@router.get("/{query_id}/graphml", summary="Export graph as GraphML")
async def export_graphml(
    query_id: str,
    db: AsyncSession = Depends(get_db),
) -> Response:
    """Export reasoning graph as GraphML format."""
    try:
        stmt = select(GraphModel).where(
            GraphModel.query_id == uuid.UUID(query_id)
        )
        row = (await db.execute(stmt)).scalar_one_or_none()

        if not row or not row.graph_data:
            raise HTTPException(status_code=404, detail="Graph not found")

        # Rebuild NetworkX graph and export
        import networkx as nx
        import io

        G = nx.DiGraph()
        graph_data = row.graph_data

        for node in graph_data.get("nodes", []):
            G.add_node(node["id"], **{k: str(v) for k, v in node.items()})

        for edge in graph_data.get("edges", []):
            G.add_edge(
                edge["source"],
                edge["target"],
                weight=str(edge.get("dependency_strength", 1.0)),
            )

        buf = io.StringIO()
        nx.write_graphml(G, buf)
        graphml_content = buf.getvalue()

        return Response(
            content=graphml_content,
            media_type="application/xml",
            headers={
                "Content-Disposition": f'attachment; filename="graph_{query_id}.graphml"'
            },
        )
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@router.get("/{query_id}/adjacency", summary="Get adjacency matrix")
async def get_adjacency_matrix(
    query_id: str,
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """Return the weighted adjacency matrix of the reasoning graph."""
    try:
        stmt = select(GraphModel).where(
            GraphModel.query_id == uuid.UUID(query_id)
        )
        row = (await db.execute(stmt)).scalar_one_or_none()

        if not row or not row.graph_data:
            raise HTTPException(status_code=404, detail="Graph not found")

        graph_data = row.graph_data
        nodes = graph_data.get("nodes", [])
        edges = graph_data.get("edges", [])

        node_ids = [n["id"] for n in nodes]
        idx_map = {nid: i for i, nid in enumerate(node_ids)}
        n = len(node_ids)
        matrix = [[0.0] * n for _ in range(n)]

        for edge in edges:
            src = edge.get("source", "")
            tgt = edge.get("target", "")
            if src in idx_map and tgt in idx_map:
                i, j = idx_map[src], idx_map[tgt]
                matrix[i][j] = edge.get("dependency_strength", 1.0)

        return {
            "query_id": query_id,
            "node_ids": node_ids,
            "matrix": matrix,
            "dimensions": n,
        }
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@router.get("", summary="List all reasoning graphs")
async def list_graphs(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """List all reasoning graphs with pagination."""
    try:
        stmt = (
            select(GraphModel)
            .order_by(desc(GraphModel.created_at))
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        rows = (await db.execute(stmt)).scalars().all()

        items = [
            {
                "query_id": str(row.query_id),
                "node_count": row.node_count,
                "edge_count": row.edge_count,
                "max_depth": row.max_depth,
                "is_dag": row.is_dag,
                "avg_confidence": row.avg_confidence,
                "avg_risk_score": row.avg_risk_score,
                "created_at": row.created_at.isoformat(),
            }
            for row in rows
        ]

        return {"items": items, "page": page, "page_size": page_size}
    except Exception as exc:
        logger.error("list_graphs_error", error=str(exc))
        return {"items": [], "page": page, "page_size": page_size}
