import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { proxyAiServicesRequest } from "../src/lib/ai-services-proxy";

describe("ai-services BFF proxy access control", () => {
  beforeEach(() => {
    vi.stubEnv("AI_SERVICES_URL", "http://ai-services.test");
    vi.stubGlobal("fetch", vi.fn());
  });

  afterEach(() => {
    vi.unstubAllGlobals();
    vi.unstubAllEnvs();
  });

  it("allows anonymous requests on explicitly public read-only routes", async () => {
    vi.mocked(fetch).mockResolvedValueOnce(
      new Response(JSON.stringify({ assets: [] }), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      }),
    );

    const req = new Request("http://localhost/api/assets");
    const res = await proxyAiServicesRequest(req, "/api/assets", "GET", {
      allowPublicReadonly: true,
    });

    expect(res.status).toBe(200);
    expect(fetch).toHaveBeenCalledWith(
      "http://ai-services.test/api/assets",
      expect.objectContaining({
        method: "GET",
      }),
    );
    const callHeaders = vi.mocked(fetch).mock.calls[0]?.[1]?.headers as Record<string, string>;
    expect(callHeaders.Authorization).toBeUndefined();
  });

  it("rejects anonymous requests with 401 on private/mutating routes", async () => {
    const req = new Request("http://localhost/api/watchlist");
    const res = await proxyAiServicesRequest(req, "/api/watchlist", "GET");
    expect(res.status).toBe(401);
    expect(fetch).not.toHaveBeenCalled();
  });
});
