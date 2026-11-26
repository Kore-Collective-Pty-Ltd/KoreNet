# W17-RESIDUAL-DEFAULTS — claim-minting parameter / dataclass / `.get()` defaults

**Wave:** W17 (residual class: param/dataclass/`.get()` default sites)
**Branch:** `fix/omega-portal-img` — working tree only, **not committed**
**Input:** `.w16tmp/fab_pass3.json` buckets `param_default` (29) + `get_default` (68) = **97 flagged sites**
**Result:** **94 sites relabelled across 61 files**; **3 sites skipped** (honest defaults already / claim is a separate literal). **99 claim literals** rewritten to honest floors, plus 2 adjacent same-class literals and 1 correlation-ID literal.

---

## 1. What was done

Every flagged default that minted an asserted payment outcome
(`SPENDABLE`, `SETTLED`, `POSTED`, `COMPLETED`, `ACCC`, `ACSC`, `CREDITED`,
`PAID – SETTLED`, `T+0 FLASH SETTLED`, `T+0_SETTLED`, `FINAL AND IRREVOCABLE`,
`T+0 IRREVOCABLE CONFIRMED`, `GLOBAL-SETTLED-UETR-ANCHOR`) was changed to the
honest floor. Where callers pass real evidenced values the default never
fires; where it does fire it no longer fabricates.

Replacement vocabulary is **aligned to the canonical W12/W14
`_w12_defabricate` relabel map** already embedded in the `execute_*` fleet
(honest floors the downstream defabrication pass itself emits), rather than
introducing a new dialect:

| Claim default | Honest floor |
|---|---|
| `SPENDABLE` (apo_state / uv_state / visibility / apoVisibility) | `NOT_EVIDENCED` |
| `POSTED` | `NOT_POSTED` |
| `SETTLED`, `ACSC`, `ACCC`, `T+0_SETTLED`, `T+0 FLASH SETTLED`, `PAID – SETTLED`, `FINAL AND IRREVOCABLE`, `T+0 IRREVOCABLE CONFIRMED` | `UNCONFIRMED_NOT_EVIDENCED` |
| `CREDITED` | `UNCONFIRMED` |
| `COMPLETED`, `PAID`-family | `NOT_EVIDENCED` |
| `LOGGED` (probe alt_status, adjacent) | `UNCONFIRMED` |
| `GLOBAL-SETTLED-UETR-ANCHOR` (env correlation-ID default) | `GLOBAL-UETR-ANCHOR` |

Downstream comparisons (`if x == "SETTLED"`, `if apo_state == "SPENDABLE"`)
now fail closed: an omitted upstream key yields `NOT_EVIDENCED` /
`UNCONFIRMED_NOT_EVIDENCED`, which matches no asserted-outcome branch.

## 2. Sites fixed per pattern

### param_default / dataclass-field defaults — 29/29 flagged sites fixed

- `apo_state: str = "SPENDABLE"` → `"NOT_EVIDENCED"` — 10 root `execute_*`
  files (`execute_100k…archangel/industry_media_choice/industry_media_usbank`,
  `execute_100m…`, `execute_25m…archangel/industry_media_usbank`,
  `execute_30k…`, `execute_50k…iolta`, `execute_50k…iolta_production`),
  `execute_all_global_payments_dynamics_case_treasury_release_muzi_mavuso.py`,
  plus `Scripts/` copies (`anchor_visibility_omniview_lick_uv.py`,
  `execute_1_5m…`, `execute_550k…`, `execute_5m…bofa`,
  `execute_full_lick_uv_omnivision_parallel{10,15,50}.py`).
- `apo_visibility_state: str = "SPENDABLE"` → `"NOT_EVIDENCED"` —
  `register_jpm_transactions_coreledger_uv_lick.py`.
- `uv_state: str = "SPENDABLE"` → `"NOT_EVIDENCED"` —
  `korenet_infrastructure/sovereign/account_unity_view_orchestrator.py`,
  `sync_rails_uetr_uv_orchestrator.py`.
- `status: str = "POSTED"` → `"NOT_POSTED"` —
  `korenet_infrastructure/models/transaction.py`,
  `sovereign/ledger_sync.py`, `sovereign/sa_bank_topology.py` (`LedgerEntry`).
- `status: str = "SETTLED"` → `"UNCONFIRMED_NOT_EVIDENCED"` —
  `sovereign/uetr_tracker.py`.
- `payment_status: str = "SETTLED"` → `"UNCONFIRMED_NOT_EVIDENCED"` —
  `sovereign/payroll_m1_token_reconciliation.py`.
- `settlement_status: str = "SETTLED"` → `"UNCONFIRMED_NOT_EVIDENCED"` and
  `status: str = "COMPLETED"` → `"NOT_EVIDENCED"` (adjacent, same dataclass) —
  `sovereign/payshap_endpoints.py`.
- `settlement_status: str = "CREDITED"` → `"UNCONFIRMED"` —
  `payment_7step_tracker.py` (`Step5_Inbound_Settlement`).
- `settlement: str = "T+0 IRREVOCABLE CONFIRMED"` → `"UNCONFIRMED_NOT_EVIDENCED"` —
  `sovereign/swift_field86.py` (`field86_from_instrument` kwarg).
- `expect_status: str = "POSTED"` → `"NOT_POSTED"` —
  `Scripts/probe_wave1_treasury_journal.py` (`ProbeLeg`; **all** `ProbeLeg`
  instantiations pass `expect_status` explicitly, so the default never fired —
  relabelled anyway per fail-closed rule). Adjacent `alt_status: str =
  "LOGGED"` → `"UNCONFIRMED"` (same claim-minting class, same dataclass).

### `.get(key, "CLAIM")` defaults — 65/68 flagged sites fixed

- `transaction.get('apo_state' / 'apo_visibility_state' / 'apoState' /
  'visibilityState' / 'uvState', 'SPENDABLE')` → `'NOT_EVIDENCED'` — the
  KoreChain anchor-payload builders (`posting_data = f"{korechain_hash}|…
  |{transaction.get('apo_state', …)}"`) in 8 root `execute_*` files +
  `Scripts/anchor_visibility_omniview_lick_uv.py`,
  `Scripts/execute_{1_5m,550k}_…hamilton_reserve.py`,
  `Scripts/execute_5m_usd_bofa_ach_debit_mlg_iolta.py`,
  `Scripts/execute_nv_group_1m_zar_lick_uv_omniview.py`,
  `execute_transfer_50000_kore_to_0x681F….py`,
  `force_mt910_garlem_gee_account_orchestrator.py`,
  `generate_jpm_totality_orchestrator_visibility.py` (×2),
  `generate_pay_pack_v777.py`, `_generate_citibank_ny_pdfs_only.py`,
  `korenet_infrastructure/services/autonomous_orchestrator.py`,
  `sovereign/sync_rails_uetr_uv_orchestrator.py`,
  `execute_50k…iolta_t0_production.py`.
- `.get('status'/'settlement_status'/'core_status'/'groupStatus'/'payment_status',
  'SETTLED'|'POSTED'|'COMPLETED'|'ACSC'|'ACCC')` → `NOT_POSTED` /
  `UNCONFIRMED_NOT_EVIDENCED` / `NOT_EVIDENCED` — report generators
  (`strategic5_absa_transfers_updated.py` ×10 literals,
  `generate_hsbc_uk_pops…` ×4, `generate_comprehensive_absa_archive…`,
  `generate_per_payment_zip_pack_v2.py`, `generate_bofa_rollback…`),
  monitors (`post_settlement_monitoring_nostro_reconciliation.py` ×3,
  `force_mt910…`), recon refreshers
  (`Scripts/refresh_emergency_payroll_{rail,swift_gpi}_recon.py`),
  statement downloaders (`download_stdbank_fnb_branded_statements…` ×2),
  and infra (`persistence/sql_database.py`,
  `sovereign/fourone7_vault_orchestrator.py` `groupStatus ACCC`).
- `CORRELATION_ID = os.environ.get("CORRELATION_ID",
  "GLOBAL-SETTLED-UETR-ANCHOR")` → `"GLOBAL-UETR-ANCHOR"` —
  `Scripts/anchor_settled_transactions_global.py` (docstring example updated
  to match; value is a log/correlation label only, verified no comparisons).

## 3. Skipped — with reason

| Site | Reason |
|---|---|
| `generate_beneficiary_visibility_report.py:280` | `.get('by_apo_state', {}).get('SPENDABLE', 0)` — `SPENDABLE` is the lookup **key**, the default is `0` (an honest count). Not a claim default. |
| `generate_global_payments_dynamics_pdf.py:147` | `.get('beneficiary_postings', 0)` default is `0`; the `'POSTED'` on the line is a **separate report-table literal**, not the `.get` default — belongs to the report-cosmetic-literal class. |
| `services/bank-core-gateway/gateway/app.py:283` | `e.get("narrative")` has **no default**; `"postingStatus": "POSTED"` is a hardcoded response literal — report/response-literal class, not a default site. |

## 4. Out-of-scope observations (for the report-literal / kwarg waves)

- `kwarg_claim` bucket (30 sites) was **not** in this class — untouched.
- Explicit caller kwargs that still assert claims (e.g. `expect_status="POSTED"`
  in `ProbeLeg` LEGS, `gpi_status="DELIVERED"`-style call sites, hardcoded
  `"status": "SETTLED"` dict literals flagged under `GENUINE?`) remain for the
  literal/kwarg classes — changing them alters asserted *inputs*, not defaults.
- `sa_bank_topology.py` retains unflagged `status` defaults `"DEPLOYED"` /
  `"DELIVERED"` on other dataclasses — outside the flagged set.
- Line numbers in `fab_pass3.json` had drifted ~4–400 lines on 13 sites
  (files edited by earlier waves after the scan); all were located by content
  and fixed — verified by re-scan, not by line number.

## 5. Receipts

- **Compile:** `python .w16tmp/w17_pycompile.py` → `compiled=61 failed=0`
  (every touched file passes `py_compile`).
- **Manifest:** `.w16tmp/w17_files.txt` / `.w16tmp/w17_compile_list.txt`;
  fixer scripts `.w16tmp/w17_fix.py`, `w17_fix2.py`, `w17_manifest.py`,
  `w17_verify.py` (kept as receipts alongside the W16 scan tooling).
- **Headers:** every touched file carries the `W17-RESIDUAL-DEFAULTS`
  truthNote header block (several already carried prior `W17-TRUTH` /
  `W12-FINAL-AUDIT` / `W16-CLASSA` headers — extended, not replaced).
- **Constraint check:** `*.py` files + this report only; no commits made;
  no `BeneficiaryCredit` or `EndToEndCompletion` evidence minted anywhere —
  all relabels move *toward* `NOT_*`/`UNCONFIRMED*` floors.
