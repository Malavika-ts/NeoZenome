import { proxyAiServicesRequest } from "@/lib/ai-services-proxy";

interface RouteContext {
  params: {
    id: string;
  };
}

export function GET(request: Request, context: RouteContext) {
  const id = encodeURIComponent(context.params.id);
  return proxyAiServicesRequest(request, `/api/opportunities/${id}`, "GET");
}
