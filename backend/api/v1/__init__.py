"""
HopTrace API v1 Router
Includes all endpoint sub-routers.
"""

from __future__ import annotations

from fastapi import APIRouter

from backend.api.v1.queries import router as queries_router
from backend.api.v1.graphs import router as graphs_router
from backend.api.v1.hallucination import router as hallucination_router
from backend.api.v1.experiments import router as experiments_router
from backend.api.v1.datasets import router as datasets_router
from backend.api.v1.providers import router as providers_router
from backend.api.v1.analytics import router as analytics_router
from backend.api.v1.admin import router as admin_router
from backend.api.v1.websocket import router as ws_router

router = APIRouter()

router.include_router(queries_router, prefix="/queries", tags=["Queries"])
router.include_router(graphs_router, prefix="/graphs", tags=["Reasoning Graphs"])
router.include_router(hallucination_router, prefix="/hallucination", tags=["Hallucination"])
router.include_router(experiments_router, prefix="/experiments", tags=["Experiments"])
router.include_router(datasets_router, prefix="/datasets", tags=["Datasets"])
router.include_router(providers_router, prefix="/providers", tags=["Providers"])
router.include_router(analytics_router, prefix="/analytics", tags=["Analytics"])
router.include_router(admin_router, prefix="/admin", tags=["Admin"])
router.include_router(ws_router, prefix="/ws", tags=["WebSocket"])
