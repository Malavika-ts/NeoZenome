from datetime import date
from pathlib import Path
from uuid import UUID, uuid4
import pytest
from starlette.testclient import TestClient

from app.main import app
from app.opportunity_engine.domain.canonical_model import (
    EvidencePolarity,
    ScientificEvidenceState,
    StrategicAction,
)
from app.opportunity_engine.evidence import (
    DerivedFeature,
    Evidence,
    EvidenceCitation,
    EvidenceClaim,
    EvidenceConfidence,
    EvidenceExtraction,
    EvidenceLineageEngine,
    EvidenceLineageGraph,
    EvidenceObservation,
    EvidenceQuality,
    EvidenceRelationship,
    EvidenceService,
    EvidenceSource,
    EvidenceTemporalScope,
    ExtractionMethod,
    LineageStep,
    ModelOutput,
    OrphanedScoreError,
    ProspectiveOrRetrospective,
    QualityGrade,
    RiskOfBias,
    SourceType,
)


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)


def test_demo_evidence_is_not_loaded_by_default() -> None:
    service = EvidenceService()
    asset_id = UUID("33333333-3333-3333-3333-333333333333")

    assert service.get_asset_evidence(asset_id) == []


def test_evidence_sources_all_eight_types() -> None:
    """
    Verifies that all 8 required source types are supported with all 18 attributes:
    source_type, source_id, title, authors, organization, publication_date,
    retrieval_date, url/reference, study_type, phase, species, model, sample_size,
    peer_reviewed, prospective_or_retrospective, quality_score, confidence, temporal_validity.
    """
    service = EvidenceService()
    test_asset_id = uuid4()
    sources_to_test = [
        (SourceType.PUBLICATION, "PMID:38718468", "Nature Cancer Paper", "interventional_trial"),
        (SourceType.CLINICAL_TRIAL, "NCT04886804", "Beamion Lung-1", "interventional_clinical_trial"),
        (SourceType.REGULATORY_SOURCE, "FDA-NDA-213051", "FDA Label Approval", "regulatory_review"),
        (SourceType.PATENT, "US-11453678-B2", "Substituted Pyrimidines", "patent_grant"),
        (SourceType.COMPANY_SOURCE, "BI-PRESS-2023-01", "Boehringer Ingelheim Pipeline Update", "corporate_disclosure"),
        (SourceType.CONFERENCE_ABSTRACT, "AACR-2023-4521", "AACR Intracranial Study", "conference_proceedings"),
        (SourceType.SCIENTIFIC_DATABASE, "CHEMBL429810", "ChEMBL Kinase Bioassay", "cheminformatics_database"),
        (SourceType.INSTITUTIONAL_SOURCE, "DFCI-PROTO-2022", "Dana-Farber Translational Consortium", "institutional_protocol"),
    ]

    for stype, sid, title, study_type in sources_to_test:
        src = service.register_evidence(
            asset_id=test_asset_id,
            source_type=stype,
            source_id=sid,
            title=title,
            authors=["Dr. Scientist", "Prof. Clinician"],
            organization="Academic & Pharma Consortium",
            publication_date=date(2023, 6, 1),
            retrieval_date=date(2023, 6, 15),
            url_reference="https://dx.doi.org/10.1000/182",
            study_type=study_type,
            phase="Phase 1",
            species="Human",
            model="Clinical Cohort",
            sample_size=85,
            peer_reviewed=True,
            prospective_or_retrospective=ProspectiveOrRetrospective.PROSPECTIVE,
            risk_of_bias=RiskOfBias.LOW,
            confidence_score=0.92,
        )

        assert src.source_type == stype
        assert src.source_id == sid
        assert src.title == title
        assert len(src.authors) == 2
        assert src.organization == "Academic & Pharma Consortium"
        assert src.publication_date == date(2023, 6, 1)
        assert src.retrieval_date == date(2023, 6, 15)
        assert src.url_reference.startswith("https://")
        assert src.study_type == study_type
        assert src.phase == "Phase 1"
        assert src.species == "Human"
        assert src.model == "Clinical Cohort"
        assert src.sample_size == 85
        assert src.peer_reviewed is True
        assert src.prospective_or_retrospective == ProspectiveOrRetrospective.PROSPECTIVE
        if stype in {
            SourceType.PATENT,
            SourceType.REGULATORY_SOURCE,
            SourceType.COMPANY_SOURCE,
        }:
            assert src.quality_score == 0.0
            assert src.quality is None
            assert src.confidence_details is None
        else:
            assert src.quality_score >= 80.0
        assert src.confidence == 0.92
        assert src.temporal_validity.valid_from == date(2023, 6, 1)
        assert src.temporal_validity.is_current is None


def test_registry_and_unavailable_calibration_are_not_peer_review_or_biological_calibration() -> None:
    service = EvidenceService()
    asset_id = uuid4()
    registry = service.register_evidence(
        asset_id=asset_id,
        source_type=SourceType.CLINICAL_TRIAL,
        source_id="NCT04886804",
        title="Registry-only trial record",
        authors=[],
        organization="ClinicalTrials.gov",
        publication_date=date(2023, 10, 15),
        retrieval_date=date(2023, 10, 16),
        url_reference="https://clinicaltrials.gov/study/NCT04886804",
        study_type="interventional_clinical_trial",
        peer_reviewed=False,
        reference_status="registry_resolved",
        reference_validation_note="Registry status is not peer review.",
    )
    assert registry.peer_reviewed is False
    assert registry.reference_status == "registry_resolved"
    assert registry.quality is not None

    patent = service.register_evidence(
        asset_id=asset_id,
        source_type=SourceType.PATENT,
        source_id="UNVERIFIED-PATENT",
        title="Unverifiable patent record",
        authors=[],
        organization="Patent office",
        publication_date=date(2022, 1, 1),
        retrieval_date=date(2022, 1, 2),
        url_reference="",
        study_type="patent_grant",
        peer_reviewed=False,
        reference_status="unverifiable",
    )
    assert patent.peer_reviewed is False
    assert patent.quality is None
    assert patent.confidence_details is None
    assert patent.reference_status == "unverifiable"


def test_conference_abstract_source_type_is_distinct_from_trial_registry() -> None:
    service = EvidenceService()
    asset_id = UUID("33333333-3333-3333-3333-333333333333")
    service.register_evidence(
        asset_id=asset_id,
        source_type=SourceType.CONFERENCE_ABSTRACT,
        source_id="ABSTRACT-CLASSIFICATION-TEST",
        title="Conference abstract source classification test",
        authors=[],
        organization="Conference abstract test fixture",
        publication_date=date(2024, 1, 1),
        retrieval_date=date(2024, 1, 2),
        url_reference="https://example.org/conference-abstract-test",
        study_type="conference_abstract",
        peer_reviewed=False,
        reference_status="unverified",
        reference_validation_note="Classification-only test record; no scientific claims.",
    )
    service.register_evidence(
        asset_id=asset_id,
        source_type=SourceType.CLINICAL_TRIAL,
        source_id="TRIAL-REGISTRY-CLASSIFICATION-TEST",
        title="Trial registry source classification test",
        authors=[],
        organization="Trial registry test fixture",
        publication_date=date(2024, 1, 1),
        retrieval_date=date(2024, 1, 2),
        url_reference="https://example.org/trial-registry-test",
        study_type="clinical_trial_registry",
        peer_reviewed=False,
        reference_status="unverified",
        reference_validation_note="Classification-only test record; no scientific claims.",
    )
    records = service.get_asset_evidence(asset_id)
    abstracts = [
        record for record in records
        if record.source_id == "ABSTRACT-CLASSIFICATION-TEST"
    ]
    assert len(abstracts) == 1
    assert abstracts[0].source_type == SourceType.CONFERENCE_ABSTRACT
    assert abstracts[0].peer_reviewed is False

    registry_records = [
        record for record in records
        if record.source_id == "TRIAL-REGISTRY-CLASSIFICATION-TEST"
    ]
    assert len(registry_records) == 1
    assert registry_records[0].source_type == SourceType.CLINICAL_TRIAL
    assert registry_records[0].peer_reviewed is False


def test_source_types_calibration_unknowns_and_deduplication_are_preserved() -> None:
    service = EvidenceService()
    asset_id = uuid4()
    source_types = [
        (SourceType.PATENT, "US-UNKNOWN", "patent"),
        (SourceType.REGULATORY_SOURCE, "UNKNOWN", "regulatory_authority"),
        (SourceType.COMPANY_SOURCE, "UNKNOWN", "licensing"),
        (SourceType.CONFERENCE_ABSTRACT, "UNKNOWN", "conference_abstract"),
        (SourceType.CLINICAL_TRIAL, "NCT04886804", "clinical_trial"),
    ]

    for source_type, source_id, expected_legacy_type in source_types:
        source = service.register_evidence(
            asset_id=asset_id,
            source_type=source_type,
            source_id=source_id,
            title=f"{expected_legacy_type} record",
            authors=[],
            organization="Fixture source",
            publication_date=date(2024, 1, 1),
            retrieval_date=date(2024, 1, 2),
            url_reference="",
            study_type="source_record",
            peer_reviewed=False,
            reference_status="unverified",
            reference_validation_note="No external reference verification was performed.",
        )
        legacy = Evidence(
            asset_id=asset_id,
            source_type=source_type,
            source_id=source_id,
            title=source.title,
        )
        assert legacy.evidence_type == expected_legacy_type
        assert legacy.source_ref == source_id

    evidence = service.get_asset_evidence(asset_id)
    assert len(evidence) == len(source_types)
    for record in evidence:
        assert record.source_confidence_status == "reported"
        assert record.calibrated_confidence is None
        assert record.calibration_basis is None
        assert record.limitations
        assert record.citation is not None
        assert record.citation.source_type == record.source_type
        assert record.source_id != ""
        assert record.source_ref == record.source_id

    patent = next(record for record in evidence if record.source_type == SourceType.PATENT)
    assert patent.citation is not None
    assert patent.citation.doi is None
    assert patent.citation.pmid is None
    assert patent.citation.nct_id is None
    assert patent.citation.patent_number == "US-UNKNOWN"


def test_calibration_requires_reference_and_applicable_basis() -> None:
    service = EvidenceService()
    asset_id = uuid4()

    cases = [
        (SourceType.PUBLICATION, "PMID:111", "unverified", None, "reported"),
        (SourceType.CONFERENCE_ABSTRACT, "ABS-111", "unverified", "conference benchmark", "reported"),
        (SourceType.PUBLICATION, "PMID:222", "verified", "independent publication calibration set", "calibrated"),
        (SourceType.CLINICAL_TRIAL, "NCT11111111", "registry_resolved", "registry calibration benchmark", "calibrated"),
        (SourceType.CLINICAL_TRIAL, "NCT22222222", "registry_resolved", None, "reported"),
    ]

    for source_type, source_id, reference_status, calibration_basis, expected_status in cases:
        source = service.register_evidence(
            asset_id=asset_id,
            source_type=source_type,
            source_id=source_id,
            title=f"Calibration case {source_id}",
            authors=[],
            organization="Test source",
            publication_date=date(2024, 1, 1),
            retrieval_date=date(2024, 1, 2),
            url_reference="",
            study_type="clinical_trial" if source_type == SourceType.CLINICAL_TRIAL else "publication",
            peer_reviewed=source_type == SourceType.PUBLICATION and reference_status == "verified",
            reference_status=reference_status,
            reference_validation_note="test reference metadata",
            calibration_basis=calibration_basis,
        )
        evidence = service.get_asset_evidence(asset_id)
        record = next(item for item in evidence if item.source_id == source_id)

        assert record.source_confidence_status == expected_status
        assert record.calibration_basis == calibration_basis
        assert record.confidence == 0.90
        if expected_status == "calibrated":
            assert record.calibrated_confidence is not None
        else:
            assert record.calibrated_confidence is None
            assert record.confidence_details is None


def test_nested_confidence_and_quality_api_do_not_bypass_calibration_eligibility(client: TestClient) -> None:
    service = EvidenceService()
    asset_id = uuid4()

    unverified_publication = service.register_evidence(
        asset_id=asset_id,
        source_type=SourceType.PUBLICATION,
        source_id="PMID-UNVERIFIED",
        title="Unverified publication",
        authors=[],
        organization="Test journal",
        publication_date=date(2024, 1, 1),
        retrieval_date=date(2024, 1, 2),
        url_reference="",
        study_type="in_vitro",
        peer_reviewed=True,
        reference_status="unverified",
    )
    unverified_abstract = service.register_evidence(
        asset_id=asset_id,
        source_type=SourceType.CONFERENCE_ABSTRACT,
        source_id="ABS-UNVERIFIED",
        title="Unverified conference abstract",
        authors=[],
        organization="Test conference",
        publication_date=date(2024, 2, 1),
        retrieval_date=date(2024, 2, 2),
        url_reference="",
        study_type="conference_proceedings",
        peer_reviewed=False,
        reference_status="unverified",
    )

    records = service.get_asset_evidence(asset_id)
    for record in records:
        assert record.source_confidence_status == "reported"
        assert record.calibrated_confidence is None
        assert record.confidence_details is None
        assert record.citation is not None

    response = client.get("/api/v1/decision/assets/zongertinib/evidence/quality")
    assert response.status_code == 200
    payload = response.json()
    for appraisal in payload["appraisals"]:
        assert appraisal["source_confidence_status"] in {"reported", "calibrated"}
        assert appraisal["reported_confidence"] is not None
        if appraisal["reference_status"] not in {"verified", "registry_resolved"} or not appraisal["calibration_basis"]:
            assert appraisal["source_confidence_status"] == "reported"
            assert appraisal["calibrated_confidence"] is None
            assert appraisal["confidence"]["calibration_notes"] is None


def test_repeated_source_insertion_and_history_deduplicate_exact_keys(client: TestClient) -> None:
    service = EvidenceService()
    asset_id = uuid4()

    first = service.register_evidence(
        asset_id=asset_id,
        source_type=SourceType.PUBLICATION,
        source_id="PMID-DEDUP",
        title="Deduplication source",
        authors=[],
        organization="Test journal",
        publication_date=date(2024, 1, 1),
        retrieval_date=date(2024, 1, 2),
        url_reference="",
        study_type="in_vitro",
    )
    second = service.register_evidence(
        asset_id=asset_id,
        source_type=SourceType.PUBLICATION,
        source_id="PMID-DEDUP",
        title="Deduplication source",
        authors=[],
        organization="Test journal",
        publication_date=date(2024, 1, 1),
        retrieval_date=date(2024, 1, 2),
        url_reference="",
        study_type="in_vitro",
    )

    assert first.id == second.id
    assert len(service.get_asset_evidence(asset_id)) == 1

    history = client.get("/api/assets/zongertinib/history?as_of=2026-11-28")
    assert history.status_code == 200
    history_payload = history.json()
    history_keys = [
        (item["source_type"], item["source_id"], item["title"])
        for item in history_payload["evidence"]
    ]
    assert len(history_keys) == len(set(history_keys))
    assert "milestones" in history_payload
    assert isinstance(history_payload["milestones"], list)


def test_unavailable_registry_and_publication_data_are_not_fabricated(client: TestClient) -> None:
    evidence_response = client.get("/api/v1/decision/assets/zongertinib/evidence")
    assert evidence_response.status_code == 200
    evidence_payload = evidence_response.json()

    assert evidence_payload["evidence"] == []
    assert evidence_payload["evidence_status"] == "NOT_YET_INGESTED"
    assert evidence_payload["message"]

    history = client.get("/api/assets/zongertinib/history?as_of=2026-11-28")
    assert history.status_code == 200
    history_payload = history.json()
    assert history_payload["evidence"] == []


def test_extracted_observations_retains_required_attributes() -> None:
    """
    Each extracted observation must retain:
    source, source location, extracted text/value, normalized value, unit,
    entity, date, extraction method, confidence.
    """
    service = EvidenceService()
    test_asset_id = uuid4()
    src = service.register_evidence(
        asset_id=test_asset_id,
        source_type=SourceType.PUBLICATION,
        source_id="PUBLICATION-OBSERVATION-TEST",
        title="Test Observation Paper",
        authors=["Author A"],
        organization="Nature",
        publication_date=date(2024, 1, 1),
        retrieval_date=date(2024, 1, 10),
        url_reference="https://example.org/publication-observation-test",
        study_type="in_vitro",
    )

    obs = service.add_extraction_and_observation(
        source=src,
        asset_id=test_asset_id,
        source_location="Table 2, row 4",
        extracted_text="Mean IC50 was 2.4 nM against HER2 exon 20 insertion",
        entity="HER2 exon 20 ins",
        parameter_name="ic50_nm",
        normalized_value=2.4,
        unit="nM",
        observation_date=date(2024, 1, 1),
        extraction_method=ExtractionMethod.LLM_STRUCTURED_EXTRACTION,
        confidence=0.95,
        polarity=EvidencePolarity.SUPPORTING,
        observation_state=ScientificEvidenceState.VERIFIED_FACT,
    )

    assert obs.source_ref == "PUBLICATION-OBSERVATION-TEST"
    assert obs.source_location == "Table 2, row 4"
    assert "Mean IC50 was 2.4 nM" in obs.extracted_text_or_value
    assert obs.normalized_value == 2.4
    assert obs.unit == "nM"
    assert obs.entity == "HER2 exon 20 ins"
    assert obs.observation_date == date(2024, 1, 1)
    assert obs.extraction_method == ExtractionMethod.LLM_STRUCTURED_EXTRACTION
    assert obs.confidence == 0.95
    assert obs.polarity == EvidencePolarity.SUPPORTING
    assert obs.observation_state == ScientificEvidenceState.VERIFIED_FACT


def test_evidence_lineage_pipeline_end_to_end() -> None:
    """
    Tests complete evidence lineage chain:
    Source -> extraction -> normalized observation -> derived feature -> model output -> recommendation.
    Verifies graph traversal and cryptographic lineage hash.
    """
    engine = EvidenceLineageEngine()
    asset_id = uuid4()
    rec_id = uuid4()

    # 1. Source
    src = EvidenceSource(
        source_type=SourceType.PUBLICATION,
        source_id="PMID:999999",
        title="Selectivity and Efficacy Study",
        organization="Oncology Lab",
        publication_date=date(2023, 5, 1),
        retrieval_date=date(2023, 5, 2),
        url_reference="https://doi.org/10.1038/example",
        study_type="in_vivo",
        temporal_validity=EvidenceTemporalScope(
            valid_from=date(2023, 5, 1),
            as_of_date=date(2023, 5, 1),
        ),
    )
    engine.register_source(src)

    # 2. Extraction
    extraction = EvidenceExtraction(
        source_id=src.id,
        source_location="Page 4, Table 1",
        extracted_text="Wild-type EGFR sparing ratio was 65.4x",
        extracted_date=date(2023, 5, 1),
    )
    engine.add_extraction(extraction)

    # 3. Normalized Observation
    obs = EvidenceObservation(
        extraction_id=extraction.id,
        source_id=src.id,
        source_ref=src.source_id,
        asset_id=asset_id,
        entity="EGFR WT",
        parameter_name="wt_sparing_ratio",
        extracted_text_or_value=extraction.extracted_text,
        normalized_value=65.4,
        unit="fold_ratio",
        observation_date=date(2023, 5, 1),
        source_location="Page 4, Table 1",
        confidence=0.95,
    )
    engine.add_observation(obs)

    # 4. Derived Feature
    feature = engine.derive_feature(
        asset_id=asset_id,
        feature_name="target_selectivity_metric",
        computed_value=93.5,
        calculation_formula="min(100, 50 + log10(ratio) * 24)",
        source_observation_ids=[obs.id],
    )

    # 5. Model Output
    model_output = engine.record_model_output(
        asset_id=asset_id,
        model_name="UtilityScorer",
        output_metric="development_potential_score",
        output_value=72.0,
        derived_feature_ids=[feature.id],
    )

    # 6. Recommendation
    rec_lineage = engine.link_recommendation(
        recommendation_id=rec_id,
        asset_id=asset_id,
        action=StrategicAction.PURSUE,
        model_output_ids=[model_output.id],
    )

    assert rec_lineage.lineage_hash is not None
    assert len(rec_lineage.lineage_hash) == 64  # SHA-256

    # Verify complete unbroken graph
    is_complete, orphans = engine.verify_lineage_integrity(rec_id)
    assert is_complete is True
    assert len(orphans) == 0

    graph = engine.get_lineage_graph(rec_id, asset_id)
    assert len(graph.sources) == 1
    assert len(graph.extractions) == 1
    assert len(graph.observations) == 1
    assert len(graph.derived_features) == 1
    assert len(graph.model_outputs) == 1
    assert graph.is_lineage_complete is True


def test_orphaned_scientific_scores_are_strictly_rejected() -> None:
    """
    Guarantees that no orphaned scientific score or decision can exist without lineage.
    """
    engine = EvidenceLineageEngine()
    asset_id = uuid4()
    rec_id = uuid4()

    # Attempt to derive feature without observations -> Must raise OrphanedScoreError
    with pytest.raises(OrphanedScoreError, match="must be backed by at least one evidence observation"):
        engine.derive_feature(
            asset_id=asset_id,
            feature_name="unbacked_selectivity",
            computed_value=95.0,
            calculation_formula="arbitrary_guess",
            source_observation_ids=[],  # Empty!
        )

    # Attempt to produce model output without features -> Must raise OrphanedScoreError
    with pytest.raises(OrphanedScoreError, match="must be backed by derived features"):
        engine.record_model_output(
            asset_id=asset_id,
            model_name="FakePredictor",
            output_metric="dps",
            output_value=80.0,
            derived_feature_ids=[],  # Empty!
        )

    # Attempt to link recommendation without model outputs -> Must raise OrphanedScoreError
    with pytest.raises(OrphanedScoreError, match="must be backed by at least one model output"):
        engine.link_recommendation(
            recommendation_id=rec_id,
            asset_id=asset_id,
            action=StrategicAction.PURSUE,
            model_output_ids=[],  # Empty!
        )


def test_temporal_cutoff_prevents_information_leakage() -> None:
    """
    Verifies that evidence published after a temporal cutoff date is strictly
    omitted from asset evaluation.
    """
    service = EvidenceService()
    asset_id = UUID("33333333-3333-3333-3333-333333333333")
    service.register_evidence(
        asset_id=asset_id,
        source_type=SourceType.PUBLICATION,
        source_id="PUBLICATION-TEMPORAL-TEST",
        title="Temporal cutoff test record",
        authors=[],
        organization="Test fixture",
        publication_date=date(2025, 1, 13),
        retrieval_date=date(2025, 1, 13),
        url_reference="https://example.org/temporal-cutoff-test",
        study_type="temporal_test",
        observation_date=date(2025, 1, 13),
        public_availability_date=date(2025, 1, 13),
        prediction_cutoff=date(2025, 1, 14),
        reference_status="unverified",
        reference_validation_note="Temporal filtering test record; no scientific claims.",
    )

    evidence_2024 = service.get_asset_evidence(asset_id, cutoff_date=date(2024, 12, 31))
    assert evidence_2024 == []

    evidence_2025 = service.get_asset_evidence(asset_id, cutoff_date=date(2025, 12, 31))
    assert [ev.source_id for ev in evidence_2025] == ["PUBLICATION-TEMPORAL-TEST"]


def test_evidence_api_endpoints(client: TestClient) -> None:
    """
    Tests evidence REST API endpoints for inspection, lineage graphs, and integrity audits.
    """
    # 1. Evidence List Endpoint
    resp = client.get("/api/v1/decision/assets/zongertinib/evidence")
    assert resp.status_code == 200
    data = resp.json()
    assert data["asset_id"] == "zongertinib"
    assert data["count"] == 0
    assert data["evidence"] == []
    assert data["evidence_status"] == "NOT_YET_INGESTED"

    # 2. Lineage Graph Endpoint
    resp_lineage = client.get("/api/v1/decision/assets/zongertinib/lineage")
    assert resp_lineage.status_code == 200
    lineage_data = resp_lineage.json()
    assert lineage_data["is_lineage_complete"] is False
    assert lineage_data["sources"] == []
    assert lineage_data["observations"] == []
    assert lineage_data["derived_features"] == []
    assert lineage_data["model_outputs"] == []
    assert lineage_data["relationships"] == []

    # 3. Lineage Verification Endpoint
    resp_verify = client.get("/api/v1/decision/assets/zongertinib/lineage/verify")
    assert resp_verify.status_code == 200
    verify_data = resp_verify.json()
    assert verify_data["is_lineage_complete"] is False
    assert verify_data["audit_pass"] is False


def test_database_migration_014_exists() -> None:
    """Verifies that 014_evidence_architecture.sql migration file exists with correct schema."""
    migration_path = Path("services/kg/migrations/014_evidence_architecture.sql")
    assert migration_path.exists(), "Migration 014_evidence_architecture.sql does not exist"
    content = migration_path.read_text(encoding="utf-8")
    assert "CREATE TABLE IF NOT EXISTS evidence_sources" in content
    assert "CREATE TABLE IF NOT EXISTS evidence_extractions" in content
    assert "CREATE TABLE IF NOT EXISTS evidence_observations_rich" in content
    assert "CREATE TABLE IF NOT EXISTS evidence_claims" in content
    assert "CREATE TABLE IF NOT EXISTS derived_features" in content
    assert "CREATE TABLE IF NOT EXISTS model_outputs" in content
    assert "CREATE TABLE IF NOT EXISTS recommendation_lineages" in content
    assert "CREATE TABLE IF NOT EXISTS evidence_relationships" in content
    assert "idx_evidence_sources_type_id" in content
    assert "idx_evidence_sources_temporal" in content
