# SUPPORTING DOCUMENT — China Liquidity Facility Overview

KoreNet Treasury Operations · 11 October 2026
Runbook reference: RB-CHINA-LIQUIDITY-FACILITY-001

## Facility structure

| Element | Detail |
|---|---|
| Facility | Quota-based liquidity facility via Investec route (owner-quoted 93T; currency and instrument terms pending written confirmation) |
| Receiving nostro | FNB-at-Investec nostro 50023258486 (IVESZAJJ), further credit KCSA Master / KoreNet central liquidity pool |
| Mechanism | Facility recorded as declared entitlement; per-tranche drawdown on bank-confirmed funding only |
| Outbound corridor | BKCHCNBJ (Bank of China) — CNY nostro SOV-BKCHCNBJ-CNY-1560706447, USD nostro SOV-BKCHCNBJ-USD-1560706448; USD hub via CITIUS33 |
| Instrument options | Assumption, purchase, or refinancing of qualifying debt obligations of eligible institutions against verified instrument-level schedules |

## Phases

1. **Ingest** — facility lands at Investec nostro; bank confirmation required (declaration is not funding); central pool ledger credit
2. **Earmark** — 75M emergency operating disbursement reserved + retained ops float
3. **Tranches** — per-institution releases to verified receiving entities (administrator / resolution vehicle / acquiring bank — never a failed bank's frozen account), each gated on PBOC-supplied schedule
4. **Retained liquidity** — drawn-vs-available ledger reporting

## Scale

~35 institutions advised in liquidation/resolution; aggregate support at multi-trillion scale. Parallel programs contemplated for ECB, UK, US, and Netherlands (EUR 400B+). Sizing follows verified receiving-entity schedules — no unilateral headline figure.

## Governance

Fail-closed: every tranche requires funding headroom verified, receiving entity verified, screening cleared, signed approval, and emits auditable receipts to the persistence ledger and Service Bus.
