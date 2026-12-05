import pg from "pg";
import { existsSync, readFileSync, readdirSync } from "fs";
import path from "path";
import { fileURLToPath } from "url";
import { config } from "./config.js";
import { buildPgPoolConfig } from "./pgPool.js";

const { Pool } = pg;

function isTransientDbStartupError(err: unknown): boolean {
  if (typeof err !== "object" || err === null) return false;
  const code = (err as { code?: unknown }).code;
  return (
    code === "57P03" ||
    code === "ECONNRESET" ||
    code === "ECONNREFUSED" ||
    code === "ETIMEDOUT"
  );
}

export function getMigrationsDir(): string {
  if (process.env.AUTH_MIGRATIONS_DIR && existsSync(process.env.AUTH_MIGRATIONS_DIR)) {
    return process.env.AUTH_MIGRATIONS_DIR;
  }
  const __filename = fileURLToPath(import.meta.url);
  const __dirname = path.dirname(__filename);
  const relativeToModule = path.resolve(__dirname, "../migrations");
  if (existsSync(relativeToModule)) {
    return relativeToModule;
  }
  const relativeToCwd = path.resolve(process.cwd(), "services/auth/migrations");
  if (existsSync(relativeToCwd)) {
    return relativeToCwd;
  }
  return relativeToModule;
}

export function loadMigrationSchema(): string {
  const dir = getMigrationsDir();
  const migrationFiles = readdirSync(dir)
    .filter((file) => file.endsWith(".sql"))
    .sort();
  return migrationFiles
    .map((file) => readFileSync(path.join(dir, file), "utf8"))
    .join("\n\n");
}

let databaseInitializationPromise: Promise<void> | null = null;

export async function initDatabase() {
  if (databaseInitializationPromise) {
    await databaseInitializationPromise;
    return;
  }

  databaseInitializationPromise = (async () => {
    const schema = loadMigrationSchema();
    const maxAttempts = 3;
    for (let attempt = 1; attempt <= maxAttempts; attempt += 1) {
      const pool = new Pool(buildPgPoolConfig(config.migrationDatabaseUrl, { max: 2 }));
      try {
        console.log("Initializing Postgres database schema...");
        await pool.query("SELECT pg_advisory_lock(hashtext('ai_rxos_auth_schema_init'))");
        await pool.query(schema);
        console.log("Database schema initialized successfully (RLS and Immutable Audit Log triggers configured).");
        return;
      } catch (err) {
        if (attempt < maxAttempts && isTransientDbStartupError(err)) {
          console.warn(
            `Postgres not ready during auth schema init (attempt ${attempt}/${maxAttempts}); retrying...`,
          );
          await new Promise((resolve) => setTimeout(resolve, 1500 * attempt));
          continue;
        }
        console.error("Database initialization failed:", err);
        throw err;
      } finally {
        try {
          await pool.query("SELECT pg_advisory_unlock(hashtext('ai_rxos_auth_schema_init'))");
        } catch {
          // Ignore unlock failures; the session will release the lock on disconnect.
        }
        await pool.end();
      }
    }
  })();

  try {
    await databaseInitializationPromise;
  } catch (err) {
    databaseInitializationPromise = null;
    throw err;
  }
}
