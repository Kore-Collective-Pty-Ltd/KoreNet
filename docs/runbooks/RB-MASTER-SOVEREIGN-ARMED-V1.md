# RB-MASTER-SOVEREIGN-ARMED-V1

Status: GOVERNANCE_REVIEW — ARMED_PENDING (armed=false)

Version: v1

Supersedes-execution-of: RB-MASTER-SOVEREIGN-FULL-STACK-V1 (SHADOW_ONLY)

correlationId: CORR-RB-MASTER-SOVEREIGN-ARMED-V1-{{UTC_TS}}

> This is the SEPARATELY GOVERNED armed counterpart to the SHADOW_ONLY runbook
> RB-MASTER-SOVEREIGN-FULL-STACK-V1. It is authored **inert**. It cannot execute
> any armed action until ALL gates in Section 4 pass. It is fail-closed.

## 1) Objective

Provide a governed, auditable path to armed execution of the master sovereign
full-stack flow that was validated under SHADOW_ONLY. Arming is gated behind PNR
preflight, sovereign quorum, kill-switch posture, and an exact human confirmation
phrase. No in-place promotion of the shadow runbook is permitted.

## 2) Armed Safety Contract

- executeMode: gated (false until all gates pass at runtime)
- shadowMode: false (armed path) — but defaults inert
- armed: false (set true ONLY by a passing gate decision at runtime)
- phase23Allowed: false
- phase23Execution: prohibited
- irreversibleActions: gated (only via runbook executor with audit)
- failClosed: true
- fabricFirst: true
- directDatabaseWrites: prohibited (all writes via Fabric gateway)
- eventBusOutputRequired: true
- correlationIdRequired: true
- killSwitchHonored: true
- pnrPreflightRequired: true
- quorumRequired: true
- confirmationPhraseRequired: true

Any missing prerequisite or policy mismatch is a hard stop with
`RUNBOOK_EXECUTION_REJECTED` emitted to `korenet-infrastructure-errors`.

## 3) Authority and Governance

- Governance owner: KoreNet Sovereign Governance Board
- Quorum policy: M-of-N sovereign signers (default quorum size = 3)
- Authority record: docs/runbooks/registration/QUORUM_REQUEST_RB-MASTER-SOVEREIGN-ARMED-V1.json
- Signers must be distinct, authorized sovereign identities (no self-approval by
  the executing agent; the agent cannot be a signer).
- Each signature is HMAC-anchored over the canonical quorum request payload.

## 4) Arming Gate Sequence (ALL must pass, in order)

1. Policy parse — armed contract toggles match this runbook (Section 2).
2. PNR preflight — `GET ${PNR_PREFLIGHT_URL}/api/v1/pnr/go-live/status`:
   - `state == "Armed"`
   - `killSwitchArmed == false`
   - reachable and well-formed (else fail-CLOSED).
   - If `PNR_PREFLIGHT_URL` unset and `PNR_PREFLIGHT_DISABLED != "true"` → fail-CLOSED.
3. Quorum — verified distinct sovereign signatures `>= quorumSize`.
4. Kill-switch — local kill-switch not armed.
5. Confirmation phrase — exact string match:
   ```
   CONFIRM RUNBOOK EXECUTION: RB-MASTER-SOVEREIGN-ARMED-V1
   ```
6. Executor dispatch — only `runbooks.execute(runbookId, params, confirmationPhrase, correlationId)`.

If any gate fails: no armed action; publish `RUNBOOK_EXECUTION_REJECTED` with the
failing gate and reason; stop.

## 5) Wiring

- Gate implementation: core/governance/armed_gate.py (`ArmedExecutionGate`)
- Preflight: core/governance/armed_gate.py (`pnr_preflight`) — mirrors the
  KoreOps.PNR.Module contract in AGENTS.md.
- Executor binding: the gate returns an `ArmedGateDecision`; only a decision with
  `allowed == true` may call the runbook executor. The decision is the single
  choke point — there is no alternate armed path.
- Dry-run harness: tests/run_rb_master_sovereign_armed_preflight.py (refuses by
  default; proves fail-closed).

## 6) Current Status

- armed: false
- quorumObtained: false (0 of 3 signatures)
- pnrState: unknown (preflight not satisfied in this environment)
- gateDecision: REFUSED (fail-closed)

This runbook will remain REFUSED until human sovereign signers supply quorum,
PNR reports `Armed` with kill-switch clear, and the confirmation phrase is
provided to the executor by a human operator.

## 7) Explicit Prohibitions

- No phase 23 execution or implication.
- No self-approval or agent-supplied quorum signatures.
- No bypass of PNR preflight, kill-switch, or confirmation phrase.
- No direct DB writes; all mutations via Fabric gateway with audit.
- No hidden side-effects; every stage emits to EventBus with correlationId.

## 8) Acceptance Criteria

- Armed runbook is separate from the shadow runbook (distinct runbookId).
- Gate is fail-closed and is the sole armed choke point.
- PNR preflight + quorum + kill-switch + confirmation phrase all enforced.
- Quorum request artifact exists and is unsigned until real signers act.
- Dry-run harness demonstrates REFUSED with a structured rejection event.
