# Kore Academy ONLINE — Certification Platform Completion Record

**Publication.** KN-WP-022-ONLINE · Certification · Sovereign Academy (Online Build)
**Publisher.** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Framework.** Sovereign institutional white paper — Kore Nation
**Status.** Production (online build) · operated by the Kore Academy Secretariat.
**Cross-references.** KN-WP-022 (Kore Academy programme), KN-WP-023 (KoreChain-DLT Certification), KN-WP-024 (KoreNet Certification — Role Families).

![Kore Academy — sovereign hero plate](assets/heroes/koreacademy.png)

> *The doctrine of KN-WP-022 made operational: a sovereign online campus that teaches, examines, credentials, and anchors — and degrades gracefully before it ever breaks.*

---

## 1. Abstract & Status

This paper is the **completion record** for the KoreAcademy ONLINE certification
platform — the live, deployable software realisation of the Kore Academy
programme defined doctrinally in KN-WP-022. Where KN-WP-022 establishes *why*
certification is a constitutional prerequisite of the Kore Nation, this paper
records *what was built and shipped*: the running portal at
`academy.korenet.cloud`, its module surfaces, its AI-assisted tutor, its
persistent learner store, its full 65-unit institutional catalogue loader, its
KoreChain/LICK credential anchoring, its observability and Service Bus event
fabric, and its sovereign-stack integration adapters.

The platform is built as a Python/Flask service under `services/koreacademy/`.
A learner signs in with Microsoft 365 (all tenant users are welcome;
`@korenet.cloud` users are elevated to admin roles by the shared
`korenet_auth` middleware), studies server-rendered curriculum, asks a
grounded AI tutor for help, sits a graded exam, and — on a pass — earns a
verifiable, LICK-stamped KoreNet credential that can be anchored to the
KoreLedger/KoreChain provenance chain, minted into a KorePassport verifiable
credential, expressed as a Symbolic sovereign seal, and surfaced to QU.E.S.T.
operator-readiness, OneKore identity, and KoreHQ executive telemetry.

**Status: Production (online build).** The online platform is operational and
deployed under the KoreNet zero-trust ingress. It mirrors the platform-wide
doctrinal posture — fail-closed where money or state changes, **fail-open
where the surface is educational** — and is intentionally additive to the
parent programme: it does not replace the Board of Examiners, the sovereign
laboratory corridors, or the runtime `EntitlementResolver` described in
KN-WP-022 §§ 7–11. It is the doctrine made browsable.

---

## 2. Scope of Completion

The online build delivers the following, all merged and operating:

- **65-unit institutional catalogue (online).** A frozen catalogue of the full
  institutional curriculum — 35 Kore Academy units, 26 KoreChain-DLT units, and
  4 Role-Family units (KN-WP-022/023/024 axes) — is vendored as JSON and served
  read-only by the running portal via `catalogue_full.py`. A compact,
  hand-authored set of server-rendered online courses (eight tracks) provides
  the immediately examinable learning path in `courses.py`.
- **AI-assisted tutor.** A sovereign study tutor (`tutor.py`) that answers
  grounded in lesson material, backed by Azure OpenAI / Microsoft Foundry when
  configured and a deterministic offline retriever otherwise.
- **Persistent learner store.** A durable learner-progress and credential store
  (`store.py`) on PostgreSQL, with a thread-safe in-memory fallback.
- **Credential anchoring.** KoreLedger (ULL) / KoreChain double-anchoring of
  issued credentials with LICK proofs (`anchor.py`).
- **Academy metrics.** A dependency-free Prometheus metrics surface
  (`metrics.py`).
- **Event fabric + heartbeat.** Azure Service Bus domain events and an
  `agent.heartbeat` to the fleet (`eventbus.py`).
- **Cross-integration adapters.** Fail-open bridges to KorePassport, OneKore,
  KoreHQ, QU.E.S.T., the Symbolic seal engine, and the AI/ML model registry
  under `integrations/`.
- **Deployment + CI.** A hardened Kubernetes manifest targeting
  `academy.korenet.cloud` (`k8s.yaml`), a monitoring artifact set under
  `Infrastructure/monitoring/`, and a CI workflow
  (`.github/workflows/koreacademy-ci.yml`).

**Out of scope (deferred to the parent programme).** Sovereign board quorum
issuance, the live `akskoreneet-lab` laboratory corridors, viva defence, the
runtime `EntitlementResolver` decision, and the formal credential validity /
re-attestation cadence all remain authoritative in KN-WP-022/023/024. The
online platform is a teaching, self-assessment, and evidence-production
surface; it does not issue constitutional production entitlement.

---

## 3. Architecture

The portal is a stateless Flask application (`app.py`) fronted by the shared
`korenet_auth` multi-layer middleware and rendered through server-side
templates (`ui.py`). Every supporting capability is a self-contained module
with a small, stable public surface and a **fail-open / zero-required-env**
import contract: each module imports cleanly with no environment set and no
optional dependency installed, degrading to a safe local behaviour rather than
raising.

| File / Module | Role | Public API (selected) |
|---|---|---|
| `services/koreacademy/app.py` | Flask portal: routes for catalogue, course detail, exam grading, certificate, "my certifications", admin; LICK-stamps issued credentials | `/`, `/course/<cid>`, `/exam/<cid>`, `/certificate/<cid>`, `/my/certifications`, `/admin`, `/health[/live|/ready]` |
| `services/koreacademy/courses.py` | Static online curriculum: 8 tracks, server-rendered lessons + graded exams; no business state | `TRACKS`, `COURSES`, `course(cid)`, `courses_in_track(key)`, `CATALOGUE_VERSION` |
| `services/koreacademy/ui.py` | Server-rendered HTML templates (HEAD/TOPBAR/body/FOOT) | template string fragments |
| `services/koreacademy/korenet_auth.py` | Shared multi-layer auth (mTLS / service-key / JWT / M365 OAuth); `@korenet.cloud` ? admin | `register_auth(app, service_name)` |
| `services/koreacademy/korenet_observability.py` | Structured JSON / correlation-aware sovereign logging; generic `/metrics` | `KoreSovereignLogger` |
| `services/koreacademy/tutor.py` | AI-assisted study tutor; Azure OpenAI/Foundry with offline retrieval fallback; refuses to invent values | `Tutor`, `Tutor.ask(...)`, `get_tutor()`, `tutor_status()` |
| `services/koreacademy/tutor_ui.py` | Tutor presentation surface for the portal | tutor view fragments |
| `services/koreacademy/store.py` | Persistent learner-progress + credential store; PostgreSQL with in-memory fallback | `get_store()`, `LearnerStore`, `PostgresLearnerStore` |
| `services/koreacademy/catalogue_full.py` | Runtime loader for the frozen 65-unit institutional catalogue JSON | `load()`, `units()`, `unit(code)`, `programmes()`, `tracks()`, `by_programme()`, `stats()`, `INSTITUTIONAL_UNITS` |
| `services/koreacademy/build_catalogue.py` | Build-time freezer that emits `data/curriculum_catalogue.json` from the curriculum source | build entrypoint |
| `services/koreacademy/data/curriculum_catalogue.json` | Frozen catalogue: 65 units (35 Kore Academy + 26 KoreChain-DLT + 4 Role Family) + `meta` | data artifact |
| `services/koreacademy/anchor.py` | KoreLedger (ULL) / KoreChain credential anchoring + LICK proof | `anchor_credential(...)`, `verify_anchor(id)`, `get_provenance(id)`, `anchor_status()` |
| `services/koreacademy/metrics.py` | Dependency-free Prometheus business metrics (`koreacademy_` namespace) | `record_enrollment`, `record_exam`, `record_credential`, `record_tutor_call`, `record_anchor`, `render_prometheus()`, `snapshot()` |
| `services/koreacademy/eventbus.py` | Azure Service Bus REST+SAS publisher; domain events + heartbeat | `publish_event(...)`, `publish_heartbeat(...)`, `eventbus_status()` |
| `services/koreacademy/integrations/passport.py` | KorePassport W3C-style verifiable-credential bridge | `get_passport_client()`, `PassportClient.issue_passport_credential(...)`, `.verify(vc)`, `passport_status()` |
| `services/koreacademy/integrations/onekore.py` | OneKore unified sovereign identity (KoreID) bridge | `get_onekore_client()`, `.resolve_identity(...)`, `.link_credential(...)`, `onekore_status()` |
| `services/koreacademy/integrations/korehq.py` | KoreHQ executive command-centre SITREP feed | `get_korehq_client()`, `.publish_academy_sitrep(...)`, `.get_dashboard_feed()`, `korehq_status()` |
| `services/koreacademy/integrations/quest.py` | QU.E.S.T. operator-readiness attestation (informational only) | `get_quest_client()`, `.attest_operator_readiness(...)`, `.readiness_status(email)`, `quest_status()` |
| `services/koreacademy/integrations/symbolic.py` | Symbolic sovereign seal / glyph / token + SVG sigil | `get_symbolic_engine()`, `.mint_symbol(...)`, `.verify_symbol(...)`, `.render_svg(...)`, `symbolic_status()` |
| `services/koreacademy/integrations/aiml.py` | AI/ML model registry view + learning analytics + next-best-course | `get_aiml_client()`, `.get_model_registry()`, `.learning_analytics(...)`, `.recommend_next(...)`, `aiml_status()` |
| `services/koreacademy/k8s.yaml` | Deployment / Service / Ingress for `academy.korenet.cloud` | Kubernetes manifest |
| `Infrastructure/monitoring/koreacademy-*.yaml` | ServiceMonitor, PrometheusRule, HPA, PDB, NetworkPolicy artifacts | monitoring pack |
| `.github/workflows/koreacademy-ci.yml` | CI: lint, import-smoke, curriculum integrity, pytest | GitHub Actions workflow |

### 3.1 Credential lifecycle (online)

The credential record is the shared currency across the whole platform. On an
exam pass, `app.py._issue_credential` computes a deterministic credential id
(`KA-` + truncated SHA-256 of `email|course_id|issued`) and a LICK HMAC-SHA256
stamp over `credential_id|email|course_id|score`, producing the canonical
record `{course_id, title, track_name, credential, credential_id, score,
issued, lick, email}`. That record is what `store.py` persists, what
`anchor.py` double-anchors, what `passport.py` wraps into a verifiable
credential, what `symbolic.py` mints into a seal, and what `quest.py` and
`onekore.py` reference. Idempotency is uniform: per `(email, course_id)` the
best (highest) score wins, ties favouring the newest record, both in-memory and
in PostgreSQL.

### 3.2 Persistence posture

`store.py` selects its backend once, at first `get_store()`: PostgreSQL when
`KORENET_PG_CONNECTION_STRING` is set **and** a `psycopg` (v3) or `psycopg2`
driver is importable and the `koreacademy` schema initialises; otherwise the
thread-safe in-memory `LearnerStore`. `PostgresLearnerStore` subclasses the
in-memory store so that *any* runtime backend error degrades transparently to
the parent implementation and logs a single structured warning — the portal
never breaks because the database hiccups. Only the learner email already
present in the credential record is persisted; no additional PII.

---

## 4. AI-Assisted Guidance & Tutors

The tutor (`tutor.py`) is a sovereign, **fail-open** study assistant. It
selects one of two modes automatically per call:

- **`llm` (Azure OpenAI / Microsoft Foundry).** When `AZURE_OPENAI_ENDPOINT`,
  `AZURE_OPENAI_API_KEY`, and `AZURE_OPENAI_DEPLOYMENT` (or the
  `KORE_TUTOR_*` aliases) are all present, the tutor calls the chat-completions
  data plane over plain HTTPS (no dependency on the `openai` package), with a
  conservative timeout and low temperature.
- **`offline` (deterministic retrieval).** When the model is unconfigured, the
  optional `requests` library is missing, or the remote call fails / times out
  / returns a non-200 or malformed body, the tutor degrades to a deterministic
  keyword retriever over the course's own lesson titles and bodies, returning a
  grounded answer plus lesson citations.

**Grounding and guardrails.** Every prompt is grounded in the supplied course's
lesson material and a compact statement of KoreNet doctrine; a hard refusal
guardrail instructs the model never to invent or guess specific financial
figures, balances, rates, account numbers, or credentials — if a value is not
in the lessons, the tutor says so and points the learner to the authoritative
read-only tools or their operator. The module imports with zero required env,
guards every optional import, carries a `correlationId` on every log line, and
**never logs, echoes, or returns the API key or any response body** (only
status codes are logged on failure).

The AI/ML adapter (`integrations/aiml.py`) complements the tutor with a
read-only **model-registry view** (resolving to MLflow when
`MLFLOW_TRACKING_URI` is set, Foundry when an Azure OpenAI/tutor endpoint is
set, or the static sovereign default otherwise), transparent **learning
analytics** (pass rate, engagement index, recommended focus tracks), and a
**next-best-course** recommender that prefers track breadth and
foundation-before-practitioner progression. All heuristics are pure-python and
explainable; none store PII.

---

## 5. Cross-Integration Map

Each integration adapter is a thin, fail-open bridge that constructs cheaply,
never raises on import, carries a `correlationId` on every outbound call, reads
configuration from environment only, and degrades to a safe local behaviour
when its remote surface is unconfigured or unreachable. No adapter mutates
`app.py`, `courses.py`, or the curriculum source.

| Surface | Adapter | Wired by env | Online behaviour | Offline / fail-open behaviour |
|---|---|---|---|---|
| **KorePassport** (verifiable credentials) | `passport.py` | `KORE_PASSPORT_URL` | POSTs a LICK-signed W3C-style VC (`did:kore:academy` issuer, `LickHmac2024` proof) and marks `anchored=true` | Returns the locally LICK-signed VC with `anchored=false`; `verify()` recomputes the proof over the stable signable core |
| **OneKore / KoreID** (sovereign identity) | `onekore.py` | `ONEKORE_URL` / `KOREID_URL` | Resolves portal email ? KoreID persona + role family; links credential to the KoreID | Deterministically derives a stable `K-…` KoreID and infers a TEC/ADM/GOV/OPS role family from roles + email (raw email never logged) |
| **KoreHQ** (executive command centre) | `korehq.py` | `KOREHQ_URL` | POSTs an academy SITREP envelope (learners, credentials, attempts, top tracks, posture) | Buffers the SITREP in an in-memory ring so the dashboard feed stays fresh |
| **QU.E.S.T.** (operator readiness) | `quest.py` | `QUEST_URL` | POSTs a readiness attestation and merges the response | Derives a readiness tier (NONE/ORIENTED/OPERATOR/COMMANDER) locally; **`armed_go_live` is forced `false` on every attestation** — informational only, never a live GO-LIVE arming |
| **Symbolic** (sovereign seal) | `symbolic.py` | LICK key env (else dev key) | n/a (self-contained, stdlib only) | Mints a deterministic seal: `symbol_id`, glyph, base32 token, Bond-of-Honour line, LICK, and a self-contained SVG sigil; `verify_symbol()` recomputes the LICK |
| **AI/ML registry** (model governance) | `aiml.py` | `MLFLOW_TRACKING_URI` / Azure OpenAI endpoint | Tags the registry MLflow- or Foundry-backed | Returns the static sovereign default registry + transparent analytics/recommendations |
| **KoreLedger / KoreChain** (anchoring) | `anchor.py` | `KORECHAIN_URL` | Double-anchors the credential (ULL ref + remote chain ref), emits `chain_event`, `double_anchor=true` | Produces a deterministic local ULL anchor + LICK proof (`anchored=false`); `get_provenance()` returns source ? ULL anchor ? ledger proof |
| **Service Bus / fleet** (events) | `eventbus.py` | `AZURE_SERVICEBUS_CONNECTION_STRING` / `KORENET_SERVICEBUS_CONNECTION_STRING` | Publishes domain events to `korenet-academy-events`; heartbeats to `sentinel-events` (subject `agent.heartbeat`, agent `mcp-koreacademy`) | No-op returning `{"published": false, "reason": "no-connection"}` |

Doctrinally, the integration map projects the running platform onto the
constitutional axes of KN-WP-022/023/024: OneKore supplies the **KoreID
persona** and infers the **role family** (KN-WP-024 TEC/ADM/GOV/OPS);
KorePassport and Symbolic externalise the credential as a verifiable, sealed
artefact; `anchor.py` realises the **double-anchored evidence** posture of
KN-WP-023 (source ? ULL anchor ? ledger proof); and QU.E.S.T. consumes earned
credentials as an *informational* readiness input without ever asserting
production entitlement.

---

## 6. Security & Sovereignty Posture

- **M365 SSO, all tenant users.** `korenet_auth.register_auth` layers mTLS
  client-cert headers, a KoreNet service key, JWT bearer (AAD RS256 / KoreNet
  HS256), and M365 OAuth (MSAL) session. `AUTH_ALLOW_ALL_M365_USERS=true`
  admits any tenant user; `@korenet.cloud` users are elevated to
  `admin`/`superadmin`/`portal_admin`. The Flask session signing key
  (`AUTH_SESSION_SECRET` / `KORENET_SIGNING_KEY` / `KORENET_JWT_SECRET`) is
  shared across replicas so OAuth state set by one pod verifies on another.
  `/health*` and `/metrics` bypass auth.
- **LICK anchoring.** Credentials, passport VCs, symbolic seals, and ULL/chain
  anchors are HMAC-SHA256 signed with the LICK key resolved in the uniform
  precedence `KORENET_LICK_HMAC_KEY` ? `UNIVERSAL_LICK_HMAC_KEY` ?
  `KORENET_SIGNING_KEY` ? non-secret dev fallback. Proofs sign a *stable
  signable core* that excludes timestamps and remote-merged fields, so a proof
  verifies identically before and after remote anchoring and is reproducible
  across processes.
- **No secrets / no PII.** Secrets are sourced from `korenet-secrets` /
  Key Vault and are never logged, echoed, or returned (the tutor logs status
  codes only). Adapters that must reference a learner do so by domain category
  (`onekore.py`), a non-reversible operator hash (`quest.py`), or an
  irreversible SHA-256 subject digest bound into the proof (`anchor.py`).
- **Fail-open for education reads, never for state/money.** This is the central
  doctrinal calibration of the online build: because the surface is
  *educational*, every remote dependency (model, database, chain, bus,
  identity, HQ, passport, QU.E.S.T.) degrades gracefully rather than erroring
  the learner. This is the deliberate inverse of the platform's fail-**closed**
  posture for payments and runbooks — and the adapters enforce the boundary:
  QU.E.S.T. attestations can never claim a live arming, and the platform issues
  no production entitlement.
- **Hardened runtime.** The pod runs as non-root, read-only root filesystem,
  all capabilities dropped, no privilege escalation, `RuntimeDefault` seccomp,
  with writable `emptyDir` mounts only for `/tmp` and `$HOME`. Ingress adds
  HSTS, `X-Frame-Options`, `X-Content-Type-Options`, and `Referrer-Policy`
  headers and forces TLS.

---

## 7. Observability & Monitoring

- **Structured logging.** `korenet_observability.KoreSovereignLogger` emits
  correlation-aware structured JSON; every module routes through guarded
  `_log_*` helpers that never raise and never emit secrets. Modules that import
  it lazily fall back to stdlib JSON logging when it is unavailable.
- **Business metrics.** `metrics.py` is a pure-stdlib, thread-safe Prometheus
  exposition surface in the `koreacademy_` namespace — `enrollments_total`,
  `exam_attempts_total`, `exams_passed_total`, `credentials_issued_total`
  (by track), `tutor_calls_total` (by mode), `anchors_total` (by result),
  plus `exam_pass_ratio` and `exam_score_average` gauges. It starts no server;
  the orchestrator merges its output at `/metrics/academy` alongside the
  generic `/metrics` endpoint.
- **Health probes.** `/health` and `/health/live` report liveness; `/health/ready`
  reports course and track counts. `k8s.yaml` wires startup, liveness, and
  readiness probes against these paths.
- **Event fabric + heartbeat.** `eventbus.py` publishes recognised domain
  events (`enrollment`, `exam.passed`, `exam.failed`, `credential.issued`,
  `credential.anchored`) to `korenet-academy-events` and an `agent.heartbeat`
  to `sentinel-events` for fleet topology/heartbeat consumption (agent id
  `mcp-koreacademy`). Publication is fail-open and never blocks the portal.
- **Monitoring pack.** A set of monitoring artifacts is provisioned under
  `Infrastructure/monitoring/` — `koreacademy-servicemonitor.yaml`,
  `koreacademy-prometheusrule.yaml`, `koreacademy-hpa.yaml`,
  `koreacademy-pdb.yaml`, and `koreacademy-networkpolicy.yaml` — to wire
  Prometheus scraping of the academy metrics, alerting rules, horizontal
  autoscaling, a pod disruption budget, and network isolation around the
  deployment.

---

## 8. CI/CD & Deployment

- **CI (`.github/workflows/koreacademy-ci.yml`).** Runs on pushes/PRs touching
  the service, curriculum build, tests, or the workflow itself. Four jobs:
  **Lint** (`black --check`, `isort --check-only --profile black`, advisory),
  **Import smoke** (imports every adjacent module; asserts the core
  `store`/`metrics`/`anchor` import, reports the rest), **Curriculum
  integrity** (runs the curriculum self-check and asserts the generator writes
  **0** new artefact files and leaves no uncommitted course changes — i.e. the
  catalogue is complete), and **Pytest** (runs `tests/test_koreacademy_modules.py`
  when present). Consistent with repository doctrine, this workflow is
  **CI-only**; GitHub Actions deploy is intentionally absent (deploy workflows
  are archived).
- **Container & deploy target.** The service is containerised
  (`Dockerfile`, `requirements.txt`) and published as
  `korenetsacr.azurecr.io/koreacademy`. `k8s.yaml` defines a 2-replica rolling
  Deployment (`maxUnavailable: 0`), a ClusterIP Service on port 8080, and an
  nginx Ingress for `academy.korenet.cloud`. TLS uses the GoDaddy wildcard
  full-chain secret `wildcardcloudcert-fullchain` (per platform doctrine
  cert-manager per-host issuance is forbidden on `*.korenet.cloud` hosts).
- **Identity & secrets.** The pod runs under the `koreacademy-sa` ServiceAccount
  with Azure Workload Identity; `AZURE_*` (M365 OAuth), the shared session
  signing key, the LICK key, and connection strings are sourced from
  `korenet-secrets` (`envFrom … optional: true`), never inlined.
- **Production rollout discipline.** Per repository operating orders, production
  KoreNet rollouts use Azure DevOps Pipelines with GitHub as the external
  source, or the documented `az login` fallback scripts; GitHub remains the
  source of record and CI surface for this service.

---

## 9. Known Limitations & Next Steps

- **Not a constitutional issuer.** The online portal issues *learning*
  credentials and produces evidence; it does not perform sovereign board-quorum
  issuance, the live laboratory-corridor assessment, or the runtime
  `EntitlementResolver` decision. Production entitlement remains gated by
  KN-WP-022/023/024.
- **Online course set vs. full catalogue.** The immediately examinable
  server-rendered set in `courses.py` is a compact subset across eight tracks;
  the full 65-unit institutional catalogue is served read-only via
  `catalogue_full.py`. Promoting all 65 units to fully examinable online units
  is the principal curriculum next step.
- **Anchor retention is process-local.** `anchor.py` retains issued anchors in
  an in-memory map for re-verification; durable anchor retention (and
  reconciliation against a real KoreChain) follows once `KORECHAIN_URL` is
  wired in production.
- **Monitoring pack scaffolding.** The `Infrastructure/monitoring/` artifacts
  are provisioned as the academy monitoring set; finalising concrete alert
  thresholds, scrape labels, and autoscaling targets is a follow-up.
- **Tutor model wiring.** The tutor runs offline-by-default; pointing it at a
  sovereign Foundry/Azure OpenAI deployment (and the MLflow registry view)
  upgrades it to `llm` mode with no code change.

---

## 10. References

- **KN-WP-022** — *Kore Academy — The KoreNet Certification Programme*
  (`docs/whitepapers/koreacademy.md`). The doctrinal parent: levels, tracks,
  examination architecture, board quorum, issuance/anchoring, runtime
  integration.
- **KN-WP-023** — *KoreNet Distributed Ledger Technology Certification
  (KoreChain-DLT)* (`docs/whitepapers/korechain-certification.md`). The ledger
  substrate axis and double-anchoring doctrine realised by `anchor.py`.
- **KN-WP-024** — *KoreNet Certification — Role Families*
  (`docs/whitepapers/korenet-certification-roles.md`). The TEC/ADM/GOV/OPS role
  axis inferred by the OneKore adapter.
- **Source of truth (running platform).** `services/koreacademy/` (portal,
  tutor, store, anchor, metrics, eventbus, integrations, `k8s.yaml`),
  `docs/whitepapers/build/courses/curriculum.py` (65-unit institutional
  curriculum), `services/koreacademy/data/curriculum_catalogue.json` (frozen
  catalogue), `Infrastructure/monitoring/koreacademy-*.yaml`, and
  `.github/workflows/koreacademy-ci.yml`.

Where this paper and the running platform diverge, the platform is the
authority. This completion record is a faithful mirror of the online build it
documents, and its highest duty is to remain faithful to that mirror.

---

*End of completion record.*
