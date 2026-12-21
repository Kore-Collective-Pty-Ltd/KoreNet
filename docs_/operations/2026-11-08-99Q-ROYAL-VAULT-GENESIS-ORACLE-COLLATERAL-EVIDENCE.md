# Omega777 — locked 99Q, Genesis burn, Royal Vault and Ethereum-oracle evidence-control file
**Date:** 2026-11-08 · **PR:** #8271 · **Classification:** INTERNAL SOURCE-EVIDENCE REVIEW / NOT A RESERVE CERTIFICATE
**Status:** SOURCE REVIEW + READ-ONLY CHECK SCRIPT STAGED. **No independent asset attestation, live oracle health receipt, funded liquidity pool, new reserve registry write, bank-backed vault credit or actual burn verified in this session.**

## Decision: do not convert a reserve claim into spendable liquidity

A locked reserve may, subject to binding custody, ownership and pledge authority, contribute to a documented collateral or NAV calculation with haircut and restrictions. **A locked/encumbered reserve is not immediately deployable exchange liquidity.** A reserve-attestation hash only proves commitment to data; a registry role only proves authority to submit claims. Neither establishes fiat custody, external bank acceptance, redemption capacity, market depth, on-chain liquidity-pool funding or a token's market price.

**Until bank/custodian evidence and the explicit lending/treasury mandates exist:** publish observations as `DECLARED_UNVERIFIED` or `ONCHAIN_CLAIM_ONLY`; set `availableLiquidity=0`, `poolDeployed=0` for all *unsubstantiated* proposed allocations; do not create bank credit, issue proofs of funds, seed vault balances, mint or move assets, price tokens at par, or feed unsupported claims into an oracle's **verified** backing channel. Preserve genuine existing balances separately and do not overwrite them.

## 1. Evidence found in repository vs. independently confirmed truth

| Subject | Observed source | Source-level assertion | Independent evidence required / actual status |
|---|---|---|---|
| Legacy locked 99Q | `M1_Funds_Audit_Summary_20260429_150348.txt` | 99Q **USD**, `FINALIZED AND LOCKED`, but also `LOCKED_FALLBACK`, `FINALIZED_FALLBACK` and `BROADCAST_FALLBACK` | Original bank/custodian-signed balance, ownership, account control, legally available pledge, lock/encumbrance and current date. **NOT VERIFIED** |
| Sovereign 99Q PoR | `Scripts/rb_sovereign_por_canonical_007.py` and `Scripts/rb_sovereign_por_eur_restatement_008.py` | Earlier declared **ZAR** model replaced with declared **EUR** 99Q; 500T in use + 98.5Q held; includes 85.5Q residual, 8.5Q burn allocation and 5Q gold component | Reconcile 99Q **USD vs ZAR vs EUR** without assuming unit equivalence, independent valuations, custody, lien and FX source. **DECLARED, NOT RESERVE-PROVEN** |
| Ethereum reserve registry | `Scripts/rb_sovereign_por_eth_registry_009.py` | Describes mainnet `ReserveAttestationRegistry` at `0x7E6382B65e6C799d9302881aE7643e52F2B89DCA`, attestation `0x31ecb2692ec28843deac82c82ce7900edd8e48e054606a8d92687dc5e5264727` | Verify current chain ID, runtime bytecode, role, active unrevoked state, expiry, Merkle evidence, and **the incorrect EUR-as-USD-6 valuation assumption**. A deployed owner declaration is **not bank PoR** |
| Ledger/on-chain KUSDv2 | `Scripts/rb_sovereign_por_onchain_010.py` and `config/blockchain/kusdv2-supply-schedule.v1.json` | ~5Q token issuance model, 2Q locked/2Q bank-vault seeding + allocations; writes reserve positions described as `ONCHAIN-VERIFIED` | Independently read chain `totalSupply`, `balanceOf`, locks, holder control and actual reserves; token units are NOT matching bank deposits, nor necessarily externally transferable |
| Genesis 500T KORE burn | `config/runbooks/rb-genesis-burn-500t-001.yaml`, `Tools/runbook-executor/src/genesisBurnRunbook.ts` | Critical, **default-disabled**, approval/PNR-gated burn operation, explicitly rejects 0x07 transfer as proof of burn | Verify approved contract, signer, exact 500T token units/decimals, tx + success receipt, burn event, and before/after `totalSupply`; no burn executed by this work order |
| Genesis symbolic 7 KUSDv2 burn | `docs/BLOCK07_GENESIS_BIBLE.md`, `config/blockchain/kusdv2-supply-schedule.v1.json` | Distinct Block07 ritual with `7` KUSDv2 transfer/burn claim | Independently reconcile chain, contract, event, supply delta and receipt. **Do not equate with 500T KORE burn** |
| Royal Dragon Vaults I–XIII | `config/vaults/royal-dragon-vault-cluster.yaml` | Vault roles exist; declared `initial_balance: 0` | Bank/exchange/on-chain statements, verified custodian and beneficial owner, vault rights and locked vs spendable status. **NO SOURCE PROOF OF FUNDED 99Q VAULTS** |
| Ethereum VaultReserveOracle | `KoreNet.Blockchain/deployments/vault-oracle-1-40067146192.json` | Deployment artifact names oracle `0x969606DeF92FD7F1De725e5DF5EF06A3c6da9586`, reporter and deployed runtime code SHA | Fresh read-only Ethereum RPC must prove chain=1, code SHA, reporter authorization, fresh reports for actual vaults. Historical artifact **NOT CURRENT LIVE HEALTH** |
| Oracle collateral claim path | `KoreNet.Blockchain/contracts/oracle/VaultReserveOracle.sol`; `vault_oracle_publish.py` | Reporter can submit a value and issue a proof-of-funds up to `reportedTotalUsd6` | **P0: contract does not independently validate external custody, report age when verifying a proof of funds, or aggregate double-pledged collateral.** Publisher can fall back to internal inventory USD values and float conversions. Block verified-collateral labels until remediated |
| Pools + Vale | `docs/treasury/sovereign-liquidity/SYSTEM_OVERVIEW.md` | Design requires Vaults VII–IX for deployable assets, Vault X for bridge escrow | Verify actual pair contracts, balances/reserves/LP tokens, ownership, exact source token custody, quotes, real oracle market prices, slippage, approvals, pools and fee/rebalancing risk. **NOT VERIFIED/FUNDED BY 99Q CLAIM** |

## 2. Mandatory dual-view design (read-only until authorized)

Publish **two logically separate views**, never one combined “backed liquidity” number:

1. **Declaration / commitments / valuation observation**: `reserveId`, declared owner, legal entity, currency, face value, independently valued asset type, source hash, custodian, timestamp, claimed encumbrance, reviewer status, `DECLARED_UNVERIFIED`, nullable eligibility.
2. **Verified usable backing and actual pool liquidity**: bank/custodian signed statement or approved on-chain proof, validity window and owner, independent control attestation, permitted pledge/redemption, haircuts, already pledged amounts, FX source/timestamp, bank holds, existing supply and liability offsets; then **separately** a funded pool with source-chain transfer, verified token pair balances, LP token ownership, reserves, TWAP/depth, current price feed and slippage limits.

Ledger coins and token representations (KUSDv2, KSOVv2, KSOV, KGOLD, KRPT, KBTC, and any BTC/ETH/USDT vault representations) are distinct liabilities and units. Model token contract+chain+decimals, issued and circulating supply, burn/lock records, ownership and redemption rights per instrument; **do not** automatically claim that every ledger coin shares the full 99Q backing, nor count bridged/mirrored positions twice. No blanket 1:1 peg or book/market value.

For 99Q, `99Q` without an agreed denomination is not a usable financial amount. Disallow new verified `valueUsd6` from the EUR claim until an independently sourced conversion and custody proof exist.

## 3. Ethereum oracle controls and runtime audit

Read-only preflight script on **this PR branch**:
`KoreNet.Blockchain/scripts/audit-ethereum-oracles-readonly.js`.

Run only from an approved read-only operator environment after checking dependencies and the manifest:
```bash
cd KoreNet.Blockchain
# MAINNET_RPC_URL must point to an approved HTTPS Ethereum mainnet RPC.
MAINNET_RPC_URL="https://<approved-ethereum-mainnet-rpc>" \
  ORACLE_MAX_STALE_SECONDS=86400 \
  node scripts/audit-ethereum-oracles-readonly.js \
  > ../artifacts/omega777-oracle-readonly-evidence.json
```

The script uses `eth_chainId`, `eth_getBlockByNumber`, `eth_getCode`, and read-only contract calls; outputs chain, code SHA-256, token binding, reporter role, pause status, vault count, report freshness, current Royal Vault report records and registry attestation state/evidence hash. It does NOT produce a certificate; all unverified custody/pledge/liquidity fields are deliberately **false** and any failing read keeps the oracle gate BLOCKED. Retain endpoint identity, UTC timestamp, observed block hash/number, independent reviewer and tamper-evident JSON hash in an approved private evidence store. Do not commit secrets or unredacted customer records.

### Oracle publication gate (future, only after independent proofs)

- KoreOracle should publish market prices from independently sourced, authenticated, fresh providers with quorum, robust outlier filtering, staleness windows, deviation circuit breaker, units/decimals, signed provider origin and replay protection; **reserves are not market price observations**.
- KoreOracle and ULL/PCF should publish verified **evidence references** on permissioned topics to KoreOracle, reserve/NAV and Ethereum relay; subscriber must validate signatures and allowed evidence class. MASS observes, Sentinel alerts, Inspector Gadget reviews; only governed attestor can approve a registry update.
- Ethereum relay should compare `chainId=1`, deployed runtime code SHA, contract role, gas policy, current source hash and nullability, and require multi-person signed approval before **any** tx to `ReserveAttestationRegistry` or `VaultReserveOracle`.
- Oracle payload must include `assetId, chainId, contract, vaultId, proofClass, bankEvidenceRef, custodian, validFrom, expiresAt, fxRateSource, valuationCurrency, liabilities, haircut, encumberedAmount, availableForPledge, evidenceHash, chainBlockRef`; public feed may use privacy-preserving commitments where appropriate.
- Do not invoke `issueProofOfFunds` for any vault with solely owner-declared 99Q. Do not use `reportVaultBatch` to publish 99Q as a funded reserve. Require an independent security audit of the on-chain oracle PoF freshness/encumbrance/double-counting shortcomings before production reliance.

## 4. Required independent attestation pack

Obtain independently signed, current and verifiable: (A) bank/custodian asset/control statement for the 99Q claim, (B) legal title + mandate + restrictions + liens, (C) source-of-funds and asset provenance, (D) custodian proof per Royal Vault, (E) gold assay/custodian if any bullion included, (F) independent EUR/USD/ZAR FX and fair-value treatment, (G) exact chain tx receipts + before/after supply of distinct Genesis burns, (H) live ERC-20 holder/supply/lock proofs, (I) independently verified total liabilities and double pledge register, (J) funded LP contract reserves and on-chain holdings, (K) oracle reporter/key ownership and price-source SLA, and (L) unrelated independent MQSGA signatories/approval.

Every source must be hash-referenced and classified `OWNER_DECLARED`, `INTERNAL_LEDGER`, `ONCHAIN_OBSERVED`, `CUSTODIAN_SIGNED` or `BANK_CONFIRMED`. `REGISTERED_ON_ETHEREUM` is never a substitute for `CUSTODIAN_SIGNED`/ `BANK_CONFIRMED`.

## 5. Decision

**PR status:** Source controls prepared; test and live oracle runtime validation outstanding.
**Reserve attestation:** Owner declarations identified, genuine independent custody **NOT VERIFIED**.
**Royal Vaults:** No new verified liquidity backing allocated; no bank funds movement.
**Liquidity pools:** No pool seeded, pairing funded, rebalancing or minting executed.
**Genesis burns:** No burn submitted or confirmed by this action.
**Ethereum oracle:** Deployment manifest found; current runtime health **UNKNOWN** until operator executes audited RPC checks.
**MQSGA:** NOT CERTIFIED.

This file must **not** be presented as a signed financial, legal, bank, custodian, notary, proof-of-reserves, proof-of-funds or collateral certificate.
