import { NextResponse } from "next/server";
import { proxyAiServicesRequest } from "@/lib/ai-services-proxy";

const ASSET_ID_PATTERN = /^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$/;
const ALLOWED_ENDPOINTS = new Set([
  "",
  "evaluate",
  "biology",
  "clinical",
  "cns",
  "patients",
  "safety",
  "resistance",
  "combinations",
  "competitive",
  "licensing",
  "commercial",
  "evidence",
  "provenance",
  "lineage",
  "why",
  "history",
  "report",
]);

export async function GET(
  request: Request,
  { params }: { params: { segments: string[] } },
) {
  const [assetId, endpoint, ...rest] = params.segments;
  if (
    !assetId ||
    !ASSET_ID_PATTERN.test(assetId) ||
    (
      rest.length > 0 &&
      !(endpoint === "provenance" && rest.length === 1 && rest[0] === "graph")
    ) ||
    !ALLOWED_ENDPOINTS.has(endpoint ?? "")
  ) {
    return NextResponse.json(
      { detail: "Invalid asset API path." },
      { status: 404 },
    );
  }

  const incomingUrl = new URL(request.url);
  const allowedParams = endpoint === "history" ? ["as_of"] : ["cutoff"];
  const backendRequestUrl = new URL(request.url);
  backendRequestUrl.search = "";
  for (const key of allowedParams) {
    const value = incomingUrl.searchParams.get(key);
    if (value) backendRequestUrl.searchParams.set(key, value);
  }
  const backendRequest = new Request(backendRequestUrl, {
    method: request.method,
    headers: request.headers,
  });
  const suffix =
    endpoint ? `/${endpoint}${rest.length ? `/${rest.join("/")}` : ""}` : "";
  const backendPath =
    endpoint === "provenance" && rest[0] === "graph"
      ? `/api/v1/decision/assets/${encodeURIComponent(assetId)}/provenance/graph`
      : `/api/assets/${encodeURIComponent(assetId)}${suffix}`;
  return proxyAiServicesRequest(
    backendRequest,
    backendPath,
    "GET",
    { allowPublicReadonly: true },
  );
}
