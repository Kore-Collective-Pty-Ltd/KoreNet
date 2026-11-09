# Impact Analysis — DSM Diff Enrichment (§27)

Read-only enrichment of the §27 DSM diff. Every `ADD | CHANGE | REMOVE`
entry produced by `DsmDiffEngine` is scored across nine impact dimensions so
approvers, the change-management pipeline (§40) and the control plane can
gate on real consequences instead of raw JSON deltas.

## Spec → code map

| Concern | Code |
|---|---|
| Pure enrichment rules (path-prefix → dimensions, severity, rollback risk, rationale) | `UniversalOnboarding.Module/Engines/ImpactAnalysisEngine.cs` |
| Report/entry DTOs (`ImpactEntry`, `ImpactDimensions`, `ImpactSummary`, `ImpactReport`) | same file (DTO convention per `DsmComposeRequest` in `DsmEngine.cs`) |
| Orchestration — diff + manifest deserialisation + audit | `UniversalOnboarding.Module/Services/ImpactAnalysisService.cs` |
| REST surface | `UniversalOnboarding.Module/Controllers/ImpactAnalysisController.cs` |
| Schema | `UniversalOnboarding.Module/sql/041_impact.sql` (comment-only — no persistence by design) |
| Tests | `UniversalOnboarding.Module.Tests/ImpactAnalysisTests.cs` |

## Dimensions

| Dimension | Vocabulary |
|---|---|
| `mssql` | `none · schema_change · new_database · topology_change` |
| `data` | `none · migration_required · retention_impact · data_loss_risk` |
| `security` | `none · role_change · permission_change · exposure_risk` |
| `compliance` | `none · policy_change · jurisdiction_impact · certification_required` |
| `training` | `none · new_courses` |
| `infrastructure` | `none · new_resource · removed_resource · config_change` |
| `cost` | `none · increase · decrease` |
| `downtime` | `none · brief · maintenance_window · blue_green_required` |
| `dependencies` | affected module/service keys — reverse `config.requires` closure |

Severity: `low | medium | high | critical`. Rollback risk: `low | medium | high | critical` (topology/engine change → `critical`).

## Key rules

- `databases.topology` / `databases.engine` change → `critical` +
  `blue_green_required` + `certification_required`.
- `databases.resources` → `new_database` (add) / `schema_change` +
  `migration_required` + `maintenance_window` (change) / `schema_change` +
  `data_loss_risk` (remove).
- `modules` add/remove → `new_resource`/`removed_resource` + `cost` ± +
  dependency closure: modules requiring the changed module via
  `config.requires` (transitive). `requiresMssql` modules additionally flag
  `mssql`/`data`.
- `roles` → `role_change` + `policy_change`; `policies`/`approvals` →
  `permission_change` + `policy_change`; `credentials`/`security` removes →
  `exposure_risk`; `compliance`/`riskControls` removes →
  `certification_required`; `training` → `new_courses`;
  `eventing|apis|connectors` → infrastructure + dependencies.

## API

- `GET api/dsm/diff/impact?from={guid}&to={guid}` → `{ summary, entries }`
- `GET api/changes/{id}/impact` → same report for a `ChangeRequestEntity`'s
  `base_dsm_id` → `new_dsm_id` pair (§40); fails closed (`InvalidOperationException`)
  when the change request has no derived DSM yet.

## Summary

`summary = { total, critical, high, medium, low,
requiresMaintenanceWindow, blueGreenRecommended, approvalRequired }` —
`approvalRequired` when any entry is `high`/`critical`.

## Audit

Every analysis appends `ImpactAnalyzed` to `audit.audit_events` with counts
and flags only — the full report is never persisted (fail closed, no
schema). Actor from `X-Kore-Actor`.
