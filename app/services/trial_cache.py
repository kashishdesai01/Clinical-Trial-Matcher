from __future__ import annotations

import asyncio
import hashlib
import json
import os
import time
from typing import Any

try:
    import redis.asyncio as redis_async

    REDIS_AVAILABLE = True
except ImportError:  # pragma: no cover - dependency may be intentionally absent
    redis_async = None
    REDIS_AVAILABLE = False


_CACHE_TTL_SECONDS = int(os.getenv("TRIAL_CACHE_TTL_SECONDS", "86400"))

_MEMORY_CACHE: dict[str, tuple[float, str]] = {}
_MEMORY_LOCK = asyncio.Lock()
_REDIS_CLIENT = None


def _redis_url() -> str | None:
    raw = os.getenv("REDIS_URL")
    if not raw or not raw.strip():
        return None
    return raw.strip()


async def _redis_client():
    global _REDIS_CLIENT
    if _REDIS_CLIENT is not None:
        return _REDIS_CLIENT

    if not REDIS_AVAILABLE:
        return None

    url = _redis_url()
    if not url:
        return None

    try:
        _REDIS_CLIENT = redis_async.from_url(url, encoding="utf-8", decode_responses=True)
        await _REDIS_CLIENT.ping()
        return _REDIS_CLIENT
    except Exception:
        _REDIS_CLIENT = None
        return None


def build_cache_key(prefix: str, payload: dict[str, Any]) -> str:
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    return f"{prefix}:{digest}"


async def get_json(key: str) -> Any | None:
    client = await _redis_client()
    if client is not None:
        try:
            raw = await client.get(key)
            if raw is None:
                return None
            return json.loads(raw)
        except Exception:
            pass

    now = time.monotonic()
    async with _MEMORY_LOCK:
        item = _MEMORY_CACHE.get(key)
        if item is None:
            return None
        expires_at, raw = item
        if expires_at <= now:
            del _MEMORY_CACHE[key]
            return None
        return json.loads(raw)


async def set_json(key: str, value: Any, ttl_seconds: int | None = None) -> None:
    ttl = _CACHE_TTL_SECONDS if ttl_seconds is None else max(1, int(ttl_seconds))
    serialized = json.dumps(value, separators=(",", ":"))

    client = await _redis_client()
    if client is not None:
        try:
            await client.set(key, serialized, ex=ttl)
            return
        except Exception:
            pass

    expires_at = time.monotonic() + ttl
    async with _MEMORY_LOCK:
        _MEMORY_CACHE[key] = (expires_at, serialized)


def reset_cache_state_for_tests() -> None:
    global _REDIS_CLIENT
    _REDIS_CLIENT = None
    _MEMORY_CACHE.clear()
