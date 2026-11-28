import { proxyAiServicesRequest } from "@/lib/ai-services-proxy";

export function GET(request: Request) {
  return proxyAiServicesRequest(request, "/api/opportunities", "GET");
}

export function POST(request: Request) {
  return proxyAiServicesRequest(request, "/api/opportunities", "POST");
}
