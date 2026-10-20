# Change Management + Rollback (§40, §41)

Spec-to-code map for the governed change pipeline and rollback feature.

## Spec pipeline → code

| §40 step | Implementation |
|---|---|
| REQUEST CHANGE | `ChangeManagementService.RequestChangeAsync` — persists `ChangeRequestEntity` (`dsm.change_requests`) with ticket, reason, major flag and merge-patch. |
| POLICY | Phase `"change"` evaluated via `OnboardingService.EvaluatePolicyAsync` + `PolicyContext` (internal, same assembly). Context carries `environment`, `databases.topology`, `change.major`, `change.ticket`. Blocking verdicts (`DENY`, `REQUIRE_REMEDIATION`) persist state `BLOCKED` and throw — fail closed. `REQUIRE_APPROVAL` (e.g. seeded `production-change-approved-dsm`) is recorded in `policy_json` and enforced downstream by the DSM approval chain. |
| DSM vNEXT | `DsmService.NewVersionAsync` — hash-chained derived manifest (`SupersedesDsmId`, `PreviousHash`, `ChangeTicket`/`ChangeReason`). Terminal base states (`SUPERSEDED`, `ARCHIVED`, `FAILED`, `ROLLED_BACK`) are rejected before policy runs. |
| DIFF | `DsmService.DiffAsync` — ADD/CHANGE/REMOVE entries serialized into `change_requests.diff_json` for the approval gate. |
| APPROVAL / PLAN / APPLY / VERIFY | The new DSM traverses the normal lifecycle on `DsmService` (validate → approve → plan → apply). `RefreshStateAsync` re-derives the change request state from the linked DSM: `APPROVED→APPROVED`, `PLANNED→PLANNED`, `APPLYING/APPLIED→APPLIED`, `VERIFIED/ACTIVE→VERIFIED`, `FAILED→REJECTED`, `ROLLED_BACK/SUPERSEDED/ARCHIVED→CLOSED`. Terminal change states (`BLOCKED`, `REJECTED`, `CLOSED`) never reopen. |

## Rollback (§41)

| Step | Implementation |
|---|---|
| Generate | `GenerateRollbackPlanAsync(planId)` loads the provisioning plan + its DSM + the superseded target DSM (`SupersedesDsmId`). Persists `RollbackPlanEntity` (`dsm.rollback_plans`) with `plan_json`: `{ targetDsmId, targetHash, targetVersion, sourcePlanId, sourceDsmId, sourceHash, requiresApproval: true, mssqlBackupRefs[], reverseItems[] }`. `reverseItems` is the forward item list in reverse order with inverted actions (`create→remove`, `remove→create`, `change→restore`) carrying each item's rollback instruction. `mssqlBackupRefs` are the database names from the manifest `databases` section (PITR/backup must exist before destructive reversal). |
| Execute | `ExecuteRollbackAsync(rollbackPlanId)` — requires rollback plan `PLANNED` and source plan `APPLIED`. Marks plan `EXECUTING` (persisted first, so an interrupted run leaves an honest marker), then `DsmService.TransitionDsmAsync` drives `APPLYING|APPLIED|VERIFIED → ROLLBACK_REQUIRED → ROLLED_BACK`. Plan and rollback plan land `ROLLED_BACK`; `RollbackExecuted` is audited. On failure the plan is marked `FAILED` and audited before rethrow. |
| Non-resurrection | The superseded target DSM is a rollback *reference*, not a reactivation target — the DSM FSM only permits `SUPERSEDED→ARCHIVED`, and this service never writes to it. |

## Files

- `Entities/ChangeEntities.cs` — `RollbackPlanEntity` + `RollbackPlanEntityConfiguration` (`IEntityTypeConfiguration<T>`, picked up by `ApplyConfigurationsFromAssembly`; accessed via `_db.Set<T>()`).
- `Services/ChangeManagementService.cs` — `IScopedService` (auto-registered scoped).
- `Controllers/ChangeManagementController.cs` — routes below.
- `sql/021_change_rollback.sql` — `dsm.change_requests` + `dsm.rollback_plans` DDL.
- `UniversalOnboarding.Module.Tests/ChangeManagementTests.cs` — request/diff, blocked policy, rollback plan, execute.

## API

- `POST api/changes` `{onboardingId, baseDsmId, patch, ticket, reason, major}` — request a governed change.
- `GET  api/changes/{id}` — one change request.
- `GET  api/changes?onboardingId=` — change history.
- `POST api/changes/refresh/{id}` — re-derive state from linked DSM.
- `POST api/dsm/plans/{planId}/rollback-plan` — generate reversal prescription.
- `POST api/dsm/rollback/{rollbackPlanId}/execute` — execute rollback.

Actor via `X-Kore-Actor` header; every material state change is audited through `AuditFabric` with the onboarding's correlation id.
