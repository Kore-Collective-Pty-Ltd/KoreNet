# SAS API (sasapi.online) — Counterparty Due-Diligence Record

| Field | Value |
|---|---|
| Counterparty | "SAS API" — sasapi.online |
| Prepared by | HardKore Team (engineering), for Lex / The Dominatrix review |
| Basis | Provider-supplied documents (SAS API instructions, RAW-file sender procedure, SFTP upload procedure and WhatsApp images), plus public registry and chain reads performed around 2026-11-30 |
| Status | **OPEN — NOT CLEARED FOR FUNDS** |
| PII | None in this file. A passport image appears in one provider document; it is not stored in the repository and must not be logged. |

## 1. Scope and data examined

- Provider instructions describing a pay-first crypto requirement: deploy a contract, then submit the TXID.
- The provider's JSON transaction-file process and SFTP procedure for `sasclient@172.237.38.157:22`.
- The provider's status endpoint format: `https://172.237.38.157/payment/<id>`.
- Public chain data for wallet `0x45C3be074118858dDd07cbe6f08C44117ba94390`, obtained from Blockscout.
- RDAP registry data for `sasapi.online` and IP address `172.237.38.157`.

## 2. Data limitations

- The documents do not identify the blockchain network. Ethereum mainnet and Optimism returned usable data; BSC, Base, Polygon and Arbitrum could not be queried successfully (403 or 404 responses).
- No regulator-register check was performed because the provider supplied no licence or registration number.
- Chainabuse requires an API key and could not be queried. The absence of an identified public scam report does **not** establish that the wallet or domain is safe.
- Public-registry and chain readings reflect observations made around 2026-11-30 and may have changed.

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

## 4. Patterns and risk indicators

These are **inferences**, not findings of fraud. Other explanations are possible, such as test tokens or an early-stage project.

- **I1 – Self-minted, non-canonical "stablecoin" balances (F2, F3).** Large balances of tokens that the holder can mint, under names that resemble real assets (USDT, a bank name), have no shown redeemable value. They must not be treated as proof of funds. *Confidence: High that the balances are not canonical USDT; Low on intent.*
- **I2 – Address-poisoning-like transfers (F4).** Small transfers of look-alike tokens to addresses that share a prefix and suffix match a known address-poisoning pattern. *Confidence: Moderate. Other explanations have not been ruled out.*
- **I3 – Young, anonymous infrastructure (F5, F6).** A domain under three months old with a redacted registrant, and a bare IP on a rented VPS, give no institutional identity assurance.
- **I4 – Pay-first crypto requirement.** The sender must create an on-chain transaction before any processing is shown, which moves value before counterparty performance is proven.
- **I5 – Weak transport guidance (F7, F8).** Disabling TLS checks and accepting a first-seen SSH fingerprint both expose the channel to interception.

## 5. Unknowns and data still required

1. The legal entity name, jurisdiction and registration number, together with all applicable payment, VASP or EMI licences and corresponding regulator register entries.
2. The blockchain network and token contract address used by the "deploy a contract / TXID" step.
3. A signed SHA-256 SSH host-key fingerprint supplied independently of the in-band status channel.
4. The TLS certificate, or full certificate chain, used by the status endpoint.
5. A confirmed JSON response schema and acknowledgement vocabulary, including at least `PENDING`, `COMPLETED` and `FAILED`.
6. Independent evidence of settlement finality, rather than the provider's self-reported status, such as a bank statement credit or confirmation from an independent node or block explorer.
7. KYC and beneficial-ownership evidence for the signatories. These checks must be completed through the approved KYC process, not through this repository.

### Rail-readiness scope

The SAS rail remains **HOLD** until the provider and the proposed environment
for the specific rail, scheme, currency and corridor are supported by sufficient
evidence.

Readiness requires:

- Confirmation of provider entitlement and an authenticated channel, including
  independently supplied SSH host-key and TLS trust material.
- Provider acceptance and a rail-provisioning desk record with traceable
  provenance and validation receipts. Configuration alone does not establish
  readiness.
- External finality evidence, ledger posting and zero unexplained reconciliation
  variance before any settlement claim. A provider status or acknowledgement
  is not settlement finality.
- Signed runtime receipts, authoritative readback and a successful retest.
  Missing, conflicting, revoked or invalid evidence keeps the affected rail on
  hold.

An unknown submission outcome must be reconciled and resolved before any retry;
blind retries are prohibited. These criteria are readiness requirements and do
not represent a determination that SAS has satisfied them. The bank-rail
provisioning process is documented in the
[rail provisioning runbook](../../site/usettl/resources/21_RUNBOOK_RAILS_PROVISIONING.md).

## 6. Controls already enforced in KoreNet tooling

| Control | Where |
|---|---|
| RAW and JSON files are produced deterministically. Live output is refused until the layout has been confirmed by the provider. | `RB-SAS-RAW-FILE-PRODUCE-001` |
| SFTP submission requires the exact confirmation phrase, an armed PNR, a clear kill switch, a signed approval envelope, a statement-evidenced funds hash, beneficiary verification, a pinned host key, idempotency, exclusive-create semantics without overwrite, and no automatic retry. | `RB-SAS-SFTP-SUBMIT-001` |
| JSON submissions require independent on-chain evidence that is bound to the approval by SHA-256 (`ONCHAIN_EVIDENCE_VERIFIED`). | `RB-SAS-SFTP-SUBMIT-001` |
| Status reads use pinned or CA-verified TLS (`-k` is prohibited) and are recorded as `PROVIDER_SELF_REPORTED` with `settlementEvidence: false`. | `RB-SAS-STATUS-CHECK-001` |
| The submit runbook remains `status: BLOCKED` until items 1–5 in section 5 are resolved. | `config/runbooks/RB-SAS-SFTP-SUBMIT-001.yaml` |

## 7. Recommendation

**HOLD. Do not transfer funds or create on-chain value for SAS API** until:

- Lex and The Dominatrix confirm the legal entity, licence status and sanctions-screening result.
- The provider supplies, through an authenticated channel, the SSH host-key fingerprint, TLS certificate or CA chain, blockchain network and token contract, and confirmed response schema.
- The owner provides written approval of the counterparty.

Any trial must use the smallest amount capable of exercising the complete gated
runbook path and must not establish authority for larger transactions.

## 8. Methodology

This review used public Blockscout explorer pages for chain data, RDAP for
domain and IP data, and the supplied documents for provider claims. No funds
were moved, no file was uploaded and no connection was made to the SAS SFTP or
HTTPS endpoints during preparation of this record.
