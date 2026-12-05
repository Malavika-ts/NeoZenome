import type pg from "pg";

function isLocalHostname(hostname: string): boolean {
  const normalized = hostname.toLowerCase();
  return (
    normalized === "" ||
    normalized === "localhost" ||
    normalized === "127.0.0.1" ||
    normalized === "postgres"
  );
}

export function buildPgPoolConfig(
  connectionString: string,
  options: { max?: number } = {},
): pg.PoolConfig {
  let hostname = "";
  let sslmode = "";
  try {
    const parsed = new URL(connectionString);
    hostname = parsed.hostname;
    sslmode = (parsed.searchParams.get("sslmode") || "").toLowerCase();
  } catch {
    // Preserve raw connectionString behavior for non-standard test DSNs.
  }

  const isProd = process.env.NODE_ENV === "production";
  const requireSsl =
    sslmode === "require" ||
    sslmode === "verify-full" ||
    sslmode === "verify-ca" ||
    (isProd && !isLocalHostname(hostname) && sslmode !== "disable");

  return {
    connectionString,
    max: options.max ?? 5,
    idleTimeoutMillis: 30_000,
    connectionTimeoutMillis: 15_000,
    ...(requireSsl ? { ssl: { rejectUnauthorized: true } } : {}),
  };
}
