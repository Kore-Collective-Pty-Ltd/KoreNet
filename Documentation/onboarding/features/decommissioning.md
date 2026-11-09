# Safe Decommissioning (§44) — Spec-to-Code Map

Governed offboard pipeline:

```
REQUEST OFFBOARD → IMPACT ANALYSIS → RETENTION CHECK → REGULATORY CHECK →
MSSQL BACKUP → APPROVAL → REVOKE ACCESS → DEACTIVATE → ARCHIVE → DECOMMISSION
                          (REJECTED reachable only from AWAITING_APPROVAL)
```

| Spec element | Code |
|---|---|
| Case states + transition guard | `UniversalOnboarding.Module/Engines/DecommissioningStateMachine.cs` — `DecommissioningStateMachine` (`Guard`, `CanTransition`, `Next`) |
| Case entity | `Entities/LifecycleEntities.cs` — `DecommissioningCaseEntity` (pre-existing; `onboarding.decommissioning_cases`, `row_version`) — read-only per FEATURE_CONTRACT |
| Orchestration | `Services/DecommissioningService.cs` — `IScopedService` (auto-registered scoped by Program.cs assembly scan) |
| API | `Controllers/DecommissioningController.cs` — route prefix `api/offboard`, actor via `X-Kore-Actor` |
| DDL | `sql/020_decommissioning.sql` — `onboarding.decommissioning_cases` (temporal, check constraints, FK to `onboarding.applications.onboarding_id`) |
| Tests | `UniversalOnboarding.Module.Tests/DecommissionTests.cs` — InMemory EF, `CatalogueSeed` fixture |

## Stage mapping

| §44 step | Implementation |
|---|---|
| REQUEST OFFBOARD | `RequestAsync(onboardingId, reason, actor, backupRef?)` → case `REQUESTED`, `DecommissionRequested` audit. Idempotent: an open case (not `DECOMMISSIONED`/`REJECTED`) for the same onboarding is returned. |
| IMPACT ANALYSIS | Inline in `RequestAsync`: `DsmService.CurrentAsync` → `DsmEngine.Deserialize` → `ResourceGraphBuilder.Build` → summary JSON (`ImpactJson`): modules / services / MSSQL databases / connectors / identities / roles / apis / service-bus resources + graph node/edge counts and per-type node counts. |
| RETENTION CHECK | `AdvanceAsync` from `IMPACT_ANALYSIS`: `RegistryQueryService.GetJurisdictionAsync(jurisdiction)` (GLOBAL fallback; missing pack = fail closed) → `retention.years` vs application age → verdict `RETENTION_MET` or `ARCHIVE_AND_RETAIN` + `retainUntil` stored in `RetentionJson`. Non-blocking: decommission archives, never deletes. |
| REGULATORY CHECK | `AdvanceAsync` from `RETENTION_CHECK`: pack evidence (residency/privacy/sanctions) + `offboard`-phase policy evaluation via `OnboardingService.EvaluatePolicyAsync` → verdict `PASS`/`DENIED` in `RegulatoryJson`. Fail closed on missing pack or blocking policy (`DecommissionRegulatoryDenied` audit + throw). |
| MSSQL BACKUP | `AdvanceAsync` from `REGULATORY_CHECK` → `BACKUP_COMPLETE` requires a `backupRef` (caller-supplied or registered at request time); otherwise `InvalidOperationException`. |
| APPROVAL | `AdvanceAsync` from `BACKUP_COMPLETE` → `AWAITING_APPROVAL`. |
| REVOKE ACCESS → DEACTIVATE → ARCHIVE → DECOMMISSION | `ApproveAsync(caseId, approver, "APPROVED", reason)`: `OnboardingApprovalEntity` (`subject=offboard`), then auto-run: `REVOKING` (revoke list of DSM credentials/roles/connectors/service-bus audited as `DecommissionAccessRevoked`), `DEACTIVATED` (app `ACTIVE`→`TERMINATED` via `OnboardingService.TransitionAsync` + DSM → `ARCHIVED` via legal `DsmStateMachine` edges only: `ARCHIVED` direct, else `SUPERSEDED`/`ROLLED_BACK` chain), `ARCHIVED` (app `TERMINATED`→`ARCHIVED`), `DECOMMISSIONED` (`completed_at` set). |
| REJECT | `ApproveAsync(..., "REJECTED", reason)` → case `REJECTED`, `decided_by/decided_at` set; application and DSM untouched. |
| Audit | Every transition → `AuditFabric.LogAsync` under the application's `correlationId` (mandatory). App transitions also emit `onboarding.state_events` via `OnboardingService.TransitionAsync`. |

## API

| Route | Action |
|---|---|
| `POST api/offboard/{onboardingId}` `{reason, backupRef?}` | Create case + impact analysis |
| `POST api/offboard/{caseId}/advance` `{backupRef?}` | Drive next stage; backup stage blocks without a ref |
| `POST api/offboard/{caseId}/approve` `{decision, reason}` | `APPROVED` runs full teardown; `REJECTED` closes case |
| `GET api/offboard/{id}` | Case by guid; also accepts onboarding/tenant id → latest case |
| `GET api/offboard?onboardingId=&state=&take=` | List cases |

## Decisions

- **Correlation:** the case entity has no correlation column; all audit rows carry the application's `correlationId` (`entity_ref` = `case_id`).
- **Retention is non-blocking:** the pipeline archives rather than deletes; `ARCHIVE_AND_RETAIN` + `retainUntil` is the recorded obligation when data is younger than the jurisdiction window.
- **DSM archive:** only legal `DsmStateMachine` edges are used (`ARCHIVED` → `SUPERSEDED` → `ROLLED_BACK` chain search); DSMs in states with no path are left in place and audited (`DecommissionDsmArchiveSkipped`).
- **Fail closed:** missing jurisdiction pack (no key + no `GLOBAL`), missing backup evidence, blocking `offboard`-phase policies, or an application state that cannot reach `ARCHIVED`.
