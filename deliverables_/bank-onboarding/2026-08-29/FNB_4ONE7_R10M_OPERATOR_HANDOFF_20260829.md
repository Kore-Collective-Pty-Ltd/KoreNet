# FNB 4one7 ZAR 10 Million Operator Handoff

**Status:** `NOT_SUBMITTED`  
**Execution status:** `NOT_EXECUTED`  
**Bank instruction sent:** `false`  
**Correlation ID:** `6786aa93-d39c-44cc-8888-a93e2af622df`

This handoff records the requested payment intent for an authorized FNB operator. It does not authorize, initiate, or represent completion of a payment.

## Payment Intent

| Field | Value |
|---|---|
| Amount | ZAR 10,000,000.00 |
| Source institution | First National Bank (`FIRNZAJJ`) |
| Source vault ID | `FNB-ZAR-VAULT-4ONE7-MOVEMENT-627921` |
| Beneficiary | MBELE AND MBELE GROUP (PTY) LTD |
| Beneficiary registration | `2011/146434/07` |
| Beneficiary bank | First National Bank (`FIRNZAJJ`) |
| Beneficiary account | FNB Gold Business Account ending `5596` |
| Beneficiary branch code | `223526` |
| Requested value date | T+0, subject to FNB acceptance |
| Proposed runbook | `RB-FNB-4ONE7-R10M-001` |

The full beneficiary account number must be read by the authorized operator from the source PDF. It is intentionally not duplicated in this repository handoff.

## Source Evidence

- FNB account-confirmation PDF: `C:\Users\BryanMaiden\Downloads\e2f1100dd5e61ebe67ec001ee504494d.pdf`
- PDF SHA-256: `7f02086d10a4d3919447efd22299c983e82052071eb5de9aa6fb664a6e63fc84`
- PDF issue date: `2026-08-29`
- FNB electronic-stamp reference: `VODS6CQX44TQ`
- Extraction validation: two independent PDF parsers agreed on the material account-confirmation fields.
- Authenticity requirement: validate the electronic stamp through FNB's official channel before instruction capture.

## Mandatory Operator Checks

- [ ] Validate the PDF reference and account number through FNB's official letter-verification channel.
- [ ] Confirm the beneficiary name, registration number, account number, account type, and branch code match the verified FNB result exactly.
- [ ] Confirm `FNB-ZAR-VAULT-4ONE7-MOVEMENT-627921` exists in the authoritative FNB/KoreNet production registry.
- [ ] Confirm at least ZAR 10,000,000.00 cleared and available, excluding unverified fixture, credit-line, or synthetic balances.
- [ ] Confirm the source account mandate permits this payment and record maker-checker approvals.
- [ ] Complete KYC/AML, sanctions, purpose-code, and balance-reservation checks.
- [ ] Mint and persist a unique UETR, transaction reference, end-to-end ID, and idempotency key.
- [ ] Confirm the FNB payment entitlement and duplicate-submission contract.
- [ ] Obtain a valid short-lived RS256 approval envelope bound to the exact parameter hash.
- [ ] Confirm PNR is `Armed` and the kill switch is clear at execution time.

## Deployment Evidence

| Check | Result |
|---|---|
| Live executor image | `korenetsacr.azurecr.io/mcp/runbook-executor@sha256:eaa7ce9caf94cff033df2e939762a32fe6cfc03f780f13bed9532187dd145c15` |
| Executor readiness | `2/2` ready and available; zero pod restarts |
| Live runbook registration | Registered and enabled |
| Implementation status | `READY` |
| Executable | `true` |
| Direct execution supported | `true` |
| Source and amount controls | Fixed to the vault and ZAR 10,000,000.00 in this handoff |
| Beneficiary control | PDF hash and pain.001 account hash validated before network access |
| Idempotency control | UETR-bound |
| Balance control | Authenticated cleared-balance check at execution time |
| Final status boundary | Submission only; bank status remains pending until independently confirmed |

The payment remains `NOT_SUBMITTED` until the authorized operator supplies the execution parameters and all payment-time gates pass. The dated ZAR 29.9 million FNB runbook must not be reused because its amount and transaction context differ.

## Required Runbook Parameters

The operator must bind these fields to the final reviewed implementation without changing the payment intent:

- `amount`: `10000000.00`
- `currency`: `ZAR`
- `sourceVaultId`: `FNB-ZAR-VAULT-4ONE7-MOVEMENT-627921`
- `debtorAccount`: authoritative account resolved from the source vault
- `creditorAccount`: full account number from the hash-verified PDF
- `creditorName`: `MBELE AND MBELE GROUP (PTY) LTD`
- `creditorBic`: `FIRNZAJJ`
- `creditorBranchCode`: `223526`
- `bopCode`: operator/compliance supplied
- `purposeCode`: operator/compliance supplied
- `uetr`, `trn`, `endToEndId`, `idempotencyKey`: newly minted and persisted
- `executionIntentObject`: exact Tier-2 payment intent

## Handoff Disposition

**Disposition:** `READY_FOR_AUTHORIZED_OPERATOR_HANDOFF`

The production executor lists `RB-FNB-4ONE7-R10M-001` as registered, executable, enabled, and ready. This means the handoff may be given to the authorized operator; it does not mean the payment has been approved or submitted.

When those checks pass, give the operator both:

1. This handoff document.
2. The original hash-verified FNB account-confirmation PDF. The operator needs its full beneficiary account number and must verify the electronic stamp through FNB.

The operator must then prepare the pain.001 instruction, mint the UETR and transaction ID, obtain the parameter-bound RS256 approval envelope, and type the exact confirmation phrase shown by the governed executor. No payment, settlement, ledger, vault, or bank state was changed while preparing this document.