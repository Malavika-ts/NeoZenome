import { NextResponse } from "next/server";
import {
  ADMIN_COOKIE,
  getAdminAuthServiceUrl,
  hasAdminRole,
  isAdminEmailAllowed,
  isSecureRequest,
  verifyAdminJwt,
} from "@/lib/admin-auth";

export async function POST(request: Request) {
  const authUrl = getAdminAuthServiceUrl();
  if (!authUrl) {
    return NextResponse.json(
      { error: "AUTH_SERVICE_URL is not configured." },
      { status: 503 },
    );
  }

  let body: { email?: string; password?: string };
  try {
    body = (await request.json()) as { email?: string; password?: string };
  } catch {
    return NextResponse.json({ error: "Invalid JSON payload." }, { status: 400 });
  }

  if (!body.email || !body.password) {
    return NextResponse.json(
      { error: "Email and password are required." },
      { status: 400 },
    );
  }

  if (!isAdminEmailAllowed(body.email)) {
    return NextResponse.json(
      { error: "This account is not authorized for the Admin Console." },
      { status: 403 },
    );
  }

  let upstream: Response;
  try {
    const signal =
      typeof AbortSignal !== "undefined" && "timeout" in AbortSignal
        ? AbortSignal.timeout(55_000)
        : undefined;
    upstream = await fetch(`${authUrl}/api/v1/auth/login`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Accept: "application/json",
      },
      body: JSON.stringify({ email: body.email, password: body.password }),
      cache: "no-store",
      ...(signal ? { signal } : {}),
    });
  } catch {
    return NextResponse.json(
      { error: "Authentication service is temporarily unavailable." },
      { status: 502 },
    );
  }

  const payload = (await upstream.json().catch(() => null)) as Record<
    string,
    unknown
  > | null;

  if (!upstream.ok || !payload) {
    return NextResponse.json(
      {
        error:
          (payload && typeof payload.error === "string" && payload.error) ||
          "Invalid admin credentials.",
      },
      { status: upstream.status >= 400 ? upstream.status : 401 },
    );
  }

  const accessToken =
    typeof payload.accessToken === "string" ? payload.accessToken : "";
  const claims = await verifyAdminJwt(accessToken);
  if (!claims || !hasAdminRole(claims)) {
    return NextResponse.json(
      { error: "This account does not have Admin Console privileges." },
      { status: 403 },
    );
  }

  const response = NextResponse.json(
    { ok: true, user: { id: claims.sub, email: claims.email, roles: claims.roles } },
    { status: 200, headers: { "Cache-Control": "no-store" } },
  );
  response.cookies.set(ADMIN_COOKIE, accessToken, {
    httpOnly: true,
    sameSite: "lax",
    secure: isSecureRequest(request),
    path: "/",
    maxAge: 60 * 15,
  });
  return response;
}
