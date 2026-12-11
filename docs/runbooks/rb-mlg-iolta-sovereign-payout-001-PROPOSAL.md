# Runbook Proposal — RB-MLG-IOLTA-SOVEREIGN-PAYOUT-001

> **STATUS: PROPOSAL — NOT APPROVED, NOT EXECUTABLE.**
> This document describes a *proposed* gated payout runbook for review by an
> authorized operator/approver. No money moves from this proposal. Execution
> happens only after approval, through the governed runbook executor, with a
> human operator supplying the exact confirmation phrase and a passing PNR
> preflight. The agent that drafted this proposal does **not** execute, approve,
> or reverse payments/settlements.

## 1. Purpose & scope

Deliver an **approved** treasury payout to **Medi Law Group (MLG)** IOLTA
(client trust) account over a KoreNet **sovereign rail**, replacing the ad-hoc
`execute_bofa_treasury_*` script path with a governed, auditable, fail-closed
runbook.

- **In scope:** schema/validation, beneficiary-onboarding verification, the
  confirmation + PNR gate, audit/error routing, evidence emission.
- **Out of scope (intentionally undone):** the actual settlement/network send.
  Delivery is disabled by default and the plumbing refuses to send directly.

## 2. Identifiers

| Field | Value |
|---|---|
| runbookId | `RB-MLG-IOLTA-SOVEREIGN-PAYOUT-001` |
| confirmation phrase | `CONFIRM RUNBOOK EXECUTION: RB-MLG-IOLTA-SOVEREIGN-PAYOUT-001` |
| config | `config/runbooks/rb-mlg-iolta-sovereign-payout-001.yaml` |
| plumbing (non-exec) | `korenet_infrastructure/banking_rails/sovereign_rail_payout.py` |
| risk | CRITICAL |

## 3. Parameters

| Parameter | Required | Notes |
|---|---|---|
| `approvalTicket` | yes | Authorizing approval/quorum reference |
| `koreId` | yes | KoreNet transaction id |
| `uetr` | yes | Unique end-to-end transaction reference |
| `beneficiaryRef` | yes | Onboarding/vault-mapping id (e.g. `MLG-IOLTA-001`). **Never a raw account number** — resolves to the onboarded, KYC-verified record via the vault mapping. |
| `amount` | yes | Positive number |
| `currency` | yes | ISO-4217 alpha-3 |
| `railType` | yes | `BankingRailType` (e.g. `FEDWIRE`, `SWIFT_PACS008`) |
| `dryRun` | no | **Defaults TRUE**; the execute phase is skipped unless explicitly set false by an operator |
| `correlationId`, `idempotencyKey`, `paymentReference`, `remittanceInfo`, `evidenceTag` | no | — |

> **No PII in this proposal or the config.** Beneficiary bank/account details are
> held only in the onboarding/vault mapping resolved at execution time.

## 4. Preconditions (all must hold — fail closed)

1. Exact confirmation phrase supplied by an authorized operator.
2. `approvalTicket` present and valid.
3. MLG IOLTA beneficiary **onboarded + KYC-verified**, and `beneficiaryRef`
   resolves to a vault mapping.
4. PNR GO-LIVE **Armed**.
5. PNR **kill-switch clear**.
6. `KORENET_SOVEREIGN_PAYOUT_DELIVERY_ENABLED == "true"` (explicit opt-in).

If any precondition is unmet, the gate (`assert_delivery_authorized`) raises
`DeliveryNotAuthorized` and nothing is sent.

## 5. Execution flow (post-approval, operator-driven)

1. **Preflight** — verify phrase, approval, onboarding, vault mapping, PNR armed,
   kill-switch clear.
2. **Execute** — only if `dryRun=false` *and* the gate passes; the governed
   executor performs the rail settlement (LICK-signed). The plumbing here does
   not perform this step.
3. **Postflight** — emit `settlement_execution_receipt`,
   `settlement_finality_sitrep`, and an `evidence_bundle`.

## 6. Error & audit routing

| Condition | Topic |
|---|---|
| Payment errors | `korenet-payment-errors` |
| Settlement errors | `korenet-settlement-errors` |
| Runbook/preflight rejections, audit | `korenet-infrastructure-errors` |

All execution and rejection events are LICK-signed and carry `correlationId`.
A refused/blocked execution publishes `RUNBOOK_EXECUTION_REJECTED` with the
unmet-precondition reason.

## 7. Idempotency & rollback

- `idempotencyKey` makes re-submission safe (no double payout).
- IOLTA/treasury movements are not silently reversible; "rollback" = halt via
  kill-switch + a separate, approved corrective runbook. No auto-reversal.

## 8. Approvals / quorum

Requires the standard CRITICAL-risk approval (operator + approver/quorum per the
delegated-authority matrix).
*(mandatory: AGENTS.md money-movement gate — typed phrase + valid approvalTicket
+ PNR; role: authorized operator + approver/quorum; resume automation: never.)* Onboarding of MLG is a **precondition**, not an
authorization to pay — a separate `approvalTicket` is still required per payout.

## 9. What is deliberately NOT included

- No real settlement/network call (the plumbing's `deliver()` raises and defers
  to the governed executor).
- No `scriptPath` execution wiring — added only after this proposal is approved.
- No beneficiary account data anywhere in source/config.
