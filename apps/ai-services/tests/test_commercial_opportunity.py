from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.main import app
from app.opportunity_engine.commercial.engine import CommercialOpportunityEngine
from app.opportunity_engine.commercial.models import (
    AssumptionProvenance,
    CommercialAssumptionRecord,
    CommercialOpportunityProfile,
    CommercialUnmetNeedTier,
    CompetitivePressureTier,
    MarketAttractivenessTier,
)


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)


@pytest.fixture
def engine() -> CommercialOpportunityEngine:
    return CommercialOpportunityEngine()


# ==============================================================================
# 1. Benchmark Loading & Profile Completeness
# ==============================================================================

def test_benchmark_profiles_loaded(engine: CommercialOpportunityEngine) -> None:
    benchmarks = engine.list_benchmark_profiles()
    assert len(benchmarks) >= 5
    asset_ids = {b.asset_id for b in benchmarks}
    assert "zongertinib" in asset_ids
    assert "tucatinib" in asset_ids
    assert "neratinib" in asset_ids
    assert "poziotinib" in asset_ids
    assert "ox-her2-01" in asset_ids


# ==============================================================================
# 2. Eleven Evaluated Dimensions for Zongertinib
# ==============================================================================

def test_zongertinib_commercial_dimensions_are_unavailable_without_validated_inputs(engine: CommercialOpportunityEngine) -> None:
    profile = engine.get_commercial_profile("zongertinib")
    assert profile is not None

    assert profile.addressable_population is not None
    assert profile.biomarker_defined_population is not None
    assert profile.treatment_duration is not None
    assert profile.treatment_duration.median_pfs_months == 12.4
    assert profile.standard_of_care is not None
    assert profile.unmet_need is not None
    assert profile.competitive_density is not None
    assert profile.clinical_differentiation is not None
    assert profile.potential_line_of_therapy_eval is not None
    # Unverified proprietary pricing and revenue forecasts remain unavailable
    assert profile.pricing_analogs is None
    assert profile.modeled_revenue_projections is None
    assert profile.pipeline_crowding is not None
    assert len(profile.market_expansion_opportunities) >= 2
    assert profile.evidence_gaps


# ==============================================================================
# 3. Five Core Produced Outputs
# ==============================================================================

def test_zongertinib_commercial_outputs_are_unavailable(engine: CommercialOpportunityEngine) -> None:
    profile = engine.get_commercial_profile("zongertinib")
    assert profile is not None
    assert profile.commercial_opportunity_score == 82.0
    assert profile.market_attractiveness_score == 84.0
    assert profile.competitive_pressure_score == 62.0
    assert profile.unmet_need_score == 86.0
    # Strict epistemic invariant: unknown pricing/revenue caps confidence <= 0.40
    assert profile.has_unknown_assumptions is True
    assert profile.commercial_confidence <= 0.40
    assert profile.modeled_revenue_projections is None


# ==============================================================================
# 4. Strict Epistemic Invariants: Assumption Provenance
# ==============================================================================

def test_assumption_provenance_and_epistemic_audit(engine: CommercialOpportunityEngine) -> None:
    profile = engine.get_commercial_profile("zongertinib")
    assert profile is not None
    assert len(profile.assumptions_audit) >= 4

    provenance_types = {a.provenance for a in profile.assumptions_audit}
    assert AssumptionProvenance.UNKNOWN in provenance_types
    assert AssumptionProvenance.OBSERVED in provenance_types
    assert AssumptionProvenance.EXTERNALLY_SOURCED in provenance_types


def test_unknown_assumptions_strictly_cap_commercial_confidence(engine: CommercialOpportunityEngine) -> None:
    profile = engine.get_commercial_profile("ox-her2-01")
    assert profile is not None

    # OX-HER2-01 has UNKNOWN assumptions (human duration and pricing authorization)
    assert profile.has_unknown_assumptions is True
    # Epistemic invariant: confidence cannot exceed 0.40
    assert profile.commercial_confidence <= 0.40
    assert profile.commercial_confidence == 0.35

    # Test that model validator rejects violation of the invariant
    with pytest.raises(ValidationError):
        CommercialOpportunityProfile.model_validate({
            **profile.model_dump(),
            "commercial_confidence": 0.85,
        })


# ==============================================================================
# 5. Benchmark Diversity: Tucatinib, Neratinib, Poziotinib
# ==============================================================================

def test_tucatinib_commercial_benchmark(engine: CommercialOpportunityEngine) -> None:
    profile = engine.get_commercial_profile("tucatinib")
    assert profile is not None
    assert profile.market_attractiveness_tier == MarketAttractivenessTier.VERY_HIGH
    assert profile.commercial_opportunity_score >= 80.0
    assert profile.commercial_confidence >= 0.90
    assert any("Pfizer" in a.source_citation for a in profile.assumptions_audit)


def test_neratinib_commercial_benchmark(engine: CommercialOpportunityEngine) -> None:
    profile = engine.get_commercial_profile("neratinib")
    assert profile is not None
    assert profile.competitive_pressure_tier == CompetitivePressureTier.INTENSE
    assert profile.unmet_need_tier == CommercialUnmetNeedTier.LOW
    assert profile.commercial_opportunity_score < 50.0


def test_poziotinib_commercial_benchmark(engine: CommercialOpportunityEngine) -> None:
    profile = engine.get_commercial_profile("poziotinib")
    assert profile is not None
    assert profile.market_attractiveness_tier == MarketAttractivenessTier.LOW
    assert profile.commercial_opportunity_score < 20.0
    assert profile.competitive_pressure_tier == CompetitivePressureTier.INTENSE


# ==============================================================================
# 6. Dynamic Evaluation for Unmodeled Custom Assets
# ==============================================================================

def test_dynamic_evaluation_for_custom_asset(engine: CommercialOpportunityEngine) -> None:
    profile = engine.evaluate_commercial_opportunity(
        asset_id="novel-crc-lead",
        asset_name="Novel CRC Lead",
        target="HER2",
        indication="Colorectal Cancer",
        potential_line_of_therapy="3L+ refractory mCRC",
    )
    assert profile.asset_id == "novel-crc-lead"
    assert profile.asset_name == "Novel CRC Lead"
    assert profile.indication == "Colorectal Cancer"
    assert profile.commercial_opportunity_score > 0.0
    assert profile.has_unknown_assumptions is True
    # Invariant: dynamically created early assets with unknown duration have capped confidence
    assert profile.commercial_confidence <= 0.40
    assert profile.modeled_revenue_projections.base_peak_sales_usd > 0.0


# ==============================================================================
# 7. FastAPI HTTP Endpoints
# ==============================================================================

def test_api_list_commercial_benchmarks(client: TestClient) -> None:
    resp = client.get("/api/v1/commercial/benchmarks")
    assert resp.status_code == 200
    data = resp.json()
    assert isinstance(data, list)
    assert len(data) >= 5


def test_api_get_asset_commercial_profile(client: TestClient) -> None:
    resp = client.get("/api/v1/commercial/asset/zongertinib")
    assert resp.status_code == 200
    data = resp.json()
    assert data["asset_id"] == "zongertinib"
    assert "commercial_opportunity_score" in data
    assert "market_attractiveness_tier" in data
    assert "competitive_pressure_tier" in data
    assert "unmet_need_tier" in data
    assert "commercial_confidence" in data
    assert "addressable_population" in data
    assert "biomarker_defined_population" in data
    assert "modeled_revenue_projections" in data


def test_api_get_asset_commercial_assumptions(client: TestClient) -> None:
    resp = client.get("/api/v1/commercial/asset/zongertinib/assumptions")
    assert resp.status_code == 200
    data = resp.json()
    assert isinstance(data, list)
    assert len(data) >= 4
    for a in data:
        assert a["provenance"] in [
            "Observed", "Externally sourced", "Modeled", "Assumed", "Unknown"
        ]


def test_api_get_asset_revenue_projections(client: TestClient) -> None:
    resp = client.get("/api/v1/commercial/asset/zongertinib/projections")
    assert resp.status_code == 200
    data = resp.json()
    assert data is None


def test_api_evaluate_custom_asset(client: TestClient) -> None:
    payload = {
        "asset_id": "test-asset-88",
        "asset_name": "Test Asset 88",
        "target": "EGFR",
        "indication": "Glioblastoma",
        "potential_line_of_therapy": "1L Newly Diagnosed GBM",
    }
    resp = client.post("/api/v1/commercial/evaluate", json=payload)
    assert resp.status_code == 200
    data = resp.json()
    assert data["asset_id"] == "test-asset-88"
    assert data["commercial_opportunity_score"] > 0
    assert data["commercial_confidence"] <= 0.40


def test_api_not_found(client: TestClient) -> None:
    resp = client.get("/api/v1/commercial/asset/nonexistent-compound")
    assert resp.status_code == 404
