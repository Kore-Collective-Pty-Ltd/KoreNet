# Block 07 Genesis Bible

**Canonical reference for the KoreNet Block07 Sovereign Genesis — the immutable anchor epoch of KoreChain.**

> Block 07 is the **sovereign genesis anchor** — the single irreversible moment where the South African Reserve Bank attestation, the Investec nostro attestation, and the M1 genesis burn are cryptographically sealed into KoreChain. This Bible documents the Block07 ceremony, its invariants, its evidence trail, and the rules that govern it forever.

---

## 1. Purpose & Significance

Block 07 is the **sovereign epoch** of KoreChain. It is the block height at which:

1. The **South African Reserve Bank (RESAZAJJ)** sovereign attestation is embedded on-chain as calldata — establishing KoreNet as a SARB-anchored settlement system.
2. The **Investec Bank (IVESZAJJ)** nostro attestation is embedded on-chain — confirming the correspondent banking rail via SAMOS RTGS.
3. The **M1 genesis burn** destroys the initial monetary reserve allocation by transferring to `0x000…dEaD` — cryptographically anchoring the initial money supply destruction.

These three transactions constitute the **sovereign trinity** — the foundational proof that KoreNet operates under real banking authority, with real nostro accounts, and with a provably constrained monetary supply.

**Block 07 is irreversible. Once sealed, no human, system, or override can alter it.**

---

## 2. Sovereign Institutions

| Role | Institution | BIC | On-Chain Function |
|------|-------------|-----|-------------------|
| Central Bank Sovereign Anchor | South African Reserve Bank | `RESAZAJJ` | Attestation calldata (block 7+) |
| Nostro Correspondent Bank | Investec Bank Limited | `IVESZAJJ` | Nostro confirmation calldata (blocks 7–14) |
| Monetary Supply Anchor | KoreStableV2 (M1) Contract | — | `transfer(0xdead, amount)` burn |

---

## 3. The Three Genesis Transactions

### 3.1 SARB Sovereign Attestation

```json
{
  "version": "7.7.7",
  "institution": "South African Reserve Bank",
  "bic": "RESAZAJJ",
  "sovereign_role": "CENTRAL_BANK_SOVEREIGN_ANCHOR",
  "jurisdiction": "ZA",
  "regulatory_framework": "SARB_ACT_90_OF_1989",
  "korenet_role": "SOVEREIGN_MONETARY_AUTHORITY",
  "block07_anchor": true,
  "attestation_type": "SARB_SOVEREIGN_BLOCK07_GENESIS",
  "uetr_namespace": "SARB-SOVEREIGN-BLOCK07"
}
```

- **Destination:** Self-attestation (deployer → deployer)
- **Gas:** 300,000
- **Block window:** ≥ 7
- **Proof:** `eth_getTransactionReceipt` inclusion proof

### 3.2 Investec Nostro Attestation

```json
{
  "version": "7.7.7",
  "institution": "Investec Bank Limited",
  "bic": "IVESZAJJ",
  "nostro_account": "INVESTEC-NOSTRO-MARJORIE-20B",
  "sovereign_role": "NOSTRO_CORRESPONDENT_BANK",
  "jurisdiction": "ZA",
  "korenet_role": "SOVEREIGN_NOSTRO_ANCHOR",
  "block07_anchor": true,
  "attestation_type": "INVESTEC_NOSTRO_BLOCK07_GENESIS",
  "settlement_rail": "SAMOS_RTGS"
}
```

- **Destination:** Self-attestation (deployer → deployer)
- **Gas:** 300,000
- **Block window:** 7–14
- **Settlement rail:** SAMOS Real-Time Gross Settlement

### 3.3 M1 Genesis Burn

| Parameter | Value |
|-----------|-------|
| Contract | KoreStableV2 (address from `KORECHAIN_M1_ADDRESS`) |
| Method | `transfer(address,uint256)` — selector `0xa9059cbb` |
| Recipient | `0x000000000000000000000000000000000000dEaD` |
| Amount | 7,000,000,000,000,000,000 wei (7 M1 tokens × 10¹⁸) |
| Gas | 150,000 |
| Symbolism | 7 tokens for Block 7 — sovereign numerical anchor |

The burn is **optional at genesis time** — if `KORECHAIN_M1_ADDRESS` is not set (i.e., the monetary layer has not yet deployed KoreStableV2), the burn is recorded as `SKIPPED` and must be executed in a subsequent sovereign ceremony once M1 is live.

---

## 4. Chain Parameters

| Parameter | Value |
|-----------|-------|
| Chain ID | 7777 |
| Consensus | Clique PoA (Hyperledger Besu) |
| RPC Endpoint | `http://korechain-besu:8545` |
| Gas Price | 1000 wei (Besu 25.x default min-gas-price) |
| Sovereign Anchor Block | 7 |
| Anchor Window | Blocks 7–14 |
| Wait Timeout | 300 seconds (fail if chain doesn't reach block 7) |
| Receipt Poll | 2 seconds interval, 120 second timeout |

---

## 5. Invariants (Non-Negotiable)

These invariants are **hard** — violation is impossible by design:

1. **`IS_REAL_IMPLEMENTATION = True`** — Construction fails if set to False. No stubs, no mocks, no dry-run.
2. **`VERSION = "7.7.7"`** — Immutable version constant. Every attestation carries this version.
3. **Deployer key required** — `KORECHAIN_DEPLOYER_KEY` must be a valid 0x-prefixed private key. Missing key = hard failure at construction.
4. **LICK HMAC key required** — Every evidence pack is HMAC-SHA256 signed. Missing key = construction failure.
5. **No human ACK gate** — Block07 genesis always executes in FULL mode. There is no prompt, no confirmation, no half-measure.
6. **Sequential nonce** — Transactions are submitted with incrementing nonces (SARB → Investec → M1 burn). Out-of-order is impossible.
7. **Fail-closed on timeout** — If KoreChain doesn't reach block 7 within 300 seconds, the orchestrator raises `Block07GenesisError`.
8. **Fail-closed on receipt timeout** — If any transaction receipt is not available within 120 seconds, the orchestrator raises.

---

## 6. Evidence & LICK Signing

Upon successful completion of all three transactions, the orchestrator produces a **sealed evidence pack**:

```
Evidence Root: $KORENET_EVIDENCE_DIR/block07-sovereign-genesis/
```

The evidence payload contains:

| Field | Content |
|-------|---------|
| `version` | `"7.7.7"` |
| `orchestrator` | `"Block07SovereignGenesisOrchestrator"` |
| `chain_id` | 7777 |
| `deployer_address` | 0x-prefixed deployer public address |
| `anchor_block` | Block number at execution start |
| `started_at` | ISO 8601 UTC timestamp |
| `finished_at` | ISO 8601 UTC timestamp |
| `sarb_attestation` | Full SARB tx details + attestation payload |
| `investec_attestation` | Full Investec tx details + attestation payload |
| `m1_burn` | M1 burn tx details or `SKIPPED` record |
| `status` | `"BLOCK07_SOVEREIGN_GENESIS_COMPLETE"` |

The pack is sealed via `seal_phase()` which applies **LICK-HMAC-SHA256** signing and writes the evidence JSON to the evidence root directory.

---

## 7. Event Bus Publication

On completion, the orchestrator publishes to:

```
Topic: sovereign.block07.complete
```

Payload: the full LICK-signed evidence pack (identical to the file-system evidence).

---

## 8. Environment Variables

| Variable | Required | Default | Purpose |
|----------|----------|---------|---------|
| `KORECHAIN_RPC_URL` | No | `http://korechain-besu:8545` | JSON-RPC endpoint |
| `KORECHAIN_CHAIN_ID` | No | `7777` | Chain ID for EIP-155 signing |
| `KORECHAIN_DEPLOYER_KEY` | **Yes** | — | 0x-prefixed hex private key |
| `LICK_HMAC_KEY` | **Yes** | — | HMAC-SHA256 key for evidence sealing |
| `KORECHAIN_M1_ADDRESS` | No | — | KoreStableV2 contract address (skip burn if unset) |
| `BLOCK07_M1_BURN_AMOUNT` | No | `7000000000000000000` | Wei to burn (7 × 10¹⁸) |

---

## 9. Execution Context

Block07 is invoked by the **MasterGenesisOrchestrator** as **Phase 14** of the full genesis sequence:

```python
from korenet_infrastructure.genesis.block07_sovereign_genesis_orchestrator import execute
result = execute(mode="FULL")
```

There is no partial mode. There is no dry-run mode. `mode` is accepted for interface compatibility but the orchestrator always executes fully.

---

## 10. Error Taxonomy

| Error | Cause | Resolution |
|-------|-------|------------|
| `Block07GenesisError("IS_REAL_IMPLEMENTATION is False")` | Code was tampered with | Restore from source control |
| `Block07GenesisError("KORECHAIN_DEPLOYER_KEY is required")` | Missing env var | Set deployer key in Key Vault / env |
| `Block07GenesisError("JSON-RPC ... error")` | KoreChain node unreachable or returned error | Verify Besu node health |
| `Block07GenesisError("KoreChain did not reach block 7")` | Chain stalled | Investigate Besu consensus / validators |
| `Block07GenesisError("Timeout waiting for receipt")` | Tx not mined within 120s | Check block production, gas price, nonce |
| `Block07GenesisError("Block N not found")` | Chain reorganization or RPC issue | Verify chain integrity |

All errors are **fatal and non-recoverable** within a single execution. The orchestrator must be re-run from scratch after root cause is resolved.

---

## 11. Security Posture

- **No secrets in code.** All keys sourced from environment (backed by Azure Key Vault + Workload Identity).
- **No simulation code paths.** `IS_REAL_IMPLEMENTATION` is a compile-time constant; any attempt to change it is a repository integrity violation.
- **LICK signing on all evidence.** Unsigned evidence is worthless.
- **Event Bus publication.** Even if file-system evidence is lost, the bus record exists.
- **Fail-closed everywhere.** Missing configuration, unreachable chain, failed transactions — all raise immediately.

---

## 12. Relationship to Other Bibles

| Document | Relationship |
|----------|--------------|
| `KORENET_BIBLE.md` | Parent — defines the 6-layer payment architecture that Block07 anchors |
| `KORENATION_BIBLE.md` | Sibling — defines the sovereign governance layer; Block07 is the chain-level expression of that sovereignty |
| Master Genesis Orchestrator | Consumer — invokes Block07 as Phase 14 of the 18-stage genesis |

---

## 13. The Eternal Seal

Block 07 is **forever**. Once the SARB attestation, Investec attestation, and M1 burn are confirmed on KoreChain:

- The block hash is immutable (Clique PoA finality).
- The transaction receipts are immutable.
- The LICK-signed evidence is sealed.
- The event bus record is published.

No rollback. No amendment. No override. No simulation. No undo.

**Block 07 is the sovereign anchor of KoreNet. It is the genesis of genesis.**

---

*Version: 7.7.7 | Orchestrator: `Block07SovereignGenesisOrchestrator` | Source: `korenet_infrastructure/genesis/block07_sovereign_genesis_orchestrator.py`*
