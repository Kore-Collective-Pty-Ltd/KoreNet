# Module Enrichment Queue (§13)

Incomplete modules enter a queue; no orphan modules in production resolutions.

## Spec → code map

| Spec element | Implementation |
|---|---|
| Enrichment queue table | `registry.module_enrichment_queue` — `Entities/EnrichmentEntities.cs` (`ModuleEnrichmentItemEntity`), `sql/039_enrichment_queue.sql` |
| Completeness evaluation | `Engines/ModuleCompletenessEngine.cs` — pure `MissingFields(entity)` / `CompletenessScore(entity)` (0–100) / `IsComplete(entity)` |
| Scan / lifecycle / orphan ops | `Services/EnrichmentQueueService.cs` (`IScopedService`, auto-registered) |
| API surface | `Controllers/EnrichmentController.cs` |
| Resolution hook | `CapabilityResolver.ResolutionResult.EnrichmentQueue` (existing) → `EnrichmentQueueService.RecordFromResolutionAsync(onboardingId, moduleKeys)` |
| Queue flagging in resolution | Existing: modules with `production_status = 'enrichment_queue'` land in `ResolutionResult.EnrichmentQueue` |

## Required fields (§13)

`ModuleCompletenessEngine` checks these against `ModuleCatalogEntity`:

| Spec field | Entity field | Missing when |
|---|---|---|
| `description` | `Description` | empty/whitespace |
| `owner` | `Owner` | empty/whitespace |
| `version` | `Version` | empty/whitespace |
| `mssqlRequirements` | `RequiresMssql` + `InfrastructureJson` | `RequiresMssql=true` and `InfrastructureJson` is not a non-empty JSON array |
| `dependencies` | `DependenciesJson` | not a well-formed JSON array (empty `[]` counts as declared) |
| `apis` | `ApisJson` | not a non-empty JSON array |
| `roles` | `RolesJson` | not a non-empty JSON array |
| `jurisdiction` | `JurisdictionsJson` | not a non-empty JSON array |
| `entityTypes` | `EntityKindsJson` | not a non-empty JSON array |
| `securityLevel` | `SecurityLevel` | empty/whitespace |
| `complianceRequirements` | `ComplianceJson` | not a non-empty JSON array |
| `training` | `TrainingJson` | not a non-empty JSON array |
| `productionStatus` | `ProductionStatus` | empty or still `enrichment_queue` |

`CompletenessScore` = populated share of the 13 fields × 100.

## Item states

`QUEUED → ENRICHING → RESOLVED | WAIVED`. Open = QUEUED|ENRICHING (filtered
unique index `UX_enrichment_open` enforces one open item per module key).
Terminal states cannot change — transitions fail closed with
`InvalidOperationException`.

## API

| Route | Handler |
|---|---|
| `GET api/modules/enrichment-queue?state=` | `QueueAsync(state?)` |
| `POST api/modules/enrichment-queue/scan` | `ScanAsync(actor)` — upserts QUEUED items for incomplete modules, RESOLVED for now-complete, WAIVED for deprecated; audits `EnrichmentScanComplete {scanned, queued, resolved, waived}` |
| `POST api/modules/enrichment-queue/{id}/enriching` | `EnrichingAsync` |
| `POST api/modules/enrichment-queue/{id}/resolve` | `ResolveAsync(notes)` |
| `POST api/modules/enrichment-queue/{id}/waive` | `WaiveAsync(notes)` |
| `GET api/modules/orphans` | `OrphansAsync()` |

Actor via `X-Kore-Actor` header (default `anonymous`). All mutations audited
through `AuditFabric` under `ENR-*` correlation ids; resolution-detected items
chain onto the onboarding's audit stream (`onboarding_id` populated).

## Orphan detection (fail-closed)

`OrphansAsync` reports every capability whose `ModuleKeysJson` resolves to
**zero production-active modules** (`production_status` ∈ `validated`,
`production`). Each entry splits declared keys into `missingModules` (absent
from the catalogue) and `inactiveModules` (present but `enrichment_queue` or
`deprecated`). `Ok=false` plus an `EnrichmentOrphansDetected` audit event —
the signal is surfaced, never silently dropped.
