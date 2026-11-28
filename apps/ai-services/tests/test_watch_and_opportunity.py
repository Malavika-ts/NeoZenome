from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from uuid import UUID, uuid4

import jwt
import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.main import app
from app.opportunity_engine.store.watch_opportunity_store import (
    DuplicateOpportunityError,
    DuplicateWatchError,
    WatchOpportunityStore,
)
from app.opportunity_engine.watch_opportunity.router import get_store

settings = get_settings()
client = TestClient(app)


class InMemoryWatchOpportunityStore(WatchOpportunityStore):
    """In-memory test store mirroring PostgreSQL RLS and unique constraint behaviors."""

    def __init__(self) -> None:
        self.watchlist: list[dict[str, Any]] = []
        self.opportunities: list[dict[str, Any]] = []

    async def initialize(self) -> None:
        pass

    async def close(self) -> None:
        pass

    async def add_watch(
        self,
        *,
        organization_id: UUID,
        user_id: UUID,
        asset_id: str,
        asset_name: str,
    ) -> dict[str, Any]:
        for item in self.watchlist:
            if (
                item["organization_id"] == organization_id
                and item["user_id"] == user_id
                and item["asset_id"] == asset_id
            ):
                raise DuplicateWatchError(
                    f"Asset '{asset_id}' is already on the watchlist for this user."
                )
        record = {
            "id": uuid4(),
            "organization_id": organization_id,
            "user_id": user_id,
            "asset_id": asset_id,
            "asset_name": asset_name,
            "created_at": datetime.now(timezone.utc),
        }
        self.watchlist.append(record)
        return record

    async def remove_watch(
        self,
        *,
        organization_id: UUID,
        user_id: UUID,
        asset_id: str,
    ) -> bool:
        initial_len = len(self.watchlist)
        self.watchlist = [
            item
            for item in self.watchlist
            if not (
                item["organization_id"] == organization_id
                and item["user_id"] == user_id
                and item["asset_id"] == asset_id
            )
        ]
        return len(self.watchlist) < initial_len

    async def list_watchlist(
        self,
        *,
        organization_id: UUID,
        user_id: UUID,
    ) -> list[dict[str, Any]]:
        return [
            item
            for item in self.watchlist
            if item["organization_id"] == organization_id and item["user_id"] == user_id
        ]

    async def is_watched(
        self,
        *,
        organization_id: UUID,
        user_id: UUID,
        asset_id: str,
    ) -> bool:
        return any(
            item["organization_id"] == organization_id
            and item["user_id"] == user_id
            and item["asset_id"] == asset_id
            for item in self.watchlist
        )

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
        for opp in self.opportunities:
            if opp["organization_id"] == organization_id and opp["asset_id"] == asset_id:
                raise DuplicateOpportunityError(
                    f"Opportunity for asset '{asset_id}' already exists in this organization."
                )
        now = datetime.now(timezone.utc)
        record = {
            "id": uuid4(),
            "organization_id": organization_id,
            "user_id": user_id,
            "asset_id": asset_id,
            "asset_name": asset_name,
            "stage": stage,
            "target": target,
            "primary_indication": primary_indication,
            "status": status,
            "priority": priority,
            "notes": notes,
            "metadata": metadata or {},
            "created_at": now,
            "updated_at": now,
        }
        self.opportunities.append(record)
        return record

    async def list_opportunities(
        self,
        *,
        organization_id: UUID,
    ) -> list[dict[str, Any]]:
        return [
            opp for opp in self.opportunities if opp["organization_id"] == organization_id
        ]

    async def get_opportunity(
        self,
        *,
        organization_id: UUID,
        opportunity_identifier: str,
    ) -> dict[str, Any] | None:
        for opp in self.opportunities:
            if opp["organization_id"] != organization_id:
                continue
            if str(opp["id"]) == opportunity_identifier or opp["asset_id"] == opportunity_identifier:
                return opp
        return None


def create_token(user_id: str, organization_id: str | None = None, roles: list[str] | None = None) -> str:
    claims: dict[str, Any] = {
        "sub": user_id,
        "exp": 4_102_444_800,  # Far future
    }
    if organization_id:
        claims["organization_id"] = organization_id
    if roles:
        claims["roles"] = roles
    return jwt.encode(claims, settings.jwt_secret, algorithm="HS256")


@pytest.fixture(autouse=True)
def override_store():
    test_store = InMemoryWatchOpportunityStore()
    app.dependency_overrides[get_store] = lambda: test_store
    yield test_store
    app.dependency_overrides.pop(get_store, None)


# ─────────────────────────────────────────────────────────────
# Authentication & Authorization Tests
# ─────────────────────────────────────────────────────────────

def test_unauthenticated_requests_are_rejected():
    res = client.post("/api/watchlist", json={"asset_id": "zongertinib"})
    assert res.status_code == 401
    assert "authentication is required" in res.json()["detail"].lower()

    res = client.get("/api/watchlist")
    assert res.status_code == 401

    res = client.post("/api/opportunities", json={"asset_id": "zongertinib"})
    assert res.status_code == 401


def test_missing_tenant_in_token_is_forbidden():
    token = create_token(user_id="user-no-tenant")
    headers = {"Authorization": f"Bearer {token}"}
    res = client.post("/api/watchlist", json={"asset_id": "zongertinib"}, headers=headers)
    assert res.status_code == 403
    assert "tenant context is required" in res.json()["detail"].lower()


# ─────────────────────────────────────────────────────────────
# Asset Validation Tests
# ─────────────────────────────────────────────────────────────

def test_invalid_or_unknown_asset_is_rejected():
    token = create_token(user_id="user-1", organization_id="org-1")
    headers = {"Authorization": f"Bearer {token}"}

    # Empty asset ID
    res = client.post("/api/watchlist", json={"asset_id": "  "}, headers=headers)
    assert res.status_code == 422

    # Nonexistent asset ID
    res = client.post("/api/watchlist", json={"asset_id": "non-existent-drug-xyz"}, headers=headers)
    assert res.status_code == 404
    assert "not found in canonical catalog" in res.json()["detail"]


# ─────────────────────────────────────────────────────────────
# Watchlist Endpoints Tests
# ─────────────────────────────────────────────────────────────

def test_watchlist_lifecycle():
    token = create_token(user_id="user-1", organization_id="org-1")
    headers = {"Authorization": f"Bearer {token}"}

    # 1. Add asset to watchlist
    res = client.post("/api/watchlist", json={"asset_id": "zongertinib"}, headers=headers)
    assert res.status_code == 201, res.text
    item = res.json()
    assert item["asset_id"] == "zongertinib"
    assert item["asset_name"] == "Zongertinib"
    assert item["id"]

    # 2. Check watch status
    status_res = client.get("/api/watchlist/zongertinib", headers=headers)
    assert status_res.status_code == 200
    assert status_res.json() == {"asset_id": "zongertinib", "watched": True}

    status_other = client.get("/api/watchlist/poziotinib", headers=headers)
    assert status_other.status_code == 200
    assert status_other.json() == {"asset_id": "poziotinib", "watched": False}

    # 3. Duplicate watch rejected with 409 Conflict
    dup_res = client.post("/api/watchlist", json={"asset_id": "zongertinib"}, headers=headers)
    assert dup_res.status_code == 409
    assert "already on the watchlist" in dup_res.json()["detail"]

    # 4. List user watchlist
    list_res = client.get("/api/watchlist", headers=headers)
    assert list_res.status_code == 200
    items = list_res.json()
    assert len(items) == 1
    assert items[0]["asset_id"] == "zongertinib"

    # 5. Remove asset from watchlist
    del_res = client.delete("/api/watchlist/zongertinib", headers=headers)
    assert del_res.status_code == 204

    # 6. Check status after deletion
    status_after = client.get("/api/watchlist/zongertinib", headers=headers)
    assert status_after.status_code == 200
    assert status_after.json() == {"asset_id": "zongertinib", "watched": False}

    # 7. Deleting again returns 404
    del_again = client.delete("/api/watchlist/zongertinib", headers=headers)
    assert del_again.status_code == 404


# ─────────────────────────────────────────────────────────────
# Opportunities Endpoints Tests
# ─────────────────────────────────────────────────────────────

def test_opportunity_lifecycle():
    token = create_token(user_id="user-1", organization_id="org-1")
    headers = {"Authorization": f"Bearer {token}"}

    # 1. Create opportunity
    res = client.post(
        "/api/opportunities",
        json={
            "asset_id": "poziotinib",
            "notes": "Promising candidate for EGFR/HER2 exon 20 insertions",
            "priority": "high",
        },
        headers=headers,
    )
    assert res.status_code == 201, res.text
    opp = res.json()
    assert opp["asset_id"] == "poziotinib"
    assert opp["asset_name"] == "Poziotinib"
    assert opp["priority"] == "high"
    assert opp["status"] == "open"
    assert opp["target"] == "HER2"
    assert opp["metadata"]["source"] == "discover"
    opp_id = opp["id"]

    # 2. Duplicate opportunity rejected with 409 Conflict
    dup_res = client.post(
        "/api/opportunities",
        json={"asset_id": "poziotinib", "priority": "medium"},
        headers=headers,
    )
    assert dup_res.status_code == 409
    assert "already exists in this organization" in dup_res.json()["detail"]

    # 3. List opportunities
    list_res = client.get("/api/opportunities", headers=headers)
    assert list_res.status_code == 200
    all_opps = list_res.json()
    assert len(all_opps) == 1
    assert all_opps[0]["id"] == opp_id

    # 4. Get single opportunity by UUID
    get_by_id = client.get(f"/api/opportunities/{opp_id}", headers=headers)
    assert get_by_id.status_code == 200
    assert get_by_id.json()["id"] == opp_id

    # 5. Get single opportunity by asset_id
    get_by_asset = client.get("/api/opportunities/poziotinib", headers=headers)
    assert get_by_asset.status_code == 200
    assert get_by_asset.json()["id"] == opp_id

    # 6. Non-existent opportunity returns 404
    missing_res = client.get(f"/api/opportunities/{uuid4()}", headers=headers)
    assert missing_res.status_code == 404


# ─────────────────────────────────────────────────────────────
# Tenant Isolation Tests
# ─────────────────────────────────────────────────────────────

def test_tenant_isolation_for_watchlist_and_opportunities():
    token_a = create_token(user_id="user-a", organization_id="tenant-a")
    token_b = create_token(user_id="user-b", organization_id="tenant-b")
    headers_a = {"Authorization": f"Bearer {token_a}"}
    headers_b = {"Authorization": f"Bearer {token_b}"}

    # Tenant A watches zongertinib and creates opportunity
    client.post("/api/watchlist", json={"asset_id": "zongertinib"}, headers=headers_a)
    opp_res = client.post("/api/opportunities", json={"asset_id": "zongertinib"}, headers=headers_a)
    opp_id_a = opp_res.json()["id"]

    # Tenant B's watchlist must be empty
    list_b = client.get("/api/watchlist", headers=headers_b)
    assert list_b.json() == []

    # Tenant B check status on zongertinib is False
    status_b = client.get("/api/watchlist/zongertinib", headers=headers_b)
    assert status_b.json()["watched"] is False

    # Tenant B cannot delete Tenant A's watch
    del_b = client.delete("/api/watchlist/zongertinib", headers=headers_b)
    assert del_b.status_code == 404

    # Tenant B cannot view Tenant A's opportunity
    get_opp_b = client.get(f"/api/opportunities/{opp_id_a}", headers=headers_b)
    assert get_opp_b.status_code == 404

    # Tenant B's opportunities list is empty
    list_opp_b = client.get("/api/opportunities", headers=headers_b)
    assert list_opp_b.json() == []

    # Tenant B CAN create its own opportunity for zongertinib (different organization)
    opp_b = client.post("/api/opportunities", json={"asset_id": "zongertinib"}, headers=headers_b)
    assert opp_b.status_code == 201
