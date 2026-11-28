import "dotenv/config";
import { initDatabase } from "./db.js";

async function main() {
  try {
    console.log("Starting Auth service database migrations...");
    await initDatabase();
    console.log("Auth service database migrations finished successfully.");
    process.exit(0);
  } catch (err) {
    console.error("Auth service database migration failed:", err);
    process.exit(1);
  }
}

main();
