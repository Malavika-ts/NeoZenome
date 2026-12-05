from uuid import UUID

from fastapi.testclient import TestClient

from app.main import app


def test_evidence_api_uses_the_requested_assets_evidence_mapping(
    monkeypatch,
) -> None:
    requested_asset_ids = []

    class EvidenceServiceStub:
        def get_asset_evidence(self, asset_id, cutoff_date=None):
            requested_asset_ids.append(asset_id)
            return []

    monkeypatch.setattr(
        "app.opportunity_engine.evidence.service.EvidenceService",
        EvidenceServiceStub,
    )
    response = TestClient(app).get(
        "/api/v1/decision/assets/tucatinib/evidence"
    )

    assert response.status_code == 200
    assert requested_asset_ids == [
        UUID("44444444-4444-4444-4444-444444444444")
    ]


def test_evidence_api_marks_registered_asset_without_mapping_not_yet_ingested(
    monkeypatch,
) -> None:
    monkeypatch.setattr(
        "app.opportunity_engine.api.get_fixture_asset",
        lambda asset_id: object(),
    )
    response = TestClient(app).get(
        "/api/v1/decision/assets/ox-her2-01/evidence"
    )

    assert response.status_code == 404
    assert "NOT_YET_INGESTED" in response.json()["detail"]


def test_evidence_api_rejects_unregistered_asset() -> None:
    response = TestClient(app).get(
        "/api/v1/decision/assets/novel-candidate-99/evidence"
    )

    assert response.status_code == 404
    assert "not registered" in response.json()["detail"]


def test_provenance_api_does_not_return_another_assets_graph() -> None:
    response = TestClient(app).get(
        "/api/v1/decision/assets/tucatinib/provenance/graph"
    )

    assert response.status_code == 404
    assert "NOT_YET_INGESTED" in response.json()["detail"]


def test_all_fixture_unknown_categories_match_schema() -> None:
    from typing import get_args
    from app.opportunity_engine.data.fixtures import ALL_FIXTURES
    from app.opportunity_engine.domain.schemas import AssetIntelligence, UnknownFactor

    allowed_categories = set(get_args(UnknownFactor.model_fields["category"].annotation))
    assert "Confirmatory / CNS PK" in allowed_categories
    assert "Clinical Dosing" in allowed_categories
    assert "CNS / Pharmacokinetics" in allowed_categories

    for asset_id, asset in ALL_FIXTURES.items():
        validated = AssetIntelligence.model_validate(asset.model_dump())
        for factor in validated.unknowns:
            assert factor.category in allowed_categories, (asset_id, factor.category)


def test_discover_preserves_all_poziotinib_supporting_and_contradicting_evidence() -> None:
    response = TestClient(app).post("/api/discover", json={"query": "poziotinib"})
    assert response.status_code == 200
    payload = response.json()
    cand = next(item for item in payload["candidates"] if item["asset_id"] == "poziotinib")

    assert cand["attributes"]["stage"] == "Terminated"
    assert cand["evidence_status"] == "AVAILABLE"
    assert cand["confidence"] is None
    assert cand["confidence_status"] == "UNKNOWN_UNCALIBRATED"

    citations = [ev["source_citation"] for ev in cand["evidence"]]
    supporting = [c for c in citations if c.startswith("[SUPPORTING]")]
    contradicting = [c for c in citations if c.startswith("[CONTRADICTING]")]
    assert len(supporting) == 4
    assert len(contradicting) == 2
    assert len(cand["evidence"]) == 6
    assert all(ev.get("source_url") for ev in cand["evidence"])

