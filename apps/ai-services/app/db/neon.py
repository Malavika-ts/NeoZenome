from __future__ import annotations

import asyncio
import logging
from typing import Any
from urllib.parse import parse_qs, urlparse

import asyncpg

logger = logging.getLogger(__name__)


def is_pooled_neon_url(database_url: str) -> bool:
    parsed = urlparse(database_url)
    host = (parsed.hostname or "").lower()
    query = parse_qs(parsed.query)
    if "-pooler" in host:
        return True
    if any(val.lower() == "true" for val in query.get("pgbouncer", [])):
        return True
    return False


def build_asyncpg_pool_kwargs(
    database_url: str,
    *,
    environment: str = "development",
) -> dict[str, Any]:
    parsed = urlparse(database_url)
    host = (parsed.hostname or "").lower()
    query = parse_qs(parsed.query)
    sslmode = (query.get("sslmode", [""])[0] or "").lower()
    is_local = host in {"", "localhost", "127.0.0.1", "postgres"}
    is_prod = environment.lower() in {"production", "prod"}

    kwargs: dict[str, Any] = {
        "min_size": 0,
        "max_size": 5,
        "timeout": 15.0,
        "command_timeout": 30.0,
    }
    if is_pooled_neon_url(database_url):
        # PgBouncer transaction pooling (Neon -pooler) does not support
        # asyncpg's default prepared statement cache across connections.
        kwargs["statement_cache_size"] = 0

    if sslmode == "require" or (is_prod and not is_local and sslmode != "disable"):
        kwargs["ssl"] = "require"

    return kwargs


async def create_resilient_pool(
    database_url: str,
    *,
    environment: str = "development",
    max_attempts: int = 3,
    retry_delay_seconds: float = 2.0,
) -> asyncpg.Pool:
    kwargs = build_asyncpg_pool_kwargs(database_url, environment=environment)
    last_exc: Exception | None = None
    for attempt in range(1, max_attempts + 1):
        try:
            return await asyncpg.create_pool(database_url, **kwargs)
        except (asyncpg.CannotConnectNowError, TimeoutError, OSError) as exc:
            last_exc = exc
            if attempt >= max_attempts:
                break
            logger.warning(
                "Postgres pool initialization waiting on database wake-up (attempt %d/%d): %s",
                attempt,
                max_attempts,
                type(exc).__name__,
            )
            await asyncio.sleep(retry_delay_seconds * attempt)
    assert last_exc is not None
    raise last_exc
