import React from "react";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { GET as getSession } from "../src/app/api/auth/session/route";
import {
  ACCESS_COOKIE,
  REFRESH_COOKIE,
} from "../src/lib/auth-session";
import { Providers } from "../src/components/Providers";
import { navigationMocks } from "./setup";

function jsonResponse(value: unknown, status = 200): Response {
  return new Response(JSON.stringify(value), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

function sessionRequest(withAccessToken = true): Request {
  const cookies = [
    ...(withAccessToken ? [`${ACCESS_COOKIE}=old-access`] : []),
    `${REFRESH_COOKIE}=old-refresh`,
  ];
  return new Request("http://localhost/api/auth/session", {
    headers: { cookie: cookies.join("; ") },
  });
}

describe("authenticated web session", () => {
  beforeEach(() => {
    vi.stubEnv("AUTH_SERVICE_URL", "http://auth.test");
    navigationMocks.replace.mockReset();
    vi.stubGlobal("fetch", vi.fn());
  });

  afterEach(() => {
    cleanup();
    vi.unstubAllGlobals();
    vi.unstubAllEnvs();
  });

  it("refreshes an expired access token before returning the authenticated profile", async () => {
    vi.mocked(fetch)
      .mockResolvedValueOnce(jsonResponse({ error: "expired" }, 401))
      .mockResolvedValueOnce(
        jsonResponse({
          accessToken: "new-access",
          refreshToken: "new-refresh",
          expiresIn: 900,
        }),
      )
      .mockResolvedValueOnce(
        jsonResponse({
          user: { id: "user-1", name: "Test User", email: "test@example.invalid" },
        }),
      );

    const response = await getSession(sessionRequest());
    expect(response.status).toBe(200);
    await expect(response.json()).resolves.toEqual({
      user: {
        id: "user-1",
        name: "Test User",
        email: "test@example.invalid",
      },
    });
    expect(fetch).toHaveBeenNthCalledWith(
      2,
      "http://auth.test/api/v1/auth/refresh",
      expect.objectContaining({ method: "POST", cache: "no-store" }),
    );
    expect(response.headers.get("set-cookie")).toContain(ACCESS_COOKIE);
    expect(response.headers.get("set-cookie")).toContain(REFRESH_COOKIE);
  });

  it("does not clear browser cookies when the Auth service is temporarily unavailable", async () => {
    vi.mocked(fetch).mockResolvedValueOnce(
      jsonResponse({ error: "unavailable" }, 503),
    );

    const response = await getSession(sessionRequest(false));
    expect(response.status).toBe(502);
    expect(response.headers.get("set-cookie")).toBeNull();
  });

  it("clears cookies when the refresh token is confirmed invalid", async () => {
    vi.mocked(fetch)
      .mockResolvedValueOnce(jsonResponse({ error: "expired" }, 401))
      .mockResolvedValueOnce(jsonResponse({ error: "invalid" }, 401));

    const response = await getSession(sessionRequest());
    expect(response.status).toBe(401);
    expect(response.headers.get("set-cookie")).toContain("Max-Age=0");
  });

  it("does not render protected content before session verification", async () => {
    let resolveSession: ((response: Response) => void) | undefined;
    vi.mocked(fetch).mockReturnValueOnce(
      new Promise<Response>((resolve) => {
        resolveSession = resolve;
      }),
    );

    render(
      <Providers requireAuth>
        <div>Protected content</div>
      </Providers>,
    );

    expect(screen.getByRole("status").textContent).toContain("Checking your session");
    expect(screen.queryByText("Protected content")).toBeNull();
    resolveSession?.(
      jsonResponse({
        user: { id: "user-1", name: "Test User", email: "test@example.invalid" },
      }),
    );
    expect(await screen.findByText("Protected content")).toBeTruthy();
  });

  it("redirects confirmed unauthenticated sessions but preserves transient failures on protected routes", async () => {
    vi.mocked(fetch).mockResolvedValueOnce(jsonResponse({ error: "unauthorized" }, 401));
    const { unmount } = render(
      <Providers requireAuth>
        <div>Protected content</div>
      </Providers>,
    );

    await waitFor(() => expect(navigationMocks.replace).toHaveBeenCalledWith("/login"));
    expect(screen.queryByText("Protected content")).toBeNull();
    unmount();

    navigationMocks.replace.mockReset();
    vi.mocked(fetch).mockResolvedValueOnce(jsonResponse({ error: "unavailable" }, 502));
    render(
      <Providers requireAuth>
        <div>Protected content</div>
      </Providers>,
    );
    expect(await screen.findByRole("alert")).toBeTruthy();
    expect(navigationMocks.replace).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button", { name: "Retry" }));
    expect(fetch).toHaveBeenCalledTimes(3);
  });

  it("allows public research routes to render without forcing login", async () => {
    vi.mocked(fetch).mockResolvedValueOnce(jsonResponse({ error: "unauthorized" }, 401));
    render(
      <Providers>
        <div>Public research workspace</div>
      </Providers>,
    );

    expect(screen.getByText("Public research workspace")).toBeTruthy();
    await waitFor(() => expect(fetch).toHaveBeenCalledTimes(1));
    expect(navigationMocks.replace).not.toHaveBeenCalled();
    expect(screen.getByText("Public Research")).toBeTruthy();
  });
});
