# ADR-2026-05-11: Sovereign Control-Plane Modules and Orchestrator Enforcement

## Status

Accepted

## Date

2026-05-11

## Context

KoreNet needed sovereign control-plane enforcement without restructuring the existing repository. The requested capability set introduced four domain modules, three shared libraries, an orchestrator preflight and postflight chain, Event Hub and Logic App infrastructure, and unit tests for the new enforcement surfaces.

The design constraints were:

- Preserve the current repo layout and solution shape.
- Fail closed on financially material operations.
- Require evidence and signed authority for sovereign actions.
- Publish control-plane events and error signals before returning from failure paths.
- Keep Event Hub mirroring fail-open while keeping settlement and policy enforcement fail-closed.
- Make the additions independently deployable through Helm and compatible with existing AKS and ArgoCD workflows.

## Decision

KoreNet adopts a sovereign control-plane architecture composed of the following additions.

### Shared libraries

- `SovereignEnvelope/` provides the canonical sovereign envelope contract, validation, HTTP middleware, and gRPC interceptor.
- `ControlPlaneEvents/` provides the typed control-plane event schema and publisher abstraction.
- `FleetToolsClient/` provides the KoreNet Tools client with retry behavior and mandatory `publishError` integration on error paths.

### Sovereign modules

- `KorePraetor.Module/` governs authority and duress state.
- `KoreAegis.Module/` computes deterministic liquidity triage and settlement pause decisions.
- `KoreDiplomat.Module/` manages inter-sovereign request intake and decision lifecycle.
- `KoreVeritas.Module/` emits VNO proofs and blocks final proof emission on OmniView drift.

### Orchestrator integration

`KoreOrchestrator.Module/` owns the enforcement sequence through `IOrchestratorPreflightService` and `OrchestratorPreflightService`.

Preflight sequence:

1. Praetor authority and terminal-duress gate.
2. Aegis settlement-pause gate.
3. Control-plane step-boundary event publication.

Postflight sequence:

1. Veritas proof emission.
2. Fail-closed handling of OmniView drift through divergence-proof behavior.

### Infrastructure

- `infra/bicep/eventhub-control-plane.bicep` provisions the control-plane Event Hub namespace and hub.
- `infra/bicep/logicapps-sentinel.bicep` provisions the Logic App Standard host, identity, RBAC, and four workflows.
- `infra/logicapps/` contains workflow definitions for `la-sentinel-halt`, `la-drift-breach`, `la-envelope-fail`, and `la-settlement-stall`.

### Tests

KoreNet adds focused unit tests for:

- Sovereign envelope validation.
- Praetor duress transitions.
- Aegis triage determinism.
- Diplomat request contracts.
- Veritas proof emission and drift blocking.

## Consequences

### Positive

- Sovereign enforcement is explicit, typed, and isolated from unrelated platform code.
- The orchestrator has a clear policy boundary before and after execution.
- Deterministic tests exist for the highest-risk control paths.
- The implementation stays compatible with the current repo structure and existing deployment surfaces.

### Trade-offs

- The orchestrator now has explicit compile-time dependencies on Praetor, Aegis, and Veritas model contracts.
- Additional infrastructure must be deployed to realize full control-plane automation.
- More control-plane event volume is expected and must be accounted for in downstream observability.

### Non-goals

- This ADR does not authorize direct payment, settlement, or ledger mutation from chat or automation.
- This ADR does not replace the runbook confirmation gate for any state-changing runbook execution.

## Operational notes

- State-changing operations remain gated by the exact confirmation phrase defined in repo policy.
- Error routing remains mandatory by category through the mapped Service Bus topics.
- Financially material flows remain fail-closed; observability mirroring remains fail-open where explicitly designed.