# W11-SERVICES-INFRA — service-internal + infra-router dispatch surfaces

**Wave:** 11 · **Agent:** W11-SERVICES-INFRA · **Branch:** `fix/omega-portal-img` (uncommitted; assigned files only, no commits)
**Scope:** W10-FINAL-SWEEP W11 handoff rows — 5 `services/*/app.py` surfaces + 3 `korenet_infrastructure/api/` routers. Classify each as KoreNet-rail dispatch / provider call / non-dispatch; wire dispatch surfaces with the canonical claim→dispatch→finish guard; de-fabricate status claims; preserve gates and response contracts.

## Canonical guard used

- In-package helper: `korenet_infrastructure/payment/idempotency.py` (W10) → `new_payment_guard()` / `claim_or_none()` / `finish_leg()` / `STATUS_*` over `Scripts/payment_idempotency.py::PaymentGuard` (durable `(payment_id, instruction_hash)` JSONL store at `data/payment-idempotency.jsonl`).
- Semantics (identical to W9/W10): stable economic `payment_id` only — timestamps/UUIDs/correlation ids/nonces/signatures/LICK/run-batch-workflow ids never part of it; instruction mutation under a claimed id → `PaymentConflict` (fail closed); upstream 2xx→`acknowledged`, explicit 4xx→`rejected`, everything else→`indeterminate` (never auto-resubmit); guard unavailable or claim≠`proceed` → **not dispatched**.

---

## SERVICES — all classified NON-DISPATCH (no KoreNet rail call exists in these files)

### `services/benjii-prime/app.py` (2,532 lines) — NON-DISPATCH, skipped

FastAPI single-authority control plane. Every `@app.post` is an **inbound** route; there is no outbound KoreNet payment POST anywhere in the file.

| Surface | Legs | Verdict |
|---|---|---|
| `POST /api/v1/quest/validate-payment` (L2247) | 5-layer pre-execution **gate** via `payment_validator.PaymentValidator`; balance/route/bank/visibility providers deliberately uninjected → every layer fails → `execution_gate=BLOCKED` (fail-closed, L2280-2282 comment). Validation only, never dispatches. | NON-DISPATCH (gate) |
| `POST /api/v1/prime/orchestrate` (L1369) | SHADOW planner — commit/arm steps returned as `PROPOSED_AWAITING_CONFIRMATION` runbook proposals; docstring: "NEVER commits or arms". | NON-DISPATCH (proposal only) |
| `POST /api/v1/liquidity/activate` (L2138) | In-process `LiquidityEngine` computation + KoreID anchor. | NON-DISPATCH |
| `POST /api/v1/runtime/command` (L2441) | Policy→Approval→Break-Glass→Execute command bus (`benjii_prime_runtime`); state changes gated upstream of any rail. | NON-DISPATCH |
| Outbound calls | Azure Service Bus topic send, EventGrid publish, Teams webhook (notifications); `korenet_prime_client.py` urllib GET/register to Agent OS (`KORENET_PRIME_URL`). | Provider/notification, not rails |

### `services/inward-confirmation-ingestor/ici/app.py` (412 lines) — NON-DISPATCH, skipped

**Inbound** evidence ingestor, not a dispatcher. All POSTs are HMAC-authenticated (`X-Kore-Signature`, fail-closed `SecurityError`→401) receivers that *capture* bank-side evidence: MT900/910/199/299, camt.029/.052/.053/.054/.056, pacs.002, pain.002, MT940/942/950, MT012/019 system acks, bank-api statements. Evidence classes already truth-labelled by W4 (`ici/truth_labels.py` — never mints `beneficiary_credit`/`end_to_end`).

- `POST /api/v1/inward/gpi/poll` (L317) → `ici/gpi_tracker.py:51` `urllib.request.Request(url, method="GET")` — **provider READ** (SWIFT gpi tracker status poll), not payment dispatch. Out of scope.
- GET evidence endpoints return only captured records or 404 — already honest.

### `services/koretreasury-foundation/app.py` (420 lines) — NON-DISPATCH, skipped

Shadow-mode treasury control plane; module docstring: "It does NOT move money — it decides funding legality and produces plans/snapshots (shadow-mode)."

- `POST /reserves/{pool}/allocate|release` (L313-320): in-memory `ReserveManager` bookkeeping inside `TreasuryFoundationEngine` — internal pool state, no rail call.
- `POST /funding/plan`, `/funding/plan-entity` (L324-351): waterfall **planner** — produces a plan object, moves nothing.
- `POST /policies*`, `/entities`, `/accounts`, `/accounts/{kore_id}/balance`: policy/entity registry mutations.
- Only outbound: Azure Service Bus event publish (`_event_sink`). No HTTP client in file.

### `services/koretax/app.py` (484 lines) — NON-DISPATCH, skipped

Explicitly propose-only: "nothing moves value… the filing / remittance is a gated runbook-executor action (CONFIRM RUNBOOK EXECUTION + PNR preflight)."

- `POST /assessments/{id}/propose-filing` (L324) → state `FILING_PROPOSED` + `gatedExecution` block naming `RB-TAX-FILE-001`.
- `POST /certificates/{id}/propose-remittance` (L417) → `REMITTANCE_PROPOSED` + `RB-TAX-REMIT-001` gate.
- `POST .../filed`, `.../remitted`: record caller-supplied external references (`filing_reference`, `remittance_reference`) — honest bookkeeping of an off-platform act, gated by domain state machine.
- Zero outbound HTTP in file. Exact-Decimal money math only.

### `services/koreshadow/app.py` (219 lines) — NON-DISPATCH, skipped

Read-only shadow analytics q1–q12 over caller-supplied inputs: "moves NO money, mutates no state, and anchors produced artifacts with a KoreID content hash." Pure functions over `services/shared/shadow_extensions.py`; zero outbound calls, zero state mutation. Nothing to wire.

---

## INFRA ROUTERS

### `korenet_infrastructure/api/orchestrator_router.py` — **WIRED** (PaymentGuard on all dispatch proxies)

Pure `httpx` proxy (`korenet_upstream_proxy.proxy_to_korenet_api`) forwarding POSTs to KoreNet.API. Every endpoint except preflight is a state-changing dispatch that can move money upstream.

**Wiring added** (self-contained `_w11` block, L17-207):

- `_leg_identity(upstream_path, body)` → `(payment_id, instruction)`:
  - `payment_id = KIA:{endpoint-tag}:{stable-id}` when the body carries a caller-supplied stable reference (`uetr`, `paymentId`, `payment_id`, `transferId`, `settlementId`, `endToEndId`, `instructionId`, `koreId` — depth-limited recursive search); otherwise `KIA:{tag}:{sha256(path + sanitized instruction)[:24]}`.
  - `instruction = {rail: "korenet_api_proxy", upstream_path, method: POST, body: sanitized}`.
  - `_idem_sanitize` recursively drops volatile keys via normalized-key matcher (`_idem_is_volatile`: exact set + compound suffixes for timestamp/uuid/nonce/signature/idempotencykey/requestid/traceid/correlationid/runid/batchid/workflowid/expiresat/createdat/updatedat…). Deliberately does **not** substring-match short tokens — `candidate`/`update`/`validate` are economic fields and are preserved (verified by smoke test).
- `_guarded_proxy_post`: `new_payment_guard()` → `claim_or_none(channel="orchestrator_router")` → `proxy_to_korenet_api` → `finish_leg`.
  - Guard unavailable → **503 `IDEMPOTENCY_UNAVAILABLE`, not proxied** (fail closed, same posture as `rail_dispatcher`).
  - Claim `duplicate`/`indeterminate`/`claim_error` (incl. `PaymentConflict`) → **409 `IDEMPOTENT_*`**, not proxied.
  - Upstream `HTTPException`: 4xx → `rejected`, 5xx/other → `indeterminate`, then re-raised unchanged.
  - Upstream 2xx → `acknowledged`; a 2xx body with explicit `success: false` → `indeterminate` (ambiguous business outcome, never auto-resubmit).
  - Transport/other exception post-claim → `indeterminate` + re-raise.
- Response contract: success path returns the upstream response **untouched**; failures surface as the same `HTTPException` shape the proxy already produced for upstream ≥400.

**Endpoints wired (9):** `/orchestrator/global/release`, `/orchestrator/global/resync`, `/resync/integrate`, `/resync/seal`, `/resync/broadcast`, `/orchestrator/gfo777/force`, `/transfers/execute`, `/settlement/execute`, `/fleet/corridors/metrobank/handoff`.
**Left unguarded (1):** `/orchestrator/global/release/preflight` — read-only check, no dispatch.

Note: this is **edge idempotency** at the infra gateway; the upstream KoreNet.API handlers are expected to carry their own leg guards (different store keys by design, `channel="orchestrator_router"`).

### `korenet_infrastructure/api/sovereign_wiring_router.py` — **WIRED** (Vale liquidity route) + de-fabricated

Router delegates to `korenet_infrastructure/sovereign/*_stack` classes. Audit of reachable legs:

| Endpoint | Leg | Verdict |
|---|---|---|
| `POST /api/v1/sovereign-treasury-rails/vale/route` (L~185) | `route_vale_liquidity` → `_call_api_raw` POST `/api/bridge/vale/crypto-transfer` — **money-moving** (vault→Vale liquidity transfer) | **WIRED** |
| `POST .../nostro/hydrate` | `_call_api_raw` POST `/api/v1/nostro/hydrate` — upstream account-hydration, state-changing but **non-money** | SKIP (documented; optional future guard) |
| `POST .../settlement-queue/enqueue` | `PaymentSettlementQueueR241.create(status="QUEUED")` — internal queue record only, no transport | SKIP |
| nostro/vostro register, activate*, ledger/vault/wiring syncs | in-process orchestrator/stack state + event-bus publishes | SKIP |

**Wiring on `treasury_vale_route`:**
- `payment_id = VALE-ROUTE:{fromVaultId}:{normalized amount}:{currency}:{digest}` — stable economic identity only; `correlationId` excluded (volatile). Amount normalized via `Decimal(str(amount)).normalize()` so `100`/`1E+2` hash identically.
- `instruction = {rail: "vale_crypto_transfer", upstream_path, fromVaultId, amount, currency}`.
- Guard unavailable → 503; claim≠proceed → 409; exception post-claim → `indeterminate` + re-raise.
- **Honest outcome:** the stack collapses every upstream failure into `result.success=False` ("Vale API unreachable — routing intent recorded") and does not surface the HTTP status, so non-accept is conservatively `indeterminate` (4xx indistinguishable from transport failure — never auto-resubmit); upstream accept → `acknowledged`.
- **De-fabrication at this surface:** the stack returns outer `"success": ok or True` — **always True, including unreachable upstream** (`sovereign_treasury_rails_stack.py:243`). The handler now rewrites `res["success"]` to the real outcome and adds `dispatchOutcome` + `paymentId`. Residual: the stack's own return value (consumed by `activate_full_stack`/`stack_status`) still carries the fabricated flag — **outside assigned files, flagged for owner** (see Findings).

### `korenet_infrastructure/api/bank_onboarding_compat_router.py` — NON-DISPATCH + one de-fabrication

Zero outbound HTTP — all routes read/write the in-memory `bank_onboarding_compat_store` (.NET-parity compat shim). No payment rail exists here (`open_banking_payment_initiation` already returns honest `bankDispatched: False`; `open_banking_payment_status` already fails closed 404 — prior-wave fixes confirmed intact).

**De-fabricated:** `admin_treasury_link_account` (L~411) asserted `"apoState": "SPENDABLE"` + `"pipeline": "VISIBLE->DEPENDABLE->AVAILABLE->SPENDABLE"` with zero bank evidence. Now `"apoState": "PENDING_VERIFICATION"`, `"pipeline": "NOT_EVIDENCED"` + explanatory note — mirrors the established honest pattern already in `bank_registration_link_treasury` (L~899). `treasuryLinked: True` retained (means "link record exists"; asserted by `tests/test_bank_onboarding_compat_routes.py:127`).

**Residual compat-stub fabrications — documented, NOT changed** (.NET-parity contract; non-money; owner decision): `enhanced_lick_verify`/`verify-all` return `valid: True`/`allValid: True` unconditionally (no signature check performed); `uv/run*` return all-`pass` results; `validate-compliance` returns `PASS`; `monitoring/pipeline` returns `HEALTHY`. Recommend a future truth pass if these surfaces are ever exposed beyond compat.

---

## Validation / receipts

- `python -m py_compile` — all 8 assigned files clean (5 services unchanged-but-verified + 3 routers touched).
- `python -m pytest tests/test_bank_onboarding_compat_routes.py -q` — **7 passed**.
- Smoke test: `_leg_identity`/`_vale_leg_identity` produce stable ids; volatile-only body diffs hash identically; economic mutation under same stable id yields same `payment_id` + different instruction (→ `PaymentConflict`); `new_payment_guard()` loads durable store (`data/payment-idempotency.jsonl`).
- No `BeneficiaryCredit`/`EndToEndCompletion` evidence minted anywhere; no gates weakened; no commits made.

## Files changed

| File | Change |
|---|---|
| `korenet_infrastructure/api/orchestrator_router.py` | +~190 lines: `_idem` import, volatile-key sanitizer, `_leg_identity`, `_guarded_proxy_post`; 9 endpoints switched `_proxy_post`→`_guarded_proxy_post`; preflight unchanged |
| `korenet_infrastructure/api/sovereign_wiring_router.py` | +~140 lines: `_idem`/`hashlib`/`Decimal` imports, `_norm_amount`, `_vale_leg_identity`, guarded `treasury_vale_route` with honest `success`/`dispatchOutcome`/`paymentId` |
| `korenet_infrastructure/api/bank_onboarding_compat_router.py` | `admin_treasury_link_account`: `apoState` SPENDABLE→PENDING_VERIFICATION, `pipeline`→NOT_EVIDENCED + note |
| `docs/omega-master-directive/fleet/W11-SERVICES-INFRA.md` | this report |

## Findings for owner / next wave

1. `korenet_infrastructure/sovereign/sovereign_treasury_rails_stack.py:243` — `route_vale_liquidity` still returns fabricated `"success": ok or True` to internal callers (`activate_full_stack`, `stack_status`). Router surface is corrected; the stack itself needs the same fix (not an assigned file).
2. `sovereign_wiring_router` `nostro/hydrate` POSTs upstream `/api/v1/nostro/hydrate` unguarded — state-changing account hydration, non-money; candidate for guard if doctrine extends to account-state legs.
3. `bank_onboarding_compat_router` residual stub-truth items listed above (LICK verify, UV run, compliance PASS) — compat contract vs truth doctrine is an owner call.
4. Services `benjii-prime`, `ici`, `koretreasury-foundation`, `koretax`, `koreshadow` require **no** PaymentGuard wiring — verified zero KoreNet-rail dispatch in each.
