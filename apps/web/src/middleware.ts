import { NextRequest, NextResponse } from "next/server";

const ACCESS_COOKIE = "ai_rxos_access_token";
const REFRESH_COOKIE = "ai_rxos_refresh_token";

export function middleware(request: NextRequest) {
  const pathname = request.nextUrl.pathname;

  if (pathname === "/login" || pathname === "/register") {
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
  matcher: ["/((?!api/|_next/|favicon.ico).*)"],
};
