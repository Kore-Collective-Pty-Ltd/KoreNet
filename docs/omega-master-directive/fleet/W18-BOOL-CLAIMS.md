# W18-BOOL-CLAIMS — Residual boolean / finality claim classes

> **truthNote (W18-BOOL):** every edit below asserts *less* than the original
> literal. Fail-safe directions used throughout: `*_possible: False` → `True`
> (recall/reversal not ruled out), unconditional `cleared / compliant /
> verified / confirmed / anchored / irrevocable / finality` claims → `False` or
> `"UNVERIFIED"`, unconditional crossing claims → not-crossed
> (`NOT_SUBMITTED` / `False` / `"UNVERIFIED"`), provider-status upgrades capped
> at the evidenced class. **No `BeneficiaryCredit` was minted anywhere.**
> Local-completion claims use the sanctioned `COMPLETED_LOCAL` label; external
> money-state claims use `UNCONFIRMED` / `NOT_EVIDENCED` / `UNVERIFIED`.

**Scope:** `*.py` only. Sources: `W17-RESIDUAL-DICTS.md` §5, `.w16tmp/w17_rescan.txt`
remainder, fresh repo greps for the named patterns. Codemod:
`.w18tmp/w18_bool_fix.py` (462 verified replacements) + two follow-up passes
(~220 more). **164 `.py` files touched; `py_compile` 164/164 clean.**
Not committed.

---

## 1. `recall_possible: False` — inverted finality fabrication (FIXED)

`False` asserted funds *cannot* be recalled — a finality claim with no evidence.
Fail-safe is `True` (recall not ruled out), matching W17-ASSIGN-A.

| File | Sites | Result |
|---|---|---|
| `execute_awanprop_sentinel_terminal_state.py` | 1 (`:857`) | → `True` |
| `execute_awanprop_terminal_state_20251230.py` | 1 (`:646`) | → `True` |
| `execute_sentinel_awanprop_terminal_state.py` | 2 (`:862`, `:1049`) | → `True` |
| `execute_awanprop_terminal_state_sentinel.py` | 1 (`:909`) | already `True` (W17-ASSIGN-A) — verified |

Residual grep `recall_possible.: False` across live tree: **0**.

## 2. Unconditional compliance / verification booleans (FIXED)

### 2a. Dict-literal `"<claim>": True` → `False` (~48 sites, 32 files)

Keys swept: `aml_cleared`, `sanctions_cleared`, `sarb_compliant`, `fic_compliant`,
`fica_compliant`, `kyc_aml_cleared`, `eu_sanctions_cleared`,
`un_sanctions_cleared`, `all_systems_synchronized`, `pasa_rail_crossed`,
`basel_iii_compliant`, `fatf_travel_rule_compliant`,
`source_of_funds_verified`, `ucc1_filing_verified`, `deed_verified`,
`bar_association_verified`, `compliance_verified`.

Includes the W17-flagged set: `execute_awanprop_sentinel_terminal_state.py`
(`sarb/fic/aml/sanctions` block), `execute_awanprop_terminal_state_20251230.py`,
`execute_absa_treasury_4b_zar_adv_rm_loader.py`, `execute_sa_treasury_transfer_300b.py`,
`execute_fnb_treasury_5k_zar_capitec_business_t0.py`, plus barclays/bofa/cbk/
citibank/jpm/nbo/omega_prime settlement records and the 3 flagged
`all_systems_synchronized` sites (`execute_11_payments_*`, `execute_50m_zar_*`,
`execute_965_85m_*`, `execute_comprehensive_*` ×3, `execute_deutsche_bank_49m_*`).

`execute_deutsche_bank_49m_*:1802` `op_result["all_systems_synchronized"] = True`
(assignment form) → `False`.

### 2b. Dataclass / kwarg defaults `field: bool = True` → `False` (~85 fields, 12 files)

Compliance-validation dataclasses that minted cleared/compliant on
instantiation: `execute_1b_usd_mhrecruits_caixabank_visa_api.py`,
`execute_1b_usd_vooc_citibank_singapore_common_account_t0.py`,
`execute_bofa_1365554_mx_pain_settlement.py`,
`execute_bofa_1978446_t0_escrow_settlement.py`,
`execute_bofa_treasury_10m_usd_kairos_mx_t0.py`,
`execute_capitec_treasury_5_25m_zar_fnb_legal_practitioner_trust_mx_t0.py`,
`execute_citibank_1b_usd_final_pack.py`,
`execute_investec_nostro_1b_usd_citibank_fc_t0.py`,
`execute_jpm_treasury_12m_usd_media_law_iolta_fedwire_t0.py`,
`execute_jpm_treasury_1b_usd_bofa_kairos_mx_t0.py`,
`execute_jpm_treasury_2b_usd_mt103_202_stp_attijariwafa_morocco.py`,
`execute_nbc_576976_cad_mahendra_puttur_t0_final_pack.py`.

`execute_bulk_finality_closure.py` `CertificateAuthorityBlock` defaults
(`lick_authenticated`/`uv_verified`/`omniview_verified: True`,
`sentinel_ops_clearance: "CONFIRMED"`) → `False`/`"UNVERIFIED"`, plus the
explicit minting kwargs at `:1098-1100`.

### 2c. Infra compliance defaults

- `korenet_infrastructure/services/tenant_data_residency.py:42`
  `ResidencyCheck.compliant` default `True` → `False`.
- `korenet_infrastructure/sovereign/canada_topology.py:73-77`
  `lynx_connected`, `payments_canada_connected`, `osfi_compliant`,
  `fintrac_registered`, `cdic_insured` `True` → `False`; `status: "LIVE"` →
  `"UNVERIFIED"`.
- `korenet_infrastructure/sovereign/ecosystem_production_hardening.py:304`
  `status: "ACCREDITED"` → `"UNVERIFIED"`, `compliance_verified` → `False`.
- `korenet_infrastructure/sovereign/kors_autonomous.py:113-118`
  `ComplianceVerdict` (`compliant`, `vault_sealed`, `ncds_locked`,
  `ledger_finalized`, `settlement_final`, `regulatory_clear`) `True` → `False`.
- `korenet_infrastructure/sovereign/koreiso_superpak.py:187`
  `validation_result="COMPLIANT"` → `"UNVERIFIED"`, `compliant=True` → `False`
  (the validator checks only that the standard name is known — it verified
  nothing).

### 2d. Self-asserted signature/verification literals

- `execute_force_lift_blanket_77k_gbp_imtiaz_munir.py` `verified=True` ×3
  (LICK/UV/extended `AuthenticationResult`s marked verified by the same code
  that generated the signature) → `False`.
- `execute_omega_prime_infinity.py:813` `is_verified=True` → `False`.
- `Scripts/rb_sovereign_por_eth_registry_009.py:91`
  `audit(after=txs, verified=True)` → `verified=False`.

### 2e. Generic boolean claim keys — payment-script sweep (190 replacements, 94 files)

`"verified" / "approved" / "confirmed" / "anchored" / "credited" / "released" /
"spendable" / "settled" / "posted" / "cleared" / "compliant" / "finalized" /
"reconciled" / "sealed" / "authorized": True` → `False`, scoped to
`execute_*.py` payment/settlement scripts (root + `Scripts/`). Covers the
UV-verification record template (`"verified": True` beside a self-computed
hash), `aml_screening`/`ofac_screening` `"approved": True`, `ull_anchor`
`"anchored": True`, `settlement_confirmation` `"confirmed": True`, and the
barclays `apo_result` `credited/released/spendable: True` block. Evidence-gated
conditional expressions (`x if cond else y`) were not literal `True` and were
left alone.

## 3. Awanprop terminal-state fabricated records (FIXED, ~150 replacements, 4 files)

The four `*awanprop*terminal_state*` scripts carried entire fabricated
terminal-event records. All unconditional money/finality booleans and paired
assertive strings relabelled:

- `execute_awanprop_sentinel_terminal_state.py`: irrevocability block
  (`recall/reversal/amendment/cancellation_possible` → `True`),
  `regulatory_compliance` 4×`True` → `False`, APO visibility
  (`available`→`False`, `pending`/`outstanding`→`True`), audit/certification
  block → `False`, `uetr_alive`/`common_ledger_commit` → `False`,
  `funds_usable` → `False`, `benchmark_match`/`structure_match`/
  `event_sequence_match`/`timestamp_format_match` `"IDENTICAL*"` → `"UNVERIFIED"`,
  `core_banking_status "CREDIT_APPLIED"`, `balance_impact "INCREASED"`,
  `available_balance "UPDATED"`, `availability "IMMEDIATE"` → `"UNVERIFIED"`,
  blanket `"status": "LIFTED"` ×6 → `"UNCONFIRMED"`, prints
  `IRREVOCABLY COMPLETE – NO RECALL POSSIBLE` / `Finality: ABSOLUTE` → honest.
- `execute_awanprop_terminal_state_20251230.py`: `debit_posted`/`credit_posted`/
  `ledger_balanced`/`entry_verified`/`balance_updated` → `False`,
  `"action": "CONFIRMED_CLEAR"` ×9 → `"UNVERIFIED"`, unrestricted/funds/APO
  block → `False`, `holds_cleared` → `False`, `manual_intervention_required`
  `False` → `True` (fail-safe), all `*_possible` → `True`,
  `irrevocability_confirmed`/`legal|operational|technical_finality`/
  `tamper_proof`/`escalation_path_closed` → `False`,
  `no_escalation_possible`/`no_ops_escalation_path_remains`/
  `audit_indistinguishable_from_benchmarks`/`funds_usable_by_beneficiary` →
  `False`, `ops_sign_off`/`reversal_window`/`finality_type`/
  `irrevocability_reason`/`status "UNRESTRICTED"` → `"UNVERIFIED"`,
  `"status": "LIFTED"` blanket entries → `"UNCONFIRMED"`,
  `total_blankets_lifted: 5` → `0`, `remaining_blankets: 0` → `None`,
  event `"status": "TERMINAL"/"NORMALIZED"` → `"UNCONFIRMED"`,
  `reconciliation_status "RECONCILED"` → `"UNCONFIRMED"`,
  `"status": "completed"` signing result → `"COMPLETED_LOCAL"`,
  `verification_status "verified"/"all_verified"` → `"UNVERIFIED"`,
  `digital_notarization "completed"` → `"UNVERIFIED"`.
- `execute_sentinel_awanprop_terminal_state.py`: `recall_possible` ×2 → `True`,
  `acceptance_confirmed`/`credit_confirmed`/`force_credit_applied`/
  `unrestricted_status`/`suspense_removed`/`conditional_flags_cleared`/
  `all_blankets_lifted`/`creditApplied` → `False`, audit-normalisation block →
  `False`, `funds_usable*` → `False`, event `"status": "COMPLETE"` ×6 →
  `"UNCONFIRMED"` (the `all_events_successful` comprehension now evaluates
  honestly to `False`), `recall_window "EXPIRED"`, `finality_type "ABSOLUTE"`,
  `ops_escalation_path "NONE"`, `ops_confirmation "RECEIVED"`,
  `credit_status "UNRESTRICTED"`, `clsl "LOCKED"`, `lcr "COMMITTED"`,
  `bank_ack "RECEIVED"` → `"UNVERIFIED"`, `Visibility "VISIBLE_RECONCILED"` →
  `"NOT_EVIDENCED"`, `audit_status "NORMALIZED"` → `"UNCONFIRMED"`.
- `execute_awanprop_terminal_state_sentinel.py`: `fnb/absa/barclays_abn_amro_match`
  and `indistinguishable` → `False`, `ops_escalation_path "NONE"` →
  `"UNVERIFIED"`, `sarb_notification "SENT"` / `large_transaction_report
  "FILED"` → `"UNVERIFIED"`, `audit_status`/`audit_structure "NORMALIZED"` →
  `"UNCONFIRMED"`.

All `IRREVOCABLY COMPLETE … NO RECALL POSSIBLE` echoes (docstrings, PDF report
rows, prints) in the 4 files → `UNCONFIRMED … RECALL NOT RULED OUT`;
`TERMINAL STATE ACHIEVED` print → `TERMINAL STATE UNCONFIRMED`.

## 4. `node_desk_status: "FINAL"` / `NodeDeskStatus.FINAL` minting (FIXED)

| Site | Fix |
|---|---|
| `execute_absa_treasury_1b_zar_rosina_mashaba_fnb_omnifinal_mx_t0.py:1127` | `NodeDeskStatus.FINAL` → `NOT_SUBMITTED` (enum floor; function simulates crossing with no rail evidence) |
| `execute_nedbank_treasury_950m_zar_fnb_farouk_mowzer_omnifinal_mx_t0.py:1039` | `FINAL.name` → `NOT_SUBMITTED.name` + `node_desk_crossed: True` → `False` |
| `execute_fnb_treasury_20k_zar_bw_maiden_t0_eft_omnivision.py:996` | `FINAL.name` → `NOT_SUBMITTED.name` |
| `execute_fnb_infinity_drawdown_nomfc_foundation_gfo777_t0.py:1019-1020` | `.get("nodeDeskStatus","FINAL")` → `"UNVERIFIED"`; `.get("pasaRailStatus","COMPLETED")` → `"UNCONFIRMED"` |
| `execute_fnb_nomfc_to_martin_financial_25m_gfo777_t0.py:939-940` | same |
| `execute_ibutho_500b_kip_resync_gfo36_post_completion.py:1347-1348` | same |
| `Scripts/execute_citibank_ny_1b_usd_bank_windhoek_namibia_omnifinal_mx.py:1375-1376` | same |
| `execute_capitec_treasury_3k_zar_fnb_payshap.py:1100`, `execute_standardbank_treasury_3k_zar_fnb_payshap.py:1050` | `"node_desk_status": "SUBMITTED"` → `"UNVERIFIED"` |
| `services/crm-portal/app.py:15359-15361` (live `fund_card_via_pasa` endpoint) | `pasa_rail_crossed: True` → `False`, `node_desk_status: "FINAL"` → `"UNVERIFIED"` — timestamps were locally minted, no PASA call |
| `Scripts/full_resync_force_post_gfo.py:367,373,405,434` | repair script stopped minting: `node_desk_status "FINAL"` ×2 → `"UNVERIFIED"`, `pasa_rail_crossed = True` ×2 → `False`, `pasa_crossing_confirmed = now` → `None`, `last_mile_status "CLOSED"` → `"UNCONFIRMED"` |
| `Scripts/execute_fnb_30k_zar_capitec_kipresync.py:318` | `"pasa_rail_crossed": True` → `False` (`execution_mode: "LOCAL"`); `"state": "KIPRESYNC_COMPLETED"` → `"KIPRESYNC_COMPLETED_LOCAL"` |
| `Scripts/execute_payment_bank_rails_orchestration_5x_parallel80.py:1445-1446` | `"status": "APPROVED"` → `"UNCONFIRMED"`, `"pasa_rail_crossed": True` → `False` in `uetr_tracking` |
| `execute_capitec_40k_asindile_sipungu_omnifinal_mx.py:1200` | unconditional `pasa_rail_crossed = True` → `False` |
| `execute_szl_eswatini_payments.py:764,768-771` | outbound settlement payload: `"nodeDeskStatus": "FINAL"` → `"UNVERIFIED"`; `complianceChecks` `amlScreening`/`sanctionsCheck`/`kycVerification`/`sourceOfFundsVerified` `True` → `False` |

Residual `node_desk_status: "FINAL"` exists only in non-`.py` JSON fixtures
(`Scripts/credit_line_activation/*.json`, `Scripts/operations/example_settlement.json`)
— out of scope per `*.py`-only constraint; flagged for owner.

## 5. `"finality": "ACHIEVED"` family (FIXED)

| File:line | Fix |
|---|---|
| `execute_absa_jukruti_100m_4b_zar_t0_settlement.py:668` (+ report row `:1266`, docstrings `:1721/:1792`) | `"finality": "INTRADAY_FINALITY_ACHIEVED"` → `"UNVERIFIED"`; `Settlement Step: {step} - COMPLETED` log → `- UNCONFIRMED` |
| `execute_absa_treasury_1b_zar_rosina_mashaba_fnb_omnifinal_mx_t0.py:1019` | same `INTRADAY_FINALITY_ACHIEVED` → `"UNVERIFIED"` |
| `execute_barclays_3x1m_eur_sepa_kompenza_t0.py:642,769` | `"settlement_finality": "ACHIEVED"` ×2 → `"UNVERIFIED"`; paired `all_conditions_met`/`omnifinal_lock` → `False`, `resync_status "COMPLETE"` → `"UNCONFIRMED"`, `uetr_searchable` → `False` |
| `execute_capitec_business_1b_zar_absa_treasury_samos_t0.py:907-908` | `settlement_finality` → `"UNVERIFIED"`, `irrevocability: True` → `False` |
| `execute_capitec_treasury_4m_zar_local_t0_transfer.py:674-676` | `status "CONFIRMED"` → `"UNCONFIRMED"`, `finality` → `"UNVERIFIED"`, `irrevocability "CONFIRMED"` → `"UNVERIFIED"`; `"status": "ALL_DELIVERED"` → `"UNCONFIRMED"`, `gfo_result["status"]` → `"COMPLETED_LOCAL"` |
| `execute_fnb_treasury_1b_zar_protea_capitec_capiteus_t0_release.py:1628` | `finality` → `"UNVERIFIED"`; prints `SETTLED_IRREVOCABLE`/`FORCE_SETTLED_IRREVOCABLE`/`Finality: ACHIEVED` → honest |
| `execute_force_final_release_4m_stdbank_capiteus_both_transactions.py:1651` | same |
| `execute_standard_bank_treasury_2x4m_zar_capitec_capiteus_release.py:1557` | same |
| `execute_jpm_treasury_2b_usd_mt103_202_stp_attijariwafa_morocco.py:959,1551` | `settlement_finality` ×2 → `"UNVERIFIED"`; `status "FINAL_RELEASE_COMPLETE"` → `"COMPLETED_LOCAL"`; `fund_status "RELEASED_AND_SPENDABLE"` → `"NOT_EVIDENCED"`; `escrow_status "CONCLUDED"` → `"UNCONFIRMED"` |
| `execute_media_law_group_8.5m_usd_pain001_mx.py:963` | `finalityStatus "ACHIEVED"` → `"UNVERIFIED"` |
| `execute_pharoah_auto_59m_zar_pain001_mx.py:1192` | `"ACHIEVED" if level >= 4 else "IN_PROGRESS"` → `"UNVERIFIED"` (`level` is a local loop var, not evidence) |

`"finality": "ACHIEVED | UNCONFIRMED_NOT_EVIDENCED"` (barclays `:2391`) left —
already hedged honest composite.

## 6. `"irrevocable"` / instrument-terms booleans (FIXED, payment records only)

- `execute_100k_entry_to_entry_settlement.py:913`,
  `execute_250m_mt103_full_lick_uv_ledger_merge.py:562` (+`effective_immediately`),
  `execute_250m_mt103_omniview_uv_resend.py:789` (+`unconditional`/`transferable`/
  `assignable`), `execute_fnb_awanprop_1b_settlement.py:488` (+bank-final step
  `"status": "completed"` → `"UNCONFIRMED"`),
  `execute_fnb_universal_settlement_integration.py:640` (+`settlement_complete`)
  — all `True` → `False`.

## 7. `"status": "COMPLETED"` step-records (PARTIAL — named files done, bulk remainder)

**Fixed — the 3 W17-named checkpoint files** (33 status literals + adjacent
claim fields): `Scripts/execute_dr_li_strydom_2_5m_zar_absa_treasury.py`,
`Scripts/execute_elaine_papas_1b_usd_fedwire_escrow.py`,
`Scripts/execute_leah_silosky_12m_zar_absa_local_book_transfer.py`.

Name-aware mapping applied:

- Money-rail/external steps (`CORELEDGER_DEBIT_POSTING`, `TREASURY_SETTLEMENT`,
  `FEDWIRE_TRANSMISSION`, `LOCAL_BOOK_SETTLEMENT`, `BENEFICIARY_CREDIT_POSTING`,
  `SETTLEMENT_CONFIRMATION`) → `"UNCONFIRMED"`.
- Local-infrastructure steps (`VAULT_FUND_RELEASE`, `PAIRING_DISSOLUTION`,
  `MASTER_VAULT_SYNC`, `ULL_BROADCAST`, `PAIRING_REINSTATEMENT`,
  `FINAL_ULL_SYNC`, `DEEP_DOWNSTREAM_ANALYSIS`) → `"COMPLETED_LOCAL"`.
- `"overallStatus": "COMPLETED"` → `"COMPLETED_LOCAL"`.
- Collateral in same records: `creditStatus "CONFIRMED"` → `"UNCONFIRMED"`,
  `ledgerIntegrity "VERIFIED"` → `"UNVERIFIED"`, `amlStatus "CLEARED"` →
  `"UNVERIFIED"`, `fundDestination "VERIFIED_*"` → `"UNVERIFIED"`,
  `"status": "CLEAN"`/`"NONE_DETECTED"` → `"UNCONFIRMED"`, and the fabricated
  `details` prose (`"Debit posted to …"` → `"Debit posting UNCONFIRMED | …"`,
  etc.).

**Remainder (see §9):** ~589 `"status": "COMPLETED"` + ~291 `"status":
"completed"` literals across ~312 files — see remainder for why a blind sweep
is unsafe.

## 8. SQL / DDL defaults minting states (FIXED)

- `_seed_sync_tables.py`: `uetr_sync_ledger` insert `'SYNCED'` → `'UNVERIFIED'`;
  `uv_sync_ledger` insert `'SETTLED'` → `'UNVERIFIED'`; `rail_sync_ledger`
  `is_synced BOOLEAN DEFAULT TRUE` → `DEFAULT FALSE` and seed inserts
  `TRUE` → `FALSE` (was asserting every rail synced for every service).
  (`sql_database.py` `DEFAULT 'POSTED'` → `'NOT_POSTED'` and the honest header
  were already landed by sibling W18-KWARG-CLAIMS — verified on disk.)
- `korenet_infrastructure/migrations/apply_settlement_status_column.py`:
  `uv_sync_ledger` backfill `THEN 'SETTLED' ELSE 'POSTED'` → `ELSE
  'UNVERIFIED'` (was upgrading *any* non-settled transaction to POSTED);
  `uetr_sync_ledger` backfill `'SYNCED'` → `'UNVERIFIED'`.

## 9. `external_api_adapters.py` status-upgrade ladder (FIXED)

Sibling W18-KWARG-CLAIMS had already capped the flagged ladders
(`accepted→PROCESSING`, `funds_converted→PROCESSING`, removed all
`→POSTED`). Residual provider-success→`AVAILABLE` upgrades (spendability claim
beyond provider evidence) capped to `"COMPLETED"`:
`"succeed"`/`"success"`/`"succeeded"`/`"outgoing_payment_sent"` `: "AVAILABLE"`
→ `": "COMPLETED"` (4 map entries: ovex, paystack, stripe, wise).

## 10. Skipped sites (with reason)

| Sites | Reason |
|---|---|
| ~880 `"status": "COMPLETED"`/`"completed"` literals in ~312 files | **Vocabulary migration needed, not a literal sweep** — `"COMPLETED"` is load-bearing: `vu in ("COMPLETED","SUCCESS","FINAL",…)` whitelists, `p["status"] == "COMPLETED"`, `overall_status == "COMPLETED"` comparisons pervade the same files. Renaming literals without atomic per-file comparison migration silently breaks success accounting; a dedicated wave must migrate literal+comparison pairs together. The 3 W17-named files (which had no `== "COMPLETED"` consumers) were done in §7. |
| `"irrevocable": True` ×6 in `korenet_infrastructure/sovereign/*` (`benjii_master_orchestrator`, `omega_governance_layer_3` ×2, `sovereign_assertion` ×2, `sovereign_persona_fleet` ×2) | Self-referential authority-artifact flags ("this assertion/directive is irrevocable"), not payment-evidence claims — governance-text class, flagged for owner rather than silently flipped. |
| `Scripts/execute_godmode_autonomous_orchestrator.py:1886` `pasa_rail_crossed = True` | Evidence-gated: inside `all_critical_succeeded` branch where `node_desk_final` already derives from a real crossing-API `success` — borderline; left, noted. |
| `Scripts/execute_investec_eur_nostro_nodedesk_crossing_reconcile_hsbchk_bounce.py` `node_desk_status == "FINAL"` comparisons, `nodeDeskStatus=FINAL_from_Investec_treasury_ops` provenance label | Detector/provenance vocab reading API-returned values — not minted claims. |
| Detector/vocab token lists (`vu in ("SPENDABLE",)`, `("SETTLED","SETTLED_T0","COMPLETED","POSTED","SPENDABLE","CREDITED")`, `APOStatus.SPENDABLE` enum, `vu in ("COMPLETED","SUCCESS","FINAL","TRANSFER_COMPLETE")`) | Excluded detector/matcher class — these *consume* status strings, they don't assert them. |
| Print/report/doc-line echoes remaining (`APO Progression: … -> SPENDABLE`, `Status: COMPLETED - SETTLED - CREDITED - SPENDABLE`, `FORCE_SETTLED` layer prints/rows, `funds are now SPENDABLE` logs) | W17-UNLABELLED-REPORTS doc-line class — hundreds of sites; recommend that pass continue. |
| `services/crm-portal/app.py` `apo_transitions` dict (VISIBLE/DEPENDABLE/AVAILABLE/SPENDABLE timestamps) | Structural metadata persisted with the settlement record; the asserted APO progression is a separate fabrication vector — flagged, not reshaped (consumers may expect the keys). |
| `_seed_sync_tables.py` `drift_score 0` / `unreconciled_count 0` inserts | Numeric claims with no honest literal (NOT NULL columns); needs schema-level NULL-able redesign — noted for owner. |
| `korenet_infrastructure/migrations/apply_settlement_status_column.py` CASE propagations (`status IN ('SETTLED',…) → 'SETTLED'`, `RELEASED/POSTED → 'POSTED'`, `posted_at → 'SYNCED'`, `ledger_hash → 'ANCHORED'/'VERIFIED'`) | Derivation from existing upstream columns, not minted defaults — preserves upstream claims; only the `ELSE 'POSTED'` upgrade and unconditional `'SYNCED'` insert were fabrication vectors (fixed). |
| `execute_awanprop_terminal_state_20251230.py` `benchmarks_matched` list, `BENCHMARK_PRECEDENTS` `"terminal_state": True`, `authorized_by`/`regulatory_framework` labels | Precedent/actor/identifier fields — historical-record claims, different class. |
| `pasa_post_sequence` / `last_mile_sequence` descriptive strings, `gfo_applied`/`force_local_post`/`last_mile_closing` self-flags in `full_resync_force_post_gfo.py` | The script did apply those operations locally — flags describe the script's own actions, not bank state. |
| `verified=True`/`signature_verified=True`/`connectivity_verified`/`tls_verified` etc. in `services/`, `korenet_infrastructure/` crypto/cert/HSM code | Real verification results computed from actual checks — evidence-derived. |
| `btc_verified`/`usdt_verified`/`balance_verified` assignments in `execute_direct_*`/`execute_correct_endpoints.py`/`execute_comprehensive_lick_*` | Set inside verification code paths (tx-confirmation checks) — evidence-derived locals, not dict claims. |

## 11. Receipts

- Codemod: `.w18tmp/w18_bool_fix.py` — **462 replacements applied, 0 unexpected
  misses** (all misses were absent-key probes; every fixed-count op landed).
- Follow-up passes (inline): ~30 replacements — awanprop assertive-string
  residuals, `irrevocable`/terms block, payshap `node_desk_status "SUBMITTED"`,
  jukruti `INTRADAY_FINALITY_ACHIEVED` echoes.
- Generic claim-key sweep: 190 replacements / 94 files
  (`.w18tmp/genfiles.txt`, `.w18tmp/gen_touched.txt`).
- Touched-file union: `.w18tmp/all_touched.txt` — **164 files, `py_compile`
  164/164 clean** (final sweep after all edits).
- Residual verification greps: `recall_possible.: False` → 0;
  `"aml_cleared"/"sanctions_cleared"/"sarb_compliant"/"all_systems_synchronized"/
  "pasa_rail_crossed": True` → 0; `"finality": "ACHIEVED"` family → 0;
  `NodeDeskStatus.FINAL`/`"node_desk_status": "FINAL"` in `.py` → 0.
