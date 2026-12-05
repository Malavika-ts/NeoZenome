import { NextResponse } from "next/server";
import {
  ACCESS_COOKIE,
  REFRESH_COOKIE,
  applyAuthSessionCookies,
  clearAuthSessionCookies,
  readAuthCookie,
  refreshAuthSession,
  type RefreshedSession,
} from "./auth-session";

const HOP_BY_HOP_HEADERS = new Set([
  "connection",
  "keep-alive",
  "proxy-authenticate",
  "proxy-authorization",
  "te",
  "trailer",
  "transfer-encoding",
  "upgrade",
]);

const AUTH_UNAVAILABLE_MESSAGE =
  "Authentication service is temporarily unavailable. Please try again.";

function unauthorizedResponse(clearCookies: boolean) {
  const response = NextResponse.json(
    { detail: "Authentication required. Please sign in again." },
    { status: 401, headers: { "Cache-Control": "no-store" } },
  );
  if (clearCookies) clearAuthSessionCookies(response);
  return response;
}

function authUnavailableResponse() {
  return NextResponse.json(
    { detail: AUTH_UNAVAILABLE_MESSAGE },
    { status: 502, headers: { "Cache-Control": "no-store" } },
  );
}

async function relayUpstream(
  upstream: Response,
  refreshedSession: RefreshedSession | null,
) {
  const responseHeaders = new Headers();

  for (const [name, value] of upstream.headers.entries()) {
    if (!HOP_BY_HOP_HEADERS.has(name.toLowerCase())) {
      responseHeaders.set(name, value);
    }
  }

  responseHeaders.set("Cache-Control", "no-store");
  const responseBody =
    upstream.status === 204 || upstream.status === 304
      ? null
      : await upstream.arrayBuffer();

  const response = new NextResponse(responseBody, {
    status: upstream.status,
    headers: responseHeaders,
  });

  if (refreshedSession) applyAuthSessionCookies(response, refreshedSession);
  return response;
}

export async function proxyAiServicesRequest(
  request: Request,
  backendPath: string,
  method: "GET" | "POST" | "PUT" | "PATCH" | "DELETE",
): Promise<Response> {
  const configuredBackendUrl = process.env.AI_SERVICES_URL;
  if (
    !configuredBackendUrl &&
    process.env.NODE_ENV === "production"
  ) {
    return NextResponse.json(
      { detail: "AI_SERVICES_URL is not configured." },
      { status: 503 },
    );
  }
  const backendUrl = configuredBackendUrl ?? "http://localhost:8090";
  const refreshToken = readAuthCookie(request, REFRESH_COOKIE);
  let accessToken = readAuthCookie(request, ACCESS_COOKIE);
  let refreshedSession: RefreshedSession | null = null;

  try {
    if (!accessToken && refreshToken) {
      const refreshResult = await refreshAuthSession(refreshToken);
      if (refreshResult.kind === "invalid") {
        return unauthorizedResponse(true);
      }
      if (refreshResult.kind === "unavailable") {
        return authUnavailableResponse();
      }
      refreshedSession = refreshResult.session;
      accessToken = refreshedSession.accessToken;
    }

    if (!accessToken) {
      return unauthorizedResponse(Boolean(refreshToken));
    }

    const hasBody = method === "POST" || method === "PUT" || method === "PATCH";
    const body = hasBody ? await request.text() : undefined;
    const search = backendPath.includes("?") ? "" : new URL(request.url).search;
    const targetUrl =
      `${backendUrl.replace(/\/$/, "")}${backendPath}${search}`;

    const sendRequest = (token: string) => {
      const signal =
        typeof AbortSignal !== "undefined" && "timeout" in AbortSignal
          ? AbortSignal.timeout(55_000)
          : undefined;
      return fetch(targetUrl, {
        method,
        headers: {
          Accept: "application/json",
          Authorization: `Bearer ${token}`,
          ...(hasBody && request.headers.get("content-type")
            ? { "Content-Type": request.headers.get("content-type")! }
            : {}),
        },
        body,
        cache: "no-store",
        ...(signal ? { signal } : {}),
      });
    };

    let upstream = await sendRequest(accessToken);

    if (upstream.status === 401 && refreshToken && !refreshedSession) {
      const refreshResult = await refreshAuthSession(refreshToken);
      if (refreshResult.kind === "invalid") {
        return unauthorizedResponse(true);
      }
      if (refreshResult.kind === "unavailable") {
        return authUnavailableResponse();
      }
      refreshedSession = refreshResult.session;
      accessToken = refreshedSession.accessToken;
      upstream = await sendRequest(accessToken);
    }

    const response = await relayUpstream(upstream, refreshedSession);
    if (upstream.status === 401 && !refreshToken) {
      clearAuthSessionCookies(response);
    }
    return response;
  } catch (error) {
    console.error("AI services proxy request failed", error);

    return NextResponse.json(
      { detail: "AI services are unavailable. Please try again later." },
      { status: 502 },
    );
  }
}

