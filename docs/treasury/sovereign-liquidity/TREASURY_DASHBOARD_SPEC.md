# Sovereign Multi-Chain Liquidity ? Treasury Dashboard Specification

**Document class:** Monitoring and observability specification (non-executable)  
**Audience:** Commander, Treasurer, Operator, audit, KoreHQ / OmniView consumers  
**System:** Vaults VII?X, pools, bridge, KBTC, Kraken/Bybit mirrors  

---

## 1. Purpose

This specification defines the treasury monitoring dashboard for the sovereign multi-chain liquidity system. It covers key metrics, liquidity states (VISIBLE ? AVAILABLE ? SPENDABLE), and required views for vault, chain, and asset exposure.

The dashboard is **read-only** from a governance perspective; state changes occur only through multisig and policy engines ? never through dashboard controls in production without separate runbook gating.

---

## 2. Dashboard Objectives

| Objective | Description |
| --- | --- |
| Single pane of truth | Consolidated sovereign liquidity posture |
| State clarity | Every position tagged VISIBLE / AVAILABLE / SPENDABLE |
| Risk visibility | Depth, slippage, bridge in-flight, exchange concentration |
| Audit support | Exportable snapshots aligned with AUDIT_EVIDENCE_PACK |
| Fail-closed signaling | Kill-switch, HOLD, FREEZE prominently surfaced |

---

## 3. Liquidity States

### 3.1 State definitions

| State | Code | Meaning | Typical triggers |
| --- | --- | --- | --- |
| **VISIBLE** | `VIS` | Position observable; attested or indexed; **no spend authority** | Pre-seed, post-attestation read-only |
| **AVAILABLE** | `AVL` | Reserves deployed to pools or escrow; **internal ops only**; bridge not armed or not SPENDABLE | Phase C complete; Phase D/E incomplete |
| **SPENDABLE** | `SPD` | Full production authority within envelopes | Phase E complete; all RG-E gates green |

### 3.2 State transition diagram (textual)

```
         attestation / indexing
    ?????????????????????????????? VISIBLE
                                         ?
                         Phase C seed + reconciliation
                                         ?
                                    AVAILABLE
                                         ?
              Phase D bridge arm + Phase E go-live + PNR armed
                                         ?
                                    SPENDABLE
                                         ?
         kill-switch ? HOLD ? de-arm ? reconciliation breach
                                         ?
                              AVAILABLE or HOLD (policy)
```

### 3.3 State display rules

| Rule | Requirement |
| --- | --- |
| Color coding | VIS = neutral; AVL = caution; SPD = positive only when all gates green |
| HOLD overlay | Red banner when any subsystem HOLD active |
| Per-asset state | Asset may be SPD globally but HOLD on specific pool (show both) |
| SPENDABLE badge | Shown only when APPROVAL_PLAYBOOK ?9.2 conditions all true |
| Stale data | Data older than SLA ? downgrade display to VIS with stale flag |

### 3.4 SPENDABLE gate indicators (dashboard panel)

| Indicator | Source | Required for SPD badge |
| --- | --- | --- |
| Phases A?E complete | `/evidence/signatures/` | Yes |
| PNR `state = Armed` | PNR preflight | Yes |
| `killSwitchArmed = false` | PNR preflight | Yes |
| Reconciliation MATCH | deployed-vs-reserved | Yes |
| KBTC ratio PASS | reserve validation | Yes |
| Bridge `bridgeActive` | bridge coordinator | Yes |
| No CRITICAL alerts | Sentinel | Yes |

---

## 4. Key Metrics

### 4.1 Primary metrics (always visible)

| Metric ID | Name | Definition | Unit | Refresh |
| --- | --- | --- | --- | --- |
| `M-TDL` | Total deployed liquidity | Sum of assets in pools + escrow + in-flight bridge (excludes pure reserved) | USD equivalent | 60s |
| `M-PD-*` | Pool depth | Per-pool base + quote reserves | Native asset | 30s |
| `M-BB-*` | Bridge balances | Vault X escrow + per-path in-flight | Native asset | 60s |
| `M-SSR` | Swap success rate | Successful internal swaps / attempted (24h) | % | 5m |
| `M-SLP-*` | Slippage range | Min/max/avg realized slippage per pool (24h) | bps | 5m |

### 4.2 Secondary metrics

| Metric ID | Name | Definition |
| --- | --- | --- |
| `M-RES-*` | Reserved vs deployed | Per vault: reserved, deployed, available |
| `M-KBTC-R` | KBTC backing ratio | BTC reserve / KBTC supply |
| `M-CEX-K` | Kraken mirrored | Tokenised liquidity at Kraken |
| `M-CEX-B` | Bybit mirrored | Tokenised liquidity at Bybit |
| `M-CORR` | Corridor budget remaining | Per bridge path |
| `M-SSR-B` | Bridge success rate | Completed / attempted bridges (24h) |
| `M-FEE` | Pool fee accrual | Treasury-owned LP fees (24h / 7d) |
| `M-ORACLE` | Oracle staleness max | Worst feed age across pools |

### 4.3 Metric calculation notes

| Metric | Calculation guidance |
| --- | --- |
| Total deployed liquidity (`M-TDL`) | ? pool reserves + Vault X escrow + bridge in-flight; USD via policy oracle set |
| Pool depth (`M-PD-*`) | On-chain pool contract reserves; reconciled to vault ledger |
| Bridge balances (`M-BB-*`) | Escrow on-chain balance + off-chain in-flight register |
| Swap success rate (`M-SSR`) | Excludes user rejections before submission; includes risk-gate rejects |
| Slippage range (`M-SLP-*`) | Realized vs quote at execution time |

### 4.4 Alert thresholds (defaults ? placeholders)

Threshold values align to [DELEGATED_AUTHORITY_ALIGNMENT.md](DELEGATED_AUTHORITY_ALIGNMENT.md).

| Metric | Warning | Critical |
| --- | --- | --- |
| Pool depth vs `minDepth` | < 150% of min | < 100% of min |
| Swap success rate (24h) | < 98% | < 95% |
| Slippage avg | > 50 bps (`SLIPPAGE_WARN_BPS`) | > 100 bps (`SLIPPAGE_CRIT_BPS`) |
| KBTC ratio | < 1.02 | < 1.00 |
| Reconciliation variance | > 0.1% | > 0.5% |
| Oracle staleness | > 45s | > 60s |

---

## 5. Views

### 5.1 View catalogue

| View ID | Name | Primary user |
| --- | --- | --- |
| `V-SUM` | Executive summary | Commander |
| `V-VAULT` | Per-vault usage | Treasurer |
| `V-CHAIN` | Per-chain liquidity | Operator |
| `V-ASSET` | Per-asset exposure | Treasurer |
| `V-POOL` | Pool detail | Operator |
| `V-BRIDGE` | Bridge operations | Operator |
| `V-CEX` | Exchange mirrors | Treasurer |
| `V-AUDIT` | Evidence export | Audit / Scribe |
| `V-GOV` | Governance status | Commander |

### 5.2 Executive summary (`V-SUM`)

| Widget | Content |
| --- | --- |
| System state badge | VISIBLE \| AVAILABLE \| SPENDABLE + HOLD overlay |
| `M-TDL` | Total deployed liquidity (USD equiv) |
| Vault rollup | VII / VIII / IX / X deployed % |
| Top pools | Depth ranking |
| Bridge in-flight | Count and USD equiv |
| Alerts | Active warnings and criticals |
| PNR / kill-switch | Armed state |

### 5.3 Per-vault usage (`V-VAULT`)

| Column | Description |
| --- | --- |
| Vault ID | VII, VIII, IX, X |
| Source placeholder | `<BTC_VAULT_SOURCE>`, etc. |
| Total attested | Latest attestation |
| Reserved | Policy-held |
| Deployed pools | Sum to M3 |
| Deployed bridge | Escrow + in-flight |
| Exchange mirrored | If vault asset at CEX |
| Available | Remaining |
| State | VIS / AVL / SPD per vault rules |
| Reconciliation | MATCH \| VARIANCE |

**Vault-specific panels:**

| Vault | Additional widgets |
| --- | --- |
| VII | BTC reserve chart; KBTC backing link |
| VIII | ETH gas reserve buffer (if policy) |
| IX | USDC vs USDT split |
| X | Escrow balance; in-flight bridge table |

### 5.4 Per-chain liquidity (`V-CHAIN`)

| Chain | Assets displayed |
| --- | --- |
| Bitcoin | BTC in Vault VII; bridge locks; CEX mirror |
| Ethereum | ETH, USDC, USDT, KBTC; all pools; escrow |
| Bridge cross-chain | In-flight by path; confirmation progress |

| Widget | Content |
| --- | --- |
| Chain totals | Native units + USD equiv |
| Confirmation queue | Pending BTC / ETH confirmations |
| Observer health | Per-chain observer status |
| Finality lag | Blocks / confirmations behind policy |

### 5.5 Per-asset exposure (`V-ASSET`)

| Asset | Exposure components |
| --- | --- |
| BTC | Vault VII + BTC pools + bridge + Kraken + Bybit |
| ETH | Vault VIII + ETH pools + bridge + CEX |
| USDC | Vault IX + pools + bridge + CEX |
| USDT | Vault IX + pools + bridge + CEX |
| KBTC | Supply + backing ratio + pool KBTC inventory |

| Column | Description |
| --- | --- |
| Total exposure | Sum across components |
| On-chain deployed | Pools + escrow |
| Reserved | Vault reserved |
| CEX mirrored | Per venue |
| Concentration % | vs total sovereign envelope |
| Limit | Policy cap |
| Headroom | Limit ? exposure |
| State | Worst child state |

### 5.6 Pool detail (`V-POOL`)

Per `POOL-*`:

| Widget | Metrics |
| --- | --- |
| Reserves | Base and quote amounts |
| Implied price | vs oracle |
| Depth chart | Historical 24h |
| `M-PD-*` | Current depth |
| `M-SLP-*` | Slippage range |
| Trade volume | 24h |
| Treasury LP share | % ownership |
| State | VIS / AVL / SPD |
| Last reconciliation | Timestamp + status |

### 5.7 Bridge operations (`V-BRIDGE`)

| Widget | Content |
| --- | --- |
| Active operations | `bridgeOpId`, path, state, time in state |
| Escrow balance | Vault X |
| Corridor budgets | Remaining per path |
| Success rate | `M-SSR-B` |
| Stuck operations | > SLA in LOCKED or SETTLING |
| Confirmation tracker | Per-op confirmation depth |

### 5.8 Exchange mirrors (`V-CEX`)

| Widget | Content |
| --- | --- |
| Kraken allocation | Per asset; % of cap |
| Bybit allocation | Per asset; % of cap |
| Reconciliation status | MATCH / INVESTIGATE |
| Venue health | API, latency, last poll |
| Routing mode | INTERNAL_ONLY \| EXCHANGE_ASSIST \| HOLD |

### 5.9 Evidence export (`V-AUDIT`)

| Export | Format | Content |
| --- | --- | --- |
| Daily snapshot | JSON + PDF summary | All primary metrics |
| Pool snapshot | JSON per pool | Depth, ownership, reconciliation |
| Bridge register | JSON | In-flight + completed 24h |
| Vault reconciliation | JSON | deployed-vs-reserved |
| Manifest hook | Link to `/evidence/audit_hashes/` | ? |

Exports include `correlationId`, `snapshotTime`, and SHA-256 of payload.

### 5.10 Governance status (`V-GOV`)

| Widget | Content |
| --- | --- |
| Phase completion | A?E checkpoint matrix |
| Pending sign-offs | Open checkpoints |
| Multisig roster | Role assignments (no keys) |
| Policy version | Current `policyVersion` |
| Last go-live arm | E7 record summary |
| De-arm history | Last 90 days |

---

## 6. Data Sources

| Source | Data |
| --- | --- |
| On-chain indexers | Pool reserves, escrow, KBTC supply |
| Vault attestation service | Vault VII?IX balances |
| Bridge coordinator | In-flight register, op states |
| KoreOracle (read-only) | Prices, staleness |
| Exchange poll service | Kraken / Bybit balances |
| PNR module | Armed / kill-switch |
| Sentinel | Alerts |
| Evidence store | Governance checkpoint status |
| Reconciliation job | deployed-vs-reserved |

---

## 7. Access Control

| Role | Views | Export |
| --- | --- | --- |
| Commander | All | Yes |
| Treasurer | V-SUM, V-VAULT, V-ASSET, V-CEX, V-AUDIT | Yes |
| Operator | V-SUM, V-CHAIN, V-POOL, V-BRIDGE, V-GOV | Yes |
| Audit (read-only) | V-AUDIT + all metrics | Yes |
| Engineering (read-only) | V-CHAIN, V-POOL, V-BRIDGE | No export |

---

## 8. SLA and Freshness

| Data class | Max staleness | On stale |
| --- | --- | --- |
| On-chain pool reserves | 120s | Stale flag |
| Vault attestation | 24h | Vault ? VIS |
| CEX mirror | 300s | CEX routing HOLD recommendation |
| PNR status | 60s | Fail-closed SPD badge removal |
| Bridge in-flight | 60s | Warning |

---

## 9. Integration Points

| Consumer | Integration |
| --- | --- |
| OmniView | Embed V-SUM and alert stream |
| KoreHQ | Executive rollup |
| Sentinel | Alert threshold configuration |
| The Scribe | V-AUDIT scheduled exports |
| APPROVAL_PLAYBOOK | E2 dashboard attestation checkpoint |
| DELEGATED_AUTHORITY_ALIGNMENT | Alert threshold source (`SLIPPAGE_*_BPS`, withdrawal tiers) |

---

## 10. UI State Matrix (summary table)

| Subsystem | VISIBLE | AVAILABLE | SPENDABLE |
| --- | --- | --- | --- |
| Vaults | Attested, not deployed | Deployed to pools/escrow | Production traffic |
| Pools | Indexed empty or seeded read-only | Seeded; test swaps only | Live swaps |
| Bridge | Design visible | Disabled | Armed paths active |
| KBTC | Supply visible | Mint/burn gated | Mint/burn per policy |
| CEX mirror | Balance visible | No routing | EXCHANGE_ASSIST allowed |
| Dashboard exports | Metadata only | Full snapshots | Full + live ops |

---

## 11. Document Control

| Version | Date | Author | Change |
| --- | --- | --- | --- |
| 1.0.0 | `<DOC_DATE>` | Treasury Governance | Initial dashboard specification |
