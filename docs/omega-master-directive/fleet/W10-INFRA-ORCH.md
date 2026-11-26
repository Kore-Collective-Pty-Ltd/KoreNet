# W10-INFRA-ORCH — PaymentGuard Idempotency + Honest Statuses in `korenet_infrastructure/`

**Agent:** W10-INFRA-ORCH
**Branch:** `fix/omega-portal-img`
**Scope:** `korenet_infrastructure/**/*.py` only (+ this report). No commits made.
**Reference pattern:** W9 `sovereign/emergency_payroll_orchestrator.py`.

## Objective

Wire durable per-leg PaymentGuard idempotency into every in-process payment
dispatch leaf under `korenet_infrastructure/`, with:

- **Stable economic identity** — instruction payloads contain only economic
  content (amount, currency, debtor/creditor accounts, BICs, rail, leg id).
  Timestamps, UUIDs, `message_id`, envelope hashes and freshly-minted swap ids
  are excluded so a legitimate retry of the same economic leg produces the
  same instruction hash.
- **Honest outcomes** — `acknowledged` only on a real accept + valid ACK;
  HTTP/business 4xx → `rejected`; everything else (timeouts, 5xx, transport
  errors, ambiguous responses) → `indeterminate`. Same payment_id with a
  different instruction hash → `PaymentConflict` (fail-closed, no dispatch).
- **No fabricated settlement** — strip hardcoded `COMPLETED` / `SETTLED` /
  `SPENDABLE` / `GFO_COMPLETE` / `SOVEREIGN_PRODUCTION_LIVE` /
  `FINALITY_CERTIFIED` / `DELIVERED` defaults; statuses are derived from what
  actually happened or marked `UNVERIFIED` / `NOT_EXECUTED` / `None`.
- **Worst-case aggregation** — batch/worker summaries count a leg as passed
  only when every leg was positively acknowledged; unverifiable signals are
  `UNVERIFIED`, never `GREEN` by assertion.
- **Preserved gates** — all existing gates, phrases, dry-run modes and
  fail-closed paths are untouched. No `BeneficiaryCredit` or
  `EndToEndCompletion` is ever minted.

## Shared helper (new file)

`korenet_infrastructure/payment/idempotency.py` (~140 lines)

- `new_payment_guard()` — lazily loads `Scripts/payment_idempotency.py`
  (`PaymentGuard`) by adding `<repo>/Scripts` to `sys.path`. `Scripts/` is
  gitignored, so when it is absent the helper **fails closed** (callers refuse
  dispatch) unless `KORENET_PAYMENT_IDEMPOTENCY=off` is set explicitly.
- Store resolution: `KORENET_PAYMENT_IDEMPOTENCY_PATH` env var, else the
  guard default `data/payment-idempotency.jsonl`. Under pytest an **ephemeral
  per-process store** is used so repeated test runs with fixed UETRs/kore_ids
  do not false-positive on duplicates.
- Exports `claim_or_none(guard, payment_id, instruction, channel=...)` →
  `(claim, error)` and `finish_leg(guard, payment_id, instruction, outcome,
  ack_ref=None, detail=None)` plus `STATUS_ACKNOWLEDGED / STATUS_REJECTED /
  STATUS_INDETERMINATE` constants. `claim_or_none` never raises — it returns
  the error string so callers can fail closed with context.

Every call site loads the module lazily via a local `_payment_idempotency()`
so a missing/broken helper degrades to a refused dispatch, not an import crash.

## Module map

| Module | Class | Change |
|---|---|---|
| `payment/idempotency.py` | NEW | Shared PaymentGuard loader + claim/finish helpers |
| `banking_rails/rail_dispatcher.py` | DISPATCH LEAF | Guard wraps `sender_connector.initiate_payment(request)` in `dispatch_payment` (~lines 224-235 loader, 1023-1115 claim/finish). Covers every rail connector incl. `swift/swift_connector.py` (reached only through this dispatcher). |
| `treasury_clearing/live_bank_adapters.py` | DISPATCH LEAF | Guard in the live `initiate_payment`/response path (~lines 50-61, 181-247); keyed on `PaymentInstruction` economic fields. |
| `sovereign/fourone7_live_swift_dispatch.py` | DISPATCH LEAF | Claim keyed on runbook_id/uetr (stable across retries); outcome map success→ack, 4xx→rejected, else→indeterminate (lines ~151-205). |
| `sovereign/fourone7_fnb_h2h_dispatch.py` | DISPATCH LEAF | Same pattern (lines ~104-164). |
| `sovereign/fourone7_standard_bank_h2h_dispatch.py` | DISPATCH LEAF | Same pattern (lines ~103-163). |
| `sovereign/fourone7_iban_amd_dispatch.py` | DISPATCH LEAF | Same pattern; synthetic `FOURONE7_AUTO_DISPATCH` path and its semantics preserved (lines ~88-136). |
| `sovereign/logic_app_mt202cov_transmitter.py` | DISPATCH LEAF | Claim/finish in `dispatch()`; instruction = `message.content_hash` + leg + uetr + receiver BIC — deliberately NOT envelope sha or `message_id` (volatile). All four return points wrapped via `_done` (lines ~48-58, 206-235). |
| `bridges/life_bridge/exchange_client.py` | DISPATCH LEAF | Guard on `place_kraken_order`, `withdraw_from_kraken`, `fulfill_eth_order` via shared `_guarded_post` (~lines 25-80). |
| `bridges/life_bridge/htlc.py` | DISPATCH LEAF | Guard in `htlc_swap` before `_post`; fresh `swap_id` still minted but excluded from the instruction; failure paths classified acknowledged/rejected/indeterminate (lines ~48-58, 189-…). |
| `sovereign/vault_orchestrator.py` | MONEY-ADJACENT RECORD | `lock_funds` VLCK-* record hardened (~lines 207-250). |
| `services/payment_batch_scheduler.py` | HONEST STATUS | `execute_batch` marks payments `SUBMITTED`/`DISPATCHED`, never blanket `COMPLETED`; batch `COMPLETED` now means "batch processed", with comment that no Kore ID is minted and nothing is COMPLETED (lines ~16, 52-59). |
| `services/bulk_payment_importer.py` | HONEST STATUS | Imported rows not marked `COMPLETED` (implies settlement that never happened); comment + status fix (lines ~18, 114-122). |
| `services/payment_scheduler.py` | HONEST STATUS + GUARD FINISH | Outcome mapped to `STATUS_ACKNOWLEDGED` only on real accept else `STATUS_INDETERMINATE` (~line 291). |
| `services/payment_scheduling_engine.py` | HONEST STATUS + GUARD FINISH | Rail status sets mapped: ACK/ACCEPTED/ACSC/ACSP→acknowledged; FAILED/REJECTED/RJCT/CANCELLED→rejected; else→indeterminate (~lines 345-350). |
| `services/multicurrency_settlement.py` | HONEST STATUS + GUARD FINISH | Same outcome mapping per settlement leg (~lines 574-579). |
| `services/settlement_netting.py` | HONEST STATUS + GUARD FINISH | Same outcome mapping (~lines 231-237). |
| `services/treasury_transfer_orchestrator.py` | HONEST STATUS | `TransferStatus.DISPATCHED` is the ceiling for dispatch paths; comment states actual dispatch must go through the guarded leaf (~lines 97, 405, 437). |
| `sovereign/real_rails_master_runner.py` | FABRICATION STRIP | `GFO_COMPLETE`→`GFO_HEALTH_CHECK_ONLY` (ops `NOT_EXECUTED`, vaults 0); `FIX_EVERYTHING_COMPLETE`→`FIX_EVERYTHING_TRIGGERED`/`API_ERROR` with unmeasurable counts `None` + `attestation: NOT_PERFORMED_BY_RUNNER`; broadcasts `DELIVERED`→`NOT_SENT_NO_TRANSPORT`; `SOVEREIGN_PRODUCTION_LIVE`→`GO_LIVE_HEALTH_CHECKS_COMPLETED`, `all_rails_active: None`, `all_systems_live` derived from real health GETs only; critical signals `GREEN`-by-assertion→`UNVERIFIED` except derived `error_buckets`; `blockchain_anchored`/`quantum_verified`/`sentinel_armed`→`None` (lines ~496-…, 666-687, 711-733, 747-775). |
| `sovereign/parallel_40_real_rails_runner.py` | FABRICATION STRIP | `worker_vault_gfo`: `GFO_COMPLETE`/`operations:17`/`vaults_processed:208`→`GFO_HEALTH_CHECK_ONLY`, `operations_executed:0`, per-op `NOT_EXECUTED`; `worker_fix_everything`→`HEALTH_CHECK_ONLY` + null attestations; `worker_golive`→`GO_LIVE_HEALTH_CHECK_ONLY`, `ull_broadcasts:0`; `worker_ledger_finality` status now derived from `check.is_final`; `critical_signals` unmeasurable→`UNVERIFIED`; `final_status` requires zero errors AND zero failed tallies (health-check-only workers no longer count as passes) (lines ~342-360, 396-…, 472-503, 634-…, 667-…). |

## Reviewed — deliberately NOT changed

| Module | Reason |
|---|---|
| `bridges/lockmint_relayer.py` | Already has on-chain replay guards (`consumedLocks`/`releasedBurns`) plus designed transient-retry/dead-letter semantics. A PaymentGuard claim would strand legs the chain later confirms — the existing mechanism is the correct idempotency layer for this leaf. Deferred, documented. |
| `services/payment_remittance_engine_r316.py` | Scaffold service posting to `/remittance/engine/submit`; not itself a money leg. Flagged for the API-side owner. |
| `benjii_master_orchestrator.py`, `gba_orchestrator.py`, `bridge_orchestrator.py`, `sovereign_persona_fleet.py`, `mass_activation.py`, `comprehensive_bridge_vault_orchestrator.py`, `perpetual_ledger_deployment_orchestrator.py`, `fourone7_bank_bridge.py` | HTTP callers to sovereign API endpoints (arming/probe/broadcast), not payment legs — classified orchestrate/non-dispatch. |
| `engines/parallel_engine.py` | `TaskStatus.COMPLETED` is a generic thread-pool task status (callable returned without exception), not a payment settlement claim. No change. |
| `swift/swift_connector.py` | `initiate_payment` is only reached via `RailDispatcher.dispatch_payment`, which is now guarded at the leaf. No double-claim. |
| Sovereign orchestrator classes used by `parallel_40_real_rails_runner` (`InfinityOmegaOrchestrator`, `LedgerFinalityOrchestrator`, `GodModeAutonomousOrchestrator`, etc.) | The runner relays their in-process return values; internal self-attestation semantics live inside those classes and are out of this wave's leaf scope. `worker_ledger_finality`'s unconditional `FINALITY_CERTIFIED` was fixed at the runner level; deeper audit of the orchestrator classes themselves is a follow-up. |

## Environment / ops notes

- `KORENET_PAYMENT_IDEMPOTENCY=off` disables the guard (explicit opt-out only).
- `KORENET_PAYMENT_IDEMPOTENCY_PATH` overrides the JSONL store location.
- `data/payment-idempotency.jsonl` may exist as an untracked runtime artifact.
- Under pytest the store is ephemeral per process — safe to re-run suites.

## Verification

- `python -m py_compile` on every touched file → **ALL_COMPILED** (re-run after
  the final `parallel_40_real_rails_runner.py` edits → COMPILED).
- `pytest tests/bridges/test_logic_app_mt202cov_transmitter.py
  tests/bridges/test_investec_cov_29b_orchestrator.py
  tests/test_treasury_clearing.py tests/test_capitec_branch_normalization.py
  tests/test_sovereign_rail_payout.py
  tests/test_emergency_payroll_orchestrator.py
  tests/test_emergency_payroll_rails.py
  tests/test_emergency_payroll_dispatch_fail_closed.py -q`
  → **169 passed, 0 failed**.
- `pytest tests/bridges/test_life_bridge.py
  tests/bridges/test_life_bridge_exchange.py -q` → **47 passed**.
- `pytest tests/test_settlement_modernization.py -q` → **33 passed**.
- `pytest tests/test_korenet_infrastructure.py` dispatch subset → 2 failures,
  **both confirmed pre-existing/environmental** (verified identical on a
  stashed baseline):
  - `TestRailDispatcher::test_dispatch_payment_rtgs` — `sarb_reference` empty
    because SAMOS RTGS is outside 07:00–16:00 SAST operating hours → payment
    is queued, no SARB ref minted.
  - `TestInterceptorWithBankingRail::test_interceptor_with_rail_dispatcher` —
    same root cause (`sarb_reference` assertion).
  - `test_initialize` Euroclear `AGENT_NODE_UNREACHABLE` vs `UNPROVISIONED` —
    agent-node DNS unreachable in this environment; also pre-existing.

## Git hazards / handoff notes

- **Nothing was committed.** Working tree contains many unrelated
  pre-existing modifications (other agents' work); only the files listed
  above under `korenet_infrastructure/` plus this report are this wave's.
- A `git stash pop` earlier hit `.git/index.lock`; the stash was recovered and
  all changes verified restored via `git status`. Do not commit from this
  tree without scoping adds to the W10 file list.
- `Scripts/` is gitignored — the PaymentGuard implementation is not in the
  repo; the in-package helper fails closed when it is absent (by design).
