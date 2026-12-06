from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def test_discover_her2_mutant_clinical_evidence_and_cns_activity():
    response = client.post(
        "/api/discover",
        json={"query": "HER2-mutant oncology assets with clinical evidence and CNS activity"},
    )
    assert response.status_code == 200
    payload = response.json()

    filter_fields = {(f["field"], f["value"]) for f in payload["filters"]}
    assert ("target", "HER2") in filter_fields
    assert ("biomarker", "HER2 mutation") in filter_fields
    assert ("clinical_evidence", True) in filter_fields
    assert ("cns_active", True) in filter_fields

    candidate_ids = [item["asset_id"] for item in payload["candidates"]]
    assert "zongertinib" in candidate_ids
    assert "poziotinib" not in candidate_ids
    assert "tucatinib" not in candidate_ids
    assert "neratinib" not in candidate_ids

    excluded_ids = {item["asset_id"]: item for item in payload["excluded_candidates"]}
    assert "tucatinib" in excluded_ids
    assert any(
        "biomarker" in r.lower() or "her2 mutation" in r.lower()
        for r in excluded_ids["tucatinib"]["failed_reasons"]
    )
    assert "poziotinib" in excluded_ids
    assert any("cns" in r.lower() for r in excluded_ids["poziotinib"]["failed_reasons"])

    zongertinib = next(item for item in payload["candidates"] if item["asset_id"] == "zongertinib")
    assert zongertinib["clinical_evidence_status"] == "AVAILABLE"
    assert "47% confirmed intracranial ORR" in zongertinib["attributes"]["measured_cns_activity"]
    assert "UNAVAILABLE" in zongertinib["attributes"]["predicted_cns_potential"]
    assert "TKD activating mutations" in zongertinib["attributes"]["biomarker_profile"]


def test_discover_her2_positive_breast_cancer_brain_metastases():
    response = client.post(
        "/api/discover",
        json={"query": "HER2-positive breast cancer with brain metastases"},
    )
    assert response.status_code == 200
    payload = response.json()

    filter_fields = {(f["field"], f["value"]) for f in payload["filters"]}
    assert ("biomarker", "HER2-positive") in filter_fields
    assert ("disease", "Breast Cancer") in filter_fields
    assert ("cns_active", True) in filter_fields

    candidate_ids = [item["asset_id"] for item in payload["candidates"]]
    assert candidate_ids == ["tucatinib"]

    tucatinib = payload["candidates"][0]
    assert "HER2-positive" in tucatinib["attributes"]["biomarker_profile"]
    assert "predicted_cns_potential" in tucatinib["attributes"]
    assert "measured_cns_activity" in tucatinib["attributes"]
    assert "cns_exposure" in tucatinib["attributes"]

    excluded = {item["asset_id"]: item for item in payload["excluded_candidates"]}
    assert "zongertinib" in excluded
    assert "neratinib" in excluded


def test_discover_her2_exon_20_insertion_nsclc():
    response = client.post(
        "/api/discover",
        json={"query": "HER2 exon 20 insertion NSCLC"},
    )
    assert response.status_code == 200
    payload = response.json()

    filter_fields = {(f["field"], f["value"]) for f in payload["filters"]}
    assert ("mutation", "Exon 20 insertion") in filter_fields
    assert ("biomarker", "HER2 mutation") in filter_fields
    assert ("disease", "Non-Small Cell Lung Cancer") in filter_fields

    candidate_ids = [item["asset_id"] for item in payload["candidates"]]
    assert "zongertinib" in candidate_ids
    assert "poziotinib" in candidate_ids
    assert "tucatinib" not in candidate_ids


def test_discover_her2_amplification_distinguished_from_mutation():
    response = client.post(
        "/api/discover",
        json={"query": "HER2 amplification oncology assets"},
    )
    assert response.status_code == 200
    payload = response.json()

    assert ("biomarker", "HER2 amplification") in {
        (f["field"], f["value"]) for f in payload["filters"]
    }
    candidate_ids = [item["asset_id"] for item in payload["candidates"]]
    assert "tucatinib" in candidate_ids
    assert "neratinib" in candidate_ids
    assert "zongertinib" not in candidate_ids

    excluded = {item["asset_id"]: item for item in payload["excluded_candidates"]}
    assert "zongertinib" in excluded
    assert any(
        "HER2 amplification" in reason
        for reason in excluded["zongertinib"]["failed_reasons"]
    )


def test_discover_her2_expression_distinguished_from_mutation():
    response = client.post(
        "/api/discover",
        json={"query": "HER2 expression breast cancer"},
    )
    assert response.status_code == 200
    payload = response.json()

    assert ("biomarker", "HER2 expression") in {
        (f["field"], f["value"]) for f in payload["filters"]
    }
    candidate_ids = [item["asset_id"] for item in payload["candidates"]]
    assert "tucatinib" in candidate_ids
    assert "neratinib" in candidate_ids
    assert "zongertinib" not in candidate_ids


def test_discover_conflicting_and_unsupported_criteria():
    unsupported_resp = client.post(
        "/api/discover",
        json={"query": "HER2 assets sorted by IC50 potency with orphan drug designation"},
    )
    assert unsupported_resp.status_code == 200
    unsupported_payload = unsupported_resp.json()
    assert len(unsupported_payload["unsupported_criteria"]) >= 1
    assert any(
        "unsupported query criterion" in u.lower()
        for u in unsupported_payload["unknowns"]
    )

    conflict_resp = client.post(
        "/api/discover",
        json={"query": "HER2-mutant Phase 1 approved asset"},
    )
    assert conflict_resp.status_code == 200
    conflict_payload = conflict_resp.json()
    assert len(conflict_payload["conflicts"]) >= 1
    assert conflict_payload["candidates"] == []
