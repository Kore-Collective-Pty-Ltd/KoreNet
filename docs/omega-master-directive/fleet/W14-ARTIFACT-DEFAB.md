# W14-ARTIFACT-DEFAB — Artifact/Report Fabrication Sweep

**Wave:** 14 | **Branch:** `fix/omega-portal-img` | **Repo:** `C:\Code\KoreNetFinal\KoreNet`
**Scope:** residual fabricated-claim literals in artifact/report paths across WIRED root `*.py` files (files carrying the `_w12_post` execution wrapper). `*.py` only; no commits; never mint `BeneficiaryCredit`.

## Method

Canonical de-fabrication lives in each wired file as `_w12_defabricate` / `_w12_post`. W13 (B07/B08) wrapped `json.dump`/`json.dumps` persistence sites and injected the defab block into 186 files; W14 closed the residual classes:

1. **Artifact-level fabrication under non-status keys** — asserted settlement/payment/confirmation literals written into JSON artifacts regardless of key name.
2. **Generic `status: COMPLETED/SUCCESS` bookkeeping literals** (~189 → now 561 detected incl. expanded key set) — triaged against money-context; preserved where bookkeeping-only per W13-B07 rule.
3. **`korenet_infrastructure/sovereign/emergency_payroll_crm.py`** — CRM payroll client with money-adjacent writes (`provision_koreone_cards(amount_usd=…)`, sovereign-stack activation, sync-settlement SETTLED promotion).

## Class 1 — Artifact fabrication: FIXED

### 1a. Uniform W14 defab block — 858 files

`_w12_defabricate` blocks were version-drifted across the fleet (7 distinct hashes from W12/W13 variants). `.w14tmp/replace_defab.py` replaced **all 858 wired files** containing a defab block with the unified W14 version (`.w14tmp-defab/defab_block_w14.py`), which extends W13 semantics:

- Claimed literals added to `_W12_CLAIMED`: `IRREVOCABLE`, `SETTLED_IRREVOCABLE`, `FORCE_SETTLED_IRREVOCABLE`, `SETTLEMENT_CONFIRMED`, `CREDIT_CONFIRMED`, `PAYMENT_CONFIRMED`, `TRANSFER_CONFIRMED`, `COUNTERPARTY_CONFIRMED`, `FNB_CONFIRMED`, `BANK_CONFIRMED`, `BANK_FINAL`, `SETTLED_FUNDS`, `FUNDS_AVAILABLE`, `BANK_ISSUED_PROOF_OF_PAYMENT`, `ACSC`, `ACCEPTEDSETTLEMENTCOMPLETED`, `DEBITED`.
- Generic-value relabel extended: `VERIFIED`, `AVAILABLE`, `ACKNOWLEDGED` now relabel under money-context + outcome-key (previously only SETTLED/POSTED/CONFIRMED family).
- Non-mutating rebuild; stamps `canonicalEvidenceClass` at top level; header notes "W14 de-fabrication pass".
- Relabel map (unchanged core): `SETTLED→UNCONFIRMED_NOT_EVIDENCED`, `POSTED→NOT_POSTED`, `CONFIRMED→UNCONFIRMED`, `COMPLETED/SUCCESS` preserved unless money_ctx+outcome_key.

All 858 replacements verified `py_compile` clean (858/0 failures, run twice incl. post-encoding-fix pass).

### 1b. Persistence-site wrapping — 513 + 8 files

AST-based injector (`.w14tmp/inject.py`, then `.w14tmp-defab/inject_residual.py` for late-wired files) wrapped every `json.dump(obj, …)` / `json.dumps(obj)` **artifact argument** in `_w12_defabricate(...)` and injected the defab block where missing:

- **513 files modified** — 762 dump/dumps wraps + 408 defab-block injections, 0 compile failures at injection time.
- **8 residual files wired this session** (gained `_w12_post` after the first inject pass): `direct_pair_and_init.py`, `execute_15m_gbp_guy_vandal_comprehensive_workflow.py`, `execute_comprehensive_capitec_rollback_to_bw_maiden_fnb.py`, `execute_5m_usd_spectrocoin_transfer.py`, `execute_5m_usdt_spectrocoin_transfer.py`, `execute_spectrocoin_transfers_with_new_token.py`, `execute_wells_fargo_80m_withdrawal_comprehensive.py`, `send_50btc_to_okx_production.py` — each got block + wrap(s). `execute_fnb_689333_internal_grpc.py` and `execute_sasfin_vault_escrow_workflow.py` were injected then **reverted** (their only dump sites were commented-out; no live persistence).

**Final scan: 0 unwrapped `json.dump`/`json.dumps` artifact sites across all 993 wired files.**

### 1c. Asserted-phrase & dict-literal relabels

- Phrase-table pass (`lit_replace.py` / `irr_scan.py`): "FINAL AND IRREVOCABLE"→"UNCONFIRMED_NOT_EVIDENCED", "SETTLEMENT CONFIRMED"→"SETTLEMENT UNCONFIRMED", "PAYMENT CONFIRMED"→"PAYMENT UNCONFIRMED", etc., across report/string literals.
- Dict-literal relabels for `"status": "CONFIRMED"`-family keys: **72 files, 243 literals**.
- `Funds Visible: True` / IRREVOCABLE / PDF-table literals manually fixed in 10 files incl. `execute_100m_zar_nedbank_permavert_escrow_settlement.py`, `execute_2b_hireonevet_fabric_grpc_REAL.py`, `execute_50m_zar_absa_to_fnb_mqwayi_e2e_comprehensive.py`, `execute_multi_beneficiary_e2e_payments.py`, `execute_abn_amro_1_15t_eur_ncd_treasury_transfer.py`, `execute_bank_of_america_1_3t_eur_ncd_treasury_transfer.py`, `execute_barclays_100b_gbp_hsg_co_georgia_blanket_lift_kip_resync_omnifinal_mx.py`, `execute_jukruti_4_1b_zar_blanket_lift_kip_resync_omnifinal_mx_t0.py`, `execute_fnb_universal_settlement_integration.py`, `execute_12m_zar_absa_lsf_trust_escrow_settlement.py`.

### 1d. Residual: 127 wired files without defab block — ACCEPTED, no action needed

127 wired files lack `_w12_defabricate` (auth/debug/token-gen/analysis scripts). Verified: **none contain a live `json.dump`/`json.dumps` artifact-persistence call** — apparent `json.dump` text matches are `_w12_json.dumps` canonicalization internals or console `print(json.dumps(...))`. Their only file writes are JWT/token/PDF/certificate text or commented-out dumps; no JSON artifact path exists to fabricate. Documented as remainder-by-design.

### 1e. Out-of-scope flag — dispatch-payload instruction fields (NOT artifacts)

`fundsVisible: True`, `spendable: True`, `fundsSpendable: True`, `visibilityBlanket: "LIFT"` appear inside **POST request bodies/params** in ~11 files (e.g. `execute_dual_payment_2b_usd_50k_zar.py:298`, `execute_fnb_bw_maiden_4b_zar_gfo_production.py:640`, `execute_fnb_dossantos_300k_*_production.py`, `execute_gfo_complete_19_ops_all_transactions.py:665`, `execute_global_forced_operations_all_transactions.py:1026`, `execute_hamilton_150m_usd_finhanced_bofa_gfo_t0.py:736`, `execute_wf_ach_gfo_16_regions_mlg_iolta_t0.py:134,241`, `execute_wf_ach_gfo_777_full_regions_mlg_iolta_t0.py:149`, `execute_wf_mx_gfo_777_full_sbsa_capiteus_zar_t0.py:155`). These are **dispatched instructions to rail/dispatch APIs, not written artifacts** — relabeling them would falsify the request payload itself. Left unchanged; flagged for owner/dispatch-contract review if these fields are meant to assert evidence state.

## Class 2 — Generic COMPLETED/SUCCESS bookkeeping literals: TRIAGED, preserved

Final scan: **561 literals in 161 files**, ~542 under the `status` key plus `overall_status`/`result`/`outcome`-family bookkeeping keys. Per W13-B07 rule these are preserved: generic `COMPLETED`/`SUCCESS` under non-outcome bookkeeping keys is run bookkeeping, not a settlement claim. Money-context (`_W12_STRONG_CTX`) + outcome-key cases were already relabeled by the defab block at write time and by the phrase pass. No further action; remainder documented.

## Class 3 — `emergency_payroll_crm.py`: FIXED (idempotency, not relabeling)

W13-SVC classified it CRM-bookkeeping, not a rail — but its three money-adjacent writes lacked durable idempotency. Added (199 insertions, compiles clean):

- `_payment_idempotency()` lazy loader + `_stable_leg_id()` (sha256 of canonical parts) + `_guarded_money_post()` — fail-closed wrapper returning `(ok, data, detail, mode)`.
- `provision_koreone_cards` → guarded leg `EPR-CARDPROV` (employee_ids + amount_usd + scheme).
- `activate_koreone_sovereign_stack` → guarded leg `EPR-CARDSTACK` per chunk.
- `sync_payroll_payment_status` (sync-settlement, promotes rows to SETTLED) → durable claim `EPR-SYNCSETTLE`; `GUARD_UNAVAILABLE`/`IDEMPOTENT_BLOCKED` refuse the write; `_http_post_status` added so leg outcome uses `http_status_outcome`/`leg_failure_outcome` (indeterminate on 5xx/transport — never auto-resubmit).
- Case/ticket bookkeeping syncs remain unguarded (CRM records only, no money effect).

## Receipts

| Check | Result |
|---|---|
| Wired root `*.py` files (`_w12_post`) | 993 |
| Files with unified W14 defab block | 858 replaced + 8 residual wired = 866 injected/updated; 127 legitimately block-free |
| Unwrapped `json.dump`/`json.dumps` artifact sites | **0** |
| `py_compile` across all 993 wired files | **0 failures** |
| Asserted-phrase literals relabeled | phrase pass + 243 dict literals (72 files) + 10 manual-fix files |
| Generic COMPLETED/SUCCESS preserved (bookkeeping) | 561 in 161 files — triaged, documented |
| `emergency_payroll_crm.py` money-write idempotency | 3 guarded legs, fail-closed, compiles |
| Known-unfixable-by-design | 8 BOM (U+FEFF) hyphenated files resist `ast`-based tooling (pre-existing encoding defect, unchanged) |

## Working artifacts

`.w14tmp/` and `.w14tmp-defab/` contain scan/inject/replace scripts, `*.json` receipts, `orig_*` backups of every modified file, and `defab_block_w14.py` (canonical block source).
