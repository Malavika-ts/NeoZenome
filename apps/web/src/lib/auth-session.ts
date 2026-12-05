import { NextResponse } from "next/server";

export const ACCESS_COOKIE = "ai_rxos_access_token";
export const REFRESH_COOKIE = "ai_rxos_refresh_token";

export interface RefreshedSession {
  accessToken: string;
  refreshToken: string;
  expiresIn: number;
}

export type SessionRefreshResult =
  | { kind: "refreshed"; session: RefreshedSession }
  | { kind: "invalid" }
  | { kind: "unavailable" };

export function readAuthCookie(request: Request, name: string): string | undefined {
  const entry = (request.headers.get("cookie") || "")
    .split(";")
    .map((part) => part.trim())
    .find((part) => part.startsWith(`${name}=`));

  if (!entry) return undefined;

  try {
    return decodeURIComponent(entry.slice(name.length + 1));
  } catch {
    return undefined;
  }
}

export async function refreshAuthSession(
  refreshToken: string,
): Promise<SessionRefreshResult> {
  const authUrl = process.env.AUTH_SERVICE_URL || "http://auth:8081";
  let response: Response;

  try {
    const signal =
      typeof AbortSignal !== "undefined" && "timeout" in AbortSignal
        ? AbortSignal.timeout(55_000)
        : undefined;
    response = await fetch(
      `${authUrl.replace(/\/$/, "")}/api/v1/auth/refresh`,
      {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Accept: "application/json",
        },
        body: JSON.stringify({ refreshToken }),
        cache: "no-store",
        ...(signal ? { signal } : {}),
      },
    );
  } catch {
    return { kind: "unavailable" };
  }

  if (response.status === 401 || response.status === 403) {
    return { kind: "invalid" };
  }
  if (!response.ok) return { kind: "unavailable" };

  let data: unknown;
  try {
    data = await response.json();
  } catch {
    return { kind: "unavailable" };
  }

  if (typeof data !== "object" || data === null) {
    return { kind: "unavailable" };
  }

  const record = data as Record<string, unknown>;
  const accessToken = record.accessToken;
  const nextRefreshToken = record.refreshToken;
  const expiresIn = record.expiresIn;
  if (
    typeof accessToken !== "string" ||
    typeof nextRefreshToken !== "string" ||
    typeof expiresIn !== "number" ||
    !Number.isFinite(expiresIn) ||
    expiresIn <= 0
  ) {
    return { kind: "unavailable" };
  }

  return {
    kind: "refreshed",
    session: {
      accessToken,
      refreshToken: nextRefreshToken,
      expiresIn,
    },
  };
}

export function applyAuthSessionCookies(
  response: NextResponse,
  session: RefreshedSession,
) {
  const secure = process.env.NODE_ENV === "production";
  const configuredRefreshDays = Number.parseInt(
    process.env.JWT_REFRESH_TTL_DAYS || "30",
    10,
  );
  const refreshDays =
    Number.isFinite(configuredRefreshDays) && configuredRefreshDays > 0
      ? configuredRefreshDays
      : 30;

  response.cookies.set(ACCESS_COOKIE, session.accessToken, {
    httpOnly: true,
    secure,
    sameSite: "lax",
    path: "/",
    maxAge: session.expiresIn,
  });

  response.cookies.set(REFRESH_COOKIE, session.refreshToken, {
    httpOnly: true,
    secure,
    sameSite: "lax",
    path: "/",
    maxAge: refreshDays * 24 * 60 * 60,
  });
}

export function clearAuthSessionCookies(response: NextResponse) {
  const options = {
    httpOnly: true,
    secure: process.env.NODE_ENV === "production",
    sameSite: "lax" as const,
    path: "/",
    maxAge: 0,
  };

  response.cookies.set(ACCESS_COOKIE, "", options);
  response.cookies.set(REFRESH_COOKIE, "", options);
}
