# W16-FABRIC-SHARED — PaymentGuard Promotion + Fabric Client Wiring + Stub Fail-Close

**Wave:** 16 · **Agent:** W16-FABRIC-SHARED · **Branch:** `fix/omega-portal-img`
**Scope:** (1) the layering violation — `korenet_infrastructure/fabric/client.py`
settlement mutations could not use `Scripts/payment_idempotency.py` (gitignored
tree); (2) `payment_processors.py` `_process_payout`/`_process_refund`/
`_process_transfer` fabricated `success: true` with no dispatch (W15-VAULT-RELEASE
flag); (3) `Untitled-1.py` owner-review documentation.

---

## 1. PaymentGuard promoted to `services/shared/`

### What moved

`Scripts/payment_idempotency.py` was **gitignored** (`git check-ignore` confirms)
— the canonical durable idempotency guard lived in a tree library code cannot
depend on. The full implementation (PaymentGuard claim/finish, `PaymentIdempotency`
runbook markers, `payment_request`/`payment_post`/`payment_get`,
`wire_idempotency_key`, `record_script_decision`, all exceptions/statuses) is now
the tracked canonical module:

- **NEW `services/shared/payment_idempotency.py`** (615 lines) — verbatim
  semantics of the Scripts original, built on the sibling
  `services/shared/payment_truth.py` (`JsonlDedupeStore`, `PaymentDedupe`,
  `instruction_digest`). `_REPO_ROOT` recomputed as `services/shared/../..`;
  self-inserts its own directory on `sys.path` so `import payment_truth`
  resolves regardless of caller cwd or import style (top-level module or
  file-path load). Exports a comprehensive `__all__`.

- **`Scripts/payment_idempotency.py` → 54-line compatibility shim.** Loads the
  shared file via `importlib.util.spec_from_file_location` under the private
  name `korenet_shared_payment_idempotency` (avoids colliding with the bare
  `payment_idempotency` module name, which now legitimately resolves to either
  copy depending on `sys.path` order) and re-exports every name in the shared
  module's `__all__`. All ~40 existing `import payment_idempotency` /
  `from payment_idempotency import ...` callers (PaymentGuard,
  DuplicateSubmission, IndeterminateSubmission, STATUS_*, payment_post,
  wire_idempotency_key, record_script_decision, PaymentIdempotency, …)
  verified by grep — unchanged contract.

- **`korenet_infrastructure/payment/idempotency.py`** — `load_payment_idempotency_module()`
  now resolves **`services/shared/payment_idempotency.py` first**, by file path
  under the same private module name (so a Scripts shim already in
  `sys.modules` can never shadow it). `Scripts/` remains only as a last-resort
  fallback for checkouts lacking `services/shared`. `new_payment_guard()`,
  `finish_leg()`, `claim_or_none()`, `http_status_outcome()`,
  `leg_failure_outcome()` unchanged. **The in-package guard path no longer
  touches the Scripts layer at all.**

### Semantics preserved (match `Scripts/` original exactly)

claim → dispatch → finish on `(payment_id, instruction_hash)` via durable
`JsonlDedupeStore`; `acknowledged` ⇒ duplicate refused; `claimed`/`indeterminate`
⇒ indeterminate refused (reconcile, never auto-resubmit); `rejected` (definitive
4xx) ⇒ safe retry; same payment_id + mutated instruction ⇒ `PaymentConflict`
fail-closed; in-memory degraded mode only on explicit
`KORENET_PAYMENT_IDEMPOTENCY=off`.

## 2. Fabric client wired (claim → dispatch → finish)

**`korenet_infrastructure/fabric/client.py`** — both settlement-mutating RPCs
now run through `_mutating_call()`:

- `create_settlement` — `payment_id` = caller-supplied
  `parameters["settlement_id"|"idempotency_key"|"payment_id"|"instruction_id"]`
  when present (enables cross-retry mutation detection), else
  `fabric:create-settlement:<sha256(canonical instruction)[:24]>`. Instruction =
  full request body.
- `update_settlement_status` — `payment_id` =
  `fabric:settlement-status:{settlement_id}:{status}`. Embedding the target
  status keeps the legitimate lifecycle (pending→settled→…) from tripping
  `PaymentConflict` while an identical retry of the same status update dedupes.
- **Fail closed:** guard unavailable ⇒ `FabricUnavailable` before dispatch;
  duplicate/indeterminate claims ⇒ `FabricClientError`; `PaymentConflict` ⇒
  `FabricClientError`. Optional `idempotency_guard` dataclass field allows
  injection (tests/alternate stores); default resolves lazily via
  `korenet_infrastructure.payment.idempotency.new_payment_guard()`.
- **Outcome mapping:** transport OK ⇒ `acknowledged`; `update_settlement_status`
  response `success:false` ⇒ `rejected` + `FabricClientError` (definitive
  refusal, safe retry); `grpc.RpcError` ⇒ `_grpc_outcome(code)` —
  INVALID_ARGUMENT/NOT_FOUND/ALREADY_EXISTS/FAILED_PRECONDITION/
  PERMISSION_DENIED/UNAUTHENTICATED/UNIMPLEMENTED/OUT_OF_RANGE ⇒ `rejected`;
  UNAVAILABLE/DEADLINE_EXCEEDED/INTERNAL/UNKNOWN/ABORTED/CANCELLED/
  RESOURCE_EXHAUSTED/DATA_LOSS ⇒ `indeterminate`. `finish()` failures are
  logged, never break the call.
- Read paths (`get_settlement`, `health`) and `_call()` unchanged.

## 3. `payment_processors.py` stub verdicts — FAIL-CLOSED

`services/external_integrations/providers/payment_processors.py`
`_process_payout` / `_process_refund` / `_process_transfer` previously returned
fabricated `{"success": True, "<kind>_id": "<proc>-<KIND>-<timestamp>",
"status": "processing"}` with **zero provider dispatch** — and
`process_transaction()` returned that dict to
`fabric_first_external_integration_service.py:565`, so `success:true` was
treatable as a settled payout/refund/transfer. **Fabrication vector confirmed.**

Fix (per `services/shared/fabricated_write_guard.py` 501/NOT_IMPLEMENTED
convention — an outcome may only be reported by the system that produced it):

- All three now return `{"success": False, "status": "NOT_IMPLEMENTED",
  "error": "no_backend_integration", "processor": ..., "transaction_type": ...,
  "message": "...not wired to a provider ... endpoint; refusing to report an
  outcome that was never dispatched"}` and log a warning. No minted ids, no
  timestamps-as-evidence.
- **One real call wired:** `_process_refund` delegates to the existing
  idempotency-guarded `razorpay_refund()` when `processor_id == "razorpay"` and
  `original_payment_id` is supplied; every other combination fails closed.
- **Adjacent defect fixed:** `_IDEM_VOLATILE_KEY` regex had a trailing empty
  alternative (`x[-_]|`) that matched EVERY key, silently stripping the whole
  transaction body from the claimed instruction (mutation detection degraded
  to `processor_kind` only — fail-closed direction, but wrong). Empty branch
  removed; instruction now carries the real economic fields.

## 4. `Untitled-1.py` — documented, NOT deleted (owner review flagged)

2009-line tracked root file: **Wells Fargo $10M × 2 ACH direct-debit
orchestrator** (`WellsFargo10MTransferOrchestrator`) — Media Law Group IOLTA /
Infinite Power Systems beneficiaries, "PRODUCTION MODE", LICK-HMAC signed POSTs
to `KORENET_API_URL` (default `https://localhost:52955`). Already patched:

- **W12-FINAL-AUDIT block** (lines ~36–188): every money POST routed through
  `_w12_post` → `payment_idempotency.PaymentGuard` claim→dispatch→finish;
  volatile-field-stripped stable payment_ids; passthrough for auth/health URLs.
- **W14 de-fabrication** (`_w12_defabricate`, ~L190–299): recursively relabels
  asserted outcomes in emitted artifacts to UNVERIFIED/NOT_*/UNCONFIRMED and
  stamps `truthNote` + `canonicalEvidenceClass=None`.

**Residual concerns for owner (not patched — out of *.py-fix scope creep and
owner-review territory):**
- Hardcoded local "evidence" still asserted in-flight: KYC/AML/Sanctions
  "PASSED" literals (L1161–1170), escrow `status:"LOCKED"` + synthesized
  `blockNumber`/`anchorHash` (L1220–1227), `ach_result.status:"SUBMITTED"`
  default before any response (L1281–1284).
- Locally generated "bank documents" (TXT/PDF) and "black screen" PNGs are
  artefact fabrications by design — the W14 header acknowledges this.
- Unconditional final logs "ALL TRANSFERS COMPLETED SUCCESSFULLY" /
  "Total Transferred: $20,000,000" (L1997–2007) regardless of per-transfer
  outcome.
- Filename is meaningless at repo root; recommend rename/move to `Scripts/`
  or deletion — **owner decision** (W15-DEFAB-RESIDUAL already flagged).

## 5. Test results

- `pytest services/shared` — **151 passed** (140 pre-existing + 11 new in
  `test_payment_idempotency.py`: claim/finish lifecycle, duplicate,
  indeterminate, conflict, rejected-retry, cross-instance durability,
  runbook markers, Scripts-shim provenance, self-sufficient import).
- `pytest korenet_infrastructure/fabric/test_client_idempotency.py` —
  **15 passed** (NEW: guard-unavailable fail-closed, duplicate/indeterminate/
  conflict refusal before dispatch, acknowledged/rejected/indeterminate
  outcome classification across 8 gRPC codes, payment_id derivation).
- `py_compile` clean on all 7 touched files; `import payment_processors`
  verified; live smoke: `new_payment_guard()` resolves the shared module
  (`degraded: False`), Scripts shim and infra loader both land on
  `services/shared/payment_idempotency.py`.

## Receipts

| File | Change |
|---|---|
| `services/shared/payment_idempotency.py` | NEW — canonical PaymentGuard (promoted) |
| `Scripts/payment_idempotency.py` | REWRITTEN — 580-line impl → 54-line re-export shim |
| `korenet_infrastructure/payment/idempotency.py` | loader prefers shared module; Scripts = fallback only |
| `korenet_infrastructure/fabric/client.py` | `_mutating_call` claim→dispatch→finish on both settlement mutations; `idempotency_guard` injection field; gRPC outcome map |
| `services/external_integrations/providers/payment_processors.py` | 3 stubs → NOT_IMPLEMENTED fail-closed; razorpay refund wired to real call; volatile-key regex defect fixed |
| `services/shared/test_payment_idempotency.py` | NEW — 11 tests |
| `korenet_infrastructure/fabric/test_client_idempotency.py` | NEW — 15 tests |
| `Untitled-1.py` | read + documented; unchanged (owner review) |

No commits made. No BeneficiaryCredit minted. Money paths now fail closed on
guard-unavailable, duplicate, indeterminate, and conflict — and the two
fabric settlement mutations carry the same durable idempotency contract as
the Scripts executors, without the layering violation.
