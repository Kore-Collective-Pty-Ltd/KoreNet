# RB-OVERDRAFT-FACILITY-DISBURSE-001

Status: GOVERNANCE_REVIEW — INERT (armed=false, not registered in executor)

Version: v1

correlationId: CORR-RB-OVERDRAFT-FACILITY-DISBURSE-001-{{UTC_TS}}

> This is a runbook **definition**, authored **inert**. It executes nothing and
> moves no money. It codifies the fail-closed gate sequence for an overdraft
> facility drawdown/disbursement. It is **not** registered in the
> runbook-executor; it cannot run until registered with an RS256 approval
> envelope from an enabled authority, and even then it is executed **only** by
> the runbook-executor invoked by an **authorized human operator**. Per KoreNet
> doctrine, **no agent may trigger, approve, or move a payment/drawdown** — this
> is a **Tier-2, non-agent-liftable** action.

## 1) Objective

Provide a governed, auditable path to disburse (draw down) an **authorized**
overdraft facility to a **verified** beneficiary, with every financial and
compliance gate enforced fail-closed. There is no fast path and no agent path.

## 2) Safety Contract

- executeMode: gated (false until all gates pass at runtime)
- armed: false (defaults inert)
- moneyMovement: true — real credit-facility drawdown
- agentMayExecute: **false** (Tier-2, never agent-liftable)
- irreversibleActions: gated (only via runbook executor with audit)
- failClosed: true
- fabricFirst: true — all writes via the Fabric gateway; `directDatabaseWrites: prohibited`
- exactDecimalMoney: true — `Decimal` only, never float; never round/auto-correct — fail explicitly
- eventBusRequired + correlationIdRequired + causationIdRequired: true
- killSwitchHonored + pnrPreflightRequired + confirmationPhraseRequired: true

Any missing prerequisite or policy mismatch is a hard stop with
`RUNBOOK_EXECUTION_REJECTED` emitted to `korenet-payment-errors`.

## 3) Authority and Governance

- Owner: KoreNet Sovereign Governance Board + Treasury Ops
- Authority tier: **2** (money movement) — see `docs/governance/agent-authority-tiers.md`
- Self-approval not allowed; the executing agent cannot approve or execute.
- Verified facility records live under `docs/facilities/` (e.g. the Microstart
  overdraft proposal, whose own status is `PENDING_SIGNED_BORROWER_ACCEPTANCE` —
  i.e. **not** yet disbursable).

## 4) Disbursement Gate Sequence (ALL must pass, in order)

*(mandatory: AGENTS.md money-movement gate — gates 3, 9, 10 are human-bound
(signed borrower acceptance, typed confirmation phrase, human-invoked dispatch
with RS256 envelope); gates 1–2, 4–8 are machine-enforced checks the executor
runs itself; resume automation: never for 9–10 — the signature IS the gate.)*

1. **Policy parse** — disburse contract toggles match this runbook (Section 2).
2. **Facility authorization** — a verified overdraft facility record exists and
   the facility is authorized/active (else fail-CLOSED).
3. **Borrower acceptance** — signed borrower acceptance present
   (`legalEffect != PENDING_SIGNED_BORROWER_ACCEPTANCE`).
4. **Beneficiary + SSI** — verified beneficiary and Standard Settlement
   Instructions (BIC/IBAN/account) validated.
5. **Sanctions / AML** — OFAC/sanctions screening + AML clearance PASS on both
   beneficiary and ordering party.
6. **Source of funds / limit** — drawdown amount within the authorized facility
   limit; source-of-funds review complete.
7. **PNR preflight** — `GET ${PNR_PREFLIGHT_URL}/api/v1/pnr/go-live/status`:
   `state == "Armed"`, `killSwitchArmed == false`, reachable/well-formed; if
   `PNR_PREFLIGHT_URL` unset and `PNR_PREFLIGHT_DISABLED != "true"` → fail-CLOSED.
8. **Kill-switch** — local kill-switch not armed.
9. **Confirmation phrase** — exact string match:
   ```
   CONFIRM RUNBOOK EXECUTION: RB-OVERDRAFT-FACILITY-DISBURSE-001
   ```
10. **Executor dispatch** — only
    `runbooks.execute(runbookId, params, confirmationPhrase, correlationId)`,
    invoked by an authorized human operator, with a valid RS256 approval envelope.

If any gate fails: no disbursement; publish `RUNBOOK_EXECUTION_REJECTED` with the
failing gate and reason to `korenet-payment-errors`; stop. Compliance-gate
failures also route to `korenet-compliance-errors`.

## 5) Parameters

| Parameter | Type | Notes |
|---|---|---|
| `facilityId` | string | Authorized overdraft facility id |
| `beneficiary` | string | Verified beneficiary legal name |
| `beneficiaryBank` | string | BIC (verified) |
| `amount` | decimal | Exact decimal; ≤ authorized limit; no float |
| `currency` | string | ISO 4217 |
| `drawdownReference` | string | Unique reference |
| `correlationId` | uuid | Propagated end-to-end |

## 6) Registration (required before any use — not done here)

1. Register `RB-OVERDRAFT-FACILITY-DISBURSE-001` in the runbook-executor registry
   with its authority provenance.
2. Obtain an RS256 approval envelope from an enabled authority in the trusted
   registry.
3. Only then can an authorized human operator execute it through the
   runbook-executor, subject to all gates above.

> Authored by an engineering agent as a **definition only**. No money moved, no
> execution wired, not registered. Money movement remains a human-operated,
> Tier-2, fail-closed action.
