import { NextRequest, NextResponse } from "next/server";
import {
  ADMIN_COOKIE,
  hasAdminRole,
  verifyAdminJwt,
} from "./lib/admin-auth";

const PUBLIC_PATHS = new Set([
  "/login",
  "/api/health",
  "/api/auth/login",
  "/api/auth/logout",
]);

export async function middleware(request: NextRequest) {
  const pathname = request.nextUrl.pathname;
  if (PUBLIC_PATHS.has(pathname)) {
    return NextResponse.next();
  }

  const token = request.cookies.get(ADMIN_COOKIE)?.value;
  const claims = token ? await verifyAdminJwt(token) : null;

  if (!claims) {
    if (pathname.startsWith("/api/")) {
      return NextResponse.json(
        { detail: "Admin authentication required." },
        { status: 401, headers: { "Cache-Control": "no-store" } },
      );
    }
    return NextResponse.redirect(new URL("/login", request.url));
  }

  if (!hasAdminRole(claims)) {
    if (pathname.startsWith("/api/")) {
      return NextResponse.json(
        { detail: "Admin or owner role is required." },
        { status: 403, headers: { "Cache-Control": "no-store" } },
      );
    }
    return NextResponse.redirect(new URL("/login?error=forbidden", request.url));
  }

  return NextResponse.next();
}

export const config = {
  matcher: ["/((?!_next/|favicon.ico|icon.svg).*)"],
};
