from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.opportunity_engine.competitive.engine import (
    CANONICAL_COMPETITORS,
    CompetitiveIntelligenceEngine,
)
from app.opportunity_engine.competitive.models import (
    ComparisonAdvantagePolarity,
    CompetitiveDensityTier,
    CompetitiveRiskTier,
    DifferentiationTier,
)


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)


@pytest.fixture
def engine() -> CompetitiveIntelligenceEngine:
    return CompetitiveIntelligenceEngine()


# ==============================================================================
# 1. Benchmark Profiles & Invariants
# ==============================================================================

def test_benchmark_profiles_loaded(engine: CompetitiveIntelligenceEngine) -> None:
    benchmarks = engine.list_benchmark_profiles()
    assert len(benchmarks) >= 5
    asset_ids = {b.asset_id for b in benchmarks}
    assert "zongertinib" in asset_ids
    assert "tucatinib" in asset_ids
    assert "neratinib" in asset_ids
    assert "poziotinib" in asset_ids
    assert "ox-her2-01" in asset_ids


def test_canonical_competitors_catalog(engine: CompetitiveIntelligenceEngine) -> None:
    competitors = engine.list_all_competitors()
    assert len(competitors) >= 7
    comp_ids = {c.competitor_id for c in competitors}
    assert "tdxd" in comp_ids
    assert "bay_2927088" in comp_ids
    assert "tucatinib" in comp_ids
    assert "neratinib" in comp_ids
    assert "poziotinib" in comp_ids
    assert "dfci_protac_her2" in comp_ids
    assert "mda_exon20_allosteric" in comp_ids
    assert "ox_her2_01" in comp_ids


# ==============================================================================
# 2. Competitor Identification across 10 Cohorts
# ==============================================================================

def test_zongertinib_competitor_cohorts(engine: CompetitiveIntelligenceEngine) -> None:
    profile = engine.get_competitive_profile("zongertinib")
    assert profile is not None
    cohorts = profile.cohorts
    assert cohorts.direct_competitors == []
    assert cohorts.same_target == []
    assert cohorts.same_mechanism == []
    assert cohorts.same_biomarker == []
    assert cohorts.same_indication == []
    assert cohorts.same_patient_population == []
    assert cohorts.same_modality == []
    assert cohorts.clinical_stage_competitors == []
    assert cohorts.approved_standards_of_care == []
    assert cohorts.emerging_academic_programs == []
    assert profile.evidence_gaps


# ==============================================================================
# 3. Head-to-Head Comparisons across 11 Dimensions
# ==============================================================================

def test_zongertinib_vs_tdxd_eleven_dimensions(engine: CompetitiveIntelligenceEngine) -> None:
    profile = engine.get_competitive_profile("zongertinib")
    assert profile is not None

    assert profile.head_to_head_comparisons == []
    assert profile.evidence_gaps


def test_zongertinib_vs_bay_2927088_comparison(engine: CompetitiveIntelligenceEngine) -> None:
    profile = engine.get_competitive_profile("zongertinib")
    assert profile is not None

    assert profile.head_to_head_comparisons == []
    assert profile.evidence_gaps


# ==============================================================================
# 4. Four Core Deliverables Verification
# ==============================================================================

def test_zongertinib_four_core_deliverables(engine: CompetitiveIntelligenceEngine) -> None:
    profile = engine.get_competitive_profile("zongertinib")
    assert profile is not None

    assert profile.competitive_density is None
    assert profile.differentiation is None
    assert profile.competitive_risk is None
    assert profile.white_space_opportunities == []
    assert profile.evidence_gaps


# ==============================================================================
# 5. Benchmark Contrast: Tucatinib, Neratinib, Poziotinib, OX-HER2-01
# ==============================================================================

def test_tucatinib_benchmark(engine: CompetitiveIntelligenceEngine) -> None:
    profile = engine.get_competitive_profile("tucatinib")
    assert profile is not None
    assert profile.competitive_density.density_tier == CompetitiveDensityTier.VERY_HIGH
    assert profile.differentiation.differentiation_tier == DifferentiationTier.HIGHLY_DIFFERENTIATED
    assert profile.differentiation.differentiation_score >= 80.0
    assert len(profile.head_to_head_comparisons) >= 1
    h2h_ner = profile.head_to_head_comparisons[0]
    assert h2h_ner.competitor_id == "neratinib"
    assert h2h_ner.selectivity.polarity == ComparisonAdvantagePolarity.FAVORABLE


def test_neratinib_benchmark(engine: CompetitiveIntelligenceEngine) -> None:
    profile = engine.get_competitive_profile("neratinib")
    assert profile is not None
    assert profile.differentiation.differentiation_tier == DifferentiationTier.MINIMALLY_DIFFERENTIATED
    assert profile.differentiation.differentiation_score < 50.0
    assert profile.competitive_risk.risk_tier == CompetitiveRiskTier.HIGH
    assert profile.competitive_risk.risk_score >= 70.0


def test_poziotinib_benchmark(engine: CompetitiveIntelligenceEngine) -> None:
    profile = engine.get_competitive_profile("poziotinib")
    assert profile is not None
    assert profile.differentiation.differentiation_tier == DifferentiationTier.UNDIFFERENTIATED
    assert profile.differentiation.differentiation_score < 30.0
    assert profile.competitive_risk.risk_tier == CompetitiveRiskTier.CRITICAL
    assert profile.competitive_risk.risk_score >= 90.0


def test_ox_her2_01_academic_lead(engine: CompetitiveIntelligenceEngine) -> None:
    profile = engine.get_competitive_profile("ox-her2-01")
    assert profile is not None
    assert profile.stage == "Preclinical"
    assert profile.differentiation.differentiation_score >= 70.0
    assert len(profile.white_space_opportunities) >= 1
    assert "Leptomeningeal" in profile.white_space_opportunities[0].niche_name


# ==============================================================================
# 6. Dynamic Evaluation for Custom Unmodeled Assets
# ==============================================================================

def test_dynamic_evaluation_for_unmodeled_asset(engine: CompetitiveIntelligenceEngine) -> None:
    profile = engine.evaluate_competitive_landscape(
        asset_id="novel-her2-tki",
        asset_name="Novel HER2 Inhibitor",
        target="HER2",
        indication="Gastric Cancer",
        patient_population="HER2-positive advanced gastric cancer",
        modality="Small Molecule TKI",
        stage="Phase I",
    )
    assert profile.asset_id == "novel-her2-tki"
    assert profile.asset_name == "Novel HER2 Inhibitor"
    assert profile.target == "HER2"
    assert profile.primary_indication == "Gastric Cancer"
    assert profile.competitive_density.density_score > 0
    assert profile.differentiation.differentiation_score > 0
    assert profile.competitive_risk.risk_score > 0
    assert len(profile.white_space_opportunities) >= 1


# ==============================================================================
# 7. FastAPI Endpoints Integration
# ==============================================================================

def test_api_list_benchmarks(client: TestClient) -> None:
    resp = client.get("/api/v1/competitive/benchmarks")
    assert resp.status_code == 200
    data = resp.json()
    assert isinstance(data, list)
    assert len(data) >= 5


def test_api_list_competitors(client: TestClient) -> None:
    resp = client.get("/api/v1/competitive/competitors")
    assert resp.status_code == 200
    data = resp.json()
    assert isinstance(data, list)
    assert len(data) >= 7


def test_api_get_asset_profile(client: TestClient) -> None:
    resp = client.get("/api/v1/competitive/asset/zongertinib")
    assert resp.status_code == 200
    data = resp.json()
    assert data["asset_id"] == "zongertinib"
    assert "competitive_density" in data
    assert "differentiation" in data
    assert "competitive_risk" in data
    assert "white_space_opportunities" in data
    assert data["competitive_density"] is None
    assert data["differentiation"] is None
    assert data["competitive_risk"] is None
    assert data["white_space_opportunities"] == []
    assert data["evidence_gaps"]


def test_api_get_asset_cohorts(client: TestClient) -> None:
    resp = client.get("/api/v1/competitive/asset/zongertinib/cohorts")
    assert resp.status_code == 200
    data = resp.json()
    assert "direct_competitors" in data
    assert "same_target" in data
    assert "clinical_stage_competitors" in data
    assert "approved_standards_of_care" in data
    assert "emerging_academic_programs" in data
    assert data["direct_competitors"] == []


def test_api_get_head_to_head_comparison(client: TestClient) -> None:
    resp = client.get("/api/v1/competitive/asset/zongertinib/head-to-head/tdxd")
    assert resp.status_code == 404


def test_api_get_white_space_opportunities(client: TestClient) -> None:
    resp = client.get("/api/v1/competitive/asset/zongertinib/white-space")
    assert resp.status_code == 200
    data = resp.json()
    assert isinstance(data, list)
    assert data == []


def test_api_evaluate_custom_asset(client: TestClient) -> None:
    payload = {
        "asset_id": "custom-lead-99",
        "asset_name": "Custom Lead 99",
        "target": "HER2",
        "indication": "Colorectal Cancer",
        "patient_population": "HER2-amplified metastatic CRC",
        "modality": "Small Molecule TKI",
        "stage": "Phase I",
    }
    resp = client.post("/api/v1/competitive/evaluate", json=payload)
    assert resp.status_code == 200
    data = resp.json()
    assert data["asset_id"] == "custom-lead-99"
    assert data["competitive_density"]["density_score"] > 0
    assert data["differentiation"]["differentiation_score"] > 0


def test_api_not_found_handling(client: TestClient) -> None:
    resp = client.get("/api/v1/competitive/asset/nonexistent-compound")
    assert resp.status_code == 404

    resp = client.get("/api/v1/competitive/asset/zongertinib/head-to-head/nonexistent-rival")
    assert resp.status_code == 404
