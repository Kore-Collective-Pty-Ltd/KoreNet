# Atomic Settlement Gap Audit

Date: 2026-04-25

## Conclusion

Atomic settlement was not implemented throughout the platform as one canonical, enforced primitive at the start of this audit. The core implementation gap has now been reduced: the inspected `KoreNet.API` atomic callers route through the canonical `AtomicSettlement.Module` service, and the canonical module now persists multi-leg settlement state.

What exists today is split across two parallel implementations:

1. `AtomicSettlement.Module` exposes a dedicated atomic-settlement service and controller.
2. `KoreNet.API` defines a separate `IAtomicSettlementService` and `AtomicSettlementService` with its own controller and workflow callers.

The primary remaining gaps have now been reduced further. Higher-level comprehensive settlement orchestration is now atomic-aware for atomic corridors, and the public API contract and published spec artifacts now reflect a canonical body-based atomic execution request with a legacy compatibility route.

## Caller Map

### Dedicated module path

- `AtomicSettlement.Module/Services/IAtomicSettlementService.cs`
- `AtomicSettlement.Module/Services/AtomicSettlementService.cs`
- `AtomicSettlement.Module/Controllers/AtomicSettlementController.cs`
- `AtomicSettlement.Module/Program.cs`

Observed behavior:

- Exposes atomic swap endpoints and multi-leg atomic settlement endpoints under `api/v1/atomic`.
- Implements `InitiateAtomicSettlementAsync` and `FinalizeSettlementAsync` against KoreChain endpoints.
- Is self-contained inside the standalone module.

Observed callers:

- No external C# callers were found invoking `AtomicSettlement.Module.Services.IAtomicSettlementService` outside the module itself.
- No repo-wide callers were found targeting the module route `api/v1/atomic`.

### API-local path used by workflows

- `KoreNet.API/Services/AtomicSettlementService.cs`
- `KoreNet.API/Controllers/AtomicSettlementController.cs`
- `KoreNet.API/Program.cs`

Observed registrations:

- `KoreNet.API/Program.cs` registers `KoreNet.API.Services.IAtomicSettlementService` to `KoreNet.API.Services.AtomicSettlementService`.

Observed callers:

- `KoreNet.API/Services/ClaimProcessingWorkflowService.cs`
- `KoreNet.API/Controllers/ArchitecturalWorkflowController.cs`
- `KoreNet.API/Controllers/AtomicSettlementController.cs`

Observed behavior before remediation:

- `ExecuteAtomicSettlementAsync(string settlementId, decimal obligeeAmount, decimal lenderAmount)` posts to `SETTLEMENT_RAIL_ENDPOINT/atomic`.
- The API-local service returns submission status, but it is not the same contract or lifecycle as the dedicated module.

Observed behavior after remediation:

- `ExecuteAtomicSettlementAsync(string settlementId, decimal obligeeAmount, decimal lenderAmount)` now delegates to `AtomicSettlement.Module.Services.IAtomicSettlementService`.
- Existing API callers keep their current interface, but the execution path now traverses the canonical atomic module rather than a separate rail-submission-only implementation.

## Findings

### 1. Two competing atomic-settlement implementations exist

Severity: High

Evidence:

- `AtomicSettlement.Module/Services/IAtomicSettlementService.cs`
- `KoreNet.API/Services/AtomicSettlementService.cs`

Impact:

- There is no single authoritative atomic-settlement contract.
- Different callers can experience different semantics depending on which surface they hit.
- Governance, audit, observability, and rollback semantics are fragmented.

### 2. The broader platform was wired to the API-local service, not the dedicated module

Severity: High

Evidence:

- `KoreNet.API/Program.cs` registers the API-local atomic settlement service.
- `KoreNet.API/Services/ClaimProcessingWorkflowService.cs` calls `_atomicSettlementService.ExecuteAtomicSettlementAsync(...)`.
- `KoreNet.API/Controllers/ArchitecturalWorkflowController.cs` calls `_atomicSettlementService.ExecuteAtomicSettlementAsync(...)`.

Status:

- Resolved for the inspected `KoreNet.API` callers by routing the API service through `AtomicSettlement.Module`.

### 3. The dedicated module did not persist multi-leg settlement state as documented

Severity: High

Documentation claim:

- `docs/whitepapers/atomicsettlement.md` states that `AtomicSettlement.Module/Services/AtomicSettlementService.cs` persists swap and settlement records through Fabric.Data.

Code reality:

- `AtomicSettlement.Module/Services/AtomicSettlementService.cs` persists atomic swaps through `POST {fabric}/entities` with `entity_type = "atomic_swap"`.
- The multi-leg settlement methods `InitiateAtomicSettlementAsync` and `FinalizeSettlementAsync` do not persist settlement records through Fabric.Data.
- Only audit events `AtomicSettlement.Initiated` and `AtomicSettlement.Finalized` were found.

Status:

- Resolved by persisting `atomic_settlement` records on initiation and updating them on finalization.

### 4. API-local atomic settlement was a rail submission wrapper, not a verified all-or-nothing orchestrator

Severity: High

Evidence:

- `KoreNet.API/Services/AtomicSettlementService.cs` posts a payload to `SETTLEMENT_RAIL_ENDPOINT/atomic`.
- The method returns statuses such as `SUBMITTED_TO_SETTLEMENT_RAIL`, `SETTLEMENT_RAIL_REJECTED`, and `SETTLEMENT_RAIL_CONNECTION_FAILED`.

Status:

- Resolved for the API atomic path by delegating to the canonical module.
- Non-atomic behavior may still exist in adjacent settlement services that do not use this path.

### 5. Higher-level settlement orchestration is not uniformly atomic

Severity: Medium

Evidence:

- `KoreNet.API/Services/SettlementOrchestrator.cs` processes ledger targets one by one and publishes ledger events independently.
- The same file can complete with partial errors and statuses like `completed_with_errors`.

Status:

- Partially resolved.
- `SettlementOrchestrator` now detects atomic corridors and fail-closes when canonical atomic initiation fails or a downstream ledger step fails during an atomic flow.
- Additional settlement services outside `SettlementOrchestrator` may still need the same pattern.

### 6. Route and operational-documentation drift exists

Severity: Medium

Evidence:

- `AtomicSettlement.Module/Controllers/AtomicSettlementController.cs` exposes routes under `api/v1/atomic`.
- `docs/whitepapers/atomicsettlement.md` documents `POST /v1/atomicsettlement/initiate`.
- `KoreNet.API/wwwroot/openapi.yaml` and multiple swagger artifacts document `/api/AtomicSettlement/*` endpoints.

Status:

- Partially resolved.
- The main API surface now uses a body-based canonical route at `/api/AtomicSettlement/atomic` and preserves the old query-string contract as `/api/AtomicSettlement/atomic/legacy`.
- Published OpenAPI artifacts were updated in the workspace copies that previously documented the legacy route shape.

## Practical Answer To "Is Atomic Settlement Implemented Throughout?"

Substantially more than before, but still not universally across every settlement path in the repository.

The repo now has a canonical atomic execution path for the inspected `KoreNet.API` atomic callers, but it is still not uniformly implemented throughout the entire system.

Specifically:

- The dedicated module is now the execution engine behind the inspected API atomic callers.
- The dedicated module’s settlement branch now persists durable settlement state.
- The inspected higher-order comprehensive settlement path is now atomic-aware.
- Some other settlement or transfer surfaces in the wider repo may still bypass the canonical atomic path.
- Documentation and route drift has been reduced on the main published API artifacts, but other secondary docs may still mention older entry points.

## Remediation Plan

### Phase 1. Canonicalize the atomic primitive

Required outcome:

- Pick one authoritative interface and one authoritative service.

Status:

- Implemented for the current API atomic path.

Concrete steps:

1. Define one shared contract for atomic settlement requests, results, and lifecycle states.
2. Make `KoreNet.API` depend on that contract instead of its private duplicate interface.
3. Replace direct business-workflow use of the API-local implementation with calls into the canonical atomic module.

### Phase 2. Complete the dedicated module’s settlement lifecycle

Status:

- Core persistence implemented for initiate and finalize transitions.

Concrete steps:

1. Persist `InitiateAtomicSettlementAsync` state into Fabric.Data with a real `atomic_settlement` entity.
2. Persist finalization, reversal, timeout, and failure transitions.
3. Add retrieval/query methods for settlement state and evidence reconstruction.
4. Ensure audit entries and persisted state share the same settlement identifier and lifecycle model.

### Phase 3. Rewire all workflow callers

Required outcome:

- Claims, architectural workflows, and other platform callers must traverse the same canonical atomic engine.

Priority callers identified in this audit:

1. `KoreNet.API/Services/ClaimProcessingWorkflowService.cs`
2. `KoreNet.API/Controllers/ArchitecturalWorkflowController.cs`
3. `KoreNet.API/Controllers/AtomicSettlementController.cs`

Status:

- Existing callers now route through the canonical module via the API facade.
- The public API route is now normalized to a body-based `AtomicSettlementExecutionRequest` while preserving a legacy compatibility route.

### Phase 4. Enforce platform-level atomic boundaries

Status:

- Implemented for `SettlementOrchestrator` on atomic corridors.

Concrete steps:

1. Identify flows in `SettlementOrchestrator` and adjacent services that should be atomic rather than best-effort.
2. Bind those flows to the canonical atomic envelope instead of independent ledger/event operations.
3. Fail closed on partial ledger progression when an atomic corridor is declared.

### Phase 5. Reconcile documentation and operational surfaces

Status:

- Main API spec artifacts updated for the normalized atomic route.
- Broader secondary documentation remains a follow-up cleanup item.

Concrete steps:

1. Update `docs/whitepapers/atomicsettlement.md` to match real persistence and route behavior, or bring code up to the documented state.
2. Remove stale or duplicate endpoint descriptions from swagger and generated artifacts.
3. Publish one canonical ingress path and one canonical health/readiness contract.

## Minimum Acceptance Criteria For "Implemented Throughout"

Atomic settlement should only be considered implemented throughout when all of the following are true:

1. One authoritative service owns the atomic lifecycle.
2. All platform callers use that service, directly or through a thin facade.
3. Atomic settlement state is durably persisted and replayable.
4. Finalize and rollback semantics are encoded in code, not only in docs.
5. Higher-level settlement orchestrators do not bypass the canonical atomic path for atomic corridors.
6. Documentation, swagger, routing, and deployment surfaces all point to the same implementation.

## Migration Status For This Remediation Slice

No new EF Core migration was added for the atomic-settlement remediation captured in this audit.

Evidence:

- The recent atomic changes were confined to service wiring, API request/response models, orchestration logic, and published OpenAPI artifacts.
- `Fabric.Data/Data/FabricDbContext.cs` was not changed as part of this remediation.
- `KoreNet.API/Data/KoreNetDbContext.cs` was not changed as part of this remediation.
- The canonical module persists `atomic_settlement` lifecycle state through the existing Fabric entity API surface rather than through a newly introduced EF entity or `DbSet`.

Validation note:

- A focused `dotnet ef migrations has-pending-model-changes` check was attempted for `FabricDbContext` and `KoreNetDbContext`, but `dotnet-ef` is not installed in the current environment, so CLI-based pending-model verification could not be completed here.
- Based on the inspected code paths and unchanged DbContext/model configuration surfaces, this remediation slice does not currently justify generating a new EF migration.