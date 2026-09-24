# Sovereign Liquidity — Delegated Authority Alignment

**Policy reference:** [Delegated-Authority-Policy-Production.md](../Delegated-Authority-Policy-Production.md) (`DA-HVP-001-PROD`)  
**Scope:** Threshold bands for exchange withdrawals, pool seeding, bridge escrow allocation, and dashboard alerts  
**Currency basis:** ZAR amount bands from DA-HVP; USD equivalents are indicative for crypto-native reporting  

---

## Role mapping

| Sovereign liquidity role | DA-HVP analogue | Authority |
| --- | --- | --- |
| **Operator** | MAKER + technical CHECKER | Readiness, deployment integrity, evidence completeness |
| **Treasurer** | RELEASER-1 (Treasury Operations Manager) | Allocation, seeding, standard withdrawals within B1–B2 |
| **Commander** | RELEASER-2 + strategic escalation | Corridors, go-live, B3+ material movements |

Multisig 2-of-3 maps to **minimum two distinct roles**; amounts in B3+ bands require **Commander + Treasurer** plus compliance per DA-HVP hold table.

---

## Amount bands (ZAR) — operational thresholds

Aligned to DA-HVP bands B1–B4. Use ZAR equivalent of USD crypto exposure at approval time (KoreOracle / treasury FX policy).

| Band ID | ZAR range | Min. approvers | Sovereign liquidity sign-off | Compliance |
| --- | --- | --- | --- | --- |
| **SL-B1** | R 0 – R 1,000,000 | 2 | Operator + Treasurer | Not required |
| **SL-B2** | R 1,000,001 – R 10,000,000 | 3 | Operator + Treasurer + Commander | Not required |
| **SL-B3** | R 10,000,001 – R 25,000,000 | 3 | Commander + Treasurer (+ Operator attestation) | Conditional per DA H2–H7 |
| **SL-B3-X** | R 25,000,001 – R 50,000,000 | 4 | Commander + Treasurer + Compliance | Always required |
| **SL-B4** | Above R 50,000,000 | 5 | Commander + Treasurer + Compliance + CFO co-sign | Always required |

---

## Parameter table (used in pack documents)

| Parameter | Value | DA band | Document |
| --- | --- | --- | --- |
| `WITHDRAWAL_TIER_1_ZAR` | 1,000,000 | SL-B1 ceiling | EXCHANGE_INTEGRATION_PLAN §7.2 |
| `WITHDRAWAL_TIER_2_ZAR` | 10,000,000 | SL-B2 ceiling | EXCHANGE_INTEGRATION_PLAN §7.2 |
| `WITHDRAWAL_TIER_3_ZAR` | 25,000,000 | SL-B3 ceiling | Escalation to Compliance |
| `WITHDRAWAL_TIER_4_ZAR` | 50,000,000 | SL-B3-X ceiling | CFO co-sign threshold |
| `POOL_SEED_STANDARD_ZAR` | ? 10,000,000 | SL-B2 | Phase C single action |
| `POOL_SEED_ELEVATED_ZAR` | 10,000,001 – 50,000,000 | SL-B3 / SL-B3-X | Phase C + compliance |
| `BRIDGE_ESCROW_ALLOC_ZAR` | Per corridor register | SL-B2+ | Phase D |
| `SLIPPAGE_WARN_BPS` | 50 | — | TREASURY_DASHBOARD_SPEC §4.4 |
| `SLIPPAGE_CRIT_BPS` | 100 | — | TREASURY_DASHBOARD_SPEC §4.4 |
| `MAX_CEX_SLIPPAGE_BPS` | 75 | — | EXCHANGE_INTEGRATION_PLAN §7.5 |
| `MAX_CEX_SPREAD_BPS` | 40 | — | EXCHANGE_INTEGRATION_PLAN §7.5 |
| `KRAKEN_MAX_ALLOCATION_PCT` | 40 | — | Single-venue cap |
| `BYBIT_MAX_ALLOCATION_PCT` | 35 | — | Single-venue cap |
| `CEX_TOTAL_MAX_PCT` | 60 | — | Total mirrored CEX |
| `CEX_SINGLE_VENUE_MAX_PCT` | 40 | — | Hard single-venue limit |
| `INTERNAL_POOL_MIN_PCT` | 40 | — | Minimum on-chain floor |
| `BTC_WITHDRAW_CONFIRMATIONS` | 6 | — | Exchange plan §7.3 |
| `BTC_BRIDGE_LOCK_CONFIRMATIONS` | 6 | — | Bridge Phase D |
| `BTC_MINT_CONFIRMATIONS` | 6 | — | KBTC governance |

---

## Hold conditions (cross-reference DA-HVP)

Apply DA-HVP mandatory holds (H1–H7) to:

- Exchange withdrawals to new or changed destinations
- Bridge releases above SL-B1
- KBTC mint when beneficiary or exit path changed within 30 days

---

## Document control

| Version | Date | Change |
| --- | --- | --- |
| 1.0.0 | 2026-06-13 | Initial alignment to DA-HVP-001-PROD |
