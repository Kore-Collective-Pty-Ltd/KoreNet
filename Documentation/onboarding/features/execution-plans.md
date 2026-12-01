# Execution Plans — DR / Blue-Green / Rehearsal (§42–§43)

Governed runbook artifacts derived deterministically from a DSM: ordered,
gated, evidenced steps handed to the Sovereign Control Plane. This is the
handoff boundary — plans sequence and prove execution; they never mutate
infrastructure.

## Spec → code map

| Concern | File |
|---|---|
| Generate/approve/advance + rollback arming | `Services/ExecutionPlanService.cs` (`IScopedService`) |
| `ops.execution_plans` + `ops.execution_plan_steps` | `Entities/ExecutionPlanEntities.cs` |
| REST surface `api/execution-plans/*` | `Controllers/ExecutionPlanController.cs` |
| MSSQL schema | `sql/048_execution_plans.sql` |
| Tests | `UniversalOnboarding.Module.Tests/ExecutionPlanTests.cs` |

## Modes

- **blue-green** — schema → modules → eventing → rollback-point →
  traffic switch → drift verify → auto-rollback step.
- **disaster-recovery** — identity → network → MSSQL restore → modules →
  eventing → rollback-point → DR cutover → verify → rollback.
- **rehearsal** — DR ordering minus the cutover switch.

## Semantics

- Steps advance strictly in `seq` order; approval is required before any
  step runs; evidence-gated steps refuse completion without `evidenceRef`.
- A `FAILED` step arms `ROLLING_BACK`: non-rollback steps skip, the
  rollback-point + rollback steps remain runnable (still in order), and
  completing them lands `ROLLED_BACK`.
- Every generate/approve/advance is audit-logged under the plan's
  `EXP-` correlation id.
