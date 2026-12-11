# W17-ASSIGN-A — Assignment-Indirection Remainder (Final Pass)

Wave: W17-ASSIGN-A · Branch: `fix/omega-portal-img` · Scope: `*.py` only, **no commits**.
Third and final attempt at the W15-ASSIGN-INDIRECTION remainder
(`.w14tmp/w15_remainder.json`: 221 files / ~597 assign-line sites).

## Triage

1. Loaded `.w14tmp/w15_remainder.json → remaining_assign_files` (221) and
   `.w14tmp/w15_assign_lines.json`. Fresh re-scan of **current** sources
   (`.w14tmp/w17_rescan.py` → `.w14tmp/w17_still.json`) because W16 had already
   relabelled a subset of the stale site list: **575 claim-literal assign
   sites in 184 files** still carry asserted literals
   (`SETTLED/COMPLETED/VERIFIED/DELIVERED/LOCKED/SPENDABLE/ACCC/…`).
2. Document-reach analysis (`.w14tmp/w17_reach.py` → `w17_reach.json`,
   `w17_ctx.txt`): flagged sites whose target var/key appears within ±2 lines
   of `Paragraph(/Table(/drawString/elements.append/doc.build` sinks →
   84 candidate files; each candidate's context was then eyeballed
   (`.w14tmp/w17_doctier.txt` for the 43 certificate/POP/statement/generator
   files).
3. **Certificate/POP/statement tier (43 files / 70 sites)** fully reviewed.
   Most sites were skipped with reasons (below); ~20 real document-reaching
   claims fixed.
4. **Broadcast/delivery fabrication family** — the dominant residual class:
   unconditional `X[target] = "DELIVERED"` loops, `ull_data.append([target,
   "DELIVERED"])` PDF cells, `broadcast_status`/`network_delivery_status`/
   `delivery_status` kwargs, and `DELIVERED`/`ACK-POSITIVE`/`ALL_DELIVERED`
   literals in logs, prints and report strings — **42 files / 68 sites**
   rewritten `DELIVERED → UNVERIFIED` (script `.w14tmp/w17_delivered.py` →
   `.w14tmp/w17_delivered.json`). Every occurrence was verified unconditional
   or cosmetic-contradicting (W16 had already set the backing data to
   `UNVERIFIED`/`NOT_EVIDENCED` while leaving the rendered `DELIVERED`
   literals — this pass closes that gap). `DELIVERED_LOCALLY` and
   `DELIVERED (local)` scoped-local variants left intact.

## Files fixed — 55 (all `py_compile` clean, `.w14tmp/w17_touched.json`, `.w14tmp/w17_compile.json`)

### Certificate / POP / tracker / pay-pack tier

| File(s) | Fix |
|---|---|
| `gpi_tracker_{abn_amro,malta,rabobank}.py` | `clsl_status="LOCKED"` → `"UNVERIFIED"` (rendered into tracker output, e.g. `gpi_tracker_abn_amro.py:541`) |
| `execute_barclays_treasury_{10m_eur_intrabank,45m_eur_sepa_abnamro,45m_eur_swift_gpi_mt103_abnamro,50m_eur_sepa_atreides,50m_eur_sepa_rabobank,50m_eur_swift_gpi_mt103_rabobank}*.py` | `clsl_status="LOCKED"`/`lcr_status="COMMITTED"` → `UNVERIFIED`; `bank_ack_received=True` → `False`; `"beneficiary_credited": True` → `"UNVERIFIED"`; `network_delivery_status`/`ull_broadcast_status` → `UNVERIFIED` (via DELIVERED pass); 10m_eur also `status="COMPLETE"`→`COMPLETED_LOCAL`, `dissolution_status`/`master_vault_sync`/`pairing_reinstatement` → `UNVERIFIED` — all rendered via `psm.*` PDF summary rows |
| `resend_barclays_2x500k…paypack_v777.py`, `resend_deutsche_bank_50k…paypack_v777.py`, `send_citibank_5m…paypack_v777.py`, `execute_deutsche_bank_50k…omnifinal_mx_t0.py` | `broadcast_status`/`finalization_status="LOCKED_IN"` → `UNVERIFIED`; `all_systems_synchronized=True` → `False` |
| `generate_kip_report_pack_pdf.py` | hardcoded `'✅ APPROVED'` per signer → `'UNVERIFIED'` (was unconditional for every signer in `compliance_verification['signers']`) |
| `generate_mt950_charles_schwab_production.py` | empty-response default `{"status": "success"}` → `{"status": "UNVERIFIED", "error": "empty response body"}` |
| `issue_bofa_jpm_8_ncds_lauren_capital_500m_each.py` | fabricated `"acknowledgments_received": 12` → `"UNVERIFIED"`; unconditional `global_operation["status"]="SUCCESS"` → `"COMPLETED_LOCAL"` |
| `execute_uganda_treasury_transfers_100k_10m.py` | certificate paragraph claiming "certifies the successful execution and settlement… Funds are now VISIBLE, DEPENDABLE, AVAILABLE, and SPENDABLE" → honest "locally generated instruction pack… all rail outcomes are UNVERIFIED / NOT_EVIDENCED" |
| `retrieve_stdbank_ops_accounts_mt950_bank_connector.py` | `results[target]="DELIVERED"` → `UNVERIFIED`; `"status": "ALL_DELIVERED"` → `ALL_UNVERIFIED` |
| `Scripts/global_visibility_infinity_pp.py` | APO pipeline terminal `tx.apo_visibility_state = SPENDABLE.value` (×2: normal ladder + blocked-state override) → `"UNVERIFIED"` — every transaction was unconditionally promoted to SPENDABLE and rendered into the visibility PDF |

### Orchestrator document-reaching claims

| File(s) | Fix |
|---|---|
| `execute_global_force_kip_resync.py` | 15 fabricated op-result attestations → honest: `aml/kyc_status VERIFIED`→`UNVERIFIED`, `vault_sync/master/balkc sync SYNCHRONIZED`→`UNVERIFIED`, `kore_ledger SYNCED`→`UNVERIFIED`, `gl discrepancies:0`/`RECONCILED`→`UNVERIFIED`, `anchor ANCHORED`→`UNVERIFIED`, `protection PROTECTED`→`UNVERIFIED`, `analysis/rebuild/dispatch COMPLETE`→`COMPLETED_LOCAL`, `finalization FINALIZED`→`COMPLETED_LOCAL`, `ull_hubs_notified=6`→`"UNVERIFIED"` |
| `execute_scb_botswana_50m…t0.py`, `execute_bob_treasury_50m…t0.py` (twins) | `gfo/omnifinal/release/kip_results["status"]="COMPLETED"` → `UNVERIFIED`; `omnifinal final_state "OMNIFINAL_MX_COMPLETE"` → `UNVERIFIED`; `result.mx_status`/`result.status` → `COMPLETED_LOCAL`; `api_result.get("status","executed")` default → `"UNVERIFIED"` (×2 each) — all feed `generate_comprehensive_pdf(result)` Pay Pack |
| `execute_treasury_settlement_loop_closure.py` | `vault_result["status"]="COMPLETED"`→`COMPLETED_LOCAL`; `ops_confirmation="RECEIVED"`→`NOT_EVIDENCED` (×2, rendered into summary PDF rows) |
| `execute_absa_jukruti_100m_4b_zar_t0_settlement.py` | `sentinel_state.kore_status="VERIFIED"` → `UNVERIFIED` |
| `execute_gpi_account_orchestration.py` | unconditional `reconciliation_status="RECONCILED"` (after printing `[check] …: OK` for checks never performed) → `UNVERIFIED`; downstream `== "RECONCILED"` counter now counts 0 |

### Broadcast/delivery family — 42 files (see DELIVERED pass)

Unconditional or cosmetic `DELIVERED` claims → `UNVERIFIED`, incl. PDF table
cells: `execute_{100k_zar_visa,5000_credit_restore,fnb_60k,fnb_treasury_950m,
nedbank_treasury_950m,post_transfer_workflow_both_24b,global_maximum_
enhancement_deployment}*.py`; result-dict claims: `execute_{3_urgent_sepa,
3t_barclays,bofa_treasury_47m,bofa_treasury_49626,cbk,deutsche_bank_50k,
gfo_orchestrator,global_force_kip_resync,wells_fargo,barclays_treasury_77k}*`;
logs/prints/reports: `execute_{barclays_100b,capitec_5_25m,citibank_600m,
comprehensive_global_operations,fnb_treasury_950m,gpi? no—gpi_genesis,
jpm_treasury_12m,jukruti_4_1b,wieglia_abn_amro,resend_50k_fedaykin,
uganda_kip_resync}*.py`, `force_final_{recon,re}…_gfo_vooc_1b_usd.py`,
`gpi_genesis_orchestrator.py`, `execute_global_{sync,vault_orchestration}.py`.

W17 truthNote header added to all 55 touched files (inline markers already
present in `execute_uganda_treasury_transfers` and
`Scripts/global_visibility_infinity_pp.py`).

## Skipped — with reasons

- **Enum/state-vocabulary constants** (~180 sites): `POSTED="POSTED"`,
  `SETTLED="SETTLED"`, `VERIFIED="VERIFIED"`, `SPENDABLE="SPENDABLE"`,
  `APOVisibilityState.*`, `LedgerState`/`APOStatus` members — internal state
  machine vocabulary; relabelling values risks `Enum(...)` lookup crashes
  (W15 convention). Residual: enum `.value` rendered raw — the two
  document-reaching `.value` sites in `global_visibility_infinity_pp.py`
  WERE fixed; remaining enum uses are comparison/lookup only.
- **Dispatch-derived values** (W12/W15 keep-pattern): `api_status="SUCCESS"`
  on real HTTP 2xx (`execute_cbk` ×4, `issue_emirates_islamic` ×4,
  `issue_jpm_bofa`, `generate_release_workflow` `api_status`,
  `generate_jukruti/morgan_stanley` `verification_status="VERIFIED"` on 2xx,
  `swv_brothers` `result["status"]="ACTIVE"/"REGISTERED"/"COMPLETED"` and
  `receipt.status="COMPLETED"` all inside `if response.status_code in
  [200,201]` branches), conditional ladders (`status="SUCCESS" if
  api_resp.get("success")`, `"CLEARED" if all_completed`,
  `derived_status="EXECUTED" if any_success`, `status_tag="CONFIRMED" if
  confirmed`, `symbol="VERIFIED" if status`, `status_icon` derived from
  pipeline `qualified` flags).
- **Internal bookkeeping** (~380 sites, the W15 remainder core):
  `self.results[...]`, `*_results["status"]="COMPLETED"`,
  `phase_results[…]`, `OPERATION_RESULTS[…]`, `sync_results[…]`,
  `receipt.status`, `result["status"]="COMPLETED"` inside
  `execute_*/fix_*/deploy_*/create_*` orchestrators — phase bookkeeping whose
  JSON sinks are defabricated at write time by W13 `_w12_defabricate`
  (verified present, e.g. `execute_98m_eur…:2297`, `execute_7777777…:542`).
  Per-file sink analysis to prove none reach a PDF is the remaining work —
  see Remainder.
- **Logic/comparison sites**: `== "SETTLED"` filters, `status == "COMPLETED"`
  colour/icon picks (`execute_truist…` ×4, `generate_marjorie_bingham…`,
  `generate_sa_universal…` ×2), SQL `eb.status='ACTIVE'` filter,
  argparse help text.
- **Already-honest / derived-from-evidence**: `generate_98m_royal_sikhomo`
  forensic note, `verify_bundle.py` verdict (computed from real hash
  checks), `Scripts/generate_absa_zambia` ("TO BE CONFIRMED…REQUIRED"),
  `generate_evidence_pack_20261123_abn_amro` incident headers (historical
  provenance statements), `generate_jpm_trade_kyc` board-resolution
  narrative, `generate_ithala_combined_pdf` feature table (booleans loaded
  from evidence JSON), mt950 `uv_table_data` header `"Verified"` column
  (cells already `UNVERIFIED`), `post_settlement_monitoring_*` enum consts,
  `fix_outstanding_ledger_cascading` `status_label` (derived from
  `all_resolved`).

## Remainder — precisely

`.w14tmp/w17_still.json` (fresh scan) minus `.w14tmp/w17_touched.json`:
**~130 files / ~490 sites remain**, composition:

- ~430 internal-bookkeeping assigns (`*_results["status"]="COMPLETED"`,
  `self.results[…]`, `receipt.status`, `result[…]` chains) in
  `execute_*/fix_*/deploy_*/create_*` orchestrators — believed defabricated
  at JSON sinks (W13), but **not individually proven non-document-reaching**;
  the per-file sink analysis is genuinely the next wave's work.
- ~40 enum/const/self-referential targets (W15 skip-class).
- ~20 logic/comparison sites.

Adjacent residuals observed (outside assign-indirection scope, for the
dict-colon/copy-edit waves): `"final_status": "TRANSACTION_COMPLETE"` /
`"ACK_RECEIVED"` dict literals in `execute_post_mt199_workflow.py` (rendered
at L706/L1009), `SETTLEMENT_WORKFLOW` step-status constants in
`generate_marjorie_bingham_blackscreen_hires_pdf.py` (rendered raw at L276),
`gfo_orchestrator.py` sibling fabricated fields not on assign lines
(`restrictions_revoked=47`, `kip_nodes_resynced=18`, `ull_hubs_verified=6`,
`resync_status="SYNCHRONIZED"`, `integration_status="PERMANENT"`,
`clsl_status="UNLOCKED"`), `"sync_status": "ALL_DELIVERED"`-class dict
literals elsewhere, and title-case `Settled`/`Posted` prose (W14 §5.3).

## Constraints honoured

- `*.py` only; **no commits**; **no `BeneficiaryCredit` minted** — the six
  `"beneficiary_credited": True` fabrications found were replaced with the
  string `"UNVERIFIED"`, never a credit record.
- All relabels fail closed (`UNVERIFIED`/`NOT_EVIDENCED`/`UNCONFIRMED`/
  `COMPLETED_LOCAL`); downstream `== "RECONCILED"`/`== "COMPLETED"` guards now
  match nothing, suppressing rather than fabricating outcomes.
- `py_compile` clean: **55/55** (`.w14tmp/w17_compile.json`).

## Receipts

`.w14tmp/w17_{triage,triage2,reach,ctx,doctier,rescan,still,delivered,edits,
kipresync,botswana,touched,compile}.py/.json/.txt`
