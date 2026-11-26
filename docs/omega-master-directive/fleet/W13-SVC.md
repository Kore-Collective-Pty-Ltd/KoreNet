# W13-SVC — services + korenet_infrastructure dispatch-semantics review

**Wave:** 13 · **Agent:** W13-SVC · **Branch:** `fix/omega-portal-img` (working-tree only — no commits made)
**Scope:** the 33 files flagged by W12-FINAL-AUDIT §"Service/infra review" — 22 under `services/` + 11 under `korenet_infrastructure/` (STRONG entries at `W12-UNWIRED-MONEY-DISPATCHERS.txt` lines 827–832 & 848–868; FILEWIDE entries at lines 1045–1049 & 1055).

## Verdict up front

**Zero files required wiring. No code was changed.** Every flagged file is either (b) a third-party provider call outside KoreNet truth scope, or (c) an inbound route handler / test / read-only or evidence client whose outbound calls never reach a KoreNet money rail without already passing through a guarded layer. The single real KoreNet-rail dispatch surface in the set — `korenet_infrastructure/api/rails_router.py` → `RailDispatcher.dispatch_payment` — is **already wired** with the canonical durable idempotency claim (W10-INFRA-ORCH, `rail_dispatcher.py:1017–1092`). Wiring `PaymentGuard` a second time at the router layer would be a false wiring.

Classification key: **(a)** KoreNet-rail money dispatch → wire `payment_idempotency`/`PaymentGuard`; **(b)** third-party provider → document only; **(c)** inbound handler / non-dispatch → document.

## korenet_infrastructure/ (11 files)

| File | Class | Evidence | Action |
|---|---|---|---|
| `api/bank_onboarding_compat_router.py` | (c) | 1049 lines; only `@*.post` FastAPI route decorators (onboard/intake/vault-pairing/bank-registration). Zero outbound HTTP primitives in-file; handlers call `bank_onboarding_compat_store` + `sovereign_compat_helpers`. State changes are onboarding/registration, no funds movement. | Documented. No dispatch surface. |
| `api/quest_hyperledger_router.py` | (c) | 202 lines; `POST /convert`, `POST /settlement-slip` route handlers over `quest_hyperledger_quantum` (pure compute — grep: no requests/httpx/urlopen/subprocess). | Documented. |
| `bridges/life_bridge/finality_bridge.py` | (c) | Outbound `urllib.request.urlopen` via `_call()` to PaymentFinality `/api/payment/*` — but these are **finality-state projections** (`initiate` → `instruction-accepted` → `interbank-settled`), not funds dispatch. Docstring states every call is already idempotent (read-current-state-first, only missing transitions attempted) and fail-visible via `emit_error_event`. | Documented. Already idempotent by design; not a rail. |
| `middleware/auth_middleware.py` | (c) | 746 lines; the `.post("/api/v1/payments"...)` hits are FastAPI `Depends` examples inside docstrings. No outbound dispatch. | Documented. |
| `services/fnb_bank_evidence_client.py` | (c) | `requests.get/post` → `{KORENET_API_URL}/api/bank-documentation/*`, `/api/payments/v1/{uetr}/{pop,deposit-slip,wire-confirmation,mt103-confirmation}`, `/api/bankconnector/*`. All targets are **evidence/document generation** endpoints (proof-of-payment, deposit slip, MT103 confirmation) — no settle/transfer/dispatch endpoint. Sole caller: `services/fnb_299m_bank_evidence_collector.py`. | Documented. Evidence-retrieval client, not a dispatcher. |
| `sovereign/emergency_payroll_crm.py` | (c) + note | `_http_post` → CRM payroll API (`crm.korenet.cloud`): `GET /api/payroll` roster reads, `POST /api/payroll/cards/provision` (KoreOne card provisioning, `amount_usd` param), `POST /api/payroll/*/sync-settlement` (promotes `crm_payments` rows to SETTLED **from orchestration/recon evidence**), emergency-case sync. This is CRM record/card sync, not a settlement rail — no `/v1/payments/settle` or `/api/transfer/*` target. `subprocess.run` calls are secret-resolution (kubectl/az), not dispatch. | Documented. **Follow-up note for payroll owner:** `provision_koreone_cards(amount_usd=5_000_000)` and the sync-settlement status promotion are money-adjacent CRM writes worth a dedicated truth review — but they are not PaymentGuard-shaped rail dispatches. |
| `api/bank_connector_router.py` | (c) | FILEWIDE. Only route decorators (`/{bank_code}/documents/*`, statement-extract); delegates to `bank_documentation_service`/`bank_documentation_router` — document generation, not funds dispatch. | Documented. |
| `api/rails_router.py` | (c) — **already wired at dispatch layer** | STRONG-flagged but is an **inbound** FastAPI router. `POST /rtgs|/pasa|/swift` → `_dispatch_or_fail` → `RailDispatcher.dispatch_payment`, which performs the durable claim→dispatch→finish via `korenet_infrastructure/payment/idempotency.py` (`rail_dispatcher.py:1017–1092`: stable `RDP:{uetr\|kore_id}`/economic-hash identity, fail-closed on guard unavailability, `finish_leg` acknowledged/rejected/indeterminate). `/pacs008/generate` + `/mt199/generate` are message *generation* (explicitly fail-closed, `bankAck:""` — no fabricated ack). `/iban-transfer` proxies upstream via `korenet_upstream_proxy`. | Documented. No router-layer guard needed — would double-claim. |
| `api/settlement_roots_router.py` | (c) | FILEWIDE. Inbound FastAPI routes (`/payments`, `/payments/{id}/submit|authorize|settled|reconcile`, route evidence/approve) over the `settlement_roots` package — in-package model/outbox engine; only outbound primitive is `outbox.py` Teams `sender.post` (ops notifications) and Service Bus outbox. No funds HTTP dispatch. | Documented. |
| `korenet_mtls_config.py` | (c) | FILEWIDE. mTLS session/cert **factory** (`KoreNetMtlsCertificateManager.get_session`); the `session.post` at :528 is inside a docstring usage example. `subprocess.run` at :816 is openssl/cert generation. Provides sessions; dispatches nothing itself. | Documented. Consumers of these sessions own their own guard posture. |
| `uetr_search.py` | (c) | `httpx` use: `POST {EVENT_BUS_ENDPOINT}/publish` (event publish), `GET {bank-api}/api/v1/transfers/track?uetr=` (**read-only** tracking fallback), `GET {GRAPH_API}/correlations/uetr/`. Search/observability surface. | Documented. |

## services/ (22 files)

| File | Class | Evidence | Action |
|---|---|---|---|
| `banking-portal/escrow_smartcontract.py` | (c) | Flask blueprint — **inbound** handlers (`/api/escrow*`, `/api/flashmint*`, `/api/loans*`). `integration.post` → in-cluster `smart-contracts` service via `IntegrationClient` (signed envelope). Routes already gated `@enforce_omega_full("LICK","PNR","ARMING","SENTINEL")` — stricter than PaymentGuard. Actual escrow execution + idempotency is server-side in the smart-contracts service. | Documented. No client-side guard applicable. |
| `banking-portal/tests/test_employee_kyc.py` | (c) | pytest; all dispatch is `module.app.test_client().post(...)` against the Flask app in-process. | Documented. Test surface. |
| `crm-portal/banking_review.py` | (c) | `BankingReviewClient.request()` POSTs `/api/banking/transfers` + `/api/banking/insurance/record-assessment` — but the module docstring states *"human maker-checker reviews, never payment execution"* and `create()` **asserts `financialExecution is False`** and `status == "pending_checker"`. Review-request API, not a rail. | Documented. Explicitly non-execution. |
| `crm-portal/operational_forms.py` | (c) | Flask routes only (`/api/admin-forms/*`); no outbound HTTP primitives. | Documented. |
| `external_integrations/providers/payment_processors.py` | **(b)** | `aiohttp.ClientSession.post` → **third-party processor APIs**: Razorpay, Stripe, Paystack, Flutterwave, VertoFX (`api_base` literals at :30–74). Real money movement at external providers — outside KoreNet rail truth scope per wave brief. | Documented as (b). Defer to provider-integration track; PaymentGuard semantics don't map to Stripe/Paystack idempotency models. |
| `elite-bank/app.py` | (c) | FILEWIDE. Flask portal; `_api.post/get/delete` → `API_BASE_URL` = `KORENET_API_URL` (KoreNet.API server-side owns dispatch). Notable passthrough: `POST /api/liquidity/execute` → `/elite/liquidity/execute` forwards caller `idempotency_key` (or fresh UUID) + correlation_id — honest proxy, no local status fabrication observed. `requests.get` calls fetch integration-pack metadata (read-only). | Documented. Inbound proxy; upstream owns guard. |
| `fnb-agent-node/tests/test_fnb_rtn.py` | (c) | pytest; `urllib.request.urlopen` monkeypatched; RTN (return) message handling tests. | Documented. |
| `fnb-edge/tests/test_fnb_edge.py` | (c) | pytest; `TestClient(edge_app.app)` + `httpx.MockTransport` — mocked upstreams. | Documented. |
| `fnb-qa-harness/tests/test_fnb_qa_api.py` | (c) | pytest; `TestClient` + `httpx.MockTransport` against `api.p.fnb.co.za` mock. | Documented. |
| `korebank-ledger/test_api.py` | (c) | FastAPI `TestClient` in-process tests (ledgers/journals/payments state machine). | Documented. |
| `korecustody/test_api.py` | (c) | FastAPI `TestClient` tests (asset verify, account activate, debit/holdings). | Documented. |
| `korefees/test_api.py` | (c) | FastAPI `TestClient` tests (fee schedules publish). | Documented. |
| `korepay/test_api.py` | (c) | FastAPI `TestClient` tests (`/api/v1/payments/*` validate/approve/propose-settlement state machine — in-process app). | Documented. |
| `koreshadow/app.py` | (c) | FastAPI inbound; q1–q12 endpoints are pure `shadow_extensions` analytics (aggregation, projection, recon, aging, LCR, corridor concentration). Zero outbound HTTP in file or in `services/shared/shadow_extensions.py`. | Documented. Shadow/analytics surface. |
| `koretreasury/test_api.py` | (c) | FastAPI `TestClient` tests (accounts credit/debit, treasury-mirror snapshot). | Documented. |
| `omega10/settlement-intelligence/app.py` | (c) | FastAPI inbound (sie report/scores/forecast/analyze). Outbound only via `sie/upstream.py` — **GET-only** reads of `/api/v1/korenet/settlement/{totals,pending,reconciliation/summary,exceptions/summary,sla/status}` — plus `EventPublisher` (Service Bus events). No money POST. | Documented. Read-only observability. |
| `omega30/settlement-risk-intelligence/setrisk/app.py` | (c) | FastAPI inbound (`/api/v1/settlement-risk/{analyze,report,obligations}`). `setrisk/upstream.py` is GET-only (`/api/v1/settlement/snapshot`); obligations POST writes risk records in-package, not a rail. | Documented. |
| `quantum-v13-router/main.py` | (c) | `POST /api/v13/settle` docstring: *"Record a **simulated** settlement. Idempotent on the instruction payload."* Runs in-process `QuantumRouter` engine; outbound = `_emit` event-bus publish + ServiceBusClient init only. No rail call. `/api/v13/quote` is explicitly a throwaway dry-run. | Documented. Simulation surface — honest labelling already present. |
| `quantum-v13-router/tests/test_quantum_v13_smoke.py` | (c) | pytest `client.post` against TestClient. | Documented. |
| `quest-console/app.py` | (c) | Flask console; `/api/convert` returns `"label": "INDICATIVE - NOT AN EXECUTABLE QUOTE"`; `/api/settlement-slip` returns `status: "DRAFT_NOT_SUBMITTED"` + disclaimer — honest non-dispatch drafting. Outbound = `benjii_eventbus` publish only. | Documented. Already truth-labelled. |
| `quest-console/tests/test_app.py` | (c) | pytest `client.post` against TestClient. | Documented. |
| `tier-one-trading/test_app.py` | (c) | pytest `client.post` against `create_app()` TestClient (proposals/orchestration endpoints). | Documented. |

## Tally

- **(a) wired this wave:** 0 — no confirmed unwired KoreNet-rail money dispatcher in the assigned set.
- **(b) third-party documented:** 1 — `services/external_integrations/providers/payment_processors.py`.
- **(c) inbound / non-dispatch documented:** 32.
- **Already-guarded dispatch surface noted:** `korenet_infrastructure/api/rails_router.py` → `RailDispatcher.dispatch_payment` carries the canonical durable idempotency claim (`korenet_infrastructure/payment/idempotency.py`, `rail_dispatcher.py:1017–1092`) — verified in source, no change needed.

## Receipts

- Method: per-file grep for `requests.*|httpx|urllib|urlopen|aiohttp|session.post|subprocess|grpc` + read of every dispatch site and its call targets; traced `integration_registry.py`, `rail_dispatcher.py`, `sie/upstream.py`, `setrisk/upstream.py`, `settlement_roots/`, `shadow_extensions.py`, `benjii_eventbus.py` for hidden outbound paths.
- **No files edited → nothing to `py_compile`; no tests run (no code delta).** `services/shared/` pytest baseline (140 passed) unaffected.
- No commits made. Gates preserved; no `BeneficiaryCredit`/`EndToEndCompletion` evidence minted; no asserted statuses changed (none found in these files — the flagged literals live in the root `execute_*` population, not here).

## Deferrals / handoff notes

1. `services/external_integrations/providers/payment_processors.py` — third-party payout surface (Stripe/Paystack/Flutterwave/Razorpay/VertoFX). If the platform ever routes KoreNet truth through these, it needs a provider-adapter guard, not `payment_idempotency` verbatim. Recommend a dedicated provider-dispatch review.
2. `korenet_infrastructure/sovereign/emergency_payroll_crm.py` — `provision_koreone_cards(amount_usd=…)` and `sync_payroll_payment_status` (CRM-side SETTLED promotion) are money-adjacent CRM writes outside PaymentGuard scope; flag to the payroll/runbook owner for a truth-semantics review.
3. `services/banking-portal/escrow_smartcontract.py` — escrow release correctness/idempotency lives in the `smart-contracts` service (in-cluster). If that service lacks durable idempotency, it is the place to wire — not this Flask surface.
4. `services/elite-bank/app.py` `/api/liquidity/execute` proxies to `/elite/liquidity/execute` with caller-supplied `idempotency_key` passthrough — verify the KoreNet.API handler honours it (server-side, out of this wave's file scope).
