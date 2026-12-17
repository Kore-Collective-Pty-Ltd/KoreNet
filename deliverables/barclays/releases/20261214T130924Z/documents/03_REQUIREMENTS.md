# Credential & evidence requirements — Barclays Bank UK PLC

## What the bank must supply (via `onboarding/rails-capture.html` or the portal)

| # | Item | Used for |
|---|------|----------|
| 1 | H2H endpoint(s) (host, port, protocol: SFTP/EBICS/API) | production rails |
| 2 | Bank public trust chain / TLS pinning policy | mTLS + egress |
| 3 | SWIFT RMA status on `BUKBGB22` | swift-mx / pacs.008 / gpi legs |
| 4 | Nostro account details held for KoreNet (CCY, IBAN/AC, statement format) | settlement legs |
| 5 | Statement feed format (MT940/942, camt.052/053, ISO 20022) | reconciliation |
| 6 | Ops + treasury + compliance named contacts | escalation register |
| 7 | Settlement windows / cut-offs for GBP and corridor CCYs | scheduling |
| 8 | Sanctions / prohibited-route rules to enforce on corridor flows | compliance screen |
| 9 | Bank-side posting endpoint (if bank ledger posting is in scope) | `postingEndpoint` |
| 10 | Sandbox test evidence (mTLS handshake, JWT verify, LICK sign, pacs.008 dry-run) | certification |

## What KoreNet supplies
Tenant record `BUKBGB22-TENANT`, portal `barclays.korenet.cloud`, sandbox + production API
surfaces, this credential bundle, rail configuration, reconciliation surfaces,
certification review, and the USETTL membership record.
