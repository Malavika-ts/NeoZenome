import { NextResponse } from "next/server";
import { isSameOriginRequest } from "@/lib/request-origin";

interface RegistrationRequest {
  email?: unknown;
  password?: unknown;
  displayName?: unknown;
  organizationId?: unknown;
}

interface RegistrationResponse {
  accessToken?: unknown;
  refreshToken?: unknown;
  expiresIn?: unknown;
}

async function revokeRegistrationSession(authUrl: string, refreshToken: string) {
  try {
    const response = await fetch(
      `${authUrl.replace(/\/$/, "")}/api/v1/auth/logout`,
      {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ refreshToken }),
        cache: "no-store",
      },
    );

    if (!response.ok) {
      console.error("Failed to revoke the temporary registration session", {
        status: response.status,
      });
    }
  } catch (error) {
    console.error("Failed to revoke the temporary registration session", error);
  }
}

export async function POST(request: Request) {
  if (!isSameOriginRequest(request)) {
    return NextResponse.json({ error: "Invalid request origin." }, { status: 403 });
  }

  let credentials: RegistrationRequest;

  try {
    credentials = await request.json();
  } catch {
    return NextResponse.json({ error: "Invalid request body." }, { status: 400 });
  }

  if (
    typeof credentials.email !== "string" ||
    !credentials.email.trim() ||
    typeof credentials.password !== "string" ||
    credentials.password.length < 8 ||
    typeof credentials.displayName !== "string" ||
    !credentials.displayName.trim()
  ) {
    return NextResponse.json(
      { error: "Name, a valid email address, and a password of at least 8 characters are required." },
      { status: 400 },
    );
  }

  if (credentials.organizationId !== undefined) {
    return NextResponse.json(
      { error: "Register without an organization ID. Ask an organization administrator for an invitation." },
      { status: 400 },
    );
  }

  const email = credentials.email.trim();
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) {
    return NextResponse.json(
      { error: "Enter a valid email address." },
      { status: 400 },
    );
  }

  const authUrl = process.env.AUTH_SERVICE_URL || "http://auth:8081";

  try {
    const upstream = await fetch(
      `${authUrl.replace(/\/$/, "")}/api/v1/auth/register`,
      {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Accept: "application/json",
        },
        body: JSON.stringify({
          email,
          password: credentials.password,
          displayName: credentials.displayName.trim(),
        }),
        cache: "no-store",
      },
    );

    const data = (await upstream.json().catch(() => ({}))) as
      | RegistrationResponse
      | { code?: unknown; message?: unknown };

    if (!upstream.ok) {
      const errorData = data as { code?: unknown; message?: unknown };
      return NextResponse.json(
        {
          code:
            typeof errorData.code === "string"
              ? errorData.code
              : "registration_failed",
          error:
            typeof errorData.message === "string"
              ? errorData.message
              : "Registration failed. Please try again.",
        },
        { status: upstream.status },
      );
    }

    const registration = data as RegistrationResponse;
    if (
      typeof registration.accessToken !== "string" ||
      typeof registration.refreshToken !== "string" ||
      typeof registration.expiresIn !== "number" ||
      !Number.isFinite(registration.expiresIn)
    ) {
      return NextResponse.json(
        { error: "The authentication service returned an invalid response." },
        { status: 502 },
      );
    }

    await revokeRegistrationSession(authUrl, registration.refreshToken);

    return NextResponse.json({ success: true });
  } catch (error) {
    console.error("Registration service request failed:", error);
    return NextResponse.json(
      { error: "The authentication service is unavailable." },
      { status: 502 },
    );
  }
}
