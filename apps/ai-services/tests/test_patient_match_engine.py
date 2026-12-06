from pathlib import Path
from uuid import uuid4
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.opportunity_engine.patient_match import (
    AssetPatientMatchProfile,
    BiomarkerStrategy,
    CandidateAssetMatchRank,
    PatientCohortQuery,
    PatientMatchEngine,
    PatientMatchScenarioResponse,
    PopulationRecommendation,
    PopulationTier,
    POPULATION_INTELLIGENCE_DISCLAIMER,
)


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)


@pytest.fixture
def patient_match_engine() -> PatientMatchEngine:
    return PatientMatchEngine()


# ==============================================================================
# 1. Database Migration & Schema Verification
# ==============================================================================

def test_migration_025_patient_match_ddl_exists() -> None:
    """
    Validates that the PatientMatch intelligence migration file exists and defines
    population profiles and scenario audit tables with indexes.
    """
    migration_file = Path("services/kg/migrations/025_patient_match_intelligence.sql")
    assert migration_file.exists(), "Migration 025_patient_match_intelligence.sql must exist"

    content = migration_file.read_text(encoding="utf-8")
    assert "CREATE TABLE IF NOT EXISTS patient_population_profiles" in content
    assert "CREATE TABLE IF NOT EXISTS patient_match_scenario_audits" in content
    assert "idx_patient_pop_asset" in content
    assert "idx_match_audit_time" in content



# ==============================================================================
# 2. Answering: "Which patients are most likely to benefit from this asset?"
# ==============================================================================

def test_asset_patient_match_answers_who_benefits_most(
    patient_match_engine: PatientMatchEngine,
) -> None:
    """
    Verifies that querying an asset answers:
    'Which patients are most likely to benefit from this asset?'
    yielding supported population boundaries and an unavailable score when no
    validated matching model is present.
    """
    profile = patient_match_engine.get_asset_patient_match("zongertinib")

    assert profile.asset_id == "zongertinib"
    assert "Zongertinib" in profile.asset_name
    assert profile.patient_match_score is None
    assert profile.confidence is None

    # Best Patient Population
    assert profile.best_patient_population.tier == PopulationTier.BEST
    assert "HER2" in profile.best_patient_population.biomarker
    assert profile.best_patient_population.mutation == "HER2 (ERBB2) tyrosine kinase domain activating mutation"
    assert len(profile.best_patient_population.evidence_citations) > 0

    # Secondary Patient Population
    assert profile.secondary_patient_population.tier == PopulationTier.SECONDARY
    assert profile.secondary_patient_population.disease_subtype == "Other solid tumors"

    # Excluded Population
    assert profile.excluded_patient_population.tier == PopulationTier.EXCLUDED
    assert "Wild-type" in profile.excluded_patient_population.name or "EGFR" in profile.excluded_patient_population.description

    # Biomarker Strategy
    assert profile.biomarker_strategy.primary_biomarker is not None
    assert "FDA-authorized" in profile.biomarker_strategy.assay_modality


# ==============================================================================
# 3. Evaluation of All 12 Required Input Dimensions
# ==============================================================================

def test_evaluation_across_all_twelve_dimensions(
    patient_match_engine: PatientMatchEngine,
) -> None:
    """
    Verifies explicit evaluation across all 12 dimensions:
    mutation, expression, amplification, protein expression, biomarker,
    disease subtype, prior therapy, resistance state, line of therapy,
    CNS status, clinical evidence, mechanism.
    """
    benchmarks = patient_match_engine.list_benchmark_profiles()
    assert len(benchmarks) >= 5

    for profile in benchmarks:
        best_pop = profile.best_patient_population

        # 1. mutation
        assert best_pop.mutation is not None
        # 2-4. Keep unsupported zongertinib subgroups unavailable.
        if profile.asset_id == "zongertinib":
            assert best_pop.expression is None
            assert best_pop.amplification is None
            assert best_pop.protein_expression is None
        else:
            assert best_pop.expression is not None
            assert best_pop.amplification is not None
            assert best_pop.protein_expression is not None
        # 5. biomarker
        assert best_pop.biomarker is not None and len(best_pop.biomarker) > 0
        # 6. disease subtype
        assert best_pop.disease_subtype is not None and len(best_pop.disease_subtype) > 0
        # 7. prior therapy
        assert isinstance(best_pop.prior_therapy, list)
        # 8. Resistance state
        if profile.asset_id == "zongertinib":
            assert best_pop.resistance_state is None
        else:
            assert best_pop.resistance_state is not None
        # 9. line of therapy
        assert best_pop.line_of_therapy is not None and len(best_pop.line_of_therapy) > 0
        # 10. CNS status
        assert best_pop.cns_status is not None and len(best_pop.cns_status) > 0
        # 11. clinical evidence
        assert len(best_pop.evidence_citations) > 0 or len(best_pop.evidence_summary) > 0
        # 12. mechanism
        assert profile.mechanism is not None and len(profile.mechanism) > 0


# ==============================================================================
# 4. Excluded / Low-Likelihood Populations
# ==============================================================================

def test_excluded_low_likelihood_populations_with_evidence(
    patient_match_engine: PatientMatchEngine,
) -> None:
    """
    Verifies that excluded/low-likelihood populations are clearly identified
    with clinical and mechanistic rationale (toxicity, lack of target, resistance).
    """
    # Tucatinib excludes HER2-negative / non-amplified tumors lacking HER2 overexpression
    tuc = patient_match_engine.get_asset_patient_match("tucatinib")
    assert tuc.excluded_patient_population.tier == PopulationTier.EXCLUDED
    assert "non-amplified" in tuc.excluded_patient_population.name.lower() or "lacking her2 gene amplification" in tuc.excluded_patient_population.description.lower()


    # Poziotinib excludes frail or unselected patients due to non-selective EGFR toxicity
    poz = patient_match_engine.get_asset_patient_match("poziotinib")
    assert poz.excluded_patient_population.tier == PopulationTier.EXCLUDED
    assert "toxicit" in poz.excluded_patient_population.name.lower() or "dose interruptions" in poz.excluded_patient_population.description.lower()


    # Neratinib excludes patients unable to comply with loperamide prophylaxis due to severe diarrhea
    ner = patient_match_engine.get_asset_patient_match("neratinib")
    assert ner.excluded_patient_population.tier == PopulationTier.EXCLUDED
    assert "diarrhea" in ner.excluded_patient_population.description.lower() or "gastrointestinal" in ner.excluded_patient_population.description.lower()


# ==============================================================================
# 5. Biomarker Strategy & Diagnostic Feasibility
# ==============================================================================

def test_biomarker_strategy_and_companion_diagnostics(
    patient_match_engine: PatientMatchEngine,
) -> None:
    """
    Verifies biomarker strategy includes companion diagnostic requirements,
    assay modality, and stratification hypothesis.
    """
    profile = patient_match_engine.get_asset_patient_match("zongertinib")
    strat = profile.biomarker_strategy

    assert "ERBB2" in strat.primary_biomarker or "HER2" in strat.primary_biomarker
    assert "FDA-authorized" in strat.assay_modality
    assert len(strat.stratification_hypothesis) > 0
    assert "FDA-authorized" in strat.feasibility
    assert strat.co_testing_requirements == []


# ==============================================================================
# 6. Specific Cohort Scenario: ER+/HER2-mutant mBC post-CDK4/6 progression
# ==============================================================================

def test_er_plus_her2_mutant_post_cdk46_progression_scenario(
    patient_match_engine: PatientMatchEngine,
) -> None:
    """
    Profile concordance ranks the supplied cohort and preserves source evidence
    without generating a treatment-combination recommendation.
    """
    query = PatientCohortQuery(
        disease_subtype="HR+/HER2-non-amplified Metastatic Breast Cancer",
        mutation="HER2 L755S / V777L activating kinase domain mutations",
        expression="ER-positive (Allred 8), PR-positive",
        amplification="HER2 non-amplified (FISH ratio 1.2, IHC 1+)",
        protein_expression="HER2 IHC 1+",
        biomarker="ER+/HER2-mutant (non-amplified)",
        prior_therapy=["CDK4/6 inhibitor (palbociclib)", "Letrozole"],
        resistance_state="Acquired endocrine & CDK4/6 resistance via ERBB2 kinase mutation",
        line_of_therapy="2L+ Metastatic",
        cns_status="High risk for CNS progression",
    )

    scenario_res = patient_match_engine.match_cohort_scenario(query)

    assert scenario_res.query.biomarker == "ER+/HER2-mutant (non-amplified)"
    assert scenario_res.best_matched_asset.asset_id != "zongertinib"

    # Verify ranked candidates
    candidate_ids = [c.asset_id for c in scenario_res.ranked_candidates]
    assert "neratinib" in candidate_ids
    assert "tucatinib" in candidate_ids
    assert "zongertinib" in candidate_ids

    top_cand = scenario_res.ranked_candidates[0]
    assert top_cand.rank == 1
    assert top_cand.recommended_combination is None
    assert len(top_cand.evidence_citations) > 0



# ==============================================================================
# 7. Regulatory & Safety Invariant: Population Intelligence Disclaimer
# ==============================================================================

def test_mandatory_regulatory_disclaimer_present(
    patient_match_engine: PatientMatchEngine,
) -> None:
    """
    Verifies invariant:
    'Do not make patient-specific medical recommendations. This is drug-development population intelligence.'
    """
    profile = patient_match_engine.get_asset_patient_match("tucatinib")
    assert profile.disclaimer == POPULATION_INTELLIGENCE_DISCLAIMER
    assert "Do not make patient-specific medical recommendations" in profile.disclaimer
    assert "drug-development population intelligence" in profile.disclaimer

    scenario_res = patient_match_engine.match_cohort_scenario(PatientCohortQuery())
    assert scenario_res.disclaimer == POPULATION_INTELLIGENCE_DISCLAIMER
    assert "Do not make patient-specific medical recommendations" in scenario_res.disclaimer


# ==============================================================================
# 8. FastAPI Endpoints Integration
# ==============================================================================

def test_fastapi_patient_match_benchmarks(client: TestClient) -> None:
    response = client.get("/api/v1/patient-match/benchmarks")
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)
    assert len(data) >= 5
    asset_ids = {d["asset_id"] for d in data}
    assert "zongertinib" in asset_ids
    assert "tucatinib" in asset_ids
    assert "neratinib" in asset_ids
    assert "poziotinib" in asset_ids
    assert "ox-her2-01" in asset_ids


def test_fastapi_patient_match_asset_by_id(client: TestClient) -> None:
    response = client.get("/api/v1/patient-match/asset/zongertinib")
    assert response.status_code == 200
    data = response.json()
    assert data["asset_id"] == "zongertinib"
    assert data["best_patient_population"]["tier"] == "BEST_PATIENT_POPULATION"
    assert data["secondary_patient_population"]["tier"] == "SECONDARY_PATIENT_POPULATION"
    assert data["excluded_patient_population"]["tier"] == "EXCLUDED_LOW_LIKELIHOOD_POPULATION"
    assert data["patient_match_score"] is None
    assert POPULATION_INTELLIGENCE_DISCLAIMER in data["disclaimer"]


def test_fastapi_patient_match_unregistered_asset_is_not_synthesized(
    client: TestClient,
) -> None:
    response = client.get("/api/v1/patient-match/asset/novel-candidate-99")
    assert response.status_code == 404
    assert "NOT_YET_INGESTED" in response.json()["detail"]


def test_fastapi_patient_match_scenario_endpoint(client: TestClient) -> None:
    payload = {
        "disease_subtype": "ER+/HER2-mutant Metastatic Breast Cancer",
        "mutation": "HER2 L755S kinase domain",
        "expression": "ER+",
        "amplification": "Non-amplified",
        "protein_expression": "ER Allred 8, HER2 1+",
        "biomarker": "ER+/HER2-mutant",
        "prior_therapy": ["CDK4/6 inhibitor (palbociclib)", "Letrozole"],
        "resistance_state": "Post-CDK4/6 progression",
        "line_of_therapy": "2L+",
        "cns_status": "High risk CNS",
    }
    response = client.post("/api/v1/patient-match/scenario", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert len(data["ranked_candidates"]) > 0
    assert data["best_matched_asset"]["asset_id"] != "zongertinib"
    assert data["ranked_candidates"][0]["asset_id"] != "zongertinib"
    assert data["disclaimer"] == POPULATION_INTELLIGENCE_DISCLAIMER


def test_supported_inputs_influence_scores_and_respect_polarity(
    patient_match_engine: PatientMatchEngine,
    client: TestClient,
) -> None:
    base = patient_match_engine.match_cohort_scenario(
        PatientCohortQuery(disease_subtype="HER2-positive breast cancer")
    )
    with_amp = patient_match_engine.match_cohort_scenario(
        PatientCohortQuery(
            disease_subtype="HER2-positive breast cancer",
            amplification="ERBB2 gene amplification (FISH+)",
        )
    )
    with_non_amp = patient_match_engine.match_cohort_scenario(
        PatientCohortQuery(
            disease_subtype="HER2-positive breast cancer",
            amplification="HER2 non-amplified",
        )
    )
    tuc_amp = next(c for c in with_amp.ranked_candidates if c.asset_id == "tucatinib")
    tuc_non_amp = next(c for c in with_non_amp.ranked_candidates if c.asset_id == "tucatinib")
    assert tuc_amp.match_score > tuc_non_amp.match_score
    assert any(c.startswith("Amplification:") for c in tuc_amp.matched_criteria)
    assert any(c.startswith("Amplification:") for c in tuc_non_amp.conflicting_criteria)

    # Check expression, protein_expression, line_of_therapy, and cns_status actively affect matched_criteria
    with_details = patient_match_engine.match_cohort_scenario(
        PatientCohortQuery(
            disease_subtype="HER2-positive breast cancer",
            expression="ERBB2 mRNA overexpression",
            protein_expression="IHC 3+",
            line_of_therapy="2L+",
            cns_status="Active brain metastases",
        )
    )
    tuc_details = next(c for c in with_details.ranked_candidates if c.asset_id == "tucatinib")
    zon_details = next(c for c in with_details.ranked_candidates if c.asset_id == "zongertinib")
    assert base.ranked_candidates[0].match_score != tuc_details.match_score
    assert zon_details.score_coverage < 1.0
    assert any("Expression: unavailable in population profile" in item for item in zon_details.not_assessed_criteria)
    joined_matched = " | ".join(tuc_details.matched_criteria)
    assert "Expression:" in joined_matched
    assert "Protein Expression:" in joined_matched
    assert "Line Of Therapy:" in joined_matched
    assert "Cns Status:" in joined_matched

    # Empty scenario payload must fail validation cleanly
    empty_resp = client.post("/api/v1/patient-match/scenario", json={})
    assert empty_resp.status_code == 422

