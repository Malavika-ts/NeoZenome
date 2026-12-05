import { beforeEach, describe, expect, it, vi } from "vitest";

const { proxyAiServicesRequest } = vi.hoisted(() => ({
  proxyAiServicesRequest: vi.fn(),
}));

vi.mock("../src/lib/ai-services-proxy", () => ({ proxyAiServicesRequest }));

import { POST } from "../src/app/api/decision/compare/route";

describe("Decision comparison proxy", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("preserves backend errors instead of returning a fabricated comparison", async () => {
    const upstreamError = new Response(
      JSON.stringify({ detail: "Comparison service is unavailable." }),
      { status: 503, headers: { "Content-Type": "application/json" } },
    );
    proxyAiServicesRequest.mockResolvedValue(upstreamError);

    const request = new Request("http://localhost/api/decision/compare", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ asset_ids: ["zongertinib", "poziotinib"] }),
    });

    const response = await POST(request);

    expect(proxyAiServicesRequest).toHaveBeenCalledWith(
      request,
      "/api/v1/decision/compare",
      "POST",
      { allowPublicReadonly: true },
    );
    expect(response.status).toBe(503);
    await expect(response.json()).resolves.toEqual({
      detail: "Comparison service is unavailable.",
    });
  });
});
