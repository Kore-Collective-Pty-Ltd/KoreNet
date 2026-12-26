# African Financial Regulatory Authority KoreNet/USETTL Welcome Pack — Genesis Block 07

## Member identity

| Field | Value |
|---|---|
| Bank node id | `afra` |
| BIC | `AFRAZAJJ` |
| USETTL pairing id | `BAP-AFRAZAJJ-KORE-ZA-001` |
| Membership | ADMITTED (all rights: postToLedger, readLedger, syncLedger) |
| Node desk | `https://afra-agent-node.korenet.cloud` (live) |
| Supernode | `sn-bank-za-afra` (akskoreneet, ns korenet) |
| Tenant host | `https://afra.korenet.cloud` |
| Admin host | `https://afraadmin.korenet.cloud` |
| Onboarding wizard | `https://banks.korenet.cloud/` — select your own stack (site / USETTL / wizard) |
| Authentication | mTLS TLS 1.3 + Entra RS256 JWT + LICK HMAC |
| Tenant runbook | `RB-AFRA-TENANT-ONBOARD-001` |

## Genesis-07 vault estate (m00liqroot)

| Vault | Currency | Amount | State |
|---|---|---|---|
| `M00LIQROOT-AFRA-GENESIS07-ZAR` | ZAR | 500,000,000,000 | created + funded, locked/QUARANTINED |
| `M00LIQROOT-AFRA-GENESIS07-USD` | USD | 500,000,000,000 | created + funded, locked/QUARANTINED |
| `M00LIQROOT-AFRA-GENESIS07-M1` | M1 (KUSDv2, KoreChain 7777) | 4,000,000,000,000 | created + funded, locked/QUARANTINED |

Source: sealed CSRB allocation register amendment v1.31 (ALLOC ids per bank),
disbursed under RB-BANK-VAULT-CREATE-001 / RB-BANK-VAULT-FUND-001. Anchor
BLOCK07_GENESIS under the m00liqroot root.

## Nostro / vostro estate

- Nostro `777-AFRAZAJJ` hosted at Mercantile (LISAZAJJ) — activated by USETTL crossing.
- Nostro `777-AFRAZAJJ` hosted at KoreNet (KOREZAJJ) — activated by USETTL crossing.
- Vostro mirrors at `AFRAZAJJ-TENANT`: `777-AFRAZAJJ` (Mercantile leg) and
  `777-AFRAZAJJ-KORE` (KoreNet leg).

## Included rails

- USETTL universal settlement (node-desk crossings, unified settlement mode)
- Banking connector `/api/banking/`, messaging `/api/rails/`, settlement `/api/settlement/`
- Tenant platform `/api/tenant/`, settlement control `/api/settlement-control/`
- Ledger sync subscription `afra-ledger-sync` on rail-events

## Credential handling

No credential values are stored in this pack. Initial credentials were minted
into Azure Key Vault `koreconfigsa` on 2026-12-24 — see CREDENTIALS.md for the
exact object names. The onboarding wizard at `https://banks.korenet.cloud/`
binds them to your operator identities at enrolment.
