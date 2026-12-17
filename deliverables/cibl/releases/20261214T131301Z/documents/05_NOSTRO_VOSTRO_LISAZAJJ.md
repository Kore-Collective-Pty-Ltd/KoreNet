# Nostro / vostro settlement details — vostro at LISAZAJJ

KoreNet's settlement vostro is held at **Mercantile Bank Limited** (bank node
`mercantile`, BIC **LISAZAJJ**), pairing
`BAP-LISAZAJJ-KORE-ZA-001`.

| Field | Value |
|---|---|
| Account name | Mercantile Vostro ZAR (KoreNet-held) |
| Account reference | `MERCANTILE-VOSTRO-ZAR` |
| Source funding account | `77777777` |
| Vault id | `LISAZAJJ-TENANT-ACC-MERCANTILE-VOSTRO` |
| Currency | ZAR |
| Account type | VOSTRO (KoreNet-held source liquidity) |
| Evidence | HYDRATE-MERCANTILE-VOSTRO-5B + HYDRATE-MERCANTILE-VOSTRO-500B; owner binding 2026-12-12 |

## How CIBL (Labuan) uses it
- **Inward to KoreNet:** credit the vostro at LISAZAJJ quoting your
  bank node `cibl` and crossing reference; the desk matches the credit
  against the OPEN crossing.
- **Outward:** settled crossings post to your member ledger and, where
  `postToLedger` + `postingEndpoint` are enabled, to your bank-side posting
  endpoint as a LICK-signed PostingExecutionRequest.
- **Reconciliation:** daily statement feed vs `nodedesk.ledger_read` output;
  variances route to the reconciliation desk.

## Your settlement identity
- Bank node `cibl` · BIC `CIBLMYLB`  (note: PROVISIONAL — confirm bank-issued BIC at H2H capture)
- Posting account (registry): `CIBL-SETTLEMENT-USD`
- Settlement scopes: swift-mx, pacs008, rtn, gpi
