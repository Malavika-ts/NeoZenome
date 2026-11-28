from __future__ import annotations

import logging
from datetime import datetime
from typing import Any, Literal
from uuid import NAMESPACE_DNS, UUID, uuid5

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, ConfigDict, Field

from app.opportunity_engine.data.fixtures import get_fixture_asset
from app.opportunity_engine.domain.schemas import AssetIntelligence
from app.opportunity_engine.store.watch_opportunity_store import (
    DuplicateOpportunityError,
    DuplicateWatchError,
    WatchOpportunityStore,
    watch_opportunity_store,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api", tags=["Watchlist & Opportunities"])


# ─────────────────────────────────────────────────────────────
# Authentication & Identity helpers
# ─────────────────────────────────────────────────────────────

def get_store() -> WatchOpportunityStore:
    return watch_opportunity_store


def to_uuid(value: str) -> UUID:
    try:
        return UUID(value)
    except ValueError:
        return uuid5(NAMESPACE_DNS, value)


def require_trusted_identity(request: Request) -> tuple[UUID, UUID]:
    """Enforce authenticated user and tenant context from verified request state."""
    if not getattr(request.state, "authenticated", False):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Valid bearer authentication is required.",
        )
    tenant_id = getattr(request.state, "tenant_id", None)
    user_id = getattr(request.state, "user_id", None)

    if not tenant_id or not str(tenant_id).strip():
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Authenticated tenant context is required.",
        )
    if not user_id or not str(user_id).strip():
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Authenticated user context is required.",
        )

    return to_uuid(str(tenant_id).strip()), to_uuid(str(user_id).strip())


def validate_asset(asset_id: str) -> AssetIntelligence:
    clean_id = asset_id.strip()
    if not clean_id:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Asset ID must not be empty.",
        )
    asset = get_fixture_asset(clean_id)
    if asset is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Asset '{clean_id}' not found in canonical catalog.",
        )
    return asset


# ─────────────────────────────────────────────────────────────
# Schemas
# ─────────────────────────────────────────────────────────────

class WatchAssetRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    asset_id: str = Field(min_length=1, max_length=128)


class WatchItemResponse(BaseModel):
    id: UUID
    organization_id: UUID
    user_id: UUID
    asset_id: str
    asset_name: str
    created_at: datetime


class WatchStatusResponse(BaseModel):
    asset_id: str
    watched: bool


class CreateOpportunityRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    asset_id: str = Field(min_length=1, max_length=128)
    notes: str | None = Field(default=None, max_length=5000)
    priority: Literal["low", "medium", "high", "critical"] = "medium"


class OpportunityResponse(BaseModel):
    id: UUID
    organization_id: UUID
    user_id: UUID
    asset_id: str
    asset_name: str
    stage: str | None = None
    target: str | None = None
    primary_indication: str | None = None
    status: str
    priority: str
    notes: str | None = None
    metadata: dict[str, Any] = {}
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_record(cls, record: dict[str, Any]) -> "OpportunityResponse":
        meta = record.get("metadata")
        if isinstance(meta, str):
            import json
            try:
                record = {**record, "metadata": json.loads(meta)}
            except Exception:
                record = {**record, "metadata": {}}
        elif meta is None:
            record = {**record, "metadata": {}}
        return cls(**record)


# ─────────────────────────────────────────────────────────────
# Watchlist Endpoints
# ─────────────────────────────────────────────────────────────

@router.post(
    "/watchlist",
    response_model=WatchItemResponse,
    status_code=status.HTTP_201_CREATED,
)
async def add_asset_to_watchlist(
    req: WatchAssetRequest,
    identity: tuple[UUID, UUID] = Depends(require_trusted_identity),
    store: WatchOpportunityStore = Depends(get_store),
) -> WatchItemResponse:
    org_id, user_id = identity
    asset = validate_asset(req.asset_id)
    try:
        record = await store.add_watch(
            organization_id=org_id,
            user_id=user_id,
            asset_id=asset.id,
            asset_name=asset.name,
        )
        return WatchItemResponse(**record)
    except DuplicateWatchError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc


@router.get(
    "/watchlist",
    response_model=list[WatchItemResponse],
)
async def list_user_watchlist(
    identity: tuple[UUID, UUID] = Depends(require_trusted_identity),
    store: WatchOpportunityStore = Depends(get_store),
) -> list[WatchItemResponse]:
    org_id, user_id = identity
    records = await store.list_watchlist(organization_id=org_id, user_id=user_id)
    return [WatchItemResponse(**r) for r in records]


@router.get(
    "/watchlist/{asset_id}",
    response_model=WatchStatusResponse,
)
async def check_watch_status(
    asset_id: str,
    identity: tuple[UUID, UUID] = Depends(require_trusted_identity),
    store: WatchOpportunityStore = Depends(get_store),
) -> WatchStatusResponse:
    org_id, user_id = identity
    validate_asset(asset_id)
    is_watched = await store.is_watched(
        organization_id=org_id,
        user_id=user_id,
        asset_id=asset_id,
    )
    return WatchStatusResponse(asset_id=asset_id, watched=is_watched)


@router.delete(
    "/watchlist/{asset_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def remove_asset_from_watchlist(
    asset_id: str,
    identity: tuple[UUID, UUID] = Depends(require_trusted_identity),
    store: WatchOpportunityStore = Depends(get_store),
) -> Response:
    org_id, user_id = identity
    validate_asset(asset_id)
    removed = await store.remove_watch(
        organization_id=org_id,
        user_id=user_id,
        asset_id=asset_id,
    )
    if not removed:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Asset '{asset_id}' is not in your watchlist.",
        )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ─────────────────────────────────────────────────────────────
# Opportunity Endpoints
# ─────────────────────────────────────────────────────────────

@router.post(
    "/opportunities",
    response_model=OpportunityResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_opportunity(
    req: CreateOpportunityRequest,
    identity: tuple[UUID, UUID] = Depends(require_trusted_identity),
    store: WatchOpportunityStore = Depends(get_store),
) -> OpportunityResponse:
    org_id, user_id = identity
    asset = validate_asset(req.asset_id)
    try:
        record = await store.create_opportunity(
            organization_id=org_id,
            user_id=user_id,
            asset_id=asset.id,
            asset_name=asset.name,
            stage=asset.stage.value if hasattr(asset.stage, "value") else str(asset.stage),
            target=asset.target,
            primary_indication=asset.primary_indication,
            status="open",
            priority=req.priority,
            notes=req.notes,
            metadata={
                "source": "discover",
                "modality": asset.modality.value if hasattr(asset.modality, "value") else str(asset.modality),
                "code_name": asset.code_name,
                "owner": asset.owner,
            },
        )
        return OpportunityResponse.from_record(record)
    except DuplicateOpportunityError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc


@router.get(
    "/opportunities",
    response_model=list[OpportunityResponse],
)
async def list_opportunities(
    identity: tuple[UUID, UUID] = Depends(require_trusted_identity),
    store: WatchOpportunityStore = Depends(get_store),
) -> list[OpportunityResponse]:
    org_id, _ = identity
    records = await store.list_opportunities(organization_id=org_id)
    return [OpportunityResponse.from_record(r) for r in records]


@router.get(
    "/opportunities/{opportunity_id}",
    response_model=OpportunityResponse,
)
async def get_opportunity(
    opportunity_id: str,
    identity: tuple[UUID, UUID] = Depends(require_trusted_identity),
    store: WatchOpportunityStore = Depends(get_store),
) -> OpportunityResponse:
    org_id, _ = identity
    record = await store.get_opportunity(
        organization_id=org_id,
        opportunity_identifier=opportunity_id,
    )
    if record is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Opportunity '{opportunity_id}' not found.",
        )
    return OpportunityResponse.from_record(record)
