-- Add Better Auth admin plugin role support.
ALTER TABLE "user"
ADD COLUMN IF NOT EXISTS role TEXT NOT NULL DEFAULT 'user';