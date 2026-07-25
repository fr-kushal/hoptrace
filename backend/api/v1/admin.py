"""HopTrace Admin API"""
from __future__ import annotations
from typing import Any
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, text
from backend.core.database import get_db, check_database_connection
from backend.core.redis_client import check_redis_connection, get_redis
from backend.core.config import settings
from backend.core.logging import get_logger
from backend.models.models import User, Query as QueryModel, Experiment, Log, AuditLog
import platform
try:
    import psutil
except ImportError:
    psutil = None

logger = get_logger(__name__)
router = APIRouter()


@router.get("/system", summary="System health and resource usage")
async def system_status() -> dict[str, Any]:
    cpu_percent = psutil.cpu_percent(interval=0.1) if psutil else 0.0
    mem_total = psutil.virtual_memory().total if psutil else 0
    mem_used = psutil.virtual_memory().used if psutil else 0
    cpu_count = psutil.cpu_count() if psutil else 1
    disk_total = psutil.disk_usage("/").total if psutil else 0
    disk_used = psutil.disk_usage("/").used if psutil else 0
    db_ok = await check_database_connection()
    redis_ok = await check_redis_connection()

    return {
        "cpu": {"percent": cpu_percent, "count": cpu_count},
        "memory": {
            "total_gb": round(mem_total / 1e9, 2),
            "used_gb": round(mem_used / 1e9, 2),
            "percent": mem.percent,
        },
        "disk": {
            "total_gb": round(disk.total / 1e9, 2),
            "used_gb": round(disk.used / 1e9, 2),
            "percent": round(disk.percent, 1),
        },
        "services": {
            "database": "up" if db_ok else "down",
            "redis": "up" if redis_ok else "down",
            "provider": settings.LLM_PROVIDER,
        },
        "platform": platform.platform(),
        "python": platform.python_version(),
        "app_version": settings.APP_VERSION,
        "environment": settings.APP_ENV,
    }


@router.get("/stats", summary="Database statistics")
async def database_stats(db: AsyncSession = Depends(get_db)) -> dict[str, Any]:
    try:
        total_users = (await db.execute(select(func.count(User.id)))).scalar() or 0
        total_queries = (await db.execute(select(func.count(QueryModel.id)))).scalar() or 0
        total_experiments = (await db.execute(select(func.count(Experiment.id)))).scalar() or 0
        running_experiments = (
            await db.execute(
                select(func.count(Experiment.id)).where(Experiment.status == "running")
            )
        ).scalar() or 0
        return {
            "users": total_users,
            "queries": total_queries,
            "experiments": total_experiments,
            "running_experiments": running_experiments,
        }
    except Exception as exc:
        return {"error": str(exc)}


@router.get("/logs", summary="Recent application logs")
async def get_logs(
    limit: int = 100,
    level: str | None = None,
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    try:
        stmt = select(Log).order_by(Log.created_at.desc()).limit(limit)
        if level:
            stmt = stmt.where(Log.level == level.upper())
        rows = (await db.execute(stmt)).scalars().all()
        return {
            "logs": [
                {
                    "id": str(r.id),
                    "level": r.level,
                    "logger": r.logger_name,
                    "message": r.message,
                    "extra": r.extra,
                    "created_at": r.created_at.isoformat(),
                }
                for r in rows
            ]
        }
    except Exception as exc:
        return {"logs": [], "error": str(exc)}


@router.get("/audit-logs", summary="Audit log entries")
async def get_audit_logs(
    limit: int = 50,
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    try:
        stmt = select(AuditLog).order_by(AuditLog.created_at.desc()).limit(limit)
        rows = (await db.execute(stmt)).scalars().all()
        return {
            "audit_logs": [
                {
                    "id": str(r.id),
                    "action": r.action,
                    "resource_type": r.resource_type,
                    "resource_id": r.resource_id,
                    "ip_address": r.ip_address,
                    "created_at": r.created_at.isoformat(),
                }
                for r in rows
            ]
        }
    except Exception as exc:
        return {"audit_logs": [], "error": str(exc)}


@router.get("/redis-info", summary="Redis server information")
async def redis_info() -> dict[str, Any]:
    try:
        client = get_redis()
        info = await client.info()
        return {
            "version": info.get("redis_version", "unknown"),
            "connected_clients": info.get("connected_clients", 0),
            "used_memory_human": info.get("used_memory_human", "unknown"),
            "uptime_in_seconds": info.get("uptime_in_seconds", 0),
        }
    except Exception as exc:
        return {"error": str(exc)}
