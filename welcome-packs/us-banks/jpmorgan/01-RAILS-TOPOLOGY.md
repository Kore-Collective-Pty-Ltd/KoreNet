# JPMorgan Chase Bank, N.A. — Rails Topology

> KoreNet Sovereign Rails · Kore Collective (Pty) Ltd · Reg 2020/118214/07
Classification: SOVEREIGN · INSTITUTIONAL GRADE · LICK-SIGNED · FAIL-CLOSED
SECURITY / INFRASTRUCTURE — no secrets in this pack; all credentials are Key Vault pulls.

## Domestic + international rails
`JPMorgan Chase Bank, N.A.` (CHASUS33) is provisioned on the KoreNet USD corridor via the Fedwire RTGS backbone.

| Rail | Type | KoreNet enum | Notes |
|---|---|---|---|
| Fedwire | RTGS, same-day final | `BankingRailType.FEDWIRE` | Primary settlement rail; IMAD/OMAD references |
| ACH (NACHA) | Batch / same-day ACH | `BankingRailType.ACH` | SEC codes PPD/CCD/CTX; return codes R01–R85 |
| CHIPS | Large-value net settlement | `BankingRailType.CHIPS` | ~1.8T USD/day; net at end-of-day |
| SWIFT GPI | Cross-border | `BankingRailType.SWIFT_GPI` | Upgraded to ISO 20022 `pacs.008`; UETR-tracked |
| FedNow | Instant 24/7/365 | (FedNow service) | Real-time credit push |

## Routing identity
| Field | Value |
|---|---|
| BIC | `CHASUS33` |
| CHIPS UID | `0002` |
| Country | US |
| Currency | USD |
| RTGS operator | Federal Reserve (`FRNYUS33`) |
| Clearing | CHIPS Clearing House (`CHIPUS33`) |

## SWIFT / ISO 20022 message set
- **MT103** customer credit transfer → mapped to `pacs.008`
- **MT202 / COV** financial-institution transfer (cover, Method D)
- **MT910** confirmation of credit · **MT950** statement → `camt.053`
- **pacs.002** payment status (ACSP / ACCC / RJCT / PDNG) with UETR (RFC 4122 v4)

## Rail dispatch (KoreNet)
Routing is resolved by `korenet_infrastructure/banking_rails/rail_routing.py` and dispatched by
`rail_dispatcher.py` through the bank connector (e.g. `bofa_connector.py`, `wells_fargo_connector.py`,
`citibank_connector.py`, `morgan_stanley_connector.py`). All state-changing dispatch is LICK-signed,
UETR-stamped, KoreChain-anchored, and fail-closed on validation error.

## Regulators / infrastructure on this corridor
- Federal Reserve System · `FRNYUS33` — Fedwire RTGS + FedNow instant
- FDIC · `FDICUSWW` — Deposit insurance 250K USD
- Office of the Comptroller (OCC) · `OCCUUSWW` — National bank charter authority
- SEC · `SECUUSWW` — Securities regulation
- CHIPS Clearing House · `CHIPUS33` — CHIPS interbank clearing ~1.8T USD daily
- FedNow Service · `FEDNUSWW` — Instant payment rail 24/7/365
- CFTC · `CFTCUSWW` — Derivatives regulation
- FINRA · `FINRUSWW` — Broker-dealer regulation
