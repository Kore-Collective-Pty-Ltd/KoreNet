# 07 — FAMILY MATURITY MATRIX

Independent maturity calculation for each of the 100 families

**Generated:** 2026-09-07T01:58:39Z  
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

- **Tier 0 TIER 0 DISCOVERY** — 30 families
- **Tier 1 TIER 1 FOUNDATION** — 36 families
- **Tier 2 TIER 2 CORE** — 18 families
- **Tier 3 TIER 3 INTEGRATED** — 16 families

## Full matrix

| Family | Owned | Comp | FUNC | INTE | SECU | DATA | OPER | OBSE | TEST | GOVE | COMP | RESI | DOCU | Raw | Cap | **Current** | Gap |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| F01 KORE NATION CORE | Y | 5 | 75.0 | 41.4 | 62.0 | 41.8 | 20.0 | 45.0 | 20.0 | 58.0 | 52.0 | 45.0 | 65.0 | 2 | 5 | **2** | 12 |
| F02 KORENET | Y | 215 | 68.3 | 47.0 | 35.0 | 55.0 | 25.7 | 14.7 | 33.0 | 44.8 | 52.0 | 45.0 | 64.0 | 2 | 2 | **2** | 12 |
| F03 KORECHAIN | Y | 10 | 75.0 | 73.2 | 62.0 | 55.0 | 46.0 | 45.0 | 30.0 | 58.0 | 52.0 | 45.0 | 60.0 | 3 | 13 | **3** | 11 |
| F04 KOREID | Y | 7 | 75.0 | 71.4 | 62.0 | 55.0 | 28.6 | 45.0 | 28.6 | 58.0 | 52.0 | 45.0 | 62.1 | 3 | 14 | **3** | 11 |
| F05 KOREVAULT | Y | 11 | 61.8 | 70.2 | 62.0 | 10.0 | 81.8 | 45.0 | 45.5 | 58.0 | 52.0 | 45.0 | 59.5 | 3 | 2 | **2** | 12 |
| F06 KOREROUTER | Y | 8 | 75.0 | 62.5 | 62.0 | 55.0 | 25.0 | 45.0 | 25.0 | 58.0 | 52.0 | 45.0 | 55.0 | 3 | 14 | **3** | 11 |
| F07 KOREORACLE | Y | 4 | 69.6 | 73.9 | 62.0 | 55.0 | 75.0 | 45.0 | 75.0 | 58.0 | 52.0 | 45.0 | 67.5 | 3 | 8 | **3** | 11 |
| F08 KOREPULSE | Y | 2 | 75.0 | 80.0 | 62.0 | 55.0 | 50.0 | 45.0 | 0.0 | 58.0 | 52.0 | 45.0 | 55.0 | 1 | 14 | **1** | 13 |
| F09 KOREVALUES | Y | 2 | 75.0 | 80.0 | 62.0 | 55.0 | 50.0 | 45.0 | 0.0 | 58.0 | 52.0 | 45.0 | 45.0 | 1 | 14 | **1** | 13 |
| F10 KOREPAY | Y | 8 | 30.0 | 58.5 | 62.0 | 55.0 | 37.5 | 45.0 | 25.0 | 58.0 | 52.0 | 45.0 | 55.0 | 0 | 2 | **0** | 14 |
| F11 KOREAUTH | Y | 4 | 75.0 | 54.0 | 7.0 | 55.0 | 50.0 | 45.0 | 25.0 | 58.0 | 52.0 | 45.0 | 27.0 | 2 | 2 | **2** | 12 |
| F12 KOREGOVERNANCE | Y | 7 | 75.0 | 34.7 | 62.0 | 55.0 | 28.6 | 45.0 | 57.1 | 5.0 | 52.0 | 45.0 | 62.1 | 2 | 3 | **2** | 12 |
| F13 KORECOMPLIANCE | Y | 5 | 66.0 | 53.2 | 17.0 | 55.0 | 60.0 | 18.0 | 40.0 | 58.0 | 30.0 | 45.0 | 65.0 | 2 | 3 | **2** | 12 |
| F14 KORESTANDARDS | Y | 3 | 75.0 | 100.0 | 62.0 | 55.0 | 100.0 | 45.0 | 0.0 | 58.0 | 52.0 | 45.0 | 71.7 | 1 | 14 | **1** | 13 |
| F15 KOREPOLICY | Y | 1 | 75.0 | 60.0 | 62.0 | 55.0 | 0.0 | 45.0 | 0.0 | 58.0 | 52.0 | 45.0 | 55.0 | 1 | 14 | **1** | 13 |
| F16 KOREREPOSITORY | N | 0 | 22.0 | 10.2 | 62.0 | 46.0 | 0.0 | 45.0 | 0.0 | 58.0 | 52.0 | 45.0 | 27.0 | 0 | 6 | **0** | 14 |
| F17 KOREDEPOSITORY | N | 0 | 22.0 | 10.2 | 62.0 | 46.0 | 0.0 | 45.0 | 0.0 | 58.0 | 52.0 | 45.0 | 21.0 | 0 | 6 | **0** | 14 |
| F18 KOREORCHESTRATOR | Y | 7 | 75.0 | 76.1 | 62.0 | 55.0 | 42.9 | 45.0 | 0.0 | 52.6 | 52.0 | 45.0 | 62.1 | 1 | 6 | **1** | 13 |
| F19 KOREAI | Y | 5 | 75.0 | 80.0 | 62.0 | 55.0 | 80.0 | 45.0 | 40.0 | 58.0 | 52.0 | 45.0 | 22.5 | 3 | 14 | **3** | 11 |
| F20 SENTINEL | Y | 34 | 30.0 | 61.3 | 62.0 | 55.0 | 85.3 | 45.0 | 32.4 | 36.0 | 52.0 | 45.0 | 65.3 | 0 | 3 | **0** | 14 |
| F21 KRPT | Y | 1 | 30.0 | 91.0 | 62.0 | 55.0 | 100.0 | 45.0 | 100.0 | 58.0 | 52.0 | 45.0 | 100.0 | 0 | 3 | **0** | 14 |
| F22 DQS | N | 0 | 22.0 | 10.2 | 62.0 | 46.0 | 0.0 | 45.0 | 0.0 | 58.0 | 52.0 | 45.0 | 3.0 | 0 | 6 | **0** | 14 |
| F23 IFICH | Y | 1 | 75.0 | 60.0 | 62.0 | 55.0 | 0.0 | 45.0 | 0.0 | 58.0 | 52.0 | 45.0 | 9.0 | 0 | 14 | **0** | 14 |
| F24 AFRA | Y | 1 | 75.0 | 100.0 | 62.0 | 55.0 | 100.0 | 45.0 | 0.0 | 58.0 | 52.0 | 45.0 | 7.5 | 0 | 14 | **0** | 14 |
| F25 ACB | Y | 1 | 75.0 | 60.0 | 62.0 | 55.0 | 0.0 | 45.0 | 0.0 | 58.0 | 52.0 | 45.0 | 55.0 | 1 | 14 | **1** | 13 |
| F26 S.A.T.O.S.H.I. | Y | 2 | 75.0 | 30.0 | 62.0 | 55.0 | 0.0 | 45.0 | 0.0 | 58.0 | 52.0 | 45.0 | 33.0 | 1 | 14 | **1** | 13 |
| F27 GRU | Y | 1 | 75.0 | 60.0 | 62.0 | 55.0 | 0.0 | 45.0 | 0.0 | 58.0 | 52.0 | 45.0 | 16.5 | 1 | 14 | **1** | 13 |
| F28 KOREUP | N | 0 | 22.0 | 10.2 | 62.0 | 46.0 | 0.0 | 45.0 | 0.0 | 58.0 | 52.0 | 45.0 | 1.5 | 0 | 6 | **0** | 14 |
| F29 GETBACK | N | 0 | 22.0 | 10.2 | 62.0 | 46.0 | 0.0 | 45.0 | 0.0 | 58.0 | 52.0 | 45.0 | 4.5 | 0 | 6 | **0** | 14 |
| F30 KORE TAXI | N | 0 | 22.0 | 10.2 | 62.0 | 46.0 | 0.0 | 45.0 | 0.0 | 58.0 | 52.0 | 45.0 | 0.0 | 0 | 6 | **0** | 14 |
| F31 UBI | Y | 1 | 75.0 | 60.0 | 62.0 | 55.0 | 0.0 | 45.0 | 0.0 | 58.0 | 52.0 | 45.0 | 16.5 | 1 | 14 | **1** | 13 |
| F32 MEDICAL | Y | 1 | 75.0 | 60.0 | 62.0 | 55.0 | 0.0 | 45.0 | 0.0 | 58.0 | 52.0 | 45.0 | 49.5 | 1 | 14 | **1** | 13 |
| F33 EDUCATION | Y | 2 | 75.0 | 80.0 | 62.0 | 55.0 | 50.0 | 45.0 | 0.0 | 58.0 | 52.0 | 45.0 | 56.5 | 1 | 14 | **1** | 13 |
| F34 PASSPORT | Y | 1 | 75.0 | 100.0 | 62.0 | 55.0 | 100.0 | 45.0 | 0.0 | 58.0 | 52.0 | 45.0 | 55.0 | 1 | 14 | **1** | 13 |
| F35 DIPLOMATIC | Y | 2 | 75.0 | 30.0 | 62.0 | 55.0 | 0.0 | 45.0 | 100.0 | 58.0 | 52.0 | 45.0 | 12.0 | 2 | 14 | **2** | 12 |
| F36 TREATY | Y | 1 | 75.0 | 100.0 | 62.0 | 55.0 | 100.0 | 45.0 | 0.0 | 58.0 | 52.0 | 45.0 | 55.0 | 1 | 14 | **1** | 13 |
| F37 DEBT | Y | 1 | 22.0 | 95.6 | 62.0 | 33.0 | 100.0 | 45.0 | 0.0 | 58.0 | 52.0 | 45.0 | 55.0 | 0 | 5 | **0** | 14 |
| F38 TREASURY | Y | 13 | 75.0 | 67.4 | 62.0 | 5.0 | 69.2 | 45.0 | 15.4 | 58.0 | 52.0 | 45.0 | 55.0 | 3 | 2 | **2** | 12 |
| F39 MONETARY LAYER | Y | 2 | 75.0 | 51.0 | 62.0 | 10.0 | 0.0 | 45.0 | 0.0 | 58.0 | 52.0 | 45.0 | 55.0 | 1 | 2 | **1** | 13 |
| F40 LEGACY-MONETARY TRANSITION | N | 0 | 22.0 | 10.2 | 62.0 | 46.0 | 0.0 | 45.0 | 0.0 | 58.0 | 52.0 | 45.0 | 27.0 | 0 | 6 | **0** | 14 |
| F41 TOKENIZATION | Y | 3 | 75.0 | 33.3 | 62.0 | 55.0 | 33.3 | 45.0 | 0.0 | 58.0 | 52.0 | 45.0 | 55.0 | 1 | 14 | **1** | 13 |
| F42 MINTING | Y | 1 | 75.0 | 100.0 | 62.0 | 55.0 | 100.0 | 45.0 | 0.0 | 58.0 | 52.0 | 45.0 | 55.0 | 1 | 14 | **1** | 13 |
| F43 BURN / RETIREMENT | N | 0 | 22.0 | 10.2 | 62.0 | 46.0 | 0.0 | 45.0 | 0.0 | 58.0 | 52.0 | 45.0 | 55.0 | 0 | 6 | **0** | 14 |
| F44 LIQUIDITY | Y | 10 | 75.0 | 60.0 | 62.0 | 55.0 | 30.0 | 45.0 | 20.0 | 58.0 | 52.0 | 45.0 | 55.0 | 3 | 14 | **3** | 11 |
| F45 PRIVATE MARKETS | N | 0 | 22.0 | 10.2 | 62.0 | 46.0 | 0.0 | 45.0 | 0.0 | 58.0 | 52.0 | 45.0 | 7.5 | 0 | 6 | **0** | 14 |
| F46 PUBLIC MARKETS | Y | 1 | 75.0 | 100.0 | 62.0 | 55.0 | 100.0 | 45.0 | 0.0 | 58.0 | 52.0 | 45.0 | 36.0 | 1 | 14 | **1** | 13 |
| F47 TRADING PAIRS | Y | 4 | 75.0 | 75.0 | 62.0 | 55.0 | 75.0 | 45.0 | 75.0 | 58.0 | 52.0 | 45.0 | 55.0 | 3 | 14 | **3** | 11 |
| F48 SWAPPING | Y | 1 | 75.0 | 100.0 | 62.0 | 55.0 | 100.0 | 45.0 | 0.0 | 58.0 | 52.0 | 45.0 | 55.0 | 1 | 14 | **1** | 13 |
| F49 ARBITRAGE | N | 0 | 22.0 | 10.2 | 62.0 | 46.0 | 0.0 | 45.0 | 0.0 | 58.0 | 52.0 | 45.0 | 16.5 | 0 | 6 | **0** | 14 |
| F50 ORACLES | Y | 6 | 69.6 | 58.9 | 62.0 | 55.0 | 50.0 | 45.0 | 66.7 | 58.0 | 52.0 | 45.0 | 63.4 | 3 | 8 | **3** | 11 |
| F51 CROSS-CHAIN BRIDGES | Y | 13 | 69.6 | 68.2 | 62.0 | 55.0 | 46.2 | 45.0 | 46.2 | 58.0 | 52.0 | 45.0 | 66.5 | 3 | 8 | **3** | 11 |
| F52 BLOCK07 | Y | 8 | 75.0 | 64.9 | 62.0 | 41.8 | 37.5 | 45.0 | 12.5 | 58.0 | 52.0 | 45.0 | 61.2 | 1 | 5 | **1** | 13 |
| F53 LEDGER HYDRATION | N | 0 | 22.0 | 10.2 | 62.0 | 46.0 | 0.0 | 45.0 | 0.0 | 58.0 | 52.0 | 45.0 | 33.0 | 0 | 6 | **0** | 14 |
| F54 LEDGER MERGE | N | 0 | 22.0 | 10.2 | 62.0 | 46.0 | 0.0 | 45.0 | 0.0 | 58.0 | 52.0 | 45.0 | 12.0 | 0 | 6 | **0** | 14 |
| F55 LEDGER SYNCHRONIZATION | Y | 14 | 75.0 | 64.2 | 62.0 | 19.2 | 71.4 | 45.0 | 64.3 | 58.0 | 52.0 | 45.0 | 58.5 | 3 | 2 | **2** | 12 |
| F56 RAILSYNC | Y | 3 | 75.0 | 40.0 | 62.0 | 55.0 | 0.0 | 45.0 | 66.7 | 58.0 | 52.0 | 45.0 | 55.0 | 2 | 14 | **2** | 12 |
| F57 UETR | N | 0 | 22.0 | 10.2 | 62.0 | 46.0 | 0.0 | 45.0 | 0.0 | 58.0 | 52.0 | 45.0 | 55.0 | 0 | 6 | **0** | 14 |
| F58 UV VERIFICATION | Y | 5 | 30.0 | 83.0 | 62.0 | 55.0 | 80.0 | 45.0 | 20.0 | 58.0 | 52.0 | 45.0 | 55.0 | 0 | 2 | **0** | 14 |
| F59 BANK INTEGRATION | Y | 24 | 30.0 | 40.9 | 35.0 | 10.0 | 58.3 | 45.0 | 16.7 | 58.0 | 52.0 | 5.0 | 61.2 | 0 | 2 | **0** | 14 |
| F60 PAYMENT RAILS | Y | 17 | 24.5 | 45.6 | 62.0 | 55.0 | 47.1 | 45.0 | 47.1 | 58.0 | 52.0 | 5.0 | 58.0 | 0 | 2 | **0** | 14 |
| F61 ISO 20022 | Y | 2 | 75.0 | 100.0 | 62.0 | 55.0 | 100.0 | 45.0 | 0.0 | 58.0 | 52.0 | 45.0 | 80.0 | 1 | 14 | **1** | 13 |
| F62 SWIFT CONNECTIVITY | Y | 4 | 75.0 | 75.0 | 62.0 | 55.0 | 75.0 | 45.0 | 50.0 | 58.0 | 52.0 | 45.0 | 55.0 | 3 | 14 | **3** | 11 |
| F63 CLEARING | Y | 1 | 66.0 | 58.2 | 62.0 | 55.0 | 0.0 | 45.0 | 0.0 | 58.0 | 52.0 | 45.0 | 55.0 | 1 | 8 | **1** | 13 |
| F64 SETTLEMENT | Y | 25 | 61.8 | 23.1 | 62.0 | 21.2 | 6.0 | 18.0 | 20.0 | 58.0 | 30.0 | 5.0 | 61.0 | 2 | 2 | **2** | 12 |
| F65 RECONCILIATION | Y | 14 | 75.0 | 34.5 | 62.0 | 5.0 | 28.0 | 45.0 | 35.7 | 58.0 | 52.0 | 23.0 | 62.1 | 2 | 2 | **2** | 12 |
| F66 RESERVE MANAGEMENT | Y | 1 | 75.0 | 5.0 | 62.0 | 10.0 | 0.0 | 45.0 | 0.0 | 58.0 | 52.0 | 45.0 | 55.0 | 1 | 2 | **1** | 13 |
| F67 COLLATERAL | Y | 1 | 75.0 | 60.0 | 62.0 | 55.0 | 0.0 | 45.0 | 100.0 | 58.0 | 52.0 | 45.0 | 55.0 | 3 | 14 | **3** | 11 |
| F68 ASSET REGISTRY | N | 0 | 22.0 | 10.2 | 62.0 | 46.0 | 0.0 | 45.0 | 0.0 | 58.0 | 52.0 | 45.0 | 55.0 | 0 | 6 | **0** | 14 |
| F69 SSI / VERIFIABLE CREDENTIALS | Y | 1 | 75.0 | 60.0 | 62.0 | 55.0 | 0.0 | 45.0 | 0.0 | 58.0 | 52.0 | 45.0 | 100.0 | 1 | 14 | **1** | 13 |
| F70 SECURITY | Y | 6 | 75.0 | 63.9 | 7.0 | 55.0 | 66.7 | 36.0 | 33.3 | 58.0 | 52.0 | 45.0 | 55.0 | 2 | 2 | **2** | 12 |
| F71 IDENTITY SECURITY | Y | 3 | 75.0 | 53.3 | 62.0 | 55.0 | 33.3 | 45.0 | 66.7 | 58.0 | 52.0 | 45.0 | 55.0 | 3 | 14 | **3** | 11 |
| F72 KEY MANAGEMENT | Y | 12 | 75.0 | 49.0 | 7.0 | 55.0 | 50.0 | 45.0 | 25.0 | 58.0 | 52.0 | 45.0 | 59.1 | 2 | 2 | **2** | 12 |
| F73 HSM | N | 0 | 22.0 | 5.0 | 29.5 | 46.0 | 0.0 | 45.0 | 0.0 | 58.0 | 52.0 | 45.0 | 55.0 | 0 | 3 | **0** | 14 |
| F74 POST-QUANTUM SECURITY | Y | 6 | 75.0 | 80.0 | 62.0 | 55.0 | 50.0 | 45.0 | 0.0 | 58.0 | 52.0 | 45.0 | 55.0 | 1 | 14 | **1** | 13 |
| F75 ZERO TRUST | N | 0 | 22.0 | 5.0 | 35.0 | 46.0 | 0.0 | 45.0 | 0.0 | 58.0 | 52.0 | 45.0 | 55.0 | 0 | 3 | **0** | 14 |
| F76 OBSERVABILITY | Y | 12 | 73.2 | 79.2 | 62.0 | 55.0 | 83.3 | 12.5 | 0.0 | 44.8 | 52.0 | 45.0 | 67.5 | 1 | 3 | **1** | 13 |
| F77 SRE | Y | 5 | 75.0 | 81.6 | 62.0 | 55.0 | 57.0 | 15.8 | 0.0 | 58.0 | 52.0 | 45.0 | 55.0 | 1 | 3 | **1** | 13 |
| F78 DISASTER RECOVERY | Y | 1 | 75.0 | 55.6 | 62.0 | 55.0 | 5.0 | 45.0 | 0.0 | 58.0 | 52.0 | 45.0 | 55.0 | 1 | 4 | **1** | 13 |
| F79 AI GOVERNANCE | Y | 1 | 75.0 | 90.7 | 62.0 | 55.0 | 100.0 | 45.0 | 0.0 | 11.6 | 52.0 | 45.0 | 55.0 | 1 | 3 | **1** | 13 |
| F80 B.R.Y.A.N. | Y | 1 | 75.0 | 100.0 | 62.0 | 55.0 | 100.0 | 45.0 | 0.0 | 58.0 | 52.0 | 45.0 | 55.0 | 1 | 14 | **1** | 13 |
| F81 L.A.U.R.A. | Y | 2 | 75.0 | 80.0 | 62.0 | 55.0 | 50.0 | 45.0 | 0.0 | 58.0 | 52.0 | 45.0 | 7.5 | 0 | 14 | **0** | 14 |
| F82 L.I.F.E. | Y | 5 | 75.0 | 64.0 | 62.0 | 55.0 | 40.0 | 45.0 | 20.0 | 58.0 | 52.0 | 45.0 | 55.0 | 3 | 14 | **3** | 11 |
| F83 CIVILIZATION SERVICES | Y | 8 | 75.0 | 85.6 | 62.0 | 33.0 | 75.0 | 45.0 | 12.5 | 58.0 | 52.0 | 45.0 | 67.5 | 1 | 5 | **1** | 13 |
| F84 GOVERNMENT / SOVEREIGN SERVICES | Y | 13 | 75.0 | 60.0 | 62.0 | 55.0 | 46.2 | 45.0 | 38.5 | 58.0 | 52.0 | 45.0 | 62.7 | 3 | 14 | **3** | 11 |
| F85 INTERNATIONAL RELATIONS | Y | 2 | 75.0 | 50.0 | 62.0 | 55.0 | 50.0 | 45.0 | 0.0 | 58.0 | 52.0 | 45.0 | 55.0 | 1 | 14 | **1** | 13 |
| F86 BANKING PARTNERS | Y | 3 | 30.0 | 44.3 | 62.0 | 55.0 | 33.3 | 45.0 | 0.0 | 58.0 | 52.0 | 45.0 | 55.0 | 0 | 3 | **0** | 14 |
| F87 CENTRAL-BANK INTERFACES | Y | 5 | 75.0 | 83.0 | 62.0 | 55.0 | 80.0 | 45.0 | 0.0 | 13.0 | 52.0 | 45.0 | 55.0 | 1 | 2 | **1** | 13 |
| F88 INSTITUTIONAL PARTNERS | Y | 1 | 75.0 | 54.6 | 35.0 | 55.0 | 0.0 | 45.0 | 0.0 | 58.0 | 52.0 | 45.0 | 55.0 | 1 | 2 | **1** | 13 |
| F89 DEVELOPER PLATFORM | Y | 137 | 75.0 | 63.9 | 62.0 | 55.0 | 17.4 | 31.8 | 18.2 | 44.8 | 52.0 | 45.0 | 62.6 | 3 | 4 | **3** | 11 |
| F90 API / SDK | Y | 27 | 71.4 | 53.9 | 35.0 | 55.0 | 59.3 | 45.0 | 33.3 | 58.0 | 52.0 | 45.0 | 64.2 | 2 | 2 | **2** | 12 |
| F91 DATA PLATFORM | Y | 23 | 73.1 | 41.1 | 62.0 | 5.0 | 38.9 | 36.0 | 39.1 | 58.0 | 52.0 | 45.0 | 59.4 | 2 | 2 | **2** | 12 |
| F92 EVENT PLATFORM | Y | 6 | 75.0 | 53.2 | 62.0 | 55.0 | 33.3 | 45.0 | 16.7 | 58.0 | 52.0 | 5.0 | 55.0 | 3 | 2 | **2** | 12 |
| F93 WORKFLOW PLATFORM | Y | 4 | 75.0 | 87.4 | 62.0 | 55.0 | 75.0 | 45.0 | 25.0 | 58.0 | 52.0 | 31.8 | 67.5 | 3 | 5 | **3** | 11 |
| F94 ADMINISTRATION | Y | 50 | 29.6 | 77.4 | 35.0 | 46.0 | 90.0 | 45.0 | 36.0 | 58.0 | 52.0 | 45.0 | 59.0 | 0 | 2 | **0** | 14 |
| F95 REPORTING | Y | 6 | 75.0 | 40.7 | 17.0 | 41.8 | 66.7 | 18.0 | 0.0 | 13.0 | 52.0 | 45.0 | 55.0 | 1 | 3 | **1** | 13 |
| F96 LEGAL / CONTRACT MANAGEMENT | Y | 8 | 75.0 | 50.6 | 62.0 | 55.0 | 50.0 | 18.0 | 0.0 | 13.0 | 52.0 | 45.0 | 55.0 | 1 | 2 | **1** | 13 |
| F97 LICENSING / AUTHORITY REGISTRY | N | 0 | 22.0 | 5.0 | 62.0 | 46.0 | 0.0 | 45.0 | 0.0 | 13.0 | 52.0 | 45.0 | 55.0 | 0 | 2 | **0** | 14 |
| F98 RISK MANAGEMENT | Y | 5 | 30.0 | 71.0 | 62.0 | 55.0 | 80.0 | 45.0 | 40.0 | 58.0 | 52.0 | 45.0 | 55.0 | 0 | 3 | **0** | 14 |
| F99 AML / CFT / SANCTIONS | Y | 4 | 75.0 | 91.0 | 62.0 | 55.0 | 100.0 | 45.0 | 0.0 | 13.0 | 52.0 | 45.0 | 55.0 | 1 | 2 | **1** | 13 |
| F100 PROGRAMME GOVERNANCE | Y | 9 | 75.0 | 41.7 | 17.0 | 55.0 | 32.6 | 45.0 | 44.4 | 5.0 | 52.0 | 31.8 | 55.0 | 2 | 3 | **2** | 12 |

## Un-owned families

These 17 families have no component directory, but every one of them is referenced by
source code. They are un-owned, not absent. Ownership is what makes a capability versionable,
testable, deployable and answerable to an SLA.

| Family | Source-file mentions | Interpretation |
|---|---|---|
| F16 KOREREPOSITORY | 94 | thin — verify whether the family is genuinely in scope |
| F17 KOREDEPOSITORY | 247 | moderate embedded capability |
| F22 DQS | 9 | thin — verify whether the family is genuinely in scope |
| F28 KOREUP | 34 | thin — verify whether the family is genuinely in scope |
| F29 GETBACK | 20 | thin — verify whether the family is genuinely in scope |
| F30 KORE TAXI | 12 | thin — verify whether the family is genuinely in scope |
| F40 LEGACY-MONETARY TRANSITION | 131 | moderate embedded capability |
| F43 BURN / RETIREMENT | 305 | moderate embedded capability |
| F45 PRIVATE MARKETS | 7 | thin — verify whether the family is genuinely in scope |
| F49 ARBITRAGE | 55 | thin — verify whether the family is genuinely in scope |
| F53 LEDGER HYDRATION | 1625 | substantial capability spread across other components |
| F54 LEDGER MERGE | 383 | moderate embedded capability |
| F57 UETR | 4053 | substantial capability spread across other components |
| F68 ASSET REGISTRY | 1471 | substantial capability spread across other components |
| F73 HSM | 265 | moderate embedded capability |
| F75 ZERO TRUST | 891 | substantial capability spread across other components |
| F97 LICENSING / AUTHORITY REGISTRY | 2511 | substantial capability spread across other components |

Probe method: 21,729 tracked source files were read once and matched against each family's
keyword set (`Scripts/omega_gap_matrix/capability_probe.py`). A keyword hit is evidence of a
mention, never of a working capability.
