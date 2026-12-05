import { NextResponse } from "next/server";
import { ADMIN_COOKIE, isSecureRequest } from "@/lib/admin-auth";

export function POST(request: Request) {
  const acceptsJson = request.headers.get("accept")?.includes("application/json");
  const response = acceptsJson
    ? NextResponse.json(
        { ok: true },
        { status: 200, headers: { "Cache-Control": "no-store" } },
      )
    : new NextResponse(null, {
        status: 303,
        headers: {
          Location: "/login",
          "Cache-Control": "no-store",
        },
      });
  response.cookies.set(ADMIN_COOKIE, "", {
    httpOnly: true,
    sameSite: "lax",
    secure: isSecureRequest(request),
    path: "/",
    maxAge: 0,
  });
  return response;
}
