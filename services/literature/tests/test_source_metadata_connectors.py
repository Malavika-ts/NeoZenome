from __future__ import annotations

from typing import Any

import pytest

from app.connectors.crossref import CrossrefConnector
from app.connectors.europe_pmc import EuropePMCConnector
from app.connectors.fda_label import FDALabelConnector
from app.connectors.ncbi_gene import NCBIGeneConnector
from app.connectors.pubmed import PubMedConnector


class _Response:
    status_code = 200

    def __init__(self, payload: dict[str, Any]) -> None:
        self.payload = payload

    def json(self) -> dict[str, Any]:
        return self.payload


class _FakeClient:
    def __init__(self, payloads: list[dict[str, Any]]) -> None:
        self.payloads = payloads
        self.calls: list[tuple[str, dict[str, Any] | None]] = []

    async def get(self, path: str, params: dict[str, Any] | None = None) -> _Response:
        self.calls.append((path, params))
        return _Response(self.payloads.pop(0))


@pytest.mark.asyncio
async def test_pubmed_connector_uses_esummary_and_does_not_fetch_abstracts():
    connector = PubMedConnector()
    connector.client = _FakeClient([
        {"esearchresult": {"count": "1", "idlist": ["40729299"]}},
        {"result": {
            "uids": ["40729299"],
            "40729299": {
                "uid": "40729299",
                "title": "Metadata only publication",
                "pubdate": "2024 Sep 14",
                "fulljournalname": "Reports",
                "authors": [{"name": "Example Author"}],
                "articleids": [{"idtype": "doi", "value": "10.1/example"}],
                "pubtype": ["Journal Article"],
            },
        }},
    ])

    result = await connector.fetch_records("PMID:40729299", page_size=1)

    assert result.items[0].source_id == "40729299"
    assert result.items[0].doi == "10.1/example"
    assert result.items[0].abstract is None
    assert result.items[0].extra["publication_date_source"] == "2024 Sep 14"
    assert [call[0] for call in connector.client.calls] == ["esearch.fcgi", "esummary.fcgi"]


@pytest.mark.asyncio
async def test_europe_pmc_connector_returns_metadata_and_preserves_cursor():
    connector = EuropePMCConnector()
    client = _FakeClient([{
        "resultList": {"result": [{
            "id": "40729299",
            "source": "MED",
            "pmid": "40729299",
            "title": "Metadata-only record",
            "authorString": "Author One, Author Two",
            "firstPublicationDate": "2024-09-14",
            "journalTitle": "Reports",
            "doi": "10.1/example",
            "license": "CC BY",
        }]},
        "nextCursorMark": "cursor-2",
    }])
    connector.client = client

    result = await connector.fetch_records("EXT_ID:40729299", page_size=1)

    assert result.items[0].abstract is None
    assert result.items[0].extra["pmid"] == "40729299"
    assert result.items[0].extra["licence"] == "CC BY"
    assert result.next_page_token == "cursor-2"
    assert client.calls[0][1]["resultType"] == "lite"


@pytest.mark.asyncio
async def test_crossref_connector_does_not_invent_full_date_from_year_only():
    connector = CrossrefConnector()
    client = _FakeClient([{
        "message": {
            "total-results": 1,
            "items": [{
                "DOI": "10.1/example",
                "title": ["Metadata record"],
                "author": [{"given": "A", "family": "Person"}],
                "published-print": {"date-parts": [[2024]]},
                "container-title": ["Journal"],
                "URL": "https://doi.org/10.1/example",
            }],
        },
    }])
    connector.client = client

    result = await connector.fetch_records("10.1/example", page_size=1)

    assert result.items[0].source_id == "10.1/example"
    assert result.items[0].published_date is None
    assert result.items[0].abstract is None
    assert result.next_page_token is None


@pytest.mark.asyncio
async def test_ncbi_gene_connector_uses_official_gene_identifier():
    connector = NCBIGeneConnector()
    client = _FakeClient([
        {"esearchresult": {"count": "1", "idlist": ["2064"]}},
        {"result": {
            "uids": ["2064"],
            "2064": {
                "uid": "2064",
                "name": "ERBB2",
                "description": "erb-b2 receptor tyrosine kinase 2",
                "summary": "NCBI summary",
                "organism": {"scientificname": "Homo sapiens", "taxid": 9606},
                "updatedate": "2026/01/02",
            },
        }},
    ])
    connector.client = client

    result = await connector.fetch_records("ERBB2[Symbol] AND Homo sapiens[Organism]", page_size=1)

    assert result.items[0].source_id == "2064"
    assert result.items[0].extra["symbol"] == "ERBB2"
    assert result.items[0].extra["tax_id"] == 9606
    assert result.items[0].url == "https://www.ncbi.nlm.nih.gov/gene/2064"


@pytest.mark.asyncio
async def test_fda_label_connector_extracts_label_metadata_without_full_text():
    connector = FDALabelConnector()
    client = _FakeClient([{
        "meta": {"results": {"total": 1}},
        "results": [{
            "set_id": "example-set",
            "effective_time": "20240115",
            "openfda": {
                "brand_name": ["HERCEPTIN"],
                "generic_name": ["TRASTUZUMAB"],
                "application_number": ["BLA103792"],
                "substance_name": ["TRASTUZUMAB"],
                "manufacturer_name": ["Example manufacturer"],
            },
        }],
    }])
    connector.client = client

    result = await connector.fetch_records("Herceptin", page_size=1)

    assert result.items[0].source_id == "example-set"
    assert result.items[0].extra["application_number"] == "BLA103792"
    assert result.items[0].extra["metadata_only"] is True
    assert "indications_and_usage" not in result.items[0].extra
