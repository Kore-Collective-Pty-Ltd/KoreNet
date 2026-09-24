# Crypto / Token Stack Register — RB-MASTER-SOVEREIGN-FULL-STACK-V1

> correlationId on every artefact. Shadow mode: NO token minting, NO chain writes, NO settlement movement.

## CRYPTO_TOKEN_STACK
| Layer | Description |
|---|---|
| Token Lifecycle | issue → reserve → settle → reconcile → retire (shadow: trace only) |
| Settlement Tokens | UV token, M1 token |
| Chain Anchoring | KoreChain decision/proof anchors |
| Hash Linking | append-only hash chain over evidence |
| Proof-of-Settlement | MT910/MT950-backed finality proof |
| Reconciliation | UETR ↔ token ↔ ledger correlation |

## Evidence artefact types
| Type | Source | Purpose |
|---|---|---|
| MT103 confirmations | SWIFT gateway | customer credit transfer evidence |
| MT950 extracts | nostro statements | balance/entry reconciliation |
| GPI trackers | SWIFT GPI | UETR lifecycle (ACSP/ACCC/RJCT/PDNG) |
| UETR tracking | RailSync UETR search | cross-rail correlation |
| Token reconciliation (UV, M1) | settlement engine | token ↔ settlement match |
| KoreChain anchors | KoreChain | immutable decision/proof anchor |
| Settlement tokens | settlement engine | tokenised settlement unit |
| Hash linkage system | proof/hash | tamper-evident chain |

## Shadow assertions
- [ ] No token minted / burned
- [ ] No on-chain write
- [ ] All reconciliations are read-only
- [ ] Every artefact carries correlationId + LICK signature reference
