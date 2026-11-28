import { describe, expect, it } from "vitest";
import { isSameOriginRequest } from "../src/lib/request-origin";

describe("same-origin auth request validation", () => {
  it("accepts a browser origin matching the forwarded public host", () => {
    const request = new Request("http://ai-rxos-web:3000/api/auth/login", {
      headers: {
        origin: "http://localhost:3000",
        host: "ai-rxos-web:3000",
        "x-forwarded-host": "localhost:3000",
        "x-forwarded-proto": "http",
      },
    });

    expect(isSameOriginRequest(request)).toBe(true);
  });

  it("rejects cross-origin and missing-origin requests", () => {
    const crossOriginRequest = new Request(
      "http://ai-rxos-web:3000/api/auth/login",
      {
        headers: {
          origin: "https://attacker.example",
          host: "ai-rxos-web:3000",
        },
      },
    );
    const missingOriginRequest = new Request(
      "http://ai-rxos-web:3000/api/auth/login",
    );

    expect(isSameOriginRequest(crossOriginRequest)).toBe(false);
    expect(isSameOriginRequest(missingOriginRequest)).toBe(false);
  });
});
