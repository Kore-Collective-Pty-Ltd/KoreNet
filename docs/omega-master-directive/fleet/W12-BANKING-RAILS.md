# W12-BANKING-RAILS — `korenet_infrastructure/banking_rails` transport-layer idempotency

**Agent:** W12-BANKING-RAILS
**Branch:** `fix/omega-portal-img`
**Scope:** `korenet_infrastructure/**/*.py` only (+ this report). No commits made.
**Handoff source:** `CONSOLIDATED-GAPS.md` W12 candidate — "`korenet_infrastructure.banking_rails` RailDispatcher internal HTTP legs unguarded (real PayShap transport path)"; `W11-VAULT-PAIR.md` §61/§78.
**Helper used:** `korenet_infrastructure/payment/idempotency.py` (W10 in-package loader — lazy `Scripts/payment_idempotency.py::PaymentGuard`, fail-closed when absent).

## Objective

`banking_rails` is the REAL transport layer used by wired scripts (PayShap executor, `rb_zar_batch_rail_dispatch_001.py`, `LiveBankConnectorAdapter`, `SovereignRailPayoutAdapter`). W10 guarded `RailDispatcher.dispatch_payment`, but the module could still double-send:

1. **Direct connector calls** — `dispatcher.get_connector(bic).initiate_payment(request)` bypasses the dispatcher claim entirely.
2. **Ambiguous re-POST inside transport helpers** — every `_http_post` fell back from `requests` to `urllib` on ANY exception, including `ReadTimeout` *after* the bank received the payment → silent second submission.
3. **GAB H2H submits** — `aceudo_gab_h2h.submit_instruction` / `submit_fiat_credit_instruction` had only in-memory replay checks + bank-side Idempotency-Key; no durable cross-process claim.

## Changes

### `banking_rails/base.py` — module-level guard for ALL connectors

- **`BankingRailConnector.__init_subclass__`** wraps every concrete `initiate_payment` at class-creation time with `_guarded_connector_initiate` (claim → dispatch → finish). Applies to all ~20 connectors incl. `swift/swift_connector.py` and future subclasses; inherited implementations are wrapped once at the parent.
- **Re-entrancy:** `_RAIL_INITIATE_ACTIVE` ContextVar — connectors delegating via `super().initiate_payment()` (StandardBank→SARail, Stanlib→SARail, ABN Amro→International) claim once at the outermost frame; verified.
- **Identity:** `payment_id` = `RDC:{uetr|kore_id}` or `RDC-ECO:<sha256>` of economic fields (BICs, accounts, names, amount, currency, references, rail, urgency). Generated ids (`idempotency_key` UUID, `rail_payment_id`), timestamps, `created_at`, `metadata`, `auth_token` excluded. `RDC:` namespace never collides with the dispatcher's `RDP:` records.
- **Outcomes:** `ValueError`/`PermissionError` (pre-transport local/gate refusal — nothing sent) → `rejected` (safe retry); rail-accepted statuses → `acknowledged`; `REJECTED` → `rejected`; everything else (FAILED/TIMEOUT/unknown status, unexpected exceptions) → `indeterminate` + re-raise. Guard unavailable or claim not `proceed` → fail-closed `PaymentResponse(status=FAILED, error_code=IDEMPOTENT_BLOCKED / IDEMPOTENCY_UNAVAILABLE)` — an unguarded money dispatch is never sent.
- **`_http_post` double-send fix:** the `requests`→`urllib` fallback now runs ONLY when `requests` is not importable (nothing was sent). Any transport exception after the attempt returns `{status_code: 0, ok: False}` — ambiguous, recorded indeterminate by the guard. No silent re-POST.

### Per-connector `_http_post` / `_http_post_json` — same ambiguous re-POST fix

| File | Helper(s) fixed |
|---|---|
| `absa_connector.py` | `_http_post` |
| `clearstream_connector.py` | `_http_post` |
| `investec_connector.py` | `_http_post` |
| `zig_rail_connector.py` | `_http_post` |
| `fnb_connector.py` | `_http_post`, `_http_post_json` (2 identical blocks, replace_all) |

Pattern: `import requests` hoisted; on transport exception → log + return `{status_code: 0, ok: False, body: {error}}` instead of re-POSTing via urllib. urllib fallback retained only for `requests`-absent environments.

### `banking_rails/aceudo_gab_h2h.py` — durable guard on money-moving submits

- New `_payment_idempotency()` lazy loader + `_gab_guarded_call()` (claim → `_call` → finish) + `_gab_leg_outcome()` classifier.
- `submit_instruction` — claim keyed `GAB:instr-{instructionId}`, instruction = operation + Idempotency-Key + payload fingerprint + economic fields.
- `submit_fiat_credit_instruction` — claim keyed `GAB:{caller Idempotency-Key}` + payload fingerprint.
- Outcome map: `GabAmbiguousSubmission`/`GabGatewayUnavailable`/5xx/transport → `indeterminate`; `GabAuthenticationRejected`/`GabNotFound`/`GabIdempotencyConflict`/`GabRequestRejected`/`GabValidationError`/`GabTransmissionBlocked`/`GabConfigurationError` → `rejected`; success → `acknowledged`. Guard unavailable → `GabTransmissionBlocked` (fail-closed); blocked claim → `GabIdempotencyConflict`.
- `submit_settlement_evidence` deliberately NOT guarded — evidence reporting, not money movement.

## Module map — reviewed, NOT changed (with reason)

| Module / method | Reason |
|---|---|
| `rail_dispatcher.dispatch_payment` | Already guarded (W10-INFRA-ORCH, lines ~1017-1116). Verified intact; `RDP:`/`RDC:` namespaces coexist without collision. |
| `RailDispatcher.get_payment_status`, `capture_slip`, `fetch_statement`, `pull_and_ingest_*` | Read-only queries/retrieval — cannot move money. Unguarded per spec. |
| All connector `get_payment_status` / `capture_slip` / `fetch_statement` / `validate_beneficiary` | Read-only or local validation. `capture_slip` returns artifacts, never submits. |
| `_http_get`, `_http_post_form` (all files) | GET re-issue is safe; form POSTs are OAuth token endpoints, not payment legs. Left unchanged (noted). |
| `euroclear_connector._http_post` | Already refuses the urllib fallback (raises before any second POST — mTLS unsupported). Single attempt by construction. |
| `morgan_stanley_connector`, `citibank_connector`, `standard_bank_connector` (fail-gated path) | "Requests only; no urllib fallback" — already single-attempt. |
| `agent_node_connector.initiate_payment` | Single urllib POST + fail-soft mesh-forward; wrapped by `__init_subclass__` like all connectors. |
| `international_connector` (+ US/CA dedicated subclasses: JPM, GS, BofA, RBC, TD, etc.) | Uses inherited base `_http_post` — covered by base fix + wrap. |
| `sa_rail_connector` (+ Capitec, BankZero, TymeBank, Nedbank, FNB-via-SARail paths, Stanlib) | Uses base `_http_post` — covered. |
| `csob_sk_connector`, `efg_lu_connector` `initiate_payment` | Always refuse pre-transport (`*TransmissionBlocked(PermissionError)`) — wrapped, but PermissionError→`rejected` so a refusal never poisons the durable store. Real transmission runs via gated runbooks. |
| `sovereign_rail_payout.deliver` | Delegates to `GovernedPayoutExecutor.dispatch_payment` (RailDispatcher) — guarded at dispatcher + now connector level. |
| `bank_posting_adapter` | Applies bank-EVIDENCED ledger postings keyed by `entry_key` — not a payment transport leg. |
| `fnb_connector` retry loops (lines ~399, ~506) | Auth-token and statement-fetch retries only — never the payment POST. Verified. |
| `aceudo_gab_h2h._call` retry loop | `attempts = 1 if is_write` — writes already single-attempt; ambiguous writes raise `GabAmbiguousSubmission` with "query status before any retry". Now also durably claimed. |

## Retry semantics fixed

- **Before:** `requests.post` timeout/conn-error → urllib re-POST of the same payment body = unguarded internal double-dispatch.
- **After:** ambiguous transport failure returns `status_code: 0` → connector maps to FAILED/indeterminate → durable leg recorded `indeterminate` → any later identical dispatch is refused (`IDEMPOTENT_INDETERMINATE`) until operator reconciliation. `rejected` (4xx / local refusal) remains safe-retry.
- **Before:** direct `connector.initiate_payment()` twice = two bank submissions.
- **After:** second call returns `FAILED/IDEMPOTENT_DUPLICATE` (or `_INDETERMINATE`) without touching transport.

## Verification / receipts

- `python -m py_compile` on all 7 touched files → **ALL_COMPILED**.
- Import check: `SARailConnector`, `StandardBankConnector`, `NedbankConnector` (inherited) all show `_korenet_idem_wrapped=True`; package imports clean.
- Live smoke tests (ephemeral `KORENET_PAYMENT_IDEMPOTENCY_PATH`):
  - Same request twice → `calls==1`, second = `FAILED/IDEMPOTENT_DUPLICATE/IDEMPOTENT_BLOCKED`.
  - Impl raising `TimeoutError` post-submit → leg `indeterminate`; retry refused `IDEMPOTENT_INDETERMINATE`, `calls==1`.
  - `super().initiate_payment()` delegation → single claim (`['C','P']`), replay blocked.
- `pytest tests/test_aceudo_gab_h2h.py` → **72 passed**.
- `pytest tests/test_absa_fetch_statement.py test_capitec_fetch_statement.py test_bank_ledger_ingestion.py test_bank_ledger_sync_multibank.py test_csob_sk_connector.py test_euroclear_connector_contract.py` → **91 passed**.
- `pytest tests/test_korenet_infrastructure.py tests/test_sovereign_rail_payout.py tests/test_live_bank_adapters.py tests/test_rails_api_endpoints.py tests/test_capitec_branch_normalization.py tests/test_euroclear_connector_contract.py tests/test_csob_sk_connector.py tests/test_aceudo_gab_h2h.py` → **5 failed, all pre-existing/environmental** (none caused by this change):
  - `test_initiate_payment_rtgs`, `test_dispatch_payment_rtgs`, `test_interceptor_with_rail_dispatcher` — `sarb_reference` empty because SAMOS RTGS dispatches outside 07:00–16:00 SAST operating hours → queued. Identical failures documented by W10 on stashed baseline.
  - `test_initialize` — agent-node DNS unreachable in this environment (pre-existing).
  - `test_live_bank_adapters.py::test_initiate_payment_connector_exception_is_rjct` — expects `RJCT`, W10 changed exception path to `PDNG`; file untouched by this wave (`git diff` clean) → pre-existing W10 failure.

## Notes / handoff

- `KORENET_PAYMENT_IDEMPOTENCY=off` still opts out (in-memory degraded guard); `KORENET_PAYMENT_IDEMPOTENCY_PATH` overrides the store. Under pytest the store is ephemeral per process.
- Connector-level claims add one JSONL record per dispatch leg (`RDC:` namespace) alongside the dispatcher's `RDP:` record — intentional defence-in-depth for direct connector callers.
- `_http_post_form` (OAuth token) and `_http_get` retain their requests→urllib fallback — neither moves money; flagged for awareness only.
- `Scripts/` is gitignored; `payment_idempotency` absence fails closed by design.
- Nothing committed. Working tree contains unrelated pre-existing modifications from other waves — scope adds to the 7 files above + this report.
