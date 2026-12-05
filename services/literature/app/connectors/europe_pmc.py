from __future__ import annotations

from datetime import datetime
from typing import Any

import httpx

from app.connectors.base import PageResult, SourceConnector, SourceRecord
from app.connectors.http_client import RateLimitedHTTPClient
from app.core.config import get_settings


class EuropePMCConnector(SourceConnector):
    """Fetch metadata-only publication records from Europe PMC."""

    def __init__(self) -> None:
        super().__init__("europepmc")
        settings = get_settings()
        self.client = RateLimitedHTTPClient(
            base_url=settings.europe_pmc_base_url,
            requests_per_second=2.0,
            headers={"Accept": "application/json"},
        )

    async def health_check(self) -> bool:
        try:
            response = await self.client.get(
                "search",
                params={"query": "EXT_ID:12345", "format": "json", "pageSize": 1},
            )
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
            raise ValueError("Europe PMC query must not be empty")
        if not 1 <= page_size <= 1000:
            raise ValueError("Europe PMC page_size must be between 1 and 1000")

        effective_query = query.strip()
        if since:
            effective_query += f" AND FIRST_PDATE:[{since:%Y-%m-%d} TO *]"
        params: dict[str, object] = {
            "query": effective_query,
            "format": "json",
            "resultType": "lite",
            "pageSize": page_size,
            "cursorMark": page_token or "*",
        }

        response = await self.client.get("search", params=params)
        payload = response.json()
        result_list = payload.get("resultList")
        if not isinstance(result_list, dict) or not isinstance(result_list.get("result"), list):
            raise ValueError("Europe PMC returned an invalid resultList")

        records = [
            self._normalize(item)
            for item in result_list["result"]
            if isinstance(item, dict) and (item.get("id") or item.get("doi"))
        ]
        next_token = payload.get("nextCursorMark")
        if not isinstance(next_token, str) or next_token == (page_token or "*"):
            next_token = None
        return PageResult(items=records, next_page_token=next_token)

    def _normalize(self, raw: dict[str, Any]) -> SourceRecord:
        source_id = str(raw.get("pmid") or raw.get("doi") or raw.get("id") or "").strip()
        pmid = str(raw.get("pmid") or "").strip()
        doi = str(raw.get("doi") or "").strip() or None
        publication_date = self._parse_date(raw.get("firstPublicationDate"))
        return SourceRecord(
            source=self.source_name,
            source_id=source_id,
            title=str(raw.get("title") or "").strip(),
            authors=[
                author.strip()
                for author in str(raw.get("authorString") or "").split(",")
                if author.strip()
            ],
            published_date=publication_date,
            doi=doi,
            url=(
                f"https://europepmc.org/article/MED/{pmid}"
                if pmid
                else (f"https://doi.org/{doi}" if doi else None)
            ),
            extra={
                "pmid": pmid or None,
                "pmcid": raw.get("pmcid"),
                "journal": raw.get("journalTitle"),
                "publication_date_source": raw.get("firstPublicationDate"),
                "source_record_id": raw.get("id"),
                "record_source": raw.get("source"),
                "licence": raw.get("license"),
                "metadata_only": True,
            },
        )

    @staticmethod
    def _parse_date(value: Any) -> datetime | None:
        if not isinstance(value, str) or not value:
            return None
        try:
            return datetime.strptime(value, "%Y-%m-%d")
        except ValueError:
            return None
