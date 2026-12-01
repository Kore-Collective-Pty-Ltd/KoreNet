# RB-APPROVAL-SIGNOFF-001

Status: GOVERNANCE_REVIEW — INERT (armed=false, not registered in executor)

Version: v1

correlationId: CORR-RB-APPROVAL-SIGNOFF-001-{{UTC_TS}}

> This is a runbook **definition**, authored **inert**. It executes nothing and
> moves no money. It codifies the approval and sign-off chain that every
> state-changing KoreNet write must satisfy before the runbook-executor will
> dispatch. It is **not** registered in the runbook-executor. Per KoreNet
> doctrine, **no agent may approve, sign, or execute** — approval is a
> human-operated action.

## 1) Objective

Define who approves a state-changing write, in what order, and what evidence
must exist before dispatch. This runbook is the shared approval spine referenced
by money-movement and arming runbooks (e.g. `RB-OVERDRAFT-FACILITY-DISBURSE-001`,
`RB-SENTINEL-ARM-001`); it does not replace their runbook-specific gates.

## 2) Authority Boundary

- **No Benjii control — authorized humans, banks, and operators only.**
- Benjii Prime is a coordination command centre only: no money-movement,
  settlement, approval, bank-instruction, deployment, or operational authority.
- Agents may **propose**. Agents may **not** approve, sign, mint envelopes, hold
  keys, or execute.
- Self-approval is not allowed: the proposing identity cannot be an approver.

## 3) Safety Contract

- executeMode: gated (false until all gates pass at runtime)
- armed: false (defaults inert)
- agentMayExecute: **false**
- failClosed: true
- fabricFirst: true — all writes via the Fabric gateway; `directDatabaseWrites: prohibited`
- eventBusRequired + correlationIdRequired + causationIdRequired: true
- killSwitchHonored + pnrPreflightRequired + confirmationPhraseRequired: true

## 4) Gated Write Servers

The following servers are **write** surfaces and must pass the full gate chain in
Section 5 — none of them may be reached by a bypass path:

| Server | Posture |
|---|---|
| `fabric-proxy` | must pass gates |
| `runbook-executor` | must pass gates |
| `eventbus` | must pass gates |

## 5) Approval Chain (ALL mandatory: AGENTS.md gating — signature/envelope/PNR/phrase ARE the state-change gate; roles: witness signers, quorum signers, envelope authority, operator as listed; resume automation: never — removing a link removes the gate, in order)

1. **Registration** — runbook registered in the runbook-executor registry with
   its authority provenance.
2. **Witness roles** — signed and verified (`gbcc-chair`, `sentinel-witness`,
   `scribe`), each bound to the attestation evidence hash.
3. **Sovereign quorum** — quorum met and recorded.
4. **Shadow-mode rehearsal attestation** — signed and verified.
5. **RS256 approval envelope** — minted by an **enabled** authority in the
   trusted registry; must be fresh, never reused.
6. **PNR preflight** — `GET ${PNR_PREFLIGHT_URL}/api/v1/pnr/go-live/status`:
   `state == "Armed"`, `killSwitchArmed == false`, reachable and well-formed.
   If `PNR_PREFLIGHT_URL` is unset and `PNR_PREFLIGHT_DISABLED != "true"` →
   fail-CLOSED.
7. **Kill-switch** — local kill-switch not armed.
8. **Confirmation phrase** — exact string match, typed by the human operator:
   ```
   CONFIRM RUNBOOK EXECUTION: <runbookId>
   ```
9. **Executor dispatch** — only via
   `runbooks.execute(runbookId, params, confirmationPhrase, correlationId)`,
   invoked by an authorized human operator.

## 6) Fail-Closed Rule

Any gate that is unverifiable, unreachable, malformed, or unset fails **CLOSED**.
Missing preflight wiring is a rejection, never a pass-through. There is no
partial execution and no fast path.

## 7) On Rejection

Publish `RUNBOOK_EXECUTION_REJECTED` carrying the failing gate and reason:

- default → `korenet-infrastructure-errors`
- money-movement runbooks → `korenet-payment-errors`
- compliance-gate failures → `korenet-compliance-errors`

Then stop. Errors are never silently suppressed.

## 8) Evidence Retained Per Approval

| Field | Notes |
|---|---|
| `runbookId` | Runbook being approved |
| `correlationId` | Propagated end-to-end |
| `approverIdentity` | Human identity + role |
| `envelopeId` | RS256 approval envelope id |
| `envelopeIssuedAtUtc` | Freshness evidence |
| `attestationEvidenceHash` | Binds witness signatures |
| `pnrStatusSnapshot` | `state` + `killSwitchArmed` at gate time |
| `confirmationPhraseMatch` | Exact-match result |
| `dispatchTimestampUtc` | Executor dispatch time |

Evidence is written under `docs/runbooks/evidence/` and anchored via the audit
trail; it is append-only.

## 9) Registration (required before any use — not done here)

1. Register `RB-APPROVAL-SIGNOFF-001` in the runbook-executor registry with its
   authority provenance.
2. Obtain an RS256 approval envelope from an enabled authority in the trusted
   registry.
3. Only then may an authorized human operator reference it as the approval spine
   for a dependent runbook, subject to all gates above.

> Authored by an engineering agent as a **definition only**. No approval granted,
> no signature created, no execution wired, not registered. Approval and
> sign-off remain human-operated, fail-closed actions.
