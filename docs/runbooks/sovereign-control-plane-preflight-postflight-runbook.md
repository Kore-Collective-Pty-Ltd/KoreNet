# Sovereign Control-Plane Preflight and Postflight Runbook

This runbook covers operator verification of the sovereign control-plane additions in KoreNet:

- `SovereignEnvelope`
- `ControlPlaneEvents`
- `FleetToolsClient`
- `KorePraetor.Module`
- `KoreAegis.Module`
- `KoreDiplomat.Module`
- `KoreVeritas.Module`
- `KoreOrchestrator.Module` preflight and postflight wiring
- Event Hub and Logic App sentinel automation assets

This document does not grant authority to execute payments, approve settlements, or bypass the repository confirmation gate for any state-changing runbook.

## Mandatory confirmation gate

Any state-changing runbook execution must use the exact repo-confirmed phrase:

`CONFIRM RUNBOOK EXECUTION: <runbookId>`

If the phrase does not match exactly, stop and reject execution.

## Scope

Use this runbook when validating that the sovereign control-plane implementation is present, wired, and ready for deployment or smoke testing.

Expected repo artifacts:

- Shared libraries under `SovereignEnvelope/`, `ControlPlaneEvents/`, and `FleetToolsClient/`
- Modules under `KorePraetor.Module/`, `KoreAegis.Module/`, `KoreDiplomat.Module/`, and `KoreVeritas.Module/`
- Orchestrator integration in `KoreOrchestrator.Module/`
- Infrastructure under `infra/bicep/` and `infra/logicapps/`
- Unit tests for all new enforcement surfaces

## Preflight checks

All preflight checks below are read-only.

1. Verify the orchestrator registers sovereign enforcement in startup.
2. Verify `KoreOrchestrator.Module.csproj` references `KorePraetor.Module`, `KoreAegis.Module`, and `KoreVeritas.Module`.
3. Verify `ControlPlaneEventTypes.OrchestratorStepBoundary` exists.
4. Verify all five test projects are present in `KoreNet.Solution.sln`.
5. Verify Logic App JSON workflows and Bicep files exist.

Suggested verification commands:

```powershell
Select-String -Path .\KoreOrchestrator.Module\Program.cs -Pattern 'AddSovereignEnvelope|AddControlPlaneEvents|AddFleetToolsClient|AddKoreOrchestratorServices'
Select-String -Path .\KoreOrchestrator.Module\KoreOrchestrator.Module.csproj -Pattern 'KorePraetor.Module|KoreAegis.Module|KoreVeritas.Module'
Select-String -Path .\ControlPlaneEvents\Models\ControlPlaneEvent.cs -Pattern 'OrchestratorStepBoundary'
Select-String -Path .\KoreNet.Solution.sln -Pattern 'SovereignEnvelope.Tests|KorePraetor.Module.Tests|KoreAegis.Module.Tests|KoreDiplomat.Module.Tests|KoreVeritas.Module.Tests'
Get-ChildItem .\infra\bicep\eventhub-control-plane.bicep, .\infra\bicep\logicapps-sentinel.bicep, .\infra\logicapps\la-*.json
```

Stop if any required artifact is missing.

## Behavior expectations

### Preflight

- Praetor blocks terminal duress states.
- Aegis blocks progression when settlement pause is active.
- Orchestrator publishes a control-plane boundary event for successful step transition.

### Postflight

- Veritas emits a VNO proof for successful completion.
- OmniView drift causes fail-closed behavior.
- Divergence proof behavior is available for drift conditions.

### Error handling

- Error paths publish through Fleet Tools before returning.
- Control-plane event publication remains in place for observable state changes.
- No secret, token, or approval value is hardcoded in source.

## Focused test validation

Run only the new unit test projects when a .NET SDK is available in the operator shell.

```powershell
dotnet test .\SovereignEnvelope.Tests\SovereignEnvelope.Tests.csproj
dotnet test .\KorePraetor.Module.Tests\KorePraetor.Module.Tests.csproj
dotnet test .\KoreAegis.Module.Tests\KoreAegis.Module.Tests.csproj
dotnet test .\KoreDiplomat.Module.Tests\KoreDiplomat.Module.Tests.csproj
dotnet test .\KoreVeritas.Module.Tests\KoreVeritas.Module.Tests.csproj
```

If `dotnet` is unavailable in the current shell, use a build agent or developer shell that has the .NET SDK installed. Do not treat missing local tooling as a product failure.

## Deployment handoff

Deployment is outside the scope of this runbook unless the human operator explicitly confirms the state-changing runbook to execute.
*(mandatory: AGENTS.md confirmation gate — a deploy is a separate governed
runbook with its own phrase; role: authorized operator; resume automation:
never.)*

Typical gated next steps are:

1. Build and publish the new module images.
2. Deploy or sync Helm charts into the target namespace.
3. Apply Bicep for Event Hub and Logic App assets.
4. Run namespace health and ingress checks.
5. Perform `/health` smoke tests on the new modules.

## Exit criteria

The sovereign control-plane addition is ready when all conditions below are true:

1. All required repo artifacts are present.
2. Orchestrator wiring references the sovereign libraries and services.
3. The solution includes all five new test projects.
4. Infrastructure files for Event Hub and Logic Apps are present.
5. Focused tests pass in an environment with the .NET SDK available.

If any check fails, stop and remediate before any rollout.