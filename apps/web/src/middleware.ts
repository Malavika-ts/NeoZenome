import { NextRequest, NextResponse } from "next/server";

const ACCESS_COOKIE = "ai_rxos_access_token";
const REFRESH_COOKIE = "ai_rxos_refresh_token";

const PUBLIC_PATHS = new Set([
  "/",
  "/discover",
  "/evaluate",
  "/compare",
  "/opportunities",
  "/research",
  "/backtest",
  "/reports",
  "/patient-match",
  "/login",
  "/register",
]);

export function middleware(request: NextRequest) {
  const pathname = request.nextUrl.pathname;

  if (PUBLIC_PATHS.has(pathname)) {
    return NextResponse.next();
  }

  if (
    request.cookies.has(ACCESS_COOKIE) ||
    request.cookies.has(REFRESH_COOKIE)
  ) {
    return NextResponse.next();
  }

  return NextResponse.redirect(new URL("/login", request.url));
}

export const config = {
  matcher: ["/((?!api/|_next/|favicon.ico|icon.svg).*)"],
};
