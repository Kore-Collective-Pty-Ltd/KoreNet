# KoreNet Segregated Treasury Clearing Core

Clearing-based, fail-closed treasury operating model that enforces the KoreNet
target account topology and settle-before-post doctrine. This pack documents the
architecture, runbooks, migration plan, controls matrix and acceptance criteria
(backlog item **#30**).

- Code: [`korenet_infrastructure/treasury_clearing/`](../../korenet_infrastructure/treasury_clearing)
- API router: [`korenet_infrastructure/api/treasury_clearing_router.py`](../../korenet_infrastructure/api/treasury_clearing_router.py) — mounted at `/api/v1/treasury-clearing` (auth-gated)
- Tests: [`tests/test_treasury_clearing.py`](../../tests/test_treasury_clearing.py) — 82 passing
- Run tests: `python -m pytest tests/test_treasury_clearing.py`

## 1. Target operating model

```
Treasury Core  →  liquidity concentration & funding engine (purity-guarded)
Clearing       →  MANDATORY control account every flow traverses (zero-daily)
Switch Inflow  →  card / EFT / wallet collection
Settlement Out →  merchant / partner / external payouts
Payroll        →  ring-fenced employee & payroll-tax flows
Corporate Ops  →  vendor / internal expense flows
```

Every flow is decomposed into **two legs through Clearing**, so the net effect on
the Clearing account per flow is **zero** — Clearing reconciles to zero daily by
construction.

## 2. Flow paths

```
INBOUND   external ─▶ Switch                (+K then -K,+Switch)     net K 0
OUTBOUND  Settlement ─▶ external            (-Settle,+K then -K)     net K 0
PAYROLL   Payroll ─▶ external               (-Payroll,+K then -K)    net K 0
PREFUND   Treasury Core ─▶ operational      (-Core,+K then -K,+Op)   net K 0
SWEEP     operational ─▶ Treasury Core      (-Op,+K then -K,+Core)   net K 0
```

Governance order per flow (fail-closed):
`policy validate → funding clear → no-bypass gate → settle (book legs) → post (assert clearing = 0)`.

## 3. Module map

| Module | Enhancement | Responsibility |
|---|---|---|
| `domains.py` | #2 | Segregated domain model + immutable account registry |
| `money.py` | — | Exact integer minor-unit money (fails on over-precision) |
| `uetr.py` | #8 | Canonical 36-alphanumeric UETR + traceability |
| `telemetry.py` | #26 | Structured event emission + error-bus sink |
| `policy.py` | #19/#23/#24 | Policy rules engine: matrix, purity, payroll ring-fence |
| `gate.py` | #25 | No-bypass transaction gate |
| `store.py` | — | Append-only clearing sub-ledger |
| `clearing.py` | #1/#10 | Clearing Control Orchestrator + intraday funding |
| `liquidity.py` | #4 | Intraday liquidity positions |
| `sweep.py` | #3 | End-of-day sweep / ZBA |
| `calendar.py` | #22 | Operating windows, cutoffs, holidays, value dates |
| `routing.py` | #17 | Rail eligibility + scored decisioning |
| `queue.py` | #9 | Settlement queue, prioritization, governed release |
| `iso20022.py` | #6 | Canonical pain.001 / pacs.008 / pain.002 / camt.053 |
| `reconciliation.py` | #13 | Five-layer reconciliation (PASS/FAIL) |
| `exceptions.py` | #14 | Exception workbench (retry / reject / resolve) |
| `forecasting.py` | #15 | Liquidity forecasting ladder |
| `stress.py` | #16 | Liquidity stress / scenario engine |
| `deadletter.py` | #27 | Dead-letter, retry, replay, resync |
| `exposure.py` | #20 | Counterparty / corridor exposure + drift |
| `fees.py` | #21 | Settlement cost & fee analytics |
| `migration.py` | #28 | Rollback / fallback migration controls |
| `beneficiary.py` | #7 | Structured beneficiary / address validation |
| `payout.py` | #11 | High-throughput batch payout pipeline |
| `multiparty.py` | #12 | Multi-party settlement workflow |
| `instant.py` | #18 | Instant-payments readiness layer |
| `adapters.py` | #5 | Bank connectivity adapter layer (+ reference adapter) |
| `service.py` | facade | `TreasuryClearingService` + `build_default_service()` singleton + `validation_kpis()` (#29) |

## 4. Doctrine invariants (enforced structurally)

- **Fail closed** — every validation failure raises a typed error with a Service-Bus category.
- **Settle before post** — ledger movements are booked at `SETTLED`; `POSTED` asserts clearing net = 0.
- **No bypass** — settlement requires a `CLEARED` clearing instruction owned by the same correlation/UETR pair.
- **Treasury purity** — operational flows may never touch Treasury Core directly (only PREFUND/SWEEP via Clearing).
- **Payroll ring-fence** — payroll flows may never reference Switch / Settlement / Corporate-Ops accounts.
- **Exact money** — integer minor units only; over-precision amounts are rejected, never rounded.

See the companion docs: [runbooks](runbooks.md) · [migration-plan](migration-plan.md) · [controls-matrix](controls-matrix.md) · [acceptance-criteria](acceptance-criteria.md).
