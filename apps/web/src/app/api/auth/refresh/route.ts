import { NextResponse } from "next/server";
import { isSameOriginRequest } from "@/lib/request-origin";
import {
  REFRESH_COOKIE,
  applyAuthSessionCookies,
  clearAuthSessionCookies,
  readAuthCookie,
  refreshAuthSession,
} from "@/lib/auth-session";

export async function POST(request: Request) {
  if (!isSameOriginRequest(request)) {
    return NextResponse.json({ error: "Invalid request origin." }, { status: 403 });
  }

  const refreshToken = readAuthCookie(request, REFRESH_COOKIE);

  if (!refreshToken) {
    const response = NextResponse.json(
      { error: "Please sign in again." },
      { status: 401, headers: { "Cache-Control": "no-store" } },
    );
    clearAuthSessionCookies(response);
    return response;
  }

  const refreshResult = await refreshAuthSession(refreshToken);
  if (refreshResult.kind === "invalid") {
    const response = NextResponse.json(
      { error: "Your session has expired. Please sign in again." },
      { status: 401, headers: { "Cache-Control": "no-store" } },
    );
    clearAuthSessionCookies(response);
    return response;
  }

  if (refreshResult.kind === "unavailable") {
    return NextResponse.json(
      { error: "Authentication service is temporarily unavailable." },
      { status: 502, headers: { "Cache-Control": "no-store" } },
    );
  }

  const response = NextResponse.json(
    { success: true },
    { headers: { "Cache-Control": "no-store" } },
  );
  applyAuthSessionCookies(response, refreshResult.session);
  return response;
}
