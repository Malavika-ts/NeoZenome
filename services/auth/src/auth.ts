import { betterAuth } from "better-auth";
import { admin, organization, twoFactor } from "better-auth/plugins";
import { passkey } from "@better-auth/passkey";
import { apiKey } from "@better-auth/api-key";
import { sso } from "@better-auth/sso";
import { scim } from "@better-auth/scim";
import pg from "pg";
import { config } from "./config.js";
import {
  getAuthLookupEmail,
  getAuthLookupUserId,
  getCurrentTenantOrganizationId,
} from "./tenantContext.js";
import type { QueryConfig, QueryResult, QueryResultRow } from "pg";
import { buildPgPoolConfig } from "./pgPool.js";

export const dbPool = new pg.Pool(buildPgPoolConfig(config.databaseUrl));

const originalDbPoolConnect = dbPool.connect.bind(dbPool) as () => Promise<pg.PoolClient>;

;(dbPool as any).connect = async function connect(): Promise<pg.PoolClient> {
  const client = await originalDbPoolConnect();
  const organizationId = getCurrentTenantOrganizationId();
  const authLookupEmail = getAuthLookupEmail();
  const authLookupUserId = getAuthLookupUserId();

  try {
    await client.query("SELECT set_config('audit.log_hmac_secret', $1, false)", [config.auditLogHmacSecret]);
    await client.query("SELECT set_config('app.organization_id', $1, false)", [organizationId ?? ""]);
    await client.query("SELECT set_config('app.auth_lookup_email', $1, false)", [authLookupEmail ?? ""]);
    await client.query("SELECT set_config('app.auth_lookup_user_id', $1, false)", [authLookupUserId ?? ""]);
  } catch (err) {
    client.release(true);
    throw err;
  }

  const originalRelease = client.release.bind(client);
  let resetDone = false;

  client.release = async function () {
    if (!resetDone) {
      try {
        await client.query("SELECT set_config('app.organization_id', '', false)");
        await client.query("SELECT set_config('app.auth_lookup_email', '', false)");
        await client.query("SELECT set_config('app.auth_lookup_user_id', '', false)");
        await client.query("RESET audit.log_hmac_secret");
      } catch {
        originalRelease(true);
        throw new Error("Failed to reset database security context before releasing a connection");
      }
      resetDone = true;
    }
    originalRelease();
  };
  return client;
};

;(dbPool as any).query = async function query<T extends QueryResultRow = any>(
  text: string | QueryConfig,
  params?: unknown[]
): Promise<QueryResult<T>> {
  const organizationId = getCurrentTenantOrganizationId();
  const authLookupEmail = getAuthLookupEmail();
  const authLookupUserId = getAuthLookupUserId();

  const client = await originalDbPoolConnect();
  try {
    await client.query("SELECT set_config('audit.log_hmac_secret', $1, false)", [config.auditLogHmacSecret]);
    await client.query("SELECT set_config('app.organization_id', $1, false)", [organizationId ?? ""]);
    await client.query("SELECT set_config('app.auth_lookup_email', $1, false)", [authLookupEmail ?? ""]);
    await client.query("SELECT set_config('app.auth_lookup_user_id', $1, false)", [authLookupUserId ?? ""]);

    if (params === undefined) {
      return client.query<T>(text as QueryConfig);
    }
    return client.query<T>(text as string, params);
  } finally {
    try {
      await client.query("SELECT set_config('app.organization_id', '', false)");
      await client.query("SELECT set_config('app.auth_lookup_email', '', false)");
      await client.query("SELECT set_config('app.auth_lookup_user_id', '', false)");
      await client.query("RESET audit.log_hmac_secret");
    } catch {
      client.release(true);
      throw new Error("Failed to reset database security context before releasing a connection");
    }
    client.release();
  }
};

export const auth = betterAuth({
  database: dbPool,
  secret: config.betterAuthSecret,
  baseURL: config.betterAuthUrl,

  // Map Better Auth fields to the existing PostgreSQL snake_case columns.
 user: {
  fields: {
    emailVerified: "email_verified",
    createdAt: "created_at",
    updatedAt: "updated_at",
    banned: "banned",
    banReason: "ban_reason",
    banExpires: "ban_expires",
  },
},

  session: {
    fields: {
      userId: "user_id",
      expiresAt: "expires_at",
      ipAddress: "ip_address",
      userAgent: "user_agent",
      createdAt: "created_at",
      updatedAt: "updated_at",
    },
  },

  account: {
    fields: {
      accountId: "account_id",
      providerId: "provider_id",
      userId: "user_id",
      accessToken: "access_token",
      refreshToken: "refresh_token",
      idToken: "id_token",
      accessTokenExpiresAt: "expires_at",
      refreshTokenExpiresAt: "refresh_token_expires_at",
      scope: "scope",
      password: "password",
      createdAt: "created_at",
      updatedAt: "updated_at",
    },
  },

  verification: {
    fields: {
      expiresAt: "expires_at",
      createdAt: "created_at",
      updatedAt: "updated_at",
    },
  },

  emailAndPassword: {
    enabled: true,
  },

  // BetterAuth v1.6.23: generateId moved into advanced.database.generateId
  // Using "uuid" shorthand: instructs BetterAuth to generate UUIDs per-row
  // (uses gen_random_uuid() for PostgreSQL).
  // Remove this block if you want BetterAuth's default random ID generation.
  advanced: {
    database: {
      generateId: "uuid",
    },
  },

  socialProviders: {
    ...(config.googleClientId && config.googleClientSecret
      ? {
          google: {
            clientId: config.googleClientId,
            clientSecret: config.googleClientSecret,
          },
        }
      : {}),
    ...(config.githubClientId && config.githubClientSecret
      ? {
          github: {
            clientId: config.githubClientId,
            clientSecret: config.githubClientSecret,
          },
        }
      : {}),
  },

  plugins: [
    admin(),
    // Organization plugin: allowUserToCreateOrganization is the correct v1.6.23 name.
    // (The old name was allowMemberToCreateOrganization - renamed in this version.)
    organization({
      allowUserToCreateOrganization: true,
    }),
    twoFactor(),
    passkey(),
    // API Key plugin: references is a property of ApiKeyConfigurationOptions.
    // "organization" means keys are owned by an organization, not a user.
    apiKey({
      references: "organization",
    }),
    sso(),
    scim(),
  ],
});

export type Auth = typeof auth;

