# W8-FABRIC-OPS — fabric-ops dispatchers wired to the truth model

**Wave:** 8 · **Agent:** W8-FABRIC-OPS · **Branch:** `fix/omega-portal-img` (uncommitted, `Scripts/` is gitignored — all changes are working-tree)
**Scope:** the W7-SCRIPTS-SWEEP "Known gaps" items #1–#3 — the fabric_ops grpcurl dispatchers plus `Scripts/execute_fabric_vale_wise.py`.

## Canonical modules used

- `Scripts/payment_idempotency.py` — `PaymentGuard` (durable `JsonlDedupeStore` claim→finish), `record_script_decision`, `wire_idempotency_key` (deterministic `idempotency-key` header — replaces random UUIDs).
- `services/shared/payment_truth.py` via the above — `instruction_digest`, `OutcomeDecisionLog`.
- Decisions are limited to `fail_closed` / `accept_for_purpose` (`accept_for_purpose` only on a real transport-ack `evidence_ref`). No `BeneficiaryCredit`/`EndToEndCompletion` minted anywhere; `canonicalEvidenceClass` is `"transport_ack"` on a real gRPC ack and `None` otherwise.

## New shared helper

`Scripts/fabric_ops/_grpc_guard.py` — shared by the fabric_ops scripts (and importable by `Scripts/execute_fabric_vale_wise.py`):

- `get_guard()` — process-wide `PaymentGuard`.
- `deterministic_idem_key(payment_id, instruction)` — stable `idempotency-key` header.
- `classify_grpc_attempt(rc, stdout, stderr, exc)` — maps a grpcurl attempt to `acknowledged` / `rejected` / `indeterminate`:
  - rc 0 → `acknowledged`
  - definitive gRPC codes (`INVALID_ARGUMENT`, `NOT_FOUND`, `UNIMPLEMENTED`, `FAILED_PRECONDITION`, `PERMISSION_DENIED`, `UNAUTHENTICATED`, `ALREADY_EXISTS`, `OUT_OF_RANGE`) → `rejected`
  - pre-RPC dial/TLS failures (`failed to dial`, `connection refused`, `no such host`, TLS/cert markers) → `rejected` (request never reached the server — endpoint failover stays safe)
  - `UNAVAILABLE`/`DEADLINE_EXCEEDED`/`INTERNAL`/`UNKNOWN`/etc. **without** a dial-failure marker, subprocess timeouts, unparseable non-zero exits → `indeterminate` (fail closed, abort — never auto-resubmit)
- `record_leg_decision(...)` — thin wrapper over `record_script_decision`.

## Per-file detail

### `Scripts/fabric_ops/_grpc_guard.py` (new)

Shared guard/classifier described above. `py_compile` clean; import smoke test verified (`UNAVAILABLE`→indeterminate, dial-refused→rejected, rc0→acknowledged).

### `Scripts/fabric_ops/execute_truist_1m_via_fabric_grpc.py`

- **Legs found:** 1 money-moving leg — grpcurl `fabric.payments.v1.Payments.ExecuteWiseGbpTransfer` across endpoint failover (`4.236.240.87:80` plaintext, `fabric.korenet.cloud:443`), with LICK-signed headers.
- **Wiring applied:**
  - Stable `PAYMENT_ID = FABRIC-TRUIST-1M:USD:1000000.0:BRBTUS33:1110027088868` and a spec-derived `instruction` dict (amount/currency/swift/account/route/flags). The per-run `kore_id` (`KORE-TXN-{ts}-{uuid}`) remains a bank-facing reference label only — excluded from dedupe identity.
  - `idempotency-key` header changed from `uuid4()` to `deterministic_idem_key(...)`.
  - `PaymentGuard.claim` before the dispatch loop; `duplicate`/`indeterminate`/conflict → `transfer_error.json` artifact with `guard_blocked`/`canonicalEvidenceClass: None`/`truthNote` + `fail_closed` decision, no dispatch.
  - Per-attempt `classify_grpc_attempt`: rc0 → `finish(acknowledged)` + `accept_for_purpose` decision (`evidence_ref=grpcurl:…@endpoint:artifact path`); definitive reject → next endpoint; ambiguous/timeout → `finish(indeterminate)` + `fail_closed` decision, abort all further attempts; all-rejected → `finish(rejected)` + `fail_closed` decision (safe corrected retry).
  - Success artifact now carries `canonicalEvidenceClass: "transport_ack"`, `paymentId`, `grpcOutcome`.
- **Preserved:** LICK HMAC signing, secrets loader, artifact layout, endpoint failover, `dry_run: False` payload flag untouched.
- `py_compile`: **PASS**.

### `Scripts/fabric_ops/run_release_and_kip_via_fabric.py`

- **Legs found:** 3 state-changing fabric dispatches via `grpc_call_json` — `fabric.release.v1.Release.ExecuteVaultReleaseWorkflow` (vault release), `fabric.kip.v1.Resync.ExecuteKipResync`, `fabric.reconcile.v1.Ledgers.ReconcileAndBroadcast`. Each is a dispatch/settle-class call → each got its own guard leg.
- **Wiring applied:**
  - `_leg_ids(service, method, payload)` derives stable `payment_id`/`instruction` purely from the leg spec (payload is constant per leg); volatile `uuid4` idempotency-key replaced with `deterministic_idem_key`.
  - `grpc_call_json` now claims before dispatch; guard block → returns dict with `guard_blocked` + `canonicalEvidenceClass: None` + `fail_closed` decision (script continues to write the artifact, same as before — no dispatch attempted).
  - Same classify/finish/decision semantics as the Truist script, per leg, with `scope=fabric-ops:{payment_id}`.
- **Preserved:** artifact filenames (`release_workflow.json`, `resync_results.json`, `reconciliation.json`), endpoint failover order, printed output paths, all three calls still execute unconditionally (guard only blocks re-dispatch of an already-acknowledged/ambiguous leg).
- `py_compile`: **PASS**.

### `Scripts/execute_fabric_vale_wise.py`

- **Legs found:** 2 grpcurl calls — `sentinel.korenet.cloud:443 sentinel.traces.v1.Tracer/Monitor` (telemetry trace, **not** a payment dispatch — intentionally unguarded) and `payments.v1.TransferService/Create` on `FABRIC_HOST` (**the** money-moving dispatch).
- **Wiring applied:**
  - Stable `PAYMENT_ID = VALE-WISE:{VAULT_ID}:{amount}:{CURRENCY}:{BANK_SWIFT}:{BANK_ACCOUNT}:{RAIL}` from env spec; `INSTRUCTION` = service/method/full payload (env-derived, no volatile fields). Per-run `UETR` (`AUTO`) and artifact timestamps excluded.
  - Deterministic `idempotency-key` header added to the transfer call only (sentinel call unchanged).
  - `PaymentGuard.claim` before `subprocess.check_output`; duplicate/indeterminate/conflict → `fail_closed` decision + stderr message + `sys.exit(4)` (new code; 2/3 preserved).
  - `CalledProcessError` → `classify_grpc_attempt` on the captured output → `finish(rejected|indeterminate)` + `fail_closed` decision, exit 2 preserved. `TimeoutExpired` → `finish(indeterminate)` + `fail_closed` decision, exit 3 preserved.
  - Success → `finish(acknowledged)` + `accept_for_purpose` decision with `evidence_ref=grpcurl:payments.v1.TransferService/Create@host:resp_path` (+uetr when returned); result JSON gains `canonicalEvidenceClass: "transport_ack"`, `paymentId`, `truthNote`.
- **Preserved:** FABRIC_TOKEN/VAULT_ID/AMOUNT env gates, sentinel trace, artifact paths, response parsing, exit codes 1/2/3.
- `py_compile`: **PASS**.

### `Scripts/fabric_ops/poll_fabric_status.py` — verified non-dispatch (no change)

Read-only status poller: only calls `fabric.payments.v1.Payments.GetTransferStatus` in a loop against `transfer_response.json`. It submits no payment instruction, moves no value, and mutates no state — nothing to guard. Its terminal-state labels (`completed`/`settled`/`ack`) are local poll heuristics written to `status_poll.json`, not outcome claims; left as-is (could be tightened in a later pass to label them `UNCONFIRMED`-until-evidence, but it asserts nothing to a ledger).

## Verification

```
python -m py_compile Scripts/fabric_ops/_grpc_guard.py \
    Scripts/fabric_ops/execute_truist_1m_via_fabric_grpc.py \
    Scripts/fabric_ops/run_release_and_kip_via_fabric.py \
    Scripts/execute_fabric_vale_wise.py
→ COMPILE_OK (all four)
```

Import smoke test of `_grpc_guard` classifier: `UNAVAILABLE`→`indeterminate`, dial-refused→`rejected`, rc0→`acknowledged`.

## Constraints honored

- `Scripts/*.py` only (+ this report); no commits.
- No fabricated `COMPLETED`/`SETTLED`/`SPENDABLE` defaults introduced; failure paths surface `None`/`UNCONFIRMED`-equivalent (`canonicalEvidenceClass: None`, `truthNote`, `guard_blocked`).
- `accept_for_purpose` recorded only on real grpcurl rc0 acks with a real `evidence_ref`; ambiguous/timeout → `indeterminate` + `fail_closed`, never auto-resubmit.
- Dry-run/shadow modes: none of these scripts had one; no gates/phrases/env requirements were altered (FABRIC_TOKEN, VAULT_ID, AMOUNT, LICK key requirements all preserved).

## Follow-ups for the parent agent

- W7 gap items #4–#10 remain open (`execute_hsbc_uk_fund_withdrawals.py`, `execute_elaine_papas_1b_usd_fedwire_escrow.py`, `execute_ms_instruments_live.py`, the mega-orchestrators, payroll/emergency dispatchers, pacs008 connector executors, bank onboarding scripts) — same `_grpc_guard`/`PaymentGuard` pattern applies; `Scripts/fabric_ops/_grpc_guard.py` is reusable for any grpcurl-based dispatcher.
- `poll_fabric_status.py` poll-heuristic labels could be hardened to require evidence-class facts in a future pass.
