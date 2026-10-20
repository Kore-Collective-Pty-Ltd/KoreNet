# Approval Engine — Chains, Modes and Delegated Authority (§33)

Spec-to-code map for the approval-chain feature of `UniversalOnboarding.Module`.

## Definitions — `policy.approval_chains`

`Entities/ApprovalChainEntities.cs` — `ApprovalChainDefinitionEntity`: the
reusable policy describing **how** a subject is approved — `chain_key`
(unique, lowercase), `subject`, `mode`, `stages_json`
(`[{stage,role,required,order}]`), `threshold_count`, `quorum_pct`,
`delegation_rules_json` (`[{fromRole,toRole,validFrom,validTo,maxAmount}]`),
`applies_to_kinds_json` (`[]` = all kinds), `active`, `row_version`.

Registered via `ApprovalChainDefinitionConfiguration`
(`IEntityTypeConfiguration<T>` — no DbContext edits): unique index on
`chain_key`, index on `(subject, active)`, CHECK constraints on `mode` and
`quorum_pct`. DDL: `sql/036_approval_chains.sql`.

Decisions are **not** stored here — they ride on `onboarding.approvals`,
scoped per chain via `subject_ref = chain_key`, with the attested approver
role embedded in `signature` as `role:<role>` so delegated authority can be
re-verified at evaluation time.

## Engine — `Engines/ApprovalEngine.cs`

Pure, deterministic, no I/O. `EvaluateChain(chain, approvals)` →
`ChainEvaluation { Satisfied, PendingStages, Mode, Rejected }`.

| Mode | Satisfaction rule |
|---|---|
| `serial` | all required stages APPROVED; `pendingStages` is the head-of-line stage only (later stages surface as `BLOCKED` in status) |
| `parallel` | all required stages APPROVED, any order; all undecided required stages pending |
| `threshold` | approved required-stage count ≥ `threshold_count` (null → all required; fail closed) |
| `quorum` | approved required-stage count ≥ `ceil(quorum_pct% × required count)` (null pct → 100) |
| `delegated` | like `parallel`, but an APPROVED decision counts only if the signature role is the stage role or a delegate whose `[validFrom,validTo]` window covered the decision timestamp (`maxAmount` honoured when set) |

Any `REJECTED` on a required stage marks the chain `Rejected` permanently.
Malformed JSON → empty definition → unsatisfied (fail closed). A delegation
window that lapses later does not retroactively void decisions made inside it.
`DelegationAllowed`, `RequiredForQuorum` and `SignatureRole` are the public
helpers backing these rules.

## Service — `Services/ApprovalChainService.cs`

Scoped via `IScopedService`. Fail closed throughout; audits
`ApprovalChainDefined`, `ApprovalChainsSeeded` and `ApprovalStageDecided`
through `AuditFabric`.

- `DefineChainAsync` — upsert on `chain_key`; validates mode, non-empty
  stages, ≥1 required stage, `threshold_count ≥ 1`, `1 ≤ quorum_pct ≤ 100`.
- `ListChainsAsync` / `GetChainAsync` — definition queries.
- `SeedDefaultsAsync` — idempotent built-ins: `bank` (serial, 7 stages),
  `sovereign` (quorum 75%), `vendor` (parallel, 3 stages).
- `DecideAsync` — records one decision and evaluates. Enforces serial order
  (earlier required stages must be APPROVED first), delegated authority at
  decision time, active chain, subject match. `ChainState` ∈
  `PENDING | SATISFIED | REJECTED`.
- `ChainStatusAsync` — per-stage `APPROVED | REJECTED | PENDING | BLOCKED |
  NOT_REQUIRED` view. Without `chainKey`, returns every active chain for the
  subject whose `applies_to_kinds` covers the application's kind.

## API surface — `Controllers/ApprovalChainController.cs`

| Route | Purpose |
|---|---|
| `POST api/approval-chains` `{chainKey,subject,mode,stages,thresholdCount?,quorumPct?,delegationRules?,appliesToKinds?,active}` | define / redefine a chain (upsert) |
| `GET api/approval-chains?activeOnly=` | list chain definitions |
| `GET api/approval-chains/{chainKey}` | one chain definition |
| `POST api/approval-chains/seed` | insert built-in chains (idempotent) |
| `POST api/onboarding/{id}/approval-chains/{chainKey}/decide` `{stage,approverRole?,decision,reason?,subject?}` | record + evaluate a stage decision |
| `GET api/onboarding/{id}/approval-chains/{chainKey}?subject=` | stage-by-stage status for one chain |
| `GET api/onboarding/{id}/approval-chains?subject=` | status of every applicable chain |

Actor = `X-Kore-Actor` header; recorded as approver. `approverRole` attests
the deciding role (defaults to the actor when omitted; mandatory and verified
for `delegated` chains). Errors map to 400 `ArgumentException`, 404
`KeyNotFoundException`, 409 `InvalidOperationException`.

Tests: `UniversalOnboarding.Module.Tests/ApprovalEngineTests.cs` (xUnit +
FluentAssertions + EF InMemory; production store remains MSSQL).
