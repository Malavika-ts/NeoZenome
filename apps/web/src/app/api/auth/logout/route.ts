import { NextResponse } from "next/server";
import { isSameOriginRequest } from "@/lib/request-origin";
import {
  REFRESH_COOKIE,
  clearAuthSessionCookies,
  readAuthCookie,
} from "@/lib/auth-session";

export async function POST(request: Request) {
  if (!isSameOriginRequest(request)) {
    return NextResponse.json({ error: "Invalid request origin." }, { status: 403 });
  }

  const refreshToken = readAuthCookie(request, REFRESH_COOKIE);

  if (refreshToken) {
    let upstream: Response;
    try {
      const authUrl = process.env.AUTH_SERVICE_URL || "http://auth:8081";
      upstream = await fetch(`${authUrl.replace(/\/$/, "")}/api/v1/auth/logout`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ refreshToken }),
        cache: "no-store",
      });
    } catch {
      return NextResponse.json(
        { error: "Authentication service is unavailable; sign out could not be completed." },
        { status: 502, headers: { "Cache-Control": "no-store" } },
      );
    }

    if (!upstream.ok && upstream.status !== 401) {
      return NextResponse.json(
        { error: "Authentication service could not revoke this session." },
        { status: 502, headers: { "Cache-Control": "no-store" } },
      );
    }
  }

  const response = new NextResponse(null, { status: 204 });
  clearAuthSessionCookies(response);
  return response;
}
