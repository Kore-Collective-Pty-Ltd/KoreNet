# Existing System Discovery & Gap Report (§65)

Classification: EXISTING | PARTIAL | MISSING | DUPLICATED | DEPRECATED | BROKEN | UNWIRED | MIGRATION_REQUIRED

## What already exists

| Component | Status | Notes |
|---|---|---|
| `Fabric.Data/Entities/UnifiedOnboarding` (OnboardingCase, state events, approvals, artifacts, tasks) | EXISTING — MIGRATION_REQUIRED | Solid model; persisted on Npgsql today |
| `BankOnboarding.Module` + `KoreNet.API/Services/BankOnboarding/*` | EXISTING | Deep bank flow incl. LICK, sovereign signoff, secure docs |
| `Fabric.Data/Entities/NationOnboarding` (Country/Kingdom applications) | EXISTING | Covers §16–§17 capture |
| `KoreNet.API/Controllers`: OnboardingController, BankOnboarding*, NationOnboarding, EntityOnboarding, PartnerOnboarding, TenantProvisioning, InvestecOnboarding | EXISTING | Many channels already implemented |
| `KoreNet.API/Services/CorePlatform/ModuleRegistryService` | PARTIAL | Runtime module heartbeat registry — not the §13 catalogue registry (different concern) |
| `estate/korenet_module_registry.json` | EXISTING | Large static inventory; candidate seed source for §13 enrichment |
| `KoreNet.Common/Persistence/KoreDb.cs` | EXISTING | Provider abstraction: postgres default, sqlserver end-state. This is the migration vehicle |
| `src/KoreNet.Persistence.Postgres` | MIGRATION_REQUIRED | Entire project is PostgreSQL-targeted |
| `.buildctx-edge/korenet_infrastructure/onboarding` + bank/tenant onboarding services (Python) | EXISTING — DUPLICATED | Multiple onboarding implementations across Python services; consolidate per directive |

## What was MISSING — now delivered by `UniversalOnboarding.Module`

| Directive item | Delivered |
|---|---|
| Universal engine — one engine for all 8 kinds (§8) | `OnboardingService` + `OnboardingApplicationEntity` (kind enum covers all + REGULATOR, KORENATION_ENTITY) |
| §9 state machine (29 states) | `OnboardingStateMachine` + guarded transitions + state_events |
| Template Registry + inheritance + golden templates (§10, §37) | `registry.templates`, `TemplateResolver`, 7 golden templates seeded |
| Template catalogue §11 | ~85 templates across all six categories |
| Capability Registry above Module Registry (§12) | `registry.capabilities` + capability→module mapping |
| Module Registry w/ dependency graph + enrichment queue (§13) | `registry.modules`, `CapabilityResolver` (topo order, missing/incompatible/cycle detection) |
| Blueprint (§23) | `GenerateBlueprintAsync` |
| **DSM — korenet/v1 (§24–26)** | `DesiredStateManifest` model, `DsmEngine`, hash-chained `dsm.desired_state_manifests` (temporal) |
| DSM diff engine (§27) | `DsmDiffEngine` ADD/CHANGE/REMOVE/IMPACT |
| OSM (§28) | `ObservedStateManifest` + ingest API |
| Drift detection (§29) | `DriftEngine` + `drift_reports` + reconcile endpoint |
| Resource graph (§30) | `ResourceGraphBuilder` + `GET /api/graph/{id}` |
| Policy-as-code (§31) | `policy.policies`, `PolicyEngine`, §31 exemplar pack |
| Jurisdiction engine (§32) | `registry.jurisdiction_packs` (ZA, GB, KE, NG, AE, EU, GLOBAL) |
| Approval engine serial/parallel/threshold/quorum (§33) | `onboarding.approvals` + `dsm.dsm_approvals` + chain evaluation |
| PLAN→APPROVE→APPLY→VERIFY (§34–35) | `ProvisioningPlanner` + `PreflightEngine` + plan table |
| Control-plane handoff (§36) | `ApplyAsync`/`CompleteApplyAsync` seam |
| Cost/capacity model (§45) | cost_class/capacity_class on plans |
| Digital signing / hash chain (§47) | canonical JSON SHA-256 on manifests, plans, audit events |
| Master audit fabric (§57) | `audit.audit_events` append-only + per-onboarding hash chain |
| API-first §53 | all endpoints implemented |
| Configuration-as-data (§54) | templates/capabilities/modules/policies/jurisdictions all data-driven |

## What remains (follow-on work, honestly scoped)

| Item | Status | Notes |
|---|---|---|
| KoreNation Portal UX / SuperAdmin command centre UI | MISSING | `AdminPortal` + `services/admin-portal` exist; wire to this API |
| KoreID / KoreCRM / Kore Academy live integration | PARTIAL | Declared as DSM capabilities + adapter modules; live service calls are integration seams |
| Azure Functions / Logic Apps / durable workflow host | PARTIAL | State machine is in-process; external orchestration is a seam |
| Document Factory output artefacts (PDFs, certificates) | PARTIAL | section modelled; generation service exists elsewhere in estate — wire-up needed |
| Bulk onboarding (CSV/API, §63) | MISSING | engine supports it; bulk endpoint + validators needed |
| Evidence Pack generator (§58) | PARTIAL | audit + manifests provide inputs; pack assembly service needed |
| Blue/green + DR orchestration (§42–43) | MISSING | plan model carries the data; execution is control-plane side |
| Safe decommissioning flow (§44) | MISSING | states exist (TERMINATED→ARCHIVED); offboarding workflow needed |
| AI concierge (§60) | MISSING | recommend endpoint exists; conversational layer separate |
| Event Bus publication of §51 events | PARTIAL | topic declared in DSM; live publisher adapter needed |
| Migration of existing onboarding stores to MSSQL | MIGRATION_REQUIRED | see mssql-migration-assessment.md |
| E2E/DR/backup-restore test suites against real Azure SQL | PARTIAL | unit + service tests done; live-Azure suites pending environment |

## Verification

- `dotnet build UniversalOnboarding.Module` — clean.
- `dotnet test UniversalOnboarding.Module.Tests` — 64/64 pass, including a
  full lifecycle E2E: initiate → submit → approve → template → blueprint →
  DSM → validate → approve → plan → apply → OSM → IN_SYNC → ACTIVE.
