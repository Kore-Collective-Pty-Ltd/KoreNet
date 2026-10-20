# Universal Onboarding & Desired State Factory — Architecture

> Implementation: `UniversalOnboarding.Module/` + `UniversalOnboarding.Module.Tests/`
> Data standard: **Microsoft SQL Server / Azure SQL only** — the module has no
> PostgreSQL reference, direct or transitive.

## 1. Control model (§5)

```
USER INTENT
→ ONBOARDING        (one engine, eight kinds, every entry channel)
→ TEMPLATE          (inheritance-resolved catalogue)
→ CAPABILITIES      (capability registry — what KoreNet can do)
→ MODULE RESOLUTION (dependency graph, no orphans, enrichment queue)
→ POLICY / COMPLIANCE / RISK   (policy-as-code, jurisdiction packs)
→ BLUEPRINT         (human-readable target architecture)
→ DESIRED STATE MANIFEST (korenet/v1, hash-chained)
→ APPROVAL          (serial / parallel / threshold / quorum chains)
→ PLAN              (provisioning plan + pre-flight)
→ SOVEREIGN CONTROL PLANE  (apply handoff)
→ PROVISION → VALIDATE → OBSERVED STATE
→ RECONCILE (DSM ↔ OSM drift) → ACTIVATE → MONITOR → AUDIT
```

No portal form, admin action or workflow provisions material production
infrastructure outside the DSM path — `apply` requires an APPROVED DSM, a
generated plan and a passing pre-flight.

## 2. Persistence (MSSQL-only)

`Data/OnboardingDbContext` — EF Core `UseSqlServer`, fail-closed without a
SQL Server connection string. Canonical DDL: `sql/001_universal_onboarding_mssql.sql`.

| Schema | Tables |
|---|---|
| `registry` | templates, capabilities, modules, jurisdiction_packs |
| `policy` | policies (versioned policy-as-code) |
| `onboarding` | applications (temporal), state_events, approvals |
| `dsm` | desired_state_manifests (temporal), dsm_approvals, provisioning_plans, observed_state_manifests, drift_reports |
| `audit` | audit_events (append-only, hash-chained) |

Standards applied: `uniqueidentifier` PKs, `datetime2` UTC, `nvarchar`,
`rowversion` optimistic concurrency, unique + check constraints, temporal
tables on `applications` and `desired_state_manifests`, idempotency keys,
correlation IDs throughout. `databases.engine` is additionally guarded by a
`CHECK (JSON_VALUE(manifest_json,'$.databases.engine') IN ('MSSQL','mssql'))`
constraint — a non-MSSQL DSM cannot be persisted.

## 3. Engines (pure, deterministic, unit-tested)

| Engine | Responsibility |
|---|---|
| `OnboardingStateMachine` | §9 lifecycle — 29 states, guarded transitions |
| `DsmStateMachine` | §25 lifecycle — DRAFT → GENERATED → … → ACTIVE + terminal states |
| `TemplateResolver` | §10 inheritance: GLOBAL BASE → INDUSTRY → JURISDICTION → ENTITY-TYPE → TENANT → CUSTOM; deep-merge; cycle + missing-parent fail-closed; §14 recommendation wizard |
| `CapabilityResolver` | §12–13 capability→module map, dependency closure, topological order, incompatibles, enrichment-queue flagging |
| `DsmEngine` | §24 manifest composition, MSSQL validation, dedicated-topology database materialisation, semantic versioning |
| `DsmDiffEngine` | §27 ADD/CHANGE/REMOVE + impact (mssql, data, security, compliance, training, infrastructure, cost, downtime, dependencies) |
| `PolicyEngine` | §31 versioned rules `{all:[{path,op,value}]}` → ALLOW/DENY/REQUIRE_APPROVAL/REQUIRE_REMEDIATION; DENY outranks all |
| `ProvisioningPlanner` | §34 ordered plan — credentials → MSSQL → eventing → modules (dep order) → connectors → policies; cost/capacity class (§45); rollback plan (§41) |
| `PreflightEngine` | §35 gate — critical failures block apply |
| `DriftEngine` | §29 DSM ↔ OSM — missing/unexpected/version/schema/config/policy/integration drift, expired certificates, missing controls, unexpected endpoints |
| `ResourceGraphBuilder` | §30 Tenant → Capability → Module → Service → MSSQL → API → Topic → Connector → Identity → Policy |
| `DsmHasher` | canonical JSON + SHA-256; hash chains for manifests and audit events (§47) |

## 4. Services

- `OnboardingService` — initiate (generates Application/Onboarding/Candidate-Tenant/KoreID/Workflow/Correlation/Audit-Correlation IDs per §6), patch, submit, approval chains (§33), blueprint (§23).
- `DsmService` — generate → validate → approve → plan → apply → verify; vNext change management (§40) with hash-chained lineage (§26).
- `ObservedStateService` — OSM ingest, reconcile → drift report, resource graph.
- `AuditFabric` — §57 event capture: timestamp, actor, role, tenant, entity, action, prev/new state, correlation ID, DSM version + hash, approvals, evidence refs; append-only hash chain.
- `RegistryQueryService` — registry reads.
- `CatalogueSeedService` — idempotent upsert of the §11 template library (≈85 templates across all six categories incl. 7 golden), §12 capabilities, §13 modules, §32 jurisdiction packs, §31 policy pack.

## 5. API surface (§53)

```
POST   /api/onboarding                     GET  /api/onboarding/{id}
PATCH  /api/onboarding/{id}                GET  /api/onboarding (kind,state filters)
POST   /api/onboarding/{id}/submit         POST /api/onboarding/{id}/approve
POST   /api/onboarding/{id}/reject         POST /api/onboarding/{id}/template
POST   /api/onboarding/{id}/blueprint      GET  /api/onboarding/{id}/history
GET    /api/onboarding/recommend           POST /api/onboarding/{id}/advance
GET    /api/templates[/{key}]              GET  /api/capabilities
GET    /api/modules                        GET  /api/policies
GET    /api/jurisdictions
POST   /api/dsm/{onboardingId}/generate    POST /api/dsm/{dsmId}/validate
POST   /api/dsm/{dsmId}/approve            POST /api/dsm/{dsmId}/plan
POST   /api/dsm/plans/{planId}/apply       POST /api/dsm/plans/{planId}/complete
POST   /api/dsm/{dsmId}/version            GET  /api/dsm/{id}|/history|/diff
POST   /api/osm/{onboardingId}             GET  /api/osm/{id}
POST   /api/drift/{dsmId}/reconcile        GET  /api/drift/{id}
GET    /api/graph/{id}
```

Actor identity flows via `X-Kore-Actor` (fleet JWT terminates at ingress per the
quantum-sovereign posture). Every write emits audit events + canonical
lifecycle events (§51 topic `onboarding.lifecycle.v1` declared in every DSM).

## 6. Sovereign auto-remediation

Country/Kingdom/Regulator kinds and central-bank subtypes automatically resolve
to `dedicated` MSSQL topology before policy evaluation — the
`sovereign-dedicated-mssql` / `central-bank-dedicated-mssql` policies then
verify the outcome rather than blocking generation.

## 7. Testing

`UniversalOnboarding.Module.Tests` — 64 tests, all green:
state machines, template inheritance (merge/cycle/orphan), capability
resolution (closure/order/missing/enrichment), DSM compose+validate (MSSQL
guard), diff, policy precedence, planner ordering, pre-flight blocking,
drift detection, and a full E2E lifecycle test:
`BANK → APPROVED → BLUEPRINT → DSM → VALIDATED → APPROVED → PLANNED →
APPLYING → APPLIED → OSM → IN_SYNC → ACTIVE`.

## 8. Deliberate seams (control-plane handoff)

- `ApplyAsync` does not provision infrastructure — it validates gates and emits
  the auditable handoff the Sovereign Control Plane consumes; `CompleteApplyAsync`
  is the control-plane callback.
- `PreflightEngine` evaluates DSM-decidable checks; live Azure quota/DNS/secret
  adapters plug into `PreflightOptions`.
- OSM ingestion accepts `control_plane | discovery | manual` sources.
