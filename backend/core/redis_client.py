"""
HopTrace Backend Redis Layer
Async Redis client and cache utilities.
"""

from __future__ import annotations

import json
from typing import Any

import redis.asyncio as aioredis

from backend.core.config import settings
from backend.core.logging import get_logger

logger = get_logger(__name__)

_redis_client: aioredis.Redis | None = None


def get_redis() -> aioredis.Redis:
    """Return or create the async Redis client."""
    global _redis_client
    if _redis_client is None:
        _redis_client = aioredis.from_url(
            settings.REDIS_URL,
            encoding="utf-8",
            decode_responses=True,
            max_connections=50,
        )
    return _redis_client


async def check_redis_connection() -> bool:
    """Verify the Redis connection is alive."""
    try:
        client = get_redis()
        await client.ping()
        return True
    except Exception as exc:
        logger.error("redis_connection_failed", error=str(exc))
        return False


async def cache_set(
    key: str,
    value: Any,
    ttl: int = 3600,
    prefix: str = "hoptrace:",
) -> None:
    """Serialize and cache a value with optional TTL."""
    try:
        client = get_redis()
        full_key = f"{prefix}{key}"
        serialized = json.dumps(value, default=str)
        await client.setex(full_key, ttl, serialized)
    except Exception as exc:
        logger.warning("cache_set_disabled", error=str(exc))


async def cache_get(key: str, prefix: str = "hoptrace:") -> Any | None:
    """Retrieve and deserialize a cached value."""
    try:
        client = get_redis()
        full_key = f"{prefix}{key}"
        raw = await client.get(full_key)
        if raw is None:
            return None
        return json.loads(raw)
    except Exception as exc:
        logger.warning("cache_get_disabled", error=str(exc))
        return None


async def cache_delete(key: str, prefix: str = "hoptrace:") -> None:
    """Delete a cached key."""
    try:
        client = get_redis()
        await client.delete(f"{prefix}{key}")
    except Exception as exc:
        logger.warning("cache_delete_disabled", error=str(exc))


async def cache_clear_prefix(prefix: str) -> int:
    """Delete all keys matching a prefix pattern. Returns count deleted."""
    try:
        client = get_redis()
        keys = await client.keys(f"{prefix}*")
        if not keys:
            return 0
        return await client.delete(*keys)
    except Exception as exc:
        logger.warning("cache_clear_disabled", error=str(exc))
        return 0


async def close_redis() -> None:
    """Close the Redis connection on shutdown."""
    global _redis_client
    if _redis_client is not None:
        await _redis_client.aclose()
        _redis_client = None
        logger.info("redis_connection_closed")
