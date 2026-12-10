# SCALE-CTRL — durable human scale-down + desired-state reconciler

Fleet agent: **SCALE-CTRL** (under Benjii Prime). Status: **implemented as
repository code/config — no live cluster calls.** This document is the
operating contract for the mechanism that decides what the fleet may be
scaled down to, and the only recognised evidence of intent to do so.

## The rule

> Automation scales UP and replaces failed capacity at any time. It holds a
> workload below its approved state **only** while a durable, authenticated
> human scale-down instruction is in force. Nothing else counts.

The desired-state corpus (`config/desired-state/`, consumed by
`KoreNet.OmegaEngine/DesiredState/`) declares the approved floor per
workload — several manifests already carry the
`korenet.io/scale-down-requires: authenticated-human-instruction` metadata
assertion. The scale-control layer is where the instruction that metadata
demands actually lives.

## Artefacts

| Artefact | Path | Role |
|---|---|---|
| Instruction schema | `config/scale-control/scale-down-instructions.schema.json` | JSON Schema 2020-12 contract for one instruction file |
| Instruction store dir | `config/scale-control/instructions/` | One `sdi-*.json` per instruction — the durable record |
| Store docs | `config/scale-control/README.md` | Authoring/lifecycle/semantics |
| Instruction model | `KoreNet.OmegaEngine/DesiredState/ScaleInstruction.cs` | `ScaleDownInstruction`, `ScaleInstructionScopeKind`, `ScaleInstructionLifecycle`, `ScaleInstructionValidator` |
| File store | `KoreNet.OmegaEngine/DesiredState/ScaleInstructionStore.cs` | `IScaleInstructionStore` + `FileScaleInstructionStore`, fail-closed, mirrors `FileDesiredStateManifestStore` |
| Reconciler | `KoreNet.OmegaEngine/DesiredState/ScaleInstructionReconciler.cs` | Pure deterministic reconcile: targets × instructions → `ScaleReconcileReport` |
| Tests | `KoreNet.OmegaEngine.Tests/DesiredState/ScaleInstruction{Reconciler,Store}Tests.cs` | 25 tests — all passing |

## The instruction

```json
{
  "instructionId": "sdi-20260201-rb114-quiet",
  "issuedBy": { "humanIdentity": "bryan.maiden@korenet", "authority": "owner" },
  "authenticatedBy": "koreid:mfa:session-9f3",
  "scope": { "kind": "workload", "namespace": "korenet", "selector": "settlement-api" },
  "requestedReplicas": 0,
  "issuedAt": "2026-02-01T11:00:00Z",
  "reason": "maintenance window RB-2026-114 — desk quiet hours",
  "expiresAt": null,
  "restorationCondition": "RB-2026-114 closed",
  "status": "active"
}
```

Validation (`ScaleInstructionValidator`, enforced at store load AND again
inside the reconciler) rejects any instruction missing `instructionId`,
`issuedBy.humanIdentity`, `issuedBy.authority`, `authenticatedBy`, `scope`
(`selector`, plus `namespace` for workload scope), `requestedReplicas < 0`,
or `reason`. An invalid instruction is not a weakened instruction — it is
not an instruction at all; it binds nothing and surfaces as a warning.

## Reconcile semantics

`ScaleInstructionReconciler.Reconcile(targets, instructions, nowUtc)` emits
one `ScaleDecision` per `ScaleReconcileTarget`:

| Situation | Decision | Effective replicas |
|---|---|---|
| Instruction in force (`issued`/`active`, `expiresAt` not lapsed) | `EnforceHumanInstruction` | `requestedReplicas` |
| Instruction lapsed, or `status` ∈ `expired`/`restored`/`revoked` | `RestoreApprovedTarget` | prior approved target |
| No matching instruction | `ApprovedFloor` | approved target (≥ approved floor) |

Flags travel with the decision — the things the reconciler must never
silently absorb:

| Flag | Raised when | Meaning |
|---|---|---|
| `UnexplainedReduction` | observed < effective, no in-force instruction | **A pre-existing low replica count is not evidence of intent** — discrepancy, not exemption |
| `UnresolvedMembership` | desk/node membership unresolvable | Discovery issue — reconciled to approved state, never silently exempted |
| `AvailabilityIncident` | `FailedPods` / `CapacityShortage` / `ExternalNodeUnavailable` | Incident record on the decision |
| `GovernedRecoveryRequired` | same | Recovery = scale up / replace under governance — never suspension |

Additional rules baked in:

- **Durability**: an instruction binds on every reconcile until `expiresAt`
  lapses or a human writes a terminal `status`. Tested across cycles.
- **Scope binding**: `workload` scope needs `namespace` + exact name (or `*`
  = the whole namespace); `node`/`desk` scopes bind resolved membership.
  Same name in another namespace does not follow.
- **Competing instructions**: the latest `issuedAt` wins; the superseded
  instruction is recorded on the decision.
- **Floor is hard**: absent an in-force instruction the effective count can
  never drop below `ApprovedFloorReplicas` — even when the approved-state
  inputs contradict each other.
- **Not authority**: deployments, maintenance windows, cost pressure, low
  traffic and agent decisions supply no implicit scale-down authority —
  they cannot satisfy the instruction schema, so they cannot produce a
  scale-down.
- **Determinism**: no I/O, no clock — `nowUtc` is a parameter. Same inputs →
  identical report, re-verifiable by any party.

## Wiring (when a host takes it live)

The store and reconciler are library code today — repo code/config only, per
this task's remit. When a host surfaces them, the pattern mirrors the DSM:
`Omega:ScaleControl:InstructionDirectory` →
`new FileScaleInstructionStore(dir)` singleton, fed into a worker that maps
DSM manifests + snapshots into `ScaleReconcileTarget`s and publishes the
`ScaleReconcileReport`. `config/desired-state/omega-engine-livefeed-patch.yaml`
is the precedent for that feed shape.

## Test status

`dotnet test KoreNet.OmegaEngine.Tests --filter FullyQualifiedName~ScaleInstruction`
→ **25/25 passed** (instruction apply/expire/restore/revoke, durability
across reconcile, workload/node/desk scope limits + wildcard + unresolved
membership, no-instruction floor, discrepancy flagging, availability
incidents, competing-instruction precedence, validator rejections, file-store
load/skip/duplicate/missing-dir/reload, determinism).
