# AI-RxOS / NeoZenome Deployment & Hosting Readiness Guide

This document describes the verified build, configuration, database migration, security, observability, and deployment procedures for **AI-RxOS / NeoZenome**.

---

## 1. Service & Port Inventory

| Component | Port | Health Endpoint | Readiness Endpoint | Notes |
| --- | --- | --- | --- | --- |
| `web` (Next.js) | `3000` | `/api/health` | `/api/health` | Public web UI (`NEXT_STANDALONE=true` in Linux Docker) |
| `admin` (Next.js) | `3001` | `/api/health` | `/api/health` | Keep private / VPN-gated in production |
| `api-gateway` (Go) | `8080` | `/healthz` | `/readyz` | Public API ingress; enforces JWT validation and CORS |
| `auth` (Node/TS) | `8081` | `/healthz` | `/healthz` | BetterAuth + PostgreSQL RLS + audit log |
| `literature` (FastAPI) | `8082` | `/healthz`, `/health` | `/ready` | PubMed, ClinicalTrials.gov, FDA, Patent ingestion |
| `kg` (FastAPI) | `8083` | `/healthz`, `/health`, `/api/v1/graph/health` | `/api/v1/graph/health` | Neo4j + canonical PostgreSQL projection |
| `search` (Go) | `8084` | `/healthz` | `/healthz` | OpenSearch + `llm-wiki` retrieval |
| `agents` (FastAPI) | `8085` | `/healthz` | `/readyz` | Agent orchestration API |
| `agents-worker` (Python) | — | — | — | Background worker (`python -m app.jobs.worker`) |
| `workflows` (FastAPI) | `8086` | `/healthz` | `/healthz` | Workflow engine |
| `reports` (FastAPI) | `8087` | `/healthz` | `/healthz` | Report generation |
| `docking` (FastAPI) | `8088` | `/healthz` | `/healthz` | Structure/docking service (GPU optional) |
| `ai-services` (FastAPI) | `8090` | `/healthz` | `/readyz` | Opportunity Engine, Discover, Safety, Clinical, CNS, ML |
| `knowledge-service` (FastAPI) | `8091` | `/healthz` | `/healthz` | Neo4j knowledge facade |
| `llm-wiki` (FastAPI) | `8092` | `/healthz` | `/readyz` | Persistent wiki compile/query backend |

### Stateful Datastores (Keep Private)
- **PostgreSQL 16 + pgvector** (`5432` internal; Compose binds `127.0.0.1:15432:5432`)
- **Neo4j 5.26 Community** (`7474` HTTP, `7687` Bolt; Compose binds `127.0.0.1`)
- **Redis 7** (`6379`; authenticated via `REDIS_PASSWORD` / `REDIS_URL`)
- **OpenSearch 2.19.1** (`9200`; security plugin enabled, TLS verified with CA bundle)

---

## 2. Production Environment Configuration

Start from `.env.example`. Never commit `.env` or real secrets to Git.

Mandatory production variables:
- `ENVIRONMENT=production` and `NODE_ENV=production`
- `CORS_ALLOWED_ORIGINS` / `CORS_ALLOW_ORIGIN`: set to the exact HTTPS frontend origin (e.g. `https://app.example.com`), never `*`
- `JWT_SECRET`: random >= 32-byte secret (validated at startup by `api-gateway` and `ai-services`)
- `LLM_WIKI_API_KEY`: random >= 32-char secret (validated at startup by `llm-wiki`)
- `SEARCH_INTERNAL_TOKEN`: random >= 32-char internal service token
- `EXECUTION_PAYLOAD_KEY`: generated Fernet-compatible encryption key
- `POSTGRES_PASSWORD`, `POSTGRES_APP_PASSWORD`, `DATABASE_URL`, `KG_CANONICAL_DATABASE_URL`, `LITERATURE_DATABASE_URL`, `LITERATURE_MIGRATION_DATABASE_URL`, `AUTH_MIGRATION_DATABASE_URL`
- `REDIS_PASSWORD` and `REDIS_URL` (use `rediss://...` with TLS in managed cloud)
- `NEO4J_PASSWORD` and `NEO4J_URI` (`bolt+s://...` in managed Neo4j)
- `OPENSEARCH_PASSWORD` and `OPENSEARCH_URL`
- `NEXT_PUBLIC_API_BASE_URL`: public HTTPS URL of the API Gateway (e.g. `https://api.example.com`)
- Optional external connectors: `RESEARCH_LLM_BASE_URL`, `RESEARCH_LLM_MODEL`, `RESEARCH_LLM_API_KEY` (Research Copilot remains explicitly unavailable if unconfigured)

---

## 3. Database Initialization & Migrations

1. **PostgreSQL role bootstrap** (`infra/postgres/init.sql` and `infra/postgres/bootstrap-runtime-role.sh`):
   - Initializes `ai_rxos` admin/migration role and `ai_rxos_app` least-privilege runtime role without `BYPASSRLS`.
2. **Auth schema & RLS migrations** (`services/auth`):
   - Run with `AUTH_MIGRATION_DATABASE_URL` (admin role):
     ```bash
     pnpm --filter @ai-rxos/auth build
     pnpm --filter @ai-rxos/auth migrate
     ```
   - Enforces tenant-scoped RLS (`010_require_tenant_context.sql`, `011_auth_bootstrap_lookup_policies.sql`).
3. **Literature, KG, and LLM Wiki schemas**:
   - `services/literature`: ensures schema on startup using `LITERATURE_MIGRATION_DATABASE_URL`.
   - `services/kg`: applies SQL migrations in `services/kg/migrations/` (including `023_cns_intelligence.sql`, `028_safety_intelligence.sql`) and creates Neo4j constraints/indexes on startup.
   - `services/llm-wiki`: applies `services/llm-wiki/migrations/001_wiki_schema.sql` on startup.

---

## 4. Security, HTTPS, & Tenant Isolation Checklist

- **HTTPS / TLS & Admin Isolation**: Terminate TLS at the Kubernetes Ingress (`infra/helm/ai-rxos/values-prod.yaml` enables `ingress.tls.enabled=true`) or reverse proxy (Nginx / ALB / Cloudflare). Do not expose internal ports (`3001`, `5432`, `6379`, `7474`, `7687`, `8081-8092`, `9200`) to the public internet, and restrict `admin` Ingress via VPN/IP allowlist or `--set services.admin.ingress=null` in production. Replace the placeholder endpoints in `values-prod.yaml` (`postgresHost`, `neo4jUri`, `redisUrl`, `opensearchUrl`, `ingress.hosts`) before deployment.
- **CORS**: `api-gateway` restricts browser origins to `CORS_ALLOW_ORIGIN` / `CORS_ALLOWED_ORIGINS`.
- **Authentication & Fail-Closed Production Guards**:
  - `ai-services` requires valid Bearer JWTs and a trusted `organization_id` tenant claim on all `/api/*` endpoints when `ENVIRONMENT=production`.
  - `api-gateway` validates `JWT_SECRET` entropy in production.
  - `llm-wiki` rejects missing or <32-char `LLM_WIKI_API_KEY` in production.
- **Secrets Management**:
  - Local development: run `pwsh ./scripts/bootstrap-local-env.ps1` to populate `.env`.
  - Production Kubernetes: enable `externalSecret.enabled=true` (`infra/helm/ai-rxos/values-prod.yaml`) backed by AWS Secrets Manager / Vault rather than plaintext Helm secrets.

---

## 5. Production Build Commands

### Monorepo Frontend & Node Services
```bash
pnpm install --frozen-lockfile
pnpm --filter @ai-rxos/types... --filter @ai-rxos/ui... --filter @ai-rxos/sdk... build
pnpm --filter @ai-rxos/web build
pnpm --filter @ai-rxos/admin build
pnpm --filter @ai-rxos/auth build
```

### Docker Compose Stack (Local / Single-Host Verification)
```bash
docker compose config --quiet
docker compose up -d --build --remove-orphans
```

Verify service startup order & health:
1. Datastores become healthy first (`postgres`, `redis`, `neo4j`, `opensearch`).
2. Core services start after datastore health checks (`auth`, `llm-wiki`, `kg`, `literature`, `search`, `ai-services`, `knowledge-service`, `agents`, `agents-worker`, `workflows`, `reports`, `docking`).
3. `api-gateway` starts after backend services; `web` and `admin` start after `api-gateway`.

Verify live health & readiness:
```bash
curl -f http://localhost:8080/healthz
curl -f http://localhost:8080/readyz
curl -f http://localhost:3000/api/health
curl -f http://localhost:3001/api/health
```

### Kubernetes / Helm Deployment
`Chart.yaml` pulls Bitnami subcharts (`postgresql: 16.2.4`, `redis: 20.2.1`) via OCI (`oci://registry-1.docker.io/bitnamicharts`), plus Neo4j (`5.26.28`) and OpenSearch (`2.24.0`):
```bash
helm repo add neo4j https://helm.neo4j.com/neo4j
helm repo add opensearch https://opensearch-project.github.io/helm-charts
helm dependency build infra/helm/ai-rxos
helm lint infra/helm/ai-rxos -f infra/helm/ai-rxos/values-prod.yaml
helm template ai-rxos infra/helm/ai-rxos -f infra/helm/ai-rxos/values.yaml -f infra/helm/ai-rxos/values-prod.yaml
helm upgrade --install ai-rxos infra/helm/ai-rxos \
  -f infra/helm/ai-rxos/values.yaml \
  -f infra/helm/ai-rxos/values-prod.yaml \
  --set global.imageTag=<RELEASE_SHA> \
  --namespace ai-rxos-production --create-namespace
```

---

## 6. Persistent Volumes, Backups, & Monitoring

- **Persistent Volumes**:
  - Compose: `postgres-data`, `neo4j-data`, `redis-data`, `opensearch-data`.
  - Production (`values-prod.yaml`): Managed RDS (PostgreSQL + pgvector), ElastiCache (Redis with TLS), Neo4j Aura/Cluster, and Managed OpenSearch with provider-native automated snapshots and encrypted volumes.
- **Backup Strategy**:
  - Schedule automated daily PostgreSQL logical/snapshot backups (`pg_dump` / RDS snapshots) with point-in-time recovery enabled prior to running schema migrations.
  - Schedule Neo4j database dumps/snapshots and OpenSearch index snapshots before major ontology or literature re-indexing.
- **Logging & Monitoring**:
  - Services emit structured JSON logs to `stdout` (`LOG_LEVEL=info` in production; avoid debug logs in production).
  - Scrape `/metrics` endpoints where configured (Helm `prometheus.io/scrape: "true"`) and wire liveness/readiness probes to `/healthz`, `/readyz`, `/ready`, and `/api/health`.
