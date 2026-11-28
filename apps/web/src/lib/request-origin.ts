function firstHeaderValue(request: Request, name: string): string | undefined {
  return request.headers.get(name)?.split(",")[0]?.trim() || undefined;
}

export function isSameOriginRequest(request: Request): boolean {
  const originHeader = request.headers.get("origin");
  if (!originHeader) return false;

  try {
    const origin = new URL(originHeader);
    if (
      !["http:", "https:"].includes(origin.protocol) ||
      origin.username ||
      origin.password ||
      origin.pathname !== "/" ||
      origin.search ||
      origin.hash
    ) {
      return false;
    }

    const requestUrl = new URL(request.url);
    const hosts = [
      firstHeaderValue(request, "host"),
      firstHeaderValue(request, "x-forwarded-host"),
    ].filter((host): host is string => Boolean(host));
    const protocols = [
      requestUrl.protocol,
      firstHeaderValue(request, "x-forwarded-proto"),
    ]
      .filter((protocol): protocol is string => Boolean(protocol))
      .map((protocol) => `${protocol.replace(/:$/, "").toLowerCase()}:`)
      .filter((protocol) => protocol === "http:" || protocol === "https:");
    const expectedOrigins = new Set([requestUrl.origin]);

    for (const host of hosts) {
      for (const protocol of protocols) {
        try {
          expectedOrigins.add(new URL(`${protocol}//${host}`).origin);
        } catch {
          return false;
        }
      }
    }

    return expectedOrigins.has(origin.origin);
  } catch {
    return false;
  }
}
