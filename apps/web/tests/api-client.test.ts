import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import {
  requestJson,
  subscribeColdStartStatus,
  type ColdStartStatus,
} from "../src/lib/api-client";

describe("api-client cold-start retry and timeout handling", () => {
  beforeEach(() => {
    vi.stubGlobal("fetch", vi.fn());
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("retries transient 503 responses on idempotent GET with bounded backoff and notifies listeners", async () => {
    const statuses: ColdStartStatus[] = [];
    const unsubscribe = subscribeColdStartStatus((status) => statuses.push(status));

    vi.mocked(fetch)
      .mockResolvedValueOnce(
        new Response(JSON.stringify({ detail: "Waking" }), { status: 503 }),
      )
      .mockResolvedValueOnce(
        new Response(JSON.stringify({ detail: "Gateway waking" }), { status: 502 }),
      )
      .mockResolvedValueOnce(
        new Response(JSON.stringify({ ok: true }), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        }),
      );

    const data = await requestJson<{ ok: boolean }>("/api/assets", {
      maxRetries: 2,
      retryDelayMs: 5,
    });
    unsubscribe();

    expect(data).toEqual({ ok: true });
    expect(fetch).toHaveBeenCalledTimes(3);
    expect(statuses.some((item) => item.waking)).toBe(true);
    expect(statuses.at(-1)?.waking).toBe(false);
  });

  it("does not retry mutating POST requests to avoid duplicate submissions", async () => {
    vi.mocked(fetch).mockResolvedValueOnce(
      new Response(JSON.stringify({ detail: "Service unavailable" }), {
        status: 503,
        headers: { "Content-Type": "application/json" },
      }),
    );

    await expect(
      requestJson("/api/watchlist", {
        method: "POST",
        body: { asset_id: "zongertinib" },
      }),
    ).rejects.toThrow("Service unavailable");
    expect(fetch).toHaveBeenCalledTimes(1);
  });

  it("aborts and throws clear timeout error when request exceeds timeoutMs", async () => {
    vi.mocked(fetch).mockImplementation(
      (_url, init) =>
        new Promise((_resolve, reject) => {
          init?.signal?.addEventListener("abort", () => {
            reject(new DOMException("Aborted", "AbortError"));
          });
        }),
    );

    await expect(
      requestJson("/api/assets", { timeoutMs: 25, maxRetries: 0 }),
    ).rejects.toThrow(/timed out/i);
  });
});
