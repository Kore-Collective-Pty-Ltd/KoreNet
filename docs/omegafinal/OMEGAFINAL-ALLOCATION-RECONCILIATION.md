# OMEGAFINAL — ALLOCATION RECONCILIATION

**Run:** 2026-10-05 | **Read-only — no allocation consumed, reserved, or disbursed**

## Authoritative allocation sources (checked)

| Source | Result |
|---|---|
| `dbo.TreasuryAllocationBudgets` (SQL) | 0 rows |
| `dbo.TreasuryAllocationLines` (SQL) | 0 rows |
| `dbo.TreasuryGrantDisbursements` (SQL) | 0 rows |
| `fabric.strategic_capital_allocations` (SQL) | 0 rows |
| PG `reserve_allocations` / `strategic_capital_allocations` | schema variants present; no approved-executable rows identified in prior pass |
| `config/allocations/csrb-allocation-register.v1.1.json` + v1.5 amendments | **artifact register** — intent-level, not executable authority |

## Artifact register status (CSRB)

| Allocation | Beneficiary | Amount | Artifact state | Executable? |
|---|---|---|---|---|
| ALLOC-193 | Ibutho Force | ZAR 1,100,000,000,000 | requires trusted-link runbook + KYC/AML/sanctions gate | **NO — APPROVAL_REQUIRED** |
| ALLOC-170 | Kore Collective USDT Vault | 75,000,000 USDT | 3 pending-keygen network legs | **NO — KEYS/BANK_APPROVAL_REQUIRED** |
| ALLOC-049 | Frederick Daniel Hawman | ZAR 1,000,000,000 | referenced Investec runbook | **NO — APPROVAL_REQUIRED** |

No allocation in any store carries the combination of (a) signed approval envelope, (b) funding proof,
(c) compliance clearance, (d) unique unused FinancialEffectId — the four conditions for disbursement.

## Reconciliation verdict

`ALLOCATED = PAID` is **never** asserted. With zero SQL-authoritative allocations and artifact-only
register entries, the allocation reconciliation state is:

- `ALLOCATED_COUNT` (authoritative): **0** · `DISBURSED`: 0 · `REMAINING`: n/a
- Artifact-level entries: **informational**, classified `APPROVAL_REQUIRED / EVIDENCE_LIMITED`
- `ALLOCATION_RECONCILIATION = PASS` is not achievable without an authoritative register — flagged as a
  reconciliation gap requiring owner/Benjii-Prime confirmation of which artifact (if any) is the
  governing approval record.

## Gap registered

`G-ALLOC-001`: No authoritative approved-allocation register exists on either datastore. CSRB artifacts
are candidate intent only. Owner must designate the governing register before any allocation execution.
