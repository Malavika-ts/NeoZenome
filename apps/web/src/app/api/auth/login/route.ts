import { NextResponse } from "next/server";
import { isSameOriginRequest } from "@/lib/request-origin";

const ACCESS_COOKIE = "ai_rxos_access_token";
const REFRESH_COOKIE = "ai_rxos_refresh_token";

export async function POST(request: Request) {
  if (!isSameOriginRequest(request)) {
    return NextResponse.json({ error: "Invalid request origin." }, { status: 403 });
  }

  let credentials: { email?: string; password?: string };

  try {
    credentials = await request.json();
  } catch {
    return NextResponse.json({ error: "Invalid request body." }, { status: 400 });
  }

  if (
    typeof credentials.email !== "string" ||
    typeof credentials.password !== "string" ||
    !credentials.email.trim() ||
    !credentials.password
  ) {
    return NextResponse.json(
      { error: "Email and password are required." },
      { status: 400 },
    );
  }

  const authUrl = process.env.AUTH_SERVICE_URL || "http://auth:8081";

  try {
    const upstream = await fetch(
      `${authUrl.replace(/\/$/, "")}/api/v1/auth/login`,
      {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Accept: "application/json",
        },
        body: JSON.stringify({
          email: credentials.email.trim(),
          password: credentials.password,
        }),
        cache: "no-store",
      },
    );

    const data = await upstream.json().catch(() => ({}));

    if (upstream.status === 202 && data.code === "mfa_challenge") {
      return NextResponse.json(
        {
          code: "mfa_required",
          message: "Multi-factor authentication is required. MFA verification is not yet connected to this login page.",
          methods: data.methods || [],
        },
        { status: 202 },
      );
    }

    if (!upstream.ok) {
      return NextResponse.json(
        {
          error:
            typeof data.message === "string"
              ? data.message
              : "Login failed. Check your credentials and try again.",
          code: typeof data.code === "string" ? data.code : "login_failed",
        },
        { status: upstream.status },
      );
    }

    if (
      typeof data.accessToken !== "string" ||
      typeof data.refreshToken !== "string" ||
      typeof data.expiresIn !== "number"
    ) {
      return NextResponse.json(
        { error: "The authentication service returned an invalid response." },
        { status: 502 },
      );
    }

    const secure = process.env.NODE_ENV === "production";
    const refreshDays = Math.max(
      1,
      Number.parseInt(process.env.JWT_REFRESH_TTL_DAYS || "30", 10) || 30,
    );

    const response = NextResponse.json({ success: true });

    response.cookies.set(ACCESS_COOKIE, data.accessToken, {
      httpOnly: true,
      secure,
      sameSite: "lax",
      path: "/",
      maxAge: Math.max(1, data.expiresIn),
    });

    response.cookies.set(REFRESH_COOKIE, data.refreshToken, {
      httpOnly: true,
      secure,
      sameSite: "lax",
      path: "/",
      maxAge: refreshDays * 24 * 60 * 60,
    });

    return response;
  } catch (error) {
    console.error("Authentication service request failed:", error);
    return NextResponse.json(
      { error: "Authentication service is unavailable." },
      { status: 502 },
    );
  }
}
