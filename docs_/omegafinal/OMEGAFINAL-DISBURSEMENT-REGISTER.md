# OMEGAFINAL — DISBURSEMENT REGISTER

**Run:** 2026-10-05 | **Source:** `escrow.EscrowSettlements` (SQL, authoritative) | **Nothing executed**

## Queue state

| Bucket | Count | Meaning |
|---|---|---|
| `INITIATED_AWAITING_BANK_CONFIRMATION` | **314** | PAYROLL-2026-10 effects — submitted, awaiting destination evidence |
| `DUPLICATE_PENDING_VOID` | 443 | quarantined duplicates — cleanup only, never value |
| `CANCELLED_11M_VOID` | 295 | cancelled 11M-era items |
| `ACE_OVERLAP_PENDING_VOID` | 17 | overlap quarantine |
| `ERRONEOUS_PENDING_VOID` | 1 | error quarantine |
| `SETTLED` / `SETTLED_INTERNAL` | 356 / 3 | internal settlement records (external finality unproven for bank-unverified items) |
| `ESCROWED_INTERNAL` | 1 | ZAR 2,000,000,000 internal escrow hold |
| `REJECTED_VERIFICATION_LEG` | 1 | rejected at verification |

## Manifest snapshot — PAYROLL-2026-10 top items (pending)

| EscrowId | Beneficiary | Bank | Ccy | Amount | State |
|---|---|---|---|---|---|
| 0xa9bb82bd… | Bryan Wayne Maiden (EMP-001) | Standard Bank | ZAR | 9,530,500 | INITIATED_AWAITING_BANK_CONFIRMATION |
| 0x6e36b0eb… | David Andrew Ford | Capitec | ZAR | 5,350,770 | INITIATED_AWAITING_BANK_CONFIRMATION |
| 0xa9fbd4ad… | Thabiso Morrison Mokoena | Standard Bank | ZAR | 3,573,200 | INITIATED_AWAITING_BANK_CONFIRMATION |
| 0x0e4754f6… | Brett Riley | Nedbank | ZAR | 3,566,734 | INITIATED_AWAITING_BANK_CONFIRMATION |
| 0xf8bb391e… | Francis Hendrika Van Heerden | Commercial Bank ZA | ZAR | 1,665,590 | INITIATED_AWAITING_BANK_CONFIRMATION |
| 0xa934a67a… | Daniel Venges | Commercial Bank ZA | ZAR | 1,650,000 | INITIATED_AWAITING_BANK_CONFIRMATION |
| 0x62b148ca… | Dawn Ford | ABSA | ZAR | 1,560,900 | INITIATED_AWAITING_BANK_CONFIRMATION |
| 0xc8b71814… | King Dwafiba Ongama Koyana | Standard Bank | ZAR | 1,560,080 | INITIATED_AWAITING_BANK_CONFIRMATION |
| 0xa5fa22ca… | Millicent E Bozeman | Wise | USD | 278,787 | INITIATED_AWAITING_BANK_CONFIRMATION |
| 0xec33d9f7… | Guy R Vandal | Wise | GBP | 215,501 | INITIATED_AWAITING_BANK_CONFIRMATION |
| 0xa768f3ad… | Guy Rene Vandal | Wise | EUR | 149,999 | INITIATED_AWAITING_BANK_CONFIRMATION |

(Full 314-row register available via `escrow.EscrowSettlements WHERE FinalStatus='INITIATED_AWAITING_BANK_CONFIRMATION'`; 18 items route to Wise destinations.)

## Duplicate / NO_RECREDIT register

| Item | Action |
|---|---|
| EMP-500204 (×2 pending) | HOLD — Bank Ops review, mark one void via governed runbook |
| EMP-515044 (×2 pending) | HOLD — same |
| Iuliuicci USD 75,543 (SETTLED + PENDING + VOID) | HOLD — settled effect exists; pending row must not settle again |
| 443 DUPLICATE_PENDING_VOID | hygiene cleanup runbook (non-financial) |

## Execution boundary

No new disbursement was executed: `PRE_DISBURSEMENT_TRANSACTION_GATE = FAIL` (three priority cases not
proven/terminal), no signed approval envelope, no confirmation phrase supplied, and the pending wave
already carries its FinancialEffectIds — re-execution would violate NO_RECREDIT.
