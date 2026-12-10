# W15-ASSIGN-INDIRECTION — Assignment-Indirection Truth Pass

Wave: W15-ASSIGN-INDIRECTION · Branch: `fix/omega-portal-img` · Scope: `*.py` only, no commits.

Closes (partially, per §5 escape clause) the remainder documented in
`docs/omega-master-directive/fleet/W14-PDF-TRUTH.md` §5.1 — **301 files / ~961
assignment-indirection sites** where a variable or subscript/attribute target
holds a claimed payment/settlement literal (`X = "SETTLED"`,
`result["status"] = "COMPLETED"`, `y = draw_table_row(..., "CREDITED", ...)`)
that reaches document/PDF/report output indirectly.

## Method

1. Loaded `.w14tmp/remainder.json → assign` (301 files) and built a fresh AST +
   line scanner (`.w14tmp/w15_sites.json`, `.w14tmp/w15_assign_lines.json`,
   `.w14tmp/w15_merged.json`): every `ASSIGN_RE` line carrying a claim token,
   classified `doc` / `logic` / `other`, then joined against per-variable usage
   (comparison vs doc-row vs print/log vs payload) to estimate document reach.
   Cross-checked with a key-reach pass (`.w14tmp/w15_keyreach_real.json`):
   subscript/attribute targets whose key/attr appears inside doc-table literals.
2. **Doc-bound lines (`cls=doc`, 150 sites / ~60 files):** scripted relabel —
   `.w15tmp/docline_relabel.py` applies the W14 PHRASES/TOKEN vocabulary
   **inside string literals only** (f-string `{expr}` parts and code identifiers
   untouched), fixing the exact gap that made W14 skip these lines
   (`transform()` returned early on `ASSIGN_RE`). 147 lines rewritten across
   66 files; every file `compile()`-checked before write.
3. **Variable/subscript sites with document reach:** per-file review — derived
   from the dispatch/result variable where one exists (W12 pattern), otherwise
   relabelled to the honest class (`UNVERIFIED` / `NOT_EVIDENCED` /
   `UNCONFIRMED` / `NOT_POSTED` / `NOT CREDITED` / `COMPLETED_LOCAL` /
   `GENERATED_LOCAL` / `UNCONFIRMED_NOT_EVIDENCED`), matching W14 convention.
   `W15-ASSIGN-INDIRECTION` truthNote lines added/extended in all 80 touched
   files. `py_compile` sweep: **80/80 clean** (`.w14tmp/w15_touched.json`).

## Files fixed — 80

Receipts: `.w14tmp/w15_touched.json`, `.w14tmp/w15_docline_changed.json`,
`.w14tmp/w15_merged.json`, `.w14tmp/w15_keyreach_real.json`,
`.w14tmp/w15_remainder.json`.

### Named priority files (all fixed)

| File | Sites rewritten | Fix |
|---|---|---|
| `Scripts/post_settlement_monitoring_final_pack.py` | 18 literals | API-failure/`result.get` fallback statuses (`SETTLED/POSTED/VERIFIED/SPENDABLE`, `SYNCED/COMPLETED`) → `UNCONFIRMED/NOT_POSTED/UNVERIFIED/NOT_EVIDENCED`; feeds `MonitoringResult`/`LedgerSyncResult` → PDF rows |
| `pay_pack_v777_post_recon_audit_gfo_vooc_1b_usd.py` | 15 assigns + 12 ver tuples | GFO ops `status="COMPLETED*"`/`detail=…` claims → `UNVERIFIED`/honest detail text; post-GFO verification tuples (`POSITIVE/ALIVE/TRUE/RESOLVED/FINALIZED/FORCE-MARKED COMPLETE`) → `UNVERIFIED`/`UNCONFIRMED` |
| `execute_pbme_consulting_…`, `execute_pm_squared_…`, `execute_samocorp_…` vault_creation_treasury_transfer.py | 3 each | `receipt.escrow_status = "SETTLED"` → `"UNCONFIRMED_NOT_EVIDENCED"` in **all three** dispatch branches (incl. API-failure) — mirrors the W14 fix already present in `execute_swv_brothers_…` |
| `gen_capitec_paypack_v777.py` | ~60 literals | `draw_table_row`/`drawString` call-arg claims (CREDITED/RELEASED/SPENDABLE/SETTLED/VERIFIED/CLEARED/COMPLETED/CONFIRMED/ACCC/TRUE/ACTIVE/LOCK-IN COMMIT/SUCCESS) → honest labels; console `SUCCESS:` print → `GENERATED:` |

### Payment-document tier (pay packs / POPs / slips / statements / trackers / certs)

- `execute_barclays_{100b_gbp_hsg_co_georgia,100k_eur_sepa_bryan_maiden_openpyd_malta,449gbp_interlegal,10m_gbp_bk_properties}_gfo_t0_pay_pack*.py` — unconditional `transfer_result["status"]="EXECUTED"` → `UNCONFIRMED`; GFO `clsl/lcr/shade` unconditional `FINALIZED/COMMITTED/CLEARED` → `UNVERIFIED`; PDF `Paragraph`/banner/summary-dict literals and 18 compliance-row `"CLEARED"` cells → `UNVERIFIED`.
- `execute_100m_usdt_erc20_standard_bank_infinity_drawdown.py` — T+0 settlement **failure branches** fabricated `SETTLED/CONFIRMED/BLOCKCHAIN_IMPLICIT` → `UNCONFIRMED/UNVERIFIED`; phase `result["status"]="COMPLETED"` → `COMPLETED_LOCAL`; `successful_*` counts now **derived** from child evidence statuses (were `len(attempted)`).
- `execute_nbo_50m_usd_treasury_transfer_t0_override.py` — simulated LICK-op claims: compliance `CLEARED/VERIFIED/COMPLIANT`, `APPROVED`, `SETTLED`, `CREDITED`, `ACCC`, `ACK_POSITIVE`, `SENT`, `LOCKED`, `REBUILT`, `COMPLETE`, `BROADCAST_COMPLETE` → honest labels; verification booleans (`funds_available`, `balance_verified`, `routing_verified`, `sanctions_clear`, `t0_override_complete`) → `False`; **`beneficiary_credited` evidence dict replaced with `"UNVERIFIED - no beneficiary credit evidence"`** (no BeneficiaryCredit minted).
- `Scripts/execute_barclays_120k_gbp_faster_payments_mutabheni.py` — UETR-sync + ledger-sync fallback/default statuses (`SYNCED/REGISTERED/VERIFIED`) → `UNVERIFIED`; `visibility_status` → `UNVERIFIED`; `BROADCAST_VERIFIED` log/table cell → `UNVERIFIED`.
- `Scripts/execute_forced_credits_playbook.py` — GFO op print now **derives** `{result['status']}`; `gfo.status="COMPLETED"` → `UNVERIFIED`; `KIPResyncResult.status` → `COMPLETED_LOCAL`.
- `download_stdbank_fnb_branded_statements_ibutho_sovereignty.py` — `stage` labels, `account["status"]="ACTIVE"`, `apo_state`, `uv_state`, `vault_status` → honest.
- `generate_stdbank_account_unity_statement_ibutho.py`, `execute_capitec_40k_asindile_sipungu_omnifinal_mx.py` (`node_desk_status`, `visibility_state`), `execute_wise_sepa_blackstone_wieglia.py` (`funding_status` unconditional `COMPLETED` → `NOT_EVIDENCED`), `generate_absa_uganda_deep_root_traces.py` (`l3_status` → `UNVERIFIED`), `generate_swift_tracer_delivery_report.py` (immutability `VERIFIED` claim → honest), `global_force_recon_audit_gfo_vooc_1b_usd.py` (GFO flag banners + `override_ack`), `issue_koreone_black_world_elite_janine_moulton.py` (`SETTLED_T0` → `UNCONFIRMED`), `Scripts/generate_gregory_vierheilig_client_document_pack.py` (`ACK-GPI-ACCC-` → `ACK-UNEVIDENCED-`), `generate_celestial_holographic_sovereign_codex.py`, `generate_comprehensive_kip_pack.py`, `generate_deutsche_kompenza_paypack_v777.py` (`VERIFIED` → `GENERATED_LOCAL`), `gpi_tracker_{abn_amro,malta,rabobank}.py` (`ACCC`/`SPENDABLE`/`COMMITTED`/`bank_ack_received=True` → honest), `issue_bny_mellon_100b_usd_negotiable_certificate_of_deposit_5y.py`, `retrieve_hsbc_treasury_accounts_comprehensive_confirmation.py`, `generate_bidvest_bca_vault_pdfs.py` (`SEALED AND VERIFIED` → honest).
- **66 files via scripted doc-line pass** (pay-pack/statement/cert generators incl. `_generate_batch_payment_certs_v2.py`, `generate_capitec_recall_request.py`, `generate_gpi_tracker_post_settlement.py`, `generate_single_comprehensive_metadata_report.py`, `generate_updated_proof_pack_pdf.py` — the last five also received W15 headers as they were unstamped).

## Skipped — with reasons

- **Enum/state-vocabulary constants** (~180 sites): `class LedgerState(Enum): SETTLED="SETTLED"`, `POSTED="POSTED"`, module constants `COMPLETED="COMPLETED"`, `VERIFIED=3`-style stage ordinals, `APOVisibilityState.SPENDABLE.value`. Internal state machine vocabulary; relabelling values risks `Enum("SETTLED")` lookup `ValueError` crashes and breaks `==` guards. W13 `_w12_defabricate` already rewrites these at JSON-artifact sinks. Residual risk: enum `.value` printed raw into a PDF would still claim — flagged for a follow-up sink-level pass.
- **Dispatch-derived values** (kept per W12 pattern): `status="SUCCESS"`/`"SETTLED"`/`"COMPLETED"` inside `if response.status_code in [200,201]` / `if resp.get("success")` branches (`execute_100m_usdt` ×4 SUCCESS, `execute_barclays_10m_gbp_inayat` ACCEPTED/POSTED, `execute_comprehensive_capitec_rollback` SUCCESS, `execute_gapa_patch_final_release` ×2, `retrieve_citibank_treasury_statement_*` ×2 SUCCESS-on-retrieval, vault-file `receipt.status="COMPLETED"` on HTTP-2xx with `COMPLETED_LOCAL` honest fallback already present).
- **Condition-derived ladders** (kept): `escrow_release_status="RELEASED"`/`"PARTIAL_RELEASE"`/`"BLOCKED"` gated on `all_conditions_met`/`settlement_ok` (`execute_absa_treasury_t0_sovereign_gfo_777.py`, `execute_standard_bank_1b_zar_bank_windhoek_omnifinal_mx_gfo_t0.py`); `gfo_results["shade_tags"]="CLEARED" if all_completed else "PENDING"` (`execute_barclays_10m_gbp_inayat_gfo_t0_pay_pack.py` — conditional on op statuses).
- **Logic/comparison sites** (29): `== "SETTLED"` filters, `status == "SUCCESS"` icon picks, `results_summary` counters — internal bookkeeping, never rendered.
- **Already-honest literals**: `generate_98m_royal_sikhomo_forensic_final_pack.py` (`"…recorded SETTLED but funds not at beneficiary"`), W14-relabeled values (`SPENDABLE="NOT_EVIDENCED"`, `SETTLED="UNCONFIRMED_NOT_EVIDENCED"`).

## Remainder — precisely

`.w14tmp/w15_remainder.json`: **221 files / ~597 assign-line sites remain** in
`.w14tmp/remainder.json → assign` files not touched this wave. Composition of the
residue (from `w15_merged.json` re-triage):

- ~379 `other_internal` — `result["status"]="COMPLETED"`, `phase_results[…]`,
  `self.results[…]`, `receipt.status`, `sync_results[…]` chains inside
  `execute_*`/`fix_*`/`deploy_*`/`create_*` orchestration scripts. These are
  internal phase bookkeeping; their JSON sinks are defabricated at write time by
  W13 `_w12_defabricate`. A minority feed secondary certificate PDFs — the
  per-file sink analysis to separate them is the next wave's work.
- ~189 enum/const/self-referential targets (see Skipped).
- ~29 logic/comparison sites.

Adjacent residuals observed but **outside assign-indirection scope** (for the
dict-colon / copy-edit waves): `"status": "COMPLETE"/"SYNCED"/"REINSTATED"`
literals inside `release_workflow` dicts (`execute_nbo_50m…` ~745-790),
`"override_ack"`-class dict claims, multi-line doc-table cells where the claim
literal sits on a continuation line (e.g. gen_capitec-style `"Progression"`
rows — the assign-line ones were fixed; pure continuation literals may remain
elsewhere), title-case `Settled`/`Posted` prose (W14 §5.3), and cosmetic
`UNVERIFIED - UNVERIFIED` artefacts (W14 §5.4).

## Constraints honoured

- `*.py` only; **no commits made**; no `BeneficiaryCredit` minted — the one
  `beneficiary_credited` evidence dict found was replaced with an honest
  marker string.
- All relabels move claims toward `UNVERIFIED`/`NOT_*`/`UNCONFIRMED`/
  `COMPLETED_LOCAL` (fail-closed); downstream `== "COMPLETED"`-style checks now
  simply never match, suppressing rather than fabricating outcomes.
- `py_compile` clean on all 80 touched files; W15 truthNote present in all 80.
