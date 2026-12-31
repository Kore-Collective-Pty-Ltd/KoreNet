# CAMT / Statement Evidence Pull — 2026-12-19

Pulled from `POST /api/v1/connectors/{connector}/artifacts` (artifactType ACCOUNT_STATEMENT) across the payment program.

## CRITICAL HONESTY NOTICE

These artifacts are **connector-ledger evidence**, NOT bank-originated CAMT.053/054 messages.
The artifact content is the connector vault posting record (postingId, vault, amount, state).
No bank-side MT103/MT910/CAMT exists anywhere in this estate — the bank integrations do not
produce bank-originated statements. Ground truth requires actual bank statements obtained
from the banks themselves (or live bank API statement endpoints once credentials are repaired).

## Results

| Payment | Connector | State | PostingId | Vault |
|---|---|---|---|---|
| raiffeisen-l2-durr | raiffeisenbank-oberland | POSTED | POST-20261212133712-C0CD6B83 | GENODEF1MIB-TENANT-ACC-DE76701695980000635022 |
| lavi-jpm-l2 | jpmorgan | POSTED | POST-20261212134315-A420505B | CHASUS33-TENANT-ACC-KORENET-NOSTRO-USD |
| mlg-bofa-l2 | bank-of-america | POSTED | POST-20261212202907-2058C4B3 | BOFAUS3N-TENANT-ACC-138135116634 |
| mlg-wf-r-l2 | wells-fargo | POSTED | POST-20261212202947-4EC84A12 | WFBIUS6S-TENANT-ACC-2861998850 |
| mlg-wf-a-l2 | wells-fargo | POSTED | POST-20261212203937-3B5A8BD8 | WFBIUS6S-TENANT-ACC-2861998850 |
| mlg-wf-f-l2 | wells-fargo | POSTED | POST-20261212203956-0636C7F4 | WFBIUS6S-TENANT-ACC-KORENET-NOSTRO-USD |
| korecoll-capitec-l2 | capitec | POSTED | POST-20261212204034-36484B65 | CABLZAJJ-TENANT-ACC-KORENET-NOSTRO-ZAR |
| korecoll-fnb-credit-dec14 | fnb | POSTED | POST-20261214173922-65802992 | OMEGA777-NOSTRO-FIRNZAJJ-ZAR |
| korecoll-fnb-nostro-dec14 | fnb | POSTED | POST-20261214175138-27D3565B | OMEGA777-NOSTRO-FIRNZAJJ-ZAR |
| inotrah-r50m-l2-dec10 | standardbank | POSTED | POST-20261210134607-22CCD067 | SBZAZAJJ-TENANT-ACC-KORENET-NOSTRO-ZAR |
| inotrah-r50m-l1-dec10 | standardbank | POSTED | POST-20261210134044-95145B2B | SBZAZAJJ-TENANT-ACC-KORENET-NOSTRO-ZAR |
| inotrah-r500m-common-treasury | standardbank | FAIL | - | - |
| inotrah-r2720m-book | standardbank | FAIL | - | - |
| rds-eur1b-l2-dec12 | abn-amro | POSTED | POST-20261214060657-EB313F03 | ABNANL2A-TENANT-ACC-ABN-NOSTRO-EUR |

## Vault-resolution findings

Some connectors DID resolve beneficiary-specific vaults correctly:
- raiffeisen: GENODEF1MIB-TENANT-ACC-DE76701695980000635022 (Durr account vault)
- mlg-bofa: BOFAUS3N-TENANT-ACC-138135116634
- mlg-wf R+A legs: WFBIUS6S-TENANT-ACC-2861998850

Others washed into nostro vaults (the defect):
- lavi-jpm: CHASUS33-TENANT-ACC-KORENET-NOSTRO-USD (should be ACC-825097931)
- mlg-wf F leg: nostro vault while R/A legs hit the account vault — INCONSISTENT within one payment
- korecoll-capitec, korecoll-fnb, inotrah, rds: all nostro vaults

## Missing artifacts
- inotrah R500M common-treasury (XNG-MWQXL02V) and R2.72bn book (XNG-MWQX8RTM): ZERO artifacts —
  these Nov 21 crossings predate connector posting; no connector-side evidence exists at all.
  They are pure node-desk ledger entries, the weakest evidence class in the estate.