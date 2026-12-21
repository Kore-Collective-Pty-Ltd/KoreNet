# Runbook Module Interface (Modules + Orchestrators)

## What was added

A shared contract project was introduced at:

- `src/modules/KoreNet.Runbooks.Abstractions/`

It provides canonical runbook interaction models:

- `RunbookInteractionContext`
- `RunbookDefinitionContract`
- `RunbookExecutionContract`
- `RunbookExecutionResultContract`
- `IRunbookInteractionGateway`

It also provides ecosystem-wide integration and observability contracts:

- `EcosystemSystem`
- `IntegrationPosture`
- `ModuleValidationRecord`
- `MonitoringSignalContract`
- `CrossIntegrationRequest`
- `CrossIntegrationResult`
- `IEcosystemIntegrationGateway`

And now includes canonical orchestrator contracts for the two requested orchestration planes:

- `IReconciliationRemediationOrchestrator`
  - `ReconciliationRemediationRequest`
  - `ReconciliationRemediationResult`
- `IEcosystemIntegratedOrchestrator`
  - `EcosystemOrchestrationRequest`
  - `EcosystemOrchestrationResult`

## Orchestrator integration

The following orchestrator contracts now accept a shared runbook context:

- `IReadinessOrchestrator`
- `IGenesisOrchestrator`
- `IVerificationOrchestrator`

Implementations updated:

- `ReadinessOrchestrator`
- `GenesisOrchestrator`
- `VerificationOrchestrator`

Each implementation now logs runbook interaction context (`CorrelationId`, `OperatorId`, `SourceOrchestrator`, `Severity`) when supplied.

## Why this helps

- Consistent runbook interaction envelope across modules
- Orchestrator-safe way to carry runbook metadata through execution flows
- Easier future adapter wiring to centralized runbook services (e.g., `KoreOps.Module` / MCP executor)
- Standardized cross-integration with key sovereign systems (`KoreRouter`, `KoreId`, `KoreOracle`, `KoreOrchestrator`, `KoreBridge`, `KoreChain`, `Blockchain`)
- Shared validation + monitoring contract for enterprise/military-grade observability posture

## Adoption pattern for other modules

1. Add project reference to `KoreNet.Runbooks.Abstractions` from the module `*.Core` project.
2. Update module orchestrator interface execute methods to accept optional `RunbookInteractionContext?`.
3. Pass context down to services that trigger or annotate runbook steps.
4. Implement/adapter-bind `IRunbookInteractionGateway` in module infrastructure where direct execution/listing is required.
5. For settlement exception closure workflows, implement `IReconciliationRemediationOrchestrator` in the module/application layer.
6. For cross-stack federation (KoreRouter/KoreId/KoreOracle/KoreOrchestrator/KoreBridge/KoreChain/Blockchain), implement `IEcosystemIntegratedOrchestrator` and bind to `IEcosystemIntegrationGateway`.

## Backward compatibility

- Existing callers remain valid due optional parameters.
- No mandatory runbook execution behavior was introduced; this change is contract-first.
