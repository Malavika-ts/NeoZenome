import { NextResponse } from "next/server";
import {
  ACCESS_COOKIE,
  REFRESH_COOKIE,
  applyAuthSessionCookies,
  clearAuthSessionCookies,
  readAuthCookie,
  refreshAuthSession,
  type RefreshedSession,
} from "@/lib/auth-session";

interface AuthenticatedUser {
  id: string;
  name: string | null;
  email: string;
}

function sessionResponse(
  body: object,
  status: number,
  refreshedSession: RefreshedSession | null = null,
  clearCookies = false,
) {
  const response = NextResponse.json(body, {
    status,
    headers: { "Cache-Control": "no-store" },
  });
  if (refreshedSession) applyAuthSessionCookies(response, refreshedSession);
  if (clearCookies) clearAuthSessionCookies(response);
  return response;
}

async function getAuthenticatedUser(
  accessToken: string,
): Promise<Response | null> {
  const authUrl = process.env.AUTH_SERVICE_URL || "http://auth:8081";
  try {
    return await fetch(`${authUrl.replace(/\/$/, "")}/api/v1/auth/me`, {
      headers: {
        Accept: "application/json",
        Authorization: `Bearer ${accessToken}`,
      },
      cache: "no-store",
    });
  } catch {
    return null;
  }
}

function parseAuthenticatedUser(value: unknown): AuthenticatedUser | null {
  if (typeof value !== "object" || value === null) return null;
  const user = (value as Record<string, unknown>).user;
  if (typeof user !== "object" || user === null) return null;
  const record = user as Record<string, unknown>;

  if (
    typeof record.id !== "string" ||
    typeof record.email !== "string" ||
    (record.name !== null && typeof record.name !== "string")
  ) {
    return null;
  }

  return {
    id: record.id,
    name: record.name,
    email: record.email,
  };
}

export async function GET(request: Request) {
  const accessToken = readAuthCookie(request, ACCESS_COOKIE);
  const refreshToken = readAuthCookie(request, REFRESH_COOKIE);
  let currentAccessToken = accessToken;
  let refreshedSession: RefreshedSession | null = null;

  if (!currentAccessToken && refreshToken) {
    const refreshResult = await refreshAuthSession(refreshToken);
    if (refreshResult.kind === "invalid") {
      return sessionResponse({ error: "Please sign in again." }, 401, null, true);
    }
    if (refreshResult.kind === "unavailable") {
      return sessionResponse(
        { error: "Authentication service is temporarily unavailable." },
        502,
      );
    }
    refreshedSession = refreshResult.session;
    currentAccessToken = refreshedSession.accessToken;
  }

  if (!currentAccessToken) {
    return sessionResponse(
      { error: "Please sign in again." },
      401,
      null,
      Boolean(accessToken || refreshToken),
    );
  }

  let profileResponse = await getAuthenticatedUser(currentAccessToken);
  if (!profileResponse) {
    return sessionResponse(
      { error: "Authentication service is temporarily unavailable." },
      502,
      refreshedSession,
    );
  }

  if (profileResponse.status === 401 && refreshToken && !refreshedSession) {
    const refreshResult = await refreshAuthSession(refreshToken);
    if (refreshResult.kind === "invalid") {
      return sessionResponse({ error: "Please sign in again." }, 401, null, true);
    }
    if (refreshResult.kind === "unavailable") {
      return sessionResponse(
        { error: "Authentication service is temporarily unavailable." },
        502,
      );
    }

    refreshedSession = refreshResult.session;
    currentAccessToken = refreshedSession.accessToken;
    profileResponse = await getAuthenticatedUser(currentAccessToken);
    if (!profileResponse) {
      return sessionResponse(
        { error: "Authentication service is temporarily unavailable." },
        502,
        refreshedSession,
      );
    }
  }

  if (profileResponse.status === 401 && refreshedSession) {
    return sessionResponse(
      { error: "The refreshed session could not be verified." },
      502,
      refreshedSession,
    );
  }

  if (profileResponse.status === 401) {
    return sessionResponse({ error: "Please sign in again." }, 401, null, true);
  }
  if (!profileResponse.ok) {
    return sessionResponse(
      { error: "Authentication service is temporarily unavailable." },
      502,
      refreshedSession,
    );
  }

  let payload: unknown;
  try {
    payload = await profileResponse.json();
  } catch {
    return sessionResponse(
      { error: "Authentication service returned an invalid response." },
      502,
      refreshedSession,
    );
  }

  const user = parseAuthenticatedUser(payload);
  if (!user) {
    return sessionResponse(
      { error: "Authentication service returned an invalid response." },
      502,
      refreshedSession,
    );
  }

  return sessionResponse({ user }, 200, refreshedSession);
}
