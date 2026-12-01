# SAS API (sasapi.online) — Counterparty Due-Diligence Record

| Field | Value |
|---|---|
| Counterparty | "SAS API" — sasapi.online |
| Prepared by | HardKore Team (engineering), for Lex / The Dominatrix review |
| Basis | Provider-supplied documents (SAS API instructions, RAW-file sender procedure, SFTP upload procedure, WhatsApp images) and public registry / chain reads around 2026-11-30 |
| Status | **OPEN — NOT CLEARED FOR FUNDS** |
| PII | None in this file. One provider document has a passport image; it is not stored in the repo and must not be logged. |

## 1. Scope and data examined

- The provider's instructions: a pay-first crypto requirement (deploy a contract, then supply the TXID), a JSON transaction file, upload over SFTP to `sasclient@172.237.38.157:22`, and a status lookup at `https://172.237.38.157/payment/<id>`.
- Public chain data for the wallet `0x45C3be074118858dDd07cbe6f08C44117ba94390`, from a Blockscout explorer read.
- WHOIS/RDAP records for `sasapi.online` and for IP `172.237.38.157`.

## 2. Data limitations

- The documents do not state the blockchain network. Only Ethereum mainnet and Optimism returned data; BSC, Base, Polygon and Arbitrum could not be read (403/404).
- No regulator register was checked, because the provider cites no licence or registration number.
- Chainabuse needs an API key, so it was not searched. Finding no public scam reports does **not** show the wallet or domain is safe.
- All public readings are as observed around 2026-11-30 and may have changed.

## 3. Verified findings

| # | Finding | Source | Confidence |
|---|---|---|---|
| F1 | The wallet is an externally owned account (EOA) on Ethereum mainnet: 108 transactions, 146 token transfers, first seen 2025-01-13, last active 2026-11-28, about 0.0001139 ETH. | Blockscout (eth mainnet) | High |
| F2 | The wallet holds three "LCISA" tokens, each with a 3B supply, one holder, created 2026-11-25. | Blockscout token holdings | High |
| F3 | The wallet holds about 22.7B "USDT" at a non-canonical contract `0x4e1882d3…0F9e`. The canonical Tether contract is `0xdAC17F95…1ec7`. It also holds a "DeutscheBankUSDT" token. | Blockscout | High |
| F4 | The wallet sends small ETH amounts and look-alike Unicode "ETH" tokens to addresses that share a prefix and suffix pattern (`0x6af6…bd58`). | Blockscout transfers | Moderate |
| F5 | `sasapi.online` was registered on 2026-09-15 through Namecheap. The registrant is redacted, it uses default Namecheap DNS, has no DNSSEC, and expires 2027-09-15. | RDAP | High |
| F6 | `172.237.38.157` belongs to Linode/Akamai `NET-172-232-0-0-1` (US registrant), so it is a rented VPS. The "Mumbai" location claim is not verified. | ARIN RDAP | High |
| F7 | The provider tells senders to check status with `curl -sk`, which turns off TLS certificate verification. | Provider document | High |
| F8 | The SFTP procedure tells the sender to "verify the fingerprint", but no SSH host-key fingerprint has been supplied. | Provider document | High |
| F9 | The procedure says the status endpoint returns the provider's own view of the transaction. No bank, SWIFT, or chain-finality evidence is described. | Provider document | High |

## 4. Patterns and risk indicators (inference — labelled)

These are **inferences**, not findings of fraud. Other explanations are possible, such as test tokens or an early-stage project.

- **I1 – Self-minted, non-canonical "stablecoin" balances (F2, F3).** Large balances of tokens that the holder can mint, under names that resemble real assets (USDT, a bank name), have no shown redeemable value. They must not be treated as proof of funds. *Confidence: High that the balances are not canonical USDT; Low on intent.*
- **I2 – Address-poisoning-like transfers (F4).** Small transfers of look-alike tokens to addresses that share a prefix and suffix match a known address-poisoning pattern. *Confidence: Moderate. Other explanations have not been ruled out.*
- **I3 – Young, anonymous infrastructure (F5, F6).** A domain under three months old with a redacted registrant, and a bare IP on a rented VPS, give no institutional identity assurance.
- **I4 – Pay-first crypto requirement.** The sender must create an on-chain transaction before any processing is shown, which moves value before counterparty performance is proven.
- **I5 – Weak transport guidance (F7, F8).** Disabling TLS checks and accepting a first-seen SSH fingerprint both expose the channel to interception.

## 5. Unknowns and data still required

1. Legal entity name, jurisdiction, registration number, and any payments, VASP or EMI licence, with the regulator register entry.
2. The blockchain network and the token contract for the "deploy a contract / TXID" step.
3. The SSH host-key fingerprint (SHA-256), delivered out-of-band and signed.
4. The TLS certificate, or the CA chain, for the status endpoint.
5. A confirmed JSON schema and acknowledgement vocabulary (PENDING/COMPLETED/FAILED codes).
6. Evidence of settlement finality other than the provider's self-reported status, such as a bank statement credit or a confirmation from an independent node or explorer.
7. KYC and UBO for the signatories. This must go through the KYC process, not the repo.

### Rail-readiness scope

The SAS rail remains **HOLD** pending evidence specific to the provider, rail,
scheme, currency, corridor, production environment and release. Evaluate:

- Provider entitlement and the authenticated channel, including independently
  supplied host-key and TLS trust material.
- Provider acceptance and a rail-provisioning desk event with traceable
  provenance and validation receipts. Configuration alone is not readiness.
- Independently readable external finality, ledger posting and zero unexplained
  reconciliation variance before claiming settlement; a provider status or
  acknowledgement alone is not finality.
- Signed runtime receipts, authoritative readback and retest. Missing,
  conflicting, revoked or invalid evidence keeps the affected rail on hold.

An unknown submission outcome must be queried and reconciled before any retry;
blind retries are prohibited. These are readiness requirements, not evidence
that SAS has met them. The bank-rail provisioning process is described in the
[rails provisioning runbook](../../site/usettl/resources/21_RUNBOOK_RAILS_PROVISIONING.md).

## 6. Controls already enforced in KoreNet tooling

| Control | Where |
|---|---|
| RAW and JSON files are produced deterministically. Live output is refused until the layout is provider-confirmed. | `RB-SAS-RAW-FILE-PRODUCE-001` |
| SFTP submission needs the exact confirmation phrase, an Armed PNR, a clear kill switch, a signed approval envelope, a statement-evidenced funds hash, beneficiary verification, a pinned host key, idempotency, exclusive-create without overwrite, and no automatic retry. | `RB-SAS-SFTP-SUBMIT-001` |
| JSON submissions also need independent on-chain verification, bound by SHA-256 into the approval (`ONCHAIN_EVIDENCE_VERIFIED`). | `RB-SAS-SFTP-SUBMIT-001` |
| Status reads use pinned or CA-verified TLS (never `-k`). They are recorded as `PROVIDER_SELF_REPORTED` and `settlementEvidence: false`. | `RB-SAS-STATUS-CHECK-001` |
| The submit runbook stays `status: BLOCKED` until items 1–5 in section 5 are closed. | `config/runbooks/RB-SAS-SFTP-SUBMIT-001.yaml` |

## 7. Recommendation

**HOLD. Do not transfer funds or create on-chain value for SAS API** until:

- Lex / The Dominatrix have confirmed the entity, licence and sanctions screening;
- the provider has supplied the host-key fingerprint, the TLS certificate, the network/token, and a confirmed schema through an authenticated channel;
- the owner has approved this counterparty in writing.

Any trial should be the smallest amount that passes the full gated runbook path, and must not be treated as authority for larger amounts.

## 8. Methodology

Chain data was read from public Blockscout explorer pages; domain and IP data from RDAP; provider claims from the supplied documents. No funds were moved, no file was uploaded, and no connection was made to the SAS SFTP or HTTPS endpoints in preparing this record.
