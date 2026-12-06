import { proxyAiServicesRequest } from "@/lib/ai-services-proxy";

export function GET(request: Request) {
  return proxyAiServicesRequest(
    request,
    "/api/research/copilot/status",
    "GET",
    {
      allowPublicReadonly: true,
    },
  );
}

export function POST(request: Request) {
  return proxyAiServicesRequest(request, "/api/research/copilot", "POST", {
    allowPublicReadonly: true,
  });
}
