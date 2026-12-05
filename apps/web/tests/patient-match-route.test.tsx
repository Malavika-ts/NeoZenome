import { beforeEach, describe, expect, it, vi } from "vitest";

const { proxyAiServicesRequest } = vi.hoisted(() => ({
  proxyAiServicesRequest: vi.fn(),
}));

vi.mock("../src/lib/ai-services-proxy", () => ({ proxyAiServicesRequest }));

import { GET } from "../src/app/api/patient-match/[...segments]/route";

describe("PatientMatch intelligence proxy", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    proxyAiServicesRequest.mockResolvedValue(
      new Response(null, { status: 204 }),
    );
  });

  it("maps the UI cutoff to the backend parameter without duplicating the query", async () => {
    const request = new Request(
      "http://localhost/api/patient-match/intelligence/ox-her2-01?cutoff=2024-01-01",
    );

    await GET(request, {
      params: { segments: ["intelligence", "ox-her2-01"] },
    });

    expect(proxyAiServicesRequest).toHaveBeenCalledTimes(1);
    const call = proxyAiServicesRequest.mock.calls[0];
    if (!call) throw new Error("Expected the proxy request call.");
    const [backendRequest, backendPath, method] = call;
    const backendUrl = new URL(backendRequest.url);
    expect(backendPath).toBe(
      "/api/v1/patient-match/intelligence/ox-her2-01",
    );
    expect(method).toBe("GET");
    expect([...backendUrl.searchParams.entries()]).toEqual([
      ["prediction_cutoff", "2024-01-01"],
    ]);
  });
});
