import { afterEach, describe, expect, it, vi } from "vitest";
import { buildPgPoolConfig } from "./pgPool.js";

describe("buildPgPoolConfig", () => {
  afterEach(() => {
    vi.unstubAllEnvs();
  });

  it("enables strict SSL and bounded pooling for Neon URLs in production", () => {
    vi.stubEnv("NODE_ENV", "production");
    const cfg = buildPgPoolConfig(
      "postgresql://ai_rxos:pw@ep-test-123.us-east-1.aws.neon.tech/ai_rxos?sslmode=require",
    );
    expect(cfg.max).toBe(5);
    expect(cfg.connectionTimeoutMillis).toBe(15_000);
    expect(cfg.idleTimeoutMillis).toBe(30_000);
    expect(cfg.ssl).toEqual({ rejectUnauthorized: true });
  });

  it("keeps SSL disabled for local Docker postgres hostnames", () => {
    vi.stubEnv("NODE_ENV", "production");
    const cfg = buildPgPoolConfig(
      "postgresql://ai_rxos:pw@postgres:5432/ai_rxos",
    );
    expect(cfg.ssl).toBeUndefined();
  });
});
