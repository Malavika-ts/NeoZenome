-- Add Better Auth admin plugin fields to the user table.
ALTER TABLE "user"
ADD COLUMN IF NOT EXISTS banned BOOLEAN NOT NULL DEFAULT FALSE,
ADD COLUMN IF NOT EXISTS ban_reason TEXT,
ADD COLUMN IF NOT EXISTS ban_expires TIMESTAMPTZ;