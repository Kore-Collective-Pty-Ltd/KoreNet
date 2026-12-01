# KoreAcademy

> Sovereign online education & certification portal for the KoreNet stack.
> `services/koreacademy/` - version **1.0.0** - host **`academy.korenet.cloud`**

KoreAcademy is a server-rendered Flask portal that delivers KoreNet system
certification courses (settlement, ledger, compliance, banking, platform
engineering, AI fleet operations, security and the business suite). Learners
sign in with Microsoft 365, study the curriculum, sit a graded exam and earn a
verifiable, **LICK-stamped** KoreNet credential. `@korenet.cloud` users are
granted admin roles by the shared `korenet_auth` middleware.

The portal ships a curated graded catalogue in `courses.py` (8 tracks) and
surfaces the full **65-unit institutional matrix** (35 Kore Academy + 26
KoreChain-DLT + 4 Role Family units) that is built from
`docs/whitepapers/build/courses/curriculum.py` and frozen into
`data/curriculum_catalogue.json`. Live course/track counts are reported by
`/health/ready`.

Production learner, credential and exam state uses **MSSQL only**, selected by
`KOREACADEMY_SQL_CONNECTION_STRING` or `KORENET_SQL_CONNECTION_STRING` (ODBC).
Provision the `koreacademy` schema through the approved migration service, then
apply `sql/001_academy_mssql.sql`. The application never creates that schema or
falls back to memory after a SQL error. `/health/ready` returns 503 until the SQL
schema is reachable and complete.

Unconfigured local development retains an explicitly volatile store; it does
not pass production readiness. Production without SQL and legacy-only
PostgreSQL configuration fail closed. Offline tutor behavior remains available
independently of persistence.

---

## Local development

```bash
cd services/koreacademy
pip install -r requirements.txt

# Single-replica dev: opt into a per-process random session key and a dev LICK key.
export AUTH_SESSION_SECRET_ALLOW_EPHEMERAL=true   # PowerShell: $env:AUTH_SESSION_SECRET_ALLOW_EPHEMERAL="true"
export KORENET_LICK_HMAC_KEY=dev                  # PowerShell: $env:KORENET_LICK_HMAC_KEY="dev"

# Run directly (Flask dev server, binds PORT or 8080)...
python app.py

# ...or with the production WSGI server:
gunicorn --bind 0.0.0.0:8080 --workers 2 --threads 8 --timeout 120 app:app
```

Then open <http://localhost:8080/>. Without M365 credentials configured the
auth layer redirects to `/auth/login`; the JWT sign-in option works with a
locally-issued `KORENET_JWT_SECRET` HS256 token.

> **Why `AUTH_SESSION_SECRET_ALLOW_EPHEMERAL=true`?** `korenet_auth` refuses to
> start without a shared session signing key (`AUTH_SESSION_SECRET` /
> `KORENET_SIGNING_KEY` / `KORENET_JWT_SECRET`), because a per-pod random key
> silently breaks OAuth `state` validation under multi-replica round-robin load
> balancing. The ephemeral opt-in is for **single-replica dev only** - never set
> it in the multi-replica cluster deployment.

With **zero** env set the portal still runs: the learner store falls back to
in-memory, the tutor runs in offline retrieval mode, and credential anchoring /
integration adapters degrade to deterministic local behaviour.

---

## Route table

### Portal (`app.py`)

| Route | Methods | Purpose |
|---|---|---|
| `/` | GET | Catalogue home - tracks, courses, learner progress |
| `/course/<cid>` | GET | Course detail (lessons + earned credential) |
| `/exam/<cid>` | GET, POST | Render the exam; POST grades it and issues a credential at/above `pass_mark` |
| `/certificate/<cid>` | GET | Render the earned certificate (redirects to course if not earned) |
| `/my/certifications` | GET | The signed-in learner's issued credentials |
| `/admin` | GET | Admin dashboard (requires `admin`/`superadmin`/`portal_admin`; 403 otherwise) |
| `/health`, `/health/live` | GET | Liveness probe (`{status, service, version}`) |
| `/health/ready` | GET | Readiness probe + live course/track counts |

### Authentication (`korenet_auth.register_auth`)

| Route | Methods | Purpose |
|---|---|---|
| `/auth/login` | GET | Sovereign sign-in page (M365 / JWT / mTLS notice) |
| `/auth/login/m365` | GET | Begin MSAL authorization-code flow |
| `/auth/callback` | GET | OAuth2 redirect callback from Microsoft |
| `/auth/jwt` | POST | Authenticate with a Bearer token (JSON `{token, next}`) |
| `/auth/portal-handoff` | GET | Establish a session from an admin-portal JWT (`?token=&next=`) |
| `/auth/logout` | GET | Clear session (M365 single-logout when applicable) |
| `/auth/me` | GET | Current identity (JSON) |
| `/auth/status` | GET | Auth subsystem configuration (JSON) |

### Observability (`korenet_observability`, wired via `register_auth`)

| Route | Methods | Purpose |
|---|---|---|
| `/metrics` | GET | Prometheus request/error/uptime counters |
| `/healthz` | GET | Structured health envelope |
| `/readyz` | GET | Readiness envelope with component checks |

### New surfaces mounted by the orchestrator

These are implemented by the parallel-work modules and mounted onto `app.py` by
the orchestrator (this README documents the contract; the wiring lives outside
the files listed above).

| Route | Methods | Backed by | Purpose |
|---|---|---|---|
| `/tutor` | GET | `tutor_ui.TUTOR_PAGE_BODY` | Full-page AI study tutor |
| `/tutor/ask` | POST | `tutor.get_tutor().ask(...)` | Answer a question (JSON `{question, course_id}` -> `{answer, citations, model, mode}`) |
| `/catalogue/full` | GET | `catalogue_full` | The full 65-unit institutional matrix |
| `/prospectus` | GET | `catalogue_full` | Programme/track prospectus view |
| `/api/academy/*` | GET/POST | `store`, `metrics`, `anchor`, `integrations/*` | JSON API (progress, stats, model registry, anchoring, passport/onekore/korehq/quest/symbolic) |
| `/metrics/academy` | GET | `metrics.render_prometheus()` | KoreAcademy domain metrics (alongside generic `/metrics`) |

`tutor_ui.TUTOR_WIDGET` is a floating "Ask the Tutor" widget that POSTs to
`/tutor/ask` and can be injected into any page before `</body>`.

---

## Environment variables

All variables are optional unless noted; the service runs with none set.

### Server

| Variable | Default | Purpose |
|---|---|---|
| `PORT` | `8080` | Bind port for `python app.py` |
| `KORENET_API_BASE` | `http://korenet-api:8000` | Upstream KoreNet API base |

### Authentication (`korenet_auth.py`)

| Variable | Default | Purpose |
|---|---|---|
| `AZURE_TENANT_ID` / `AZURE_CLIENT_ID` / `AZURE_CLIENT_SECRET` | - | M365 / Entra OAuth (MSAL). Aliases: `AzureAd__*`, `MicrosoftGraph__*`, `GRAPH_*`, `M365_*` |
| `AUTH_SESSION_SECRET` | - | Flask session signing key. **Must be shared across replicas.** Aliases/fallbacks: `KORENET_SIGNING_KEY`, `KORENET_JWT_SECRET` |
| `AUTH_SESSION_SECRET_ALLOW_EPHEMERAL` | unset | `true` -> per-process random session key (single-replica dev only) |
| `KORENET_JWT_SECRET` | - | HS256 secret for KoreNet-issued JWTs |
| `KORENET_SERVICE_SECRET` | - | Pre-shared service-to-service key (`X-KoreNet-Service-Key` / `X-API-Key`) |
| `AUTH_ALLOW_ALL_M365_USERS` | `true` | Any tenant user may sign in |
| `AUTH_REQUIRE_M365_DOMAIN` | - | Restrict to a UPN domain when not allowing all users |
| `AUTH_SUPERADMIN_EMAILS` / `AUTH_SUPERADMIN_EXTRA_EMAILS` | built-in list | UPNs granted admin/superadmin/portal_admin |
| `AUTH_BYPASS_PATHS` | health/metrics/auth/static | Extra path prefixes that skip auth |
| `AUTH_SESSION_COOKIE_DOMAIN` | host-only | e.g. `.korenet.cloud` for cross-subdomain SSO |

### LICK signing (credentials, anchors, VCs, symbols)

| Variable | Purpose |
|---|---|
| `KORENET_LICK_HMAC_KEY` then `UNIVERSAL_LICK_HMAC_KEY` then `KORENET_SIGNING_KEY` | LICK HMAC key (precedence order). Falls back to a non-secret dev key. |

### AI tutor (`tutor.py`)

| Variable | Default | Purpose |
|---|---|---|
| `AZURE_OPENAI_ENDPOINT` / `KORE_TUTOR_ENDPOINT` | - | Azure OpenAI endpoint |
| `AZURE_OPENAI_API_KEY` / `KORE_TUTOR_KEY` | - | API key (never logged or returned) |
| `AZURE_OPENAI_DEPLOYMENT` / `KORE_TUTOR_DEPLOYMENT` | - | Chat deployment name |
| `AZURE_OPENAI_API_VERSION` / `KORE_TUTOR_API_VERSION` | `2024-02-15-preview` | Data-plane API version |

All three of endpoint + key + deployment must be present to enable the LLM
path; otherwise the tutor runs in offline retrieval mode.

### Persistent store (`store.py`)

| Variable | Purpose |
|---|---|
| `KOREACADEMY_SQL_CONNECTION_STRING` / `KORENET_SQL_CONNECTION_STRING` | ADO/ODBC SQL Server connection string (Azure SQL `KoreNetProd`). When set, learner state persists to the `koreacademy` schema via pyodbc (ODBC Driver 18, Entra token auth when no credentials are supplied); unconfigured local development uses an explicit in-memory store. Production/Kubernetes fails closed — volatile or legacy-only configuration is rejected. A stale `KORENET_PG_CONNECTION_STRING` is never used to connect; its presence fails closed like production. |

### Integration endpoints (all optional; adapters derive/buffer locally when unset)

| Variable | Adapter | Purpose |
|---|---|---|
| `KORE_PASSPORT_URL` | `integrations/passport.py` | Anchor issued credential VCs to KorePassport |
| `ONEKORE_URL` / `KOREID_URL` (+ `ONEKORE_TIMEOUT`) | `integrations/onekore.py` | Resolve/link the unified KoreID |
| `KOREHQ_URL` | `integrations/korehq.py` | Push academy SITREP telemetry to KoreHQ |
| `QUEST_URL` | `integrations/quest.py` | QU.E.S.T. operator-readiness attestation |
| `KORECHAIN_URL` | `anchor.py` | Double-anchor credential proofs to KoreChain |
| `MLFLOW_TRACKING_URI` | `integrations/aiml.py` | Tag the tutor/model registry as MLflow-backed |

### Event bus & observability

| Variable | Purpose |
|---|---|
| `AZURE_SERVICEBUS_CONNECTION_STRING` / `KORENET_SERVICEBUS_CONNECTION_STRING` | Service Bus REST+SAS publishing of domain events, heartbeats and error/chain events |
| `KORENET_AGENT_ID` | Heartbeat agent id (default `mcp-koreacademy`) |
| `FLASK_ENV`, `AZURE_REGION`, `CLUSTER_NAME` | Surfaced in the health envelope |

---

## Architecture / module map

| File | Responsibility | Public API |
|---|---|---|
| `app.py` | Flask portal: routes, exam grading, in-memory credential issuance, LICK stamping | `app` (WSGI), routes above |
| `courses.py` | Static curated catalogue: 8 tracks + graded courses (lessons + exam) | `TRACKS`, `COURSES`, `course()`, `courses_in_track()`, `CATALOGUE_VERSION` |
| `ui.py` | Server-rendered sovereign dark theme (HTML/CSS string constants) | `HEAD`, `TOPBAR`, `*_BODY`, `FOOT` |
| `korenet_auth.py` | Multi-layer auth: mTLS / service-key / JWT (AAD RS256 + KoreNet HS256) / M365 OAuth | `register_auth(app, service_name)`, `require_role(*roles)` |
| `korenet_observability.py` | Structured JSON logging, correlation IDs, `/metrics`, `/healthz`, `/readyz`, Service Bus error/chain routing | `KoreObservability`, `KoreSovereignLogger`, `CorrelationContext`, `sovereign_boundary` |
| `tutor.py` | AI study tutor (Azure OpenAI LLM + offline retrieval fallback) | `Tutor`, `get_tutor()`, `tutor_status()` |
| `tutor_ui.py` | Tutor presentation (floating widget + full page) | `TUTOR_WIDGET`, `TUTOR_PAGE_BODY` |
| `store.py` | Durable learner-progress + credential store (Azure SQL or in-memory; factory selects `mssql_store.MssqlLearnerStore` when configured) | `get_store()`, `LearnerStore`, `SqlLearnerStore`, `PostgresLearnerStore` |
| `anchor.py` | KoreLedger (ULL) / KoreChain credential anchoring | `anchor_credential()`, `verify_anchor()`, `get_provenance()`, `anchor_status()` |
| `metrics.py` | Pure-stdlib domain metrics (Prometheus text) | `record_*()`, `render_prometheus()`, `snapshot()`, `reset()` |
| `eventbus.py` | Service Bus REST+SAS domain-event / heartbeat publisher | `publish_event()`, `publish_heartbeat()`, `eventbus_status()` |
| `catalogue_full.py` | Runtime loader for the frozen 65-unit institutional matrix | `load()`, `units()`, `unit()`, `programmes()`, `tracks()`, `by_programme()`, `stats()`, `INSTITUTIONAL_UNITS` |
| `build_catalogue.py` | Build-time freezer for `data/curriculum_catalogue.json` (not imported at runtime) | `build()`, `main()` |
| `integrations/passport.py` | KorePassport W3C-style verifiable credential bridge | `get_passport_client()`, `PassportClient`, `passport_status()` |
| `integrations/onekore.py` | OneKore unified sovereign identity (KoreID) | `get_onekore_client()`, `OneKoreClient`, `onekore_status()` |
| `integrations/korehq.py` | KoreHQ executive SITREP feed | `get_korehq_client()`, `KoreHQClient`, `korehq_status()` |
| `integrations/quest.py` | QU.E.S.T. operator-readiness attestation | `get_quest_client()`, `QuestClient`, `quest_status()`, `TIER_*` |
| `integrations/symbolic.py` | Symbolic seal/glyph/SVG sigil for a credential | `get_symbolic_engine()`, `SymbolicEngine`, `symbolic_status()` |
| `integrations/aiml.py` | Tutor/model registry view + learning analytics & recommendations | `get_aiml_client()`, `AiMlClient`, `aiml_status()` |

Constraint enforced across the tree: integration adapters never import or mutate
`app.py`, `courses.py`, or `curriculum.py`; the orchestrator does the wiring.

---

## AI tutor design

`tutor.py` selects a mode automatically per call:

- **`llm`** - when `AZURE_OPENAI_*` / `KORE_TUTOR_*` (endpoint + key + deployment)
  are configured and reachable. The deployment is called over plain HTTPS with
  `requests` (no `openai` package dependency), temperature `0.2`, with a
  conservative timeout. The system prompt embeds KoreNet doctrine, an explicit
  refusal guardrail (**never invent financial/operational values**) and the
  course's lesson text as grounding.
- **`offline`** - when the tutor is unconfigured, `requests` is missing, or any
  remote call fails/times out. A deterministic keyword retriever ranks the
  course's lesson titles/bodies (title-weighted) and returns a grounded study
  answer plus lesson citations.

The tutor is **fail-open** (a remote outage degrades to offline, never errors
the learner), stateless/thread-safe, and never logs or returns the API key.
Both UI surfaces POST `{question, course_id}` to `/tutor/ask` and render
`answer` + `citations` + `mode`.

---

## Credential lifecycle

```text
exam pass -> LICK stamp -> anchor (ULL / KoreChain) -> passport VC -> symbol -> quest readiness
```

1. **Exam** (`app.py /exam/<cid>` POST): answers are graded; at/above
   `pass_mark` a credential record is created.
2. **LICK stamp**: `credential_id = "KA-" + sha256(email|course|issued)[:16]`; a
   LICK = `HMAC-SHA256(key, credential_id|email|course|score)` is attached. The
   record (`{course_id, title, track_name, credential, credential_id, score,
   issued, lick, email}`) is stored idempotently per `(email, course_id)`,
   best score wins (`store.save_credential`).
3. **Anchor** (`anchor.anchor_credential`): a deterministic ULL anchor +
   provenance chain (`source -> ULL anchor -> ledger proof`) is produced; when
   `KORECHAIN_URL` is set it double-anchors to KoreChain (`anchored=True`),
   otherwise it retains the local ULL anchor (`anchored=False`). The subject
   email is bound only as an irreversible SHA-256 digest.
4. **Passport VC** (`integrations/passport`): the record is rendered as a
   W3C-style verifiable credential signed with a `LickHmac2024` proof, optionally
   anchored to KorePassport.
5. **Symbol** (`integrations/symbolic`): a deterministic seal/glyph + base32
   token + inline SVG sigil + Bond-of-Honour attestation, each LICK-verifiable.
6. **Quest readiness** (`integrations/quest`): the set of earned credential
   codes derives an informational readiness tier (`NONE`/`ORIENTED`/`OPERATOR`/
   `COMMANDER`). This is **informational only** - `armed_go_live` is forced
   `False` on every attestation, even after merging a remote QU.E.S.T. response.

LICK signing keys follow the same precedence everywhere
(`KORENET_LICK_HMAC_KEY` then `UNIVERSAL_LICK_HMAC_KEY` then
`KORENET_SIGNING_KEY` then a dev fallback), so proofs are consistent across the
portal and adapters.

---

## Catalogue build

The portal never imports `curriculum.py` directly. Regenerate the frozen
catalogue whenever the curriculum changes:

```bash
# From the repository root
python services/koreacademy/build_catalogue.py
```

This loads `docs/whitepapers/build/courses/curriculum.py`, flattens every
`Unit`, and writes `services/koreacademy/data/curriculum_catalogue.json`
(currently **65 units**). `catalogue_full.py` reads that JSON at runtime with
zero env/network and degrades to an empty catalogue if it is missing/malformed.

---

## Observability & metrics

- **Generic** (`korenet_observability`): `/metrics` (request/error/uptime
  counters), `/healthz`, `/readyz`; structured JSON logs with a mandatory
  `correlationId` propagated via `X-Correlation-Id`; errors routed to the
  appropriate `korenet-*-errors` Service Bus topic when a connection string is
  configured.
- **Domain** (`metrics.py`): `koreacademy_*` counters/gauges - enrollments, exam
  attempts/passes, pass ratio, average score, credentials by track, tutor calls
  by mode, anchors by result - rendered at `/metrics/academy`.
- **Events** (`eventbus.py`): domain events (`enrollment`, `exam.passed`,
  `exam.failed`, `credential.issued`, `credential.anchored`) to
  `korenet-academy-events`; `agent.heartbeat` to `sentinel-events`.
- **SITREP** (`integrations/korehq.py`): a Fleet-Settlement-SITREP-style
  envelope buffered in a ring and (optionally) POSTed to KoreHQ.

Cluster dashboards/alerts live under `Infrastructure/monitoring/` (e.g.
`dashboards/korenet-overview.json`, `alerting/rules.yml`).

---

## Deployment

Per `AGENTS.md`, GitHub Actions **deploy** workflows are archived; CI runs via
`.github/workflows/koreacademy-ci.yml` (lint, import smoke, curriculum
integrity, pytest). GitHub is the repo/DevOps source.

```bash
# Build & push the image
docker build -t korenetsacr.azurecr.io/koreacademy:latest services/koreacademy
az acr login --name korenetsacr
docker push korenetsacr.azurecr.io/koreacademy:latest

# Apply the manifests (Deployment + Service + Ingress + ServiceAccount)
kubectl apply -f services/koreacademy/k8s.yaml
```

The image is `python:3.11-slim` + gunicorn (2 workers x 8 threads), runs as
non-root `appuser` (uid 1000). The Deployment runs **2 replicas** with a
RollingUpdate (`maxUnavailable: 0`), Workload Identity, and exposes the portal
to `https://academy.korenet.cloud` via an nginx Ingress
(`ingressClassName: nginx`). M365/auth/LICK secrets come from the
`korenet-secrets` secretRef. Probes hit `/health/live`, `/health/ready`,
`/health`.

---

## Security posture

- **Zero-trust auth**: every non-bypass request is authenticated via mTLS,
  service key, JWT (AAD RS256 / KoreNet HS256), or M365 session - enforced by a
  `before_request` hook.
- **Fail-closed session secret**: `register_auth` refuses to start without a
  shared session signing key unless the explicit dev opt-in is set, preventing
  silent OAuth `state`-validation breakage under load balancing.
- **No secrets / no PII**: API keys are never logged or returned; the tutor only
  logs status codes (never response bodies); subject identities are bound into
  proofs only as irreversible SHA-256 digests; metrics carry only
  low-cardinality, non-identifying labels.
- **Least privilege at the edge**: `runAsNonRoot`, `readOnlyRootFilesystem`,
  `allowPrivilegeEscalation: false`, all capabilities dropped, seccomp
  `RuntimeDefault`; secrets via Key Vault -> `korenet-secrets` (Workload
  Identity), never inline.
- **TLS**: `academy.korenet.cloud` uses the GoDaddy wildcard full-chain secret
  `wildcardcloudcert-fullchain` (leaf + intermediate). Per-host cert-manager
  issuance is forbidden on `*.korenet.cloud` hosts.

---

## Troubleshooting

**nginx 503 (no healthy upstream).** A 503 means no Ready pod endpoint is
backing the service. Under `readOnlyRootFilesystem: true` the container needs
writable mounts or gunicorn workers return empty replies. The Deployment mounts
`emptyDir` volumes at `/tmp` and `/home/appuser` (gunicorn's control socket lives
under `$HOME/.gunicorn`, with `HOME=/home/appuser`). If you customise the
manifest, keep both writable dirs. Then verify: image is in ACR, Deployment is
applied, pods are Ready, endpoints are registered, and the container serves its
probe paths.

**TLS / wrong-principal errors on `academy.korenet.cloud`.** Ensure the Ingress
references `secretName: wildcardcloudcert-fullchain` (the GoDaddy
`*.korenet.cloud` leaf **+ intermediate**). A bare/per-host certificate produces
wrong-principal TLS failures.

**`RuntimeError: AUTH_SESSION_SECRET is not set` on startup.** Inject the shared
portal session secret (`AUTH_SESSION_SECRET` / `KORENET_SIGNING_KEY` /
`KORENET_JWT_SECRET`) via `korenet-secrets`, or set
`AUTH_SESSION_SECRET_ALLOW_EPHEMERAL=true` for single-replica dev.

**Tutor always answers in offline mode.** All three of
`AZURE_OPENAI_ENDPOINT`/`KORE_TUTOR_ENDPOINT`, `AZURE_OPENAI_API_KEY`/
`KORE_TUTOR_KEY`, and `AZURE_OPENAI_DEPLOYMENT`/`KORE_TUTOR_DEPLOYMENT` must be
set; check `tutor_status()`.

**Empty `/catalogue/full` or `/prospectus`.** Run
`python services/koreacademy/build_catalogue.py` to (re)generate
`data/curriculum_catalogue.json`.
