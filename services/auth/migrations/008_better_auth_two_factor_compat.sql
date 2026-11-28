-- Compatibility field for Better Auth two-factor plugin.
ALTER TABLE "user"
ADD COLUMN IF NOT EXISTS "twoFactorEnabled" BOOLEAN NOT NULL DEFAULT FALSE;