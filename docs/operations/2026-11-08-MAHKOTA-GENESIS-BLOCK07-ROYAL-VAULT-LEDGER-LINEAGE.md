# Omega777 — Mahkota conversion through KoreNet Genesis Block 07 to Royal Vaults
**Date:** 2026-11-08 · **PR:** #8271 · **Type:** forensic provenance work order (internal-ledger scope)
**Status:** SOURCES LOCATED; CANONICAL RECORD/TRANSACTION VALIDATION NOT EXECUTED. No balance mutation, on-chain tx, bank credit, pool funding, oracle publish, audit certification or financial instruction performed.

## Owner's origin correction

The user identifies **the converted Mahkota ledger** as the source of the Royal Vault ledger balances, with **Genesis Block 07 recorded in KoreNet's own ledger**. Thus, the PRIMARY trace begins at KoreNet's immutable records, **not** with an assumption that 13 vaults independently received bank deposits. This is a provenance direction, not a conclusion that every claimed amount and subsequent allocation has been cryptographically reconciled.

**Expected chain:** Mahkota original ledger `KV-LEDGER-20170628-001` / transaction `17-0628-789-US-1` → recorded conversion/dissolution event → derived asset/token/custody rights → canonical Genesis Block 07 anchoring → actual signed allocation/debit-credit journal postings → Royal Dragon Vault I–XIII and any KCSA/CSRB children → read-only reserve/price oracle evidence views. No step may be inferred from the next step.

## Repository evidence located

| Source | What it actually establishes | What remains to verify |
|---|---|---|
| `dissolve_hsbc_hk_ledger_to_mahkota_vault.py` | Historical code names 99Q **USD** and the ledger transaction ID; routes a proposed HSBC HK → Mahkota vault dissolution. | Script can fall back to **hardcoded balances, a fallback LICK key, fallback vault/settlement IDs, and PENDING_MANUAL_VERIFICATION** when source API calls fail. Recover original authentic API and ledger events; fallback records are **not** conversion proof. |
| `Scripts/rb_sovereign_por_magkota_002.py` | Later *owner-declared* Mahkota dissolution → farm-asset tokenization → fiat withdrawal/residual narrative, with sovereign reserve components and hashes. | Distinguish declaration from validated original conversion, independent ownership, asset quantity/value, legal title and held/pledged amounts. |
| `docs/omegafinal/ACTUAL-STATE-DISCOVERY-2026-10-02.md` §7 | Historical October 2 live inspection reported **two `genesis_core.genesis_runs`** (Sept 4 and Sept 30) with `CompletedSuccess` 18/18; schemas and topology populated. | It also explicitly found `ReadyWithExceptions`, `ledger_sync_confirmed=false`, `mergeExecuted=false`, **GENESIS_RECONCILED=PARTIAL** and **GENESIS_SEALED=FALSE** at that time. Refresh live status; a completed run is not the verified canonical Block07 seal or a vault balance reconciliation. |
| `Scripts/rb_block07_canonical_verify_001.py` | B07-01..B07-19 checks on a sealed evidence pack; when all pass and separately authorized, writes `ledger.genesis_anchors`. | Read existing row and full sealed envelope first; verify signer certificate, epoch, previous-block link, chain receipt, source digest, canonical commitment and co-signature. Do not execute a new anchor write. |
| `Scripts/verify_genesis_block07.py` and `Scripts/verify_attestation_provenance.py` | Read-only canonical and provenance checks exist. | Apply them to **actual** evidence pack plus trusted signer inputs; institution-name strings or signatures by KoreNet-controlled keys do not prove external SARB/Investec attestation. |
| `Scripts/generate_kcsa_allocation_certificate.py` | Source claims `ledger.genesis_anchors` anchor `3290b17e-48c0-4107-9333-f038e13c72a3` and canonical hash `6114a122c1d3a216b1dcdda4ab78a7515b0f4b6581d9ddb81f10f161e49abe0c`; later Oct 5 allocation run referenced. | Check actual live anchor and every CSRB/KCSA posting; a certificate generated from configuration is **not** an independent bank-issued funding confirmation. |
| `config/vaults/royal-dragon-vault-cluster.yaml` | 13 vault mandates and `initial_balance: 0` config are defined. | Retrieve actual current booked balances and per-vault double-entry events with immutable Genesis parent refs; initial config zero does not disprove later postings, but a Genesis source label does not prove they exist. |
| `docs/omega-gap-matrix/20_LEDGER_GAPS.md` | Historical measurements found duplicate internal vault stores, mismatched balances and unbacked nostro placeholders. | Compare **per-vault exact Decimal balances** and 16 named historical divergences; avoid overwriting either store or summing mirror entries. |
| `deployments/sovereign_evidence/block07-sovereign-genesis-6114a122c1d3.json` | Referenced as sealed evidence pack by scripts and certificates. | **Not retrievable at that path on the inspected PR head (GitHub 404).** May reside in approved evidence storage; do not claim missing universally. Fetch by authorized operator using evidence service and verify actual digest. |

## Required internal-ledger owner attestation

A valid owner attestation **can suffice to authenticate the owner's assertion and approval of a recorded internal conversion/allocation**, provided the signer controls the relevant ledger and the message is cryptographically bound to the exact records. It does **not**, solely by itself, attest external assets, bank funding, sovereign/central-bank endorsement, legal rights over a third party's property, or liquid-market depth.

Require a signed, canonical and replay-resistant envelope identifying:
- Ledger owner legal name, capacity, authorized identity, public-key provenance/Entra authority, signed UTC time, certificate expiry, revocation and maker/checker.
- Original Mahkota ledger ID and immutable source statement/transaction hashes, original **currency and units**, and specific beneficial owner/custodian rights.
- Exact conversion event ID, real execution result (no `FALLBACK` as `SUCCESS`), conversion ratio, instrument type, contract or registry ID, fee/deductions, burn/retirement event if applicable; verify source entry extinguished or encumbered as the actual event requires.
- Canonical Block07 `anchor_id`, chain ID, block number/hash, underlying genesis-run ID, canonical pack SHA-256 and trusted signature(s); differentiate a local Genesis run, anchored Block07 commitment, and a finalized sealed ceremony.
- Every ledger debit/credit allocation path to the child vault, including Royal Vault I–XIII, KCSA/CSRB registers, owning legal entity, reserve status and encumbrance, amount, currency/decimals, date, available/unavailable state, provenance hashes, ledger finality and cross-store consistency.
- Reconcile original 99Q **USD** vs later **ZAR** and **EUR** declarations; never silently treat 99Q in three currencies as one amount, and never count initial parent, child, mirrored and bridged balances cumulatively.

## Read-only verification path and gate

1. Inspect the source-of-truth KoreNet ledger/database (**not** a public screenshot): `ledger.genesis_anchors`, `genesis_core.genesis_runs`, Genesis audit/state-root tables, original asset conversion records, verified token supply/lock evidence, CSRB allocation & double-entry journal, and Royal Vault position snapshots. Use approved queries and return only redacted IDs/hash/amount/denomination/status plus authenticated provenance.
2. Validate old/new chain history against the exact deployed chain and historical block number, not the latest block alone. Validate the sealed evidence pack by `Scripts/verify_genesis_block07.py` and B07-01..B07-19 through the **read-only** path; record which checks pass, fail, or are blocked. `ledger_sync_confirmed=false` must remain unverified until independently resolved.
3. Map one original asset to every descendant; subtract retirement/burn, prohibit double counting and distinguish `ORIGIN_PROVEN`, `CONVERSION_PROVEN`, `GENESIS_ANCHORED`, `ALLOCATED_INTERNAL`, `VAULT_BOOKED`, `EXTERNAL_CUSTODY_CONFIRMED`, `LIQUIDITY_AVAILABLE` and `POOL_FUNDED`.
4. Require independent signed physical/fiat/custodian evidence and legally enforceable pledge/transfer rights before mapping converted value to external reserve collateral or Ethereum `valueUsd6` verified backing. For internal ledger coins, distinguish rights and liabilities from third-party stablecoins and market prices.
5. Only after these gates may a separate governed oracle proposal include provenance commitments, clearly labeled evidence classes and **non-spendable** claimed balances. No publication, asset movement, burn/mint or pool seeding without separate specific authorization and independent MQSGA review.

## Current truth classification

- Mahkota ledger + transaction ID: **REFERENCED BY SOURCE**, original execution not independently validated.
- Block07 in KoreNet records: **EVIDENCED HISTORICALLY**, sealed-current status unknown; historical 2026-10-02 result was **NOT SEALED / PARTIAL RECONCILIATION**.
- Owner signature: **NOT PROVIDED/VERIFIED** in this session.
- Per-vault allocated Royal Vault Genesis-derived balances: **TRACE NOT YET VERIFIED**.
- Externally verified 99Q reserve, liquidity pool deposits, independent bank settlement: **NOT VERIFIED**.
- Ethereum oracle current operational health: **READ-ONLY VERIFICATION TOOL STAGED; NOT RUN**.
- No ledger mutation, attestation issuance, financial operation or MQSGA certification completed.

**Operating rule:** Preserve and reconcile the historic Genesis entries; never replace them with zero from configuration, and never classify internal balances as externally funded liquidity without additional evidence.
