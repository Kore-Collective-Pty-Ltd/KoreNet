# Mahkota conversion/broadcast evidence and uploaded Genesis/CSRB certificates — forensic addendum

**Date:** 2026-11-08  | **PR:** #8271 | **Classification:** confidential-source-derived evidence manifest; not a legal, custodial, bank, reserve or liquidity certification.
**Outcome:** repository audit reports and nine user-supplied PDF documents cross-referenced. **No independent runtime execution receipt, 99Q bank custody proof, asset transfer, Genesis canonical pack validation, authenticated 12-consumer acknowledgements, or liquidity pool funding verified in this review.**
**Authority:** authorized document/source review and diagnostic preparation, **not** financial operations, customer disclosure, on-chain oracle publication or network change.

## 1. What was actually provided

Nine PDF files arrived in the conversation on 2026-11-08. They are certificates, a register and viewing instructions—not raw, correlated API request/response logs, broker delivery receipts, or live database exports. None contains an embedded PDF attachment. Preserve originals in the authorized private evidence store; **do not commit the documents or confidential allocation beneficiaries to this repository**.

| Filename | SHA-256 of uploaded PDF bytes (measured locally) | Declared evidence surface |
|---|---|---|
| `CSRB_Master_Allocation_Schedule.pdf` | `23855ad4cd60bc11aee0f733df3e153ec663f44bcc1ee15862e6387779dde768` | 258 merged allocations; cover says 242 posted, seven skipped; body also has declared lines |
| `CSRB_Sovereign_Reserve_Certificate_2026-10-20.pdf` | `3bd71ca7a09b3877e896b1b9a9e3ab35531eaa6824995a6c0ae44cee7697744b` | Holds sealed register under CSRB; explicitly does **not assert off-chain bank balances** beyond separately recorded confirmations |
| `Eternal_Seal_2026-10-20.pdf` | `faf7d8064faf09d9875420d6567a0e47ad5999103b4ac0e14a1f9b6f6b0875d3` | Describes digest-bound phase-27 SQL and chain estate seal; states seal asserts recorded state, no more |
| `Genesis_Sovereign_Certificate_2026-10-20.pdf` | `c7e9c0d7c544eb5cc407ebfcf26564b4acdadb3e42a2d3611346211e9e5c4b54` | Claims KoreChain `chainId=7777` Block07 anchor `d067b8dfcdcb612f59ae4de7f33e56bcadcc37751c7c3ccc909d0485b06f02` and canonical commitment `bf74baa39c27950550d278d88f07dd8a542e3a6f49de29d74402d25d31da66`; explicitly says anchor **does not manufacture backing** |
| `KCSA_MasterVault_Allocation_Funding_KYC_Certificate_20261020T095228Z.pdf` | `d39a81a34068b77fb5b61f216dd125995cb5545f04cb4f10746b807f78a5a92e` | KCSA funding-source assertion; states 1,000,000,000 KUSDv2 KoreVault; not independently verified in this review |
| `KCSA_MasterVault_Allocation_Funding_KYC_Certificate_20261020T110350Z.pdf` | `0e6f067e8115fa8fb6ca6cbdf304c6351a0391df30f121c34c68cbd12036014c` | Revised-time version of KCSA funding-source certificate with same represented vault amount |
| `KoreChain_Africa_Allocation_Certificate.pdf` | `bb03a30f5b60901a68bc47eff565c78e19161a808933155dffb9e59bc8ed5f83` | KUSDv2 500T Africa allocation model, 70T named suballocations and 430T CSRB hold; states **not bank-issued** |
| `KoreNation_Vault_Liquidity_Instructions_2026-10-20.pdf` | `e98b26e09b103437a26ee75e2d9eaf5d4e5c98073431bc6d20a779ed23120051` | Lists historical on-chain token balances, vault/pool/oracle contracts and claimed 2026-10-20 explorer verification, not raw current chain reads |
| `Sovereign_Seal_2026-10-20.pdf` | `b9115a5164a001d3efa88e0c4b9cfe7bc491853455c69e3238e7f43244f39195` | 26-layer CSRB register seal, 258 merged entries; unamended historical source statement |

A file hash **identifies the exact uploaded PDF bytes**, not the correctness of its contents or its issuer/signatory.

## 2. Original Mahkota-source audit reports located in GitHub

These are **repository-owned generated output reports**, not newly authenticated bank or broker messages. The underlying original ledger and broker execution logs still need to be recovered.

| Path | Reported result | Independent interpretation |
|---|---|---|
| `HSBC_HK_Ledger_Dissolution_Summary_20251018_225554.txt` | 99Q USD; source ledger `KV-LEDGER-20170628-001`; original transaction `17-0628-789-US-1`; vault `MAHKOTA-VAULT-20251018225553`. Dissolution `DISS-FALLBACK-20251018225553` and settlement `SETTLE-FALLBACK-20251018225554` both `PENDING_MANUAL_VERIFICATION` | **NO CONFIRMED CONVERSION RECEIPT.** Printed value is not proof of a genuine source debit and destination credit. |
| `M1_Funds_Audit_Summary_20251018_230231.txt` | Overall `FINALIZED AND LOCKED`; component statuses `LOCKED_FALLBACK`, `FINALIZED_FALLBACK`, `BROADCAST_FALLBACK`; the 12 KoreNet systems list says `COMPLETE` | **INTERNALLY CONTRADICTORY.** Do not collapse fallback components into successful finality. |
| `M1_Funds_Audit_Summary_20260429_150348.txt` | Repeats overall `FINALIZED AND LOCKED`; underlying lock/classification/ULL statuses all `*_FALLBACK` | Report regeneration does not cure original source-validation gap. |
| `M1_Funds_Audit_Pack_20260429_150348.json` | `korenetBroadcast.broadcastStatus="COMPLETE"`, but **all 12** `broadcastResults[*].status="FALLBACK"` (their messages say "via fallback") | **NO AUTHENTICATED 12-SUBSCRIBER DELIVERY ACK.** Must retrieve actual transport message IDs, broker offset/subscription ACK and immutable service consumption records. |
| `finalize_m1_settlement_and_broadcast.py` | Contains legacy source logic that locally generates a `superadmin` JWT with wide permissions and uses override header; SQL ledger amount uses a floating-point literal `99000000000000000.0` | **P0 SECURITY / INTEGRITY REVIEW:** verify reachable execution path, retire bypass permissions/overrides as appropriate, ensure Entra-issued least-privilege identity and exact Decimal monetary amounts. Source presence does not establish that the path executed in production. |

**Do not delete fallback records:** retain them as evidence of unsuccessful/unconfirmed operations and append later authoritative corrections if produced. No approval to replay the financial conversion, issue bank instructions, mint, burn or broadcast financial allocations is granted.

## 3. Claims that can and cannot be attested

- A properly authorized owner can attest to **their own Mahkota ledger statements and intended conversion**, and KoreNet can attest to **internal Genesis, register and vault journal records**, if original signed events, hashes and source rights independently validate.
- A KoreNet SQL/chain seal attests the **integrity of what was committed**, not independently its bank funding, legal ownership, redemption value, custody, market price or available collateral.
- A ledger-owner declaration does **not** itself transform a 99Q internal number into **USD bank deposits, EUR reserves, ZAR collateral, USDT/ETH or funded liquidity pools**. Do not claim institutional bank/custodian endorsement from a text label or KoreNet-owned signer.
- A `POSTED` allocation must be individually matched to its **actual debit/credit journal row** and counterparty/beneficiary acceptance. A register state is not SWIFT finality or external bank ACK.
- Historic on-chain balance report values may be verified **as token units** using current contract code, `totalSupply`, `balanceOf`, block hashes, and custody contract ownership. Token units alone are not independent proof of USD redemption assets.

## 4. Specific cross-document reconciliation needed

1. **Genesis signature/source:** Recheck source `ledger.genesis_anchors` against the Genesis PDF's exact `d067b8df…` anchor and `bf74baa3…` commitment. Recover the *actual* signed Block07 canonical pack (historically referenced GitHub path was unavailable); verify trusted signer, predecessor block, block receipt, correct live chain and seal status.
2. **Mahkota conversion:** Reconcile the original 99Q USD legacy source with owner-declared later 99Q ZAR → EUR restatements. Preserve original units, exact values and legal conversion inputs. Never compare or translate at par without independent FX and claim-adjustment evidence.
3. **CSRB allocation rows:** The schedule's cover states 258 merged allocations and 242 posted / seven skipped. The body includes `DECLARED` statuses. Determine all categories and **reconcile to the current 26-layer register and actual journal**, with no double counting parent and split children.
4. **Royal Vault and CSRB allocations:** Trace the original Mahkota source to real Genesis journal entries, each Royal Dragon vault, and KCSA/CSRB child. A `initial_balance:0` config is a deployment initial condition, not proof that a later journal couldn't have credited a vault.
5. **Oracle address collision:** The uploaded October 20 instructions identify Ethereum `VaultReserveOracle=0x6E4B8B1a11f8e07102e52b85850ca85A97F8534f`. The separate deployment manifest `KoreNet.Blockchain/deployments/vault-oracle-1-40067146192.json` identifies `0x969606DeF92FD7F1De725e5DF5EF06A3c6da9586`. Before relying on the staged read-only oracle script, **validate both addresses, runtime code, provenance and which (if either) is current/authorized**; do not silently substitute one.
6. **Liquidity instructions:** PDF reports KoreVault 1,000,000,000 KUSDv2, 50,250,000/50,250,000 token pair reserves and Ethereum pool 10,000,000/10,000,000 as **October 20 claims**. Re-read tokens and actual AMM contracts at a known chain block; verify asset identities, decimals, custody, controls and market price. Never multiply a nominal token count by an unverified peg and label it verified collateral.

## 5. Minimum operator receipts to close

Use only approved read-only production credentials; redact bank account details and secrets in public PR and Teams. Attach privately held immutable evidence references/hashes to the PR.

- Original source ledger statement/entry and genuine conversion API HTTP request ID, response status, time, signed actor, plus authoritative *source extinguishment* and *destination asset creation/custody* evidence.
- `DISS-FALLBACK`, `SETTLE-FALLBACK`, `ULL-BCAST-FALLBACK` handling decision by authorized reconciler; each comparison to real SQL current state and transport outbox/inbox or Service Bus/Event Hub messages.
- 12 per-service actual delivery receipts (not fallback result strings), queue/subscription, message ID, consumer ACK timestamp, producer signature and immutable audit reference.
- Live Genesis run/anchor root and source transaction graph, each Royal/CSRB vault journal row and source/target balance reconciled with exact native units.
- Blockchain proof at a fixed height for each token, oracle, vault and pool (chain ID, codehash, tx and logs/asset balances).
- Independent external institution/custodian source for bank-owned funds and authorized lien/pledge/redemption claims before anyone describes *real-world backing*.
- Independent MQSGA, Inspector Gadget, finance/risk and ledger-owner signoffs; fail-closed discrepancy register and rollback evidence.

## Verdict / release gate

`FILE_BYTES_HASHED=YES`; `NINE_PDFS_REVIEWED=YES`; `LEGACY_REPORTS_LOCATED=YES`.
`CONVERSION_AUTHORITATIVE_RECEIPT=NOT_VERIFIED`; `KORENET_SUBSCRIBER_ACKS=NOT_VERIFIED`;
`GENESIS_SOURCE_STATE_REFRESHED=NO`; `ROYAL_VAULT_ALLOCATION_RECONCILED=NO`;
`ONCHAIN_ORACLE_CURRENT=NOT_VERIFIED`; `BANK_BACKING=NOT_VERIFIED`;
`POOL_LIQUIDITY_FUNDING=NOT_VERIFIED`; `CERTIFICATION=NOT_GRANTED`.

No asset movement, oracle publication, Genesis replay, money transfer, network change, agent dispatch or production release authorized or executed by this addendum.
