# Mahkota Vault — forensic chain-of-evidence and Omega777 gate
Date: 2026-11-08 | Incident: OMEGA777-MAHKOTA-FORENSIC-001 | Severity: CRITICAL
Status: BANK FINALITY NOT VERIFIED; NO CERTIFICATION OR REAL-VALUE ACTIVATION
Parent workstream: PR #8271, Omega777 security swarm convergence and MQSGA.

## Evidence reviewed
User-provided 8-page `Mahkota_Vault_Comprehensive_Certificate_Pack_20251018_233459.pdf` (ReportLab-produced 2025-10-18; exact uploaded PDF SHA-256 `86b554a0054aba6a315a113f9b770851b4de7160d4a794fca98ca7c8934c2da5`).
Claims USD **99,000,000,000,000,000.00** from HSBC Hong Kong via ledger `KV-LEDGER-20170628-001`, internal transaction `17-0628-789-US-1`, to `MAHKOTA-VAULT-20251018225553`.
This review used **PDF bytes and static repository code/reports only**, NOT HSBC access, live Azure SQL/AKS, BNM approval, chain RPC or external SWIFT evidence.

## Findings — direct source-based
1. **Upstream source-of-funds failure becomes synthetic data.** `dissolve_hsbc_hk_ledger_to_mahkota_vault.py:verify_ledger_exists()` returns a constructed source ledger with `balance: AMOUNT` after non-200 or exception, rather than refusing to continue; the constant AMOUNT is 99 quadrillion. `get_or_create_mahkota_vault()` returns locally generated vault ID if API registration fails.
2. **Original dissolution and settlement were not confirmed.** That same script returns `DISS-FALLBACK-*` and `SETTLE-FALLBACK-*` plus `PENDING_MANUAL_VERIFICATION` after API exceptions. This matches `HSBC_HK_Ledger_Dissolution_Summary_20251018_225554.txt` (2025-10-18 22:55 UTC).
3. **Finality claims conflict with fallback statuses.** `M1_Funds_Audit_Summary_20251018_230231.txt` headlines `FINALIZED AND LOCKED`, but leg statuses are `LOCKED_FALLBACK`, `FINALIZED_FALLBACK`, `BROADCAST_FALLBACK`. PDF pp. 3-4 repeats these ID values and asserts 12-system completion without per-target bank-origin or bus receipts.
4. **The PDF is generated from constants, not independent evidence.** `generate_mahkota_comprehensive_certificate_pack.py` hardcodes amount, IDs, `BLOCKCHAIN_ANCHOR`, `CERTIFICATE_HASH` and `DIGITAL_SEAL`. `generate_black_screen()` draws the p.6 “PRODUCTION MODE” terminal image from static text, and the signatory table is built from a names list; these features do not demonstrate execution, 2-of-2 signatures, notarization or a chain receipt.
5. **Verification QR contains plain text only.** PDF p.2 QR decodes to `VAULT:MAHKOTA-VAULT-20251018225553|AMOUNT:9.9e+16|CURRENCY:USD|ANCHOR:49347551-e817-4c88-b553-802b11401a65`. No verification URI or signed proof. PDF p.7 `CERTIFICATE_HASH`, `DIGITAL_SEAL`, `BLOCKCHAIN_ANCHOR` values are UUID-shaped and do not constitute a cryptographic digest, public-chain tx hash or verifiable seal.
6. **Hardcoded authentication fallback.** `dissolve_hsbc_hk_ledger_to_mahkota_vault.py:get_lick_signature()` uses a hardcoded `LICK_HMAC_KEY` fallback when the environment key is missing; do not use this as proof of unique signer authorization. Check current deployed version and rotate any affected real key via approved change.
7. **Cross-period corroboration still shows fallback.** `M1_Funds_Audit_Pack_20260429_150348.json` lists all 12 broadcast outcomes as `FALLBACK` although aggregate `broadcastStatus` is `COMPLETE`. This file is a separate April 2026 run, NOT authenticated evidence of the Oct 2025 broadcast.
8. **Current source has partial improvements, but is not live proof.** `finalize_m1_settlement_and_broadcast.py` distinguishes `apiOk`/failed outcomes and tracks Azure SQL writes. A ledger or SQL row alone is not HSBC debit, beneficiary bank credit, LICK two-person authorization, ULL contract finality or M1 designation.
9. **External institutional status unverified.** HSBC publicly uses SWIFT/BIC `HSBCHKHHHKH`, but BIC validity is not payment evidence. BNM regulatory authorization, official source-bank advice, audited custody and third-party verification have not been supplied. See https://www.expat.hsbc.com/help/fund-account/ and https://www.bnm.gov.my/list-of-licensed-financial-institutions .

## Evidence status
| Claim | Current independent evidence | Gate |
|---|---|---|
| HSBC source ledger and USD 99 quadrillion | No authenticated bank-side record | BLOCKED |
| Ledger dissolution / transferred value | 2025 original `PENDING_MANUAL_VERIFICATION` fallback | FAILED |
| Vault registered and holds cleared funds | Local/generated vault ID possible; no bank custody receipt | BLOCKED |
| LICK 2-of-2 authorized | Named persons in PDF, no independently verifiable two-party approvals | BLOCKED |
| Settlement finality | `LOCKED_FALLBACK` and fabricated-report hazard | FAILED |
| ULL + 12 systems | `BROADCAST_FALLBACK`; per-recipient delivery receipts absent | BLOCKED |
| Blockchain signature / notary | UUID-like constants and QR payload; no independently verified signature | BLOCKED |
| Central bank regulation, M1 and liquidity | Claims only; no regulator or issuer attestation | BLOCKED |
| Bank visibility / spendable balance | No external bank credit or authoritative availability proof | BLOCKED |

## Benjii Prime read-only forensic swarm fan-out — proposed, NOT dispatched
- **Prime:** open `OMEGA777-MAHKOTA-FORENSIC-001`, assign signed read-only evidence jobs and approvals, retain fail-closed policy.
- **Inspector Gadget:** prioritize hardcoded fallback key, certificate misstatement, JWT/superadmin privileges, signature proof, maker-checker and control-plane key hygiene; prepare human-reviewed remediation PRs.
- **Sniff Sniff:** match source ID, internal transaction, vault ID, `DISS/SETTLE/LOCK/CLASS/ULL` IDs in `fabric.settlement_transactions`, `ledger.ledger_entries`, outbox/inbox, RTN, Service Bus, Event Grid/Hubs and ledger-truth/finality with actual immutable source/causation and error receipts.
- **Hummingbird L1–L6:** reconstruct state changes and flag promotion from `FALLBACK` or `PENDING_MANUAL_VERIFICATION` to `FINALIZED` without a bank-origin confirmation; verify runtime SHA and anti-replay controls.
- **Vault/ULL/Chain:** read-only inventory vault pairing, custody and transaction proof; demand chain ID, contract, tx hash, receipt, block and independent confirmations. Do not seed balances.
- **Frontliners:** seek authenticated HSBC statement/debit advice, intermediary/correspondent trace, actual beneficiary confirmation and any SWIFT/gpi/ISO20022/MT910/camt.054 records relevant to the rail actually used; request BNM authorization evidence.
- **MASS:** passive fleet/incident correlation, not an authority, approver or corroborating witness.
- **MQSGA:** independent check before certificate regeneration, value unquarantine, financial use or Omega777 certification.

## Corrective requirements and tests
- Unknown upstream balance/lookup failure must **not** materialize synthetic source balances or vault balances.
- Failed settlement/broadcast must remain FAILED/UNKNOWN; `FALLBACK` events must **never** promote to `FINAL` or `COMPLETE` in summaries.
- Remove hardcoded LICK signing fallbacks; fail closed on missing managed secret and enforce two **independent** approvals.
- Generate certificates only from verified, provenance-linked immutable evidence; bind real signatures, digests and on-chain inclusion to issued claims and QR verifier.
- Reconcile audit/event evidence and bank authority separately. Never equate internal LICK/ULL/SQL records with bank credit, central bank recognition or liquidity.
- Re-run regression checks and an independently reviewed MQSGA gate on the actually deployed SHA; preserve original PDF and hash for evidence.
- Restrict amount to **CLAIMED/UNVERIFIED, not spendable, collateralizable or asset-seeding eligible** until actual bank-origin and custody evidence is obtained.

**Disposition:** STOP unsupported certificate/finality assertions. This investigation is read-only and creates no production deployment, bank claim, funding, transaction or certification.


## 2026-11-08 addendum — newly supplied purported 2017 HSBC source-ledger JSON

**Evidence type and custody:** User pasted a JSON representation of purported historical ledger `KV-LEDGER-20170628-001` into chat. It has not been authenticated as an HSBC-origin document, original electronic statement, bank record, or signed bank response. No independent source-account access or original source-byte checksum was provided. The user-supplied JSON contains private identity and account details; those are deliberately omitted from this report.

### Reconciliation of record assertions

| Attribute | Supplied 2017 JSON | Oct 2025 Mahkota PDF/source code | Disposition |
|---|---|---|---|
| Ledger ID | `KV-LEDGER-20170628-001` | Same | String match only |
| Historical transaction ID | `17-0628-789-US-1`, type `Proof of Funds` | Same ID treated as `ledger dissolution` | ID is not transfer evidence |
| 2017 account currency | EUR | USD transferred/credited | Currency mismatch; no proven FX or transfer leg |
| 2017 closing balance | 9,900,000,000,000,000.00 EUR | 99,000,000,000,000,000.00 USD | Nominal digits differ by 10x; currency differs; conversion/revaluation is unsupported |
| 2017 initial entry | `Deposit Confirmation` credit 9,900,000,000,000,000.00 EUR, described as initial declaration | 2025 Mahkota +99 quadrillion USD | Declaration is not an independently authenticated bank credit |
| 2017 later entry | `Proof of Funds`, no debit/credit, unchanged balance | Later dissolution and settlement assertions | No documented 2017 outflow or 2017-2025 chain |
| Verification basis | `Internal Proof of Funds Declaration` | LICK/ULL PDF with fallback identifiers | Neither independently demonstrates HSBC custody, transfer or beneficiary credit |
| Statement date | 2017-06-28 | 2025-10-18 certificate | 8+ year evidence gap; `Active` is historical claim, not present-day confirmation |
| `ledger_hash` | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` | No authenticated source-ledger hash binding | This is SHA-256(empty bytes), not a digest of the nonempty supplied JSON |

The presented hash was tested against `SHA256(b"")` and matches exactly. It is widely used as an empty-input/genesis/example digest, including in repository test/seed examples; **do not** treat it as data-integrity proof for this historical ledger. Without the original source file, canonicalization rules and authenticated source signature, the JSON cannot be validated as bank-generated.

### Source-code trace implications
- `dissolve_hsbc_hk_ledger_to_mahkota_vault.py` hardcodes `AMOUNT = 99000000000000000.0` and `CURRENCY = "USD"`, rather than binding to a bank-attested EUR source ledger and independently validated conversion.
- Its `verify_ledger_exists()` fallback materializes the hardcoded USD amount even when the ledger lookup is unsuccessful.
- Its `settle_funds_to_mahkota()` fallback can return `newBalance: AMOUNT` when the settlement request fails.
- `generate_mahkota_comprehensive_certificate_pack.py` prints that amount and currency from constants, so numeric agreement among reports is not independent corroboration.
- The 08-Nov-2026 accountant's letter covers general digital ledger recordkeeping and expressly excludes independent audit/forensics and per-transaction assurance. It does not resolve the bank balance and FX discrepancies.

### Required evidence, controls and regression checks
1. Preserve the original purported 2017 HSBC statement, full provenance and cryptographically signed/issuer-authenticated verification. Request direct confirmation from HSBC via an independently established authorized channel, without exposing private account particulars in PRs or tickets.
2. Require legally valid authority to access the underlying account and validate account owner, currency, actual bank-held balance and eligible transfer mandate.
3. Produce a signed 2017-to-2025 transaction chain: authenticated debit and credit statements, actual FX deal/contract, trade date, valuation, rate, fees, source and destination currencies, intermediaries, UETR/message/settlement reference (if the used rail provides one), and genuine recipient confirmation.
4. Do not infer a transfer from a `Proof of Funds` event with no debit or credit. Separately validate the initial `Deposit Confirmation` against HSBC-origin credit evidence.
5. Reject or quarantine use of the SHA-256 empty-input digest as a nonempty ledger's integrity hash. Bind ledger hashes to deterministic canonical source content; verify against authenticated expected hashes and signatures.
6. Add automated gates: mismatched ledger currency and amount cannot be promoted to settled; a source `UNKNOWN`/failed lookup cannot create a substitute balance; `PENDING_MANUAL_VERIFICATION` cannot be escalated to bank-confirmed finality; no certificate from static IDs or caller-supplied `signedBy` claims.
7. Inspector Gadget to open a cryptographic integrity and provenance incident; Sniff Sniff and Hummingbird to reconstruct immutable lineage; Frontliners to obtain independent bank and correspondent evidence; MASS to remain read-only; Benjii Prime to dispatch only authorized nonfinancial diagnostic tasks; independent MQSGA to close the gate after verifiable receipts.

**Current finding:** materially inconsistent and unauthenticated source-ledger assertion. Exact cause of the discrepancy is **not established**; no finding that a bank transaction took place or that fraud occurred. The Mahkota amount remains CLAIMED / DISPUTED / NOT SPENDABLE until proven by external bank-origin evidence.
