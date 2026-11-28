-- Add Better Auth two-factor status to the user table.
ALTER TABLE "user"
ADD COLUMN IF NOT EXISTS two_factor_enabled BOOLEAN NOT NULL DEFAULT FALSE;