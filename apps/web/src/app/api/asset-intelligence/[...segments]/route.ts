import { NextResponse } from "next/server";
import { proxyAiServicesRequest } from "@/lib/ai-services-proxy";

const ASSET_ID_PATTERN = /^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$/;

const LICENSING_ASSET_IDS: Record<string, string> = {
  zongertinib: "00000000-0000-0000-0000-000000000001",
  tucatinib: "11111111-1111-1111-1111-111111111111",
  neratinib: "22222222-2222-2222-2222-222222222222",
  poziotinib: "33333333-3333-3333-3333-333333333333",
};

function invalidPath(message: string, status = 404) {
  return NextResponse.json({ detail: message }, { status });
}

export async function GET(
  request: Request,
  { params }: { params: { segments: string[] } },
) {
  const [moduleName, rawAssetId, resource] = params.segments;

  if (
    params.segments.length < 2 ||
    params.segments.length > 3 ||
    !rawAssetId ||
    !ASSET_ID_PATTERN.test(rawAssetId)
  ) {
    return invalidPath("Invalid asset intelligence path.");
  }

  const assetId = encodeURIComponent(rawAssetId);
  const selectedResource = resource ?? "profile";
  let backendPath: string;

  switch (moduleName) {
    case "patient-match":
      if (selectedResource === "profile") {
        backendPath = `/api/v1/patient-match/asset/${assetId}`;
      } else if (selectedResource === "intelligence") {
        backendPath = `/api/v1/patient-match/intelligence/${assetId}`;
      } else {
        return invalidPath("Unsupported Patient Match resource.");
      }
      break;

    case "clinical":
      if (selectedResource === "profile") {
        backendPath = `/api/v1/clinical/profile/${assetId}`;
      } else if (
        selectedResource === "intelligence" ||
        selectedResource === "outcomes"
      ) {
        backendPath = `/api/v1/clinical/${selectedResource}/${assetId}`;
      } else {
        return invalidPath("Unsupported Clinical resource.");
      }
      break;

    case "cns":
      if (selectedResource === "profile") {
        backendPath = `/api/v1/cns/profile/${assetId}`;
      } else if (
        selectedResource === "intelligence" ||
        selectedResource === "observations"
      ) {
        backendPath = `/api/v1/cns/${selectedResource}/${assetId}`;
      } else {
        return invalidPath("Unsupported CNS resource.");
      }
      break;

    case "commercial":
      if (selectedResource === "profile") {
        backendPath = `/api/v1/commercial/asset/${assetId}`;
      } else if (
        selectedResource === "assumptions" ||
        selectedResource === "projections"
      ) {
        backendPath = `/api/v1/commercial/asset/${assetId}/${selectedResource}`;
      } else {
        return invalidPath("Unsupported Commercial resource.");
      }
      break;

    case "licensing": {
      const licensingId = LICENSING_ASSET_IDS[rawAssetId.toLowerCase()];

      if (!licensingId) {
        return invalidPath(
          "No Licensing profile is registered for this asset.",
        );
      }

      if (selectedResource === "profile") {
        backendPath = `/api/v1/licensing/assets/${licensingId}`;
      } else if (
        selectedResource === "patents" ||
        selectedResource === "deals"
      ) {
        backendPath = `/api/v1/licensing/assets/${licensingId}/${selectedResource}`;
      } else {
        return invalidPath("Unsupported Licensing resource.");
      }
      break;
    }

    default:
      return invalidPath("Unknown intelligence module.");
  }

  return proxyAiServicesRequest(request, backendPath, "GET", {
    allowPublicReadonly: true,
  });
}
