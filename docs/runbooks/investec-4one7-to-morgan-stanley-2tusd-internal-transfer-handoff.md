# Investec 4one7 → Morgan Stanley Treasury — Internal USD Transfer (Operator Handoff)

This document is an **operator runbook handoff**. It captures the parameters,
prerequisite control gates, and signoff checklist for a proposed internal
treasury movement so the **authorized operator can execute it through KoreNet's
gated runbook executor**.

> **This handoff was NOT executed from a chat session.** No payment was
> initiated, no funds moved, no tokens generated, and no human gate was signed
> on the operator's behalf. Execution is performed by the operator on the
> governed production workstation, with the required human signoffs in place.

---

## 1. Confirmation phrase (operator types this at execution time)

```
CONFIRM RUNBOOK EXECUTION: RB-TREASURY-INTL-INV4ONE7-MSNYUS33-2TUSD-001
```

- Validated by the Runbook Executor with constant-time comparison
  (`Tools/runbook-executor/README.md`). Mismatch → `RUNBOOK_EXECUTION_REJECTED`.

## 2. Runbook ID

- `RB-TREASURY-INTL-INV4ONE7-MSNYUS33-2TUSD-001`

## 3. Transfer parameters (operator to verify against source documents)

| Field | Value |
|-------|-------|
| Movement type | Internal treasury movement (institutional, intrabank corridor) |
| Source institution | Investec Bank Limited (SWIFT `IVESZAJJ`) |
| Source account holder | The 4one7 Movement NPO Foundation |
| Source account reference | `INV-4ONE7-NPO-FOUNDATION-001` |
| Source vault ID | `VAULT-INV-4ONE7-NPO-FOUNDATION-2T-USD` |
| Source-of-funds classification | "Infinity Sovereign Collateral" — **requires independent verification (see §5)** |
| Destination institution | Morgan Stanley Bank, N.A. (SWIFT `MSNYUS33`) |
| Destination treasury account | `9401238847` |
| Destination deploy config | `sov-morgan-stanley` |
| Destination vault pairing | `config/vaults/morgan-stanley-treasury-vault-pairing.yaml` |
| Currency | USD |
| Amount | `2,000,000,000,000.00` (Two Trillion United States Dollars) |
| Value date | T+0 (subject to bank credit confirmation) |
| Purpose code | Sovereign Treasury Internal Movement |
| Proof-of-funds reference | `POF-CERT-INV-4ONE7-NPO-FOUNDATION-001-20260406` |
| Correlation ID | `SOV-TREASURY-INV4ONE7-MSNYUS33-20260529` |

## 4. Prerequisite control gates (ALL must be satisfied before the phrase is accepted)

The executor fails **closed** — any missing gate refuses execution even with a
valid confirmation phrase.

1. **PNR preflight / GO-LIVE armed** — `state == "Armed"` and `killSwitchArmed == false`
   (`Sentinel.Module/Controllers/SentinelGoLiveController.cs`,
   `KoreNet.PreGenesisReadiness.../GoLiveControlValidator.cs`). Armed by the
   sovereign signer, not the operator alone.
2. **CEO + CFO quorum signoff** —
   `POST /api/v1/sovereign/emergency-payroll/{runbookId}/signoff/ceo-cfo-quorum`
   (signatories: CEO + CFO). Override must be armed.
3. **Ops PROCESS_ACK signoff** —
   `POST /api/v1/sovereign/emergency-payroll/{runbookId}/signoff/process-ack`.
4. **Bank-channel ACK recorded** —
   `POST /api/v1/sovereign/emergency-payroll/{runbookId}/bank-channel-ack`
   (`AckReference` must start with `ACK-`, `ACCP`, `ACSC`, `ACSP`, `MT199-ACK`,
   or `BANK-CHANNEL-ACK`; `AcknowledgedBy` = bank officer or Ops).
5. **KoreChain escrow** armed with LICK/JWT write authorization and anchored
   evidence (immutable envelope hash).
6. **Dual-human release control** (Treasury_Signer + Legal_Signer) per the
   high-value escrow workflow.

## 5. Pre-execution validation (high-value — mandatory)

Because USD 2,000,000,000,000 is ~8,000,000× the GBCC emergency auto-approval
threshold (USD 250,000), the emergency-envelope auto-path does **not** apply;
the full quorum + escrow path is required.

- [ ] **Independent source-of-funds verification** of the Investec PoF
      (`POF-CERT-INV-4ONE7-NPO-FOUNDATION-001-20260406`) and the "Infinity
      Sovereign Collateral" classification — confirm directly with Investec,
      not from the PDF alone.
      *(mandatory: independent counterparty verification at this amount band —
      no automated check can substitute for bank-direct confirmation; role:
      treasury operator; resume automation: none below the escrow path.)*
- [ ] KYC/AML clearance + sanctions screening on source and destination.
- [ ] Treasury balance reservation on the source vault ("Escrow-Pending").
- [ ] Board / treasury sign-off recorded.
- [ ] Correspondent bank confirmation for the USD leg.

## 6. Operator preflight checklist (governed production workstation)

1. `az login` with rights to Key Vault `koreconfigsa` and AKS `akskorenee-korenetprod`.
2. `kubectl` context on the production KoreNet API namespace.
3. Load secrets by **name** (never paste values): `KORE-LICK-HMAC-KEY`,
   `KORENET-JWT-SECRET` / `JWT-SECRET`,
   `SOVEREIGN-SOV-MSNYUS33-9401238847-*` (API key id/secret, client id/secret),
   `MSNYUS33-TREASURY-API-SOV-MSNYUS33-9401238847`.
4. Confirm `GET /api/v1/sovereign/emergency-payroll/corridor/status` is healthy.
5. Confirm PNR GO-LIVE = Armed and kill-switch = off.
6. Confirm no fallback/stub/test credentials are active.
7. Confirm all §4 gates show recorded + valid, and all §5 items are checked.

## 7. Gate-recording sequence (operator records each human gate, in order)

```
# 1. CEO+CFO quorum
POST /api/v1/sovereign/emergency-payroll/RB-TREASURY-INTL-INV4ONE7-MSNYUS33-2TUSD-001/signoff/ceo-cfo-quorum

# 2. Ops PROCESS_ACK
POST /api/v1/sovereign/emergency-payroll/RB-TREASURY-INTL-INV4ONE7-MSNYUS33-2TUSD-001/signoff/process-ack

# 3. Bank-channel ACK (after corridor confirmation)
POST /api/v1/sovereign/emergency-payroll/RB-TREASURY-INTL-INV4ONE7-MSNYUS33-2TUSD-001/bank-channel-ack
```

## 8. Non-executed execution call (operator runs in the governed environment)

> Secret **names** only below — supply values from Key Vault at runtime. This
> block is illustrative; it was **not** run from chat.

```text
runbooks_execute({
  runbookId: "RB-TREASURY-INTL-INV4ONE7-MSNYUS33-2TUSD-001",
  parameters: {
    sourceVaultId: "VAULT-INV-4ONE7-NPO-FOUNDATION-2T-USD",
    sourceBic: "IVESZAJJ",
    destinationBic: "MSNYUS33",
    destinationAccount: "9401238847",
    currency: "USD",
    amount: "2000000000000.00",
    valueDate: "T+0",
    purposeCode: "Sovereign Treasury Internal Movement",
    correlationId: "SOV-TREASURY-INV4ONE7-MSNYUS33-20260529"
  },
  confirmationPhrase: "CONFIRM RUNBOOK EXECUTION: RB-TREASURY-INTL-INV4ONE7-MSNYUS33-2TUSD-001",
  severity: "CRITICAL"
})
```

## 9. Expected evidence after governed execution

- `RUNBOOK_EXECUTION_AUTHORIZED` → `RUNBOOK_EXECUTION_COMPLETED` audit events
  (`korenet-infrastructure-errors`).
- KoreChain escrow anchor hash + treasury hold ID.
- UETR (lowercase UUID v4) + transaction reference.
- Bank credit confirmation (monitor; default 120-min timeout → escalate).
- Consolidated evidence pack (POP, trace ledgers, execution summary JSON).

## 10. Rollback / escalation

- If the bank rejects or there is no posting within 24h: cancel the escrow
  release, unreserve source funds, raise an incident, notify Compliance +
  Executive. *(automation-gap: monitor-timeout auto-incident + Teams routing —
  blocked on wiring the bank-credit monitor's timeout event to the incident
  workflow; until then the operator raises the incident. Escalates only this
  transfer, not the corridor.)* Do **not** mark funds visible/spendable until
  both bank credit confirmation **and** multisig release complete.

## 11. Constraint note

This handoff prepares the runbook and records intent. It does not execute the
runbook and does not bypass any gate. Execution authority, GO-LIVE arming, the
human signoffs, and the production credentials remain with the authorized
operator and approvers.
