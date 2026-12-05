from __future__ import annotations

from datetime import datetime
from typing import Any

import httpx

from app.connectors.base import PageResult, SourceConnector, SourceRecord
from app.connectors.http_client import RateLimitedHTTPClient
from app.core.config import get_settings


class NCBIGeneConnector(SourceConnector):
    """Fetch NCBI Gene identifiers and summaries through NIH E-utilities."""

    def __init__(self) -> None:
        super().__init__("ncbi_gene")
        settings = get_settings()
        self.client = RateLimitedHTTPClient(
            base_url=settings.ncbi_gene_base_url,
            requests_per_second=3.0,
            headers={"Accept": "application/json"},
        )
        self.api_key = settings.pubmed_api_key
        self.email = settings.pubmed_email

    async def health_check(self) -> bool:
        try:
            response = await self.client.get(
                "einfo.fcgi", params={"db": "gene", "retmode": "json"}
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
            raise ValueError("NCBI Gene query must not be empty")
        if since is not None:
            raise ValueError("NCBI Gene does not support a since filter")
        if not 1 <= page_size <= 1000:
            raise ValueError("NCBI Gene page_size must be between 1 and 1000")
        try:
            offset = int(page_token or "0")
        except ValueError as exc:
            raise ValueError("NCBI Gene page_token must be a non-negative offset") from exc
        if offset < 0:
            raise ValueError("NCBI Gene page_token must be a non-negative offset")

        search_params: dict[str, object] = {
            "db": "gene",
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
        search_payload = search_response.json()
        search_result = search_payload.get("esearchresult")
        if not isinstance(search_result, dict) or not isinstance(search_result.get("idlist"), list):
            raise ValueError("NCBI Gene returned an invalid ESearch response")

        ids = [str(value) for value in search_result["idlist"] if str(value).isdigit()]
        if not ids:
            return PageResult(items=[])

        summary_params: dict[str, object] = {
            "db": "gene",
            "id": ",".join(ids),
            "retmode": "json",
            "tool": "AI-RxOS",
        }
        if self.email:
            summary_params["email"] = self.email
        if self.api_key:
            summary_params["api_key"] = self.api_key
        summary_response = await self.client.get("esummary.fcgi", params=summary_params)
        summary_payload = summary_response.json().get("result")
        if not isinstance(summary_payload, dict):
            raise ValueError("NCBI Gene returned an invalid ESummary response")
        records = [
            self._normalize(gene_id, summary_payload[gene_id])
            for gene_id in ids
            if isinstance(summary_payload.get(gene_id), dict)
        ]

        try:
            total = int(search_result.get("count", "0"))
        except (TypeError, ValueError):
            total = 0
        next_offset = offset + len(ids)
        next_token = str(next_offset) if next_offset < total else None
        return PageResult(items=records, next_page_token=next_token)

    def _normalize(self, gene_id: str, raw: dict[str, Any]) -> SourceRecord:
        symbol = str(raw.get("nomenclature_symbol") or raw.get("name") or "").strip()
        organism = raw.get("organism") or {}
        return SourceRecord(
            source=self.source_name,
            source_id=gene_id,
            title=f"{symbol} - {raw.get('description') or 'NCBI Gene record'}",
            url=f"https://www.ncbi.nlm.nih.gov/gene/{gene_id}",
            source_updated_at=self._parse_date(raw.get("updatedate")),
            extra={
                "symbol": symbol,
                "description": raw.get("description"),
                "summary": raw.get("summary"),
                "aliases": raw.get("otheraliases"),
                "organism": organism.get("scientificname"),
                "tax_id": organism.get("taxid"),
                "map_location": raw.get("maplocation"),
                "source_url": f"https://www.ncbi.nlm.nih.gov/gene/{gene_id}",
                "metadata_only": True,
            },
        )

    @staticmethod
    def _parse_date(value: Any) -> datetime | None:
        if not isinstance(value, str) or not value:
            return None
        try:
            return datetime.strptime(value, "%Y/%m/%d")
        except ValueError:
            return None
