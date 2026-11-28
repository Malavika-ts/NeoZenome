import { proxyAiServicesRequest } from "@/lib/ai-services-proxy";

interface RouteContext {
  params: {
    assetId: string;
  };
}

export function GET(request: Request, context: RouteContext) {
  const assetId = encodeURIComponent(context.params.assetId);
  return proxyAiServicesRequest(request, `/api/watchlist/${assetId}`, "GET");
}

export function DELETE(request: Request, context: RouteContext) {
  const assetId = encodeURIComponent(context.params.assetId);
  return proxyAiServicesRequest(request, `/api/watchlist/${assetId}`, "DELETE");
}
