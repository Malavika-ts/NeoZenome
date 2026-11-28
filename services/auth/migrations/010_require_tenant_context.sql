-- Harden tenant-sensitive reads and writes: a missing tenant context is not
-- equivalent to unrestricted system access.

DROP POLICY IF EXISTS organization_isolation ON organization;
CREATE POLICY organization_isolation ON organization FOR ALL
  USING (app_current_tenant() IS NOT NULL AND id = app_current_tenant())
  WITH CHECK (app_current_tenant() IS NOT NULL AND id = app_current_tenant());

DROP POLICY IF EXISTS member_isolation ON member;
CREATE POLICY member_isolation ON member FOR ALL
  USING (app_current_tenant() IS NOT NULL AND organization_id = app_current_tenant())
  WITH CHECK (app_current_tenant() IS NOT NULL AND organization_id = app_current_tenant());

DROP POLICY IF EXISTS invitation_isolation ON invitation;
CREATE POLICY invitation_isolation ON invitation FOR ALL
  USING (app_current_tenant() IS NOT NULL AND organization_id = app_current_tenant())
  WITH CHECK (app_current_tenant() IS NOT NULL AND organization_id = app_current_tenant());

DROP POLICY IF EXISTS workspace_isolation ON workspace;
CREATE POLICY workspace_isolation ON workspace FOR ALL
  USING (app_current_tenant() IS NOT NULL AND organization_id = app_current_tenant())
  WITH CHECK (app_current_tenant() IS NOT NULL AND organization_id = app_current_tenant());

DROP POLICY IF EXISTS project_isolation ON project;
CREATE POLICY project_isolation ON project FOR ALL
  USING (
    app_current_tenant() IS NOT NULL
    AND EXISTS (
      SELECT 1 FROM workspace
      WHERE workspace.id = project.workspace_id
        AND workspace.organization_id = app_current_tenant()
    )
  )
  WITH CHECK (
    app_current_tenant() IS NOT NULL
    AND EXISTS (
      SELECT 1 FROM workspace
      WHERE workspace.id = project.workspace_id
        AND workspace.organization_id = app_current_tenant()
    )
  );

DROP POLICY IF EXISTS session_isolation ON session;
CREATE POLICY session_isolation ON session FOR ALL
  USING (
    app_current_tenant() IS NOT NULL
    AND EXISTS (
      SELECT 1 FROM member
      WHERE member.user_id = session.user_id
        AND member.organization_id = app_current_tenant()
    )
  )
  WITH CHECK (
    app_current_tenant() IS NOT NULL
    AND EXISTS (
      SELECT 1 FROM member
      WHERE member.user_id = session.user_id
        AND member.organization_id = app_current_tenant()
    )
  );

DROP POLICY IF EXISTS user_isolation ON "user";
CREATE POLICY user_isolation ON "user" FOR SELECT
  USING (
    app_current_tenant() IS NOT NULL
    AND EXISTS (
      SELECT 1 FROM member
      WHERE member.user_id = "user".id
        AND member.organization_id = app_current_tenant()
    )
  );

DROP POLICY IF EXISTS account_isolation ON account;
CREATE POLICY account_isolation ON account FOR ALL
  USING (
    app_current_tenant() IS NOT NULL
    AND EXISTS (
      SELECT 1 FROM member
      WHERE member.user_id = account.user_id
        AND member.organization_id = app_current_tenant()
    )
  )
  WITH CHECK (
    app_current_tenant() IS NOT NULL
    AND EXISTS (
      SELECT 1 FROM member
      WHERE member.user_id = account.user_id
        AND member.organization_id = app_current_tenant()
    )
  );

DROP POLICY IF EXISTS passkey_device_isolation ON passkey_device;
CREATE POLICY passkey_device_isolation ON passkey_device FOR ALL
  USING (
    app_current_tenant() IS NOT NULL
    AND EXISTS (
      SELECT 1 FROM account a
      JOIN member m ON m.user_id = a.user_id
      WHERE a.id = passkey_device.account_id
        AND m.organization_id = app_current_tenant()
    )
  )
  WITH CHECK (
    app_current_tenant() IS NOT NULL
    AND EXISTS (
      SELECT 1 FROM account a
      JOIN member m ON m.user_id = a.user_id
      WHERE a.id = passkey_device.account_id
        AND m.organization_id = app_current_tenant()
    )
  );

DROP POLICY IF EXISTS audit_log_isolation ON audit_log;
CREATE POLICY audit_log_isolation ON audit_log FOR ALL
  USING (app_current_tenant() IS NOT NULL AND organization_id = app_current_tenant())
  WITH CHECK (app_current_tenant() IS NOT NULL AND organization_id = app_current_tenant());

DROP POLICY IF EXISTS api_key_isolation ON api_key;
CREATE POLICY api_key_isolation ON api_key FOR ALL
  USING (app_current_tenant() IS NOT NULL AND organization_id = app_current_tenant())
  WITH CHECK (app_current_tenant() IS NOT NULL AND organization_id = app_current_tenant());

-- Registration creates the initial user and tenant in a deliberately
-- tenant-less bootstrap transaction. These INSERT-only policies do not grant
-- registration-role access to reads or updates.
DROP POLICY IF EXISTS organization_registration_insert ON organization;
CREATE POLICY organization_registration_insert ON organization FOR INSERT
  WITH CHECK (app_current_tenant() IS NULL);

DROP POLICY IF EXISTS member_registration_insert ON member;
CREATE POLICY member_registration_insert ON member FOR INSERT
  WITH CHECK (app_current_tenant() IS NULL);

DROP POLICY IF EXISTS account_registration_insert ON account;
CREATE POLICY account_registration_insert ON account FOR INSERT
  WITH CHECK (app_current_tenant() IS NULL);

DROP POLICY IF EXISTS session_registration_insert ON session;
CREATE POLICY session_registration_insert ON session FOR INSERT
  WITH CHECK (app_current_tenant() IS NULL);

DROP POLICY IF EXISTS audit_log_registration_insert ON audit_log;
CREATE POLICY audit_log_registration_insert ON audit_log FOR INSERT
  WITH CHECK (app_current_tenant() IS NULL);

-- BetterAuth/Kysely opens pooled connections outside the HTTP tenant store.
-- Limit this bootstrap grant to the application role and INSERT operations;
-- all reads and later mutations remain tenant-restricted.
DROP POLICY IF EXISTS user_registration_insert ON "user";
CREATE POLICY user_registration_insert ON "user" FOR INSERT TO ai_rxos_app
  WITH CHECK (true);
