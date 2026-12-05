from __future__ import annotations

import json
import logging
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import Any, AsyncIterator
from uuid import UUID, uuid4

import asyncpg

from app.core.config import get_settings

logger = logging.getLogger(__name__)


class DuplicateWatchError(Exception):
    """Raised when an asset is already on the user's watchlist."""


class DuplicateOpportunityError(Exception):
    """Raised when an opportunity for this asset already exists in the organization."""


def _normalize_opportunity(row: Any) -> dict[str, Any] | None:
    if row is None:
        return None
    data = dict(row)
    raw_meta = data.get("metadata")
    if isinstance(raw_meta, str):
        try:
            data["metadata"] = json.loads(raw_meta)
        except Exception:
            data["metadata"] = {}
    elif raw_meta is None:
        data["metadata"] = {}
    return data


class WatchOpportunityStore:
    """PostgreSQL-backed store for asset watchlists and user-created opportunities."""

    def __init__(self) -> None:
        self.pool: asyncpg.Pool | None = None
        self._initialized = False

    async def _ensure_initialized(self) -> None:
        if self._initialized:
            return
        settings = get_settings()
        db_url = settings.kg_canonical_database_url or settings.database_url
        if not db_url:
            raise RuntimeError("Database URL is not configured")
        try:
            from app.db.neon import create_resilient_pool

            self.pool = await create_resilient_pool(
                db_url,
                environment=settings.environment,
            )
            self._initialized = True
        except Exception as e:
            raise RuntimeError(f"Failed to connect to canonical database: {e}") from e

    async def initialize(self) -> None:
        await self._ensure_initialized()

    @asynccontextmanager
    async def connection(self, organization_id: UUID | None) -> AsyncIterator[asyncpg.Connection]:
        await self._ensure_initialized()
        if self.pool is None:
            raise RuntimeError("WatchOpportunityStore not initialized")
        async with self.pool.acquire() as conn:
            async with conn.transaction():
                await conn.execute(
                    "SELECT set_config('app.canonical_organization_id', $1, true)",
                    str(organization_id) if organization_id else "",
                )
                yield conn

    async def close(self) -> None:
        if self.pool is not None:
            await self.pool.close()
            self.pool = None
            self._initialized = False

    # ─────────────────────────────────────────────────────────────
    # Watchlist Operations
    # ─────────────────────────────────────────────────────────────

    async def add_watch(
        self,
        *,
        organization_id: UUID,
        user_id: UUID,
        asset_id: str,
        asset_name: str,
    ) -> dict[str, Any]:
        async with self.connection(organization_id) as conn:
            row = await conn.fetchrow(
                """INSERT INTO canonical.asset_watchlist (
                    organization_id, user_id, asset_id, asset_name
                ) VALUES ($1, $2, $3, $4)
                ON CONFLICT (organization_id, user_id, asset_id) DO NOTHING
                RETURNING id, organization_id, user_id, asset_id, asset_name, created_at""",
                organization_id,
                user_id,
                asset_id,
                asset_name,
            )
            if row is None:
                raise DuplicateWatchError(
                    f"Asset '{asset_id}' is already on the watchlist for this user."
                )
            return dict(row)

    async def remove_watch(
        self,
        *,
        organization_id: UUID,
        user_id: UUID,
        asset_id: str,
    ) -> bool:
        async with self.connection(organization_id) as conn:
            result = await conn.execute(
                """DELETE FROM canonical.asset_watchlist
                WHERE organization_id = $1 AND user_id = $2 AND asset_id = $3""",
                organization_id,
                user_id,
                asset_id,
            )
            # result string format: "DELETE <count>"
            count = int(result.split(" ")[-1]) if " " in result else 0
            return count > 0

    async def list_watchlist(
        self,
        *,
        organization_id: UUID,
        user_id: UUID,
    ) -> list[dict[str, Any]]:
        async with self.connection(organization_id) as conn:
            rows = await conn.fetch(
                """SELECT id, organization_id, user_id, asset_id, asset_name, created_at
                FROM canonical.asset_watchlist
                WHERE organization_id = $1 AND user_id = $2
                ORDER BY created_at DESC""",
                organization_id,
                user_id,
            )
            return [dict(row) for row in rows]

    async def is_watched(
        self,
        *,
        organization_id: UUID,
        user_id: UUID,
        asset_id: str,
    ) -> bool:
        async with self.connection(organization_id) as conn:
            val = await conn.fetchval(
                """SELECT 1 FROM canonical.asset_watchlist
                WHERE organization_id = $1 AND user_id = $2 AND asset_id = $3""",
                organization_id,
                user_id,
                asset_id,
            )
            return val is not None

    # ─────────────────────────────────────────────────────────────
    # Opportunity Operations
    # ─────────────────────────────────────────────────────────────

    async def create_opportunity(
        self,
        *,
        organization_id: UUID,
        user_id: UUID,
        asset_id: str,
        asset_name: str,
        stage: str | None = None,
        target: str | None = None,
        primary_indication: str | None = None,
        status: str = "open",
        priority: str = "medium",
        notes: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        async with self.connection(organization_id) as conn:
            row = await conn.fetchrow(
                """INSERT INTO canonical.opportunities (
                    organization_id, user_id, asset_id, asset_name,
                    stage, target, primary_indication, status, priority,
                    notes, metadata
                ) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11::jsonb)
                ON CONFLICT (organization_id, asset_id) DO NOTHING
                RETURNING id, organization_id, user_id, asset_id, asset_name,
                          stage, target, primary_indication, status, priority,
                          notes, metadata, created_at, updated_at""",
                organization_id,
                user_id,
                asset_id,
                asset_name,
                stage,
                target,
                primary_indication,
                status,
                priority,
                notes,
                json.dumps(metadata or {}),
            )
            if row is None:
                raise DuplicateOpportunityError(
                    f"Opportunity for asset '{asset_id}' already exists in this organization."
                )
            result = _normalize_opportunity(row)
            if result is None:
                raise RuntimeError("Failed to create opportunity record")
            return result

    async def list_opportunities(
        self,
        *,
        organization_id: UUID,
    ) -> list[dict[str, Any]]:
        async with self.connection(organization_id) as conn:
            rows = await conn.fetch(
                """SELECT id, organization_id, user_id, asset_id, asset_name,
                          stage, target, primary_indication, status, priority,
                          notes, metadata, created_at, updated_at
                FROM canonical.opportunities
                WHERE organization_id = $1
                ORDER BY created_at DESC""",
                organization_id,
            )
            return [_normalize_opportunity(row) for row in rows if row is not None]  # type: ignore

    async def get_opportunity(
        self,
        *,
        organization_id: UUID,
        opportunity_identifier: str,
    ) -> dict[str, Any] | None:
        async with self.connection(organization_id) as conn:
            # Check if identifier is a valid UUID (opportunity ID) or asset_id
            try:
                opp_uuid = UUID(opportunity_identifier)
                row = await conn.fetchrow(
                    """SELECT id, organization_id, user_id, asset_id, asset_name,
                              stage, target, primary_indication, status, priority,
                              notes, metadata, created_at, updated_at
                    FROM canonical.opportunities
                    WHERE organization_id = $1 AND (id = $2 OR asset_id = $3)""",
                    organization_id,
                    opp_uuid,
                    opportunity_identifier,
                )
            except ValueError:
                row = await conn.fetchrow(
                    """SELECT id, organization_id, user_id, asset_id, asset_name,
                              stage, target, primary_indication, status, priority,
                              notes, metadata, created_at, updated_at
                    FROM canonical.opportunities
                    WHERE organization_id = $1 AND asset_id = $2""",
                    organization_id,
                    opportunity_identifier,
                )
            return _normalize_opportunity(row)


watch_opportunity_store = WatchOpportunityStore()
