"""HopTrace Providers API"""
from __future__ import annotations
from typing import Any
from fastapi import APIRouter, HTTPException
from backend.core.logging import get_logger
from backend.providers.factory import get_all_provider_types, get_provider_status

logger = get_logger(__name__)
router = APIRouter()


@router.get("", summary="List all LLM providers")
async def list_providers() -> list[dict[str, Any]]:
    status = await get_provider_status()
    return [
        {"name": name, **info}
        for name, info in status.items()
    ]


@router.get("/{provider_name}/health", summary="Check provider health")
async def check_provider_health(provider_name: str) -> dict[str, Any]:
    try:
        from backend.providers.factory import get_provider
        provider = get_provider(provider_name)
        healthy = await provider.health_check()
        return {
            "provider": provider_name,
            "model": provider.model_name,
            "healthy": healthy,
            "capabilities": provider.capabilities.dict(),
        }
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.get("/{provider_name}/test", summary="Test provider with sample query")
async def test_provider(provider_name: str) -> dict[str, Any]:
    try:
        from backend.providers.factory import get_provider
        provider = get_provider(provider_name)
        response = await provider.generate(
            question="Who is Albert Einstein and what is he known for?",
            context="Testing provider connectivity.",
        )
        return {
            "provider": provider_name,
            "model": response.model,
            "hop_count": len(response.reasoning_hops),
            "confidence": response.confidence,
            "latency_ms": response.latency_ms,
            "status": "success",
        }
    except Exception as exc:
        return {"provider": provider_name, "status": "error", "error": str(exc)}
