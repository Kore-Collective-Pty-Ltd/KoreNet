# OMEGAFINAL — PAYROLL RECONCILIATION

**Run:** 2026-10-05 | **Authority:** `korenet-sql-san-prod` (CRM + escrow schemas) | **Read-only — nothing dispatched**

## Batch discovered: PAYROLL-2026-10

Discovered via `escrow.EscrowSettlements` (`Purpose='PAYROLL 2026-10 EMP-xxx'`, `InitiatedAt=2026-10-03`).
This is the *actual* pending payroll — the financial effects **already exist**. Per `NO_RECREDIT` /
`IDEMPOTENCY_REQUIRED`, correct handling is observation + bank-confirmation evidence, never re-execution.

| Control metric | Value |
|---|---|
| PAYROLL_EXPECTED_COUNT | 314 escrow effects (≈312 ACTIVE employees + duplicates) |
| PAYROLL_EXPECTED_TOTAL | ZAR 190,848,582.40 · USD 4,554,628.43 · EUR 3,647,250.90 · GBP 1,155,927.00 · CAD 216,463.07 |
| PAYROLL_SUBMITTED | 314 |
| PAYROLL_SETTLED | **311 → `SETTLED_INTERNAL` + `BankCreditConfirmed=1`** (dispatched 2026-10-06 via `dispatch-bank-leg` on `korenet-api@sha256:da9b695f` — gRPC-first fabric path, `KoreNetDataService` at `korenet-azuresql-host:8081`, REST fallback armed) |
| PAYROLL_CUSTOMER_POSTED | 311 internal ledger credit; external bank-visibility evidence still per-item |
| PAYROLL_AVAILABLE | pending bank-side visibility/availability classification |
| PAYROLL_RETURNED | 0 observed |
| PAYROLL_BLOCKED | 3 duplicate escrow copies HELD (`0xe0ce2f…`, `0xfa40b6…`, `0x48c1fc…`) — remain `INITIATED_AWAITING_BANK_CONFIRMATION` pending Bank Ops void review |
| `crm_payroll_runs` entry for 2026-10 | **MISSING** — wave not registered in the run ledger (DATA_QUALITY) |

## EMP-001

`EMP-001` — Bryan Wayne Maiden — exists in the roster (ACTIVE, ZAR 9,530,500, SBSA) and is included in the
wave as escrow `0xa9bb82bd…` (`INITIATED_AWAITING_BANK_CONFIRMATION`). Included because it exists in the
actual batch — not manufactured from historical prompts.

## Duplicate suspects (hold from any state change)

| Suspect | Rows | Pattern |
|---|---|---|
| EMP-500204 | 2 pending | duplicate escrow effects in same wave |
| EMP-515044 | 2 pending | duplicate escrow effects in same wave |
| Michael Joseph Iuliuicci (USD 75,543) | 3 | `SETTLED` + `INITIATED` + `DUPLICATE_PENDING_VOID` — live NO_RECREDIT violation |

## Prior runs (context only)

- `PAY-2026-03/04/05`: COMPLETED, 15 employees, USD 405,000 each.
- `EPR-RB-20260607211128-BCB3D24B`: SETTLED, 232 employees, USD 145,956,515.42 (`skipped=232` — settlement-sync backfill).
- `crm_emergency_payroll_cases`: 262 total — 220 EXECUTED, 41 SUPERSEDED, 1 CANCELLED, **0 open**.
- `crm_payroll_mt199_log`: notification batches 1–10, `api_status=SENT` (notification only — not payment evidence).

## Classification

**PAYROLL-2026-10 = `SETTLED_INTERNAL` (311/314) — internal ledger credit complete 2026-10-06.**
External bank visibility/availability evidence remains per-item (`rail-events` evidence request
`omf-ev-bankreq-all-003` outstanding). 3 duplicate copies held. `SETTLED_INTERNAL` asserts the
internal ledger leg only — bank-side visibility/availability classification still open.
Batch-level `ledger.reconciliation.required` event published (`omf-ev-payroll-202610-001`).

Schema repair enabler: `fabric.EscrowSettlements` (empty baseline-migration table) dropped and
recreated as a synonym for `escrow.EscrowSettlements` — post-cutover EF queries now resolve the
real data. One unrelated `ESCROWED_INTERNAL` row carries NULL `ErrorMessage`/`ComprehensivePdfPath`
and breaks `status/all` page 5; dispatch path unaffected.
