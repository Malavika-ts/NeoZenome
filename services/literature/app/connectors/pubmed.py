from __future__ import annotations

import re
from datetime import datetime
from typing import Any

import httpx

from app.connectors.base import PageResult, SourceConnector, SourceRecord
from app.connectors.http_client import RateLimitedHTTPClient
from app.core.config import get_settings


class PubMedConnector(SourceConnector):
    """Fetch bibliographic metadata from PubMed using NCBI E-utilities."""

    def __init__(self) -> None:
        super().__init__("pubmed")
        settings = get_settings()
        self.client = RateLimitedHTTPClient(
            base_url=settings.pubmed_base_url,
            requests_per_second=settings.pubmed_requests_per_second,
            headers={"Accept": "application/json"},
        )
        self.api_key = settings.pubmed_api_key
        self.email = settings.pubmed_email

    async def health_check(self) -> bool:
        try:
            response = await self.client.get(
                "einfo.fcgi", params={"db": "pubmed", "retmode": "json"}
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
            raise ValueError("PubMed query must not be empty")
        if since is not None:
            raise ValueError("PubMed E-utilities connector does not support a since filter")
        if not 1 <= page_size <= 1000:
            raise ValueError("PubMed page_size must be between 1 and 1000")
        try:
            offset = int(page_token or "0")
        except ValueError as exc:
            raise ValueError("PubMed page_token must be a non-negative offset") from exc
        if offset < 0:
            raise ValueError("PubMed page_token must be a non-negative offset")

        search_params: dict[str, object] = {
            "db": "pubmed",
            "term": query.strip(),
            "retmode": "json",
            "retstart": offset,
            "retmax": page_size,
            "tool": "AI-RxOS",
        }
        if self.email:
            search_params["email"] = self.email
        if self.api_key:
            search_params["api_key"] = self.api_key
        search_response = await self.client.get("esearch.fcgi", params=search_params)
        search_result = search_response.json().get("esearchresult")
        if not isinstance(search_result, dict) or not isinstance(search_result.get("idlist"), list):
            raise ValueError("NCBI PubMed returned an invalid ESearch response")
        ids = [str(value) for value in search_result["idlist"] if str(value).isdigit()]
        if not ids:
            return PageResult(items=[])

        summary_params: dict[str, object] = {
            "db": "pubmed",
            "id": ",".join(ids),
            "retmode": "json",
            "tool": "AI-RxOS",
        }
        if self.email:
            summary_params["email"] = self.email
        if self.api_key:
            summary_params["api_key"] = self.api_key
        summary_response = await self.client.get("esummary.fcgi", params=summary_params)
        summary_result = summary_response.json().get("result")
        if not isinstance(summary_result, dict):
            raise ValueError("NCBI PubMed returned an invalid ESummary response")
        records = [
            self._normalize(summary_result[pmid])
            for pmid in ids
            if isinstance(summary_result.get(pmid), dict)
        ]
        try:
            total = int(search_result.get("count", "0"))
        except (TypeError, ValueError):
            total = 0
        next_offset = offset + len(ids)
        next_token = str(next_offset) if next_offset < total else None
        return PageResult(items=records, next_page_token=next_token)

    def _normalize(self, raw: dict[str, Any]) -> SourceRecord:
        pmid = str(raw.get("uid") or "").strip()
        identifiers = {
            str(item.get("idtype") or "").casefold(): str(item.get("value") or "").strip()
            for item in raw.get("articleids") or []
            if isinstance(item, dict) and item.get("idtype") and item.get("value")
        }
        authors = [
            str(author.get("name")).strip()
            for author in raw.get("authors") or []
            if isinstance(author, dict) and author.get("name")
        ]
        publication_date_source = str(raw.get("pubdate") or "").strip()
        return SourceRecord(
            source=self.source_name,
            source_id=pmid,
            title=str(raw.get("title") or "").strip(),
            authors=authors,
            published_date=self._parse_date(publication_date_source),
            doi=identifiers.get("doi") or None,
            url=f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/" if pmid else None,
            extra={
                "pmid": pmid,
                "pmcid": identifiers.get("pmc"),
                "journal": raw.get("fulljournalname") or raw.get("source"),
                "publication_date_source": publication_date_source,
                "article_type": raw.get("pubtype"),
                "metadata_only": True,
            },
        )

    @staticmethod
    def _parse_date(value: str) -> datetime | None:
        match = re.fullmatch(r"(\d{4})\s+([A-Za-z]{3})\s+(\d{1,2})", value)
        if not match:
            return None
        try:
            return datetime.strptime(
                f"{match.group(1)} {match.group(2)} {match.group(3)}", "%Y %b %d"
            )
        except ValueError:
            return None
