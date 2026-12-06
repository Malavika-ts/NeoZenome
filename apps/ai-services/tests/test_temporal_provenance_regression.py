from __future__ import annotations

from datetime import date, datetime, timezone

from app.opportunity_engine.biology.engine import BiologyIntelligenceEngine
from app.opportunity_engine.biology.models import (
    BiologyObservationType,
    RawBiologicalObservation,
)
from app.opportunity_engine.clinical.engine import ClinicalDevelopmentIntelligenceEngine
from app.opportunity_engine.clinical.models import (
    ClinicalStage,
    EndpointReviewType,
    ObservedClinicalOutcome,
)
from app.opportunity_engine.cns.engine import CNSIntelligenceEngine
from app.opportunity_engine.cns.models import (
    CNSEvidenceLevel,
    CNSParameterType,
    CNSSpecies,
    RawCNSObservation,
)
from app.opportunity_engine.intelligence import (
    IntelligenceValueStatus,
    cutoff_valid_knowledge_graph_evidence,
)
from app.opportunity_engine.kg.engine import OncologyKnowledgeGraphEngine
from app.opportunity_engine.kg.models import (
    EdgeEvidenceProvenance,
    KGNodeType,
    KGRelationshipType,
)


def test_undated_kg_evidence_cannot_bypass_via_created_at():
    graph = OncologyKnowledgeGraphEngine()
    asset_node = graph.get_node_by_external_id("ASSET:ZONGERTINIB")
    assert asset_node is not None
    target_node = graph.get_node_by_external_id("TARGET:HER2")
    assert target_node is not None

    # Inject an undated edge provenance whose created_at is arbitrarily old
    undated = EdgeEvidenceProvenance(
        evidence_type="LITERATURE",
        source_citation="Undated claim lacking domain date",
        source_document_id="DOC:UNDATED",
        observation_date=None,
        publication_date=None,
        publicly_known_date=None,
        created_at=datetime(2000, 1, 1, tzinfo=timezone.utc),
    )
    graph.add_edge(
        asset_node.id,
        KGRelationshipType.TARGETS,
        target_node.id,
        0.5,
        {},
        [undated],
    )

    items = cutoff_valid_knowledge_graph_evidence(
        asset_id="zongertinib",
        prediction_cutoff=date(2026, 12, 6),
        knowledge_graph=graph,
    )
    citations = {item.citation for item in items}
    assert "Undated claim lacking domain date" not in citations


def test_future_dated_kg_evidence_excluded_before_disclosure_date():
    graph = OncologyKnowledgeGraphEngine()
    # At 2025-01-01, NCT04886804 (2021-05-14) and PMID:39248702 (2024-09-09) are admissible,
    # while FDA NDA 219042 (2025-08-08) is future-dated and must be excluded.
    items_jan = cutoff_valid_knowledge_graph_evidence(
        asset_id="zongertinib",
        prediction_cutoff=date(2025, 1, 1),
        knowledge_graph=graph,
    )
    cites_jan = {item.citation for item in items_jan}
    assert any("NCT04886804" in c for c in cites_jan)
    assert any("PMID:39248702" in c for c in cites_jan)
    assert not any("NDA 219042" in c for c in cites_jan)

    # After 2025-08-08, FDA label provenance becomes cutoff-valid and deduplicated across 6 edges to 1 entry
    items_sep = cutoff_valid_knowledge_graph_evidence(
        asset_id="zongertinib",
        prediction_cutoff=date(2025, 9, 1),
        knowledge_graph=graph,
    )
    fda_entries = [item for item in items_sep if item.citation and "NDA 219042" in item.citation]
    assert len(fda_entries) == 1
    assert fda_entries[0].evidence_kind == "entity_relationship"
    assert len(fda_entries[0].provenance["relationship_types"]) >= 2


def test_duplicate_observations_do_not_inflate_support_counts_and_kg_findings_align():
    graph = OncologyKnowledgeGraphEngine()
    dup_obs_1 = RawBiologicalObservation(
        asset_id="zongertinib",
        parameter_name="HER2_IC50",
        observation_type=BiologyObservationType.IC50_BIOCHEMICAL,
        raw_text_value="IC50 = 1.2 nM",
        normalized_value=1.2,
        unit="nM",
        source_citation="PMID:39248702",
        observation_date=date(2024, 9, 9),
        confidence=0.9,
    )
    dup_obs_2 = RawBiologicalObservation(
        asset_id="zongertinib",
        parameter_name="HER2_IC50",
        observation_type=BiologyObservationType.IC50_BIOCHEMICAL,
        raw_text_value="IC50 = 1.2 nM",
        normalized_value=1.2,
        unit="nM",
        source_citation="PMID:39248702",
        observation_date=date(2024, 9, 9),
        confidence=0.9,
    )
    bio_with_obs = BiologyIntelligenceEngine().evaluate_intelligence(
        "zongertinib",
        date(2025, 1, 1),
        custom_observations=[dup_obs_1, dup_obs_2],
        knowledge_graph=graph,
    )
    assert len(bio_with_obs.evidence) == 1
    assert bio_with_obs.evidence[0].evidence_kind == "dated_experimental_observation"

    # Without experimental observations, biology_validation is UNKNOWN while KG rule explicitly scopes to entity relationships
    bio_without_obs = BiologyIntelligenceEngine().evaluate_intelligence(
        "zongertinib",
        date(2025, 1, 1),
        knowledge_graph=graph,
    )
    assert bio_without_obs.biology_validation.status == IntelligenceValueStatus.UNKNOWN
    kg_findings = [
        f
        for f in bio_without_obs.rule_findings
        if f.rule_id == "kg:provenance_backed_biology_relationships"
    ]
    assert len(kg_findings) == 1
    assert "entity_relationship" in kg_findings[0].result
    assert "structural KG edges only" in kg_findings[0].result

    # CNS duplicate deduplication check
    cns_obs = RawCNSObservation(
        asset_id="zongertinib",
        parameter_type=CNSParameterType.INTRACRANIAL_RESPONSE,
        species=CNSSpecies.HUMAN,
        experimental_condition="Beamion LUNG-1 Cohort 4",
        raw_text_value="47% intracranial ORR",
        normalized_value=47.0,
        normalized_unit="%",
        evidence_level=CNSEvidenceLevel.CLINICAL_CNS_EVIDENCE,
        source_citation="PMID:41985129",
        observation_date=date(2026, 4, 1),
        confidence=0.9,
    )
    cns_res = CNSIntelligenceEngine().evaluate_intelligence(
        "zongertinib",
        date(2026, 6, 1),
        custom_observations=[cns_obs, cns_obs.model_copy()],
    )
    assert len(cns_res.evidence) == 1

    # Clinical duplicate deduplication check
    clin_out = ObservedClinicalOutcome(
        trial_id="NCT04886804",
        trial_title="Beamion LUNG-1",
        phase=ClinicalStage.PHASE_I,
        sample_size=75,
        orr_pct=71.0,
        population="HER2 TKD mutant NSCLC",
        biomarker_status="ERBB2 mutant",
        source_citation="Heymach et al. NEJM 2025",
        reported_date=date(2025, 4, 28),
    )
    clin_res = ClinicalDevelopmentIntelligenceEngine().evaluate_intelligence(
        "zongertinib",
        date(2026, 1, 1),
        custom_outcomes=[clin_out, clin_out.model_copy()],
    )
    assert sum(1 for item in clin_res.evidence if item.citation == "Heymach et al. NEJM 2025") == 1
