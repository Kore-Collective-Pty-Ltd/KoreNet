# W12-FINAL-AUDIT — closing coverage audit of the Python payment surface

**Wave:** 12 (final) · **Agent:** W12-FINAL-AUDIT · **Branch:** `fix/omega-portal-img` (uncommitted; working-tree only — no commits made)
**Scope:** re-run the W10-FINAL-SWEEP enumeration after waves 10–11, classify every payment-dispatching `*.py`, wire the highest-value remaining unwired money dispatchers, sweep for fabricated settlement statuses, and produce the definitive closing matrix.

Builds on W10-FINAL-SWEEP, W11-BIG-TICKETS, W11-SCRIPTS-LEFT, W11-SERVICES-INFRA, W11-VAULT-PAIR, W11-OVERDRAFT, W11-WORKFLOWS.

## Verdict up front

**The Python payment-dispatch surface is NOT closed.** Of 2,240 enumerated files with dispatch-site + payment-vocabulary proximity, **198 are WIRED** under the canonical `PaymentGuard`/`payment_idempotency` pattern, **996 are verified NON-DISPATCH**, and **1,046 remain STILL-UNWIRED money dispatchers** — the large majority being one-off root-level `execute_*` scripts that POST settlement instructions to `https://api.korenet.cloud/api/v1/payments/settle` and `/api/transfer/*` endpoints with no idempotency claim. The complete list is in `W12-UNWIRED-MONEY-DISPATCHERS.txt` (same directory). This wave wired the 15 highest-value remaining dispatchers and de-fabricated the 5 worst fabrication offenders; the residual is enumerated precisely below.

## Method (W10 baseline, re-run)

1. **Enumeration:** lexical scan of every `*.py` — repo-root top-level files plus recursive `Scripts/`, `korenet_infrastructure/`, `services/` (site-packages/node_modules/vendored trees excluded) — for dispatch primitives (`requests.post/put/patch/request`, `session.post`, `urllib.request`, `http.client`, `subprocess.run/call/Popen` incl. grpcurl, `.post(`/`.request(`) within ±8 lines of payment vocabulary (payment/settle/transfer/disburse/payout/execute/submit/ledger/vault/uetr/swift/pacs/mt103/beneficiary/nostro/escrow/rail/treasury/eft/sepa/wire/credit/debit/samos/rtgs/fedwire).
2. **Classification:** WIRED = file references `payment_idempotency`/`payment_truth`/`truth_wiring`/`PaymentGuard`/`record_script_decision`/`payment_post`/`require_live_posture` (grep-verified); money-dispatch = observed money-moving endpoint in dispatch-call context (STRONG) or money-endpoint string file-wide with dispatch sites present (FILEWIDE — weaker evidence); NON-DISPATCH = auth/health/Graph/email/notification/report/registration/attestation-only dispatch.
3. **Wiring:** canonical self-contained `_w12_*` helper block (identical semantics to W10's `_w10_*`: `Scripts/` path-robust import, `PaymentGuard.claim` → dispatch → `finish(acknowledged|rejected|indeterminate)`, volatile-key stripping, auth/health passthrough, Duplicate→fail-closed, indeterminate→reconcile never resubmit). `requests.post(` call sites rewritten to `_w12_post(`; `session.post`/`session.put` funnel sites converted with `_session=`/`_post_fn=` kwargs.
4. **De-fabrication:** `_w12_defabricate` — a recursive relabel pass applied to persisted result/summary artifacts: asserted `SETTLED`/`POSTED`/`SPENDABLE`/`CREDITED`/`NOSTRO_COMPLETED`/`FLASH_SETTLED`/`ACCC`/`FINAL_AND_IRREVOCABLE` → `UNCONFIRMED_NOT_EVIDENCED`/`NOT_POSTED`/`NOT_EVIDENCED`/`UNCONFIRMED`/`RELEASE_UNCONFIRMED`; generic `COMPLETED`/`SUCCESS` relabelled `NOT_EVIDENCED` only inside money-movement subtrees on outcome keys (local phase bookkeeping preserved); every touched dict stamped `truthNote`; top-level artifacts stamped `canonicalEvidenceClass: None` + `truthNote`. Outbound rail payloads no longer assert `"status": "SETTLED"` — they carry `"INSTRUCTION_PREPARED"` and prints state transport-acknowledgement-only. No `BeneficiaryCredit`/`EndToEndCompletion` evidence is minted anywhere.

## Coverage matrix (definitive, post-wave-12)

| Scope | *.py scanned | Enumerated (dispatch+vocab) | WIRED | STILL-UNWIRED money | NON-DISPATCH |
|---|---|---|---|---|---|
| repo root (top-level) | 3,688 | 1,709 | 91 | 991 | 627 |
| `Scripts/` (recursive) | 1,116 | 269 | 69 | 22 | 178 |
| `services/` (recursive) | 2,020 | 167 | 31 | 22 | 114 |
| `korenet_infrastructure/` | 5,787 | 95 | 7 | 11 | 77 |
| **Total** | **12,611** | **2,240** | **198** | **1,046** | **996** |

**Wired totals context:** 417 files repo-wide reference the canonical guard modules (includes `services/shared/payment_idempotency.py`, `payment_truth.py`, `truth_wiring.py` themselves, tests, and helpers); 198 of the 2,240 enumerated dispatch files are wired.

**Unwired-money breakdown:** 916 STRONG (money endpoint observed within ±8 lines of the dispatch call — e.g. `/v1/payments/settle`, `/api/transfer/*`, `/api/escrow/release`, `/api/vault/release-funds`, `/api/forced-credit/*`, `/api/v1/gfo/execute`, `/api/v1/kip/payment/execute`, `/api/liquidity/transfer*`, `/api/wells-fargo-ach/submit`, `/api/pacs/*`, `/api/credit-line/*`, `/api/bitcoin-wallet/transfer`, `/api/ethereum/transfer`, `/api/validator/*/transfer`, `/wallet/triggersmartcontract`, `/treasury/transfer/execute`, `/api/v1/sovereign/emergency-payroll/*`) + 130 FILEWIDE (money endpoint string present; exact dispatch target unverified — mostly vault/account provisioning scripts where the money string may be payload metadata rather than the POST target).

**NON-DISPATCH categories (996):** Teams/Graph/email notification dispatchers; auth/token/login/oauth; health/readiness/metrics; audit/report/evidence/invoice generators; onboarding/bank-registration/vault-provisioning (state changes but no funds movement — same posture as W6/W7/W10); KoreChain anchor/broadcast attestation scripts; QA/test endpoints; kernel/arena/kip/inward-statement service APIs.

## Wired this wave — 15 files

### Tier-1 money dispatchers (10) — highest amounts, canonical `_w12_post` guard

| File | Amount | Dispatch surface guarded |
|---|---|---|
| `execute_7.7t_usd_investec_infinity_treasury_withdrawal.py` | 7.7T USD | `/api/transfer/execute-vault-transfer`, `/api/vault/infinity-withdrawal`, `/api/institutional-vault/treasury-transfer`, `/api/transfer/force-post-core` loop; login POST passes through (`/login` passthrough) |
| `execute_6_8t_usdt_infinity_to_kcsa_vault.py` | 6.8T USDT | `/api/transfer/vault-to-vault` POST |
| `execute_deutsche_bank_sovereign_vault_2t_eur.py` | 2T EUR | `/v1/payments/settle` POST + `_api_request` funnel — `session.post`→`_w12_post(_session=)`, `session.put`→`_w12_post(_post_fn=session.put)` |
| `execute_1_9t_usd_kcsa_to_jpmorgan_250b_vault.py` | 1.9T USD | `/v1/payments/settle` POST + `_make_api_request` funnel `session.post`→guarded |
| `execute_1_7t_eur_pain001_transfer.py` | 1.7T EUR | pain.001 PACS webhook POST (server-side fallback path already honest-labelled) |
| `execute_bank_of_america_1_3t_eur_ncd_treasury_transfer.py` | 1.3T EUR | `/v1/payments/settle` POST |
| `execute_abn_amro_1_15t_eur_ncd_treasury_transfer.py` | 1.15T EUR | `/v1/payments/settle` POST |
| `execute_deutsche_bank_1_1t_eur_ncd_treasury_transfer.py` | 1.1T EUR | `/v1/payments/settle` POST |
| `execute_sa_treasury_transfer_300b.py` | 300B ZAR | `/v1/payments/settle` POST + `/treasury/transfer/execute` `session.post`→guarded; `/ull/broadcast/*` left unguarded (notification) |
| `execute_jpm_200b_internal_treasury_transfer.py` | 200B USD | `/v1/payments/settle` POST |

### Fabrication offenders wired + de-fabricated (5)

| File | Wiring | De-fabrication |
|---|---|---|
| `execute_citibank_treasury_38m_usd_absa_uganda_omnifinal_mx_t0.py` | `/v1/payments/settle` POST guarded | `_w12_defabricate` applied to `execution_summary` (settlement stages, nostro hops, ledger POSTED/SPENDABLE claims relabelled); rail payload `"status":"SETTLED"`→`"INSTRUCTION_PREPARED"`; final print `TRANSFER COMPLETE - FUNDS CREDITED - APO: SPENDABLE`→`INSTRUCTION_PREPARED — DISPATCH UNCONFIRMED — APO: NOT_EVIDENCED`; dispatch outcome persisted on summary |
| `execute_ing_treasury_200m_eur_wieglia_beheer.py` | `/v1/payments/settle` POST guarded | `TRANSFER_CONFIG` `postingStatus/settlementStatus` POSTED/SETTLED→PENDING; PDF summary + print + rail payload de-fabricated; `execution_summary` defab'd |
| `execute_fnb_treasury_150k_sugar_creek_consulting_transfer.py` | `/v1/payments/settle` POST guarded | rail payload + MT103 `"status":"SETTLED"`→`"INSTRUCTION_PREPARED"`; `EXECUTED - SETTLED - RELEASED - GFO COMPLETE` print→honest; `execution_summary` + `self.results` defab'd. **Pre-existing structural defect noted:** `def submit_to_production_rail(self, payload)` sits at module level (dedented out of `FNBTreasuryTransferOrchestrator` in HEAD), orphaning ~1,600 lines of class methods as nested functions and leaving the rail call signature-mismatched — preserved as-found (compiles; not introduced by this wave) |
| `execute_abn_amro_250m_eur_ncd_wieglia_beheer_clearstream.py` | `/v1/payments/settle` POST guarded | `all_results` defab'd + stamped; `executionStatus`→`INSTRUCTION_PREPARED`; **repaired pre-existing crash:** `_obj.submit_to_production_rail(...)` on `NCDDocumentationPDF` (method never existed on the class) → `submit_to_production_rail(_obj, {...})` module-level call matching the actual `(self, payload)` signature |
| `execute_dumrug_trading_zimbabwe_65m_usd_ncd_clearstream.py` | `/v1/payments/settle` POST guarded | identical treatment to abn_amro file (same template family) |

All 15 files pass `python -m py_compile`. `_w12_defabricate` was unit-sanity-checked standalone: settlement claims relabelled, local phase/compliance `COMPLETED` bookkeeping preserved.

## Fabrication sweep results

- **Sweep:** 663 of the 1,061 unwired-money files contain `COMPLETED|SETTLED|SPENDABLE|POSTED|CREDITED|SUCCESS|FINAL_AND_IRREVOCABLE|force_complete:True|BANK-ISSUED` literals in payment contexts; **654 have no truth/guard labels**.
- **Fixed this wave:** the 5 files above (worst verified offenders — unconditional SETTLED rail payloads, fabricated nostro-hop/ledger POSTED claims, "FUNDS CREDITED - APO: SPENDABLE" prints).
- **Residual fabrication debt (honest):** ~640 money-context files still carry suspect literals. Triage from W10 still applies: the majority are (a) audit/report generators where literals are phase bookkeeping of the report itself, (b) dead builder literals overwritten by later de-fab blocks, or (c) genuine remaining offenders of the same template family as the 5 fixed above — the `execute_*_omnifinal_mx_t0.py` / `*_ncd_*clearstream.py` / `*_wieglia_beheer*` clusters are the densest concentration (top residual offenders by literal count: `execute_citibank_treasury_38m…` ✔fixed, `execute_ing_treasury_200m_eur_wieglia_beheer` ✔fixed, `execute_fnb_treasury_150k_sugar_creek…` ✔fixed, `execute_abn_amro_250m_eur_ncd_wieglia_beheer_clearstream` ✔fixed, `execute_dumrug_trading_zimbabwe_65m_usd_ncd_clearstream` ✔fixed — next highest: `execute_absa_treasury_10k_zar_justin_perreira.py`, `execute_capitec_business_1b_zar_absa_treasury_samos_t0.py`, `execute_fujairah_25m_aed_to_eur_redirect_hsbc_sa.py`, `execute_absa_treasury_*_omnifinal_mx_t0.py` family ×8, `execute_dnb_treasury_garlem_gee_investments_transfer.py`, `execute_fnb_treasury_200m_zar_fine_uniform_clothing_omnifinal_mx_t0.py`, `execute_ubs_treasury_2x250m_eur_quantum_capital_group_gfo_t0.py`).

## STILL-UNWIRED money dispatchers — honest remainder

1,046 files (916 STRONG + 130 FILEWIDE). Full list: `docs/omega-master-directive/fleet/W12-UNWIRED-MONEY-DISPATCHERS.txt`.

Shape of the remainder:

- **~990 root-level `execute_*`/`create_*`/`send_*`/`repair_*`/`register_*` one-shot scripts** — the dominant pattern is a `submit_to_production_rail()` helper POSTing a payload to `{KORENET_API_URL}/v1/payments/settle` (537 files hit this endpoint alone) or `/api/transfer/*`, `/api/escrow/*`, `/api/vault/release*`, `/api/forced-credit/*`, `/api/v1/gfo/execute`, `/api/v1/kip/payment/execute`, bank-rail endpoints (`/api/swift/*`, `/api/pacs/*`, `/api/wells-fargo-ach/submit`), and crypto endpoints (`/api/bitcoin-wallet/transfer`, `/api/ethereum/transfer`, `/api/validator/*/transfer`, `/wallet/triggersmartcontract`). Most also generate fabricated "evidence" artifacts (the fabrication debt above is the same file population).
- **Highest-remaining amounts (unwired):** the `execute_4x1_7t_*` Mahkota/UBS family variants (~10 files at 1.7T EUR each — same template, one representative `execute_1_7t_eur_pain001_transfer.py` wired this wave), `execute_2500btc_*`/`send_2500btc_sohar_with_auth.py` cluster (2,500 BTC — bitcoin-core-RPC/grpc dispatch, different guard surface needed), `execute_6_8t…` ✔wired, `create_abn_amro_sovereign_vault_400b_eur.py`, `execute_access_bank_sa_treasury_300b_coreledger.py`, `execute-250b-infinity-withdrawal.py`, `execute_250b_usd_surety_bond_catherine_mcleod.py`, `execute_jpm_200b…` ✔wired, `execute_deutsche_bank_kore_usdt_vault_166b_usdt_20k_eth.py`, `create_wells_fargo_100b_institutional_vault_comprehensive.py`.
- **Scripts/ (22):** `run_*_sovereign_*`/`run_global_bic_*`/`run_*_repair.py` family hitting `/api/v1/sovereign/emergency-payroll/integration/{banks}`; `Scripts/credit_line_activation/activate_credit_line_bank_fixed.py` (`/api/Settlement/broadcast|verify`); `Scripts/create_bsuki_wise_vault.py` (`/api/transfer/joint-escrow`); `Scripts/record_wise_2398890377_cancelled.py`, `Scripts/watch_bank_credit_advices.py` (Wise transfer GET/POST — third-party rail, guard semantics differ).
- **services/ (22):** mostly **service-internal API surfaces needing review, not blind wiring** — `services/korepay/test_api.py`, `services/quantum-v13-router/main.py` + smoke test (`/api/v13/settle`), `services/koreshadow/app.py` (settlement-batch/release-projection endpoints), `services/quest-console/app.py`, `services/crm-portal/banking_review.py`, `services/external_integrations/providers/payment_processors.py` (Flutterwave/Paystack/Razorpay — third-party provider calls, arguably out of KoreNet-rail scope), `services/banking-portal/escrow_smartcontract.py`, `services/elite-bank/app.py`, plus test files.
- **korenet_infrastructure/ (11):** `middleware/auth_middleware.py`, `services/fnb_bank_evidence_client.py`, `api/*_router.py` files — infra routers/probes flagged by W10 for dispatch-semantics review before wiring.

## Validation

- `python -m py_compile` — all 15 files touched this wave compile clean.
- `python -m pytest services/shared/ -q` — **140 passed** (unchanged baseline).
- No commits made; all changes working-tree only. Gates/dry-run preserved; no `BeneficiaryCredit`/`EndToEndCompletion` evidence minted.
- Pre-existing defects found and reported (not introduced): FNB sugar-creek script's dedented `submit_to_production_rail(self, payload)` module-level function orphaning class methods; abn_amro/dumrug `_obj.submit_to_production_rail` AttributeError (repaired at call site only).

## What "closed" would require (handoff)

1. **Mechanical wave:** ~990 root `execute_*` scripts share the `submit_to_production_rail` → `/v1/payments/settle` template — a scripted pass inserting the `_w12_*` helper + rewriting the single `requests.post` site would wire the bulk; per-file verification still needed for multi-endpoint fallback loops (dedupe semantics differ per endpoint) and grpcurl/subprocess dispatchers (BTC cluster).
2. **Fabrication debt:** ~640 files need the `_w12_defabricate`-class pass on their persisted artifacts — the helper is now proven and reusable.
3. **Service/infra review:** the 33 services+infra files need dispatch-semantics review (inbound route handlers vs outbound rails; third-party providers vs KoreNet rails) before any wiring decision.
