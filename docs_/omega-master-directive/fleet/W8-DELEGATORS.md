# W8-DELEGATORS — payroll/emergency delegator truth-wiring

**Wave:** 8 · **Agent:** W8-DELEGATORS · **Branch:** `fix/omega-portal-img` (uncommitted, `*.py` only — `Scripts/` is gitignored, all changes are working-tree)
**Scope:** the payroll/emergency scripts flagged in `W7-SCRIPTS-SWEEP.md` known-gap #8 plus every other `Scripts/` payroll/emergency delegator found by grep (scripts that delegate to `korenet_infrastructure.sovereign.*` orchestrators or shell out to other payment scripts). Canonical modules: `services/shared/payment_truth.py`, `services/shared/truth_wiring.py`, `Scripts/payment_idempotency.py` (`PaymentGuard`, `PaymentIdempotency`, `record_script_decision`).

## Delegation map (what actually moves money)

| Script | Dispatch legs | Leaf truth owner |
|---|---|---|
| `execute_emergency_payroll_sovereign_orchestration.py` | in-process `EmergencyPayrollOrchestrator.execute()` → PASA/SAMOS_RTGS, SWIFT_MX, IBAN_AMD rail submissions + KIP/vault/CRM phases | `korenet_infrastructure/sovereign/emergency_payroll_orchestrator.py` (**outside Scripts/ — see unwired callees**) |
| `execute_payroll_quorum_live_disbursement_v1.py` | same orchestrator, quorum-gated | same |
| `execute_emergency_payroll_dispatch.py` | **none** — `EMERGENCY_PAYRUN_FINAL` is trial-plan only; all other lanes refuse (no settlement adapter bound) | n/a |
| `arm_payroll_live_rail_v1.py` | corridor-ACK evidence write + `.env` attestation; in-process `execute_statutory_remittance` (sars_labour); subprocess `--readiness-only` probe (no dispatch) | `execute_payroll_statutory_remittance_sars_labour_v1.py` (self-guarded) |
| `process_riaan_payroll_pipeline_v1.py` | 6 subprocess legs; money legs = `execute_payroll_statutory_remittance_sars_labour_v1.py`, `execute_payroll_quorum_live_disbursement_v1.py` | leaf scripts (both now guard-wired) |
| `execute_payroll_statutory_remittance_sars_labour_v1.py` | **no transport** — evidence-seal + instruction record only (see fabrication fix below) | self (`PaymentIdempotency` per run_id/period, pre-existing) |

## Per-file changes

### `Scripts/execute_emergency_payroll_sovereign_orchestration.py`
- Added `payment_idempotency` import (`PaymentGuard`, `record_script_decision`) with fail-closed `None` fallback.
- **Run-level claim** `PAYROLL-ORCHESTRATION:execute-emergency-payroll-sovereign-orchestration` taken immediately before `orchestrator.execute()` (L~290-460). Instruction covers every dispatch-relevant parameter (roster path/source, approval authorities, override/rerun flags, prior runbook, include lists, funds, parallel tier); volatile correlation/timestamps/output paths excluded. `--readiness-only` probes are never claimed (no dispatch).
- `duplicate` → `DUPLICATE_SKIPPED` report, exit 2, no re-dispatch. `indeterminate`/`PaymentConflict` → fail closed, exit 2.
- Outcome mapping: `READY` → `acknowledged`; `BLOCKED` with any payment in `{SETTLED, SENT_AWAITING_ACK, PENDING_DISPATCH}` → `indeterminate` (partial dispatch — reconcile, never auto-resubmit); `BLOCKED` pre-dispatch → `rejected` (safe retry). Orchestrator exception → `indeterminate` then re-raise.
- `record_script_decision` per run (`accept_for_purpose` on READY / `fail_closed` otherwise, `evidence_ref` = real evidence-pack dir).
- Honest aggregation: `paymentStatusCounts` per employee status + `canonicalEvidenceClass: None` + `truthNote` added to output (READY = orchestration evidence only; per-leg rail/ACK truth lives in the evidence pack).

### `Scripts/execute_payroll_quorum_live_disbursement_v1.py`
- Same pattern: import, run-level claim `PAYROLL-QUORUM-LIVE:execute-payroll-quorum-live-disbursement-v1` before `orchestrator.execute()` inside `execute_quorum_live_disbursement()`; instruction = `{priorRunbook, rerunNew, rerunPending, payrollFundsZar, rosterSource, parallelTier}` (volatile `correlation_id` excluded).
- `PaymentGuard is None` → early `ok:False` fail-closed return; `duplicate`/`indeterminate`/conflict → labelled non-success returns (`DUPLICATE_SKIPPED`/`INDETERMINATE`, `canonicalEvidenceClass: None`).
- Same finish mapping + `record_script_decision` (`PAYROLL_QUORUM_DISBURSEMENT_RUN`).
- Summary gains `paymentStatusCounts`, `canonicalEvidenceClass: None`, `truthNote`; `runbookId` literal replaced with `RUNBOOK_ID` constant.

### `Scripts/execute_emergency_payroll_dispatch.py`
- **Removed ~100 lines of unreachable fabricated code**: after the `EMERGENCY_PAYRUN_FINAL` branch the script raised "no downstream settlement adapter", but dead code below it built a `SUBMITTED`/`ACCEPTED_DISPATCHED` receipt with `success: True` — pure fabrication, now deleted; the fail-closed `RuntimeError` is the terminal path.
- `_final_trial_plan` result gains `canonicalEvidenceClass: None` + `truthNote` (literal `NOT_EXECUTED`/`bankInstructionSent=false` posture).
- No PaymentGuard needed: zero dispatch legs (CRM roster read + evidence writes only). Confirmation-phrase gate and cancellation-intent handling untouched.

### `Scripts/arm_payroll_live_rail_v1.py`
- **Fabricated defaults stripped**:
  - `_load_credit_line_bank_ref()` fallback `"MT199-ACK-A2825A685F71"` (a hardcoded fake bank ACK that would have been written into `PAYROLL_CORRIDOR_BANK_ACK`) → returns `""`; `main()` now fails closed (exit 2) when no `--ack-reference`/evidence file supplies a real ACK.
  - `os.environ.setdefault("EMP201_PRN", "PRN-202606-65BF145D")` removed — the statutory leaf derives PRN deterministically or requires a real one.
  - `DEFAULT_BALANCE_ZAR = 1_000_000_000` → `None`; arm fails closed if neither `--balance-zar` nor the funding attestation resolves a positive `PAYROLL_VAULT_BALANCE_ZAR`.
- **Run-level claim** `PAYROLL-LIVE-RAIL-ARM:{period}:{targetRunbook}` before funding attestation/env mutation; instruction = `{period, targetRunbook, ackReference, acknowledgedBy, balanceZar, skipStatutory, skipReadiness}` (volatile correlation excluded). `target_runbook` resolved up-front so the claim covers the real target.
- `duplicate` → `ALREADY_ARMED_DEDUPE` (`ok:True`, no repeated writes, `canonicalEvidenceClass: None`); `indeterminate`/conflict → fail closed.
- `finish`: `acknowledged` on `ok`, `rejected` on known pre-dispatch failures (funding fail, unresolved balance, statutory leaf `ok:False` — all replay-safe), `indeterminate` only via exception path semantics.
- `record_script_decision` (`PAYROLL_LIVE_RAIL_ARM`) after artifact write with real `artifactPath` evidence ref; `canonicalEvidenceClass: None` + `truthNote` on report.

### `Scripts/process_riaan_payroll_pipeline_v1.py`
- Added `_run_guarded()` wrapper + lazy `PaymentGuard`; **money legs claimed before subprocess spawn**:
  - `statutoryRemittance` → `RIAAN-PIPELINE:STATUTORY-REMITTANCE:{YYYY-MM}` (period-stable, not the volatile pipeline correlation id).
  - `quorumDisbursement` → `RIAAN-PIPELINE:QUORUM-LIVE-DISBURSEMENT` (leaf already self-guards; this fences the delegated subprocess itself).
- Non-money legs (`importSalaries`, `importRoster`, `riaanDocumentPacks`, `vaultPairings --skip-api`) remain plain `_run`.
- Claim outcomes: `duplicate` → step recorded `idempotencySkipped: duplicate`, exitCode 0 (already acknowledged — not a failure, subprocess NOT re-spawned); `indeterminate`/conflict/guard-unavailable → `idempotencyBlocked`, no subprocess, pipeline cannot report success.
- **Honest aggregation fix**: `ok` previously ignored `importRoster`, `vaultPairings`, AND `quorumDisbursement` exit codes — a failed payroll disbursement could still print pipeline success. Now every step's exit code counts via `_leg_ok()`; any failed/indeterminate leg → `ok: False`.
- `record_script_decision` (`PAYROLL_PIPELINE_RUN`, evidence_ref = pipeline artifact) + `canonicalEvidenceClass: None`/`truthNote`.

### `Scripts/execute_payroll_statutory_remittance_sars_labour_v1.py` (delegated leaf — in-chain fix)
- Pre-existing `PaymentIdempotency` run-level guard retained (per `run_id`+period).
- **Fabricated dispatch labels corrected**: `dispatch.sars/labour.status` was `"DISPATCHED"` whenever `PAYROLL_STATUTORY_LIVE_RAIL=true` and payload status `"EXECUTED_LIVE_DISPATCH"` — but this script performs **no transport** to SARS eFiling or Labour. Now: `status: "EVIDENCE_SEALED_NO_TRANSPORT"`, `transportDispatched: false`, payload `status: "EXECUTED_EVIDENCE_SEALED"`, `liveRailRequested` flag, `canonicalEvidenceClass: None`, `truthNote`. `PAYROLL_STATUTORY_LIVE_RAIL` now honestly means "intent flag", not "dispatched".

## Receipts / verification

- `python -m py_compile` — **all 6 touched files pass**.
- No `BeneficiaryCredit`/`EndToEndCompletion` minted; decisions recorded only on real outcomes with real evidence refs (evidence-pack dirs, artifact paths).
- All pre-existing gates preserved: confirmation phrases (`CONFIRM RUNBOOK EXECUTION: …`), PNR preflight, quorum approvals, `--readiness-only`, dry-run paths, corridor-ACK requirements — none weakened; the ACK requirement was *strengthened* (fabricated fallback removed).
- No commits made.

## UNWIRED callees / follow-ups for the parent agent

1. **`korenet_infrastructure/sovereign/emergency_payroll_orchestrator.py`** (+ `emergency_payroll_rails.py`, `emergency_payroll_waypoints.py`, `emergency_payroll_crm.py`) — the actual PASA/SAMOS_RTGS/SWIFT_MX/IBAN_AMD dispatch path lives here, **outside `Scripts/`** and outside this agent's file scope. It mints a fresh `EPR-RB-{ts}-{uuid}` runbook per `execute()` and has **no per-payment durable idempotency** — per-leg dedupe relies on roster rerun semantics (`PAYROLL_SETTLED_BASELINE_RUNBOOK`, `PAYROLL_RERUN_PENDING_ONLY`). The two Scripts delegators now fence whole-run duplicates, but per-payment double-dispatch inside the orchestrator still needs its own audit/guard (recommend a dedicated wave item; it is the real money-moving core).
2. **`korenet_infrastructure/sovereign/payroll_compliance_settlement.py` / treasury/orchestrator modules** used by the statutory leaf — instruction/aggregation layer; verify no hidden transport.
3. W7 known-gap #8 inner path = item 1 above — now partially mitigated at the Scripts boundary but the inner dispatch remains unaudited.
4. Other W7 gaps (#1-#7, #9, #10 fabric/grpc/bank-connector executors) untouched — outside this agent's payroll/emergency-delegator scope.

## Verified already-wired / non-dispatch (no change needed)

- `execute_emp001_january_payroll_stdbank_treasury.py` — `PaymentIdempotency` runbook guard + governed `/api/v1/bank/transfer` dispatch (pre-existing).
- `dispatch_payroll_via_settlement.py`, `confirm_emergency_payroll_swift_uetr.py` — `PaymentGuard`/`PaymentIdempotency` (W6).
- `execute_new_employee_payroll_document_packs_v1.py` `--execute-statutory` leg — delegates in-process to the now-honest sars_labour leaf which self-guards per run_id/period; document-pack steps are non-money.
- `import_pending_payroll_salaries_v1.py`, `resolve_all_vault_pairings_v1.py`, `reconcile_emergency_payroll_run.py`, `refresh_emergency_payroll_*_recon.py`, `sync_emergency_payroll_crm_payment_status.py` — roster/document/reconciliation/read-only; no payment dispatch.
- `emergency_payroll_run.py` — library module, no `__main__` dispatch. `emergency_payroll_dry_run.py` — explicitly simulation-only (`SimulatedRail`), honest by design.
- `promote_emergency_payroll_customer_layer_omega777.py` — wave-7 wired reference; untouched.
