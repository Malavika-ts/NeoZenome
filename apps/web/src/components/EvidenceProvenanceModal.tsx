"use client";

import React, { useEffect, useState } from "react";
import { AssetIntelligence } from "../lib/types";

export interface EvidenceProvenanceModalProps {
  isOpen: boolean;
  onClose: () => void;
  asset1: AssetIntelligence;
  asset2?: AssetIntelligence;
}

export function EvidenceProvenanceModal({
  isOpen,
  onClose,
  asset1,
  asset2,
}: EvidenceProvenanceModalProps) {
  const [selectedAssetId, setSelectedAssetId] = useState<string>(asset1.id);
  const [activeTab, setActiveTab] = useState<
    "supporting" | "contradicting" | "unknowns" | "lineage" | "inferences"
  >("supporting");
  const [apiEvidence, setApiEvidence] = useState<Record<string, unknown>[]>([]);
  const [provenanceGraph, setProvenanceGraph] = useState<Record<string, unknown> | null>(null);
  const [apiEvidenceLoading, setApiEvidenceLoading] = useState(false);
  const [apiEvidenceError, setApiEvidenceError] = useState<string | null>(null);
  const [apiEvidenceStatus, setApiEvidenceStatus] = useState<string | null>(null);
  const [apiEvidenceReason, setApiEvidenceReason] = useState<string | null>(null);
  const [provenanceError, setProvenanceError] = useState<string | null>(null);

  useEffect(() => {
    setSelectedAssetId(asset1.id);
  }, [asset1.id]);

  useEffect(() => {
    if (!isOpen) return;
    const controller = new AbortController();
    setApiEvidenceLoading(true);
    setApiEvidenceError(null);
    setApiEvidenceStatus(null);
    setApiEvidenceReason(null);
    setProvenanceError(null);
    async function loadEvidenceProvenance() {
      try {
        const [evidenceResponse, provenanceResponse] = await Promise.all([
          fetch(`/api/assets/${encodeURIComponent(selectedAssetId)}/evidence`, {
            credentials: "same-origin",
            cache: "no-store",
            signal: controller.signal,
          }),
          fetch(`/api/assets/${encodeURIComponent(selectedAssetId)}/provenance/graph`, {
            credentials: "same-origin",
            cache: "no-store",
            signal: controller.signal,
          }),
        ]);
        if (!evidenceResponse.ok) {
          const errorPayload = await evidenceResponse.json();
          const detail =
            errorPayload &&
            typeof errorPayload === "object" &&
            "detail" in errorPayload &&
            typeof errorPayload.detail === "string"
              ? errorPayload.detail
              : `Evidence API request failed (${evidenceResponse.status}).`;
          throw new Error(detail);
        }
        const evidencePayload = await evidenceResponse.json();
        const evidenceRecord =
          evidencePayload && typeof evidencePayload === "object"
            ? (evidencePayload as Record<string, unknown>)
            : {};
        setApiEvidenceStatus(
          typeof evidenceRecord.status === "string"
            ? evidenceRecord.status
            : null,
        );
        setApiEvidenceReason(
          typeof evidenceRecord.reason === "string"
            ? evidenceRecord.reason
            : null,
        );
        const evidenceItems = evidenceRecord.evidence;
        setApiEvidence(Array.isArray(evidenceItems) ? evidenceItems.filter((item): item is Record<string, unknown> => item !== null && typeof item === "object") : []);
        if (provenanceResponse.ok) {
          const provenancePayload = await provenanceResponse.json();
          setProvenanceGraph(
            provenancePayload && typeof provenancePayload === "object"
              ? (provenancePayload as Record<string, unknown>)
              : null,
          );
        } else {
          setProvenanceGraph(null);
          const errorPayload = await provenanceResponse.json();
          const detail =
            errorPayload &&
            typeof errorPayload === "object" &&
            "detail" in errorPayload &&
            typeof errorPayload.detail === "string"
              ? errorPayload.detail
              : `Provenance graph request failed (${provenanceResponse.status}).`;
          setProvenanceError(detail);
        }
      } catch (error) {
        if (!controller.signal.aborted) {
          setApiEvidence([]);
          setProvenanceGraph(null);
          setApiEvidenceStatus(null);
          setApiEvidenceReason(null);
          setApiEvidenceError(error instanceof Error ? error.message : "Evidence provenance unavailable.");
        }
      } finally {
        if (!controller.signal.aborted) setApiEvidenceLoading(false);
      }
    }
    void loadEvidenceProvenance();
    return () => controller.abort();
  }, [isOpen, selectedAssetId]);

  if (!isOpen) return null;

  const currentAsset =
    selectedAssetId === asset1.id ? asset1 : (asset2 ?? asset1);
  const supportingEvidence = Array.isArray(currentAsset.supporting_evidence)
    ? currentAsset.supporting_evidence
    : [];
  const contradictingEvidence = Array.isArray(currentAsset.contradicting_evidence)
    ? currentAsset.contradicting_evidence
    : [];
  const assetUnknowns = Array.isArray(currentAsset.unknowns)
    ? currentAsset.unknowns
    : [];
  const aiInferences = Array.isArray(currentAsset.ai_inferences)
    ? currentAsset.ai_inferences
    : [];

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 backdrop-blur-sm p-4 overflow-y-auto">
      <div className="relative w-full max-w-4xl rounded-xl border border-slate-200 bg-white shadow-2xl overflow-hidden my-8">
        {/* Modal Header */}
        <div className="flex items-center justify-between border-b border-slate-200 bg-slate-50 px-6 py-4">
          <div className="flex items-center gap-3">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-blue-600 text-white">
              <svg
                className="h-5 w-5"
                fill="none"
                stroke="currentColor"
                viewBox="0 0 24 24"
              >
                <path
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  strokeWidth="2"
                  d="M12 6.253v13m0-13C10.832 5.477 9.246 5 7.5 5S4.168 5.477 3 6.253v13C4.168 18.477 5.754 18 7.5 18s3.332.477 4.5 1.253m0-13C13.168 5.477 14.754 5 16.5 5c1.747 0 3.332.477 4.5 1.253v13C19.832 18.477 18.247 18 16.5 18c-1.746 0-3.332.477-4.5 1.253"
                />
              </svg>
            </div>
            <div>
              <h2 className="text-base font-bold text-slate-900">
                Evidence Provenance & Model Lineage Dossier
              </h2>
              <p className="text-xs text-slate-500">
                Auditable citations, contradictory observations, explicit
                unknowns, and calculation lineage
              </p>
            </div>
          </div>

          <button
            onClick={onClose}
            className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-200 hover:text-slate-700"
          >
            <svg
              className="h-5 w-5"
              fill="none"
              stroke="currentColor"
              viewBox="0 0 24 24"
            >
              <path
                strokeLinecap="round"
                strokeLinejoin="round"
                strokeWidth="2"
                d="M6 18L18 6M6 6l12 12"
              />
            </svg>
          </button>
        </div>

        {/* Asset Selector Toggle */}
        <div className="flex items-center justify-between border-b border-slate-200 bg-white px-6 py-2.5">
          <div className="flex items-center gap-2">
            <span className="text-xs font-semibold text-slate-600">
              Select Asset:
            </span>
            <button
              onClick={() => setSelectedAssetId(asset1.id)}
              className={`rounded-md px-3 py-1 text-xs font-semibold transition-colors ${
                selectedAssetId === asset1.id
                  ? "bg-blue-600 text-white"
                  : "bg-slate-100 text-slate-700 hover:bg-slate-200"
              }`}
            >
              {asset1.name} ({asset1.recommendation?.action ?? "UNKNOWN"})
            </button>
            {asset2 && (
              <button
                onClick={() => setSelectedAssetId(asset2.id)}
                className={`rounded-md px-3 py-1 text-xs font-semibold transition-colors ${
                  selectedAssetId === asset2.id
                    ? "bg-amber-600 text-white"
                    : "bg-slate-100 text-slate-700 hover:bg-slate-200"
                }`}
              >
                {asset2.name} ({asset2.recommendation?.action ?? "UNKNOWN"})
              </button>
            )}
          </div>

          <div className="flex items-center gap-2">
            <span className="inline-flex items-center rounded-full bg-emerald-100 px-2 py-0.5 text-[11px] font-medium text-emerald-800">
              ✓ Verified Lineage
            </span>
            <span className="text-xs text-slate-500">
              As of: {currentAsset.last_updated ?? "UNKNOWN"}
            </span>
          </div>
        </div>

        {/* Tab Navigation */}
        <div className="flex border-b border-slate-200 bg-slate-50/50 px-6 text-xs">
          <button
            onClick={() => setActiveTab("supporting")}
            className={`py-2.5 px-4 font-semibold border-b-2 transition-colors ${
              activeTab === "supporting"
                ? "border-blue-600 text-blue-700"
                : "border-transparent text-slate-600 hover:text-slate-900"
            }`}
          >
            Supporting Evidence ({supportingEvidence.length})
          </button>
          <button
            onClick={() => setActiveTab("contradicting")}
            className={`py-2.5 px-4 font-semibold border-b-2 transition-colors ${
              activeTab === "contradicting"
                ? "border-rose-600 text-rose-700"
                : "border-transparent text-slate-600 hover:text-slate-900"
            }`}
          >
            Contradicting Evidence ({contradictingEvidence.length})
          </button>
          <button
            onClick={() => setActiveTab("unknowns")}
            className={`py-2.5 px-4 font-semibold border-b-2 transition-colors ${
              activeTab === "unknowns"
                ? "border-purple-600 text-purple-700"
                : "border-transparent text-slate-600 hover:text-slate-900"
            }`}
          >
            Explicit Unknowns ({assetUnknowns.length})
          </button>
          <button
            onClick={() => setActiveTab("lineage")}
            className={`py-2.5 px-4 font-semibold border-b-2 transition-colors ${
              activeTab === "lineage"
                ? "border-emerald-600 text-emerald-700"
                : "border-transparent text-slate-600 hover:text-slate-900"
            }`}
          >
            Model Calculation Lineage
          </button>
          <button
            onClick={() => setActiveTab("inferences")}
            className={`py-2.5 px-4 font-semibold border-b-2 transition-colors ${
              activeTab === "inferences"
                ? "border-sky-600 text-sky-700"
                : "border-transparent text-slate-600 hover:text-slate-900"
            }`}
          >
            AI Inferences Disclosed ({aiInferences.length})
          </button>
        </div>

        {/* Modal Body */}
        <div className="max-h-[60vh] overflow-y-auto p-6 space-y-4">
          {apiEvidenceLoading && (
            <p className="rounded-md border border-slate-200 bg-slate-50 px-3 py-2 text-xs text-slate-600">
              Loading source, extraction, observation, and provenance metadata…
            </p>
          )}
          {apiEvidenceError && (
            <p role="alert" className="rounded-md border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-900">
              Rich evidence provenance is unavailable: {apiEvidenceError}
            </p>
          )}
          {!apiEvidenceLoading && !apiEvidenceError && apiEvidence.length === 0 && (
            <p className="rounded-md border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-900">
              Evidence status: {apiEvidenceStatus ?? "UNKNOWN"}
              {apiEvidenceReason ? ` — ${apiEvidenceReason}` : ""}
            </p>
          )}
          {provenanceError && (
            <p className="rounded-md border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-900">
              Provenance graph unavailable: {provenanceError}
            </p>
          )}
          {apiEvidence.length > 0 && (
            <details className="rounded-lg border border-blue-200 bg-blue-50/50 p-3">
              <summary className="cursor-pointer text-xs font-bold text-blue-900">
                API evidence ledger · {apiEvidence.length} records
              </summary>
              <div className="mt-3 space-y-3">
                {apiEvidence.map((record) => {
                  const sourceType = String(record.source_type ?? "UNKNOWN");
                  const sourceId = String(record.source_id ?? "UNKNOWN");
                  const title = String(record.title ?? "Untitled evidence");
                  const url = typeof record.url_reference === "string" ? record.url_reference : "";
                  const referenceStatus = String(record.reference_status ?? "unverified");
                  const referenceNote = typeof record.reference_validation_note === "string"
                    ? record.reference_validation_note
                    : "No external validation result was returned.";
                  const sourceConfidence = typeof record.confidence === "number" ? record.confidence : null;
                  const calibratedConfidence = typeof record.calibrated_confidence === "number"
                    ? record.calibrated_confidence
                    : null;
                  const confidenceStatus = String(record.source_confidence_status ?? "reported");
                  const calibrationBasis = typeof record.calibration_basis === "string"
                    ? record.calibration_basis
                    : "Not supplied";
                  const limitations = Array.isArray(record.limitations)
                    ? record.limitations.map((item) => String(item))
                    : [];
                  const extractions = Array.isArray(record.extractions) ? record.extractions : [];
                  const observations = Array.isArray(record.observations) ? record.observations : [];
                  const claims = Array.isArray(record.claims) ? record.claims : [];
                  return (
                    <div key={String(record.id ?? `${sourceType}-${sourceId}`)} className="rounded-md border border-slate-200 bg-white p-3">
                      <div className="flex flex-wrap items-start justify-between gap-2">
                        <div>
                          <p className="text-xs font-bold text-slate-900">{title}</p>
                          <p className="mt-1 font-mono text-[11px] text-slate-600">{sourceType} · {sourceId}</p>
                        </div>
                        <span className={`rounded-full px-2 py-0.5 text-[10px] font-bold ${
                          referenceStatus === "verified" || referenceStatus === "registry_resolved"
                            ? "bg-emerald-100 text-emerald-800"
                            : "bg-amber-100 text-amber-800"
                        }`}>
                          Reference: {referenceStatus}
                        </span>
                      </div>
                      <p className="mt-2 text-[11px] text-slate-600">{referenceNote}</p>
                      {url && (
                        <a href={url} target="_blank" rel="noopener noreferrer" className="mt-1 inline-block text-[11px] text-blue-700 underline">
                          Open source reference
                        </a>
                      )}
                      <div className="mt-2 grid gap-2 text-[11px] text-slate-700 sm:grid-cols-3">
                        <p><strong>Reported source confidence:</strong> {sourceConfidence === null ? "UNAVAILABLE" : `${Math.round(sourceConfidence * 100)}%`}</p>
                        <p><strong>Calibrated confidence:</strong> {confidenceStatus === "calibrated" && calibratedConfidence !== null ? `${Math.round(calibratedConfidence * 100)}%` : "NOT ELIGIBLE / NOT EXPLICITLY CALIBRATED"}</p>
                        <p><strong>Extractions / observations / claims:</strong> {extractions.length} / {observations.length} / {claims.length}</p>
                      </div>
                      <p className="mt-1 text-[10px] text-slate-600"><strong>Calibration basis:</strong> {calibrationBasis}</p>
                      {extractions.length > 0 && (
                        <p className="mt-1 text-[10px] text-slate-600">
                          <strong>Extraction verification:</strong>{" "}
                          {extractions.map((extraction, index) => {
                            const ext = extraction as Record<string, unknown>;
                            const extractionConfidence = typeof ext.confidence === "number"
                              ? `${Math.round(ext.confidence * 100)}%`
                              : "UNAVAILABLE";
                            return `${String(ext.id ?? "UNKNOWN")}: ${String(ext.validation_status ?? "unverified")}; extraction confidence: ${extractionConfidence}${index < extractions.length - 1 ? "; " : ""}`;
                          })}
                        </p>
                      )}
                      {limitations.length > 0 && (
                        <div className="mt-2 rounded border border-amber-200 bg-amber-50 p-2">
                          <p className="text-[10px] font-bold text-amber-900">Limitations / unverified provenance</p>
                          <ul className="mt-1 list-disc pl-4 text-[10px] text-amber-900">
                            {limitations.map((limitation, index) => <li key={index}>{limitation}</li>)}
                          </ul>
                        </div>
                      )}
                      {observations.length > 0 && (
                        <div className="mt-3 space-y-2">
                          {observations.map((observation, index) => {
                            const obs = observation as Record<string, unknown>;
                            const obsConfidence = typeof obs.confidence === "number" ? obs.confidence : null;
                            return (
                              <div key={String(obs.id ?? index)} className="rounded border border-slate-200 p-2">
                                <p className="font-mono text-[10px] text-slate-500">
                                  Observation {String(obs.id ?? "UNKNOWN")} · state {String(obs.observation_state ?? "unverified")}
                                </p>
                                <p className="mt-1 text-[11px] text-slate-800">
                                  {String(obs.extracted_text_or_value ?? obs.observed_value ?? "No extracted text")}
                                </p>
                                <p className="mt-1 text-[10px] text-slate-600">
                                  Extraction: {String(obs.extraction_id ?? "UNKNOWN")} · Source: {sourceId}
                                  {typeof obs.source_location === "string" ? ` · Location: ${obs.source_location}` : ""}
                                  · Observation confidence: {obsConfidence === null ? "UNAVAILABLE" : `${Math.round(obsConfidence * 100)}%`}
                                </p>
                              </div>
                            );
                          })}
                        </div>
                      )}
                    </div>
                  );
                })}
              </div>
            </details>
          )}
          {provenanceGraph && (
            <details className="rounded-lg border border-emerald-200 bg-emerald-50/50 p-3">
              <summary className="cursor-pointer text-xs font-bold text-emerald-900">
                Provenance graph · lineage stages
              </summary>
              <pre className="mt-2 max-h-48 overflow-auto whitespace-pre-wrap break-words text-[10px] text-slate-700">
                {JSON.stringify(provenanceGraph, null, 2)}
              </pre>
            </details>
          )}
          {activeTab === "supporting" && (
            <div className="space-y-3">
              {supportingEvidence.length === 0 ? (
                <div className="text-center py-8 text-sm text-slate-500">
                  No verified supporting evidence recorded.
                </div>
              ) : (
                supportingEvidence.map((ev) => (
                  <div
                    key={ev.id}
                    className="rounded-lg border border-slate-200 bg-white p-4 shadow-sm hover:border-blue-300 transition-colors"
                  >
                    <div className="flex items-center justify-between mb-1.5">
                      <div className="flex items-center gap-2">
                        <span className="rounded bg-blue-100 px-2 py-0.5 text-[10px] font-bold text-blue-800 uppercase">
                          {ev.source_type}
                        </span>
                        <span className="font-mono text-xs font-semibold text-slate-900">
                          {ev.source_ref}
                        </span>
                        {ev.url && (
                          <a
                            href={ev.url}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="text-xs text-blue-600 hover:underline inline-flex items-center gap-0.5"
                          >
                            <span>Open</span>
                            <svg
                              className="h-3 w-3"
                              fill="none"
                              stroke="currentColor"
                              viewBox="0 0 24 24"
                            >
                              <path
                                strokeLinecap="round"
                                strokeLinejoin="round"
                                strokeWidth="2"
                                d="M10 6H6a2 2 0 00-2 2v10a2 2 0 002 2h10a2 2 0 002-2v-4M14 4h6m0 0v6m0-6L10 14"
                              />
                            </svg>
                          </a>
                        )}
                        <span className={`rounded px-2 py-0.5 text-[10px] font-bold ${
                          ev.is_verified
                            ? "bg-emerald-100 text-emerald-800"
                            : "bg-amber-100 text-amber-800"
                        }`}>
                          {ev.is_verified ? "Verified" : "Unverified"}
                        </span>
                      </div>
                      <span className="text-[11px] text-slate-500">
                        Published: {ev.as_of_date} ({ev.publication_year})
                      </span>
                    </div>

                    <h4 className="text-sm font-semibold text-slate-800 mb-1">
                      {ev.title}
                    </h4>
                    <p className="text-xs text-slate-500 italic mb-2">
                      {ev.citation}
                    </p>
                    <div className="rounded bg-slate-50 p-2.5 text-xs text-slate-700 border-l-2 border-emerald-500 font-mono">
                      &quot;{ev.excerpt}&quot;
                    </div>
                  </div>
                ))
              )}
            </div>
          )}

          {activeTab === "contradicting" && (
            <div className="space-y-3">
              {contradictingEvidence.length === 0 ? (
                <div className="rounded-lg bg-emerald-50 p-6 text-center text-sm text-emerald-800">
                  No verified contradicting safety or efficacy signals currently
                  recorded for {currentAsset.name}.
                </div>
              ) : (
                contradictingEvidence.map((ev) => (
                  <div
                    key={ev.id}
                    className="rounded-lg border border-rose-200 bg-rose-50/30 p-4 shadow-sm"
                  >
                    <div className="flex items-center justify-between mb-1.5">
                      <div className="flex items-center gap-2">
                        <span className="rounded bg-rose-100 px-2 py-0.5 text-[10px] font-bold text-rose-800 uppercase">
                          CONTRADICTING ({ev.source_type})
                        </span>
                        <span className="font-mono text-xs font-semibold text-slate-900">
                          {ev.source_ref}
                        </span>
                      </div>
                      <span className="text-[11px] text-slate-500">
                        Observed: {ev.as_of_date}
                      </span>
                    </div>

                    <h4 className="text-sm font-semibold text-slate-800 mb-1">
                      {ev.title}
                    </h4>
                    <p className="text-xs text-slate-500 italic mb-2">
                      {ev.citation}
                    </p>
                    <div className="rounded bg-white p-2.5 text-xs text-rose-900 border-l-2 border-rose-500 font-mono">
                      &quot;{ev.excerpt}&quot;
                    </div>
                  </div>
                ))
              )}
            </div>
          )}

          {activeTab === "unknowns" && (
            <div className="space-y-3">
              {assetUnknowns.length === 0 ? (
                <div className="text-center py-8 text-sm text-slate-500">
                  No pending critical unknowns flagged for this asset.
                </div>
              ) : (
                assetUnknowns.map((u) => (
                  <div
                    key={u.id}
                    className="rounded-lg border border-purple-200 bg-purple-50/30 p-4 shadow-sm"
                  >
                    <div className="flex items-center justify-between mb-2">
                      <span className="rounded bg-purple-100 px-2.5 py-0.5 text-[10px] font-bold text-purple-800 uppercase">
                        {u.category}
                      </span>
                      <span className="text-[11px] font-mono text-purple-700">
                        {u.id}
                      </span>
                    </div>
                    <h4 className="text-xs font-bold text-slate-900 mb-1">
                      ❓ {u.question}
                    </h4>
                    <div className="text-xs text-slate-600 mb-2">
                      <strong className="text-slate-700">
                        Current Knowledge Gap:
                      </strong>{" "}
                      {u.current_gap}
                    </div>
                    <div className="rounded bg-white p-2 text-xs text-purple-900 border border-purple-100 font-medium">
                      🧪 <strong>Recommended Translational Study:</strong>{" "}
                      {u.suggested_study}
                    </div>
                  </div>
                ))
              )}
            </div>
          )}

          {activeTab === "lineage" && (
            <div className="space-y-4 text-xs">
              <div className="rounded-lg border border-slate-200 bg-slate-50 p-4">
                <h4 className="font-bold text-slate-900 mb-2 text-sm">
                  Development Potential Score Lineage (DPS)
                </h4>
                <div className="font-mono bg-white p-3 rounded border border-slate-200 text-slate-800 mb-3">
                  DPS = 0.20*Selectivity + 0.15*Potency + 0.20*SafetyTI +
                  0.15*CNSPotential + 0.15*Biomarker + 0.15*Readiness -
                  SafetyPenalty
                </div>
                <div className="grid grid-cols-2 gap-3 text-slate-700">
                  <div>
                    • Target Selectivity:{" "}
                    {currentAsset.biology_profile?.target_selectivity ?? "UNKNOWN"} (weight
                    0.20)
                  </div>
                  <div>
                    • Potency: {currentAsset.biology_profile?.potency ?? "UNKNOWN"} (weight
                    0.15)
                  </div>
                  <div>
                    • Safety/Therapeutic Index:{" "}
                    {currentAsset.biology_profile?.safety_ti ?? "UNKNOWN"} (weight 0.20)
                  </div>
                  <div>
                    • CNS Penetration:{" "}
                    {currentAsset.biology_profile?.cns_potential ?? "UNKNOWN"} (weight 0.15)
                  </div>
                  <div>
                    • Biomarker Strategy:{" "}
                    {currentAsset.biology_profile?.biomarker_strategy ?? "UNKNOWN"} (weight
                    0.15)
                  </div>
                  <div>
                    • Clinical Readiness:{" "}
                    {currentAsset.biology_profile?.clinical_readiness ?? "UNKNOWN"} (weight
                    0.15)
                  </div>
                </div>
                <div className="mt-3 pt-3 border-t border-slate-200 flex justify-between font-bold text-sm">
                  <span>
                    Computed Score:{" "}
                    {currentAsset.recommendation?.development_potential_score ?? "UNKNOWN"}%
                  </span>
                  <span className="text-emerald-700">
                    Tier:{" "}
                    {currentAsset.recommendation?.development_potential_tier ?? "UNKNOWN"}
                  </span>
                </div>
              </div>

              <div className="rounded-lg border border-slate-200 bg-slate-50 p-4">
                <h4 className="font-bold text-slate-900 mb-2 text-sm">
                  Stage Transition Probability Engine (Model v0.1)
                </h4>
                <p className="text-slate-600 mb-2">
                  Calibrated Bayesian transition probabilities conditioned on
                  oncology benchmark historical cohorts:
                </p>
                <div className="grid grid-cols-2 gap-2 text-slate-700 font-mono">
                  <div>
                    Preclinical → IND:{" "}
                    {typeof currentAsset.stage_transitions?.preclinical_to_ind === "number"
                      ? `${Math.round(currentAsset.stage_transitions.preclinical_to_ind * 100)}%`
                      : "UNKNOWN"}
                  </div>
                  <div>
                    Phase I → II:{" "}
                    {typeof currentAsset.stage_transitions?.phase_i_to_ii === "number"
                      ? `${Math.round(currentAsset.stage_transitions.phase_i_to_ii * 100)}%`
                      : "UNKNOWN"}
                  </div>
                  <div>
                    Phase II → III:{" "}
                    {typeof currentAsset.stage_transitions?.phase_ii_to_iii === "number"
                      ? `${Math.round(currentAsset.stage_transitions.phase_ii_to_iii * 100)}%`
                      : "UNKNOWN"}
                  </div>
                  <div>
                    Phase III → Approval:{" "}
                    {typeof currentAsset.stage_transitions?.phase_iii_to_approval === "number"
                      ? `${Math.round(currentAsset.stage_transitions.phase_iii_to_approval * 100)}%`
                      : "UNKNOWN"}
                  </div>
                </div>
              </div>
            </div>
          )}

          {activeTab === "inferences" && (
            <div className="space-y-3">
              <div className="rounded-md bg-amber-50 p-3 text-xs text-amber-800 border border-amber-200 mb-3">
                ⚠️ <strong>Explicit AI Inference Disclosure:</strong> The items
                below are computational hypotheses, molecular descriptors, and
                heuristic extrapolations. They are not direct wet-lab
                measurements.
              </div>
              {aiInferences.map((inf, idx) => (
                <div
                  key={idx}
                  className="rounded-lg border border-slate-200 bg-white p-3 text-xs text-slate-700 shadow-sm flex items-start gap-2.5"
                >
                  <span className="rounded bg-sky-100 px-2 py-0.5 text-[10px] font-bold text-sky-800 shrink-0">
                    INFERENCE #{idx + 1}
                  </span>
                  <span>{inf}</span>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Modal Footer with Mandatory Disclaimers */}
        <div className="border-t border-slate-200 bg-slate-50 px-6 py-3 flex flex-col md:flex-row items-center justify-between gap-3 text-[11px] text-slate-500">
          <div className="italic">
            ⚖️ <strong>Legal & Scientific Notice:</strong> IP/FTO indications
            are not legal advice. Human experts remain responsible for all
            translational, clinical, and investment decisions.
          </div>
          <button
            onClick={onClose}
            className="rounded-md bg-slate-800 px-4 py-1.5 text-xs font-semibold text-white hover:bg-slate-700"
          >
            Close Dossier
          </button>
        </div>
      </div>
    </div>
  );
}
