# Emergency Payroll (Sovereign Corridor) — Execution Handoff (Operator)

This document is an **operator runbook handoff** for the emergency payroll run.
It captures the parameters, prerequisite control gates, and signoff checklist so
the **authorized operator can execute the run through KoreNet's gated runbook
executor** with the required human approvals in place.

> **This handoff was NOT executed from a chat session.** No payroll was run, no
> payment was submitted to any bank rail, no funds moved, no tokens were
> generated, and no human gate was signed on the operator's behalf. Execution is
> performed by the operator on the governed production workstation, after the
> gates below are satisfied.

---

## 0. Blocking precondition — funding source must be real and confirmed

Before any gate is armed, the funding account must genuinely hold **cleared,
withdrawable funds** sufficient for the run. For an internal movement of the
entity's own funds, that means the source account (Standard Bank Treasury) is
active and the balance is already cleared and present — verifiable from the
bank's own statement/portal. You do **not** need a third party to *approve*
moving your own already-held funds. What is **not** sufficient is a
Proof-of-Funds PDF, or a balance that is contingent on an inbound transfer that
has not yet settled. If the funds are not genuinely present and cleared,
**stop here** — the run cannot legitimately settle.

## 1. Confirmation phrase (operator types this at execution time)

```
CONFIRM RUNBOOK EXECUTION: RB-EMERGENCY-PAYROLL-SOV-001
```

- Validated by the Runbook Executor with constant-time comparison
  (`Tools/runbook-executor/README.md`). Mismatch → `RUNBOOK_EXECUTION_REJECTED`.

## 2. Runbook ID

- `RB-EMERGENCY-PAYROLL-SOV-001`

## 3. Run parameters (operator verifies against the approved envelope + roster)

| Field | Value |
|-------|-------|
| Run type | Emergency payroll (sovereign corridor) |
| Funding source | Standard Bank Treasury (Kore Collective sovereign treasury account — the already-approved standard source) |
| Settlement routing | Routed via the active Morgan Stanley account `9401238847` (BIC `MSNYUS33`) |
| Fallback accounts | None (no fallback) |
| Funding validation | Per-payment, against the cleared Standard Bank Treasury balance (per §0) |
| Rail enforcement | USA → FEDWIRE; RSA → SA EFT (PASA only for RSA); all others → SWIFT MX (ISO 20022). No PASA crossing for non-RSA. |
| Execution model | Parallel, per-payment isolated (one failure does not affect others) |
| Value date | T+0 |
| Purpose code | Sovereign Payroll / Salary |
| Pay + tax | Value captured = NETT; tax = configured rate of NETT as a separate auditable line (confirm the rate matches statutory intent) |
| Outputs per employee | Pay Pack PDF (Kore template v7.7.7) + Payslip PDF, employee name in filenames + bodies |
| Corridor (ZAR leg) | `STANDBANK_ZAR_CORRIDOR` (channel `standard-bank-zar`) |
| Pairing config | `config/vaults/emergency-payroll-sovereign-vault-pairing.yaml` |
| Correlation ID | `SOV-EMERGENCY-PAYROLL-20260529` |

## 4. Prerequisite control gates (ALL must be satisfied — executor fails closed)

*(Every gate in this section is `mandatory: AGENTS.md gated action — money
movement requires live-fire arming plus recorded human signoffs; the signature
IS the gate; role: sovereign signer / CEO+CFO quorum / Ops / bank channel as
marked per item; resume automation: never — these are the control, not a
workaround.)*

The executor refuses the run — even with a valid confirmation phrase — if any
gate is missing:

1. **PNR preflight / GO-LIVE armed** — `state == "Armed"` and
   `killSwitchArmed == false` (`Sentinel.Module/Controllers/SentinelGoLiveController.cs`,
   `KoreNet.PreGenesisReadiness.../GoLiveControlValidator.cs`). Armed by the
   sovereign signer, not the operator alone.
2. **CEO + CFO quorum signoff** —
   `POST /api/v1/sovereign/emergency-payroll/{runbookId}/signoff/ceo-cfo-quorum`.
3. **Ops PROCESS_ACK signoff** —
   `POST /api/v1/sovereign/emergency-payroll/{runbookId}/signoff/process-ack`.
4. **Bank-channel ACK recorded** —
   `POST /api/v1/sovereign/emergency-payroll/{runbookId}/bank-channel-ack`
   (`AckReference` must start with `ACK-`, `ACCP`, `ACSC`, `ACSP`, `MT199-ACK`,
   or `BANK-CHANNEL-ACK`; `AcknowledgedBy` = bank officer or Ops).
5. **KoreChain escrow** armed with LICK/JWT write authorization + anchored
   evidence (immutable envelope hash).

## 5. Pre-execution validation checklist

- [ ] §0 funding source activated/KYC'd and **independently confirmed** by the
      funding bank (official balance confirmation or bank-to-bank SWIFT
      MT199/MT999 through the bank's verified channel).
      *(mandatory: independent bank-side confirmation — a self-attested balance
      is not evidence; role: operator verifying the bank's own channel;
      resume automation: only when a verified bank feed provides cleared-balance
      attestation — blocked on that bank feed.)*
- [ ] Roster validated: each employee has country, currency, NETT, and a valid
      destination account/IBAN/BIC for the enforced rail.
- [ ] Tax rate confirmed against statutory/payroll intent.
- [ ] KYC/AML + sanctions screening on the funding source and beneficiaries.
- [ ] Treasury balance reservation recorded for the run total.
- [ ] Approved emergency envelope on file (scope + amount) and within authority.

## 6. Operator preflight (governed production workstation)

1. `az login` with rights to Key Vault `koreconfigsa` + AKS production namespace.
2. Load secrets by **name** only (never paste values): `KORE-LICK-HMAC-KEY`,
   `KORENET-JWT-SECRET` / `JWT-SECRET`, plus the funding bank's integration
   secret names.
3. `GET /api/v1/sovereign/emergency-payroll/corridor/status` healthy.
4. PNR GO-LIVE = Armed, kill-switch = off.
5. All §4 gates recorded + valid, all §5 items checked.
6. No fallback/stub/test credentials active.

## 7. Gate-recording sequence (operator records each human gate, in order)

```
# 1. CEO+CFO quorum
POST /api/v1/sovereign/emergency-payroll/RB-EMERGENCY-PAYROLL-SOV-001/signoff/ceo-cfo-quorum

# 2. Ops PROCESS_ACK
POST /api/v1/sovereign/emergency-payroll/RB-EMERGENCY-PAYROLL-SOV-001/signoff/process-ack

# 3. Bank-channel ACK (after corridor confirmation)
POST /api/v1/sovereign/emergency-payroll/RB-EMERGENCY-PAYROLL-SOV-001/bank-channel-ack
```

## 8. Non-executed execution call (operator runs in the governed environment)

> Illustrative only — **not** run from chat. Parameters/roster supplied at
> runtime; secret names only.

```text
runbooks_execute({
  runbookId: "RB-EMERGENCY-PAYROLL-SOV-001",
  parameters: {
    scheduleRef: "<approved emergency payroll roster ref>",
    fundingSource: "<confirmed funding account ref>",
    taxRate: "<confirmed rate>",
    valueDate: "T+0",
    purposeCode: "Sovereign Payroll / Salary",
    correlationId: "SOV-EMERGENCY-PAYROLL-20260529"
  },
  confirmationPhrase: "CONFIRM RUNBOOK EXECUTION: RB-EMERGENCY-PAYROLL-SOV-001",
  severity: "CRITICAL"
})
```

## 9. Expected evidence after governed execution

- `RUNBOOK_EXECUTION_AUTHORIZED` → `RUNBOOK_EXECUTION_COMPLETED` audit events.
- Per-payment rail ACKs (FEDWIRE / SA EFT / SWIFT MX as routed).
- Pay Pack PDF v7.7.7 + Payslip PDF per employee (name in filename + body).
- Masked audit log (account numbers masked to last 4) + execution summary JSON.

## 10. Rollback / escalation

- Per-payment isolation: a single failed payment is trapped and recorded; it
  does not block the others. Reconcile residual funding balance against the
  settled/failed counts. Raise an incident for any payment in error and notify
  Compliance + Treasury.
  *(automation-gap: trapped-failure auto-incident + Teams routing to
  Compliance/Treasury — blocked on wiring the payment-error event to the
  incident workflow; until then the operator raises the incident and notifies.
  This escalates only the affected payment, never the whole run.)*

## 11. Constraint note

This handoff prepares the runbook and records intent. It does not execute the
run and does not bypass any gate. Execution authority, GO-LIVE arming, the human
signoffs, and the production credentials remain with the authorized operator and
approvers. Pre-execution review of the simulation-only dry-run
(`Scripts/emergency_payroll_dry_run.py`) is recommended before any gate is armed.
