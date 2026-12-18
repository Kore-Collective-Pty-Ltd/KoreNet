# 07 — FAMILY MATURITY MATRIX

Independent maturity calculation for each of the 100 families

**Generated:** 2026-12-12T19:37:33Z  
**Method:** brownfield assessment. Every statement below is traceable to a repository path or a measured value recorded in `Scripts/omega_gap_matrix/`.  
**Runtime verification:** not performed by this assessment. `deployable` means a deployment artifact exists, never that a service is running correctly.

---

## Scoring model (published so it can be checked)

Base scores are measured, not estimated:

| Dimension | Derivation |
|---|---|
| FUNCTIONAL | Owned families: `30 + 45 x (non-UNKNOWN share) - 10 x (duplicate share)`. Un-owned families with source references: fixed `22`. |
| INTEGRATION | `0.6 x deployable% + 0.4 x CI%`, then reduced by 25% of every open gap penalty on that family. |
| TEST | Share of the family's components with test evidence. |
| DOCUMENTATION | Share of the family's components carrying a README. |
| OPERATIONS | Share of the family's components referenced in a CI workflow. |
| SECURITY / DATA / OBSERVABILITY / GOVERNANCE / COMPLIANCE / RESILIENCE | Start from a neutral baseline (62 / 55 / 45 / 58 / 52 / 45) and are reduced by open gaps mapped to that dimension. A neutral baseline is used deliberately: absence of a catalogued gap is not evidence of strength, so these never start at 100. |

Gap penalties: P0 = 45, P1 = 22, P2 = 9, P3 = 4, P4 = 1, multiplied by state weight
(OPEN 1.0, PARTIAL 0.6, CLOSED 0.0).

Tier gates, applied in order — a family stops at the first gate it fails:

| Tier | Requires |
|---|---|
| 1 FOUNDATION | FUNCTIONAL >= 40, DOCUMENTATION >= 5 |
| 2 CORE | FUNCTIONAL >= 55, TEST >= 15 |
| 3 INTEGRATED | INTEGRATION >= 50, SECURITY >= 50 |
| 4 PRODUCTION | OPERATIONS >= 60, OBSERVABILITY >= 50, RESILIENCE >= 50 |
| 5 SOVEREIGN | GOVERNANCE >= 60, COMPLIANCE >= 60 |
| 6-14 | every dimension >= 65 / 70 / 75 / 78 / 80 / 82 / 85 / 88 / 95 |

The result is then **capped** by the lowest `tierCap` of any open gap on that family.
This is what stops a critical failure being averaged away: a family with an open P0 whose
`tierCap` is 2 cannot report tier 5 no matter how good its other scores are.

**System tier = 0 (TIER 0 DISCOVERY)** = the minimum across all families.

## Tier distribution

- **Tier 0 TIER 0 DISCOVERY** — 18 families
- **Tier 1 TIER 1 FOUNDATION** — 2 families
- **Tier 2 TIER 2 CORE** — 24 families
- **Tier 3 TIER 3 INTEGRATED** — 56 families

## Full matrix

| Family | Owned | Comp | FUNC | INTE | SECU | DATA | OPER | OBSE | TEST | GOVE | COMP | RESI | DOCU | Raw | Cap | **Current** | Gap |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| F01 KORE NATION CORE | Y | 6 | 75.0 | 34.0 | 62.0 | 41.8 | 16.7 | 45.0 | 66.7 | 58.0 | 52.0 | 45.0 | 63.4 | 2 | 5 | **2** | 12 |
| F02 KORENET | Y | 277 | 68.5 | 52.4 | 35.0 | 55.0 | 21.9 | 45.0 | 80.5 | 44.8 | 52.0 | 45.0 | 65.3 | 2 | 2 | **2** | 12 |
| F03 KORECHAIN | Y | 10 | 75.0 | 78.0 | 62.0 | 55.0 | 60.0 | 45.0 | 90.0 | 58.0 | 52.0 | 45.0 | 60.0 | 3 | 14 | **3** | 11 |
| F04 KOREID | Y | 8 | 75.0 | 72.5 | 62.0 | 55.0 | 50.0 | 45.0 | 75.0 | 58.0 | 52.0 | 45.0 | 61.2 | 3 | 14 | **3** | 11 |
| F05 KOREVAULT | Y | 11 | 75.0 | 72.8 | 62.0 | 10.0 | 81.8 | 45.0 | 90.9 | 58.0 | 52.0 | 45.0 | 59.5 | 3 | 2 | **2** | 12 |
| F06 KOREROUTER | Y | 10 | 75.0 | 74.0 | 62.0 | 55.0 | 80.0 | 45.0 | 80.0 | 58.0 | 52.0 | 45.0 | 60.0 | 3 | 14 | **3** | 11 |
| F07 KOREORACLE | Y | 4 | 69.6 | 73.9 | 62.0 | 55.0 | 75.0 | 45.0 | 100.0 | 58.0 | 52.0 | 45.0 | 67.5 | 3 | 8 | **3** | 11 |
| F08 KOREPULSE | Y | 2 | 75.0 | 80.0 | 62.0 | 55.0 | 50.0 | 45.0 | 100.0 | 58.0 | 52.0 | 45.0 | 55.0 | 3 | 14 | **3** | 11 |
| F09 KOREVALUES | Y | 2 | 75.0 | 80.0 | 62.0 | 55.0 | 50.0 | 45.0 | 100.0 | 58.0 | 52.0 | 45.0 | 55.0 | 3 | 14 | **3** | 11 |
| F10 KOREPAY | Y | 9 | 75.0 | 71.1 | 62.0 | 55.0 | 44.4 | 45.0 | 77.8 | 58.0 | 52.0 | 45.0 | 55.0 | 3 | 14 | **3** | 11 |
| F11 KOREAUTH | Y | 4 | 75.0 | 72.6 | 25.0 | 55.0 | 50.0 | 45.0 | 100.0 | 58.0 | 52.0 | 45.0 | 43.5 | 2 | 2 | **2** | 12 |
| F12 KOREGOVERNANCE | Y | 7 | 75.0 | 48.6 | 62.0 | 55.0 | 28.6 | 45.0 | 85.7 | 29.6 | 52.0 | 45.0 | 62.1 | 2 | 3 | **2** | 12 |
| F13 KORECOMPLIANCE | Y | 7 | 68.6 | 74.6 | 62.0 | 55.0 | 71.4 | 18.0 | 71.4 | 58.0 | 52.0 | 45.0 | 69.3 | 3 | 3 | **3** | 11 |
| F14 KORESTANDARDS | Y | 4 | 75.0 | 100.0 | 62.0 | 55.0 | 100.0 | 45.0 | 75.0 | 58.0 | 52.0 | 45.0 | 67.5 | 3 | 14 | **3** | 11 |
| F15 KOREPOLICY | Y | 1 | 75.0 | 60.0 | 62.0 | 55.0 | 0.0 | 45.0 | 100.0 | 58.0 | 52.0 | 45.0 | 55.0 | 3 | 14 | **3** | 11 |
| F16 KOREREPOSITORY | N | 0 | 22.0 | 10.9 | 62.0 | 49.6 | 0.0 | 45.0 | 0.0 | 58.0 | 52.0 | 45.0 | 55.0 | 0 | 6 | **0** | 14 |
| F17 KOREDEPOSITORY | N | 0 | 22.0 | 10.9 | 62.0 | 49.6 | 0.0 | 45.0 | 0.0 | 58.0 | 52.0 | 45.0 | 52.5 | 0 | 6 | **0** | 14 |
| F18 KOREORCHESTRATOR | Y | 7 | 75.0 | 76.1 | 62.0 | 55.0 | 42.9 | 45.0 | 85.7 | 52.6 | 52.0 | 45.0 | 62.1 | 3 | 6 | **3** | 11 |
| F19 KOREAI | Y | 6 | 73.3 | 76.7 | 62.0 | 55.0 | 66.7 | 45.0 | 100.0 | 58.0 | 52.0 | 45.0 | 40.5 | 3 | 14 | **3** | 11 |
| F20 SENTINEL | Y | 34 | 75.0 | 80.0 | 62.0 | 55.0 | 85.3 | 45.0 | 85.3 | 58.0 | 52.0 | 45.0 | 65.3 | 3 | 14 | **3** | 11 |
| F21 KRPT | Y | 2 | 75.0 | 70.0 | 62.0 | 55.0 | 100.0 | 45.0 | 100.0 | 58.0 | 52.0 | 45.0 | 80.0 | 3 | 14 | **3** | 11 |
| F22 DQS | N | 0 | 22.0 | 10.9 | 62.0 | 49.6 | 0.0 | 45.0 | 0.0 | 58.0 | 52.0 | 45.0 | 22.5 | 0 | 6 | **0** | 14 |
| F23 IFICH | Y | 1 | 75.0 | 60.0 | 62.0 | 55.0 | 0.0 | 45.0 | 100.0 | 58.0 | 52.0 | 45.0 | 25.5 | 3 | 14 | **3** | 11 |
| F24 AFRA | Y | 2 | 75.0 | 50.0 | 62.0 | 55.0 | 50.0 | 45.0 | 100.0 | 58.0 | 52.0 | 45.0 | 80.0 | 3 | 14 | **3** | 11 |
| F25 ACB | Y | 1 | 75.0 | 60.0 | 62.0 | 55.0 | 0.0 | 45.0 | 100.0 | 58.0 | 52.0 | 45.0 | 55.0 | 3 | 14 | **3** | 11 |
| F26 S.A.T.O.S.H.I. | Y | 2 | 75.0 | 30.0 | 62.0 | 55.0 | 0.0 | 45.0 | 100.0 | 58.0 | 52.0 | 45.0 | 49.5 | 2 | 14 | **2** | 12 |
| F27 GRU | Y | 1 | 75.0 | 60.0 | 62.0 | 55.0 | 0.0 | 45.0 | 100.0 | 58.0 | 52.0 | 45.0 | 31.5 | 3 | 14 | **3** | 11 |
| F28 KOREUP | Y | 1 | 75.0 | 58.9 | 62.0 | 49.6 | 0.0 | 45.0 | 0.0 | 58.0 | 52.0 | 45.0 | 28.5 | 1 | 6 | **1** | 13 |
| F29 GETBACK | N | 0 | 22.0 | 10.9 | 62.0 | 49.6 | 0.0 | 45.0 | 0.0 | 58.0 | 52.0 | 45.0 | 22.5 | 0 | 6 | **0** | 14 |
| F30 KORE TAXI | N | 0 | 22.0 | 10.9 | 62.0 | 49.6 | 0.0 | 45.0 | 0.0 | 58.0 | 52.0 | 45.0 | 15.0 | 0 | 6 | **0** | 14 |
| F31 UBI | Y | 1 | 75.0 | 100.0 | 62.0 | 55.0 | 100.0 | 45.0 | 100.0 | 58.0 | 52.0 | 45.0 | 55.0 | 3 | 14 | **3** | 11 |
| F32 MEDICAL | Y | 1 | 75.0 | 60.0 | 62.0 | 55.0 | 0.0 | 45.0 | 100.0 | 58.0 | 52.0 | 45.0 | 55.0 | 3 | 14 | **3** | 11 |
| F33 EDUCATION | Y | 2 | 75.0 | 80.0 | 62.0 | 55.0 | 50.0 | 45.0 | 100.0 | 58.0 | 52.0 | 45.0 | 80.0 | 3 | 14 | **3** | 11 |
| F34 PASSPORT | Y | 1 | 75.0 | 100.0 | 62.0 | 55.0 | 100.0 | 45.0 | 100.0 | 58.0 | 52.0 | 45.0 | 55.0 | 3 | 14 | **3** | 11 |
| F35 DIPLOMATIC | Y | 2 | 75.0 | 30.0 | 62.0 | 55.0 | 0.0 | 45.0 | 100.0 | 58.0 | 52.0 | 45.0 | 40.5 | 2 | 14 | **2** | 12 |
| F36 TREATY | Y | 1 | 75.0 | 100.0 | 62.0 | 55.0 | 100.0 | 45.0 | 100.0 | 58.0 | 52.0 | 45.0 | 55.0 | 3 | 14 | **3** | 11 |
| F37 DEBT | Y | 1 | 75.0 | 60.0 | 62.0 | 55.0 | 0.0 | 45.0 | 100.0 | 58.0 | 52.0 | 45.0 | 55.0 | 3 | 14 | **3** | 11 |
| F38 TREASURY | Y | 15 | 75.0 | 67.7 | 62.0 | 5.0 | 66.7 | 45.0 | 66.7 | 58.0 | 52.0 | 45.0 | 55.0 | 3 | 2 | **2** | 12 |
| F39 MONETARY LAYER | Y | 4 | 75.0 | 46.0 | 62.0 | 10.0 | 25.0 | 45.0 | 75.0 | 58.0 | 52.0 | 45.0 | 55.0 | 2 | 2 | **2** | 12 |
| F40 LEGACY-MONETARY TRANSITION | N | 0 | 22.0 | 10.9 | 62.0 | 49.6 | 0.0 | 45.0 | 0.0 | 58.0 | 52.0 | 45.0 | 43.5 | 0 | 6 | **0** | 14 |
| F41 TOKENIZATION | Y | 3 | 75.0 | 73.3 | 62.0 | 55.0 | 33.3 | 45.0 | 100.0 | 58.0 | 52.0 | 45.0 | 55.0 | 3 | 14 | **3** | 11 |
| F42 MINTING | Y | 1 | 75.0 | 100.0 | 62.0 | 55.0 | 100.0 | 45.0 | 100.0 | 58.0 | 52.0 | 45.0 | 55.0 | 3 | 14 | **3** | 11 |
| F43 BURN / RETIREMENT | N | 0 | 22.0 | 10.9 | 62.0 | 49.6 | 0.0 | 45.0 | 0.0 | 58.0 | 52.0 | 45.0 | 55.0 | 0 | 6 | **0** | 14 |
| F44 LIQUIDITY | Y | 10 | 75.0 | 64.0 | 62.0 | 55.0 | 40.0 | 45.0 | 60.0 | 58.0 | 52.0 | 45.0 | 55.0 | 3 | 14 | **3** | 11 |
| F45 PRIVATE MARKETS | N | 0 | 22.0 | 10.9 | 62.0 | 49.6 | 0.0 | 45.0 | 0.0 | 58.0 | 52.0 | 45.0 | 22.5 | 0 | 6 | **0** | 14 |
| F46 PUBLIC MARKETS | Y | 3 | 75.0 | 100.0 | 62.0 | 55.0 | 100.0 | 45.0 | 66.7 | 58.0 | 52.0 | 45.0 | 52.5 | 3 | 14 | **3** | 11 |
| F47 TRADING PAIRS | Y | 4 | 75.0 | 75.0 | 62.0 | 55.0 | 75.0 | 45.0 | 75.0 | 58.0 | 52.0 | 45.0 | 55.0 | 3 | 14 | **3** | 11 |
| F48 SWAPPING | Y | 1 | 75.0 | 100.0 | 62.0 | 55.0 | 100.0 | 45.0 | 100.0 | 58.0 | 52.0 | 45.0 | 55.0 | 3 | 14 | **3** | 11 |
| F49 ARBITRAGE | N | 0 | 22.0 | 10.9 | 62.0 | 49.6 | 0.0 | 45.0 | 0.0 | 58.0 | 52.0 | 45.0 | 36.0 | 0 | 6 | **0** | 14 |
| F50 ORACLES | Y | 7 | 69.6 | 58.9 | 62.0 | 55.0 | 42.9 | 45.0 | 85.7 | 58.0 | 52.0 | 45.0 | 69.3 | 3 | 8 | **3** | 11 |
| F51 CROSS-CHAIN BRIDGES | Y | 14 | 69.6 | 61.8 | 62.0 | 55.0 | 28.6 | 45.0 | 85.7 | 58.0 | 52.0 | 45.0 | 65.7 | 3 | 8 | **3** | 11 |
| F52 BLOCK07 | Y | 9 | 75.0 | 70.7 | 62.0 | 41.8 | 66.7 | 45.0 | 77.8 | 58.0 | 52.0 | 45.0 | 60.5 | 3 | 5 | **3** | 11 |
| F53 LEDGER HYDRATION | N | 0 | 22.0 | 10.9 | 62.0 | 49.6 | 0.0 | 45.0 | 0.0 | 58.0 | 52.0 | 45.0 | 55.0 | 0 | 6 | **0** | 14 |
| F54 LEDGER MERGE | N | 0 | 22.0 | 10.9 | 62.0 | 49.6 | 0.0 | 45.0 | 0.0 | 58.0 | 52.0 | 45.0 | 31.5 | 0 | 6 | **0** | 14 |
| F55 LEDGER SYNCHRONIZATION | Y | 14 | 75.0 | 68.2 | 62.0 | 24.7 | 78.6 | 45.0 | 85.7 | 58.0 | 52.0 | 45.0 | 58.5 | 3 | 2 | **2** | 12 |
| F56 RAILSYNC | Y | 4 | 75.0 | 70.0 | 62.0 | 55.0 | 100.0 | 45.0 | 75.0 | 58.0 | 52.0 | 45.0 | 55.0 | 3 | 14 | **3** | 11 |
| F57 UETR | Y | 1 | 75.0 | 58.9 | 62.0 | 49.6 | 0.0 | 45.0 | 0.0 | 58.0 | 52.0 | 45.0 | 55.0 | 1 | 6 | **1** | 13 |
| F58 UV VERIFICATION | Y | 5 | 75.0 | 92.0 | 62.0 | 55.0 | 80.0 | 45.0 | 60.0 | 58.0 | 52.0 | 45.0 | 55.0 | 3 | 14 | **3** | 11 |
| F59 BANK INTEGRATION | Y | 32 | 30.0 | 54.2 | 35.0 | 28.0 | 62.5 | 45.0 | 75.0 | 58.0 | 52.0 | 18.0 | 64.4 | 0 | 2 | **0** | 14 |
| F60 PAYMENT RAILS | Y | 21 | 30.0 | 59.0 | 62.0 | 55.0 | 61.9 | 45.0 | 81.0 | 58.0 | 52.0 | 18.0 | 59.8 | 0 | 2 | **0** | 14 |
| F61 ISO 20022 | Y | 3 | 75.0 | 100.0 | 62.0 | 55.0 | 100.0 | 45.0 | 66.7 | 58.0 | 52.0 | 45.0 | 71.7 | 3 | 14 | **3** | 11 |
| F62 SWIFT CONNECTIVITY | Y | 5 | 75.0 | 72.0 | 62.0 | 55.0 | 60.0 | 45.0 | 100.0 | 58.0 | 52.0 | 45.0 | 65.0 | 3 | 14 | **3** | 11 |
| F63 CLEARING | Y | 1 | 75.0 | 60.0 | 62.0 | 55.0 | 0.0 | 45.0 | 100.0 | 58.0 | 52.0 | 45.0 | 55.0 | 3 | 14 | **3** | 11 |
| F64 SETTLEMENT | Y | 30 | 75.0 | 43.1 | 62.0 | 21.2 | 26.8 | 18.0 | 66.7 | 58.0 | 52.0 | 14.7 | 61.6 | 2 | 2 | **2** | 12 |
| F65 RECONCILIATION | Y | 15 | 75.0 | 44.6 | 62.0 | 5.0 | 44.7 | 45.0 | 86.7 | 58.0 | 52.0 | 31.8 | 61.6 | 2 | 2 | **2** | 12 |
| F66 RESERVE MANAGEMENT | Y | 1 | 75.0 | 51.0 | 62.0 | 10.0 | 0.0 | 45.0 | 100.0 | 58.0 | 52.0 | 45.0 | 55.0 | 3 | 2 | **2** | 12 |
| F67 COLLATERAL | Y | 1 | 75.0 | 60.0 | 62.0 | 55.0 | 0.0 | 45.0 | 100.0 | 58.0 | 52.0 | 45.0 | 55.0 | 3 | 14 | **3** | 11 |
| F68 ASSET REGISTRY | N | 0 | 22.0 | 10.9 | 62.0 | 49.6 | 0.0 | 45.0 | 0.0 | 58.0 | 52.0 | 45.0 | 55.0 | 0 | 6 | **0** | 14 |
| F69 SSI / VERIFIABLE CREDENTIALS | Y | 2 | 75.0 | 60.0 | 62.0 | 55.0 | 0.0 | 45.0 | 100.0 | 58.0 | 52.0 | 45.0 | 80.0 | 3 | 14 | **3** | 11 |
| F70 SECURITY | Y | 6 | 75.0 | 64.6 | 7.0 | 55.0 | 66.7 | 39.6 | 83.3 | 58.0 | 52.0 | 45.0 | 55.0 | 2 | 2 | **2** | 12 |
| F71 IDENTITY SECURITY | Y | 3 | 75.0 | 53.3 | 62.0 | 55.0 | 33.3 | 45.0 | 100.0 | 58.0 | 52.0 | 45.0 | 55.0 | 3 | 14 | **3** | 11 |
| F72 KEY MANAGEMENT | Y | 12 | 75.0 | 62.3 | 7.0 | 55.0 | 58.3 | 45.0 | 91.7 | 58.0 | 52.0 | 45.0 | 59.1 | 2 | 2 | **2** | 12 |
| F73 HSM | N | 0 | 22.0 | 5.0 | 29.5 | 49.6 | 0.0 | 45.0 | 0.0 | 58.0 | 52.0 | 45.0 | 55.0 | 0 | 3 | **0** | 14 |
| F74 POST-QUANTUM SECURITY | Y | 10 | 75.0 | 80.0 | 62.0 | 55.0 | 50.0 | 45.0 | 80.0 | 58.0 | 52.0 | 45.0 | 60.0 | 3 | 14 | **3** | 11 |
| F75 ZERO TRUST | N | 0 | 22.0 | 5.5 | 35.0 | 49.6 | 0.0 | 45.0 | 0.0 | 58.0 | 52.0 | 45.0 | 55.0 | 0 | 3 | **0** | 14 |
| F76 OBSERVABILITY | Y | 13 | 73.5 | 77.4 | 62.0 | 55.0 | 69.2 | 39.6 | 76.9 | 58.0 | 52.0 | 45.0 | 66.5 | 3 | 12 | **3** | 11 |
| F77 SRE | Y | 5 | 75.0 | 78.5 | 62.0 | 55.0 | 38.0 | 39.6 | 80.0 | 58.0 | 52.0 | 45.0 | 55.0 | 3 | 4 | **3** | 11 |
| F78 DISASTER RECOVERY | Y | 1 | 75.0 | 57.4 | 62.0 | 55.0 | 5.0 | 45.0 | 100.0 | 58.0 | 52.0 | 45.0 | 55.0 | 3 | 4 | **3** | 11 |
| F79 AI GOVERNANCE | Y | 5 | 75.0 | 78.3 | 62.0 | 55.0 | 60.0 | 45.0 | 60.0 | 29.6 | 52.0 | 45.0 | 65.0 | 3 | 3 | **3** | 11 |
| F80 B.R.Y.A.N. | Y | 1 | 75.0 | 100.0 | 62.0 | 55.0 | 100.0 | 45.0 | 100.0 | 58.0 | 52.0 | 45.0 | 55.0 | 3 | 14 | **3** | 11 |
| F81 L.A.U.R.A. | Y | 2 | 75.0 | 80.0 | 62.0 | 55.0 | 50.0 | 45.0 | 100.0 | 58.0 | 52.0 | 45.0 | 25.5 | 3 | 14 | **3** | 11 |
| F82 L.I.F.E. | Y | 5 | 75.0 | 64.0 | 62.0 | 55.0 | 40.0 | 45.0 | 100.0 | 58.0 | 52.0 | 45.0 | 55.0 | 3 | 14 | **3** | 11 |
| F83 CIVILIZATION SERVICES | Y | 9 | 75.0 | 84.5 | 62.0 | 55.0 | 77.8 | 45.0 | 88.9 | 58.0 | 52.0 | 45.0 | 71.7 | 3 | 14 | **3** | 11 |
| F84 GOVERNMENT / SOVEREIGN SERVICES | Y | 15 | 75.0 | 66.7 | 62.0 | 55.0 | 46.7 | 45.0 | 86.7 | 58.0 | 52.0 | 45.0 | 61.6 | 3 | 14 | **3** | 11 |
| F85 INTERNATIONAL RELATIONS | Y | 3 | 75.0 | 73.3 | 62.0 | 55.0 | 33.3 | 45.0 | 100.0 | 58.0 | 52.0 | 45.0 | 55.0 | 3 | 14 | **3** | 11 |
| F86 BANKING PARTNERS | Y | 3 | 30.0 | 64.3 | 62.0 | 55.0 | 33.3 | 45.0 | 100.0 | 58.0 | 52.0 | 45.0 | 55.0 | 0 | 3 | **0** | 14 |
| F87 CENTRAL-BANK INTERFACES | Y | 6 | 75.0 | 94.6 | 62.0 | 55.0 | 100.0 | 45.0 | 83.3 | 31.0 | 52.0 | 45.0 | 55.0 | 3 | 2 | **2** | 12 |
| F88 INSTITUTIONAL PARTNERS | Y | 1 | 75.0 | 54.6 | 35.0 | 55.0 | 0.0 | 45.0 | 100.0 | 58.0 | 52.0 | 45.0 | 55.0 | 2 | 2 | **2** | 12 |
| F89 DEVELOPER PLATFORM | Y | 153 | 74.7 | 68.7 | 62.0 | 55.0 | 30.6 | 45.0 | 22.9 | 44.8 | 52.0 | 45.0 | 63.1 | 3 | 4 | **3** | 11 |
| F90 API / SDK | Y | 30 | 71.9 | 59.9 | 35.0 | 55.0 | 53.3 | 45.0 | 76.7 | 58.0 | 52.0 | 45.0 | 63.4 | 2 | 2 | **2** | 12 |
| F91 DATA PLATFORM | Y | 29 | 72.7 | 46.6 | 62.0 | 5.0 | 52.3 | 39.6 | 75.9 | 58.0 | 52.0 | 45.0 | 60.1 | 2 | 2 | **2** | 12 |
| F92 EVENT PLATFORM | Y | 6 | 75.0 | 57.2 | 62.0 | 55.0 | 33.3 | 45.0 | 66.7 | 58.0 | 52.0 | 14.7 | 55.0 | 3 | 2 | **2** | 12 |
| F93 WORKFLOW PLATFORM | Y | 7 | 75.0 | 71.6 | 62.0 | 55.0 | 57.1 | 45.0 | 71.4 | 58.0 | 52.0 | 31.8 | 69.3 | 3 | 5 | **3** | 11 |
| F94 ADMINISTRATION | Y | 55 | 74.6 | 87.0 | 35.0 | 46.0 | 85.5 | 45.0 | 87.3 | 58.0 | 52.0 | 45.0 | 59.5 | 2 | 2 | **2** | 12 |
| F95 REPORTING | Y | 6 | 75.0 | 68.6 | 62.0 | 41.8 | 66.7 | 18.0 | 66.7 | 58.0 | 52.0 | 45.0 | 55.0 | 3 | 3 | **3** | 11 |
| F96 LEGAL / CONTRACT MANAGEMENT | Y | 9 | 75.0 | 55.9 | 62.0 | 55.0 | 66.7 | 18.0 | 55.6 | 31.0 | 52.0 | 45.0 | 55.0 | 3 | 2 | **2** | 12 |
| F97 LICENSING / AUTHORITY REGISTRY | N | 0 | 22.0 | 5.5 | 62.0 | 49.6 | 0.0 | 45.0 | 0.0 | 31.0 | 52.0 | 45.0 | 55.0 | 0 | 2 | **0** | 14 |
| F98 RISK MANAGEMENT | Y | 8 | 75.0 | 57.5 | 62.0 | 55.0 | 50.0 | 45.0 | 75.0 | 58.0 | 52.0 | 45.0 | 55.0 | 3 | 14 | **3** | 11 |
| F99 AML / CFT / SANCTIONS | Y | 7 | 75.0 | 74.6 | 62.0 | 55.0 | 71.4 | 45.0 | 57.1 | 31.0 | 52.0 | 45.0 | 62.1 | 3 | 2 | **2** | 12 |
| F100 PROGRAMME GOVERNANCE | Y | 11 | 75.0 | 37.4 | 17.0 | 55.0 | 31.5 | 45.0 | 90.9 | 26.4 | 52.0 | 31.8 | 59.5 | 2 | 3 | **2** | 12 |

## Un-owned families

These 15 families have no component directory, but every one of them is referenced by
source code. They are un-owned, not absent. Ownership is what makes a capability versionable,
testable, deployable and answerable to an SLA.

| Family | Source-file mentions | Interpretation |
|---|---|---|
| F16 KOREREPOSITORY | 153 | moderate embedded capability |
| F17 KOREDEPOSITORY | 265 | moderate embedded capability |
| F22 DQS | 23 | thin — verify whether the family is genuinely in scope |
| F29 GETBACK | 36 | thin — verify whether the family is genuinely in scope |
| F30 KORE TAXI | 15 | thin — verify whether the family is genuinely in scope |
| F40 LEGACY-MONETARY TRANSITION | 133 | moderate embedded capability |
| F43 BURN / RETIREMENT | 616 | substantial capability spread across other components |
| F45 PRIVATE MARKETS | 11 | thin — verify whether the family is genuinely in scope |
| F49 ARBITRAGE | 66 | thin — verify whether the family is genuinely in scope |
| F53 LEDGER HYDRATION | 2977 | substantial capability spread across other components |
| F54 LEDGER MERGE | 383 | moderate embedded capability |
| F68 ASSET REGISTRY | 1613 | substantial capability spread across other components |
| F73 HSM | 316 | moderate embedded capability |
| F75 ZERO TRUST | 1008 | substantial capability spread across other components |
| F97 LICENSING / AUTHORITY REGISTRY | 3163 | substantial capability spread across other components |

Probe method: 21,729 tracked source files were read once and matched against each family's
keyword set (`Scripts/omega_gap_matrix/capability_probe.py`). A keyword hit is evidence of a
mention, never of a working capability.
