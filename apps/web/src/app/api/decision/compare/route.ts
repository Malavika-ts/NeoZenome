import { proxyAiServicesRequest } from "@/lib/ai-services-proxy";

export function POST(request: Request) {
  return proxyAiServicesRequest(
    request,
    "/api/v1/decision/compare",
    "POST",
    { allowPublicReadonly: true },
  );
}
