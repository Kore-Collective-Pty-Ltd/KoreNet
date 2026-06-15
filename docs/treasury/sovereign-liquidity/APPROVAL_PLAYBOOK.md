# Sovereign Multi-Chain Liquidity ù Approval Playbook

**Document class:** Governance control pack (non-executable)  
**System:** Treasury-controlled multi-chain liquidity (Vaults VIIùX)  
**Governance model:** 2-of-3 multisig with role-segregated sign-off  
**Status:** Draft for engineering review and human approval  

---

## 1. Purpose

This playbook defines the mandatory human and multisig approval path before any sovereign liquidity becomes **SPENDABLE**. It covers pre-deployment, contract authorisation, liquidity seeding, bridge activation, and go-live sign-off.

No engineering deployment, liquidity movement, bridge operation, or exchange allocation may proceed outside this sequence.

---

## 2. Governance Roles

| Role | Mandate | May sign (2-of-3) | May not |
| --- | --- | --- | --- |
| **Commander** | Strategic authority; corridor policy; go-live arming; kill-switch posture | Phases A, D, E | Sole operational execution; unilateral liquidity seed |
| **Operator** | Technical readiness; deployment integrity; bridge and pool configuration | Phases A, B, C, D | Treasury allocation without Treasurer co-sign; policy override |
| **Treasurer** | Asset custody; vault allocation; reserve backing; exchange exposure caps | Phases A, C, D, E | Contract deployment without Operator co-sign |

### 2.1 Segregation of duties

- **Commander + Treasurer** may approve policy and allocation envelopes but not unilaterally authorise contract bytecode or deployment manifests.
- **Operator + Treasurer** may authorise liquidity amounts and pool parameters but require Commander sign-off for go-live (Phase E).
- **Commander + Operator** may authorise technical deployment but require Treasurer sign-off for any asset movement from vault reserves.

### 2.2 Multisig discipline (2-of-3)

| Rule | Requirement |
| --- | --- |
| Quorum | Minimum **2 distinct roles** on every state-changing approval |
| Same-role double-sign | **Prohibited** ù two signatures from the same role do not satisfy quorum |
| Time binding | Approvals reference a `correlationId`, `approvalWindow`, and `policyVersion` |
| Revocation | Any superseding approval invalidates prior unsigned or in-window pending actions |
| Evidence | Every approval produces a LICK-attested record in `/evidence/signatures/` |

---

## 3. Approval Phases Overview

```
Phase A ??? Phase B ??? Phase C ??? Phase D ??? Phase E
Pre-deploy   Contract      Liquidity      Bridge        Go-live
approval     authorisation authorisation  activation    sign-off
     ?            ?              ?             ?              ?
     ??????????????????????????????????????????????????????????
                    All complete + risk gates green
                              ?
                    State: SPENDABLE (see ù8)
```

| Phase | Name | Primary objective | Minimum quorum |
| --- | --- | --- | --- |
| A | Pre-deployment approval | Scope, risk envelope, vault mapping frozen | Commander + Operator |
| B | Contract authorisation | Deployed surface matches approved manifest | Operator + Treasurer |
| C | Liquidity authorisation | Seed amounts, pool ownership, pricing assumptions | Treasurer + Commander |
| D | Bridge activation | Escrow, corridor register, HTLC/bridge policy armed | Commander + Operator |
| E | Go-live sign-off | System armed for production spend | Commander + Treasurer |

---

## 4. Phase A ù Pre-Deployment Approval

### 4.1 Objective

Freeze the institutional design: vault roles, asset corridors, pool catalogue, bridge topology, exchange integration envelope, and audit evidence plan ù before any contract address is treated as production.

### 4.2 Approval checkpoints

| # | Checkpoint | Evidence artifact | Sign-off |
| --- | --- | --- | --- |
| A1 | Vault charter (VIIùX) ratified | `vault-charter-vii-x.pdf` + hash | Commander |
| A2 | Asset and corridor register approved | `corridor-register-v1.json` + hash | Commander |
| A3 | Pool catalogue and initial pricing assumptions | `pool-catalogue-v1.json` + hash | Treasurer |
| A4 | Bridge escrow design and failure modes | `bridge-escrow-design-v1.pdf` + hash | Operator |
| A5 | Exchange integration envelope (Kraken, Bybit caps) | `exchange-envelope-v1.json` + hash | Treasurer |
| A6 | Audit evidence pack structure accepted | `AUDIT_EVIDENCE_PACK.md` baseline | Commander |
| A7 | Dashboard spec accepted | `TREASURY_DASHBOARD_SPEC.md` baseline | Operator |
| A8 | Multisig roster and key ceremony record | `multisig-roster-v1.json` + ceremony log | Commander + Operator |

### 4.3 Dependency validation (must pass before Phase B)

| Dependency | Validation |
| --- | --- |
| Vault VII (BTC) | Reserve attestation path defined; `<BTC_VAULT_SOURCE>` documented |
| Vault VIII (ETH) | Reserve attestation path defined; `<ETH_VAULT_SOURCE>` documented |
| Vault IX (stables) | USDC/USDT segregation policy documented |
| Vault X (escrow) | Escrow release conditions aligned with bridge lifecycle |
| KBTC policy | Mint/burn authority matrix and reserve ratio floor documented |
| PNR / kill-switch | Fail-closed posture confirmed with infrastructure ops |
| Compliance | AML/sanctions screening scope for bridge and exchange legs defined |

### 4.4 Risk gates (Phase A)

| Gate | Condition | On failure |
| --- | --- | --- |
| RG-A1 Exposure envelope | Aggregate deployable liquidity ? approved treasury envelope | HOLD ù Treasurer review |
| RG-A2 Counterparty | Kraken and Bybit legal/onboarding status = cleared | HOLD ù compliance |
| RG-A3 Key ceremony | Multisig participants and backup procedures attested | BLOCK ù no Phase B |
| RG-A4 Insurance / custody | Custody agreements for BTC and ETH reserves documented | HOLD ù Commander |
| RG-A5 Single-venue concentration | No single exchange > max allocation % in envelope | HOLD ù Treasurer |

**Phase A complete when:** A1ùA8 checkpoints signed; all RG-A gates green; multisig record filed under `/evidence/signatures/phase-a/`.

---

## 5. Phase B ù Contract Authorisation

### 5.1 Objective

Authorise the on-chain and orchestration surface: pool contracts, KBTC wrapper, bridge escrow, governance timelock bindings ù verified against the approved manifest from Phase A.

### 5.2 Approval checkpoints

| # | Checkpoint | Evidence artifact | Sign-off |
| --- | --- | --- | --- |
| B1 | Contract manifest hash matches Phase A catalogue | `contract-manifest-v1.json` | Operator |
| B2 | Source verification status (all production contracts) | `/evidence/contracts/verification/` | Operator |
| B3 | Deployment record (chain, deployer, timestamp, tx ref placeholder) | `/evidence/contracts/deployment/` | Operator |
| B4 | Multisig ownership on spend paths | `multisig-binding-v1.json` | Treasurer |
| B5 | KBTC mint/burn role bindings | `kbtc-governance-v1.json` | Treasurer |
| B6 | Bridge escrow binding to Vault X | `bridge-escrow-binding-v1.json` | Commander |
| B7 | No unauthorised admin keys on production paths | `admin-key-audit-v1.json` | Operator |
| B8 | External audit or internal red-team summary (if required by policy) | `contract-review-v1.pdf` | Commander |

### 5.3 Placeholder address registry (post-deploy, pre-liquidity)

| Surface | Placeholder | Role |
| --- | --- | --- |
| Treasury safe | `<TREASURY_SAFE_ADDRESS>` | Sovereign custody terminus |
| BTC vault source | `<BTC_VAULT_SOURCE>` | Vault VII reserve |
| ETH vault source | `<ETH_VAULT_SOURCE>` | Vault VIII reserve |
| Stable vault | `<STABLE_VAULT_SOURCE>` | Vault IX reserve |
| Bridge escrow | `<BRIDGE_ESCROW_ADDRESS>` | Vault X escrow |
| KBTC token | `<KBTC_TOKEN_ADDRESS>` | Wrapped BTC |
| Pool registry | `<POOL_REGISTRY_ADDRESS>` | Pool catalogue anchor |

### 5.4 Dependency validation (must pass before Phase C)

| Dependency | Validation |
| --- | --- |
| Address parity | All addresses in manifest match verification records |
| Timelock | Material parameter changes require timelock delay per policy |
| Upgrade path | Proxy/immutable posture documented; emergency pause owner = multisig |
| Oracle feeds | Price feed sources and staleness caps documented (no live wiring here) |
| Indexer / observer | Chain observers configured for confirmation depths |

### 5.5 Risk gates (Phase B)

| Gate | Condition | On failure |
| --- | --- | --- |
| RG-B1 Verification | 100% of spend-path contracts verified on intended chains | BLOCK |
| RG-B2 Admin surface | No EOA single-owner on mint, escrow release, or pool admin | BLOCK |
| RG-B3 Escrow binding | Vault X escrow logic matches bridge design doc | BLOCK |
| RG-B4 KBTC ratio | Mint cap tied to attested BTC reserve policy | HOLD |
| RG-B5 Testnet parity | Testnet rehearsal evidence filed (if policy requires) | HOLD |

**Phase B complete when:** B1ùB8 signed; address registry populated with placeholders replaced by attested values; RG-B gates green.

---

## 6. Phase C ù Liquidity Authorisation

### 6.1 Objective

Authorise movement from vault **reserved** balances into **deployed** pool liquidity and internal inventory positions ù still not SPENDABLE until Phases D and E complete.

### 6.2 Pool catalogue (authorised set)

| Pool ID | Pair | Base vault | Quote vault | Notes |
| --- | --- | --- | --- | --- |
| `POOL-ETH-BTC` | ETH/BTC | Vault VIII | Vault VII | Cross-native pair |
| `POOL-ETH-USDC` | ETH/USDC | Vault VIII | Vault IX | Stable leg USDC |
| `POOL-ETH-USDT` | ETH/USDT | Vault VIII | Vault IX | Stable leg USDT |
| `POOL-BTC-USDC` | BTC/USDC | Vault VII | Vault IX | BTC vs stable |
| `POOL-BTC-USDT` | BTC/USDT | Vault VII | Vault IX | BTC vs stable |

### 6.3 Approval checkpoints

| # | Checkpoint | Evidence artifact | Sign-off |
| --- | --- | --- | --- |
| C1 | Per-pool seed amounts approved | `/evidence/pools/seed-authorisation-v1.json` | Treasurer |
| C2 | Initial pricing / band assumptions | `/evidence/pools/pricing-assumptions-v1.json` | Treasurer |
| C3 | Treasury ownership of LP positions documented | `/evidence/pools/treasury-ownership-v1.json` | Treasurer |
| C4 | KBTC initial mint (if applicable) reserve attestation | `/evidence/vaults/kbtc-mint-v1.json` | Treasurer |
| C5 | Reserved vs deployed reconciliation baseline | `/evidence/vaults/deployed-vs-reserved-v1.json` | Treasurer |
| C6 | Slippage and depth policy per pool | `pool-risk-params-v1.json` | Commander |
| C7 | Exchange backfill envelope linked to pools | `exchange-envelope-v1.json` (cross-ref) | Commander |

### 6.4 Dependency validation (must pass before Phase D)

| Dependency | Validation |
| --- | --- |
| Phase B | All contract addresses authorised |
| Reserve attestation | Vault VII BTC and Vault VIII ETH attestations ? 24h old |
| Stable inventory | Vault IX balances match seed authorisation |
| Pool initialization | Pool state = seeded but `bridgeActive = false` |
| KBTC backing | Minted KBTC ? attested BTC reserve ù policy ratio |

### 6.5 Risk gates (Phase C)

| Gate | Condition | On failure |
| --- | --- | --- |
| RG-C1 Concentration | No pool > max % of total deployable liquidity | HOLD |
| RG-C2 Stable depeg | USDC/USDT deviation beyond band ? freeze stable pools | FREEZE |
| RG-C3 KBTC backing | Reserve ratio ? policy floor | BLOCK mint / HOLD |
| RG-C4 Pricing | Initial price outside approved band | HOLD ù Treasurer |
| RG-C5 Reconciliation | Vault ledger = on-chain pool custody (within tolerance) | HOLD |

**Phase C complete when:** C1ùC7 signed; pools seeded; state advances to **AVAILABLE** (not SPENDABLE).

---

## 7. Phase D ù Bridge Activation

### 7.1 Objective

Arm cross-chain bridge operations: BTC ? ETH ? stables via Vault X escrow, with quote-lock-settle-release lifecycle under corridor register.

### 7.2 Approval checkpoints

| # | Checkpoint | Evidence artifact | Sign-off |
| --- | --- | --- | --- |
| D1 | Corridor register entries for each bridge path | `/evidence/bridges/corridor-register-v1.json` | Commander |
| D2 | Escrow funding authorisation (Vault X) | `/evidence/vaults/vault-x-allocation-v1.json` | Treasurer |
| D3 | Confirmation depth policy (BTC, ETH) | `confirmation-policy-v1.json` | Operator |
| D4 | HTLC / atomic swap parameter binding | `bridge-params-v1.json` | Operator |
| D5 | Observer and finality wiring attestation | `observer-attestation-v1.json` | Operator |
| D6 | Bridge dry-run evidence (non-production or controlled) | `/evidence/bridges/dry-run-v1/` | Operator |
| D7 | Failure and rollback playbook acknowledged | `bridge-failure-playbook-v1.pdf` | Commander |

### 7.3 Bridge paths (authorised set)

| Path ID | Source asset | Destination asset | Escrow | Max in-flight |
| --- | --- | --- | --- | --- |
| `BRIDGE-BTC-ETH` | BTC (Vault VII) | ETH (Vault VIII) | Vault X | `<BRIDGE_MAX_INFLIGHT_BTC_ETH>` |
| `BRIDGE-ETH-BTC` | ETH (Vault VIII) | BTC (Vault VII) | Vault X | `<BRIDGE_MAX_INFLIGHT_ETH_BTC>` |
| `BRIDGE-ETH-USDC` | ETH | USDC (Vault IX) | Vault X | `<BRIDGE_MAX_INFLIGHT_ETH_USDC>` |
| `BRIDGE-ETH-USDT` | ETH | USDT (Vault IX) | Vault X | `<BRIDGE_MAX_INFLIGHT_ETH_USDT>` |
| `BRIDGE-BTC-STABLE` | BTC | USDC/USDT | Vault X | `<BRIDGE_MAX_INFLIGHT_BTC_STABLE>` |

### 7.4 Dependency validation (must pass before Phase E)

| Dependency | Validation |
| --- | --- |
| Phase C | Pools AVAILABLE with reconciled depth |
| Escrow balance | Vault X ? authorised escrow allocation |
| Observers | BTC ? policy confirmations; ETH ? policy blocks |
| Corridor budget | Each path has non-zero remaining risk budget |
| Kill-switch | PNR preflight reachable; kill-switch test = fail-closed |

### 7.5 Risk gates (Phase D)

| Gate | Condition | On failure |
| --- | --- | --- |
| RG-D1 In-flight cap | Aggregate bridge in-flight ? envelope | HOLD |
| RG-D2 Escrow solvency | Escrow covers max simultaneous releases | BLOCK |
| RG-D3 Corridor pause | Any paused corridor ? path disabled | DISABLE path |
| RG-D4 Oracle staleness | Feed older than staleness cap | HOLD new quotes |
| RG-D5 Reorg policy | Reorg depth triggers automatic HOLD | HOLD |

**Phase D complete when:** D1ùD7 signed; `bridgeActive = true`; bridge state **ARMED** (still requires Phase E for SPENDABLE).

---

## 8. Phase E ù Go-Live Sign-Off

### 8.1 Objective

Formal production arming: sovereign liquidity system may accept external swap, bridge, and exchange-backfill traffic subject to live risk gates.

### 8.2 Approval checkpoints

| # | Checkpoint | Evidence artifact | Sign-off |
| --- | --- | --- | --- |
| E1 | End-to-end evidence pack complete | `/evidence/` tree per AUDIT_EVIDENCE_PACK | Commander |
| E2 | Dashboard live with VISIBLE ? AVAILABLE ? SPENDABLE states | Dashboard attestation screenshot + hash | Operator |
| E3 | Exchange integration read-only health (Kraken, Bybit) | `exchange-health-v1.json` | Operator |
| E4 | Runbook and escalation roster current | `escalation-roster-v1.json` | Commander |
| E5 | Compliance final attestation | `compliance-go-live-v1.pdf` | Commander |
| E6 | Treasurer reserve and deployment reconciliation | `go-live-reconciliation-v1.json` | Treasurer |
| E7 | Go-live arming record (PNR-aligned) | `go-live-arming-v1.json` | Commander + Treasurer |

### 8.3 Go-live risk gates (all must be green)

| Gate | Condition |
| --- | --- |
| RG-E1 | Phases AùD complete with no open HOLD |
| RG-E2 | No critical Sentinel or infrastructure alerts |
| RG-E3 | Audit hash manifest published to `/evidence/audit_hashes/` |
| RG-E4 | 2-of-3 multisig on E7 from Commander + Treasurer (distinct roles) |
| RG-E5 | Exchange allocations ? per-venue caps |

---

## 9. Liquidity States and SPENDABLE Condition

### 9.1 State model

| State | Meaning | User-facing | Swap / bridge | Exchange backfill |
| --- | --- | --- | --- | --- |
| **VISIBLE** | Positions observable on dashboard; no operational authority | Yes | No | No |
| **AVAILABLE** | Pools seeded; reserves attested; bridge not armed | Yes | Internal test only | No |
| **SPENDABLE** | Full production authority within envelopes | Yes | Yes | Yes |

### 9.2 Condition for SPENDABLE

The system becomes **SPENDABLE** only when **all** of the following are true:

1. **Phases AùE complete** with signed evidence for every checkpoint in ù4ùù8.
2. **Multisig go-live record (E7)** signed by **Commander + Treasurer** (2-of-3, distinct roles).
3. **Operator attestation (E2, E3)** confirms dashboard and exchange health surfaces are live.
4. **Reconciliation (E6):** `deployed + reserved + in-flight + escrow = attested vault totals` within documented tolerance.
5. **KBTC backing:** `KBTC_supply ? BTC_reserve ù policy_ratio`.
6. **Bridge state:** `bridgeActive = true` and all authorised paths have remaining corridor budget.
7. **Risk gates:** RG-E1 through RG-E5 green; no active FREEZE or KILL on any pool or path.
8. **PNR / kill-switch:** `state = Armed` and `killSwitchArmed = false` (fail-closed if unreachable).
9. **Audit manifest:** SHA-256 manifest of `/evidence/` published and LICK-signed.

Until condition 1ù9 hold, production swaps, bridge releases, and exchange withdrawals remain **prohibited** regardless of technical capability.

### 9.3 De-arming (SPENDABLE ? AVAILABLE or HOLD)

| Trigger | Action | Authority |
| --- | --- | --- |
| Kill-switch armed | Immediate HOLD all spend paths | Automatic |
| Reserve attestation stale | HOLD new swaps; bridge quotes disabled | Automatic |
| Reconciliation breach | HOLD + Treasurer investigation | Automatic + Treasurer |
| Commander de-arm order | `bridgeActive = false`; pools to AVAILABLE | Commander + Treasurer |
| Compliance escalation | FREEZE affected assets | Compliance + Commander |

---

## 10. Approval Record Template (per checkpoint)

| Field | Value |
| --- | --- |
| `checkpointId` | e.g. `C1` |
| `correlationId` | `<CORRELATION_ID>` |
| `policyVersion` | e.g. `v1.0.0` |
| `artifactHash` | SHA-256 of evidence file |
| `role` | Commander \| Operator \| Treasurer |
| `signerId` | `<SIGNER_ID>` |
| `timestamp` | ISO-8601 UTC |
| `multisigTxRef` | `<MULTISIG_TX_REF_PLACEHOLDER>` |
| `notes` | Free text (no PII) |

---

## 11. Escalation Matrix

| Severity | Condition | Notify | Decision within |
| --- | --- | --- | --- |
| CRITICAL | Kill-switch, reconciliation breach, KBTC under-back | Commander, Treasurer, HardKore bridge | 15 minutes |
| HIGH | Bridge stuck in-flight, exchange withdrawal anomaly | Operator, Treasurer | 1 hour |
| MEDIUM | Oracle staleness, pool depth below floor | Operator | 4 hours |
| LOW | Documentation drift, dashboard cosmetic | Operator | 5 business days |

---

## 12. Delegated authority alignment

Amount bands, withdrawal tiers, CEX caps, and slippage defaults are aligned to [DA-HVP-001-PROD](../Delegated-Authority-Policy-Production.md) via [DELEGATED_AUTHORITY_ALIGNMENT.md](DELEGATED_AUTHORITY_ALIGNMENT.md).

---

## 13. Document Control

| Version | Date | Author | Change |
| --- | --- | --- | --- |
| 1.0.0 | `<DOC_DATE>` | Treasury Governance | Initial sovereign liquidity approval playbook |

**Review cycle:** Quarterly or after any material contract upgrade, vault reallocation, or exchange envelope change.
