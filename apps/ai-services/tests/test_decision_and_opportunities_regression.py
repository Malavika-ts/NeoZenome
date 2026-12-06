from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


@pytest.mark.parametrize(
    "asset_id",
    ["zongertinib", "tucatinib", "neratinib", "poziotinib"],
)
def test_canonical_assets_ownership_academic_origin_and_decision_explanations(
    asset_id: str,
) -> None:
    eval_resp = client.get(f"/api/assets/{asset_id}/evaluate")
    assert eval_resp.status_code == 200
    payload = eval_resp.json()

    licensing_data = payload["licensing"]["data"]
    assert licensing_data is not None
    # Corporate pharma assets must never carry corporate R&D labs as academic_origin.
    assert licensing_data["academic_origin"] is None

    decision = payload["decision"]
    why = payload["why"]

    assert decision["score_breakdown"]
    assert decision["score_explanation"]
    assert decision["confidence_provenance"]
    assert why["score_explanation"] == decision["score_explanation"]
    assert why["confidence_provenance"] == decision["confidence_provenance"]
    if decision["score"] == 0.0 and decision["positive_drivers"]:
        assert "clamped to 0.0" in decision["score_explanation"].lower()
        assert "clamped to 0.0" in why["explanation"].lower()


def test_compare_api_does_not_declare_overall_winner_when_requirements_unmet() -> None:
    resp = client.post(
        "/api/compare",
        json={"asset_ids": ["zongertinib", "tucatinib"]},
    )
    assert resp.status_code == 200
    payload = resp.json()
    assert payload["overall_winner_asset_id"] is None
    assert payload["overall_winner_status"] == "REQUIREMENTS_NOT_MET"
    assert "No overall" in payload["overall_comparison_explanation"]
    assert "metric_confidence" in payload["confidence_semantics"]
    assert "comparison_confidence" in payload["confidence_semantics"]
