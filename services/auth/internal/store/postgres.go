package store

import (
	"context"
	"time"

	"github.com/jackc/pgx/v5/pgxpool"
)

// FORCE is required because the connecting role owns the table, and table
// owners bypass RLS unless forced. Missing tenant context must deny access.
const schema = `
CREATE TABLE IF NOT EXISTS users (
	id UUID PRIMARY KEY,
	email TEXT UNIQUE NOT NULL,
	password_hash TEXT NOT NULL,
	display_name TEXT NOT NULL,
	organization_id UUID NOT NULL,
	roles TEXT[] NOT NULL DEFAULT '{}',
	created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Wrapped in a DO block with an exception handler because multiple
-- services race to create this same function on first boot; concurrent
-- "CREATE OR REPLACE FUNCTION" calls can still hit a unique_violation on
-- pg_proc even though OR REPLACE is used (a well-known Postgres race).
DO $migrate$
BEGIN
	CREATE OR REPLACE FUNCTION app_current_store_tenant() RETURNS uuid AS $func$
		SELECT NULLIF(current_setting('app.tenant_id', true), '')::uuid
	$func$ LANGUAGE sql STABLE;
EXCEPTION WHEN duplicate_function OR unique_violation THEN
	NULL;
END
$migrate$;

ALTER TABLE users ENABLE ROW LEVEL SECURITY;
ALTER TABLE users FORCE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS users_tenant_isolation ON users;
CREATE POLICY users_tenant_isolation ON users
	USING (app_current_store_tenant() IS NOT NULL AND organization_id = app_current_store_tenant())
	WITH CHECK (app_current_store_tenant() IS NOT NULL AND organization_id = app_current_store_tenant());
`

type Postgres struct {
	Pool *pgxpool.Pool
}

func NewPostgres(ctx context.Context, url string) (*Postgres, error) {
	ctx, cancel := context.WithTimeout(ctx, 10*time.Second)
	defer cancel()

	pool, err := pgxpool.New(ctx, url)
	if err != nil {
		return nil, err
	}
	if err := pool.Ping(ctx); err != nil {
		return nil, err
	}
	if _, err := pool.Exec(ctx, schema); err != nil {
		return nil, err
	}
	return &Postgres{Pool: pool}, nil
}

func (p *Postgres) Close() {
	p.Pool.Close()
}
