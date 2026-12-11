# W11-WORKFLOWS — repo-root orchestrator/executor idempotency + honest aggregation

**Wave:** 11 · **Agent:** W11-WORKFLOWS · **Branch:** `fix/omega-portal-img` (uncommitted working tree)

**Task:** Wire durable `PaymentGuard` idempotency + worst-case honest
aggregation into the 8 repo-root orchestrator/executor scripts flagged by
`W10-FINAL-SWEEP.md` (W11 handoff table), per the W8-MEGA-1 pattern.
Canonical refs: `services/shared/payment_truth.py` (`JsonlDedupeStore` at
`data/payment-idempotency.jsonl`), `Scripts/payment_idempotency.py`
(`PaymentGuard.claim/finish`, `record_script_decision`,
`wire_idempotency_key`, `DuplicateSubmission`, `IndeterminateSubmission`).

**Outcomes vocabulary (unchanged):** `acknowledged` = callee accepted the
dispatch; `rejected` = callee refused; `indeterminate` = outcome unknowable —
reconcile before any retry; `claimed` prior → never auto-resubmit.

## Common wiring pattern

Every dispatch file received the same guard block (try `import
payment_idempotency`, fallback inserts sibling `Scripts/` into `sys.path`),
`_w11_stable()` volatile-field stripping (timestamps/uuids/nonces/signatures/
ids/trace/correlation/uetr/etc.), a lazily-built `PaymentGuard`, and
`_w11_finish` outcome recording. HTTP legs claim **before** dispatch on
`payment_id = f"{script}:{endpoint-path}:{callsite-line}:{sha256(stable
instruction)[:20]}"` — so a rerun of the same instruction dedupes while a
genuinely different instruction still dispatches. Subprocess legs (kubectl /
grpcurl) claim per **transfer identity** instead. Every file now ends with a
run-level `_w11_idem.record_script_decision(...)` (`accept_for_purpose` only
when the worst-case aggregation is clean, else `fail_closed`) and prints a
truth note: *acknowledgement ≠ settlement/credit/spendability*.

## Files & disposition

| File (repo root) | Verdict | Action |
|---|---|---|
| `execute_comprehensive_release_workflow.py` | **Dispatches** — multi-step release workflows (fund release, settlement, ledger sync) across many transfers, `requests.post` legs in `execute_single_transfer_release_workflow` | **Wired** — all `requests.post` → `_w11_post` (per-leg claim/finish); `DuplicateSubmission` → `ALREADY_DISPATCHED` manifest entry (dedupe ≠ failure), `IndeterminateSubmission` propagates; per-step status (`COMPLETED`/`PARTIAL_FAILURES`/`INDETERMINATE`/`ALREADY_DISPATCHED`), per-transfer `overall_status`, `unverifiedLegs`, `truthNote`, `failedSteps`; `generate_comprehensive_pdf` arg bug fixed (earlier this wave); run-level `record_script_decision` added |
| `execute_comprehensive_kore_fnb_vault_operations.py` | **Dispatches** — FNB vault pairing/card-load/drawdown/test legs via `session.post` | **Wired** — guarded-session wrapper claims every `session.post` leg; statuses `PAIRED`/`DISPATCHED`/`FAILED`/`INDETERMINATE`/`ALREADY_DISPATCHED`; worst-case run status (`PARTIAL_FAILURES` if any FAILED/INDETERMINATE); unreachable dead code after `main()`'s `return` annotated (its `"SETTLED"` marker is NOT settlement evidence); run-level `record_script_decision` added |
| `execute_comprehensive_lick_withdrawal_reconciliation_workflow.py` | **Dispatches** — LICK withdrawal/reconciliation workflow POSTs | **Wired** — same `_w11_post` pattern; stub-method block (9 methods delegating to `initialize_lick_authentication`) preserved — non-dict returns count as `NOT_EXECUTED`, never success; `overall_status` ∈ `ACKNOWLEDGED`/`BLOCKED_BY_IDEMPOTENCY_GUARD`/`PARTIAL_FAILURES`/`NOT_EXECUTED`; run-level `record_script_decision` added |
| `execute_definitive_real_emergency_transfers.py` | **Dispatches** — 2 emergency transfers (Luke €150k EUR, Lara $150k USD) via 4 methods: kubectl server-side, LICK POST `/transfer/vault-to-vault`, direct API, fabric gRPC | **Wired** — claims key on transfer identity `EMERG-150K:LUKE-EUR` / `EMERG-150K:LARA-USD` with identical instruction dicts; kubectl/grpcurl subprocess legs claimed per transfer; method_3 token-loop POST guarded; deterministic wire `idempotency_key` headers; fabricated `uuid` transfer_ids/`"COMPLETED"` statuses replaced with parsed-from-output ids + `DISPATCHED_UNVERIFIED`; `main()` aggregates **per paymentId** (ack/skip/indeterminate/not-dispatched), prints per-transfer truth table, returns True only when BOTH transfers acked AND zero indeterminate; `record_script_decision` |
| `execute_real_emergency_transfers_all_four_methods.py` | **Dispatches** — same 2 transfers × 4 methods = up to 8 dispatch legs; wrote `"COMPLETED"` confirmations with self-minted `09092502/...` tx_ids | **Wired** — same `EMERG-150K:*` payment_ids + instruction dicts as the definitive script → **cross-script dedupe** (whichever file/method dispatches first wins, all later legs skip); all 8 legs claimed; `idempotency_key: f"...-{uuid4()}"` headers → `wire_idempotency_key(pid, instruction)`; fabricated ids/statuses → response-parsed ids + `DISPATCHED_UNVERIFIED` + `canonicalEvidenceClass` + `truthNote`; per-paymentId aggregation + `record_script_decision` |
| `execute_global_forced_credit_trace_and_fix.py` | **Dispatches + BROKEN** — pre-existing `SyntaxError` (`'return' outside function`, dedented shim block in `submit_to_production_rail`); 7 POST legs in `KoreNetAPIClient` + `submit_to_production_rail` settle POST | **Fixed + wired** — rewrote `submit_to_production_rail` (correct indentation, LICK shim fail-closed preserved); guard block + `_fc_pid`/`_fc_instruction`/`_fc_claim` (`forced-credit:{credit_id}:{action}`); all 6 client POST methods (`fix`, `push-to-settlement`, `release-from-suspense`, `trigger-posting-authority`, `sync-visibility`, `apply-lick-signatures:{vaultType}`) + the settle POST claimed before dispatch (pid from `transferId` else sha256 of stable payload); skip/indeterminate dicts propagate to callers; `_W11_INDETERMINATE`/`_W11_SKIPPED` sets printed + run-level `record_script_decision`; dead `raise`/`return` after `raise` in `main()` noted (unreachable, harmless) |
| `fix_production_authentication.py` | **Dispatches (probes)** — POSTs real 0.001 BTC transfer payloads to 4 vault endpoints × 3 formats + a localhost capability probe; **file contains TWO full copies of the script** (duplicated append) — both `__main__` blocks execute, doubling every probe per run | **Wired** — guard block once at module top; `_w11_probe_claim` keys `btc-probe:{tag}:{sha256(endpoint+format+stable payload)[:24]}` — each distinct probe dispatches **at most once ever**, across both copies AND reruns (identical instruction → identical pid); both copies' legs guarded via `replace_all` (copy-2 env-var URLs produce identical pids when env unset → automatic cross-copy dedupe); outcomes: 200→ack, 400/401→rejected, other/exception→indeterminate; `_w11_probe_decision()` records run decision + prints acked/skipped/indeterminate counts; "READY FOR REAL BITCOIN TRANSACTIONS" now carries "verify on-chain tx hashes" caveat |
| `korenet_orchestration.py` | **NON-DISPATCH** — verified: zero `requests.*` calls; subprocess legs are snapshot (`Compress-Archive`), `git fetch/checkout main/pull/restore`, `gradlew build`, jar copy, `Restart-Service payment-svc`, and read-only `Invoke-WebRequest` GET probes (`/actuator/mappings`, `/api/v1/payment/status`) | **Classified, no guard needed** — docstring now records the W11 non-dispatch verdict + notes that `repo_restore_layer()` mutates the working tree (`git checkout main`/`pull`/`restore`, pre-existing) and that money-movement safety depends on the restarted `payment-svc` enforcing its own idempotency |

## Deliberately NOT guarded (reviewed, listed for the record)

- `fix_production_authentication.py`: `requests.get` health/status probes,
  JWT minting, `pkill`/`sudo … KoreNet.API` restart subprocess — no money
  movement.
- `execute_global_forced_credit_trace_and_fix.py`: `LickSigningService`
  (`/sign/sovereign|standard|universal`) — deterministic signing endpoints,
  not settlement dispatch; instantiated but its methods are never called
  (dead code). The 5 unused `KoreNetAPIClient` POST methods
  (`push_to_universal_settlement`, `release_from_suspense`,
  `trigger_posting_authority`, `sync_visibility`, `apply_lick_signatures`)
  are likewise never invoked by `main()` — guarded defensively anyway.
- `korenet_orchestration.py`: all legs (see table).
- `execute_comprehensive_kore_fnb_vault_operations.py`: unreachable
  `submit_to_production_rail` block after `main()`'s `return` — annotated;
  `_w11_post` would guard it if ever reached.

## Verification

- `python -m py_compile` — **all 8 files PASS** (the
  `execute_global_forced_credit_trace_and_fix.py` SyntaxError is fixed).
- No commits made; no `BeneficiaryCredit` minted; no gates touched.
- Durable store: `data/payment-idempotency.jsonl` (shared across all wired
  scripts — emergency-transfer pids are deliberately identical between the
  two emergency scripts so they dedupe against each other).

## Caveats / follow-ups for the parent agent

- "Acknowledged" everywhere means **API/subprocess accepted the dispatch** —
  never independent confirmation of settlement, credit, or spendability.
  Every file prints this; settlement truth still requires the rail tracker.
- `fix_production_authentication.py`'s duplicated-script defect is
  pre-existing; W11 dedupes its probes but the file should eventually be
  de-duplicated (second copy is the env-configurable variant; first copy's
  `from datetime import timezone` import is currently load-bearing for the
  second copy's `timezone.utc` references).
- `execute_global_forced_credit_trace_and_fix.py`: only
  `fix_forced_credit` + `submit_to_production_rail` are reachable from
  `main()`; the other guarded methods are dead code today.
- Indeterminate legs are never auto-resubmitted — they require manual
  reconciliation per `record_script_decision.next_authorised_action`.
