"use client";

import React, { useState } from "react";

type EndpointResult =
  | { status: "available"; data: unknown }
  | { status: "unavailable"; error: string };

const ENDPOINTS = [
  {
    id: "patientMatch",
    group: "Patient Match",
    label: "Population profile",
    path: (id: string) => `patient-match/${id}`,
  },
  {
    id: "clinical",
    group: "Clinical",
    label: "Clinical development profile",
    path: (id: string) => `clinical/${id}`,
  },
  {
    id: "cns",
    group: "CNS",
    label: "CNS intelligence profile",
    path: (id: string) => `cns/${id}`,
  },
  {
    id: "commercialProfile",
    group: "Commercial",
    label: "Commercial opportunity profile",
    path: (id: string) => `commercial/${id}`,
  },
  {
    id: "commercialAssumptions",
    group: "Commercial",
    label: "Market assumptions and provenance",
    path: (id: string) => `commercial/${id}/assumptions`,
  },
  {
    id: "commercialProjections",
    group: "Commercial",
    label: "Revenue scenarios",
    path: (id: string) => `commercial/${id}/projections`,
  },
  {
    id: "licensing",
    group: "Licensing",
    label: "Ownership, patents and deal history",
    path: (id: string) => `licensing/${id}`,
  },
] as const;

const GROUPS = [
  { title: "Patient Match", ids: ["patientMatch"] },
  { title: "Clinical", ids: ["clinical"] },
  { title: "CNS", ids: ["cns"] },
  {
    title: "Commercial",
    ids: [
      "commercialProfile",
      "commercialAssumptions",
      "commercialProjections",
    ],
  },
  { title: "Licensing & Intellectual Property", ids: ["licensing"] },
];

function isRecord(value: unknown): value is Record<string, unknown> {
  return value !== null && typeof value === "object" && !Array.isArray(value);
}

function readableLabel(value: string): string {
  return value
    .replace(/([a-z0-9])([A-Z])/g, "$1 $2")
    .replace(/_/g, " ")
    .replace(/\b\w/g, (letter) => letter.toUpperCase());
}

function errorMessage(data: unknown, status: number): string {
  if (isRecord(data) && typeof data.detail === "string") {
    return data.detail;
  }
  if (isRecord(data) && typeof data.error === "string") {
    return data.error;
  }
  return `Request failed with HTTP ${status}.`;
}

function fieldNote(field: string): string | null {
  const key = field.toLowerCase();

  if (
    [
      "patient_match_score",
      "confidence",
      "clinical_success_probability",
      "clinical_readiness_score",
      "development_risk_score",
    ].includes(key)
  ) {
    return "Prototype or model-derived estimate; not a validated clinical prediction.";
  }

  if (
    [
      "orr_pct",
      "cr_pct",
      "dor_months",
      "pfs_months",
      "cbr_pct",
    ].includes(key)
  ) {
    return "Reported trial outcome. Interpret only in the context of its cited trial and study population.";
  }

  if (key.includes("peak_sales")) {
    return "Scenario-model estimate, not actual sales or company guidance.";
  }

  if (
    [
      "cns_exposure_score",
      "cns_activity_score",
      "cns_translational_confidence",
    ].includes(key)
  ) {
    return "Translational or prototype score; not a human intracranial response rate.";
  }

  return null;
}

function DataTree({
  value,
  fieldName = "",
  depth = 0,
}: {
  value: unknown;
  fieldName?: string;
  depth?: number;
}) {
  if (value === null || value === undefined) {
    return <span className="text-slate-400">Not reported</span>;
  }

  if (
    typeof value === "string" ||
    typeof value === "number" ||
    typeof value === "boolean"
  ) {
    return (
      <span className="break-words text-sm text-slate-800">
        {String(value)}
      </span>
    );
  }

  if (Array.isArray(value)) {
    if (value.length === 0) {
      return (
        <span className="text-sm text-slate-500">
          No records returned.
        </span>
      );
    }

    const primitiveArray = value.every(
      (item) =>
        item === null ||
        ["string", "number", "boolean"].includes(typeof item),
    );

    if (primitiveArray) {
      return (
        <ul className="list-disc space-y-1 pl-5 text-sm text-slate-700">
          {value.map((item, index) => (
            <li key={index}>{item === null ? "Not reported" : String(item)}</li>
          ))}
        </ul>
      );
    }

    return (
      <div className="grid gap-2 md:grid-cols-2">
        {value.map((item, index) => (
          <div
            key={index}
            className="min-w-0 rounded-md border border-slate-200 bg-white p-3"
          >
            <div className="mb-2 text-xs font-semibold text-slate-500">
              Record {index + 1}
            </div>
            <DataTree value={item} depth={depth + 1} />
          </div>
        ))}
      </div>
    );
  }

  if (isRecord(value)) {
    // FastAPI may wrap list responses as { value: [...], Count: n }.
    if (Array.isArray(value.value)) {
      return (
        <div className="space-y-2">
          {typeof value.Count === "number" && (
            <p className="text-xs text-slate-500">
              Records returned: {value.Count}
            </p>
          )}
          <DataTree value={value.value} fieldName={fieldName} depth={depth + 1} />
        </div>
      );
    }

    const ignoredFields = new Set([
      "id",
      "asset_id",
      "content_hash",
      "created_at",
      "updated_at",
    ]);

    const entries = Object.entries(value).filter(
      ([key]) => !ignoredFields.has(key),
    );

    if (entries.length === 0) {
      return <span className="text-sm text-slate-500">No details reported.</span>;
    }

    return (
      <div className={depth === 0 ? "grid gap-2 sm:grid-cols-2" : "space-y-2"}>
        {entries.map(([key, child]) => {
          const note = fieldNote(key);

          return (
            <div
              key={key}
              className="min-w-0 rounded-md bg-white/80 p-2"
            >
              <div className="mb-1 text-xs font-semibold text-slate-600">
                {readableLabel(key)}
              </div>
              <DataTree
                value={child}
                fieldName={key}
                depth={depth + 1}
              />
              {note && (
                <p className="mt-1 text-[11px] text-amber-800">{note}</p>
              )}
            </div>
          );
        })}
      </div>
    );
  }

  return <span className="text-sm text-slate-500">Unsupported data format.</span>;
}

export function AssetIntelligencePanel({ assetId }: { assetId: string }) {
  const [expanded, setExpanded] = useState(false);
  const [loading, setLoading] = useState(false);
  const [loaded, setLoaded] = useState(false);
  const [results, setResults] = useState<Record<string, EndpointResult>>({});

  async function loadIntelligence() {
    setLoading(true);

    const entries = await Promise.all(
      ENDPOINTS.map(async (endpoint) => {
        try {
          const response = await fetch(
            `/api/asset-intelligence/${endpoint.path(encodeURIComponent(assetId))}`,
            {
              method: "GET",
              credentials: "same-origin",
              cache: "no-store",
              headers: { Accept: "application/json" },
            },
          );

          const data: unknown = await response.json();

          if (!response.ok) {
            return [
              endpoint.id,
              {
                status: "unavailable",
                error: errorMessage(data, response.status),
              },
            ] as const;
          }

          return [
            endpoint.id,
            { status: "available", data },
          ] as const;
        } catch {
          return [
            endpoint.id,
            {
              status: "unavailable",
              error: "Could not connect to the intelligence service.",
            },
          ] as const;
        }
      }),
    );

    setResults(Object.fromEntries(entries));
    setLoaded(true);
    setLoading(false);
  }

  function togglePanel() {
    const next = !expanded;
    setExpanded(next);

    if (next && !loaded && !loading) {
      void loadIntelligence();
    }
  }

  return (
    <div className="mt-4 rounded-xl border border-indigo-200 bg-indigo-50/40 p-3">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h4 className="text-sm font-bold text-slate-900">
            Full Asset Intelligence
          </h4>
          <p className="mt-1 text-xs text-slate-600">
            Patient Match · Clinical · CNS · Commercial · Licensing
          </p>
        </div>

        <button
          type="button"
          aria-expanded={expanded}
          onClick={togglePanel}
          className="rounded-md bg-indigo-700 px-3 py-2 text-xs font-semibold text-white hover:bg-indigo-800"
        >
          {expanded ? "Hide intelligence" : "Load full intelligence"}
        </button>
      </div>

      {expanded && (
        <div className="mt-4 space-y-4">
          <div className="rounded-md border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900">
            Research decision-support data only. Prototype scores and
            modelled projections are not validated clinical predictions.
            Observed trial outcomes apply only to their reported study
            populations. Preclinical CNS findings are not human clinical
            outcomes.
          </div>

          {loading && (
            <p className="text-sm text-slate-600">
              Loading intelligence from the five modules...
            </p>
          )}

          {GROUPS.map((group) => (
            <section
              key={group.title}
              className="rounded-lg border border-slate-200 bg-white p-3"
            >
              <h5 className="mb-3 text-sm font-bold text-slate-900">
                {group.title}
              </h5>

              <div className="space-y-3">
                {group.ids.map((id) => {
                  const endpoint = ENDPOINTS.find((item) => item.id === id);
                  const result = results[id];

                  if (!endpoint) return null;

                  return (
                    <div
                      key={id}
                      className="rounded-md border border-slate-100 bg-slate-50 p-3"
                    >
                      <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
                        <span className="text-xs font-semibold text-slate-800">
                          {endpoint.label}
                        </span>

                        {result && (
                          <span
                            className={`rounded-full px-2 py-1 text-[10px] font-semibold ${
                              result.status === "available"
                                ? "bg-emerald-100 text-emerald-800"
                                : "bg-amber-100 text-amber-900"
                            }`}
                          >
                            {result.status === "available"
                              ? "Available"
                              : "Unavailable"}
                          </span>
                        )}
                      </div>

                      {!result && !loading && (
                        <p className="text-xs text-slate-500">
                          Not loaded.
                        </p>
                      )}

                      {result?.status === "available" && (
                        <DataTree value={result.data} />
                      )}

                      {result?.status === "unavailable" && (
                        <p className="text-xs text-amber-800">
                          {result.error}
                        </p>
                      )}
                    </div>
                  );
                })}
              </div>
            </section>
          ))}

          {loaded && (
            <button
              type="button"
              onClick={() => void loadIntelligence()}
              disabled={loading}
              className="rounded-md border border-slate-300 bg-white px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-50"
            >
              {loading ? "Refreshing..." : "Refresh intelligence"}
            </button>
          )}
        </div>
      )}
    </div>
  );
}
