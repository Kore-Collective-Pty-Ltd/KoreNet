# W8-MEGA-1 — `Scripts/orchestrate_sovereign_full_stack_v1.py` truth wiring

**Wave:** 8 · **Agent:** W8-MEGA-1 · **Branch:** `fix/omega-portal-img` (uncommitted; `Scripts/` edits are working-tree)
**Source gap:** W7-SCRIPTS-SWEEP known-gaps item 7 — mega-orchestrator that fans out to sub-runbooks; guard at the orchestrator boundary OR audit each delegated runbook.

## Structure map (771 → ~1240 lines)

Phases executed sequentially by `run_orchestration()` via `_execute_phase_steps()`:

| Phase | Mechanism | Dispatch surface |
|---|---|---|
| `life_ladder` | in-process `run_life_ladder_probe` | probe + evidence seal (read-mostly) |
| `sentinel_gbcc_autonomy` | in-process `SentinelGbccArmingOrchestrator` | arming control-plane (env-gated; SKIPPED when env absent) |
| `fleet_arm_full_autonomy` | in-process `AgentFleetManager`/`PersonaFleet`/`KORSWatchdogSentinel` | in-memory arming flags + publish events |
| `complete_mesh` | subprocess `Scripts/wire_complete_mesh.py` | mesh wiring |
| `rails_uetr_uv` | in-process `SyncRailsUETRUVOrchestrator.run_full_sync` | rails/UETR/UV sync |
| `topology_unify_vault_account` | in-process `run_unify_topology_orchestration.run_orchestration` | **module missing in this repo** → ImportError → phase FAILED (honest) |
| `atomic_eternal_fastpass` | HTTP GETs + 2 POSTs | `POST /api/AtomicSettlement/orchestrator/execute`; `POST {FASTPASS_URL}/api/v1/settlements/submit` (**$1.00 USD settlement submit**) |
| `fleet_api_autonomy` | HTTP GETs + 1 POST | `POST /api/v1/sovereign/stack/orchestrate-all` |
| `settlement_retry_lift` (full-golive) | HTTP GETs + ≤6 POSTs | `POST /api/settlements-dashboard/settlement/retry/{ref}` ×≤5; `POST /api/settlements-dashboard/gfo/execute` (`FORCE_RETRY`) |
| `lift_force_runbook` (full-golive) | subprocess + fallback | `force_lift_liquidity_blanket_quantum_sovereign.py`, fallback `force_global_payment_processing.py` |
| `global_vault_sync_pairing` (full-golive) | subprocess (repo root) | `execute_global_vault_sync_and_pairing_release.py` |
| `production_activation_launcher` (full-golive) | in-process `ProductionActivationLauncher` | activation |
| `session_orchestrator_hub` (full-golive) | in-process `SessionOrchestratorHub` | session orchestration |
| `global_product_activation` (full-golive) | subprocess | `Scripts/run_sovereign_stack_global_activations.py` — **file MISSING in repo** (exists only in `.tmp/`/`korenet-fresh/` snapshots) → always SKIPPED |
| `customer_visible_go_live` (full-golive) | subprocess | `execute_customer_visible_full_stack_go_live_v1.py` (`--execute` + confirmation phrase) |
| `godmode_autonomous_orchestrator` (opt-in) | subprocess | `execute_godmode_autonomous_orchestrator.py` |

## Sub-script wired/unwired status

| Callee | Status |
|---|---|
| `Scripts/force_global_payment_processing.py` | **WIRED** (W7-SCRIPTS-SWEEP — `PaymentGuard` + session wrapper) |
| `Scripts/execute_godmode_autonomous_orchestrator.py` | **WIRED** (W7-GODMODE — per-leg `PaymentGuard` + `record_script_decision`) |
| `Scripts/wire_complete_mesh.py` | UNWIRED — orchestrator-boundary guard applied this wave |
| `Scripts/force_lift_liquidity_blanket_quantum_sovereign.py` | UNWIRED — orchestrator-boundary guard applied |
| `execute_global_vault_sync_and_pairing_release.py` (repo root) | UNWIRED — orchestrator-boundary guard applied |
| `Scripts/execute_customer_visible_full_stack_go_live_v1.py` | UNWIRED (still on W7 gap list) — orchestrator-boundary guard + verified-COMPLETED requirement applied |
| `Scripts/run_sovereign_stack_global_activations.py` | **MISSING** — phase reports SKIPPED; now caps `overallStatus` at PARTIAL |
| `Scripts/run_unify_topology_orchestration.py` | **MISSING** — import fails → phase FAILED → blocker (pre-existing honest failure) |

Unwired callees still needing their own truth wiring (other agents' scope): the four scripts above plus the in-process `korenet_infrastructure.*` orchestrators (`life_ladder_probe`, `sentinel_gbcc_arming_orchestrator`, `sync_rails_uetr_uv_orchestrator`, `production_activation_launcher`, `session_orchestrators`) — delegation-chain audit needed; they are outside `Scripts/`.

## Changes made (this file only)

1. **Imports** — `PaymentGuard`, `record_script_decision` from `Scripts/payment_idempotency.py` (canonical W6/W7 helper; `services/shared/payment_truth.py` underneath).
2. **Guard infrastructure** — `_get_payment_guard()` singleton; `_guard_begin()`/`_guard_end()` claim/finish wrappers; `_http_outcome()` (2xx→acknowledged, 4xx→rejected, else→indeterminate); `_guarded_http_json()`; `_leg_payment_id()` = `SOFV1:{correlationId}:{leg}`; `_leg_instruction()`.
3. **`_run_script()`** — optional `payment_id`/`instruction`/`channel`; durable claim before subprocess; exit 0 → `acknowledged`, timeout → `indeterminate` (status `INDETERMINATE`), nonzero exit → `indeterminate` + `FAILED` + `truthNote` (money outcome unknowable for unwired callees — never auto-resubmit); guard-blocked `duplicate` → honest `OK` + `idempotentSkip` + `canonicalEvidenceClass: None` + `truthNote`; `indeterminate` claim → `INDETERMINATE`; guard error → `FAILED` fail-closed.
4. **HTTP dispatches guarded** — AtomicSettlement orchestrator execute, FastPass `$1` settlement submit, sovereign stack orchestrate-all, per-ref settlement retry (≤5), GFO `FORCE_RETRY` execute. All GETs left unguarded (read-only). LICK signing bodies corrected to match actual POST bodies (atomic execute, GFO execute).
5. **`phase_fleet_arm`** — was hardcoded `"status": "OK"`; now derives from `FLEET_ARMED` / `fleet_armed` / watchdog `NO_STUBS_ENFORCED` markers (BLOCKED→FAILED, else PARTIAL).
6. **`phase_settlement_stack`** — status was `OK` if health GET *or* execute POST succeeded; now requires the execute POST itself (`atomic_orch.ok`).
7. **`phase_customer_visible_go_live`** — removed the `clientAppPostAttempts > 0 → OK` path (attempts ≠ completion); `OK` only on verified `run-summary.status == "COMPLETED"`, otherwise PARTIAL with `truthNote`.
8. **`phase_topology_unify`** — added explicit `status` (was absent → unverifiable).
9. **`phase_mesh`** — routed through guarded `_run_script`; propagates `guardError`/`guardBlocked`/`truthNote`.
10. **Honest aggregation** — `_evaluate_blockers()` extended (guardError, INDETERMINATE legs block with reconcile message); new `_derive_overall_status()` worst-case: **COMPLETED only when every leg is OK**; any FAILED/INDETERMINATE → `FAILED`; any PARTIAL/SKIPPED/missing → `PARTIAL`. New `unverifiedLegs` report field + `truthModel` block.
11. **Run-level decision** — `record_script_decision` per run: `accept_for_purpose` (evidence_ref = sealed `orchestration_summary.json`) only when COMPLETED, else `fail_closed`.

## Receipts

- `python -m py_compile Scripts/orchestrate_sovereign_full_stack_v1.py` — **PASS**.
- Import + unit smoke (no network): `_derive_overall_status` → COMPLETED/PARTIAL/FAILED correct for OK/PARTIAL/SKIPPED/FAILED/INDETERMINATE mixes; `_evaluate_blockers` emits indeterminate reconcile blocker; `PaymentGuard` claim→finish→duplicate roundtrip verified on temp store (`data/_w8_test_idem.jsonl`, deleted after test); mutated instruction → `PaymentConflict` → guardError path fail-closed.
- No commits. No `BeneficiaryCredit`/`EndToEndCompletion` minted. Dry-run/gates untouched (`--execute` + confirmation phrase path preserved; arming env gate preserved).

## Caveats for parent agent

- Orchestrator-level `acknowledged` on subprocess exit 0 cannot prove a sub-script's *internal* money legs succeeded — that truth lives in the callee's own wiring. The four unwired callees listed above remain the residual risk; recommend targeted W9 wiring or explicit delegation-chain audit of `korenet_infrastructure.*`.
- `run_sovereign_stack_global_activations.py` and `run_unify_topology_orchestration.py` are absent from this checkout — phases degrade honestly (SKIPPED→PARTIAL / FAILED→blocker) but the intended scripts should be located or the phase list revisited.
- `KORENET_PAYMENT_IDEMPOTENCY=off` or a missing `services/shared` degrades `PaymentGuard` to in-memory (documented degraded mode) — legs then dedupe only within the process.
