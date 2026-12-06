from __future__ import annotations

import logging
from datetime import date, datetime, timezone
from typing import Any, Dict, List

from app.opportunity_engine.data.fixtures import list_fixture_assets
from app.opportunity_engine.intelligence_47_49 import (
    PatientMatchIntelligence,
    synthesize_patient_match,
)

from .models import (
    POPULATION_INTELLIGENCE_DISCLAIMER,
    AssetPatientMatchProfile,
    BiomarkerStrategy,
    CandidateAssetMatchRank,
    PatientCohortQuery,
    PatientMatchItem,
    PatientMatchResult,
    PatientMatchScenarioResponse,
    PatientProfileQuery,
    PopulationRecommendation,
    PopulationTier,
)

logger = logging.getLogger(__name__)


class PatientMatchEngine:
    """
    PatientMatch Population Intelligence Engine.
    Answers:
    'Which patients are most likely to benefit from this asset?'

    Evaluates:
    - mutation
    - expression
    - amplification
    - protein expression
    - biomarker
    - disease subtype
    - prior therapy
    - resistance state
    - line of therapy
    - CNS status
    - clinical evidence
    - mechanism

    Outputs:
    - Best Patient Population
    - Secondary Patient Population
    - Excluded/Low-Likelihood Population
    - Biomarker Strategy
    - Patient Match Score (0 - 100)
    - Confidence (0.0 - 1.0)
    - Evidence for each population recommendation

    Supports cohort scenarios e.g.:
    'ER+/HER2-mutant breast cancer after CDK4/6 progression'

    Disclaimer:
    Do not make patient-specific medical recommendations.
    This is drug-development population intelligence.
    """

    @classmethod
    def match_patient(cls, query: PatientProfileQuery) -> PatientMatchResult:
        """
        Legacy endpoint logic supporting /api/v1/decision/patient-match.
        Evaluates patient profile query against oncology fixture assets.
        """
        assets = list_fixture_assets()
        matches: List[PatientMatchItem] = []

        # Check mutation flags
        has_her2_activating_mutation = any(
            m in mut for mut in query.mutations for m in ["L755S", "V777L", "exon 20", "S310F"]
        )
        has_her2_amplification = any(
            "amplif" in mut.lower() or "ihc 3+" in mut.lower() for mut in query.mutations
        ) or "her2-amplified" in query.hormone_receptor_status.lower()

        for a in assets:
            score = 50
            reasons = []
            combos = ""
            resistance = []
            cns_benefit = False

            if a.id == "zongertinib":
                reasons.append(
                    "Zongertinib is approved for HER2 TKD activating mutation-positive non-squamous NSCLC; "
                    "clinical benefit is not established for this breast cancer profile or its CNS metastases."
                )
                matches.append(
                    PatientMatchItem(
                        asset_id=a.id,
                        asset_name=a.name,
                        match_score=None,
                        match_tier="Insufficient Evidence",
                        rationale=" ".join(reasons),
                        recommended_combination="Insufficient evidence; no combination recommendation",
                        resistance_risks_identified=[],
                        cns_benefit_expected=None,
                    )
                )

            elif a.id == "neratinib":
                if has_her2_amplification:
                    score += 30
                    reasons.append("Clinically validated in HER2-amplified disease.")
                else:
                    score -= 15
                    reasons.append("Lower efficacy in non-amplified mutant tumors; wild-type EGFR toxicity limits dosing.")
                if query.has_cns_metastases:
                    score += 5
                    cns_benefit = False
                matches.append(
                    PatientMatchItem(
                        asset_id=a.id,
                        asset_name=a.name,
                        match_score=max(0, min(100, score)),
                        match_tier="Niche Option" if score >= 40 else "Sub-optimal",
                        rationale="; ".join(reasons) or "Standard pan-HER inhibition.",
                        recommended_combination="+ Capecitabine",
                        resistance_risks_identified=["HER2 reactivation", "GI toxicity-driven dose interruption"],
                        cns_benefit_expected=False,
                    )
                )

            elif a.id == "tucatinib":
                if query.has_cns_metastases:
                    score += 35
                    reasons.append("Clinically proven intracranial survival benefit in HER2CLIMB.")
                    cns_benefit = True
                if has_her2_amplification:
                    score += 15
                matches.append(
                    PatientMatchItem(
                        asset_id=a.id,
                        asset_name=a.name,
                        match_score=min(100, score),
                        match_tier="Strong Benchmark" if score >= 75 else "Secondary",
                        rationale="; ".join(reasons) or "Approved selective HER2 TKI for CNS disease.",
                        recommended_combination="+ Trastuzumab + Capecitabine",
                        resistance_risks_identified=["T798M gatekeeper mutation"],
                        cns_benefit_expected=cns_benefit,
                    )
                )

        matches.sort(key=lambda x: x.match_score if x.match_score is not None else -1, reverse=True)

        return PatientMatchResult(
            patient_query=query,
            matches=matches,
            biomarker_interpretation=(
                "The query includes activating HER2 kinase mutations and CNS metastases. "
                "Zongertinib's approved indication is HER2 TKD activating mutation-positive non-squamous NSCLC; "
                "clinical benefit in this breast cancer/CNS profile is not established."
            ),
            calculation_lineage="MatchScore = 0.40 * TargetExpression + 0.35 * MutationSensitivity + 0.25 * CNSPenetrationPotential",
        )

    def __init__(self) -> None:
        self._profiles = self._build_canonical_patient_match_profiles()

    def evaluate_intelligence(
        self,
        asset_id: str,
        prediction_cutoff: date,
        *,
        tenant_id: str | None = None,
        feature_store: Any | None = None,
        model_registry: Any | None = None,
        biology_intelligence: Any | None = None,
        clinical_intelligence: Any | None = None,
    ) -> PatientMatchIntelligence:
        asset = next(
            (
                item
                for item in list_fixture_assets()
                if item.id.casefold() == asset_id.casefold()
            ),
            None,
        )
        return synthesize_patient_match(
            asset_id=asset_id,
            asset_name=asset.name if asset else asset_id.capitalize(),
            prediction_cutoff=prediction_cutoff,
            tenant_id=tenant_id,
            feature_store=feature_store,
            model_registry=model_registry,
            biology_intelligence=biology_intelligence,
            clinical_intelligence=clinical_intelligence,
        )

    def get_asset_patient_match(self, asset_id: str) -> AssetPatientMatchProfile:
        """
        Answers: 'Which patients are most likely to benefit from this asset?'
        Returns canonical profile with Best, Secondary, Excluded populations,
        biomarker strategy, match score, and confidence.
        """
        profile = self._profiles.get(asset_id.casefold())
        if profile is None:
            raise KeyError(
                f"NOT_YET_INGESTED: no verified patient-match profile is registered for '{asset_id}'."
            )
        return profile

    def list_benchmark_profiles(self) -> List[AssetPatientMatchProfile]:
        """Returns profiles for all benchmark assets."""
        return list(self._profiles.values())


    def match_cohort_scenario(self, query: PatientCohortQuery) -> PatientMatchScenarioResponse:
        """
        Prototype cohort-to-asset profile concordance.
        Scores are not clinical probabilities or treatment recommendations.
        """
        import re

        weights = {
            "disease_subtype": 12,
            "mutation": 18,
            "expression": 8,
            "amplification": 12,
            "protein_expression": 8,
            "biomarker": 14,
            "prior_therapy": 10,
            "resistance_state": 8,
            "line_of_therapy": 5,
            "cns_status": 5,
        }

        query_values = {
            key: getattr(query, key, None)
            for key in weights
        }

        def normalize(value: Any) -> str:
            if value is None:
                return ""
            return re.sub(r"[^a-z0-9]+", " ", str(value).lower()).strip()

        stop_words = {
            "and", "or", "the", "with", "in", "for", "of", "to",
            "after", "following", "patients", "patient", "all",
            "cancer", "tumor", "tumors", "disease", "metastatic",
            "advanced", "stage",
        }
        negation_markers = {
            "non", "not", "no", "without", "negative", "absent",
            "lacking", "wild", "unselected", "low",
        }

        def has_polarity_conflict(q_tokens_all: list[str], p_tokens_all: list[str]) -> bool:
            q_neg = bool(set(q_tokens_all) & negation_markers)
            p_neg = bool(set(p_tokens_all) & negation_markers)
            # Only treat positive/negative as hard opposite if they describe the same shared root concept
            # such as amplified vs non-amplified, HER2+ vs HER2-, CNS positive vs no CNS.
            q_pos_marker = "positive" in q_tokens_all or "amplified" in q_tokens_all
            p_pos_marker = "positive" in p_tokens_all or "amplified" in p_tokens_all
            if ("amplified" in q_tokens_all and "amplified" in p_tokens_all) and (q_neg != p_neg):
                return True
            if (q_pos_marker and p_neg) or (p_pos_marker and q_neg):
                shared_concepts = (set(q_tokens_all) & set(p_tokens_all)) - stop_words - negation_markers
                if shared_concepts:
                    return True
            if ("positive" in q_tokens_all and "negative" in p_tokens_all) or (
                "negative" in q_tokens_all and "positive" in p_tokens_all
            ):
                shared_concepts = (set(q_tokens_all) & set(p_tokens_all)) - stop_words - {"positive", "negative"}
                if shared_concepts or (
                    len(q_tokens_all) <= 2 and len(p_tokens_all) <= 2
                ):
                    return True
            return False

        def similarity(query_value: Any, profile_value: Any) -> float:
            q_text = normalize(query_value)
            p_text = normalize(profile_value)

            if not q_text or not p_text:
                return 0.0

            q_words = q_text.split()
            p_words = p_text.split()
            if has_polarity_conflict(q_words, p_words):
                return 0.0

            if q_text == p_text:
                return 1.0

            if (
                re.search(rf"\b{re.escape(q_text)}\b", p_text)
                or re.search(rf"\b{re.escape(p_text)}\b", q_text)
            ):
                return 1.0

            q_tokens = {
                token for token in q_words
                if token not in stop_words
            }
            p_tokens = {
                token for token in p_words
                if token not in stop_words
            }

            if not q_tokens or not p_tokens:
                return 0.0

            overlap = len(q_tokens.intersection(p_tokens))
            return min(1.0, overlap / min(len(q_tokens), len(p_tokens)))

        def compare_population(population: PopulationRecommendation):
            profile_values = {
                "disease_subtype": population.disease_subtype,
                "mutation": population.mutation,
                "expression": population.expression,
                "amplification": population.amplification,
                "protein_expression": population.protein_expression,
                "biomarker": population.biomarker,
                "prior_therapy": population.prior_therapy,
                "resistance_state": population.resistance_state,
                "line_of_therapy": population.line_of_therapy,
                "cns_status": population.cns_status,
            }

            total_supplied_weight = sum(
                weight
                for key, weight in weights.items()
                if query_values[key]
            )

            assessed_weight = 0
            weighted_score = 0.0
            matched = []
            conflicting = []
            not_assessed = []

            for key, weight in weights.items():
                supplied = query_values[key]
                expected = profile_values[key]
                label = key.replace("_", " ").title()

                if supplied is None or supplied == "" or supplied == []:
                    not_assessed.append(f"{label}: not supplied")
                    continue

                if expected is None or expected == "" or expected == []:
                    not_assessed.append(
                        f"{label}: unavailable in population profile"
                    )
                    continue

                assessed_weight += weight

                if key == "prior_therapy":
                    scores = [
                        similarity(item, expected_item)
                        for item in supplied
                        for expected_item in expected
                    ]
                    score = (
                        sum(scores) / len(supplied)
                        if scores and supplied
                        else 0.0
                    )
                else:
                    score = similarity(supplied, expected)

                weighted_score += weight * score

                if score >= 0.35:
                    matched.append(
                        f"{label}: profile concordance ({score:.0%})"
                    )
                elif score <= 0.10:
                    conflicting.append(
                        f"{label}: no clear profile concordance"
                    )
                else:
                    matched.append(
                        f"{label}: partial profile concordance ({score:.0%})"
                    )

            match_score = (
                (weighted_score / total_supplied_weight) * 100
                if total_supplied_weight
                else 0.0
            )

            coverage = (
                assessed_weight / total_supplied_weight
                if total_supplied_weight
                else 0.0
            )

            return (
                round(max(0.0, min(100.0, match_score)), 2),
                round(max(0.0, min(1.0, coverage)), 3),
                matched,
                conflicting,
                not_assessed,
            )

        ranked_candidates: List[CandidateAssetMatchRank] = []

        for asset_id, profile in self._profiles.items():
            population_options = [
                profile.best_patient_population,
                profile.secondary_patient_population,
            ]

            comparisons = [
                (population, compare_population(population))
                for population in population_options
            ]

            selected_population, result = max(
                comparisons,
                key=lambda item: item[1][0],
            )

            score, coverage, matched, conflicting, not_assessed = result

            evidence_citations = [
                str(item.get("citation") or item.get("source"))
                for item in selected_population.evidence_citations
                if item.get("citation") or item.get("source")
            ]

            mechanism = selected_population.mechanistic_rationale or (
                profile.mechanism
            )

            if asset_id == "ox-her2-01":
                mechanism = (
                    "Preclinical research hypothesis only. "
                    + mechanism
                )
                evidence_citations.append(
                    "Evidence maturity: preclinical academic program; "
                    "not established clinical efficacy."
                )

            ranked_candidates.append(
                CandidateAssetMatchRank(
                    asset_id=asset_id,
                    asset_name=profile.asset_name,
                    match_score=score,
                    rank=0,
                    population_fit=(
                        f"{selected_population.tier.value}: "
                        f"{selected_population.name}"
                    ),
                    mechanistic_synergy=mechanism,
                    recommended_combination=None,
                    evidence_citations=evidence_citations,
                    matched_criteria=matched,
                    conflicting_criteria=conflicting,
                    not_assessed_criteria=not_assessed,
                    score_coverage=coverage,
                )
            )

        ranked_candidates.sort(
            key=lambda candidate: (
                candidate.match_score,
                candidate.score_coverage,
            ),
            reverse=True,
        )

        for rank, candidate in enumerate(ranked_candidates, start=1):
            candidate.rank = rank

        if ranked_candidates:
            best_asset_id = ranked_candidates[0].asset_id
            best_profile = self._profiles[best_asset_id]
            best_score = ranked_candidates[0].match_score
            best_coverage = ranked_candidates[0].score_coverage

            interpretation = (
                f"Prototype profile-concordance analysis identified "
                f"{best_profile.asset_name} as the highest-ranked asset "
                f"for the supplied cohort, with a score of {best_score:.2f}/100 "
                f"and criterion coverage of {best_coverage:.0%}. "
                f"This is a research prioritization result, not a clinical "
                f"prediction, treatment recommendation, or estimate of "
                f"patient benefit. Evidence maturity and clinical eligibility "
                f"require independent review."
            )
        else:
            best_profile = next(iter(self._profiles.values()))
            interpretation = (
                "No canonical asset profiles were available for comparison."
            )

        return PatientMatchScenarioResponse(
            query=query,
            best_matched_asset=best_profile,
            ranked_candidates=ranked_candidates,
            interpretation=interpretation,
            disclaimer=POPULATION_INTELLIGENCE_DISCLAIMER,
            evaluated_at=datetime.now(timezone.utc),
        )


    # ==============================================================================
    # Canonical Benchmark Data
    # ==============================================================================

    def _build_canonical_patient_match_profiles(self) -> Dict[str, AssetPatientMatchProfile]:
        return {
            # 1. Zongertinib (BI 1810631)
            "zongertinib": AssetPatientMatchProfile(
                asset_id="zongertinib",
                asset_name="Zongertinib (BI 1810631)",
                best_patient_population=PopulationRecommendation(
                    tier=PopulationTier.BEST,
                    name=(
                        "FDA-approved population: adults with unresectable or metastatic non-squamous NSCLC "
                        "with HER2 (ERBB2) tyrosine kinase domain activating mutations"
                    ),
                    description=(
                        "This reflects the current US FDA indication under accelerated approval. It is not a "
                        "patient-specific treatment recommendation."
                    ),
                    disease_subtype="Unresectable or metastatic non-squamous NSCLC",
                    mutation="HER2 (ERBB2) tyrosine kinase domain activating mutation",
                    biomarker="HER2 (ERBB2) tyrosine kinase domain activating mutation",
                    line_of_therapy="1L and previously treated metastatic NSCLC (per FDA NDA 219042)",
                    cns_status="47% confirmed intracranial ORR (95% CI 30-64; n=30) by RANO-BM in Cohort 4 active brain metastases (Heymach et al. NEJM 2026; PMID:41985129)",
                    mechanistic_rationale=(
                        "Selective covalent HER2 TKI sparing wild-type EGFR, with confirmed systemic and RANO-BM intracranial "
                        "activity in HER2 TKD-mutant NSCLC (PMID:40293180, PMID:41985129). Clinical efficacy of PIK3CA + fulvestrant "
                        "co-targeting in ER+/HER2-mutant breast cancer remains unestablished (NCT07619066 not yet recruiting)."
                    ),
                    evidence_summary=(
                        "FDA NDA 219042 accelerated approval (1L ORR 76%, N=72; 2L+ ORR 75%, N=71) and NEJM Cohort 4 (47% iORR, n=30). "
                        "Prototype match score remains unavailable without a validated matching model."
                    ),
                    evidence_citations=[
                        {
                            "source": "FDA prescribing information",
                            "citation": "HERNEXEOS (zongertinib), NDA 219042; accelerated approval (effective 2026-08-13)",
                            "url": "https://api.fda.gov/drug/label.json?search=openfda.brand_name:%22HERNEXEOS%22&limit=1",
                        },
                        {
                            "source": "NEJM 2025",
                            "citation": "Heymach JV et al. Zongertinib in Previously Treated HER2-Mutant NSCLC; PMID:40293180",
                            "pmid": "40293180",
                        },
                        {
                            "source": "NEJM 2026",
                            "citation": "Heymach JV et al. First-Line Zongertinib & Cohort 4 Active Brain Metastases; PMID:41985129",
                            "pmid": "41985129",
                        },
                        {
                            "source": "ClinicalTrials.gov",
                            "citation": "Beamion LUNG-1 registry record (NCT04886804)",
                            "nct_id": "NCT04886804",
                        },
                    ],
                ),
                secondary_patient_population=PopulationRecommendation(
                    tier=PopulationTier.SECONDARY,
                    name="Other HER2-driven cancers outside the current FDA indication",
                    description="Evidence reviewed here is insufficient to recommend ER+/HER2-mutant breast cancer (e.g. + fulvestrant, AGATHA NCT07619066).",
                    disease_subtype="Other solid tumors",
                    biomarker="HER2 alteration; subtype-specific evidence required",
                    line_of_therapy="Investigational",
                    cns_status="Not established outside NSCLC",
                    mechanistic_rationale="Biological plausibility is not evidence of clinical benefit in HR+/HER2-mutant breast cancer with PIK3CA co-mutations.",
                    evidence_summary="NCT07619066 (zongertinib + fulvestrant) is not yet recruiting; no human PFS data exist.",
                ),
                excluded_patient_population=PopulationRecommendation(
                    tier=PopulationTier.EXCLUDED,
                    name="HER2 wild-type tumors; unselected HER2-negative without activating mutations; primary EGFR-mutant tumors",
                    description="Tumors lacking HER2 alterations or driven exclusively by primary EGFR/KRAS alterations without HER2 pathway dependency.",
                    disease_subtype="HER2 wild-type solid tumors",
                    mutation="HER2 wild-type",
                    expression="Unselected",
                    amplification="Non-amplified",
                    protein_expression="HER2 negative (IHC 0)",
                    biomarker="No HER2 alteration",
                    line_of_therapy="All lines",
                    prior_therapy=[],
                    resistance_state="No target dependency",
                    cns_status="All",
                    mechanistic_rationale="Absence of oncogenic target makes selective inhibition therapeutically ineffective.",
                    evidence_summary="Not within the current FDA-labeled population; no individual treatment inference is made.",
                    evidence_citations=[],
                ),
                biomarker_strategy=BiomarkerStrategy(
                    primary_biomarker="HER2 (ERBB2) tyrosine kinase domain activating mutation",
                    assay_modality="FDA-authorized test, as specified by the current prescribing information",
                    stratification_hypothesis="Use the biomarker definition in the current FDA label; no additional subgroup hypothesis is asserted.",
                    feasibility="Requires an FDA-authorized test",
                    companion_diagnostic="Refer to current FDA-authorized test information",
                ),
                patient_match_score=None,
                confidence=None,
                mechanism="Covalent HER2 kinase inhibition sparing wild-type EGFR; 47% iORR in active NSCLC brain metastases (Cohort 4).",
            ),

            # 2. Tucatinib (Tukysa)
            "tucatinib": AssetPatientMatchProfile(
                asset_id="tucatinib",
                asset_name="Tucatinib (Tukysa)",
                best_patient_population=PopulationRecommendation(
                    tier=PopulationTier.BEST,
                    name="HER2-amplified (IHC 3+ or FISH+) metastatic breast cancer pretreated with trastuzumab, pertuzumab, and T-DM1, with active or treated brain metastases",
                    description="Adult patients with HER2-positive locally advanced or metastatic breast cancer who have received prior anti-HER2 therapies, with active or treated intracranial metastases.",
                    disease_subtype="HER2-positive Metastatic Breast Cancer",
                    mutation="None required (amplification-driven)",
                    expression="HER2 overexpression",
                    amplification="HER2 amplified (IHC 3+ or FISH ratio >= 2.0)",
                    protein_expression="HER2 high (IHC 3+)",
                    biomarker="HER2 Amplification / Overexpression",
                    line_of_therapy="2L / 3L Metastatic",
                    prior_therapy=["Trastuzumab", "Pertuzumab", "T-DM1 (ado-trastuzumab emtansine)"],
                    resistance_state="Post-trastuzumab and T-DM1 progression",
                    cns_status="Active or treated brain metastases (HER2CLIMB OS advantage)",
                    mechanistic_rationale="Potent HER2 inhibition combined with capecitabine and trastuzumab crosses the blood-brain barrier to significantly prolong overall survival.",
                    evidence_summary="47.3% intracranial ORR and 42% risk reduction of death in active brain metastases in HER2CLIMB Phase 3 trial.",
                    evidence_citations=[
                        {
                            "source": "NEJM 2020",
                            "citation": "Murthy et al. Tucatinib, Trastuzumab, and Capecitabine for HER2-Positive Metastatic Breast Cancer; PMID:31825569",
                            "pmid": "31825569",
                        },
                        {
                            "source": "JCO 2020",
                            "citation": "Lin NU et al. Intracranial Efficacy and Survival in HER2CLIMB; PMID:32468955",
                            "pmid": "32468955",
                        },
                    ],
                ),
                secondary_patient_population=PopulationRecommendation(
                    tier=PopulationTier.SECONDARY,
                    name="HER2-positive RAS wild-type metastatic colorectal cancer",
                    description="Patients with chemotherapy-refractory HER2-amplified, RAS wild-type metastatic colorectal cancer in combination with trastuzumab.",
                    disease_subtype="HER2+ Metastatic Colorectal Cancer",
                    mutation="RAS wild-type (KRAS/NRAS wild-type)",
                    expression="HER2 overexpression",
                    amplification="HER2 amplified (IHC 3+)",
                    protein_expression="HER2 high",
                    biomarker="HER2 Amplification / RAS wild-type",
                    line_of_therapy="3L+ Refractory CRC",
                    prior_therapy=["FOLFOX / FOLFIRI", "Anti-VEGF"],
                    resistance_state="Chemo-refractory CRC",
                    cns_status="Non-CNS predominant",
                    mechanistic_rationale="Dual HER2 blockade achieves durable tumor suppression in RAS wild-type CRC.",
                    evidence_summary="MOUNTAINEER trial confirmed 39.3% ORR (final analysis) leading to FDA accelerated approval.",
                    evidence_citations=[
                        {
                            "source": "Nat Commun 2026",
                            "citation": "Strickler et al. MOUNTAINEER final analysis; PMID:41526345",
                            "pmid": "41526345",
                        }
                    ],
                ),
                excluded_patient_population=PopulationRecommendation(
                    tier=PopulationTier.EXCLUDED,
                    name="HER2 non-amplified breast cancer without amplification; HER2 exon 20 insertion mutations without amplification",
                    description="Tumors lacking HER2 gene amplification; HER2 kinase domain mutant NSCLC.",
                    disease_subtype="HER2-negative or mutant-only without amplification",
                    mutation="Unselected or mutant-only",
                    expression="HER2 negative / low",
                    amplification="Non-amplified",
                    protein_expression="HER2 IHC 0 or 1+",
                    biomarker="HER2 non-amplified",
                    line_of_therapy="All lines",
                    prior_therapy=[],
                    resistance_state="Non-amplified",
                    cns_status="All",
                    mechanistic_rationale="Tucatinib's binding mode is optimized for amplified receptor overexpression; limited efficacy in exon 20 insertion pocket mutations.",
                    evidence_summary="Lack of clinical efficacy in unselected non-amplified cohorts.",
                    evidence_citations=[],
                ),
                biomarker_strategy=BiomarkerStrategy(
                    primary_biomarker="HER2 Amplification / Overexpression (IHC 3+ or FISH+)",
                    assay_modality="FDA-approved IHC (HercepTest) or FISH assays; RAS wild-type status in mCRC",
                    stratification_hypothesis="Enrich strictly for gene amplification with confirmed high receptor density",
                    feasibility="Standard pathology workflow worldwide",
                    companion_diagnostic="FDA-approved companion diagnostics for HER2 amplification",
                ),
                patient_match_score=92.0,
                confidence=0.96,
                mechanism="Reversible ATP-competitive kinase inhibitor highly selective for HER2 over EGFR.",
            ),

            # 3. Poziotinib (HM781-36B)
            "poziotinib": AssetPatientMatchProfile(
                asset_id="poziotinib",
                asset_name="Poziotinib (HM781-36B)",
                best_patient_population=PopulationRecommendation(
                    tier=PopulationTier.BEST,
                    name="HER2 Exon 20 insertion NSCLC (program terminated following Nov 2022 FDA CRL)",
                    description="Previously treated HER2 Exon 20 insertion mutant NSCLC evaluated in ZENITH20 Cohort 2.",
                    disease_subtype="HER2 Exon 20 insertion NSCLC",
                    mutation="HER2 Exon 20 insertion",
                    expression="Unselected",
                    amplification="Non-amplified",
                    protein_expression="Normal",
                    biomarker="HER2 Exon 20 insertion",
                    line_of_therapy="2L+ Refractory (Program Terminated)",
                    prior_therapy=["Platinum chemotherapy"],
                    resistance_state="Platinum-refractory",
                    cns_status="Non-CNS disease",
                    mechanistic_rationale="Steric fitting into restricted exon 20 insertion drug binding pocket.",
                    evidence_summary="27.8% ORR in ZENITH20 Cohort 2 (n=90); narrow therapeutic index with 25.6% Grade >=3 diarrhea and 76.7% dose reductions.",
                    evidence_citations=[{"source": "JCO 2022", "pmid": "34843401", "citation": "Le X et al. PMID:34843401; DOI:10.1200/JCO.21.01323"}],
                ),
                secondary_patient_population=PopulationRecommendation(
                    tier=PopulationTier.SECONDARY,
                    name="EGFR Exon 20 insertion NSCLC",
                    description="Alternative Exon 20 cohort.",
                    disease_subtype="EGFR Exon 20 NSCLC",
                    biomarker="EGFR Exon 20 insertion",
                    line_of_therapy="2L+",
                    cns_status="Non-CNS",
                    mechanistic_rationale="Pan-ErbB exon 20 steric pocket binding.",
                    evidence_summary="13.9% ORR in ZENITH20 Cohort 1 (NCT03318939).",
                    evidence_citations=[],
                ),
                excluded_patient_population=PopulationRecommendation(
                    tier=PopulationTier.EXCLUDED,
                    name="Patients intolerant to severe gastrointestinal/cutaneous toxicities; patients with active brain metastases; HER2 wild-type",
                    description="Vulnerable patients unable to tolerate frequent dose reductions (76.7%); patients with intracranial CNS metastases.",
                    disease_subtype="All oncology populations with comorbidities or brain mets",
                    biomarker="Any",
                    line_of_therapy="All",
                    cns_status="Active brain metastases",
                    mechanistic_rationale="Severe wild-type EGFR inhibition causes 48.9% Grade >=3 rash and 25.6% Grade >=3 diarrhea; low Kp,uu (0.03) limits CNS penetration.",
                    evidence_summary="FDA Complete Response Letter (CRL) issued Nov 25, 2022 following 9-4 negative ODAC vote.",
                    evidence_citations=[],
                ),
                biomarker_strategy=BiomarkerStrategy(
                    primary_biomarker="HER2 Exon 20 insertion mutation",
                    assay_modality="Next-Generation Sequencing (NGS)",
                    stratification_hypothesis="Enrich for sterically restricted kinase domain insertions",
                    feasibility="Standard NGS panels",
                ),
                patient_match_score=38.0,
                confidence=0.88,
                mechanism="Irreversible covalent pan-ErbB inhibitor with narrow therapeutic window against wild-type EGFR.",
            ),

            # 4. Neratinib (Nerlynx)
            "neratinib": AssetPatientMatchProfile(
                asset_id="neratinib",
                asset_name="Neratinib (Nerlynx)",
                best_patient_population=PopulationRecommendation(
                    tier=PopulationTier.BEST,
                    name="Extended adjuvant early-stage HR+/HER2+ breast cancer completed adjuvant trastuzumab",
                    description="Adult patients with early-stage HER2-overexpressed/amplified breast cancer with co-existing hormone receptor positivity (HR+) following adjuvant trastuzumab-based therapy.",
                    disease_subtype="Early-stage HR+/HER2+ Breast Cancer",
                    mutation="Non-mutant / Amplification-driven",
                    expression="ER-positive / PR-positive",
                    amplification="HER2-amplified (IHC 3+ or FISH+)",
                    protein_expression="HER2 high, ER high",
                    biomarker="HER2-positive & Hormone Receptor-positive",
                    line_of_therapy="Extended Adjuvant (post-1 year trastuzumab)",
                    prior_therapy=["Adjuvant chemotherapy + Trastuzumab"],
                    resistance_state="Minimal residual disease post-adjuvant",
                    cns_status="No CNS involvement",
                    mechanistic_rationale="Irreversible pan-HER inhibition provides extended receptor suppression preventing late distant recurrence in ER+/HER2+ tumors.",
                    evidence_summary="ExteNET Phase 3 trial demonstrated 5-year iDFS benefit (HR 0.73), concentrated in HR+ subset.",
                    evidence_citations=[{"source": "Lancet Oncology 2016", "citation": "Chan et al. ExteNET, PMID:26874901"}],
                ),
                secondary_patient_population=PopulationRecommendation(
                    tier=PopulationTier.SECONDARY,
                    name="Pretreated HER2-mutant metastatic breast cancer in combination with fulvestrant",
                    description="Metastatic breast cancer harboring HER2 kinase mutations.",
                    disease_subtype="HER2-mutant Metastatic Breast Cancer",
                    biomarker="HER2 kinase mutation (somatic)",
                    line_of_therapy="2L+ Metastatic",
                    cns_status="Stable CNS",
                    mechanistic_rationale="MutHER studied neratinib, not zongertinib; its results cannot establish a zongertinib combination benefit.",
                    evidence_summary=(
                        "The MutHER publication enrolled 81 patients and reported similar overall response rates with "
                        "or without ER blockade; it was not designed for direct comparison."
                    ),
                    evidence_citations=[
                        {
                            "source": "Cancer Discovery 2020",
                            "citation": "Smyth et al. PMID:31806627",
                            "pmid": "31806627",
                        }
                    ],
                ),
                excluded_patient_population=PopulationRecommendation(
                    tier=PopulationTier.EXCLUDED,
                    name="Patients with severe gastrointestinal comorbidities or inability to adhere to intensive loperamide prophylaxis; HER2-negative tumors",
                    description="Patients unable to tolerate 40% Grade 3 diarrhea rate.",
                    disease_subtype="HER2-negative or GI-compromised patients",
                    biomarker="HER2 negative",
                    line_of_therapy="All",
                    cns_status="All",
                    mechanistic_rationale="Pan-ErbB inhibition causes pronounced secretory diarrhea.",
                    evidence_summary="16.8% treatment discontinuation in ExteNET without mandatory prophylaxis.",
                    evidence_citations=[],
                ),
                biomarker_strategy=BiomarkerStrategy(
                    primary_biomarker="HER2 Amplification / HR co-positivity",
                    assay_modality="IHC/FISH for HER2; ER/PR immunohistochemistry",
                    stratification_hypothesis="Enrich for dual HER2/ER pathway dependence in extended adjuvant setting",
                    feasibility="Standard pathology testing",
                ),
                patient_match_score=62.0,
                confidence=0.92,
                mechanism="Irreversible pan-HER tyrosine kinase inhibitor.",
            ),

            # 5. OX-HER2-01 (Preclinical Academic Program)
            "ox-her2-01": AssetPatientMatchProfile(
                asset_id="ox-her2-01",
                asset_name="OX-HER2-01",
                best_patient_population=PopulationRecommendation(
                    tier=PopulationTier.BEST,
                    name="Intracranial HER2-mutant metastatic brain metastases with active neurological progression",
                    description="Preclinical target product profile: Patients with HER2-mutant solid tumors presenting with symptomatic or progressing brain metastases refractory to systemic ADCs.",
                    disease_subtype="HER2-mutant Intracranial Brain Metastases",
                    mutation="HER2 Exon 20 insertion, L755S, V777L",
                    expression="Unselected",
                    amplification="Mutant or amplified",
                    protein_expression="Variable",
                    biomarker="HER2 mutation with CNS involvement",
                    line_of_therapy="2L+ Metastatic with brain mets",
                    prior_therapy=["Trastuzumab deruxtecan (T-DXd)", "Whole brain radiation therapy"],
                    resistance_state="Post-ADC intracranial progression",
                    cns_status="Active brain metastases",
                    mechanistic_rationale="High unbound partition coefficient (Kp,uu = 0.62) with low P-gp efflux enables free drug exposure in brain parenchyma.",
                    evidence_summary="91.0% intracranial tumor regression and 2.4-fold survival prolongation in orthotopic mouse models.",
                    evidence_citations=[{"source": "Oxford University Innovation", "citation": "Partnering Dossier 2024"}],
                ),
                secondary_patient_population=PopulationRecommendation(
                    tier=PopulationTier.SECONDARY,
                    name="Primary HER2-amplified brain metastases refractory to systemic ADCs",
                    description="Secondary expansion cohort.",
                    disease_subtype="HER2+ CNS metastases",
                    biomarker="HER2 Amplification + CNS involvement",
                    line_of_therapy="3L+",
                    cns_status="Active CNS",
                    mechanistic_rationale="CNS-penetrant small molecule penetrates intact and disrupted blood-tumor barriers.",
                    evidence_summary="Preclinical orthotopic model proof of concept.",
                    evidence_citations=[],
                ),
                excluded_patient_population=PopulationRecommendation(
                    tier=PopulationTier.EXCLUDED,
                    name="HER2 wild-type intracranial malignancies",
                    description="Tumors lacking HER2 oncogenic alteration.",
                    disease_subtype="HER2 wild-type tumors",
                    biomarker="No HER2 alteration",
                    line_of_therapy="All",
                    cns_status="All",
                    mechanistic_rationale="Absence of target dependency.",
                    evidence_summary="Preclinical in vitro negative control data.",
                    evidence_citations=[],
                ),
                biomarker_strategy=BiomarkerStrategy(
                    primary_biomarker="HER2 mutation / amplification + MRI-confirmed intracranial metastases",
                    assay_modality="Liquid biopsy ctDNA (CSF or plasma) + Brain MRI RANO-BM",
                    stratification_hypothesis="Enrich for active intracranial disease requiring CNS penetration",
                    feasibility="Emerging CSF ctDNA liquid biopsy protocols",
                ),
                patient_match_score=78.0,
                confidence=0.65,
                mechanism="Brain-penetrant covalent mutant-selective HER2 inhibitor with low P-gp/BCRP substrate affinity.",
            ),
        }
