# Payment Readiness — Evidence Map & Gates (2026-09-29)

Scope: state verification only. No funds moved, no instructions made spendable.
All rows verified against `railsync.canonical_payment` (Postgres) and the live
`korenet-api` deployment `korenetsacr.azurecr.io/korenet/api:20260929-unifysync-d6848100`.

## Instruction state (verified)

| Rail / leg | UETR / reference | Ccy | Amount | finality_state | reconciliation_status | postings |
|---|---|---|---|---|---|---|
| Investec/SAMOS — Kore Collective Pty Ltd | `4e16f4e5-dd90-59e3-a990-a5fee01f07ba` (+7 sibling ZAR instructions) | ZAR | 1.1T / 500B / 1B×5 | `INSTRUCTION_RECORDED` | `PENDING_EVIDENCE` | nostro=f gl=f subledger=f |
| Citi → BofA/Fedwire — Media Law Group IOLTA | `db4c684e-7e4e-5ea8-bd4a-74beea131c5b` | USD | 250,000,000 | `INSTRUCTION_RECORDED` | `PENDING_EVIDENCE` | nostro=f gl=f subledger=f |

`economic_finality=false` on all rows; `rail_sync_state=NOT_SYNCED`. Nothing is spendable.

## VALE → Wise bridge leg (external pay-in awaiting bank evidence)

- Wise transfer ID: `2398890377`
- Workflow: `GFO-20260929073828-827E10A6` → `COMPLETED_WITH_WARNINGS`
- UETR: `57d2d423-4836-4f45-b3f4-c3a8f579a0ff`
- Wise status: `incoming_payment_waiting`, funding `BANK_TRANSFER`, pay-in ref `P2398890377`
- The $10M pay-in wire is **external bank evidence pending** — the Wise-side status
  is an instruction, not settlement.

### Evidence mapping — what must land before finality flips

1. Bank debit/credit confirmation for the Wise pay-in (MT103/pacs.008 or Wise
   funding callback) → POST `api/v1/railsync/canonical-payments/{uetr}/evidence`
   or inbound `pacs.002` via `/api/v1/investec/iso20022/inbound/pacs002`.
2. `settlement.inward_confirmations` row written → reconciliation_status moves
   off `PENDING_EVIDENCE`; only then do nostro/gl/subledger postings occur.
3. Until then: `finality_state=INSTRUCTION_RECORDED` is the correct end-state.

## Bank of America collision attestation (MLG IOLTA leg — hard gate)

The BofA beneficiary account on `db4c684e…` collides with an unrelated account
holder record. Before any Fedwire posting for that instruction:

- Written attestation from Bank of America confirming the beneficiary account
  number + IOLTA titling for Media Law Group Inc is required.
- Without it the instruction stays `PENDING_EVIDENCE` even if other evidence
  arrives — the collision is a beneficiary-identity gate, not a data-quality gate.

## Open watch items

- `RUNBOOK_DISABLE_EMERGENCY_PAYROLL=false` on runbook-executor — confirm intent
  before any payroll-adjacent runbook is invoked.
- `KORENET-VAULT-TOKEN` placeholder deleted from `koreconfigsa` (soft-deleted
  2026-09-29); `korenet-kv` copy still pending — caller lacks delete RBAC.
- Vault raft rollback snapshots retained: `vault-reinit-backup-{6552c25b,
  ebf3b2ac,5845b0a2}-20260929`.
