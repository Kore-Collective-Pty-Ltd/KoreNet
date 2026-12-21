# W9-PAYROLL-ORCH — per-leg durable idempotency for the emergency payroll money core

**Wave:** 9 · **Agent:** W9-PAYROLL-ORCH · **Branch:** `fix/omega-portal-img` (uncommitted; `korenet_infrastructure/**/*.py` + this report only)
**Scope:** `korenet_infrastructure/sovereign/emergency_payroll_orchestrator.py` and the modules it dispatches through (`emergency_payroll_rails.py`, `emergency_payroll_waypoints.py`, `emergency_payroll_crm.py`). Follow-up to `W8-DELEGATORS.md` unwired-callee #1.

## Module map — what `execute()` actually does end to end

`EmergencyPayrollOrchestrator.execute()` (`emergency_payroll_orchestrator.py`):

1. Mints `EPR-RB-{utc-ts}-{uuid8}` runbook + evidence pack (now optionally stable — see run identity).
2. `REGISTER` seal → `StandardBankKipOnboarding.run()` (KIP session, evidence).
3. `validate_hub_to_corridor` corridor gate → `_load_roster()` (file or CRM) → `INITIATE` waypoint → `EmergencyPayrollCrmClient.sync_emergency_payroll_case` (CRM record write) → `VALIDATE` compliance → funds check → per-employee `VaultOrchestrator.lock_funds` (evidence-seal + event-bus records, **no transport**) → `AUTHORISE` quorum (`_check_authorisation`, unchanged) → treasury snapshot → `ORCHESTRATE`.
4. `require_operator_handover` gate (unchanged) → `_complete_automated_execution()`:
   - `VAULT_PAIRING` waypoint → **hub→corridor `VaultOrchestrator.settle` prefund leg** (state-changing vault record + PASA payload evidence) → `MT199_ADVICE` → `BANK_CHANNEL_ACK` gate (`assert_corridor_bank_channel_ack`, unchanged).
   - **`DISPATCH`**: `_dispatch_multi_rail_parallel` → per-rail `_dispatch_parallel_rail` → `ParallelEngine` (ThreadPoolExecutor) → `_dispatch_payment_task` → **`_dispatch_payment` → `_waypoints._api_{pasa_nodedesk|samos_rtgs|swift_mx|iban_amd}` → `_http_post` POST** — the only real payment transport in the module.
   - `SETTLEMENT`/`RECONCILE`/`AUDIT` waypoints → CRM final update → evidence artifacts → `READY`.

Legs found: **per-employee rail payments** (PASA / SAMOS_RTGS / SWIFT_MX / IBAN_AMD — the money movers), **one aggregate hub→corridor vault settle**, per-employee `lock_funds` records (evidence-only, no transport — see gaps), CRM case writes (non-money), KIP/waypoint/KoreChain calls (non-payment).

`emergency_payroll_crm.py`: roster fetch + case/status POSTs only — no payment dispatch; no guard needed. `emergency_payroll_rails.py`: pure payload builders. `emergency_payroll_waypoints.py`: `_http_post` is the single HTTP transport for all rail calls.

## Idempotency added

Guard: `PaymentGuard` from `Scripts/payment_idempotency.py`, imported lazily via `_load_payment_idempotency_module()` (adds `<repo>/Scripts` to `sys.path`, same pattern as the Scripts delegators; `payment_truth.JsonlDedupeStore` provides the durable cross-process JSONL store). Store path = `KORENET_PAYMENT_IDEMPOTENCY_PATH` env override, else `<evidence_root>/emergency-payroll-leg-idempotency.jsonl` — durable on the production evidence volume, isolated per-test under pytest `tmp_path`.

**Per-leg claim** in `_dispatch_payment`, AFTER the `PAYROLL_DRY_RUN` early-return (dry-run never touches the store) and BEFORE the rail `_api_*` call:

- `payment_id = "EPR-LEG:{period}:{beneficiaryId}"` — the *obligation* identity only.
- `instruction` = full economic content: rail, amount, currency, destination account/IBAN, BIC, account holder, source vault/account/SSI, period. **Deliberate deviation from the brief's "amount in the key"**: keeping amount (and rail, account, holder) in the *instruction* means any mutation of a claimed leg raises `PaymentConflict` (fail-closed) instead of minting a second payment_id for changed content — strictly more conservative for double-pay prevention. Timestamps, runbook ids, batch refs and UUIDs are excluded.
- `period` resolution: `payroll_period` param → `PAYROLL_PERIOD`/`EPR_PAYROLL_PERIOD` env → roster `meta.{payrollPeriod,payroll_period,period,salaryPeriod}` → current UTC `YYYY-MM`.
- Outcomes: transport/HTTP ok + valid bank ACK → `acknowledged`; explicit `HTTP 4xx` → `rejected` (retry-safe); **everything else** — 5xx, transport errors, `missing_bank_ack_from_api`, `synthetic_bank_ack_rejected`, unknown detail → `indeterminate` (never auto-resubmit). SOVEREIGN_FALLBACK (no bank transport) → `rejected` so a later real run may dispatch. `_http_post` now prefixes `HTTP {code}:` on `HTTPError` so 4xx is classifiable.
- Claim `duplicate`/`indeterminate`/`PaymentConflict`/guard-unavailable → leg returns `ok=False` with an `idempotency` marker; **no dispatch happens**.

**Honest per-leg status** in `_dispatch_parallel_rail`: new `EmployeePaymentSummary.status` values `DUPLICATE_SKIPPED` (prior leg already acknowledged — never re-dispatched) and `INDETERMINATE` (ambiguous prior attempt / claim error / guard unavailable / task exception mid-flight — was previously left `PENDING_DISPATCH` or mislabeled `REJECTED`). `missing_bank_ack_from_api` now maps to `INDETERMINATE` instead of `REJECTED` (the bank may hold the payment). All non-ok legs still append to `failures` → run `BLOCKED` — a deduped or ambiguous leg can never let the run report `READY`.

**Run-level claim** `EPR-RUN:{runbook_id}` taken in `execute()` only after ALL pre-dispatch gates pass (KIP, corridor, CRM sync, compliance, funds, locks, quorum, treasury, handover) and before `_complete_automated_execution`:

- `READY` → `acknowledged`; pre-dispatch halts (vault-pairing verify, corridor ACK gate) → `rejected` (retry-safe); dispatch failures / post-dispatch reconcile failure / exception → `indeterminate`/left-claimed → any rerun fails closed at the claim.
- Skipped entirely under `PAYROLL_DRY_RUN` so a simulated run can't poison a real one.
- Guard unavailable (module/store not importable) → automated dispatch refuses closed (`DISPATCH_HALTED_IDEMPOTENCY_UNAVAILABLE`); dry-run unaffected.

**Stable run identity (req 3):** `execute()` gains optional `run_id` and `payroll_period` kwargs (keyword-only, API preserved — both Scripts callers use kwargs and are untouched). `run_id` param or `EPR_RUN_ID`/`PAYROLL_RUN_ID` env → `runbook_id = EPR-RB-{sanitized-run-id}` (deterministic), so reruns of the same batch dedupe at run level via the run claim. Absent → historical timestamp+uuid minting, unchanged. Result dataclass gains `run_id`/`payroll_period` fields (additive).

**Vault settle leg:** hub→corridor `VaultOrchestrator.settle` prefund is claimed as `EPR-VAULT-SETTLE:{period}:{src}>{dst}:{amount:.2f}` — `duplicate`/`indeterminate`/conflict → `BLOCKED` before settle; proceed → `acknowledged` with settlement id. Rerun-pending flows recompute a different amount and pass legitimately.

## Fabricated defaults stripped

- `_rail_payload` IBAN_AMD: `source_account_number or "62792142095"` → no fallback (hardcoded account removed from the dispatch payload).
- `emergency_payroll_rails.py`: `"Beneficiary Bank"` destinationBankName default and `or bid` account-holder fallbacks (4 sites) → empty string; the rail now receives only roster-supplied values.
- `emergency_payroll_waypoints.py`: `_http_post` HTTPError detail now carries `HTTP {code}:` prefix (enables honest 4xx-vs-5xx classification; no fabricated status).
- Left intentionally: `"62792142095` as `primary_account or` fallback inside `emergency_payroll_paypack.py`/`employee_pack.py` — it is the genuine FNB nostro account used pervasively (asserted by existing tests), not a fabricated receipt value; flagged below as a review item.

## Receipts / verification

- `python -m py_compile` — orchestrator, rails, waypoints: **pass**.
- `pytest tests/test_emergency_payroll_orchestrator.py tests/test_emergency_payroll_rails.py` — **17 passed**.
- Live smoke (stubbed transport): refused connection → leg `indeterminate`, rerun returns `IDEMPOTENT_INDETERMINATE` without re-dispatch; stubbed success → `acknowledged`, rerun returns `IDEMPOTENT_DUPLICATE`.
- No `BeneficiaryCredit`/`EndToEndCompletion` minted; all gates preserved (quorum, approval phrase, PNR preflight untouched, corridor ACK, `PAYROLL_REQUIRE_LIVE_API`, dry-run, sovereign-override semantics). No commits.

## Remaining gaps / notes for parent agent

1. `VaultOrchestrator.lock_funds` per employee still mints a fresh `VLCK-*` evidence record per run — evidence-level duplication only (no transport); a rerun adds duplicate lock records. Consider a follow-up if lock records feed downstream reconciliation.
2. `_dispatch_dual_rail_parallel` is dead code (never called); it routes through the same guarded `_dispatch_parallel_rail` anyway.
3. `Scripts/` callers do not yet pass `run_id`/`payroll_period` — per-leg dedupe is active today; run-level dedupe activates when a caller opts in (e.g., `--run-id` flag) or sets `PAYROLL_RUN_ID`.
4. `payment_idempotency.py` lives in gitignored `Scripts/` — if a deployment ships `korenet_infrastructure` without `Scripts/`, automated dispatch now fails closed by design; dry-run still works. Confirm deploy packaging includes `Scripts/payment_idempotency.py` + `services/shared/payment_truth.py`.
5. `beneficiaryName`/`destinationAccountHolder` now send `""` when roster lacks a holder — rails that hard-require a name will reject honestly instead of receiving `EMP-*` as a name.
6. `emergency_payroll_paypack.py` `or "62792142095"` report fallbacks and `signers` default in `_api_iban_amd` reviewed — real account / quorum design, left unchanged; recommend owner review rather than agent change.
7. Same-period-different-day reruns: leg `instruction` excludes value dates, so identical economic content dedupes correctly; if roster `amount`/account changes, `PaymentConflict` blocks (fail-closed) until the store record is reconciled — intended.
