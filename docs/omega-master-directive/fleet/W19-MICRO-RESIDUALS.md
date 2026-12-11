# W19-MICRO-RESIDUALS — small-item closure pass (W17/W18 flagged residuals)

**Wave:** W19-MICRO-RESIDUALS | **Scope:** named files + directly-related
tests/fixtures only | **Nothing committed** | **No BeneficiaryCredit minted.**
**Method:** minimal diffs; canonical `_w12_defabricate` block copied verbatim
from `execute_koreledger_coreledger_merge.py` (W12-FINAL-AUDIT / W14 exemplar);
fail-closed relabels (`UNVERIFIED` / `UNCONFIRMED` / `NOT_EVIDENCED` /
`UNCONFIRMED_NOT_EVIDENCED` / `SELF_SEALED` / `None`).

`py_compile`: clean on all 19 touched `.py` files (`ALL_COMPILE_OK`).
Tests: `tests/test_emergency_payroll_paypack_mt910_mt950.py`,
`tests/test_bank_channel_ack.py`,
`tests/test_emergency_payroll_dispatch_fail_closed.py`,
`tests/test_emergency_payroll_orchestrator.py`,
`tests/test_emergency_payroll_employee_pack.py` — **all PASS** (35 tests,
0 failures).

---

## Item 1 — JSON sinks lacking `_w12_defabricate` — FIXED (9 files, 12 sinks)

Every site was an unwired `json.dump(...)` of a payment-state results object.
Each file got the canonical self-contained `_w12_defabricate` block
(`_W12_CLAIMED` / `_W12_STRONG_CTX` / `_W12_NOTE` + recursive relabel,
`import re as _w12_re`) inserted at module level, and each sink wrapped.

| File | Sink(s) wrapped |
|---|---|
| `execute_mt199_hsbc_hk_franchi_redirection_investec.py` | master results JSON (~L2012) |
| `issue_emirates_islamic_35b_usd_ncd_coreledger.py` | NCD manifest JSON (~L1289) |
| `issue_jpm_bofa_5b_usd_ncd_coreledger.py` | per-bank manifest (~L1078) + combined manifest (~L1486) |
| `send_hsbc_ncd_intrabank_manila.py` | intrabank manifest JSON (~L987) |
| `create_kore_collective_sovereign_treasury_comprehensive_all_features.py` | results JSON (~L2335) |
| `execute_absa_treasury_to_fnb_bw_maiden_5m_zar.py` | `save_results()` JSON (~L914) |
| `execute_nature_env_treasury_account_registration.py` | results JSON (~L1177) |
| `deploy_uae_banks_vault_sync_production.py` | `workflow_result_*.json` (~L2265) |
| `global_vault_sync_all_banks_dlt.py` | `vault_confirmations`, `account_confirmations`, `ledger_sync_results`, `workflow_result` JSONs (~L1589-1609) |
| `global_vault_sync_replication.py` | ZIP-bundled `all_confirmations` payload (~L2077) + `workflow_result` JSON (~L2178) |

Note: `global_vault_sync_all_banks_dlt.py` `dlt_nodes.json` left unwrapped —
node registry records carry no payment-outcome claims.

## Item 2 — hardcoded non-assign fabrications — FIXED

| Site | Was | Now |
|---|---|---|
| `execute_nature_env_treasury_account_registration.py` `ACCESS_MODULES` (7 entries) | `"status": "ENABLED"` | `"UNVERIFIED"` — no ACCESS enrollment call exists |
| same file `access_platform_enabled` (~L464) | `True` | `False` |
| same file PDF banking table `("Status:", "ACTIVE")` (~L866) | `ACTIVE` | `UNVERIFIED` |
| same file text-confirmation `Status: ACTIVE` (~L1040) | `ACTIVE` | `UNVERIFIED` |
| `execute_absa_treasury_to_fnb_bw_maiden_5m_zar.py` SETTLEMENT STATUS table (~L851-858) | `Escrow Setup: ACTIVE`, `System Sync: SYNCED`, `ULL Broadcast: NOTIFIED` | all `UNCONFIRMED` (rows already `NOT_EVIDENCED`/`UNCONFIRMED` unchanged) |
| `execute_20k_eur_zaheer_sheik_wise_sepa_barclays_treasury.py:916` `NostroReconciliationResult.matched` | `True` | `False` — reconciliation is computed from local constants (`opening_balance` hardcoded, debit = local transfer amount); no Barclays statement fetched. Only consumers are print/PDF render + JSON field — verified no `== True` logic. |
| `activate_charles_schwab_2t_credit_line_liquidity_pool.py` PDF `("Status:", "ACTIVE")` ×2 (~L1326 credit line, ~L1353 liquidity pool) | `ACTIVE` | `UNVERIFIED` — no Schwab/bank activation evidence |

**Residual flagged (not churned):** the same schwab file still carries
unconditional `"status": "ACTIVE"` / `"BROADCAST_SUCCESS"` / `"SUCCESS"`
literals in the outbound payloads and `self.results` records (~L779-1216) —
same deferred vocabulary-migration class as W18-BOOL-CLAIMS §9; relabeling
literals without migrating comparisons risks silent breakage. Owner/W20.

## Item 3 — `emergency_payroll_paypack.py` `sovereignStackRefs.status` — FIXED (paired)

- `korenet_infrastructure/sovereign/emergency_payroll_paypack.py` ~L2906:
  `"STAMPED_AND_SEALED"` → `"SELF_SEALED"` (manifest is locally assembled;
  sibling `sovereignSeal` already reports `SYNTHETIC_LOCAL_SEAL`).
- `tests/test_emergency_payroll_paypack_mt910_mt950.py:131`: assertion
  updated to fail-closed semantics — asserts `== "SELF_SEALED"` and
  `!= "STAMPED_AND_SEALED"` (mirrors W16-PAYROLL-TESTS pattern).
- Test file: **10/10 PASS**.
- **Residual:** artifact *filenames* `*_STAMPED_SEALED.json/.txt/.pdf`
  (~L2207-2736) still carry the stamped-sealed label — renaming would break
  consumers/tests; flagged for owner.

## Item 4 — crm-portal `apo_transitions` — FIXED

`services/crm-portal/app.py` `fund_card_via_pasa` (~L15359-15375): all four
APO timestamps were `datetime.now()` minted in one instant while
`pasa_rail_crossed=False`, `node_desk_status="UNVERIFIED"`,
`apo_state="NOT_EVIDENCED"`. Response now reports evidence-derived values:
`apo_transitions` all `None`, `pasa_crossing_timestamp: None`. Docstring
envelope example updated to match (`false`/`UNVERIFIED`/`null`). DB insert
(CRM_17587) still records the local bookkeeping timestamps — flagged as
residual (schema columns non-nullable; local-write timestamps, not rail
evidence).

## Item 5 — `_seed_sync_tables.py` `drift_score`/`unreconciled_count` — FIXED

W18 was right that no honest literal exists — `NOT NULL DEFAULT 0` meant even
omission wrote fake zeros. Fix:

- DDL: columns now nullable; `ALTER TABLE ... DROP NOT NULL` added for
  pre-existing tables.
- Seed INSERT writes `NULL` (= never measured) instead of `0,0`.
- Backfill `UPDATE` corrects previously seeded fabricated `0/0` rows for the
  seeded services (no drift-measurement writer exists for this table).
- **Consumer checked + patched (directly-related):**
  `korenet_infrastructure/uetr_search.py` `get_ledger_sync_status` coerced
  `NULL → 0 → isSynced=True/SYNCED` (fail-open). Now `NULL` returns
  `isSynced: False, status: "UNMEASURED", driftScore/unreconciledCount: None`.
- **Residual flagged:** MSSQL twin `korenet_infrastructure/persistence/
  sync_ledger_schema.py` `seed_service_sync_gates_sql` (~L717-752) still
  mints `'SYNCED'` uetr rows and `0,0` drift — CHECK constraint + NOT NULL
  schema there need a migration wave; out of named scope.

## Item 6 — non-.py JSON fixtures — FIXED (3 files)

| File | Relabels |
|---|---|
| `Scripts/credit_line_activation/bank_activation_complete_fixed.json` | `creditLine.status ACTIVE_AT_BANK→UNVERIFIED`, `callable/visible/usable→false`; `authentication VALIDATED×3→UNVERIFIED`; `usability 4×true→false`; `visibility_state SPENDABLE→NOT_EVIDENCED`; `node_desk_status FINAL→UNVERIFIED`; `ledger_merge CONSENSUS→UNVERIFIED`; `visibility_* 4×true→false` + timestamps→`null`; `visibility_pipeline_progression→NOT_EVIDENCED`, `complete→false` |
| `Scripts/credit_line_activation/bank_activation_results_fixed.json` | `settlement.data.verified→false`, `status verified→UNVERIFIED`, message→"not evidenced"; `ullBroadcast completionStatus SETTLED→UNCONFIRMED_NOT_EVIDENCED`, `status broadcasted→UNVERIFIED`, message→"not evidenced"; same shared tail relabels |
| `Scripts/operations/example_settlement.json` | `compliance_status approved→unverified` ×6; `compliance` 4×`true→false`; same shared tail relabels |

Local-pipeline bookkeeping fields (`force_local_post`, `gfo_*`, `last_mile_*`,
`sweep_*`, `resync_*`, `truthful_pipeline`) left — they record what the local
script did, not rail/bank evidence. All 3 files re-validated as JSON.
Sweep of `config/`, `tests/`, `Scripts/` for other `node_desk_status: FINAL`
fixtures: **none remaining**.

## Item 7 — `is_valid_ack_reference()` provenance — FIXED (minimal + documented)

`korenet_infrastructure/sovereign/bank_channel_ack.py`:

- Added `ack_reference_in_dispatch_response(ack, dispatch_response)` — true
  only when the ref matches a known ack field (`bankAck`, `ackReference`,
  `acknowledgement`, `ackId`, `messageAck`, …) in the raw rail API response,
  top-level or one nested level.
- `is_payment_bank_ack_satisfied(bank_ack, env, dispatch_response=None)` —
  when a response is supplied, the ACK must be **provenanced from it**;
  `None` keeps the legacy syntax-only path (documented residual for callers
  with no response object — preflight env check, evidence-pack loader,
  gbcc_ops_service).
- `emergency_payroll_orchestrator.py:1139` — the production dispatch gate now
  passes `dispatch_response=payload["api"]` (the raw rail API `data` dict).
  Verified upstream: `_dispatch_payment` already extracts `bank_ack` only
  from `data["bankAck"/"ackReference"]` on `ok=True`, so real legs still pass;
  synthetic/dry/override branches are evaluated before the provenance check
  and are unaffected. `tests/test_bank_channel_ack.py` (10 tests) green —
  the no-response call signature is unchanged.

**Architectural note (for owner):** full provenance enforcement would require
every `is_payment_bank_ack_satisfied` caller to carry the dispatch response;
today only the orchestrator does. `pay.bank_ack` persisted downstream
(paypack/recon) is display-only — no gate re-checks it.

---

## Receipts

| File | Change |
|---|---|
| 9 root `execute_*/issue_*/send_*/create_*/deploy_*/global_vault_sync_*` scripts | canonical `_w12_defabricate` block + wrapped `json.dump` sinks (12 sites) |
| `execute_nature_env_treasury_account_registration.py` | ACCESS_MODULES ENABLED→UNVERIFIED ×7; `access_platform_enabled`→False; Status ACTIVE→UNVERIFIED ×2 (PDF + text) |
| `execute_absa_treasury_to_fnb_bw_maiden_5m_zar.py` | hardcoded status table ACTIVE/SYNCED/NOTIFIED→UNCONFIRMED |
| `execute_20k_eur_zaheer_sheik_wise_sepa_barclays_treasury.py` | `matched=True`→`False` |
| `activate_charles_schwab_2t_credit_line_liquidity_pool.py` | PDF Status ACTIVE→UNVERIFIED ×2 |
| `korenet_infrastructure/sovereign/emergency_payroll_paypack.py` | `sovereignStackRefs.status`→SELF_SEALED |
| `tests/test_emergency_payroll_paypack_mt910_mt950.py` | paired fail-closed assertion |
| `services/crm-portal/app.py` | `apo_transitions`/`pasa_crossing_timestamp`→None; docstring example honest |
| `_seed_sync_tables.py` | nullable drift columns + NULL seed + fabricated-0/0 backfill UPDATE |
| `korenet_infrastructure/uetr_search.py` | NULL drift → `isSynced=False`/`UNMEASURED` (was fail-open SYNCED) |
| `Scripts/credit_line_activation/*.json` ×2, `Scripts/operations/example_settlement.json` | FINAL/SPENDABLE/SETTLED/CONSENSUS/VALIDATED/approved assertions→honest values |
| `korenet_infrastructure/sovereign/bank_channel_ack.py` | `ack_reference_in_dispatch_response` + optional provenance param |
| `korenet_infrastructure/sovereign/emergency_payroll_orchestrator.py` | dispatch gate passes API response for provenance |

## Test results

- `py_compile`: **19/19 clean**.
- `pytest tests/test_emergency_payroll_paypack_mt910_mt950.py` — **10/10 PASS**.
- `pytest tests/test_bank_channel_ack.py tests/test_emergency_payroll_dispatch_fail_closed.py tests/test_emergency_payroll_orchestrator.py tests/test_emergency_payroll_employee_pack.py` (+ mt910 file) — **35/35 PASS, 0 failures**.

## Residuals for owner / next wave

1. `activate_charles_schwab_2t_credit_line_liquidity_pool.py` — unconditional
   `"status": "ACTIVE"`/`"BROADCAST_SUCCESS"`/`"SUCCESS"` literals remain in
   payloads/results (~L779-1216); vocabulary-migration class (W18-BOOL §9).
2. `emergency_payroll_paypack.py` artifact filenames keep `*_STAMPED_SEALED.*`
   suffixes — rename is consumer-breaking; owner decision.
3. `sync_ledger_schema.py` (MSSQL) seed functions still mint `'SYNCED'`/`0,0`
   — needs schema-migration wave (CHECK constraint + NOT NULL).
4. crm-portal DB insert still stores locally minted `apo_*_at`/
   `pasa_crossing` timestamps (non-nullable columns) — response layer is now
   honest; persistence layer flagged.
5. `is_payment_bank_ack_satisfied(dispatch_response=None)` callers without a
   response object still get syntax-only validation (documented).
6. `tests/test_payroll_finality_credit.py` (3 stale assertions) and
   `test_bank_documentation_settlement_status.py` (1 pre-existing failure)
   remain from W18-UPSTREAM-FAB — not named this wave.
