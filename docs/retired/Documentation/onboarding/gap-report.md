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
| Jurisdiction engine (§32) | `registry.jurisdiction_packs` — 38 packs (original corridor set + African corridors, GCC, EU members, Americas, APAC) |
| Approval engine serial/parallel/threshold/quorum/delegated (§33) | `onboarding.approvals` + `dsm.dsm_approvals` + `ApprovalEngine` chain modes (`sql/036`) |
| PLAN→APPROVE→APPLY→VERIFY (§34–35) | `ProvisioningPlanner` + `PreflightEngine` + plan table |
| Control-plane handoff (§36) | `ApplyAsync`/`CompleteApplyAsync` seam |
| Change management + rollback (§40–41) | `ChangeManagementService`, DSM `NewVersionAsync`, rollback plans (`sql/021`) |
| DR / reconstruction bundle (§42) | `ResilienceService` reconstruction bundle + DR classes (`sql/031`) |
| Safe decommissioning (§44) | `DecommissioningStateMachine` + `DecommissioningService` (`sql/020`) |
| Cost/capacity/blue-green model (§45–46) | cost_class/capacity_class on plans + `CostCapacityEngine` |
| Digital signing / hash chain (§47) | canonical JSON SHA-256 on manifests, plans, audit events; signed `DocumentFactoryService` |
| Kore Academy gating (§50) | `AcademyService` + curriculum engine; outstanding training blocks activation (`sql/032`) |
| Lifecycle event outbox (§51) | `LifecycleEvents` canonical vocabulary + `LifecycleEventService` FIFO claim (`sql/024`) |
| Beneficiary validation + dedupe (§22) | `BeneficiaryService` + `BeneficiaryRulesEngine` (`sql/025`) |
| Vendor onboarding + tiers/KYV (§19) | `VendorService` + `VendorAssessmentEngine` tier matrix (`sql/026`) |
| Relationship graph (§48) | `RelationshipGraphService` + edges (`sql/027`) |
| Sovereign hierarchy (§16–17) | `SovereignOnboardingService` auto-creates child applications (`sql/028`) |
| Bank profile + provenance (§18) | `BankProfileService` + provenance ledger (`sql/029`) |
| User onboarding + RBAC/SoD (§15) | `UserOnboardingService` + `UserAccessEngine` (`sql/030`) |
| Schema registry (§55) | `SchemaRegistryService` — canonical schemas + instance validation (`sql/033`) |
| Operational registries (§56) | `OperationalRegistryService` — notifications, certs, roles, permissions… (`sql/034`) |
| Command centre queries (§54) | `CommandCentreService` — funnel, SLA, risk, drift, backlog (`sql/035`) |
| Audit query + hash-chain verify (§57) | `AuditQueryService` — trail, coverage, per-onboarding chain verification (`sql/037`) |
| Template certification + upgrade preview | `TemplateCertificationService` + audit engine (`sql/038`) |
| Module enrichment queue (§13) | `EnrichmentQueueService` (`sql/039`) |
| Discovery wizard (§14) | `DiscoveryWizardService`/`Engine`/`Controller` — 4 modes, compare, clone, import |
| DSM impact analysis | `ImpactAnalysisService` (`sql/041`) |
| Credential policy/factory (§46) | `CredentialFactoryService` + `CredentialPolicyEngine` (`sql/042`) |
| Form schemas — configuration-as-data (§54) | `FormSchemaService` + validation (`sql/043`) |
| Evidence packs + document factory (§58) | `EvidencePackService` + `DocumentFactoryService` — hash-verified packs, signed/versioned documents (`sql/023`) |
| Bulk onboarding (§63) | `BulkOnboardingService` — CSV batch → per-row standard initiation (`sql/022`) |
| MSSQL migration validation | `Tools/mssql-migration/` — manifest-driven count/schema validator + rollback template |
| Master audit fabric (§57) | `audit.audit_events` append-only + per-onboarding hash chain |
| API-first §53 | all endpoints implemented |
| Configuration-as-data (§54) | templates/capabilities/modules/policies/jurisdictions/form-schemas all data-driven |
| §51 event transport | `IEventTransport` + `ServiceBusEventTransport` (`Azure.Messaging.ServiceBus`) + `OutboxPublisherService` hosted worker — FIFO claim → publish → mark/reset/dead-letter (`sql/044`) |
| KoreID / KoreCRM / Academy gateways | real HTTP gateways, journaled to `audit.integration_calls`, fail-closed unconfigured (`sql/045`) |
| Binary PDF artifacts | dependency-free PDF 1.4 writer + `onboarding.document_artifacts` + `api/documents/*` — deterministic bytes, SHA-256 verified (`sql/046`) |
| Durable workflow host | `IWorkflowHost` + in-process host (checkpoint durability, signal→FSM, replay) + Azure Durable Functions adapter (`sql/047`) |
| DR / blue-green execution plans | `ops.execution_plans` + ordered steps, approval-gated advance, rollback-point arming (`sql/048`) |
| Postgres→MSSQL data cutover | `Tools/mssql-migration/cutover.py` — plan/run (dry-run default)/verify/rollback-sql, journaled + resume-safe |
| Portal surfaces | `AdminPortal`: `onboardingClient` + Onboarding Command Centre + Discovery Wizard hubs wired into dashboards/routes |

## What remains (follow-on work, honestly scoped)

| Item | Status | Notes |
|---|---|---|
| AI concierge (§60) | MISSING | `api/discovery/*` recommend/compare surfaces exist; conversational layer is a separate product |
| Live KoreID/CRM/Academy **environments** | PARTIAL | gateways + journal delivered; endpoint URLs are env config — verified against live services when provisioned |
| Live Service Bus **namespace** | PARTIAL | `ServiceBusEventTransport` is a real SDK client; E2E publish verified when namespace configured (`ServiceBus:ConnectionString`/`FullyQualifiedNamespace` + topic) |
| Durable Functions **orchestrator code** | PARTIAL | adapter performs real HTTP start/signal; the orchestrator *definition* lives in the Azure Functions estate |
| Live execution of DR/blue-green plans | PARTIAL | plans are governed runbook artifacts; step *execution* is the Sovereign Control Plane's authority by design |
| E2E/DR/backup-restore suites against real Azure SQL | PARTIAL | unit + service tests done; live-Azure suites pending environment |

## Verification

- `dotnet build UniversalOnboarding.Module` — clean.
- `dotnet test UniversalOnboarding.Module.Tests` — **360/360 pass**, including
  the full lifecycle E2E: initiate → submit → approve → template → blueprint →
  DSM → validate → approve → plan → apply → OSM → IN_SYNC → ACTIVE (in-sync
  reconcile now walks the application through the post-provisioning pipeline
  to ACTIVE, holding at TRAINING while Academy assignments are outstanding).
