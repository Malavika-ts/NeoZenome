export const ADMIN_COOKIE = "ai_rxos_admin_token";
const ALLOWED_ADMIN_ROLES = new Set(["admin", "owner", "platform_admin"]);

export interface AdminTokenClaims {
  sub: string;
  email: string | null;
  roles: string[];
  organizationId: string | null;
  exp: number | null;
}

function base64UrlToBytes(input: string): Uint8Array {
  const padded = input.replace(/-/g, "+").replace(/_/g, "/") +
    "=".repeat((4 - (input.length % 4)) % 4);
  const binary = atob(padded);
  const bytes = new Uint8Array(binary.length);
  for (let i = 0; i < binary.length; i += 1) {
    bytes[i] = binary.charCodeAt(i);
  }
  return bytes;
}

function parseRoles(raw: unknown): string[] {
  if (typeof raw === "string") {
    return raw.split(",").map((r) => r.trim().toLowerCase()).filter(Boolean);
  }
  if (Array.isArray(raw)) {
    return raw
      .filter((r): r is string => typeof r === "string")
      .map((r) => r.trim().toLowerCase())
      .filter(Boolean);
  }
  return [];
}

export function hasAdminRole(claims: AdminTokenClaims): boolean {
  return claims.roles.some((role) => ALLOWED_ADMIN_ROLES.has(role));
}

export async function verifyAdminJwt(
  token: string,
  secret: string | undefined = process.env.JWT_SECRET,
): Promise<AdminTokenClaims | null> {
  if (!token || !secret || secret.length < 16) {
    return null;
  }

  const parts = token.split(".");
  if (parts.length !== 3) return null;
  const [headerB64, payloadB64, sigB64] = parts;
  if (!headerB64 || !payloadB64 || !sigB64) return null;

  try {
    const header = JSON.parse(
      new TextDecoder().decode(base64UrlToBytes(headerB64)),
    ) as Record<string, unknown>;
    if (header.alg !== "HS256") return null;

    const encoder = new TextEncoder();
    const key = await crypto.subtle.importKey(
      "raw",
      encoder.encode(secret),
      { name: "HMAC", hash: "SHA-256" },
      false,
      ["verify"],
    );
    const sigBytes = base64UrlToBytes(sigB64);
    const sigBuffer = sigBytes.buffer.slice(
      sigBytes.byteOffset,
      sigBytes.byteOffset + sigBytes.byteLength,
    ) as ArrayBuffer;
    const verified = await crypto.subtle.verify(
      "HMAC",
      key,
      sigBuffer,
      encoder.encode(`${headerB64}.${payloadB64}`),
    );
    if (!verified) return null;

    const payload = JSON.parse(
      new TextDecoder().decode(base64UrlToBytes(payloadB64)),
    ) as Record<string, unknown>;

    const exp = typeof payload.exp === "number" ? payload.exp : null;
    if (exp !== null && exp * 1000 <= Date.now()) {
      return null;
    }

    const sub =
      typeof payload.sub === "string"
        ? payload.sub
        : typeof payload.userId === "string"
          ? payload.userId
          : "";
    if (!sub) return null;

    return {
      sub,
      email: typeof payload.email === "string" ? payload.email : null,
      roles: parseRoles(payload.roles),
      organizationId:
        typeof payload.organizationId === "string"
          ? payload.organizationId
          : typeof payload.organization_id === "string"
            ? payload.organization_id
            : null,
      exp,
    };
  } catch {
    return null;
  }
}

export function getAdminAuthServiceUrl(): string | null {
  const configured = process.env.AUTH_SERVICE_URL?.trim();
  if (configured) return configured.replace(/\/$/, "");
  if (process.env.NODE_ENV === "production") return null;
  return "http://localhost:8081";
}
