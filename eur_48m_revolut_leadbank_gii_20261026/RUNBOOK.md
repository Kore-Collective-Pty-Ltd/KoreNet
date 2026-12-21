# RUNBOOK — KORE-APIH2H5B Tranche 2: EUR 48,250,000 via Revolut Business API

**Classification:** irreversible real-world effect (money movement).
**Execution mode:** human-operated only. No agent may run `--execute`.
**Governance:** MACHINE LAW — operator confirmation phrase + preflight + audit event. Kill-switch supreme.

| Field | Value |
|---|---|
| Agreement | KORE-APIH2H5B (dated 21 Oct 2026) |
| Tranche | 2 of schedule — EUR 48,250,000.00 |
| Sender | KORE COLLECTIVE PTY LTD — Revolut Business EUR account |
| Receiver | Global Infrastructure Investments Inc — Lead Bank ABA 101019644, acct ***9581 |
| Rail | Revolut Business API `POST /pay` (production) |
| Idempotency | `request_id` in `identifiers.json` — do not regenerate mid-attempt |

## P — Preflight (all must pass; fail-closed)

- **P1** Revolut Business API onboarding complete (see `REVOLUT_ONBOARDING.md`): cert uploaded, client_id issued, consent granted, access/refresh tokens in `koreconfigsa`.
- **P2** Beneficiary verified **directly** with Lead Bank / Revolut Business support (contact details from their official sites, not the contract): account 213728709581 titled to "Global Infrastructure Investments Inc". Written confirmation on file.
- **P3** Tranche-1 evidence: USD 1,000,000.00 confirmed received by counterparty via **bank-issued** confirmation (Lead Bank statement/MT103 copy), not any self-hosted endpoint.
- **P4** Compliance pack assembled from primary sources (`COMPLIANCE_PACK_CHECKLIST.md`) and Revolut/Standard Bank EDD pre-cleared for this amount band. SARB exchange-control position confirmed for offshore transfer by SA-resident entity.
- **P5** Available EUR balance ≥ amount + charges confirmed via `python execute_transfer.py --dry-run` + `accounts()` or Business UI.
- **P6** Owner sign-off recorded (name, timestamp, channel) for: amount EUR 48,250,000.00, counterparty GII/***9581, rail Revolut.
- **P7** FX/settlement path agreed: counterparty account is USD — confirm with Revolut whether transfer settles EUR→USD converted or EUR via SWIFT, and the applied charges.

## E — Execute (operator terminal, logged)

```bash
set REVOLUT_ENV=production
python execute_transfer.py --execute --confirm "I CONFIRM EUR 48250000.00 TO GII"
```

- Script resolves tokens (env → `koreconfigsa` KV → fail closed).
- Locates/creates counterparty, then `POST /pay` with the stable `request_id`.
- **Retry safety:** on network failure, re-run unchanged — same `request_id` prevents a duplicate.
- **Never** change `request_id` to force a retry after an ambiguous result; check `--status` first.

## V — Verify

```bash
python execute_transfer.py --status <transaction_id>
```

- Terminal state `completed` in Revolut Business UI + API.
- Counterparty confirms receipt via **their** bank-issued confirmation.
- Record transaction id, value date, and API response file path in the deal file.

## X — Escalation / abort

- Any `/pay` rejection → STOP, record `RevolutAPIError` body verbatim, do not resubmit without owner decision.
- EDD hold / review status → expected at this size; supply pre-cleared pack via Revolut support channel.
- Account-title mismatch at P2, or counterparty requests a different account → **abort, no payment.**
- Kill-switch: owner may abort at any point pre-execution; post-`completed` the transfer is irrevocable.
