from __future__ import annotations

import re
from datetime import datetime
from typing import Any
from urllib.parse import quote

import httpx

from app.connectors.base import PageResult, SourceConnector, SourceRecord
from app.connectors.http_client import RateLimitedHTTPClient
from app.core.config import get_settings


class FDALabelConnector(SourceConnector):
    """Fetch FDA label metadata without persisting label text or patient claims."""

    def __init__(self) -> None:
        super().__init__("fda_label")
        settings = get_settings()
        self.base_url = f"{settings.fda_label_base_url.rstrip('/')}/label.json"
        self.client = RateLimitedHTTPClient(
            base_url=settings.fda_label_base_url,
            requests_per_second=1.0,
            headers={"Accept": "application/json"},
        )

    async def health_check(self) -> bool:
        try:
            response = await self.client.get("label.json", params={"limit": 1})
            return response.status_code == 200
        except httpx.HTTPError:
            return False

    async def fetch_records(
        self,
        query: str | None = None,
        page_token: str | None = None,
        since: datetime | None = None,
        page_size: int = 50,
    ) -> PageResult:
        if not query or not query.strip():
            raise ValueError("FDA label query must not be empty")
        if since is not None:
            raise ValueError("FDA label search does not support a since filter")
        if not 1 <= page_size <= 1000:
            raise ValueError("FDA label page_size must be between 1 and 1000")
        try:
            offset = int(page_token or "0")
        except ValueError as exc:
            raise ValueError("FDA label page_token must be a non-negative offset") from exc
        if offset < 0:
            raise ValueError("FDA label page_token must be a non-negative offset")

        escaped = query.strip().replace("\\", "\\\\").replace('"', '\\"')
        search = f'openfda.brand_name:"{escaped}"'
        params: dict[str, object] = {"search": search, "skip": offset, "limit": page_size}
        response = await self.client.get("label.json", params=params)
        payload = response.json()
        results = payload.get("results")
        if not isinstance(results, list):
            error = payload.get("error")
            if isinstance(error, dict) and error.get("code") == "NOT_FOUND":
                return PageResult(items=[])
            raise ValueError("openFDA label response is missing a results array")
        records = [self._normalize(item, search) for item in results if isinstance(item, dict)]
        total = payload.get("meta", {}).get("results", {}).get("total")
        next_offset = offset + len(results)
        next_token = str(next_offset) if isinstance(total, int) and next_offset < total else None
        return PageResult(items=records, next_page_token=next_token)

    def _normalize(self, raw: dict[str, Any], query: str) -> SourceRecord:
        openfda = raw.get("openfda") or {}
        def first_value(key: str) -> str | None:
            values = openfda.get(key)
            if isinstance(values, list) and values:
                return str(values[0]).strip() or None
            return None

        set_id = str(raw.get("set_id") or raw.get("id") or "").strip()
        brand = first_value("brand_name")
        generic = first_value("generic_name")
        applications = openfda.get("application_number") or []
        application_number = str(applications[0]).strip() if applications else None
        updated = raw.get("effective_time") or raw.get("version")
        source_url = f"{self.base_url}?search={quote(query, safe='')}"
        title = " — ".join(value for value in (brand, generic) if value) or (
            f"FDA label {set_id}" if set_id else "FDA label"
        )
        return SourceRecord(
            source=self.source_name,
            source_id=set_id or application_number or title,
            title=title,
            published_date=self._parse_date(updated),
            url=source_url,
            extra={
                "source": "openFDA drug labels",
                "set_id": set_id or None,
                "brand_name": brand,
                "generic_name": generic,
                "application_number": application_number,
                "active_ingredients": openfda.get("substance_name") or [],
                "manufacturer": first_value("manufacturer_name"),
                "route": openfda.get("route") or [],
                "dosage_form": openfda.get("dosage_form") or [],
                "label_updated_at_source": updated,
                "dailymed_url": (
                    f"https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid={set_id}"
                    if set_id
                    else None
                ),
                "metadata_only": True,
            },
        )

    @staticmethod
    def _parse_date(value: Any) -> datetime | None:
        if not isinstance(value, str):
            return None
        normalized = re.sub(r"[^0-9]", "", value)
        if len(normalized) < 8:
            return None
        try:
            return datetime.strptime(normalized[:8], "%Y%m%d")
        except ValueError:
            return None
