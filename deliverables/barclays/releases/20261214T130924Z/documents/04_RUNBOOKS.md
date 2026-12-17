# Runbooks — Barclays Bank UK PLC

## Local onboarding sequence (sandbox)

| Step | Procedure | Exit proof |
|------|-----------|------------|
| R1 | Bundle verification (`manifest.json` SHA-256 sweep) | all hashes match |
| R2 | mTLS handshake to `https://api-sandbox.korenet.cloud` using `credentials/mtls/` | TLS 1.3, client cert accepted |
| R3 | JWT auth: call tenant-scoped status with `credentials/jwt/barclays_sandbox.jwt` | 200 + aud `korenet-fleet` |
| R4 | LICK signing: sign a dry-run payload; verify headers | `X-Kore-LICK-*` accepted |
| R5 | Rails capture: complete `onboarding/rails-capture.html` | validated capture record |
| R6 | Nostro credit: fund vostro at LISAZAJJ (see doc 05) | MT910 / credit evidence |
| R7 | Desk crossing dry-run: create → match → settle in sandbox | OPEN→MATCHED→SETTLED audit trail |
| R8 | Reconciliation read: pull member ledger (`readLedger`) | statement matches ledger |
| R9 | Sign-off: forms D/E approval register | named approver signature |

## Registered desk operations (gated — exact phrases required)
- `CONFIRM USETTL ADMISSION: barclays` — admit manifest (CIBL-class banks only)
- `CONFIRM NODE DESK CROSSING: <reference>` — open crossing
- `CONFIRM NODE DESK MATCH|SETTLE|REJECT: <crossingId>` — transitions
- `CONFIRM LEDGER POST: <reference>` / `CONFIRM LEDGER SYNC: barclays`
- `CONFIRM BANK POST: <reference>` — member bank-side posting
- `CONFIRM MEMBER FLAGS: barclays` — capability flags
- `CONFIRM SETTLEMENT PROPOSE: <runbookId>` — governed fleet runbook proposal
