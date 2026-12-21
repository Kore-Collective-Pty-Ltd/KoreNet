# Acceptance Criteria — Top-30 Enhancements

Measurable acceptance criteria for every backlog item. Status legend:
**DONE** = implemented + tested here · **DONE (iface)** = interface + reference
implementation delivered; live wiring needs external credentials.

| # | Enhancement | Acceptance criterion | Status |
|---|---|---|---|
| 1 | Clearing Control Orchestrator | Every flow decomposes into legs through Clearing; Clearing net per flow = 0; lifecycle RECEIVED→…→POSTED enforced | DONE |
| 2 | Segregated Payment Domain Model | Six domains registered; account→domain immutable; single Clearing + single sweep-target per currency | DONE |
| 3 | End-of-Day Sweep / ZBA | After sweep, all non-core operational accounts = 0; Treasury Core concentrates the total; Clearing zeroed | DONE |
| 4 | Intraday Liquidity Position | Positions by account/domain/currency reconcile to the ledger in real time | DONE |
| 5 | Real-Time Bank Connectivity | `BankConnectivityAdapter` interface (balance/init/statement) + registry + reference adapter; strict mode refuses non-prod | DONE (iface) |
| 6 | ISO 20022 Canonicalization | pain.001/pacs.008/pain.002/camt.053 emitted; camt.053 round-trips to canonical entries | DONE |
| 7 | Beneficiary / Address Validation | IBAN mod-97, BIC ISO 9362, structured/hybrid address readiness; hard failures block, warnings advise | DONE |
| 8 | UETR Normalization | Canonical UETR is exactly 36 alphanumerics, no hyphens; UUID-hyphen form rejected; traces recorded | DONE |
| 9 | Settlement Queue / Release | Priority release (urgency→amount→FIFO); closed rail → HELD; release only via no-bypass settle | DONE |
| 10 | Intraday Funding / Prefunding | Under-funded internal debit → HELD; prefund only Treasury Core → operational via Clearing | DONE |
| 11 | High-Throughput Payout | Batched, bounded-concurrency, idempotent (dedupe by reference); per-item failure isolation; audit preserved | DONE |
| 12 | Multi-Party Settlement | State machine DRAFT→…→COMPLETED/FAILED; allocations sum exactly to total; partial failure → FAILED | DONE |
| 13 | Five-Layer Reconciliation | Bank/Settlement/Ledger/Vault/Infra layers each PASS/FAIL; any break → overall FAIL | DONE |
| 14 | Exception Workbench | Aggregates HELD/REJECTED/FAILED; retry re-drives governed path; resolve annotates + closes | DONE |
| 15 | Liquidity Forecasting | Per-day projected ladder per currency; confidence-weighted; min-projected + shortfall days | DONE |
| 16 | Liquidity Stress / Scenario | 5 scenarios re-forecast on a copy; base-vs-stressed min + breach detection; no live-schedule mutation | DONE |
| 17 | Rail Decisioning | Filters by eligibility + real-time availability; scored ranking; no eligible rail → fail closed | DONE |
| 18 | Instant Payments Readiness | 5 checks (rail available/beneficiary/rail open/funding/approved); ready only if all pass | DONE |
| 19 | Treasury Policy Rules Engine | Matrix + purity + ring-fence + concentration ceilings encoded as data; each independently testable | DONE |
| 20 | Counterparty / Corridor Exposure | Gross/net by counterparty + corridor; limit breaches; drift vs baseline | DONE |
| 21 | Settlement Cost / Fee Analytics | Per-instruction cost (rail/bank/FX/liquidity/exception); aggregated by rail/flow/corridor | DONE |
| 22 | Cutoff / Calendar Service | Business-day + holiday + cutoff + value-date per rail; instant rails 24/7; deterministic | DONE |
| 23 | Treasury Purity Control | Operational flow touching Treasury Core directly is rejected; only PREFUND/SWEEP permitted | DONE |
| 24 | Payroll Ring-Fence | Payroll flow may not touch Switch/Settlement/Ops; violation rejected | DONE |
| 25 | No-Bypass Transaction Gate | Settle requires CLEARED instruction owned by same correlation/UETR; else NO_BYPASS_VIOLATION | DONE |
| 26 | Event-Driven Telemetry | Structured events for inbound/clearing/settlement/payroll/sweep/recon/errors; error events route by category | DONE |
| 27 | Dead-Letter / Retry / Replay | Capture → retry (exp backoff) → DEAD after max attempts; replay pending; resync plan | DONE |
| 28 | Rollback / Fallback Migration | Per-domain SEGMENTED/LEGACY; route decision; rollback triggers from KPIs/recon; reversible + audited | DONE |
| 29 | Validation Dashboard / KPIs | `validation_kpis()` exposes clearing-zero, orphans, ZBA residual, concentration, queue depth, recon verdict | DONE |
| 30 | Docs / Runbooks / Readiness Pack | Architecture doc + runbooks + migration plan + controls matrix + acceptance criteria delivered | DONE |

## Test evidence

- Command: `python -m pytest tests/test_treasury_clearing.py`
- Result: **82 passed**
- API surface: **49 routes** under `/api/v1/treasury-clearing`

## Residual for production go-live

- **#5 live adapter** — implement a concrete `BankConnectivityAdapter` per bank
  against live APIs, authenticating via Workload Identity / Key Vault; register it
  in strict mode (`BankAdapterRegistry(strict_production=True)`).
- **Durable store** — back `LedgerStore` with the PostgreSQL persistence layer for
  multi-replica production (the in-process store is correct for decisioning + tests).
- **Bus wiring** — set the Service Bus connection so `TelemetryEmitter` forwards
  error-category events to the mapped topics.
