# Workflow Host (§34–§36)

Durable workflow seam for the onboarding FSM. Two hosts behind one contract:
a real in-process host with MSSQL-backed durability, and an Azure Durable
Functions adapter that performs real HTTP orchestration calls.

## Spec → code map

| Concern | File |
|---|---|
| Host contract | `Services/Workflow/IWorkflowHost.cs` |
| In-process host (durable via checkpoint rows) | `Services/Workflow/InProcessWorkflowHost.cs` |
| Azure Durable Functions adapter | `Services/Workflow/DurableFunctionsWorkflowHost.cs` |
| Provider dispatch + unified surface | `Services/Workflow/WorkflowService.cs` (`IScopedService`) |
| `onboarding.workflow_runs` / `workflow_checkpoints` | `Entities/WorkflowEntities.cs` |
| REST surface `api/workflows/*` | `Controllers/WorkflowController.cs` |
| MSSQL schema | `sql/047_workflows.sql` |
| Tests | `UniversalOnboarding.Module.Tests/WorkflowTests.cs` |

## Durability contract (in-process host)

- A checkpoint row is written **before** each step executes — the run is
  reconstructible from `workflow_checkpoints` alone; `ReplayAsync` rebuilds
  `current_step` and run state from the log.
- Signals are `transition:<STATE>`; the host routes them through
  `OnboardingService.TransitionAsync`, so the §9 FSM guard applies — illegal
  signals fault the run and checkpoint `FAILED`.
- Reaching `ACTIVE` completes the run.

## Configuration

| Key | Default | Meaning |
|---|---|---|
| `WorkflowHost:Provider` | `inprocess` | `inprocess` \| `durable-functions`; unknown fails closed |
| `WorkflowHost:AzureFunctionsBaseUrl` | — | Functions host base URL (required for durable-functions) |
| `WorkflowHost:StarterFunctionName` | `OnboardingOrchestrator` | Orchestrator entry function |
| `WorkflowHost:TaskHubFunctionKey` | — | Optional `x-functions-key` auth |

The Azure adapter is a real client (start → POST orchestrator, signal →
raiseEvent webhook) — the orchestrator **definition** lives in the Azure
Functions estate, not this module.
