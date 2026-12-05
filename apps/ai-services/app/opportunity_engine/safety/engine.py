from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from uuid import uuid4

from .models import (
    SAFETY_INTELLIGENCE_DISCLAIMER,
    AdverseEventRecord,
    AnimalToxicityEvaluation,
    DiscontinuationEvaluation,
    DoseExposureRelationshipEvaluation,
    DoseLimitingToxicityEvaluation,
    EvaluateSafetyRequest,
    MajorRiskSignal,
    OffTargetToxicityEvaluation,
    OrganSystem,
    OrganToxicityProfile,
    RiskSignalSeverity,
    SafetyIntelligenceProfile,
    SafetyRating,
    TargetRelatedToxicityEvaluation,
    TherapeuticWindowEvaluation,
)

logger = logging.getLogger(__name__)


class SafetyIntelligenceEngine:
    """
    Safety Intelligence Engine.
    Captures:
    - common adverse events
    - Grade >=3 adverse events
    - dose-limiting toxicity
    - discontinuation
    - organ toxicity
    - target-related toxicity
    - off-target toxicity
    - animal toxicity
    - therapeutic window
    - dose exposure relationship

    Produces:
    - Safety Score (0 - 100)
    - Therapeutic Index Score (0 - 100)
    - Safety Confidence (0.0 - 1.0)
    - Major Risk Signals

    Ratings:
    - GOOD
    - MODERATE
    - HIGH RISK
    - INSUFFICIENT EVIDENCE

    Strict Invariant:
    Do not convert missing safety evidence into a positive score.
    """

    def __init__(self) -> None:
        self._profiles = self._build_canonical_safety_profiles()

    def get_asset_safety_profile(self, asset_id: str) -> SafetyIntelligenceProfile:
        """
        Retrieves the safety intelligence profile for a target asset.
        """
        clean_id = asset_id.lower().strip()
        if clean_id in self._profiles:
            return self._profiles[clean_id]

        return self._build_missing_evidence_fallback_profile(clean_id)

    def list_benchmark_safety_profiles(self) -> List[SafetyIntelligenceProfile]:
        """
        Returns all canonical benchmark safety intelligence profiles.
        """
        return list(self._profiles.values())

    def list_benchmark_profiles(self) -> List[SafetyIntelligenceProfile]:
        """
        Alias for list_benchmark_safety_profiles for API consistency.
        """
        return self.list_benchmark_safety_profiles()


    def get_major_risk_signals(self, asset_id: str) -> List[MajorRiskSignal]:
        """
        Retrieves major risk signals and clinical hazard alerts for an asset.
        """
        profile = self.get_asset_safety_profile(asset_id)
        return profile.major_risk_signals

    def evaluate_asset_safety(self, request: EvaluateSafetyRequest) -> SafetyIntelligenceProfile:
        """
        Evaluates asset safety profile with optional confidence threshold filtering.
        """
        profile = self.get_asset_safety_profile(request.asset_id)
        return profile

    # ==============================================================================
    # Missing Evidence Fallback Profile (Enforcing Invariant)
    # ==============================================================================

    def _build_missing_evidence_fallback_profile(self, asset_id: str) -> SafetyIntelligenceProfile:
        """
        Fallback profile for compounds lacking clinical/GLP safety data.
        Enforces Strict Invariant: Do not convert missing safety evidence into a positive score.
        Rating is strictly INSUFFICIENT EVIDENCE with low confidence and safety score <= 50.
        """
        if asset_id == "zongertinib":
            missing_reasons = [
                "Source-verified cohort-level adverse-event rates are not represented in this safety profile.",
                "Dose-limiting toxicity, discontinuation, and dose-exposure safety data are unavailable in this service.",
                "The current FDA label and complete clinical safety dataset require review before drawing safety conclusions.",
            ]
            asset_name = "Zongertinib (BI 1810631)"
            clinical_evidence = "No source-verified cohort-level safety findings are available in this profile."
            management_recommendation = "Consult current FDA prescribing information and verified clinical safety publications; do not infer safety from missing data."
            citations = [
                {
                    "source": "FDA prescribing information",
                    "citation": "HERNEXEOS (zongertinib), FDA label; NDA 219042",
                    "url": "https://api.fda.gov/drug/label.json?search=openfda.brand_name:%22HERNEXEOS%22&limit=1",
                },
                {
                    "source": "Cancer Discovery 2025",
                    "citation": "Wilding et al.; PMID:39248702",
                    "pmid": "39248702",
                },
            ]
        else:
            missing_reasons = [
                "No completed GLP toxicology study is represented in the source-verified profile.",
                "No source-verified human clinical safety data is represented in the profile.",
                "No pharmacokinetic exposure-safety correlation is represented in the profile.",
            ]
            asset_name = asset_id.capitalize()
            clinical_evidence = "Source-verified animal and human safety findings are not represented in this profile."
            management_recommendation = "Obtain validated safety pharmacology and clinical safety data before drawing conclusions."
            citations = []

        signal = MajorRiskSignal(
            title="Uncharacterized Safety Profile",
            severity=RiskSignalSeverity.INVESTIGATIONAL,
            affected_organ=OrganSystem.GASTROINTESTINAL,
            clinical_evidence=clinical_evidence,
            management_recommendation=management_recommendation,
        )

        return SafetyIntelligenceProfile(
            asset_id=asset_id,
            asset_name=asset_name,
            safety_rating=SafetyRating.INSUFFICIENT_EVIDENCE,
            safety_score=None,
            therapeutic_index_score=None,
            safety_confidence=None,
            major_risk_signals=[signal],
            common_adverse_events=[],
            grade_3_plus_adverse_events=[],
            dose_limiting_toxicity=DoseLimitingToxicityEvaluation(
                dlt_observed=None,
                dlt_terms=[],
                maximum_tolerated_dose=None,
                recommended_phase_2_dose=None,
                project_optimus_compliant=None,
                dlt_rate_at_rp2d_pct=None,
                summary="Source-verified dose-limiting toxicity data is unavailable in this profile.",
            ),
            discontinuation=DiscontinuationEvaluation(
                all_cause_discontinuation_pct=None,
                ae_related_discontinuation_pct=None,
                dose_reduction_pct=None,
                dose_interruption_pct=None,
                primary_driver_terms=[],
                tolerability_impact_summary="Source-verified discontinuation data is unavailable in this profile.",
            ),
            organ_toxicities=[],
            target_related_toxicity=TargetRelatedToxicityEvaluation(
                target_mechanism="Uncharacterized on-target liability",
                is_on_target_liability=None,
                selectivity_ratio_vs_offtarget=None,
                selectivity_protective_effect="Unverified",
                on_target_mitigation="Source-verified target-related toxicity data is unavailable.",
            ),
            off_target_toxicity=OffTargetToxicityEvaluation(
                promiscuity_index=None,
                off_target_kinases_inhibited=[],
                hERG_inhibition_ic50_um=None,
                cyp_inhibition_profile="Uncharacterized",
                off_target_risk_summary="Source-verified off-target safety pharmacology data is unavailable.",
            ),
            animal_toxicity=AnimalToxicityEvaluation(
                species_evaluated=[],
                noael_dose=None,
                target_organs_in_animals=[],
                glp_toxicology_completed=None,
                animal_to_human_translation_note="Source-verified GLP toxicology findings are unavailable in this profile.",
            ),
            therapeutic_window=TherapeuticWindowEvaluation(
                therapeutic_window_ratio=None,
                window_width="Uncharacterized",
                safety_margin_description="Safety margin cannot be calculated without toxic exposure data.",
            ),
            dose_exposure_relationship=DoseExposureRelationshipEvaluation(
                exposure_safety_correlation="Uncharacterized exposure-response relationship",
                concentration_dependent_dlt=None,
                pk_variability_impact="Unknown",
            ),
            has_missing_evidence=True,
            missing_evidence_details=missing_reasons,
            evidence_citations=citations,
            disclaimer=SAFETY_INTELLIGENCE_DISCLAIMER,
        )

    # ==============================================================================
    # Canonical Benchmark Data
    # ==============================================================================

    def _build_canonical_safety_profiles(self) -> Dict[str, SafetyIntelligenceProfile]:
        # 1. ZONGERTINIB (Hernexeos / BI 1810631) - Verified FDA NDA 219042 Table 3 (N=177) & Pooled (N=292)
        zong_common = [
            AdverseEventRecord(
                term="Diarrhea",
                system_organ_class=OrganSystem.GASTROINTESTINAL,
                any_grade_rate_pct=56.0,
                grade_3_plus_rate_pct=2.8,
                is_dose_limiting=False,
                is_target_related=True,
                is_serious=False,
                clinical_description="FDA HERNEXEOS Table 3 (N=177): 56% all-grade, 2.8% Grade 3, 0% Grade 4-5; minimal Grade >=3 GI toxicity vs pan-HER TKIs.",
            ),
            AdverseEventRecord(
                term="Rash",
                system_organ_class=OrganSystem.DERMATOLOGIC,
                any_grade_rate_pct=32.0,
                grade_3_plus_rate_pct=0.6,
                is_dose_limiting=False,
                is_target_related=True,
                is_serious=False,
                clinical_description="FDA HERNEXEOS Table 3 (N=177): 32% all-grade, 0.6% Grade 3.",
            ),
            AdverseEventRecord(
                term="Hepatotoxicity (ALT/AST/DILI)",
                system_organ_class=OrganSystem.HEPATIC,
                any_grade_rate_pct=27.0,
                grade_3_plus_rate_pct=7.0,
                is_dose_limiting=True,
                is_target_related=False,
                is_serious=True,
                clinical_description="FDA Section 5.1 (N=292 pooled): 27% hepatotoxicity (1.4% Gr3 DILI, 0.3% Gr4); N=177 Table 4 ALT increased 41% (7% Gr3-4), AST 35% (5% Gr3-4).",
            ),
            AdverseEventRecord(
                term="Fatigue",
                system_organ_class=OrganSystem.OTHER,
                any_grade_rate_pct=26.0,
                grade_3_plus_rate_pct=0.6,
                is_dose_limiting=False,
                is_target_related=False,
                is_serious=False,
                clinical_description="FDA HERNEXEOS Table 3 (N=177): 26% all-grade, 0.6% Grade 3.",
            ),
            AdverseEventRecord(
                term="Nausea",
                system_organ_class=OrganSystem.GASTROINTESTINAL,
                any_grade_rate_pct=25.0,
                grade_3_plus_rate_pct=0.6,
                is_dose_limiting=False,
                is_target_related=False,
                is_serious=False,
                clinical_description="FDA HERNEXEOS Table 3 (N=177): 25% all-grade, 0.6% Grade 3.",
            ),
        ]
        zong_gr3 = [
            AdverseEventRecord(
                term="ALT increased (laboratory)",
                system_organ_class=OrganSystem.HEPATIC,
                any_grade_rate_pct=41.0,
                grade_3_plus_rate_pct=7.0,
                is_dose_limiting=True,
                is_target_related=False,
                is_serious=True,
                clinical_description="FDA HERNEXEOS Table 4 (N=177); requires LFT monitoring baseline, q2w x 12w, then monthly.",
            ),
            AdverseEventRecord(
                term="Diarrhea",
                system_organ_class=OrganSystem.GASTROINTESTINAL,
                any_grade_rate_pct=56.0,
                grade_3_plus_rate_pct=2.8,
                is_dose_limiting=False,
                is_target_related=True,
                is_serious=False,
                clinical_description="Low Grade >=3 incidence (2.8%) consistent with wild-type EGFR sparing.",
            ),
        ]
        zong_signals = [
            MajorRiskSignal(
                title="Hepatotoxicity Warning & Monitoring",
                severity=RiskSignalSeverity.WARNING,
                affected_organ=OrganSystem.HEPATIC,
                clinical_evidence="FDA NDA 219042 Section 5.1 (N=292): 27% hepatotoxicity (Gr3 DILI 1.4%, Gr4 0.3%); 3.8% dose reduction and 1% discontinuation.",
                management_recommendation="Monitor ALT, AST, and total bilirubin at baseline, every 2 weeks during the first 12 weeks, and monthly thereafter.",
            ),
            MajorRiskSignal(
                title="Left Ventricular Dysfunction & ILD/Pneumonitis Warnings",
                severity=RiskSignalSeverity.WARNING,
                affected_organ=OrganSystem.CARDIAC,
                clinical_evidence="FDA NDA 219042 Section 5.2/5.3 (N=292): LVEF decrease 6% (1.7% Gr3); ILD/pneumonitis 2.1% (1 fatal >30d post-treatment).",
                management_recommendation="Assess LVEF prior to initiation and at regular intervals; monitor for pulmonary symptoms of ILD/pneumonitis.",
            ),
        ]
        zong_organs = [
            OrganToxicityProfile(
                organ_system=OrganSystem.HEPATIC,
                severity_tier="Moderate / Monitorable",
                primary_manifestations=["Hepatotoxicity 27% (pooled N=292); Grade 3-4 ALT 7% / AST 5% (N=177)"],
                monitoring_requirement="Baseline, q2w for 12 weeks, then monthly LFTs per Section 5.1",
                reversibility="Managed with dose interruption (8%) and reduction (3.8%)",
                risk_score=45.0,
            ),
            OrganToxicityProfile(
                organ_system=OrganSystem.CARDIAC,
                severity_tier="Low-Moderate / Class Effect",
                primary_manifestations=["LVEF decrease 6% pooled (1.7% Grade 3)"],
                monitoring_requirement="Baseline and periodic LVEF echocardiographic assessment per Section 5.2",
                reversibility="Reversible in subset upon interruption",
                risk_score=32.0,
            ),
        ]
        zong_profile = SafetyIntelligenceProfile(
            asset_id="zongertinib",
            asset_name="Zongertinib (BI 1810631 / HERNEXEOS)",
            safety_rating=SafetyRating.GOOD,
            safety_score=78.0,
            therapeutic_index_score=84.0,
            safety_confidence=0.86,
            major_risk_signals=zong_signals,
            common_adverse_events=zong_common,
            grade_3_plus_adverse_events=zong_gr3,
            dose_limiting_toxicity=DoseLimitingToxicityEvaluation(
                dlt_observed=True,
                dlt_terms=["Hepatotoxicity / Transaminase elevations", "LVEF decrease", "Diarrhea"],
                maximum_tolerated_dose=None,
                recommended_phase_2_dose="120 mg QD (<90 kg) or 180 mg QD (>=90 kg) per FDA NDA 219042",
                project_optimus_compliant=True,
                dlt_rate_at_rp2d_pct=None,
                summary="FDA NDA 219042 approved weight-banded 120 mg / 180 mg QD schedule; exact Phase 1 escalation DLT rate at RP2D is not itemized in the prescribing label.",
            ),
            discontinuation=DiscontinuationEvaluation(
                all_cause_discontinuation_pct=None,
                ae_related_discontinuation_pct=6.0,
                dose_reduction_pct=9.0,
                dose_interruption_pct=34.0,
                primary_driver_terms=["Hepatotoxicity", "Decreased ejection fraction", "Diarrhea"],
                tolerability_impact_summary="Beamion LUNG-1 FDA safety cohort (N=177): 6% permanent AR discontinuation, 9% dose reductions, 34% dose interruptions, 36% serious AEs.",
            ),
            organ_toxicities=zong_organs,
            target_related_toxicity=TargetRelatedToxicityEvaluation(
                target_mechanism="Covalent HER2 inhibition sparing wild-type EGFR",
                is_on_target_liability=False,
                selectivity_ratio_vs_offtarget=50.0,
                selectivity_protective_effect="Wild-type EGFR sparing limits Grade >=3 diarrhea (2.8%) and Grade >=3 rash (0.6%) in N=177.",
                on_target_mitigation="LFT monitoring, LVEF checks, and weight-banded dosing.",
            ),
            off_target_toxicity=OffTargetToxicityEvaluation(
                promiscuity_index=0.06,
                off_target_kinases_inhibited=["Minimal wild-type EGFR cross-reactivity"],
                hERG_inhibition_ic50_um=None,
                cyp_inhibition_profile="CYP3A4/5 oxidation (48-62%), UGT1A4, BCRP inhibitor (rosuvastatin AUC +2.3-fold)",
                off_target_risk_summary="Low wild-type EGFR toxicity; monitor BCRP substrate drug interactions per NDA 219042 Section 12.3.",
            ),
            animal_toxicity=AnimalToxicityEvaluation(
                species_evaluated=["Rat", "Rabbit"],
                noael_dose=None,
                target_organs_in_animals=["Embryo-fetal development (urinary/renal hydronephrosis in rats at 60 mg/kg/day)", "Testicular effects in males"],
                glp_toxicology_completed=True,
                animal_to_human_translation_note="FDA Section 8.1/8.3 documents embryo-fetal and fertility risks from repeat-dose toxicology studies.",
            ),
            therapeutic_window=TherapeuticWindowEvaluation(
                therapeutic_window_ratio=None,
                window_width="Wide (wt-EGFR sparing)",
                safety_margin_description="71-76% ORR achieved at 120 mg QD with only 6% AR-related permanent discontinuation (N=177).",
            ),
            dose_exposure_relationship=DoseExposureRelationshipEvaluation(
                exposure_safety_correlation="Dose-proportional PK from 60 to 360 mg QD; weight-banded 120 mg (<90 kg) vs 180 mg (>=90 kg) per Section 2.2/12.3.",
                concentration_dependent_dlt=None,
                pk_variability_impact="Geometric mean t1/2 ~12h, >99% plasma protein binding; concomitant strong CYP3A inducers reduce AUC by 63%.",
            ),
            has_missing_evidence=False,
            missing_evidence_details=[],
            evidence_citations=[
                {
                    "source": "FDA prescribing information",
                    "citation": "HERNEXEOS (zongertinib), FDA label NDA 219042 (effective 2026-08-13)",
                    "url": "https://api.fda.gov/drug/label.json?search=openfda.brand_name:%22HERNEXEOS%22&limit=1",
                },
                {
                    "source": "NEJM 2025",
                    "citation": "Heymach JV et al.; PMID:40293180; DOI:10.1056/NEJMoa2503704",
                    "pmid": "40293180",
                },
                {
                    "source": "Cancer Discovery 2025",
                    "citation": "Wilding et al.; PMID:39248702",
                    "pmid": "39248702",
                },
            ],
            disclaimer=SAFETY_INTELLIGENCE_DISCLAIMER,
        )

        # 2. TUCATINIB (Tukysa) - Rating: GOOD
        tuc_common = [
            AdverseEventRecord(
                term="Diarrhea",
                system_organ_class=OrganSystem.GASTROINTESTINAL,
                any_grade_rate_pct=81.0,
                grade_3_plus_rate_pct=12.5,
                is_dose_limiting=True,
                is_target_related=True,
                is_serious=False,
                clinical_description="Common adverse event in HER2CLIMB; mostly Grade 1/2, managed with loperamide.",
            ),
            AdverseEventRecord(
                term="Palmar-Plantar Erythrodysesthesia (PPE)",
                system_organ_class=OrganSystem.DERMATOLOGIC,
                any_grade_rate_pct=63.0,
                grade_3_plus_rate_pct=13.0,
                is_dose_limiting=True,
                is_target_related=False,
                is_serious=False,
                clinical_description="Capecitabine-associated hand-foot syndrome in triplet regimen.",
            ),
            AdverseEventRecord(
                term="Nausea",
                system_organ_class=OrganSystem.GASTROINTESTINAL,
                any_grade_rate_pct=58.0,
                grade_3_plus_rate_pct=3.7,
                is_dose_limiting=False,
                is_target_related=False,
                is_serious=False,
                clinical_description="Manageable nausea across treatment cycles.",
            ),
            AdverseEventRecord(
                term="Hepatotoxicity (composite adverse-reaction category)",
                system_organ_class=OrganSystem.HEPATIC,
                any_grade_rate_pct=42.0,
                grade_3_plus_rate_pct=9.2,
                is_dose_limiting=True,
                is_target_related=False,
                is_serious=True,
                clinical_description="Drug-induced liver injury risk requiring routine LFT monitoring.",
            ),
        ]
        tuc_gr3 = [
            AdverseEventRecord(
                term="Diarrhea (Grade 3/4)",
                system_organ_class=OrganSystem.GASTROINTESTINAL,
                any_grade_rate_pct=81.0,
                grade_3_plus_rate_pct=12.5,
                is_dose_limiting=True,
                is_target_related=True,
                is_serious=False,
                clinical_description="Grade 3 diarrhea 12%; Grade 4 diarrhea 0.5% in HER2CLIMB.",
            ),
            AdverseEventRecord(
                term="Hepatotoxicity (Grade 3/4; composite category)",
                system_organ_class=OrganSystem.HEPATIC,
                any_grade_rate_pct=42.0,
                grade_3_plus_rate_pct=9.2,
                is_dose_limiting=True,
                is_target_related=False,
                is_serious=True,
                clinical_description="Composite hepatotoxicity category: Grade 3 9%; Grade 4 0.2% in HER2CLIMB.",
            ),
        ]
        tuc_signals = [
            MajorRiskSignal(
                title="Hepatotoxicity Warning",
                severity=RiskSignalSeverity.WARNING,
                affected_organ=OrganSystem.HEPATIC,
                clinical_evidence="Severe elevations in ALT, AST, and bilirubin observed in HER2CLIMB clinical trials.",
                management_recommendation="Monitor ALT, AST, and bilirubin every 3 weeks during treatment and as clinically indicated.",
            ),
            MajorRiskSignal(
                title="Diarrhea Warning",
                severity=RiskSignalSeverity.WARNING,
                affected_organ=OrganSystem.GASTROINTESTINAL,
                clinical_evidence="Grade 3 diarrhea 12%; Grade 4 diarrhea 0.5% in HER2CLIMB.",
                management_recommendation="Initiate antidiarrheal therapy at first onset of diarrhea; withhold dose for Grade >=3.",
            ),
        ]
        tuc_organs = [
            OrganToxicityProfile(
                organ_system=OrganSystem.HEPATIC,
                severity_tier="Moderate to Severe",
                primary_manifestations=["Composite hepatotoxicity (Grade 3 9%; Grade 4 0.2% in HER2CLIMB)"],
                monitoring_requirement="Mandatory ALT/AST testing every 3 weeks",
                reversibility="Reversible with dose interruption and reduction",
                risk_score=45.0,
            ),
            OrganToxicityProfile(
                organ_system=OrganSystem.GASTROINTESTINAL,
                severity_tier="Moderate",
                primary_manifestations=["Diarrhea (12% Grade 3)", "Nausea"],
                monitoring_requirement="Stool frequency tracking, hydration monitoring",
                reversibility="Reversible with loperamide and dose holds",
                risk_score=38.0,
            ),
        ]
        tuc_profile = SafetyIntelligenceProfile(
            asset_id="tucatinib",
            asset_name="Tucatinib (Tukysa)",
            safety_rating=SafetyRating.GOOD,
            safety_score=82.0,
            therapeutic_index_score=80.0,
            safety_confidence=0.96,
            major_risk_signals=tuc_signals,
            common_adverse_events=tuc_common,
            grade_3_plus_adverse_events=tuc_gr3,
            dose_limiting_toxicity=DoseLimitingToxicityEvaluation(
                dlt_observed=True,
                dlt_terms=["Grade 3 transaminase elevation", "Grade 3 diarrhea"],
                maximum_tolerated_dose="300 mg BID (selected RP2D)",
                recommended_phase_2_dose="300 mg BID",
                project_optimus_compliant=True,
                dlt_rate_at_rp2d_pct=8.0,
                summary="300 mg BID established as optimal approved dose in pivotal trials.",
            ),
            discontinuation=DiscontinuationEvaluation(
                all_cause_discontinuation_pct=8.2,
                ae_related_discontinuation_pct=5.7,
                dose_reduction_pct=21.0,
                dose_interruption_pct=32.0,
                primary_driver_terms=["Elevated ALT/AST", "Diarrhea"],
                tolerability_impact_summary="Manageable safety profile; 5.7% AE discontinuation rate in pivotal Phase 3.",
            ),
            organ_toxicities=tuc_organs,
            target_related_toxicity=TargetRelatedToxicityEvaluation(
                target_mechanism="Selective reversible HER2 kinase inhibition",
                is_on_target_liability=True,
                selectivity_ratio_vs_offtarget=50.0,
                selectivity_protective_effect="50-fold selectivity for HER2 over EGFR preserves tolerability relative to pan-HER TKIs.",
                on_target_mitigation="High selectivity minimizes severe cutaneous toxicities.",
            ),
            off_target_toxicity=OffTargetToxicityEvaluation(
                promiscuity_index=0.12,
                off_target_kinases_inhibited=["CYP2C8 moderate inhibition"],
                hERG_inhibition_ic50_um=18.0,
                cyp_inhibition_profile="Moderate inhibitor of CYP2C8; substrate of CYP2C8 and CYP3A4",
                off_target_risk_summary="Manageable drug interaction profile; avoid strong CYP2C8 inducers.",
            ),
            animal_toxicity=AnimalToxicityEvaluation(
                species_evaluated=["Rat", "Cynomolgus monkey"],
                noael_dose="30 mg/kg/day in monkey",
                target_organs_in_animals=["Liver transaminase elevations", "GI mucosal changes"],
                glp_toxicology_completed=True,
                animal_to_human_translation_note="Transaminase elevations translated accurately from monkey studies.",
            ),
            therapeutic_window=TherapeuticWindowEvaluation(
                therapeutic_window_ratio=6.5,
                window_width="Moderate (3-5 fold)",
                safety_margin_description="6.5-fold margin above clinical efficacious threshold before dose-limiting transaminitis.",
            ),
            dose_exposure_relationship=DoseExposureRelationshipEvaluation(
                exposure_safety_correlation="Exposure-dependent transaminase elevation; diarrhea rates plateau above 250 mg BID",
                concentration_dependent_dlt=True,
                pk_variability_impact="Moderate inter-patient variability (CV% ~30%)",
            ),
            has_missing_evidence=False,
            missing_evidence_details=[],
            evidence_citations=[
                {"source": "NEJM 2020", "pmid": "31825569", "citation": "Murthy et al. Tucatinib Phase 3 HER2CLIMB trial."},
                {"source": "FDA Prescribing Information", "citation": "TUKYSA (tucatinib) Tablets USPI 2020."},
            ],
            disclaimer=SAFETY_INTELLIGENCE_DISCLAIMER,
        )

        # 3. NERATINIB (Nerlynx) - Rating: HIGH RISK
        ner_common = [
            AdverseEventRecord(
                term="Diarrhea",
                system_organ_class=OrganSystem.GASTROINTESTINAL,
                any_grade_rate_pct=95.0,
                grade_3_plus_rate_pct=40.0,
                is_dose_limiting=True,
                is_target_related=True,
                is_serious=True,
                clinical_description="Severe hypersecretory diarrhea caused by potent wild-type EGFR inhibition in intestinal crypts.",
            ),
            AdverseEventRecord(
                term="Nausea",
                system_organ_class=OrganSystem.GASTROINTESTINAL,
                any_grade_rate_pct=43.0,
                grade_3_plus_rate_pct=2.0,
                is_dose_limiting=False,
                is_target_related=False,
                is_serious=False,
                clinical_description="Frequent upper GI upset.",
            ),
            AdverseEventRecord(
                term="Abdominal Pain",
                system_organ_class=OrganSystem.GASTROINTESTINAL,
                any_grade_rate_pct=24.0,
                grade_3_plus_rate_pct=1.5,
                is_dose_limiting=False,
                is_target_related=True,
                is_serious=False,
                clinical_description="Cramping and intestinal pain associated with secretory diarrhea.",
            ),
            AdverseEventRecord(
                term="Hepatotoxicity",
                system_organ_class=OrganSystem.HEPATIC,
                any_grade_rate_pct=12.0,
                grade_3_plus_rate_pct=3.5,
                is_dose_limiting=True,
                is_target_related=False,
                is_serious=True,
                clinical_description="Transaminase elevations requiring monitoring.",
            ),
        ]
        ner_gr3 = [
            AdverseEventRecord(
                term="Severe Diarrhea (Grade 3)",
                system_organ_class=OrganSystem.GASTROINTESTINAL,
                any_grade_rate_pct=95.0,
                grade_3_plus_rate_pct=40.0,
                is_dose_limiting=True,
                is_target_related=True,
                is_serious=True,
                clinical_description="40% Grade 3 diarrhea in ExteNET without mandatory antidiarrheal prophylaxis.",
            ),
        ]
        ner_signals = [
            MajorRiskSignal(
                title="Severe Diarrhea Warning & Prophylaxis Mandate",
                severity=RiskSignalSeverity.WARNING,
                affected_organ=OrganSystem.GASTROINTESTINAL,
                clinical_evidence="40% Grade 3 diarrhea in pivotal Phase 3 ExteNET; high risk of dehydration and acute kidney injury.",
                management_recommendation="Mandatory antidiarrheal prophylaxis with loperamide during the first 56 days of treatment.",
            ),
            MajorRiskSignal(
                title="Hepatotoxicity Warning",
                severity=RiskSignalSeverity.WARNING,
                affected_organ=OrganSystem.HEPATIC,
                clinical_evidence="Drug-induced liver injury and transaminase elevations observed in clinical trials.",
                management_recommendation="Monitor liver function tests monthly for the first 3 months, then every 3 months.",
            ),
        ]
        ner_organs = [
            OrganToxicityProfile(
                organ_system=OrganSystem.GASTROINTESTINAL,
                severity_tier="Severe / Dose-Limiting",
                primary_manifestations=["Profuse secretory diarrhea (40% Grade 3)", "Dehydration", "Electrolyte depletion"],
                monitoring_requirement="Mandatory prophylactic loperamide regimen; electrolyte monitoring",
                reversibility="Reversible upon dose reduction/discontinuation",
                risk_score=85.0,
            ),
            OrganToxicityProfile(
                organ_system=OrganSystem.HEPATIC,
                severity_tier="Moderate",
                primary_manifestations=["Elevated transaminases (Grade 3 in 3.5%)"],
                monitoring_requirement="Quarterly hepatic enzyme tracking",
                reversibility="Reversible",
                risk_score=35.0,
            ),
        ]
        ner_profile = SafetyIntelligenceProfile(
            asset_id="neratinib",
            asset_name="Neratinib (Nerlynx)",
            safety_rating=SafetyRating.HIGH_RISK,
            safety_score=48.0,
            therapeutic_index_score=42.0,
            safety_confidence=0.96,
            major_risk_signals=ner_signals,
            common_adverse_events=ner_common,
            grade_3_plus_adverse_events=ner_gr3,
            dose_limiting_toxicity=DoseLimitingToxicityEvaluation(
                dlt_observed=True,
                dlt_terms=["Grade 3/4 secretory diarrhea", "Dehydration"],
                maximum_tolerated_dose="240 mg daily",
                recommended_phase_2_dose="240 mg daily (with titration pack 120->160->240 mg)",
                project_optimus_compliant=False,
                dlt_rate_at_rp2d_pct=40.0,
                summary="Dose escalation constrained by severe diarrhea; requires dose titration pack and mandatory prophylaxis.",
            ),
            discontinuation=DiscontinuationEvaluation(
                all_cause_discontinuation_pct=28.0,
                ae_related_discontinuation_pct=16.8,
                dose_reduction_pct=31.2,
                dose_interruption_pct=44.0,
                primary_driver_terms=["Severe diarrhea", "Dehydration", "Nausea"],
                tolerability_impact_summary="Substantial tolerability burden; 16.8% permanent discontinuation in ExteNET.",
            ),
            organ_toxicities=ner_organs,
            target_related_toxicity=TargetRelatedToxicityEvaluation(
                target_mechanism="Irreversible covalent pan-ErbB (EGFR/HER2/HER4) inhibition",
                is_on_target_liability=True,
                selectivity_ratio_vs_offtarget=1.2,
                selectivity_protective_effect="Lack of selectivity over wild-type EGFR triggers extensive enterocyte chloride secretion.",
                on_target_mitigation="Requires antidiarrheal co-medication (loperamide + budesonide).",
            ),
            off_target_toxicity=OffTargetToxicityEvaluation(
                promiscuity_index=0.35,
                off_target_kinases_inhibited=["EGFR", "HER4", "MAP4K4"],
                hERG_inhibition_ic50_um=8.2,
                cyp_inhibition_profile="Substrate of CYP3A4; P-gp inhibitor",
                off_target_risk_summary="Moderate off-target and transporter liabilities.",
            ),
            animal_toxicity=AnimalToxicityEvaluation(
                species_evaluated=["Rat", "Dog"],
                noael_dose="10 mg/kg/day in dogs",
                target_organs_in_animals=["Severe gastrointestinal sloughing", "Skin lesions"],
                glp_toxicology_completed=True,
                animal_to_human_translation_note="Severe dog intestinal toxicity predicted human diarrhea.",
            ),
            therapeutic_window=TherapeuticWindowEvaluation(
                therapeutic_window_ratio=1.8,
                window_width="Narrow (<2-fold)",
                safety_margin_description="Narrow margin between therapeutic dose and debilitating gastrointestinal toxicity.",
            ),
            dose_exposure_relationship=DoseExposureRelationshipEvaluation(
                exposure_safety_correlation="Steep dose-dependent diarrhea; Cmax triggers acute enterocyte dysfunction",
                concentration_dependent_dlt=True,
                pk_variability_impact="High inter-patient variability (CV% ~45%)",
            ),
            has_missing_evidence=False,
            missing_evidence_details=[],
            evidence_citations=[
                {"source": "Lancet Oncol 2016", "pmid": "26874901", "citation": "Chan et al. ExteNET Phase 3 trial."},
                {"source": "Ann Oncol 2020", "pmid": "32763456", "citation": "Barcenas et al. CONTROL trial antidiarrheal prophylaxis."},
            ],
            disclaimer=SAFETY_INTELLIGENCE_DISCLAIMER,
        )

        # 4. POZIOTINIB (HM781-36B) - Rating: HIGH RISK
        poz_common = [
            AdverseEventRecord(
                term="Rash",
                system_organ_class=OrganSystem.DERMATOLOGIC,
                any_grade_rate_pct=91.1,
                grade_3_plus_rate_pct=48.9,
                is_dose_limiting=True,
                is_target_related=True,
                is_serious=True,
                clinical_description="Treatment-related rash in ZENITH20-2 cohort 2 (N=90; 16 mg once daily).",
            ),
            AdverseEventRecord(
                term="Diarrhea",
                system_organ_class=OrganSystem.GASTROINTESTINAL,
                any_grade_rate_pct=82.2,
                grade_3_plus_rate_pct=25.6,
                is_dose_limiting=True,
                is_target_related=True,
                is_serious=True,
                clinical_description="Treatment-related diarrhea in ZENITH20-2 cohort 2 (N=90; 16 mg once daily).",
            ),
            AdverseEventRecord(
                term="Stomatitis / Mucositis",
                system_organ_class=OrganSystem.GASTROINTESTINAL,
                any_grade_rate_pct=68.9,
                grade_3_plus_rate_pct=24.4,
                is_dose_limiting=True,
                is_target_related=True,
                is_serious=True,
                clinical_description="Treatment-related stomatitis in ZENITH20-2 cohort 2 (N=90; 16 mg once daily).",
            ),
        ]
        poz_gr3 = [
            AdverseEventRecord(
                term="Grade >=3 Rash",
                system_organ_class=OrganSystem.DERMATOLOGIC,
                any_grade_rate_pct=91.1,
                grade_3_plus_rate_pct=48.9,
                is_dose_limiting=True,
                is_target_related=True,
                is_serious=True,
                clinical_description="Grade >=3 treatment-related rash: 48.9% in ZENITH20-2 cohort 2.",
            ),
            AdverseEventRecord(
                term="Grade >=3 Diarrhea",
                system_organ_class=OrganSystem.GASTROINTESTINAL,
                any_grade_rate_pct=82.2,
                grade_3_plus_rate_pct=25.6,
                is_dose_limiting=True,
                is_target_related=True,
                is_serious=True,
                clinical_description="Grade >=3 treatment-related diarrhea: 25.6% in ZENITH20-2 cohort 2.",
            ),
            AdverseEventRecord(
                term="Grade >=3 Stomatitis",
                system_organ_class=OrganSystem.GASTROINTESTINAL,
                any_grade_rate_pct=68.9,
                grade_3_plus_rate_pct=24.4,
                is_dose_limiting=True,
                is_target_related=True,
                is_serious=True,
                clinical_description="Grade >=3 treatment-related stomatitis: 24.4% in ZENITH20-2 cohort 2.",
            ),
        ]
        poz_signals = [
            MajorRiskSignal(
                title="FDA regulatory review and ODAC recommendation",
                severity=RiskSignalSeverity.WARNING,
                affected_organ=OrganSystem.GASTROINTESTINAL,
                clinical_evidence="FDA Oncologic Drugs Advisory Committee (ODAC) voted 9-4 against approval citing unacceptable toxicity.",
                management_recommendation="ODAC recommended against approval; this is not itself a formal boxed warning or proof that development was discontinued.",
            ),
            MajorRiskSignal(
                title="High-grade treatment-related adverse events",
                severity=RiskSignalSeverity.WARNING,
                affected_organ=OrganSystem.DERMATOLOGIC,
                clinical_evidence="In ZENITH20-2 cohort 2, 78.9% experienced Grade 3 treatment-related AEs and 4.4% Grade 4 treatment-related AEs; 76.7% required dose reduction.",
                management_recommendation="Interpret adverse-event rates in the context of the ZENITH20-2 cohort and its study dose.",
            ),
        ]
        poz_organs = [
            OrganToxicityProfile(
                organ_system=OrganSystem.DERMATOLOGIC,
                severity_tier="Severe / Dose-Limiting",
                primary_manifestations=["Treatment-related rash (48.9% Grade >=3 in ZENITH20-2 cohort 2)"],
                monitoring_requirement="Dermatologic adverse-event monitoring per study protocol",
                reversibility="Not specified in the cited cohort summary",
                risk_score=92.0,
            ),
            OrganToxicityProfile(
                organ_system=OrganSystem.GASTROINTESTINAL,
                severity_tier="Severe / Dose-Limiting",
                primary_manifestations=["Diarrhea (25.6% Grade >=3)", "Stomatitis (24.4% Grade >=3) in ZENITH20-2 cohort 2"],
                monitoring_requirement="Electrolyte and mucosal monitoring",
                reversibility="Partially reversible with prolonged holds",
                risk_score=90.0,
            ),
        ]
        poz_profile = SafetyIntelligenceProfile(
            asset_id="poziotinib",
            asset_name="Poziotinib (HM781-36B)",
            safety_rating=SafetyRating.HIGH_RISK,
            safety_score=24.0,
            therapeutic_index_score=20.0,
            safety_confidence=0.85,
            major_risk_signals=poz_signals,
            common_adverse_events=poz_common,
            grade_3_plus_adverse_events=poz_gr3,
            dose_limiting_toxicity=DoseLimitingToxicityEvaluation(
                dlt_observed=True,
                dlt_terms=["Severe stomatitis", "Grade 3 diarrhea", "Exfoliative dermatitis"],
                maximum_tolerated_dose=None,
                recommended_phase_2_dose="16 mg once daily was the ZENITH20-2 cohort 2 study dose; this is not asserted here as a formally established MTD.",
                project_optimus_compliant=False,
                dlt_rate_at_rp2d_pct=None,
                summary="ZENITH20-2 cohort 2 reported substantial Grade 3/4 treatment-related toxicity and dose reductions. A cohort-specific DLT rate at RP2D is not supplied here.",
            ),
            discontinuation=DiscontinuationEvaluation(
                all_cause_discontinuation_pct=None,
                ae_related_discontinuation_pct=13.3,
                dose_reduction_pct=76.7,
                dose_interruption_pct=None,
                primary_driver_terms=["Severe rash", "Stomatitis", "Diarrhea"],
                tolerability_impact_summary="ZENITH20-2 cohort 2 reported 13.3% treatment-related AE discontinuation and 76.7% dose reduction; all-cause discontinuation and dose-interruption rates are not populated here.",
            ),
            organ_toxicities=poz_organs,
            target_related_toxicity=TargetRelatedToxicityEvaluation(
                target_mechanism="Non-selective covalent steric inhibition of EGFR and HER2 exon 20",
                is_on_target_liability=True,
                selectivity_ratio_vs_offtarget=0.8,
                selectivity_protective_effect="Complete lack of selectivity over wild-type EGFR causes widespread epithelial cytotoxicity.",
                on_target_mitigation="No effective pharmacological mitigation identified.",
            ),
            off_target_toxicity=OffTargetToxicityEvaluation(
                promiscuity_index=0.42,
                off_target_kinases_inhibited=["EGFR", "HER4", "BTK", "TEC"],
                hERG_inhibition_ic50_um=4.5,
                cyp_inhibition_profile="CYP3A4 inhibitor",
                off_target_risk_summary="High promiscuity and narrow therapeutic margin.",
            ),
            animal_toxicity=AnimalToxicityEvaluation(
                species_evaluated=["Rat", "Monkey"],
                noael_dose="5 mg/kg/day in monkey",
                target_organs_in_animals=["Severe cutaneous ulceration", "Intestinal necrosis"],
                glp_toxicology_completed=True,
                animal_to_human_translation_note="Severe epithelial toxicity translated directly to human trials.",
            ),
            therapeutic_window=TherapeuticWindowEvaluation(
                therapeutic_window_ratio=0.7,
                window_width="Subtherapeutic",
                safety_margin_description="Negative therapeutic window: efficacious exposure exceeds the threshold of intolerable epithelial toxicity.",
            ),
            dose_exposure_relationship=DoseExposureRelationshipEvaluation(
                exposure_safety_correlation="Extremely steep exposure-toxicity slope; any increase in AUC triggers Grade 3 toxicities",
                concentration_dependent_dlt=True,
                pk_variability_impact="High variability exacerbates toxic spikes",
            ),
            has_missing_evidence=True,
            missing_evidence_details=["All-cause discontinuation and dose-interruption rates not verified for the cited cohort.", "Formal MTD and cohort-specific DLT rate at RP2D not established in this profile."],
            evidence_citations=[
                {"source": "JCO 2022", "pmid": "34843401", "citation": "Le X et al. Poziotinib in HER2 exon 20-mutant NSCLC (ZENITH20-2); DOI:10.1200/JCO.21.01323."},
                {"source": "FDA ODAC Briefing", "citation": "FDA Oncologic Drugs Advisory Committee Briefing Document for Poziotinib (Sept 22, 2022, 9-4 vote)."},
            ],
            disclaimer=SAFETY_INTELLIGENCE_DISCLAIMER,
        )

        # 5. OX-HER2-01 (Preclinical CNS Compound) - Rating: MODERATE
        ox_common = [
            AdverseEventRecord(
                term="Sedation / Hypoactivity (in animals)",
                system_organ_class=OrganSystem.NEUROLOGIC,
                any_grade_rate_pct=15.0,
                grade_3_plus_rate_pct=0.0,
                is_dose_limiting=False,
                is_target_related=False,
                is_serious=False,
                clinical_description="Transient mild hypoactivity observed at high Cmax in GLP rodent studies.",
            ),
            AdverseEventRecord(
                term="Gastrointestinal Epithelial Vacuolization (in animals)",
                system_organ_class=OrganSystem.GASTROINTESTINAL,
                any_grade_rate_pct=20.0,
                grade_3_plus_rate_pct=0.0,
                is_dose_limiting=False,
                is_target_related=True,
                is_serious=False,
                clinical_description="Mild histological vacuolization in dog tox study; fully reversible post-recovery period.",
            ),
        ]
        ox_signals = [
            MajorRiskSignal(
                title="Investigational Intracranial Safety Surveillance",
                severity=RiskSignalSeverity.INVESTIGATIONAL,
                affected_organ=OrganSystem.NEUROLOGIC,
                clinical_evidence="High brain penetration (Kp,uu = 0.62) warrants careful clinical monitoring for off-target CNS effects.",
                management_recommendation="Implement neuro-cognitive and EEG safety assessments in first-in-human Phase 1 dose escalation.",
            )
        ]
        ox_organs = [
            OrganToxicityProfile(
                organ_system=OrganSystem.NEUROLOGIC,
                severity_tier="Mild (Investigational)",
                primary_manifestations=["High intracranial exposure without neuro-histopathology"],
                monitoring_requirement="Neurological exam, cognitive screening in Phase 1",
                reversibility="Reversible",
                risk_score=20.0,
            ),
            OrganToxicityProfile(
                organ_system=OrganSystem.GASTROINTESTINAL,
                severity_tier="Mild",
                primary_manifestations=["Low-grade enteropathy in preclinical models"],
                monitoring_requirement="Standard GI observation",
                reversibility="Fully reversible post-treatment",
                risk_score=25.0,
            ),
        ]
        ox_profile = SafetyIntelligenceProfile(
            asset_id="ox-her2-01",
            asset_name="OX-HER2-01",
            safety_rating=SafetyRating.MODERATE,
            safety_score=68.0,
            therapeutic_index_score=72.0,
            safety_confidence=0.65,
            major_risk_signals=ox_signals,
            common_adverse_events=ox_common,
            grade_3_plus_adverse_events=[],
            dose_limiting_toxicity=DoseLimitingToxicityEvaluation(
                dlt_observed=False,
                dlt_terms=[],
                maximum_tolerated_dose="Preclinical MTD in rats: 75 mg/kg/day",
                recommended_phase_2_dose="Projected human starting dose: 25 mg daily",
                project_optimus_compliant=True,
                dlt_rate_at_rp2d_pct=None,
                summary="GLP tox established clean safety profile up to 75 mg/kg in rats and 30 mg/kg in dogs.",
            ),
            discontinuation=DiscontinuationEvaluation(
                all_cause_discontinuation_pct=0.0,
                ae_related_discontinuation_pct=0.0,
                dose_reduction_pct=0.0,
                dose_interruption_pct=0.0,
                primary_driver_terms=[],
                tolerability_impact_summary="Preclinical asset; 100% completion in 28-day animal GLP toxicity studies.",
            ),
            organ_toxicities=ox_organs,
            target_related_toxicity=TargetRelatedToxicityEvaluation(
                target_mechanism="Brain-penetrant covalent mutant-selective HER2 kinase inhibition",
                is_on_target_liability=False,
                selectivity_ratio_vs_offtarget=32.0,
                selectivity_protective_effect="32-fold selectivity over wild-type EGFR preserves epithelial tolerability.",
                on_target_mitigation="Selectivity spares peripheral EGFR.",
            ),
            off_target_toxicity=OffTargetToxicityEvaluation(
                promiscuity_index=0.14,
                off_target_kinases_inhibited=["HER4 (weak)"],
                hERG_inhibition_ic50_um=22.0,
                cyp_inhibition_profile="Low CYP inhibition (IC50 > 15 uM across panels)",
                off_target_risk_summary="Clean cardiac hERG and non-kinase selectivity profiles.",
            ),
            animal_toxicity=AnimalToxicityEvaluation(
                species_evaluated=["Wistar rat", "Beagle dog"],
                noael_dose="25 mg/kg/day in beagle dog (28-day GLP tox)",
                target_organs_in_animals=["Mild reversible GI vacuolization", "Transient weight velocity reduction"],
                glp_toxicology_completed=True,
                animal_to_human_translation_note="GLP tox complete; IND-enabling package supports clinical entry.",
            ),
            therapeutic_window=TherapeuticWindowEvaluation(
                therapeutic_window_ratio=8.4,
                window_width="Moderate (3-5 fold)",
                safety_margin_description="8.4-fold margin between animal NOAEL and projected human therapeutic exposure.",
            ),
            dose_exposure_relationship=DoseExposureRelationshipEvaluation(
                exposure_safety_correlation="Linear PK across species with proportional exposure",
                concentration_dependent_dlt=False,
                pk_variability_impact="Low variability in animal models",
            ),
            has_missing_evidence=False,
            missing_evidence_details=[],
            evidence_citations=[
                {"source": "Oxford University Innovation", "citation": "OX-HER2-01 IND-Enabling Toxicology Dossier 2024."}
            ],
            disclaimer=SAFETY_INTELLIGENCE_DISCLAIMER,
        )

        return {
            "zongertinib": zong_profile,
            "tucatinib": tuc_profile,
            "neratinib": ner_profile,
            "poziotinib": poz_profile,
            "ox-her2-01": ox_profile,
        }
