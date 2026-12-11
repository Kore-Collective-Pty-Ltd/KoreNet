# W15-VAULT-RELEASE — Final Guard- Coverage Pass on the W12 Unwired-Money Residual

**Wave:** 15 · **Agent:** W15-VAULT-RELEASE · **Branch:** `fix/omega-portal-img`
**Scope:** the ~60-file residual of `W12-UNWIRED-MONEY-DISPATCHERS.txt` left
unguarded after W14-CLOSING-AUDIT (§guard-coverage: "~5–10 live-dispatch files
needing a final review pass", standout `vault_sync_and_release_operations.py`).

**Method:** re-ran `.w14tmp/check_unwired_list.py` (authoritative residual:
1,046 listed → 986 wired / 60 unwired at W14 audit; 987/59 at wave start after
`emergency_payroll_crm.py` gained markers), then re-classified every residual
file by reading its actual dispatch surface — live HTTP/subprocess/kubectl
dispatch vs read-only/commented-out/provisioning/test.

**Result:** 16 files wired (12 root scripts via the canonical `_w12_post` /
`_w12_guarded_run` block, 1 in-package bridge via
`korenet_infrastructure.payment.idempotency`, 1 service adapter, 1 external
payment-processor provider, 1 router documented as downstream-guarded).
44 files documented as genuine non-dispatch. Guard coverage of the enumerated
unwired-money list is now **1,002 / 1,046 = 95.8%**; every remaining unwired
file is a documented non-money-dispatch (read-only, commented-out dead code,
provisioning/onboarding records, test, or analytics/simulation).

---

## 1. Files WIRED this wave

### 1a. Root scripts — canonical `_w12_post` / `_w12_guarded_run` block injected
(block verbatim from exemplar `Untitled-1.py` / `execute_kore_fnb_vault_grpc.py`;
`Scripts/payment_idempotency.py::PaymentGuard` claim→dispatch→finish;
volatile-field-stripped stable payment_id per endpoint+call-site+instruction)

| File | Live dispatches guarded | Notes |
|---|---|---|
| `vault_sync_and_release_operations.py` | 6 `requests.post` → `_w12_post`: `/api/ledger/merge-deposited-to-common`, `/api/vault/{id}/release-funds` (×3 sub-vaults), `/api/vault/master-sync`, `/api/vault/pairing/{id}/release`, `/api/vault/force-release`, `/api/vault/pairing/{id}/reinstate` | **The W14 standout.** Vault release + force-release are money movement; now claim→dispatch→finish per call site. Status strings were already honest (`RELEASE_UNCONFIRMED`/`NOT_EVIDENCED`); no release-success assertion added. GET `/api/vault/pairings` left unguarded (read-only). |
| `fix_outstanding_ledger_cascading.py` | `api_post()` choke → `_w12_post`: `/api/v1/gfo/broadcast-verify`, `/api/orchestration/execute`, `/api/v1/gfo/replay`, `/api/v1/gfo/visibility-repair`, `/api/ledger/reconcile`, `/api/settlement/create`, `/api/PasaBridge/submit/SAMOS_RTGS` | Single HTTP choke point; all settlement/ledger/PASA legs now guarded. |
| `global_deal_realignment.py` | 4 `self.session.post` → `_w12_session_post`: `/api/v1/gpi/rebuild-uetr`, `/api/v1/gpi/sync`, `/api/v1/customer/visibility/update`, `/api/v1/ull/broadcast` | requests.Session preserved via `_session=` kwarg. |
| `deploy_nostro_accounts_global.py` | 2 `session.post` → `_w12_session_post`: `/api/institutional/vaults/{id}/nostro/assign`, `/api/settlement/routing/deploy` | Nostro assignment + settlement routing deploy. |
| `retrieve_all_accounts_vaults_bank_api_sovereign_stack.py` | generic `_req` POST branch → `_w12_post`: `/api/v1/ledger/sync` (×9 sites), `/api/v1/ull/broadcast` (+`/settlement`, `/perpetual`), `/api/v1/kip/resync`, `/api/v1/nostro/hydrate`, `/api/v1/transfers/complete`, `/api/v1/orchestration/resync`, `/api/v1/governance/seal`, `/api/v1/closing/last-mile`, `/api/v1/banking/slips/request`, `/api/v1/monitoring/*`, `/api/v1/restrictions/import-global`, auth/godmode/sovereignty asserts | One choke covers ~40 POST call sites; GETs unguarded. |
| `retrieve_metrobank_500m_chf_bank_docs_kip_resync_gfo36_sovereign.py` | 3 posts → `_w12_post`: `_execute_request` non-GET branch, BankBridge doc POST retry loop, GFO-36 operations loop `session.post` → `_w12_post(_session=session)` | KIP compute-hash/ledger-snapshot/ull-sync + BankBridge submits on the 500M CHF nostro resync. |
| `get-hamilton-mt103-trace.py` | 1 `requests.post` → `_w12_post` (mock-trace generation endpoint) | Trace GETs unguarded; the single POST now claimed. |
| `create-operational-vault.py` | 4 `requests.post` → `_w12_post`: `/api/vault/paylockx`, `/api/vault/{id}/issue-card` (×2), `/api/vault/{id}/pair-wallet` | Vault + card issuance against vault funds. |
| `create_abn_amro_sovereign_vault_400b_eur.py` | 3 kubectl-exec money dispatches → new `run_kubectl_money_command` wrapping `_w12_guarded_run` (claim on `subprocess:<site>` + stable instruction = payload): in-pod `python3 -c` POSTs to `/api/vault/create` (400B EUR vault), `/api/escrow/create` (100B EUR government escrow), `/api/vault/sync-master` | Dispatch is kubectl-exec, not local HTTP — guarded at the subprocess boundary. JWT-gen/pod-get kubectl calls left unguarded (non-money). |
| `create_hsbc_hk_50b_vault.py` | 3 `requests.post` → `_w12_post`: `/api/vault/create-institutional`, `/api/bridge/initialize-boc-vale`, `/api/vault/sync-master` | |
| `create_strategic5_sovereign_vault_investec.py` | 5 `requests.post` → `_w12_post`: vault-create endpoint loop, `/api/BankRegistration/register-bank-account`, `/api/v1/admin/vault/{id}/pair-account`, `/api/vault/master-sync`, `/api/escrow/create-joint-escrow` | |
| `create_wells_fargo_100b_institutional_vault_comprehensive.py` | `self.session.post` inside `_make_api_request` choke → `_w12_session_post`: covers `/api/vault/institutional/create`, `/pair-account`, `/api/escrow/create`, **`/api/escrow/fund`**, `/api/vault/sync-initialize`, `/api/vault/register-bank`, `/api/ull/broadcast` | Single wrapper guards all 7 money-adjacent calls incl. escrow funding. |

### 1b. `korenet_infrastructure` (in-package guard: `korenet_infrastructure.payment.idempotency`)

| File | Verdict | Detail |
|---|---|---|
| `korenet_infrastructure/bridges/life_bridge/finality_bridge.py` | **WIRED** | `_call()` now claims before every POST to the PaymentFinality boundary (`/api/payment/initiate`, `/{koreId}/instruction-accepted`, `/{koreId}/interbank-settled`) and finishes acknowledged/rejected/indeterminate after; guard-unavailable and non-`proceed` claims raise (fail closed). `payment_id = LIFE-FINALITY:{koreId}:{op}`; full body claimed so mutation → `PaymentConflict`. GETs (`/finality` state read) unguarded. Added `hashlib` import + lazy `_payment_idempotency()` loader (W10 pattern). |
| `korenet_infrastructure/api/rails_router.py` | **COVERED downstream — documented** | `/rtgs`, `/pasa`, `/swift` all funnel through `RailDispatcher.dispatch_payment`, which already claims durably BEFORE `sender_connector.initiate_payment` and finishes after (`rail_dispatcher.py` ~L1015, W10-INFRA-ORCH; verified claim precedes transport, guard-unavailable returns FAILED). `/pacs008/generate`, `/mt199/generate` render messages only and 503 without a live connector (fail closed, no dispatch). `/iban-transfer` proxies to gated upstream KoreNet.API. Added an explicit comment at `_dispatch_or_fail` recording where the guard lives — no behavior change, no double-claim. |

### 1c. `services/` (in-package guard where importable)

| File | Verdict | Detail |
|---|---|---|
| `services/banking-portal/escrow_smartcontract.py` | **WIRED** | New `_guarded_integration_post` (lazy `korenet_infrastructure.payment.idempotency` loader — same package precedent as `rails_sync.py`→`korenet_infrastructure.uetr`) wraps the six fund-moving `integration.post` calls: escrow create/release/refund, flashmint initiate/settle, loan originate. `leg_key` = stable economic identity (escrow/mint id or from→to+amount+currency); full instruction claimed → mutation = `PaymentConflict`. Guard-unavailable/duplicate/indeterminate returns an honest `status:"error"` payload — **never dispatches**. LICK+PNR+ARMING(+SENTINEL) gates untouched. The two `kore-chain /anchor` posts are event attestations, not money movement — left unguarded (documented). |
| `services/external_integrations/providers/payment_processors.py` | **WIRED** | All six live processor POSTs converted to `_guarded_post` async-with wrapper (claim in `__aenter__` before `session.post`, finish in `__aexit__` by HTTP status; transport exception → indeterminate + propagate): Razorpay `/v1/orders`, Razorpay `/payments/{id}/refund`, Stripe `/payment_intents`, Paystack `/transaction/initialize`, Flutterwave `/v3/payments`, VertoFX `/v1/transfers`. `payment_id = PMP:{kind}:{transaction_id|reference}` else sha256 of economic fields; volatile keys stripped from instruction. Guard loaded via `korenet_infrastructure.payment.idempotency` with `Scripts/payment_idempotency` fallback; unavailable → `_IdemRefused` → caller's existing `except` returns `success:false` (fail closed). Health-check GETs and `razorpay_verify_payment` GET unguarded. |

---

## 2. Files reviewed and SKIPPED — precise reasons

### 2a. Commented-out / dead dispatch (no live call)

| File | Reason |
|---|---|
| `execute_150m_settlement_with_signatures.py` | Every `requests.post`/`requests.get` is `#`-commented (verified L128,241,480,593); file is now a document/signing generator — no live dispatch. |
| `execute_27btc_okx_transfer.py` | All posts commented (L112,404); dead dispatch code only. |
| `execute_30btc_liquidity_bridge_transfer.py` | All posts commented (L162,286,346,707,847,907); dead dispatch code only. |
| `create_sovereign_vaults_server_side.py` | `create_vault`/`pair_mastercard`/`create_joint_escrow`/`execute_drawdown` bodies are entirely commented-out kubectl-curl stubs; functions return `None` — dead code, no dispatch executes. |

### 2b. Read-only / verification / watcher (GETs and local reads only)

| File | Reason |
|---|---|
| `Scripts/record_wise_2398890377_cancelled.py` | `urllib.request.urlopen` GETs Wise transfer + kubectl secret read; verifies status==cancelled — read-only attestation, no mutation. |
| `Scripts/watch_bank_credit_advices.py` | Graph mail + Wise status GETs only — watcher. |
| `Scripts/verify_gfo36_four_payments_production.py` | `_get` client calls only (`/uetr/search`, `/railsync`, `/graph`, `/payments/search`) — production verification reads. |
| `Scripts/annotate_rail_dispatch_outcome.py` | MSSQL `UPDATE fabric.TreasuryTransfers` writing `submitted:false, bankInstructionSent:false` annotations — records NON-submission truth; no dispatch. |
| `korenet_infrastructure/services/fnb_bank_evidence_client.py` | Evidence/documentation client: POST bodies are queries against `/bank-documentation/*`, `/payments/v1/*` doc endpoints and `/api/bankconnector` — document retrieval, not payment instruction. (Residual note: if any `payments/v1` endpoint ever gains execution semantics it must be re-gated — currently doc-serving.) |
| `korenet_infrastructure/uetr_search.py` | httpx GETs (graph correlations, bank track) + one POST to the platform **event bus** `/publish` for correlation events — observability publish, not a payment instruction. |
| `korenet_infrastructure/api/bank_connector_router.py` | POSTs generate/retrieve bank documents (`/documents/{type}/raw`, `branded-pdf`); money-document generation, not fund dispatch. Document-truth posture is W14-PDF-TRUTH scope. |
| `korenet_infrastructure/api/quest_hyperledger_router.py` | GET-only spec/liquidity/rails/insurance/dashboard endpoints — read-only. |
| `korenet_infrastructure/middleware/auth_middleware.py` | Auth middleware — no dispatch. |
| `korenet_infrastructure/korenet_mtls_config.py`, `korenet_mtls_config.py` | mTLS session/config factories; the lone `.post(` is inside a docstring usage example — library, not a dispatcher. |

### 2c. Provisioning / onboarding / governance records (state-changing but not money movement)

| File | Reason |
|---|---|
| `Scripts/run_citi_provision_backfill.py`, `run_fnb_absa_provision_backfill.py`, `run_four_bank_full_repair.py`, `run_global_bic_activation_worker4.py`, `run_morgan_stanley_onboarding.py`, `run_wise_revolut_full_repair.py` | All POSTs via `_req` go to provisioning/onboarding endpoints: `/api/v1/sovereign/stack/provision/global`, `/orchestrate-all`, `/api/onboard`, `/api/intake/banks/apply`, bank-registration/pairing, `/api/v1/sovereign/emergency-payroll/integration/{swift}/signoff-batch` (attestation **records**, not disbursement), `/api/open-banking/sync/accounts`, deployment-config. No payment/settlement/vault-fund endpoint is called. |
| `korenet_infrastructure/api/bank_onboarding_compat_router.py` | Compat façade over a local onboarding **store** — `/api/onboard`, intake apply, orchestration steps, VaultPairing pair-and-initialize, treasury link-account, LICK lifecycle, UV runs. Writes pairing/onboarding records only (already honestly labeled `PENDING_VERIFICATION`/`NOT_EVIDENCED`); no rail or fund dispatch. LICK/sovereign-override gated. |
| `korenet_infrastructure/api/settlement_roots_router.py` | POSTs are settlement-root **governance**: register bank evidence, two-reviewer route approval, root activation — the approval IS the control; no fund movement endpoint. |
| `fix_settlement_infrastructure.py` | Infra repair: `docker-compose`/`kubectl` subprocess, socket port probes, `requests.get` health checks — no money dispatch. |
| `gen_szl_resync_podscript.py` | **Generator, not dispatcher**: mints a JWT and *emits* `resync_szl_pod.sh` (in-pod LICK-signed POSTs to ledger-sync endpoints). This file performs no HTTP itself; the emitted script's POSTs are gated server-side by LICK+JWT. Flagged for ops awareness — the podscript is the dispatch surface. |
| `services/crm-portal/banking_review.py` | Signed adapter for maker-checker **review requests** — POST `/api/banking/transfers` creates a `pending_checker` record with `financialExecution:false` **verified** on every response (contract v2 enforced); docstring: "never payment execution". Non-executing by contract. |
| `services/crm-portal/operational_forms.py` | Admin-forms workflow; `/banking-review` submits review requests through the same non-executing adapter. No fund dispatch. |

### 2d. Analytics / simulation / shadow (compute-only endpoints)

| File | Reason |
|---|---|
| `services/koreshadow/app.py` | POSTs run local shadow analytics (settlement-batch aggregator, release projector, recon, sweep planner) — pure computation + event emit, no external dispatch. |
| `services/omega10/settlement-intelligence/app.py` | GET reports + POST `/analyze` — local intelligence engine compute. |
| `services/omega30/settlement-risk-intelligence/setrisk/app.py` | POST analyze/obligations — local risk scoring, auth'd, event publish only. |
| `services/quantum-v13-router/main.py` | POST `/api/v13/settle` records a **simulated** settlement in a local `QuantumRouter` (`settlementEvidence: NONE_SIMULATED`); no external dispatch. |
| `services/quest-console/app.py` | POST `/api/evidence/preview` builds an evidence record preview (`PREVIEW_NOT_SAVED`); no dispatch. |

### 2e. Tests (never dispatch in production)

`services/banking-portal/tests/test_employee_kyc.py`,
`services/fnb-agent-node/tests/test_fnb_rtn.py`,
`services/fnb-edge/tests/test_fnb_edge.py`,
`services/korebank-ledger/test_api.py`, `services/korecustody/test_api.py`,
`services/korefees/test_api.py`, `services/korepay/test_api.py`,
`services/koretreasury/test_api.py`,
`services/quantum-v13-router/tests/test_quantum_v13_smoke.py`,
`services/quest-console/tests/test_app.py`,
`services/tier-one-trading/test_app.py` — test suites exercising service
APIs; `.post(` hits are test-client calls.

`korenet_infrastructure/sovereign/emergency_payroll_crm.py` — was in the W14
60-file residual but gained guard markers during the wave (now counted wired;
its `sync-settlement` leg claims via `_payment_idempotency()`/`claim_or_none`).

---

## 3. Receipts

- `.w14tmp/check_unwired_list.py` re-run: `listed 1046 wired 1002 unwired 44 missing 0`
  (was 986/60 at W14 audit; +16 this wave = the 15 wired in-list files +
  `emergency_payroll_crm.py` markers landed in parallel).
- `py_compile` PASS on all 16 touched files:
  `vault_sync_and_release_operations.py`, `fix_outstanding_ledger_cascading.py`,
  `global_deal_realignment.py`, `deploy_nostro_accounts_global.py`,
  `retrieve_all_accounts_vaults_bank_api_sovereign_stack.py`,
  `retrieve_metrobank_500m_chf_bank_docs_kip_resync_gfo36_sovereign.py`,
  `get-hamilton-mt103-trace.py`, `create-operational-vault.py`,
  `create_abn_amro_sovereign_vault_400b_eur.py`, `create_hsbc_hk_50b_vault.py`,
  `create_strategic5_sovereign_vault_investec.py`,
  `create_wells_fargo_100b_institutional_vault_comprehensive.py`,
  `korenet_infrastructure/bridges/life_bridge/finality_bridge.py`,
  `korenet_infrastructure/api/rails_router.py`,
  `services/banking-portal/escrow_smartcontract.py`,
  `services/external_integrations/providers/payment_processors.py`.
- AST-verified `_w12_post`/`_w12_guarded_run` are real module-level defs in all
  12 injected root files (not trapped inside f-string templates — the
  `create_abn_amro`/`create_strategic5` injection hazards were caught and fixed).
- **Live guard smoke test** (isolated `KORENET_PAYMENT_IDEMPOTENCY_PATH`):
  identical release-funds dispatch from the same call site → first call
  dispatched (HTTP 200 via stub), second call raised `DuplicateSubmission`
  with zero additional sends. Claim→finish verified end-to-end through
  `Scripts/payment_idempotency.py::PaymentGuard` +
  `services/shared/payment_truth.JsonlDedupeStore`.
- Grep sweep post-edit: zero remaining unguarded `requests.post|put|patch|
  delete` / `session.post` / `.post(` money calls in all 12 root files;
  `payment_processors.py` retains only the wrapper's own `session.post`.

## 4. Honest caveats / follow-ups

1. `payment_processors.py` stubs `_process_payout`/`_process_refund`/
   `_process_transfer` still return fabricated `success:true` dicts with no
   dispatch — pre-existing fabrication residual (W14 scope), flagged here;
   recommend fail-closing them in a follow-up rather than leaving asserted
   success.
2. `gen_szl_resync_podscript.py` emits the actual dispatch script — its
   in-pod POSTs are server-side LICK/JWT gated but carry no client-side
   idempotency claim; noted for ops.
3. `retrieve_metrobank` uses `verify=False` on bank POSTs (pre-existing TLS
   posture, unchanged).
4. Per-file claim-key correctness was verified by pattern + smoke test, not
   runtime against the live API (no live dispatch performed — by design).
