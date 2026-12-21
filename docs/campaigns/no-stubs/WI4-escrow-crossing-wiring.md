# WI4 — Escrow / atomic-settlement wiring into crossing execution

Code and tests only. No crossing, escrow lock or settlement was executed.

## Invariant

A rail crossing cannot reach `SETTLED`, `NODE_DESK_CROSSED` or `COMPLETED` unless
AtomicSettlement.Module escrow has issued **both**:

1. a lock, verified for the exact amount and currency and not expired, obtained
   **before** the rail submission; and
2. a release of that lock into a settlement whose amount and currency match,
   bound to the rail's own settlement reference
   (`sha256(crossingRef|lockId|railRef)` is sent as the release preimage hash).

Missing, mismatched, expired or unreachable escrow evidence denies the transition.

## Components

| Piece | Location |
|---|---|
| `CrossingEscrowGate`, `CrossingEscrowEvidenceStore`, `PasaCrossingEscrowPolicy` | `Common.Fabric/SettlementTruth/CrossingEscrowGate.cs` |
| `AtomicSettlementEscrowClient` (HTTP, `AtomicSettlement:BaseUrl` / `ATOMIC_SETTLEMENT_BASE_URL`; unset = refused) | same file |
| Escrow endpoints `POST /api/v1/atomic/escrow/{lock,verify,settle,{lockId}/rollback}` | `AtomicSettlement.Module/Controllers/AtomicSettlementController.cs` |

## Wired crossing paths

| Path | Change |
|---|---|
| `KoreNet.API/Infrastructure/PasaRailExecutionServiceHost.cs` (DI-registered) | Lock before gateway POST; `escrowLockId` sent to rail; rollback on gateway rejection; lock retained on ambiguous transport error; callbacks gated by policy. |
| `KoreOrchestrator.Module/Infrastructure/PasaRailExecutionServiceHost.cs` | Same; also marks the duplicate-execution guard failed when escrow is refused. |
| `Common.Fabric/SettlementTruth/PasaRailExecutionService.cs` | Lock before submission (no gate wired = refused). Removed the fabricated real-time progression (ACK → CLEARING → SETTLED → NODE_DESK_CROSSED → FINAL → COMPLETED with random `CLR-/STL-/FNL-` references and a UETR approval broadcast). Real-time rails now stop at `ACKNOWLEDGED`; later states only come from callbacks. No locally minted rail reference. |
| `Common.Fabric/SettlementTruth/AfricanPaymentRailsService.cs` | Same as above; `SETTLEMENT_COMPLETE` callbacks require escrow release; `FAILED` rolls back the lock. Removed `GenerateProductionRailReference`. |

## Current live posture

`AtomicSettlementService.LockFundsAsync/VerifyLockAsync/SettleAsync` return
`NotConfigured` (fail closed). With this wiring, every crossing is therefore refused
before rail submission until a real escrow ledger is provisioned behind those
methods. That is intended: no crossing can be reported settled without escrow
evidence. Provisioning the escrow ledger is an owner decision (see WI8).

## Not done

- Escrow evidence is held in a process-wide in-memory store (same pattern as the
  existing `InMemorySettlementExecutionGuard`). A multi-replica host needs a
  shared store before go-live; until then a callback landing on another replica is
  refused (fails closed).
- `KoreOrchestrator.Module`'s host is not registered in that module's DI (unchanged).
