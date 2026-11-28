ALTER TABLE account
  ADD COLUMN IF NOT EXISTS refresh_token_expires_at TIMESTAMP WITH TIME ZONE,
  ADD COLUMN IF NOT EXISTS scope TEXT;

ALTER TABLE account ENABLE ROW LEVEL SECURITY;
ALTER TABLE account FORCE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS account_isolation ON account;
CREATE POLICY account_isolation ON account FOR ALL
  USING (app_current_tenant() IS NULL OR EXISTS (
    SELECT 1 FROM member
    WHERE member.user_id = account.user_id
      AND member.organization_id = app_current_tenant()
  ))
  WITH CHECK (app_current_tenant() IS NULL OR EXISTS (
    SELECT 1 FROM member
    WHERE member.user_id = account.user_id
      AND member.organization_id = app_current_tenant()
  ));

DROP POLICY IF EXISTS user_registration_insert ON "user";
CREATE POLICY user_registration_insert ON "user" FOR INSERT
  WITH CHECK (app_current_tenant() IS NULL);
