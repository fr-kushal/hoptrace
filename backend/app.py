"""
HopTrace FastAPI Application
Main application factory and server entry point with all routers, middleware, and lifecycle hooks.
"""

from __future__ import annotations

import time
from contextlib import asynccontextmanager
from typing import Any, AsyncGenerator

import structlog
from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse

from backend.core.config import settings
from backend.core.database import check_database_connection, dispose_engine
from backend.core.logging import configure_logging, get_logger
from backend.core.redis_client import check_redis_connection, close_redis

logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Application lifespan: startup and shutdown hooks."""
    # ── Startup ───────────────────────────────────────────────────────────────
    configure_logging()
    logger.info("hoptrace_starting", version=settings.APP_VERSION, env=settings.APP_ENV)

    # Check database
    db_ok = await check_database_connection()
    if not db_ok:
        logger.warning("database_unavailable_continuing_without_db")

    # Check Redis
    redis_ok = await check_redis_connection()
    if not redis_ok:
        logger.warning("redis_unavailable_continuing_without_cache")

    # Initialize database schema
    if db_ok:
        await _initialize_database()

    logger.info(
        "hoptrace_ready",
        db=db_ok,
        redis=redis_ok,
        provider=settings.LLM_PROVIDER,
    )

    yield

    # ── Shutdown ──────────────────────────────────────────────────────────────
    await close_redis()
    await dispose_engine()
    logger.info("hoptrace_shutdown_complete")


async def _initialize_database() -> None:
    """Run any required database initialization."""
    try:
        from backend.core.database import get_db_session
        from backend.models.models import Provider
        from sqlalchemy import select

        async with get_db_session() as session:
            # Seed default providers if not present
            result = await session.execute(select(Provider))
            existing = result.scalars().all()
            if not existing:
                default_providers = [
                    Provider(
                        name="mock", display_name="Mock Provider",
                        provider_type="mock", model_name="mock-v1-deterministic",
                        is_available=True, cost_per_1k_input=0.0, cost_per_1k_output=0.0,
                        capabilities={"streaming": True, "embeddings": True},
                    ),
                    Provider(
                        name="openai", display_name="OpenAI GPT-4o",
                        provider_type="openai", model_name="gpt-4o",
                        is_available=bool(settings.OPENAI_API_KEY),
                        cost_per_1k_input=0.0025, cost_per_1k_output=0.01,
                    ),
                    Provider(
                        name="claude", display_name="Anthropic Claude",
                        provider_type="claude", model_name="claude-3-5-sonnet-20241022",
                        is_available=bool(settings.ANTHROPIC_API_KEY),
                        cost_per_1k_input=0.003, cost_per_1k_output=0.015,
                    ),
                    Provider(
                        name="gemini", display_name="Google Gemini",
                        provider_type="gemini", model_name="gemini-1.5-pro",
                        is_available=bool(settings.GOOGLE_API_KEY),
                        cost_per_1k_input=0.00125, cost_per_1k_output=0.005,
                    ),
                    Provider(
                        name="ollama", display_name="Ollama (Local)",
                        provider_type="ollama", model_name="llama3.2",
                        is_available=True, cost_per_1k_input=0.0, cost_per_1k_output=0.0,
                    ),
                ]
                for p in default_providers:
                    session.add(p)
                await session.commit()
                logger.info("default_providers_seeded")

    except Exception as exc:
        logger.warning("database_init_error", error=str(exc))


# ── FastAPI Application ───────────────────────────────────────────────────────
def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    app = FastAPI(
        title="HopTrace API",
        description=(
            "Research platform for multi-hop reasoning analysis, hallucination detection, "
            "propagation analysis, and selective self-correction."
        ),
        version=settings.APP_VERSION,
        docs_url="/api/docs",
        redoc_url="/api/redoc",
        openapi_url="/api/openapi.json",
        lifespan=lifespan,
    )

    # ── Middleware ─────────────────────────────────────────────────────────────
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.add_middleware(GZipMiddleware, minimum_size=1000)

    # Request timing middleware
    @app.middleware("http")
    async def add_timing_header(request: Request, call_next: Any) -> Response:
        start = time.monotonic()
        response = await call_next(request)
        duration = (time.monotonic() - start) * 1000
        response.headers["X-Process-Time-Ms"] = str(round(duration, 2))
        response.headers["X-Request-ID"] = request.headers.get("X-Request-ID", "")
        return response

    # ── Register Routers ──────────────────────────────────────────────────────
    from backend.api.v1 import router as v1_router
    app.include_router(v1_router, prefix="/api/v1")

    # ── Health endpoints ──────────────────────────────────────────────────────
    @app.get("/health", tags=["health"])
    async def health_check() -> dict[str, Any]:
        db_ok = await check_database_connection()
        redis_ok = await check_redis_connection()
        return {
            "status": "healthy" if db_ok else "degraded",
            "version": settings.APP_VERSION,
            "provider": settings.LLM_PROVIDER,
            "database": "connected" if db_ok else "disconnected",
            "redis": "connected" if redis_ok else "disconnected",
            "environment": settings.APP_ENV,
        }

    @app.get("/", tags=["root"])
    async def root() -> dict[str, str]:
        return {
            "name": settings.APP_NAME,
            "version": settings.APP_VERSION,
            "docs": "/api/docs",
        }

    # ── Exception Handlers ────────────────────────────────────────────────────
    @app.exception_handler(ValueError)
    async def value_error_handler(request: Request, exc: ValueError) -> JSONResponse:
        logger.warning("validation_error", path=request.url.path, error=str(exc))
        return JSONResponse(status_code=422, content={"detail": str(exc)})

    @app.exception_handler(Exception)
    async def generic_error_handler(request: Request, exc: Exception) -> JSONResponse:
        logger.error("unhandled_exception", path=request.url.path, error=str(exc), exc_info=True)
        return JSONResponse(
            status_code=500,
            content={"detail": "Internal server error", "type": type(exc).__name__},
        )

    return app


app = create_app()
