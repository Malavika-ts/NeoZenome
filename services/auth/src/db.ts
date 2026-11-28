import pg from "pg";
import { existsSync, readFileSync, readdirSync } from "fs";
import path from "path";
import { fileURLToPath } from "url";
import { config } from "./config.js";

const { Pool } = pg;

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
const pool = new Pool({
  connectionString: config.migrationDatabaseUrl,
});
    try {
      console.log("Initializing Postgres database schema...");
      await pool.query("SELECT pg_advisory_lock(hashtext('ai_rxos_auth_schema_init'))");
      const schema = loadMigrationSchema();
      await pool.query(schema);
      console.log("Database schema initialized successfully (RLS and Immutable Audit Log triggers configured).");
    } catch (err) {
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
  })();

  try {
    await databaseInitializationPromise;
  } catch (err) {
    databaseInitializationPromise = null;
    throw err;
  }
}
