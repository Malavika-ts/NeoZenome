CREATE TABLE IF NOT EXISTS canonical.asset_watchlist (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    organization_id UUID NOT NULL,
    user_id UUID NOT NULL,
    asset_id TEXT NOT NULL CHECK (length(trim(asset_id)) BETWEEN 1 AND 128),
    asset_name TEXT NOT NULL CHECK (length(trim(asset_name)) > 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT transaction_timestamp(),
    UNIQUE (organization_id, user_id, asset_id),
    UNIQUE (id, organization_id)
);

CREATE INDEX IF NOT EXISTS asset_watchlist_user_idx
    ON canonical.asset_watchlist (organization_id, user_id, created_at DESC);
CREATE INDEX IF NOT EXISTS asset_watchlist_asset_idx
    ON canonical.asset_watchlist (organization_id, asset_id);

CREATE TABLE IF NOT EXISTS canonical.opportunities (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    organization_id UUID NOT NULL,
    user_id UUID NOT NULL,
    asset_id TEXT NOT NULL CHECK (length(trim(asset_id)) BETWEEN 1 AND 128),
    asset_name TEXT NOT NULL CHECK (length(trim(asset_name)) > 0),
    stage TEXT,
    target TEXT,
    primary_indication TEXT,
    status TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'evaluating', 'approved', 'archived', 'rejected')),
    priority TEXT NOT NULL DEFAULT 'medium' CHECK (priority IN ('low', 'medium', 'high', 'critical')),
    notes TEXT,
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT transaction_timestamp(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT transaction_timestamp(),
    UNIQUE (organization_id, asset_id),
    UNIQUE (id, organization_id)
);

CREATE INDEX IF NOT EXISTS opportunities_tenant_idx
    ON canonical.opportunities (organization_id, created_at DESC, id DESC);
CREATE INDEX IF NOT EXISTS opportunities_asset_idx
    ON canonical.opportunities (organization_id, asset_id);

DO $$
DECLARE
    table_name TEXT;
BEGIN
    FOREACH table_name IN ARRAY ARRAY[
        'asset_watchlist', 'opportunities'
    ] LOOP
        EXECUTE format('ALTER TABLE canonical.%I ENABLE ROW LEVEL SECURITY', table_name);
        EXECUTE format('ALTER TABLE canonical.%I FORCE ROW LEVEL SECURITY', table_name);
        EXECUTE format('DROP POLICY IF EXISTS %I ON canonical.%I', table_name || '_scope', table_name);
        EXECUTE format(
            'CREATE POLICY %I ON canonical.%I FOR ALL USING '
            || '(organization_id = canonical.current_organization_id()) '
            || 'WITH CHECK (organization_id = canonical.current_organization_id())',
            table_name || '_scope', table_name
        );
    END LOOP;
END $$;
