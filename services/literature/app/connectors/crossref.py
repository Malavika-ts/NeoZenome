from __future__ import annotations

from datetime import datetime
from typing import Any

import httpx

from app.connectors.base import PageResult, SourceConnector, SourceRecord
from app.connectors.http_client import RateLimitedHTTPClient
from app.core.config import get_settings


class CrossrefConnector(SourceConnector):
    """Fetch bibliographic metadata from Crossref without retrieving full text."""

    def __init__(self) -> None:
        super().__init__("crossref")
        settings = get_settings()
        mailto = settings.crossref_mailto
        headers = {"Accept": "application/json"}
        if mailto:
            headers["User-Agent"] = f"AI-RxOS Literature/1.0 (mailto:{mailto})"
        self.client = RateLimitedHTTPClient(
            base_url=settings.crossref_base_url,
            requests_per_second=1.0,
            headers=headers,
        )
        self.mailto = mailto

    async def health_check(self) -> bool:
        try:
            response = await self.client.get("works", params={"rows": 1})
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
            raise ValueError("Crossref query must not be empty")
        if not 1 <= page_size <= 1000:
            raise ValueError("Crossref page_size must be between 1 and 1000")
        try:
            offset = int(page_token or "0")
        except ValueError as exc:
            raise ValueError("Crossref page_token must be a non-negative offset") from exc
        if offset < 0:
            raise ValueError("Crossref page_token must be a non-negative offset")

        params: dict[str, object] = {
            "query.bibliographic": query.strip(),
            "rows": page_size,
            "offset": offset,
        }
        if since:
            params["filter"] = f"from-pub-date:{since:%Y-%m-%d}"
        if self.mailto:
            params["mailto"] = self.mailto

        response = await self.client.get("works", params=params)
        payload = response.json()
        message = payload.get("message")
        if not isinstance(message, dict) or not isinstance(message.get("items"), list):
            raise ValueError("Crossref returned an invalid works response")
        items = [self._normalize(item) for item in message["items"] if isinstance(item, dict)]
        total = message.get("total-results")
        next_offset = offset + len(message["items"])
        next_token = str(next_offset) if isinstance(total, int) and next_offset < total else None
        return PageResult(items=items, next_page_token=next_token)

    def _normalize(self, raw: dict[str, Any]) -> SourceRecord:
        doi = str(raw.get("DOI") or "").strip()
        title_values = raw.get("title") or []
        title = str(title_values[0]).strip() if title_values else ""
        authors = []
        for author in raw.get("author") or []:
            if not isinstance(author, dict):
                continue
            name = " ".join(
                value for value in (author.get("given"), author.get("family")) if value
            ).strip()
            if name:
                authors.append(name)
        published = raw.get("published-print") or raw.get("published-online") or raw.get("created")
        date_parts = (published or {}).get("date-parts") or []
        date_values = date_parts[0] if date_parts else []
        date = self._parse_date(date_values)
        journal_values = raw.get("container-title") or []
        journal = str(journal_values[0]).strip() if journal_values else None
        return SourceRecord(
            source=self.source_name,
            source_id=doi,
            title=title,
            authors=authors,
            published_date=date,
            doi=doi or None,
            url=str(raw.get("URL") or (f"https://doi.org/{doi}" if doi else "")) or None,
            extra={
                "journal": journal,
                "publication_date_source": date_values,
                "type": raw.get("type"),
                "license": raw.get("license", []),
                "metadata_only": True,
            },
        )

    @staticmethod
    def _parse_date(parts: list[Any]) -> datetime | None:
        if not parts or not isinstance(parts[0], int):
            return None
        year = parts[0]
        if len(parts) > 2 and isinstance(parts[1], int) and isinstance(parts[2], int):
            try:
                return datetime(year, parts[1], parts[2])
            except ValueError:
                return None
        return None
