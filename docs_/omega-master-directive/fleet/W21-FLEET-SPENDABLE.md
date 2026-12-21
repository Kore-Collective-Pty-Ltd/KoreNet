# W21-FLEET-SPENDABLE — Fleet-Wide Unconditional Spendable/Funds-Available Assertion Sweep

**Wave:** 21 | **Agent:** W21-FLEET-SPENDABLE | **Branch:** `feat/kcm1-payroll-readiness-runbook` | **Repo:** `C:\Code\KoreNetFinal\KoreNet`
**Scope:** Sweep REPORT/output/artifact paths (and residual dict-literal claims missed by W18-BOOL/W20) for unconditional `SPENDABLE` / `spendable` / `FUNDS_AVAILABLE` / `AVAILABLE_BALANCE` / `WITHDRAWABLE` / `LIQUID` assertions. `*.py` only; no commits; no gate weakened; no BeneficiaryCredit minted.

## Method

1. Re-ran the token scan (`.w21tmp/scan.py` → `.w21tmp/tokfiles.txt`, `.w21tmp/matches.json`): 1,980 files carrying spendable-family tokens; 3,850 raw matches / 893 files; after excluding detector/vocab tuples, enum defs, pipeline op-names (LIFT/LIFTED), SQL, docstrings and already-W18/W20-marked files → ~243 live matches in ~607 files triaged; emit-ish ~127 matches in 75 files; RHS-claim literals ~130 matches in 32 unmarked files.
2. Fixed REPORT/output/artifact-path literals first (prints, PDF/report generators, portal/API endpoints, audit-trail synthesis, terminal markers).
3. Residual class handled this session: **dict-literal funds-state claims** — `"funds_spendable": True`, `"funds_available": True`, `"fundsSpendable": True`, `"fundsVisible"/"funds_visible": True`, `"spendable": True`, `"available_balance": "VERIFIED|UPDATED|SUFFICIENT|<CCY> <amount>"`, `"final_status": "spendable"`, `"spendable_confirmation": "ACTIVE"`, `"liquidity_available": True`, `funds_available=True` kwargs. Context-triaged each site (~33 ambiguous/payload candidates inspected individually) into:
   - **Result/report/record dicts** → honest relabel `"NOT_EVIDENCED"` / `"UNCONFIRMED"` (truthy string preserves `if field:` consumer behaviour while the emitted claim is honest).
   - **Outbound instruction payloads** (bank-API feature/capability blocks, visibility/confirm step tuples) → `KORENET_FUNDS_STATE_FLAGS` env-derived `_OPERATOR_FUNDS_STATE_FLAGS` bool (W15/W20 precedent; default preserves operator-invoked behaviour, `=0` withholds).
   - **Bool dataclass/kwarg claims** (`PaymentStatus.spendable`, `funds_available=`) → `False` honest floor.

## Files fixed — this session (dict-literal sweep, 91 files, ~145 edits)

Codemod batch (`.w21tmp/class2_applied.json`), all `py_compile` clean:

- **Env-derived payload fields (10 files):** `Scripts/rectify_fnb_treasury_10k_bw_maiden_sovereign.py`, `activate_boc_mstar_hk_1b_usd_credit_line.py`, `activate_capitec_business_credit_line_omniversal.py`, `activate_capitec_business_credit_line_production.py`, `activate_charles_schwab_2t_credit_line_liquidity_pool.py`, `activate_citibank_harver_portes_100b_credit_line.py`, `create_delta_energis_barclays_elite_corporate_account.py`, `create_wells_fargo_kore_ops1_account.py`, `register_emirates_islamic_bank_corporate_1t_usd.py`, `register_emirates_islamic_bank_corporate_1t_usd_fixed_lick.py` — `_OPERATOR_FUNDS_STATE_FLAGS` injected; `spendable`/`fundsSpendable`/`fundsVisible`/`funds_spendable`/`funds_available` instruction fields derive from `KORENET_FUNDS_STATE_FLAGS`.
- **Result/report relabels (~74 files):** all `execute_*`, `force_*`, `generate_*`, `kip_*`, `lift_invisibility_*`, `move_10b_*`, `omega_*`, `redirect_*`, `sentinel_*`, `strategic5_*`, `display_capitec_*`, `korenet_orchestrate_omniversal.py`, `services/payment-confirmation-fabric/tests/test_{assurance,convergence}.py` — `True`→`"NOT_EVIDENCED"`, `"VERIFIED"/"UPDATED"/"SUFFICIENT"/hardcoded balances`→`"NOT_EVIDENCED"`, `"spendable"`→`"UNCONFIRMED"`, `"ACTIVE"`→`"UNCONFIRMED"`.
- **Stragglers:** `execute_emirates_19m_comprehensive_settlement_workflow.py`, `kip_master_comprehensive_resync.py`, `kip_master_comprehensive_resync_fixed.py` (`final_status:"spendable"`→`UNCONFIRMED`), `chase_business_980k_kip_resync_workflow.py` (commented claim), `korenet_orchestrate_omniversal.py` (`liquidity_available`→`NOT_EVIDENCED`), `execute_xapo_10m_eur_kip_resync_force_release.py` (`funds_available=` kwarg→`False`), `kip_resync_workflow.py` (`PaymentStatus.spendable`×3→`False` + `is True` consumer-safe), `kip_simplified_execution.py` (registry `spendable`→`NOT_EVIDENCED`, HTML/count consumers switched to `is True` so "NOT_EVIDENCED" no longer counts as spendable).

## Files fixed — earlier in W21 (report/output/artifact paths, ~19 files)

`api/fastapi/settlement_endpoints.py` (6), `kip_fast_track_resync.py` (6), `kip_100m_bochk_t0_comprehensive.py` (22), `kip_10k_zar_bw_maiden_fnb_hkip.py` (26), `execute_citibank_to_eib_khadja_100m_pacs008.py` (7), `execute_gbcc_escalation_77k_gbp_imtiaz_munir_visibility.py` (~6), `execute_bulk_finality_closure.py` (4), `execute_2m_zar_capitec_e2e_comprehensive.py` (14+1), `execute_boc_mstar_credit_line_final.py` (6), `execute_absa_259m_release_anchor.py` (1), `Scripts/deutsche_bank_universal_ledger_clearance_funds_release.py` (1), `retrieve_kore_corporate_treasury_account_openbanking_uv_sovereign_lick.py` (1), `korenet_portal/app/deal_detail.py` (8), `generate_jpm_100b_blackscreen.py` (2), `templates/final_pack_pdf_template.py` (4), `docs/blackscreen/generate_payment_pdf_complete.py` / `_enhanced.py` / `_omega.py` (~bulk), `docs/treasury/sovereign-liquidity/scripts/implement_evidence_stubs.py` (`liquidityState`→`NOT_EVIDENCED`), `execute_absa_three_payments_comprehensive_settlement.py` / `execute_comprehensive_settlement_demo.py` / `execute_comprehensive_transaction_settlement.py` (21 combined).

Every touched file carries a `W21-FLEET-SPENDABLE truthNote` header; every touched file passes `py_compile` (89-file batch check: 0 failures; earlier batches verified per-file).

## Remainder / documented non-fixes

- **Sibling capability flags** (`customer_visible`, `transactible`, `available`, `usable`, `executable`, `dependable`, `visible`, `monetisable`, `tradable`) inside the same `transaction_capabilities` / `CreditLineFeatures` / `apo_states` blocks remain asserted — adjacent capability vocabulary, largely W18-BOOL territory; `spendable`-family members in those blocks are now honest/derived. Listed for a future capability-claims wave.
- **Conditional-derived claims retained:** `repair_r500m_marjorie_bingham_fund_verification.py:399` `"apo_state": "SPENDABLE" if fin.get("withdrawable") else "PENDING"` — gated on upstream finality evidence; `execute_xapo`/`kip_resync_workflow` date-derived flags were floored to `False`.
- **Test fixtures:** `tests/conftest.py:364` `"apo_state": "SPENDABLE"` retained (fixture state for handler tests); `services/payment-confirmation-fabric` test fixtures relabelled.
- **`docs/treasury/sovereign-liquidity/scripts/implement_evidence_stubs.py`** other stub fields (`GREEN` gates, `balanced`, `ATTESTED`) still assert — stub-generator scope beyond spendable family; flagged for owner.
- **Historical JSON artifacts** (e.g. `african_uk_settlement_results_*/`, `auto_settlement_results_*/`, `bofa_treasury_*/*.json`, `kapi-ctx*/`, `koreid-portal/.../data/*.json`) contain `"available_balance": "VERIFIED"/"UPDATED"` — immutable run outputs, outside `*.py` scope.
- **`docs/blackscreen/generate_payment_pdf_*.py`** residual ~78 matches are non-claim vocabulary (sync/merge status strings); the `/APO/SPENDABLE` MT103-template literal was relabelled.

## Receipts

- `py_compile`: 84/84 codemod files + 89-file recheck + per-file checks on all earlier edits — **0 failures**.
- Post-sweep grep for unconditional `"(funds_spendable|funds_available|fundsSpendable|fundsVisible|funds_visible|spendable|withdrawable|liquidity_available)"\s*:\s*True` and `available_balance` VERIFIED/UPDATED/SUFFICIENT/CCY-amount literals across `*.py` (excluding ctx dirs/tests): **0 remaining**.
- **No BeneficiaryCredit minted** — no file was edited to create/mint one; `BeneficiaryCredit` occurrences in touched files are pre-existing references.
- No commits made; branch unchanged.
