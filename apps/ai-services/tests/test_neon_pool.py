from __future__ import annotations

import asyncio
import pytest

from app.db.neon import build_asyncpg_pool_kwargs, create_resilient_pool, is_pooled_neon_url


def test_is_pooled_neon_url_detects_pooler_host_and_pgbouncer_param() -> None:
    assert is_pooled_neon_url("postgresql://u:p@ep-aged-sky-123-pooler.us-east-2.aws.neon.tech/ai_rxos?sslmode=require")
    assert is_pooled_neon_url("postgresql://u:p@db.example.com:5432/ai_rxos?pgbouncer=true")
    assert not is_pooled_neon_url("postgresql://u:p@ep-aged-sky-123.us-east-2.aws.neon.tech/ai_rxos?sslmode=require")
    assert not is_pooled_neon_url("postgresql://ai_rxos:pw@postgres:5432/ai_rxos")


def test_build_asyncpg_pool_kwargs_for_neon_pooled_production() -> None:
    kwargs = build_asyncpg_pool_kwargs(
        "postgresql://user:pass@ep-cool-moon-123-pooler.us-east-1.aws.neon.tech/ai_rxos?sslmode=require",
        environment="production",
    )
    assert kwargs["min_size"] == 0
    assert kwargs["max_size"] == 5
    assert kwargs["statement_cache_size"] == 0
    assert kwargs["ssl"] == "require"
    assert kwargs["timeout"] == 15.0
    assert kwargs["command_timeout"] == 30.0


def test_build_asyncpg_pool_kwargs_local_dev_omits_ssl() -> None:
    kwargs = build_asyncpg_pool_kwargs(
        "postgresql://ai_rxos:pw@postgres:5432/ai_rxos",
        environment="development",
    )
    assert "ssl" not in kwargs
    assert "statement_cache_size" not in kwargs
    assert kwargs["max_size"] == 5


def test_create_resilient_pool_retries_on_scale_to_zero_wakeup(monkeypatch) -> None:
    attempts = 0
    sentinel_pool = object()

    async def fake_create_pool(dsn: str, **kwargs):
        nonlocal attempts
        attempts += 1
        if attempts < 3:
            raise OSError("neon wake-up timeout")
        return sentinel_pool

    monkeypatch.setattr("app.db.neon.asyncpg.create_pool", fake_create_pool)
    pool = asyncio.run(
        create_resilient_pool(
            "postgresql://u:p@ep-test-pooler.us-east-1.aws.neon.tech/db?sslmode=require",
            environment="production",
            max_attempts=3,
            retry_delay_seconds=0.01,
        )
    )
    assert pool is sentinel_pool
    assert attempts == 3
