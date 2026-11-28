import React from "react";
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { EvidenceProvenanceModal } from "../src/components/EvidenceProvenanceModal";

function jsonResponse(value: unknown, status = 200): Response {
  return new Response(JSON.stringify(value), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

describe("Evidence provenance modal", () => {
  beforeEach(() => {
    vi.stubGlobal("fetch", vi.fn());
  });

  afterEach(() => {
    cleanup();
    vi.unstubAllGlobals();
  });

  it("renders rich evidence confidence and unverified observation metadata", async () => {
    vi.mocked(fetch)
      .mockResolvedValueOnce(
        jsonResponse({
          evidence: [
            {
              id: "11111111-1111-1111-1111-111111111111",
              source_type: "clinical_trial",
              source_id: "NCT04886804",
              title: "Registry evidence",
              url_reference: "https://clinicaltrials.gov/study/NCT04886804",
              reference_status: "registry_resolved",
              reference_validation_note: "Registry status is not peer review.",
              confidence: 0.94,
              calibrated_confidence: 0.84,
              source_confidence_status: "reported",
              calibration_basis: null,
              limitations: ["Calibration basis not supplied; reported confidence is not calibrated."],
              extractions: [
                { id: "22222222-2222-2222-2222-222222222222", validation_status: "unverified", confidence: 0.91 },
              ],
              observations: [
                {
                  id: "33333333-3333-3333-3333-333333333333",
                  extraction_id: "22222222-2222-2222-2222-222222222222",
                  observation_state: "unverified",
                  extracted_text_or_value: "Test observation",
                  source_location: "Safety Results",
                  confidence: 0.94,
                },
              ],
              claims: [],
            },
          ],
        }),
      )
      .mockResolvedValueOnce(
        jsonResponse({
          recommendation_id: "44444444-4444-4444-4444-444444444444",
          stage_counts: { source: 1, extraction: 1, normalization: 1 },
        }),
      );

    const asset = {
      id: "zongertinib",
      name: "Zongertinib",
      last_updated: "2026-11-28",
      recommendation: { action: "PURSUE" },
      supporting_evidence: [],
      contradicting_evidence: [],
      unknowns: [],
      ai_inferences: [],
      biology_profile: {
        target_selectivity: 92,
        potency: 88,
        safety_ti: 84,
        cns_potential: 78,
        biomarker_strategy: 80,
        clinical_readiness: 70,
      },
      stage_transitions: {
        preclinical_to_ind: 0.8,
        phase_i_to_ii: 0.7,
        phase_ii_to_iii: 0.5,
        phase_iii_to_approval: 0.3,
      },
    };

    render(
      <EvidenceProvenanceModal
        isOpen
        onClose={() => undefined}
        asset1={asset as never}
      />,
    );

    expect(await screen.findByText(/API evidence ledger/)).toBeTruthy();
    expect(await screen.findByText(/Observation 33333333-3333-3333-3333-333333333333/)).toBeTruthy();
    expect(screen.getByText(/Registry status is not peer review/)).toBeTruthy();
    expect(screen.getByText(/Reported source confidence:/)).toBeTruthy();
    expect(screen.getByText(/Calibrated confidence:/)).toBeTruthy();
    expect(screen.getByText(/NOT ELIGIBLE \/ NOT EXPLICITLY CALIBRATED/)).toBeTruthy();
    expect(screen.getByText(/extraction confidence: 91%/)).toBeTruthy();
    expect(screen.getByText(/Calibration basis not supplied/)).toBeTruthy();
  });

  it("shows calibrated confidence only for an explicitly eligible API record", async () => {
    vi.mocked(fetch)
      .mockResolvedValueOnce(
        jsonResponse({
          evidence: [
            {
              id: "11111111-1111-1111-1111-111111111111",
              source_type: "clinical_trial",
              source_id: "NCT04886804",
              title: "Calibrated registry evidence",
              source_confidence_status: "calibrated",
              confidence: 0.94,
              calibrated_confidence: 0.84,
              calibration_basis: "Registry calibration benchmark",
              reference_status: "registry_resolved",
              reference_validation_note: "Registry record with an explicit calibration basis.",
              extractions: [],
              observations: [],
              claims: [],
            },
          ],
        }),
      )
      .mockResolvedValueOnce(jsonResponse({ recommendation_id: "44444444-4444-4444-4444-444444444444" }));

    render(
      <EvidenceProvenanceModal
        isOpen
        onClose={() => undefined}
        asset1={{
          id: "zongertinib",
          name: "Zongertinib",
          recommendation: { action: "PURSUE" },
          supporting_evidence: [],
          contradicting_evidence: [],
          unknowns: [],
          ai_inferences: [],
        } as never}
      />,
    );

    expect(await screen.findByText(/API evidence ledger/)).toBeTruthy();
    expect(screen.getByText(/Reported source confidence:/)).toBeTruthy();
    expect(screen.getByText(/94%/)).toBeTruthy();
    expect(screen.getByText(/84%/)).toBeTruthy();
  });
});
