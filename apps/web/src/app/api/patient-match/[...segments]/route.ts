import { NextResponse } from "next/server";
import { proxyAiServicesRequest } from "@/lib/ai-services-proxy";

const ASSET_ID_PATTERN = /^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$/;

export async function GET(
  request: Request,
  { params }: { params: { segments: string[] } },
) {
  const [kind, assetId, ...rest] = params.segments;
  if (
    kind !== "intelligence" ||
    !assetId ||
    !ASSET_ID_PATTERN.test(assetId) ||
    rest.length > 0
  ) {
    return NextResponse.json(
      { detail: "Invalid PatientMatch API path." },
      { status: 404 },
    );
  }

  const incomingUrl = new URL(request.url);
  const cutoff = incomingUrl.searchParams.get("cutoff");
  const backendRequestUrl = new URL(request.url);
  backendRequestUrl.search = "";
  if (cutoff) {
    backendRequestUrl.searchParams.set("prediction_cutoff", cutoff);
  }
  const backendRequest = new Request(backendRequestUrl, {
    method: request.method,
    headers: request.headers,
  });
  return proxyAiServicesRequest(
    backendRequest,
    `/api/v1/patient-match/intelligence/${encodeURIComponent(assetId)}`,
    "GET",
    { allowPublicReadonly: true },
  );
}

export function POST(
  request: Request,
  { params }: { params: { segments: string[] } },
) {
  if (params.segments.length !== 1 || params.segments[0] !== "scenario") {
    return NextResponse.json(
      { detail: "Invalid PatientMatch API path." },
      { status: 404 },
    );
  }
  return proxyAiServicesRequest(
    request,
    "/api/v1/patient-match/scenario",
    "POST",
    { allowPublicReadonly: true },
  );
}
