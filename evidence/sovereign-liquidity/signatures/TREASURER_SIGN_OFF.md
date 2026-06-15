# Treasurer Sign-Off — Sovereign Multi-Chain Liquidity

**Document ID:** SL-SIGN-TREASURER-v1  
**Policy version:** 1.0.0  
**Playbook:** `docs/treasury/sovereign-liquidity/APPROVAL_PLAYBOOK.md`  
**Authority alignment:** `DELEGATED_AUTHORITY_ALIGNMENT.md` / DA-HVP-001-PROD  
**Governance model:** 2-of-3 multisig (Treasurer role)  
**Status:** Pending human signature  

---

## Document control

| Field | Value |
| --- | --- |
| Correlation ID | |
| Approval window | |
| Pack preflight ref | `sl-preflight-20260613-482917` |
| Effective upon | All Treasurer checkpoints signed + required co-signatures |

---

## Role attestation

I hold the **Treasurer** role for sovereign multi-chain liquidity governance. I confirm:

- Custody authority over Vaults VII–IX allocations, reserve backing, and exchange exposure caps
- I will not authorise contract deployment without Operator co-sign on Phase B
- Amount bands follow SL-B1 through SL-B4 aligned to delegated authority policy
- I have reviewed DELEGATED_AUTHORITY_ALIGNMENT, EXCHANGE_INTEGRATION_PLAN, and AUDIT_EVIDENCE_PACK

| Field | Value |
| --- | --- |
| Signer name | |
| Signer ID | |
| Organisation | |
| Date / time (UTC) | |
| Signature | |

---

## Phase A — Pre-deployment approval

| Checkpoint | Evidence artifact | Artifact SHA-256 | Reviewed | Sign (date) | Notes |
| --- | --- | --- | --- | --- | --- |
| A3 | `pool-catalogue-v1.json` + pricing assumptions | | Yes / No | | |
| A5 | `exchange-envelope-v1.json` | | Yes / No | | |

### Phase A risk gates (Treasurer review)

| Gate | Green | HOLD | Notes |
| --- | --- | --- | --- |
| RG-A1 Exposure envelope | | | |
| RG-A2 Counterparty (Kraken, Bybit) | | | |
| RG-A5 Single-venue concentration | | | |

### Exchange envelope confirmation (A5)

| Parameter | Approved value | Confirmed |
| --- | --- | --- |
| `KRAKEN_MAX_ALLOCATION_PCT` | 40% | Yes / No |
| `BYBIT_MAX_ALLOCATION_PCT` | 35% | Yes / No |
| `CEX_TOTAL_MAX_PCT` | 60% | Yes / No |
| `INTERNAL_POOL_MIN_PCT` | 40% | Yes / No |

**Phase A Treasurer completion:** All rows signed | Date: ___________

---

## Phase B — Contract authorisation

**Minimum phase quorum:** Operator + Treasurer

| Checkpoint | Evidence artifact | Artifact SHA-256 | Reviewed | Sign (date) | Notes |
| --- | --- | --- | --- | --- | --- |
| B4 | `multisig-binding-v1.json` | | Yes / No | | |
| B5 | `kbtc-governance-v1.json` | | Yes / No | | |

### Phase B risk gates (Treasurer review)

| Gate | Green | HOLD | Notes |
| --- | --- | --- | --- |
| RG-B4 KBTC ratio policy | | | |

**Phase B Treasurer completion:** All rows signed | Date: ___________

---

## Phase C — Liquidity authorisation

**Minimum phase quorum:** Treasurer + Commander

| Checkpoint | Evidence artifact | Artifact SHA-256 | Reviewed | Sign (date) | Notes |
| --- | --- | --- | --- | --- | --- |
| C1 | `/evidence/pools/seed-authorisation-v1.json` | | Yes / No | | |
| C2 | `/evidence/pools/pricing-assumptions-v1.json` | | Yes / No | | |
| C3 | `/evidence/pools/treasury-ownership-v1.json` | | Yes / No | | |
| C4 | `/evidence/vaults/kbtc-mint-v1.json` (if applicable) | | Yes / No | | |
| C5 | `/evidence/vaults/deployed-vs-reserved-v1.json` | | Yes / No | | |

### Per-pool seed authorisation (C1 summary)

| Pool ID | Seed amount (base) | Seed amount (quote) | Within SL band | Approved |
| --- | --- | --- | --- | --- |
| POOL-ETH-BTC | | | Yes / No | Yes / No |
| POOL-ETH-USDC | | | Yes / No | Yes / No |
| POOL-ETH-USDT | | | Yes / No | Yes / No |
| POOL-BTC-USDC | | | Yes / No | Yes / No |
| POOL-BTC-USDT | | | Yes / No | Yes / No |

### Phase C risk gates

| Gate | Green | HOLD / FREEZE | Notes |
| --- | --- | --- | --- |
| RG-C1 Concentration | | | |
| RG-C2 Stable depeg | | | |
| RG-C3 KBTC backing | | | |
| RG-C4 Pricing band | | | |
| RG-C5 Reconciliation | | | |

**Phase C Treasurer completion:** All rows signed | Date: ___________

**Post-C state:** AVAILABLE (not SPENDABLE) | Confirmed: Yes / No

---

## Phase D — Bridge activation

| Checkpoint | Evidence artifact | Artifact SHA-256 | Reviewed | Sign (date) | Notes |
| --- | --- | --- | --- | --- | --- |
| D2 | `/evidence/vaults/vault-x-allocation-v1.json` | | Yes / No | | |

### Vault X escrow allocation (D2)

| Field | Value |
| --- | --- |
| Escrow allocation amount | |
| ZAR equivalent (approval time) | |
| SL band (B1–B4) | |
| Within delegated authority | Yes / No |

**Phase D Treasurer completion:** Row signed | Date: ___________

---

## Phase E — Go-live sign-off

**Minimum phase quorum:** Commander + Treasurer  
**E7 requires Commander + Treasurer distinct signatures**

| Checkpoint | Evidence artifact | Artifact SHA-256 | Reviewed | Sign (date) | Notes |
| --- | --- | --- | --- | --- | --- |
| E6 | `go-live-reconciliation-v1.json` | | Yes / No | | |
| E7 | `go-live-arming-v1.json` | | Yes / No | | *(joint with Commander)* |

### Go-live reconciliation (E6)

| Vault | Attested total | Reserved | Deployed | In-flight | Variance | MATCH |
| --- | --- | --- | --- | --- | --- | --- |
| VII (BTC) | | | | | | Yes / No |
| VIII (ETH) | | | | | | Yes / No |
| IX (stables) | | | | | | Yes / No |
| X (escrow) | | | | | | Yes / No |

| KBTC supply | BTC reserve | Ratio | PASS |
| --- | --- | --- | --- |
| | | | Yes / No |

### Withdrawal tier acknowledgement (exchange plan)

| Tier | ZAR band | Treasurer authority confirmed |
| --- | --- | --- |
| SL-B1 | Up to R 1,000,000 | Yes / No |
| SL-B2 | R 1M – R 10M | Yes / No |
| SL-B3 | R 10M – R 25M | Yes / No |
| SL-B3-X | R 25M – R 50M | Yes / No |
| SL-B4 | Above R 50M (CFO co-sign) | Yes / No |

**Phase E Treasurer completion:** All rows signed | Date: ___________

---

## SPENDABLE co-authorisation (E7)

I co-authorise **SPENDABLE** state with Commander only when APPROVAL_PLAYBOOK §9.2 conditions 1–9 are satisfied.

| Co-authorise SPENDABLE | Yes / No |
| --- | --- |
| If No, reason / HOLD code | |

| Field | Value |
| --- | --- |
| Treasurer name | |
| Treasurer signature | |
| Date / time (UTC) | |
| Multisig tx ref (E7) | |

---

## Reconciliation and HOLD authority

I acknowledge ongoing responsibility for deployed-vs-reserved reconciliation and HOLD on reconciliation breach per §9.3.

| Field | Value |
| --- | --- |
| Acknowledged | Yes / No |
| Signature | |
| Date | |

---

## Filing instructions

1. Store signed copy at `evidence/sovereign-liquidity/signatures/TREASURER_SIGN_OFF.md`.
2. File per-checkpoint JSON in `signatures/phase-a/` through `phase-e/` (e.g. `C1-treasurer-approval.json`).
3. Link seed amounts and ZAR bands to payment reference / UETR where material.

**Related forms:** [COMMANDER_SIGN_OFF.md](COMMANDER_SIGN_OFF.md) | [OPERATOR_SIGN_OFF.md](OPERATOR_SIGN_OFF.md)
