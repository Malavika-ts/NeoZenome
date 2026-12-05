import { beforeEach, describe, expect, it, vi } from "vitest";

const { proxyAiServicesRequest } = vi.hoisted(() => ({
  proxyAiServicesRequest: vi.fn(),
}));

vi.mock("../src/lib/ai-services-proxy", () => ({ proxyAiServicesRequest }));

import { GET } from "../src/app/api/assets/[...segments]/route";

describe("asset API proxy", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    proxyAiServicesRequest.mockResolvedValue(
      new Response(null, { status: 204 }),
    );
  });

  it("maps provenance graph requests to the registered decision API route", async () => {
    const request = new Request(
      "http://localhost/api/assets/zongertinib/provenance/graph",
    );

    await GET(request, {
      params: {
        segments: ["zongertinib", "provenance", "graph"],
      },
    });

    expect(proxyAiServicesRequest).toHaveBeenCalledTimes(1);
    const call = proxyAiServicesRequest.mock.calls[0];
    if (!call) throw new Error("Expected the proxy request call.");
    expect(call[1]).toBe(
      "/api/v1/decision/assets/zongertinib/provenance/graph",
    );
    expect(call[2]).toBe("GET");
  });

  it("sanitizes query parameters without duplicating them onto the backend path", async () => {
    const request = new Request(
      "http://localhost/api/assets/zongertinib/history?as_of=2020-01-01&extra=ignored",
    );

    await GET(request, {
      params: {
        segments: ["zongertinib", "history"],
      },
    });

    expect(proxyAiServicesRequest).toHaveBeenCalledTimes(1);
    const call = proxyAiServicesRequest.mock.calls[0];
    if (!call) throw new Error("Expected the proxy request call.");
    expect(new URL(call[0].url).search).toBe("?as_of=2020-01-01");
    expect(call[1]).toBe("/api/assets/zongertinib/history");
  });
});
