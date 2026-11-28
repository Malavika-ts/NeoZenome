-- Narrow authentication bootstrap policies.
-- Registration/login may use auth_lookup GUC values, but never gain tenant-wide
-- read or mutation access.

DROP POLICY IF EXISTS user_isolation ON "user";
CREATE POLICY user_isolation ON "user" FOR SELECT
  USING (
    (
      app_current_tenant() IS NOT NULL
      AND EXISTS (
        SELECT 1 FROM member
        WHERE member.user_id = "user".id
          AND member.organization_id = app_current_tenant()
      )
    )
    OR
    (
      app_current_tenant() IS NULL
      AND NULLIF(current_setting('app.auth_lookup_email', true), '') IS NOT NULL
      AND "user".email = current_setting('app.auth_lookup_email', true)
    )
  );

DROP POLICY IF EXISTS account_isolation ON account;
CREATE POLICY account_isolation ON account FOR ALL
  USING (
    (
      app_current_tenant() IS NOT NULL
      AND EXISTS (
        SELECT 1 FROM member
        WHERE member.user_id = account.user_id
          AND member.organization_id = app_current_tenant()
      )
    )
    OR
    (
      app_current_tenant() IS NULL
      AND NULLIF(current_setting('app.auth_lookup_email', true), '') IS NOT NULL
      AND EXISTS (
        SELECT 1 FROM "user"
        WHERE "user".id = account.user_id
          AND "user".email = current_setting('app.auth_lookup_email', true)
      )
    )
  )
  WITH CHECK (
    (
      app_current_tenant() IS NOT NULL
      AND EXISTS (
        SELECT 1 FROM member
        WHERE member.user_id = account.user_id
          AND member.organization_id = app_current_tenant()
      )
    )
    OR
    (
      app_current_tenant() IS NULL
      AND NULLIF(current_setting('app.auth_lookup_email', true), '') IS NOT NULL
      AND EXISTS (
        SELECT 1 FROM "user"
        WHERE "user".id = account.user_id
          AND "user".email = current_setting('app.auth_lookup_email', true)
      )
    )
  );

DROP POLICY IF EXISTS member_isolation ON member;
CREATE POLICY member_isolation ON member FOR ALL
  USING (
    (app_current_tenant() IS NOT NULL AND organization_id = app_current_tenant())
    OR
    (
      app_current_tenant() IS NULL
      AND NULLIF(current_setting('app.auth_lookup_user_id', true), '') IS NOT NULL
      AND member.user_id::text = current_setting('app.auth_lookup_user_id', true)
    )
  )
  WITH CHECK (
    (app_current_tenant() IS NOT NULL AND organization_id = app_current_tenant())
    OR
    (
      app_current_tenant() IS NULL
      AND NULLIF(current_setting('app.auth_lookup_user_id', true), '') IS NOT NULL
      AND member.user_id::text = current_setting('app.auth_lookup_user_id', true)
    )
  );

DROP POLICY IF EXISTS session_isolation ON session;
CREATE POLICY session_isolation ON session FOR ALL
  USING (
    (
      app_current_tenant() IS NOT NULL
      AND EXISTS (
        SELECT 1 FROM member
        WHERE member.user_id = session.user_id
          AND member.organization_id = app_current_tenant()
      )
    )
    OR
    (
      app_current_tenant() IS NULL
      AND NULLIF(current_setting('app.auth_lookup_email', true), '') IS NOT NULL
      AND EXISTS (
        SELECT 1 FROM "user"
        WHERE "user".id = session.user_id
          AND "user".email = current_setting('app.auth_lookup_email', true)
      )
    )
  )
  WITH CHECK (
    (
      app_current_tenant() IS NOT NULL
      AND EXISTS (
        SELECT 1 FROM member
        WHERE member.user_id = session.user_id
          AND member.organization_id = app_current_tenant()
      )
    )
    OR
    (
      app_current_tenant() IS NULL
      AND NULLIF(current_setting('app.auth_lookup_email', true), '') IS NOT NULL
      AND EXISTS (
        SELECT 1 FROM "user"
        WHERE "user".id = session.user_id
          AND "user".email = current_setting('app.auth_lookup_email', true)
      )
    )
  );

DROP POLICY IF EXISTS user_auth_registration_delete ON "user";
CREATE POLICY user_auth_registration_delete ON "user" FOR DELETE
  USING (
    app_current_tenant() IS NULL
    AND NULLIF(current_setting('app.auth_lookup_email', true), '') IS NOT NULL
    AND "user".email = current_setting('app.auth_lookup_email', true)
  );

DROP POLICY IF EXISTS audit_log_isolation ON audit_log;
CREATE POLICY audit_log_isolation ON audit_log FOR ALL
  USING (
    app_current_tenant() IS NOT NULL
    AND organization_id = app_current_tenant()
  )
  WITH CHECK (
    app_current_tenant() IS NOT NULL
    AND organization_id = app_current_tenant()
  );

DROP POLICY IF EXISTS audit_log_auth_lookup_insert ON audit_log;
CREATE POLICY audit_log_auth_lookup_insert ON audit_log FOR INSERT
  WITH CHECK (
    app_current_tenant() IS NULL
    AND NULLIF(current_setting('app.auth_lookup_email', true), '') IS NOT NULL
  );

DROP POLICY IF EXISTS user_registration_insert ON "user";
CREATE POLICY user_registration_insert ON "user" FOR INSERT TO ai_rxos_app
  WITH CHECK (
    app_current_tenant() IS NULL
  );
