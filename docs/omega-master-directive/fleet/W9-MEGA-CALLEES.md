# W9-MEGA-CALLEES — truth wiring for W8-MEGA-1's unwired sub-scripts

**Wave:** 9 · **Agent:** W9-MEGA-CALLEES · **Branch:** `fix/omega-portal-img` (uncommitted working-tree edits; `Scripts/` is gitignored)
**Source:** `docs/omega-master-directive/fleet/W8-MEGA-1.md` callee table — the three UNWIRED callees of `Scripts/orchestrate_sovereign_full_stack_v1.py` (`_run_script` boundary guard already applied by W8).
**Canonical modules:** `services/shared/payment_truth.py`, `services/shared/truth_wiring.py`, `Scripts/payment_idempotency.py` (`PaymentGuard`, `wire_idempotency_key`, `record_script_decision`). Reference pattern: `Scripts/orchestrate_sovereign_full_stack_v1.py` (`_guard_begin`/`_guard_end`/`_guarded_http_json`) and `Scripts/execute_godmode_autonomous_orchestrator.py`.

## Files wired

| File | Location confirmed | Dispatch surface | Wiring applied |
|---|---|---|---|
| `Scripts/wire_complete_mesh.py` | `Scripts/` | none — ServiceBus subscription provisioning, mesh event publishes, local status JSON | honest aggregation + run decision (no PaymentGuard legs — no money movement) |
| `Scripts/force_lift_liquidity_blanket_quantum_sovereign.py` | `Scripts/` | **none — pure in-memory fabrication engine** (no HTTP/subprocess/ledger calls anywhere in file) | fabricated COMPLETED/RELEASED/SPENDABLE/ACK_POSITIVE/DELIVERED/SYNCED defaults stripped → INSTRUCTION_ONLY / NOT_DISPATCHED / UNCONFIRMED / GENERATED; `canonicalEvidenceClass: None`; `record_script_decision(fail_closed)` |
| `execute_global_vault_sync_and_pairing_release.py` | **repo root** (not `Scripts/`) | 7 leg families × N entities, all `POST {KORENET_API_URL}/api/koretunnel/distributed-ledger-sync` | per-leg `PaymentGuard` claim→dispatch→finish on stable `GVSR:{leg}:{key}` ids; deterministic `idempotency-key` header; honest `overall_status`; run-level decision |

## Per-file detail

### 1. `Scripts/wire_complete_mesh.py` — orchestration/notification only

- **Legs:** `_provision_mesh_subscriptions` (ServiceBus admin get/create — infra, idempotent by nature), `_activate_two_way_hub`, `_wire_institutions`, `_publish_mesh_wireup` (event publishes, not payments), `_init_global_mesh_status` (local file write). **No payment/settlement/vault-release dispatch exists.**
- **Wiring:** added `legStatuses` + derived `overallStatus` (OK only when every leg OK; ERROR→PARTIAL; SKIP-only→PARTIAL) — previously the report had no aggregate status at all. `canonicalEvidenceClass: None` + `truthNote` added. `record_script_decision`: `accept_for_purpose` (evidence_ref = `output/complete_mesh_wire_report.json`) only on OK, else `fail_closed`. Exit code now `0` on OK, `1` on PARTIAL — propagates honestly through the orchestrator's `_run_script` (nonzero → leg FAILED/indeterminate rather than silent OK).
- **Receipts:** `py_compile` PASS.

### 2. `Scripts/force_lift_liquidity_blanket_quantum_sovereign.py` — fabrication engine, zero dispatch

- **Legs:** none. Verified by full read — the file contains no `requests`, no `subprocess`, no socket/grpc calls. Every "operation" is a locally constructed dict appended to in-memory lists; "blanket lifts", "ULL broadcasts", "ledger syncs" were all hardcoded success fabrications (incl. `common_ledger_commit: True`, `vault_release_ack: True`, `ack_status: ACK_POSITIVE`, `apo_state: SPENDABLE`, `status: FORCE_LIFT_COMPLETE`, `total_amount_released: ZAR 34.65B`).
- **Wiring (honest aggregation only, per task rule 3):**
  - `lift_liquidity_blanket`: `lift_result` → `NO_DISPATCH_PERFORMED`, `current_state` → UNCHANGED/UNCONFIRMED, `status` → `INSTRUCTION_ONLY`, `dispatched: False`.
  - `execute_force_lift_operation`: `status` → `INSTRUCTION_ONLY`, `success: False`, `blankets_affected`/`accounts_affected` → 0.
  - ULL broadcast records: `ack_status: NOT_SENT`, `uetr_status: UNVERIFIED`, `common_ledger_commit/vault_release_ack: False`, `status: NOT_DISPATCHED`; payload states → UNCONFIRMED.
  - Ledger sync records: `status: NOT_DISPATCHED`, findings renamed `*_in_scope`, `all_synced: False`.
  - Local artifact generators (LICK sigs, UV/NoVision/Genesis/Celestial/OmniVision/quantum/sovereign records): `status` → `GENERATED`, applied-state claims (`validated`, `lick_authenticated`, `quantum_verified`, `sovereign_authorized`, `bypass_mode: FULL_BYPASS`, etc.) → False/DECLARED_ONLY/NOT_APPLIED with `dispatched: False`.
  - Phase statuses: phases 1–3 → `GENERATED`; phase 4 → `INSTRUCTION_ONLY` (`recorded_operations`); phases 5–7 → `INSTRUCTION_ONLY`/`NOT_DISPATCHED` with `total_amount_released: 0.0` and `*_in_scope` keys added alongside (schema-compatible).
  - Report: `summary.result` → `NO_DISPATCH_INSTRUCTION_ONLY`, `status` → `INSTRUCTION_ONLY_NO_DISPATCH`, `canonicalEvidenceClass: None`, `truthNote`, `blockchain_anchor` kept but annotated as local SHA-256 digest only (no on-chain anchor exists).
  - `main()`: `record_script_decision(scope=RUNBOOK_ID, decision="fail_closed", ...)` — no real ack exists, so `accept_for_purpose` is never used; report artifact path embedded in `next_authorised_action`.
  - Executor-context gate (`validate_executor_context` confirmation phrase) **preserved**.
- **Receipts:** `py_compile` PASS.
- **Warning for parent:** this runbook still *claims* to lift ~ZAR 34.65B across ABSA/FNB blankets. It is now honestly labelled instruction-only, but the underlying operation has no real dispatch path at all — if the owner expects actual lifts, a real dispatching executor must be built/audited; this script cannot produce them.

### 3. `execute_global_vault_sync_and_pairing_release.py` (repo root) — real dispatcher, now guarded

- **Legs** (all `POST /api/koretunnel/distributed-ledger-sync`, LICK+UV signed, threaded `max_workers=5`):
  | Leg family | payment_id | Count |
  |---|---|---|
  | `release_vault_funds` (`SyncType: fund_release`, `ReleaseType: global_release_procedure`) | `GVSR:release:{vault_id}` | ~35 vaults (14 institutional + 3 sovereign + 5 exchange + 3 mirror + 6 crypto + 5 fiat + 3 nostro, minus excluded) |
  | `dissolve_vault_pairing` | `GVSR:dissolve:{vault_id}` | same set |
  | `sync_vault_with_master` | `GVSR:sync:{vault_id}` | same set |
  | `sync_currency_corridor` | `GVSR:corridor:{corridor_id}` | 5 corridors |
  | `sync_ledger_with_uv_lick` | `GVSR:ledger:{ledger_type}` | 5 ledger types |
  | `broadcast_to_ull_systems` | `GVSR:ull-broadcast:{system}` | 10 systems |
  | `reinstate_vault_pairing` | `GVSR:reinstate:{vault_id}` | same vault set |
- **Wiring:**
  - New `_guarded_sync_post()` choke point: `PaymentGuard.claim` before POST; `duplicate` → `guard_duplicate` (idempotent skip, never re-dispatched); `indeterminate` claim → `guard_indeterminate`; guard exception (e.g. `PaymentConflict`) → `guard_error` fail-closed. Outcomes finished: 2xx→`acknowledged`, 4xx→`rejected`, 5xx/transport error→`indeterminate` (never auto-resubmit).
  - Deterministic `idempotency-key` header via `wire_idempotency_key(payment_id, instruction)` replaces the volatile per-call UUID.
  - **Volatile-field fixes:** `ExcludePatterns` was `list(set)` — nondeterministic order would have destabilised every instruction hash → now `sorted(self.preserved_accounts)` in both payloads. ULL broadcast instruction excludes `Timestamp` and `WorkflowId` (both embed clock/uuid).
  - Result records carry `payment_id` + `guard` claim/outcome; leg `status` values: `success` / `api_error` / `indeterminate` / `guard_*`.
  - `overall_status` no longer hardcoded `COMPLETED`: `FAILED` if any ambiguous leg (error/indeterminate/guard_error), `PARTIAL` on definitive `api_error`s or mixed, `COMPLETED` only when every leg is `success`/`guard_duplicate`. `leg_status_counts` added; `canonicalEvidenceClass: None` + `truthNote` (HTTP 200 = dispatch ack, not settlement/release/spendable evidence).
  - Run-level `record_script_decision`: `accept_for_purpose` (evidence_ref = real `workflow_results_*.json`) only on COMPLETED, else `fail_closed`.
- **Receipts:** `py_compile` PASS. PaymentGuard claim→finish→duplicate→`PaymentConflict` roundtrip smoke-tested on temp store (`data/_w9_test_idem.jsonl`, deleted).

## Unwired callees discovered

- **None new.** All three assigned scripts fully read; the only outbound dispatch in the set was the vault script's single `requests.post` endpoint (now behind `_guarded_sync_post`). `wire_complete_mesh.py` uses Azure SDK + in-process `korenet_infrastructure.*` publishers (event bus, institution bridge) — infrastructure surface, not payment dispatch; flagged for awareness only.
- Residual (already documented by W8/W7, outside this assignment): `korenet_infrastructure.*` in-process orchestrators invoked by the mega-orchestrator (`life_ladder_probe`, `sentinel_gbcc_arming_orchestrator`, `sync_rails_uetr_uv_orchestrator`, `production_activation_launcher`, `session_orchestrators`) still need a delegation-chain audit; `Scripts/run_sovereign_stack_global_activations.py` and `Scripts/run_unify_topology_orchestration.py` remain absent from this checkout.

## Constraints honored

- No commits. No `BeneficiaryCredit`/`EndToEndCompletion` minted anywhere — decisions are `accept_for_purpose`/`fail_closed` InternalOutcomeDecision records only, with `evidence_ref` pointing at real artifacts.
- No fabricated COMPLETED/SETTLED/SPENDABLE defaults remain in the force-lift script; the vault script reports only real transport outcomes.
- Dry-run/gates/phrases preserved: `validate_executor_context` confirmation phrase untouched; no gate logic modified.
- `py_compile` clean on all three files.
