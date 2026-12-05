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
