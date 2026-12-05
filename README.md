# NeoZenome

AI-powered research and opportunity discovery platform.

## AI-RxOS

AI-native drug discovery operating system — literature intelligence, a
knowledge graph, molecule design, and agentic workflows in one platform. This
is a Turborepo/pnpm monorepo covering the frontend, gateway, and core
services described in [`architecture/`](architecture/). The code-backed Phase 0
constitution and roadmap are in [`docs/`](docs/); the static marketing site
(`index.html`, `about.html`, `architecture.html`) lives alongside it at the
repo root and is unrelated to the application code below.

## Phase 0 Architecture Baseline

The current product constitution, ownership boundaries, evidence/data rules,
API assessment, AI evidence boundary, and incremental roadmap are documented
in:

- [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md)
- [`docs/DATA_MODEL.md`](docs/DATA_MODEL.md)
- [`docs/API_SPEC.md`](docs/API_SPEC.md)
- [`docs/AI_SYSTEM.md`](docs/AI_SYSTEM.md)
- [`docs/DEVELOPMENT_PLAN.md`](docs/DEVELOPMENT_PLAN.md)

These documents distinguish implemented, partial, and planned behavior. They
do not claim that future oncology agents or production infrastructure already
exist.

## Stack

| Layer | Tech |
|---|---|
| Monorepo | Turborepo + pnpm workspaces |
| Web frontends | Next.js 14 (App Router, TypeScript, Tailwind) |
| API Gateway | Go (chi router, JWT auth, rate limiting, reverse proxy) |
| AI / knowledge services | FastAPI (Python 3.12) |
| Relational + vector store | PostgreSQL 16 + pgvector |
| Graph store | Neo4j 5.26 |
| Cache / sessions | Redis 7 |
| Full-text + hybrid search | OpenSearch 2.19 |
| Containers | Docker (multi-stage builds, distroless Go runtime images) |
| Orchestration | Kubernetes + Helm (umbrella chart with Bitnami/Neo4j/OpenSearch dependencies) |

## Repository layout

```
apps/
  web/                Next.js — end-user app                    :3000
  admin/               Next.js — admin console                   :3001
  api-gateway/          Go — routing, auth, rate limiting          :8080
  ai-services/          FastAPI — agent orchestration facade       :8090
  knowledge-service/    FastAPI — knowledge graph BFF (Neo4j)       :8091

packages/
  ui/                  shared React components
  sdk/                  typed TS client for the gateway API
  types/                shared TS types / zod schemas
  tenancy/              multi-tenancy naming/type contract (scaffold, not yet enforced)
  audit-log/             audit-event schema + sink interface (scaffold, no backend yet)

config/
  eslint-config/, typescript-config/   shared lint/tsconfig bases

services/
  auth/                Go — identity, JWT, Postgres + Redis         :8081
  auth-adapter/         Node/TS — BetterAuth scaffold (additive)     :8089
  literature/           FastAPI — ingestion/extraction/citations     :8082
  kg/                   FastAPI — core graph CRUD (Neo4j)            :8083
  search/               Go — hybrid OpenSearch + pgvector search     :8084
  agents/               FastAPI — agent orchestrator (Redis)         :8085
  workflows/            FastAPI — multi-step workflow engine         :8086
  reports/              FastAPI — report generation                 :8087
  docking/              FastAPI — molecular docking (stub scorer)    :8088

infra/
  k8s/                 raw namespace + network-policy manifests
  helm/ai-rxos/         umbrella Helm chart for all 13 services
  postgres/init.sql     enables pgvector/uuid-ossp on first boot
```

Every `apps/*` and `services/*` unit — including the Go and Python ones — has
its own `package.json` with `dev`/`build`/`lint`/`test` scripts that shell
out to the native toolchain (`go build`, `uvicorn`, `pytest`, ...), so Turbo
can orchestrate the whole polyglot repo (`pnpm build`, `pnpm dev --parallel`,
etc.) rather than just the JS packages.

## Testing

Run the full workspace test command through Turbo:

```bash
pnpm test
```

Do not run `python -m pytest` from the repository root. The Python services
are independent projects with separate `app` packages, dependency sets, and
test configuration. A single root pytest process mixes those import roots and
causes errors such as `ModuleNotFoundError: No module named 'app'`, missing
service-specific dependencies, and duplicate `test_health` module names.

To run Python tests together from a shell that supports Make:

```bash
make test-python
```

For the agents service, the validated command is:

```bash
cd services/agents
$env:PYTHONPATH = "."
python -m pytest -q
```

This service-level run is currently green: `94 passed, 7 skipped, 0 failed`.

Or run a service directly from its own directory, for example:

```bash
cd services/agents
python -m pytest -q
```

The `bezs-pipeline` tests are a separate Python project. Install its project
and development dependencies from `bezs-pipeline` before running them:

```bash
cd bezs-pipeline
python -m pip install -e ".[dev]"
python -m pytest -q
```

## Quickstart — Docker Compose (fastest path to a running system)

```bash
cp .env.example .env
powershell -NoProfile -ExecutionPolicy Bypass -File ./scripts/bootstrap-local-env.ps1
# or, if you prefer a one-off token in PowerShell:
# $env:SEARCH_INTERNAL_TOKEN = [guid]::NewGuid().ToString("N")
docker compose up -d --build --wait
```

This builds and starts all 13 services plus Postgres+pgvector, Neo4j, Redis,
and OpenSearch, wired together on one network with real inter-service auth
(JWT), a real Postgres-backed user store, and a real Neo4j graph. Verified
end-to-end during development:

```bash
curl -X POST http://localhost:8080/api/v1/auth/register \
  -H "Content-Type: application/json" \
  -d '{"email":"demo@ai-rxos.dev","password":"SuperSecret123","displayName":"Demo"}'
# -> {"accessToken": "...", "refreshToken": "...", "expiresIn": 900}

curl http://localhost:8080/api/v1/reports \
  -H "Authorization: Bearer <accessToken>"
# -> proxied through api-gateway to the reports service
```

| Service | URL |
|---|---|
| Web | http://localhost:3000 |
| Admin | http://localhost:3001 |
| API Gateway | http://localhost:8080 |
| Neo4j Browser | http://localhost:7474 |
| OpenSearch | http://localhost:9200 |

Compose-published ports bind to loopback; internal APIs remain available only
on the Compose network. For public hosting, terminate HTTPS at a reverse proxy and
route only to the Web/API Gateway. Keep Admin and datastore ports private.
Production startup rejects a missing/weak API-gateway JWT secret and a missing/
weak LLM Wiki service key. Local bootstrap-generated credentials are not
production secrets.

`docker compose down` tears the stack down; add `-v` to also drop the named
volumes (Postgres/Neo4j/Redis/OpenSearch data).

## Quickstart — local dev (no Docker)

```bash
pnpm install
pnpm dev   # runs turbo run dev --parallel across every workspace package
```

Each service still needs its own datastore reachable (point `DATABASE_URL`,
`NEO4J_URI`, `REDIS_URL`, `OPENSEARCH_URL` in `.env` at either the Compose
stack's exposed ports or your own instances).

**Windows note:** local builds on Windows omit Next.js standalone output unless
`STANDALONE=true` is set, avoiding the filesystem symlink permission issue
(`EPERM: operation not permitted, symlink`) on standard accounts. Docker builds
run on Linux and generate standalone output for the Web and Admin runtime
images.

## Deploying to Kubernetes

See [`infra/README.md`](infra/README.md). Short version:

```bash
kubectl apply -f infra/k8s/
helm dependency update infra/helm/ai-rxos
helm install ai-rxos infra/helm/ai-rxos \
  -f infra/helm/ai-rxos/values.yaml \
  -f infra/helm/ai-rxos/values-dev.yaml \
  --create-namespace -n ai-rxos-development
```

`values-dev.yaml` spins up Postgres/Neo4j/Redis/OpenSearch in-cluster via
chart dependencies; `values-prod.yaml` disables those in favor of managed
equivalents (RDS, Neo4j Aura, ElastiCache, AWS OpenSearch) and switches
secrets to an externally-provisioned `Secret` (e.g. via External Secrets
Operator) instead of templating credentials from values.

## Row Level Security

The active TypeScript `services/auth` service applies tenant-scoped
PostgreSQL policies in migrations `010_require_tenant_context.sql` and
`011_auth_bootstrap_lookup_policies.sql`. Its database wrapper sets
`app.organization_id` from the request's tenant context, and the
`ai_rxos_app` runtime role does not have `BYPASSRLS`. The bootstrap
policies permit only the narrowly scoped unauthenticated lookups needed
for authentication and registration.

The older Go package at `services/auth/internal/store` is not built by
the current Compose auth image. Its policy now fails closed and uses a
separate helper name to avoid replacing the active auth service's tenant
function, but no request path wires its `app.tenant_id` context. Do not
deploy or reuse that package until that context is implemented and tested.
The current Search service uses OpenSearch rather than the PostgreSQL
`document_embeddings` table described in earlier drafts.

## Secret management & encryption at rest

- **Local Compose**: `scripts/bootstrap-local-env.ps1` generates random local
  credentials for blank values in `.env`; it preserves values already present.
  Compose now requires explicit Neo4j, Redis, and LLM Wiki credentials, and
  Redis clients use an authenticated URL. The checked-in `.env.example`
  contains no database or signing-key defaults. Bootstrapping does not rotate
  credentials stored in existing database volumes; coordinate those rotations
  before changing their `.env` values. Provision and rotate production secrets
  through a secret manager; do not reuse the local `.env`.
- **Helm**: secret values default to empty and chart rendering requires the
  required credentials. In-cluster Redis authentication is enabled. For
  production, provision the complete `REDIS_URL` key through External Secrets
  (including its authentication) along with the other service credentials.
- **Secrets**: `infra/helm/ai-rxos/templates/secret.yaml` still renders a
  plaintext `Secret` from `values.*.secrets` for dev
  (`externalSecret.enabled=false`). `templates/external-secret.yaml` is a
  new scaffold that renders an [External Secrets
  Operator](https://external-secrets.io) `ExternalSecret` instead when
  `externalSecret.enabled=true` (prod), producing the same secret name/keys
  either way. It assumes ESO and a `SecretStore`/`ClusterSecretStore`
  (`externalSecret.secretStoreRef.name`) already exist in-cluster — this
  chart does not create either.
- **Encryption at rest**: `values.yaml` now exposes an empty
  `storageClass` under `postgresql.primary.persistence`,
  `redis.master.persistence`, and `opensearch.persistence` (and a comment
  on Neo4j's existing `storageClassName`) — point these at an
  encrypted-volume StorageClass for self-hosted/dev clusters. This only
  applies when those subcharts are enabled; `values-prod.yaml` disables
  them entirely in favor of managed AWS services, whose at-rest encryption
  is configured outside this chart.

## Identity migration (BetterAuth adapter)

`services/auth-adapter` is an additive scaffold — see
[`services/auth-adapter/README.md`](services/auth-adapter/README.md) for
what's implemented, what's verified against BetterAuth's actual docs, and
exactly what's still open. `services/auth` is unchanged and still owns
`/api/v1/auth/*`; nothing currently routes to the adapter.

## CI

`.github/workflows/ci.yml` lints/typechecks/builds the JS packages, vets and
builds each Go module, lints and tests each Python service, builds every
Dockerfile, and lints + template-renders the Helm chart.
