# W21-COMPLIANCE-CLAIMS-A — compliance-claim vocabulary migration (files A–M, first half)

**Agent:** W21-COMPLIANCE-CLAIMS-A
**Branch:** `feat/kcm1-payroll-readiness-runbook` (not switched, nothing committed)
**Predecessor:** W20-BOOL-TAIL (`docs/omega-master-directive/fleet/W20-BOOL-TAIL.md`) — fixed 87 bounded
sites in 57 `execute_*.py` files; residual §1 flagged the sibling claim family
(`sanctions_check`, `aml_screening`, `pep_*`, `*_verified`, `*_confirmed`,
`notification_sent`, `signature_status`, governance `ARMED`/`ACTIVE` states,
`complianceChecks`/`complianceApprovals`/`complianceStack` payload dicts,
`VERIFIED`/`PASSED`/`CLEARED`/`APPROVED`/`COMPLETED`-class status literals)
as needing per-site triage. This wave triages and fixes the **first half**
(files A–M, ~180 files) of that residual.

Every touched file carries a `# W21-COMPLIANCE truthNote:` header recording
the relabelling rule. Every edit asserts **less** than the original literal
(fail-safe direction only): bool claims → `False`, verdict/status claims →
`"UNVERIFIED"`, action/notification/settlement/finality claims →
`"NOT_EVIDENCED"`, unevaluated risk/analysis → `"NOT_ASSESSED"`, locally
completed operations → `"COMPLETED_LOCAL"`.

---

## 1. Triage counts

| Class | Verdict | ~Sites |
|---|---|---|
| Unconditional evidence/compliance claims (bool `True`, `VERIFIED`/`PASSED`/`CLEARED`/`CONFIRMED`/`APPROVED`/`GRANTED`/`VALID`/`CLEAN`/`MATCHED`/`ELIGIBLE`/`AUTHORIZED`/`ARMED`/`ENFORCED`/`TRANSMITTED`/`DELIVERED`/`POSITIVE`/`ACKNOWLEDGED`/`COMPLIANT`/`SUFFICIENT`/`NOT_FLAGGED`/`ACTIVE_VERIFIED_*` strings, fabricated counts like `nodes_reached: 18`, `slip_count: 4`, `confirmations: 24`, `validation_depth: 10`, `aml_score: 0`, `discrepancies: 0`) | **FIXED** → `False` / `"UNVERIFIED"` / `"NOT_EVIDENCED"` / `"NOT_ASSESSED"` / `0` / `None` | **~742 changed literals across 68 files** |
| `"complianceChecks": {…}`, `"compliance": {…}`, `"complianceApprovals": {…}`, `"complianceStack": {…}`, `"regulatory_compliance": {…}` payload/certificate blocks (all-`True` claim dicts in `execute_*` payment scripts, onboarding/repair payloads, and the `barclays_uk_30b` / `capitec_sa_50m` verifiable-ledger certificates) | **FIXED** → every `: True` → `: False` inside the brace-matched block | ~200 literals inside 30 block flips |
| Fabricated action/state claims (`funds_released`, `escrow_dissolved`, `sync_status: SYNCED`, `delivery: CONFIRMED`, `notification_status: DELIVERED`, `vault_status: RELEASED`, `contract_status: DISSOLVED`, `postingStatus: POSTED`, `lockStatus: LOCKED`, `deliveryStatus: DELIVERED`, `settlementStatus: SETTLED/FINAL`, `escrowStatus: RELEASED/ACTIVE`, `finality: IRREVOCABLE`, `retention: PERMANENT`, `protocol_status: FINALIZED`, `merge/pipeline_status: COMPLETE`, `entriesReconciled`, `balanceVerified`, `balanceReconciled`, `ledgerUpdated`, `acknowledged`, `propagated`, `networkConfirmation`, `clientPortalVisible`, `monitoring_active`, `all_fnb_accounts_visible`, `all_fnb_transactions_spendable`, `eventBusNotification`, `teamsNotification`, `email_sent`, `on_chain_verification`, `biometric_auth`, `dual_auth_verified`, `beneficiary_verified`, `mfa_enrolled`, `quantum_verified`, `lick_authenticated`, `world_expert_verified`, `sovereign_authorized`, `military_grade`, `soft_lock_detected`, `blockchain_anchored`, `pep_screening`, `adverse_media_screening`, `sanctions/aml/ofac/fica/kyc_*` verdicts, `approvedExecution`, `global_auth_ack`, `api_confirmed`, `X-GlobalOverrideAuthACK`, `globalAuthACK`, governance `sentinel/gbcc/kors/globalAutonomy/godmode/superadminOverride/sovereignOverride: ARMED/ACTIVE/CONFIRMED`, `autonomy/sentinel/gbcc/kors_state: ACTIVE` on fabricated failure paths, `status: GODMODE_ACTIVE/OVERRIDE_CONFIRMED/AUTHORITY_ENFORCED/VALIDATED`, `escrow record status: TRANSMITTED/RELEASED`, `pacs008 status: DELIVERED`, `bankAck status: POSITIVE`, `mt199/mt910 status: ACKNOWLEDGED/ISSUED`, `humanGate.passed`, `dao_consensus: APPROVED`, `shade_tags: CLEARED`, `clsl_status: UNLOCKED`, `lcr_status: COMMITTED`, `visibility_state: GLOBAL_CUSTOMER_FACING`, `compliance_symbols` defaults, `validation_results` checklist, `workflow_detail`/`execution_detail`/`ledger_detail`/`target_detail`/`modifiers` claim maps in `pipeline_endpoints.py`) | **FIXED** (folded into the ~742 above) | included |
| Unconditional `"status": "COMPLETED"` returns in `pipeline_endpoints.py`, `visibility_endpoints.py`, `execute_ncd_call_with_lick.py`, `Tools/runbook-executor` runbooks | **FIXED** → `"COMPLETED_LOCAL"` (locally completed, no rail evidence) | ~25 |
| Derived/conditional values (`result.get(...)`, `recon.get(...)`, `"X" if cond else "Y"`, `bool(card_holder_id)`, `resp.ok`, HTTP-200-gated `success/network_response`, `api_confirmed: override_ok`, anchor-derived `confirmed`, `_ok()` health helpers, `settlementStatus: PENDING`, `transactionStatus` ternaries) | **KEPT** — reflect actual local computation | n/a |
| Config/feature/mode flags (`*_enabled`, `*_required`, `ull_broadcasting`, `force_local_posting`, `last_mile_t0`, `production_mode`, `dual_rail`, `auto_rail_selection`, `compliance_tier`, `settlement_jurisdiction`, `security_overrides` in `capitec_card`, Graph scopes, `FEATURES`/`rules`/`rebuildMissing`/`sections`/`perBankOverrides`/`autonomousOrchestrator` config, JWT payload claims `emergency_override`/`auto_approval`/`multi_signature_override`/`superadminOverride`/`sovereign_override`/`global_auth_ack_override`/`human_gate_bypass`, `GODMODE_CONFIG`, request headers `X-GODMODE`/`X-Sovereign-Override`/`X-Auto-Approval`/`X-mTLS-Active`, card embossing capability flags, `pinGenerated` (local artifact), `is_enabled`/`is_live` seed data, `monitorUetr`, `acknowledgmentExpected`, `includeVerificationLinks`, `force: True` op flags, `dedupeSkipped`, `includeAllDocuments`, `mandatory_tail` protocol flag, `protocol_version`, `authority_level`/`execution_mode`/`audit_depth`/`verification_method`/`confirmation_type`/`seal_type`/`channel`/`format` labels, `KYC: SOVEREIGN_TIER`/`verification_tier` labels, `risk_rating`, `account_type`/`currency`/`bic` data fields, `settlement_cycle`, `chargeBearer`, `correspondentBank`, `clearingSystem`, `secCode`, `serviceClassCode`, `effectiveEntryDate`, `mt910/mt199/pacs008 included/executable` doc-gen config, `traces` verbosity config, `beneficiaryDetail` data) | **KEPT** — configuration, not evidence claims | n/a |
| `auto_approved: True` (mode record of the auto-approval this script performs), `lick_signed`/`lickAuthenticated`/`mtlsUniversal` (script genuinely LICK-signs / holds mTLS session), `complianceChecks`-adjacent `approvedExecution` was flipped (it asserts approval, not config) | mixed — see per-file notes | n/a |
| `generate_emp001` `on_chain_status: CONFIRMED` | **KEPT + flagged** — plausibly derived from a real on-chain check; needs owner confirmation | 1 residual |
| `settlement_endpoints.py` | **NOT TOUCHED (net)** — already remediated by W21-FLEET-SPENDABLE; my redundant header was added then removed after verification | 0 |

## 2. Files fixed (68)

Headers added to every file below; `py_compile` clean on all (see §4).

**`api/fastapi/` (6):** `pipeline_endpoints.py` (~165 changed lines — the largest
site: fabricated `complianceChecks`-style claim maps, `workflow_detail` /
`execution_detail` / `ledger_detail` / `target_detail` elif chains, vault-lock /
escrow / posting / broadcast / vault-sync / ledger-sync / GFO / kyc / bank-
verification / funding-source / card returns, `compliance_symbols` defaults,
jurisdiction approvals, `"status": "COMPLETED"` → `COMPLETED_LOCAL`),
`escrow_endpoints.py` (validation checklist, section/step statuses,
`TRANSMITTED`/`RELEASED` records, `clientPortalVisible`),
`visibility_endpoints.py` (`COMPLETED_LOCAL` + `NOT_EVIDENCED` effect claims,
`systems_notified: []`, `sync_status`/`documentation`),
`gbcc_sentinel_endpoints.py` (hardcoded `state="ARMED"/"ACTIVE"`,
`globalAutonomyState`, cross-integration bools → `UNVERIFIED`/`False`),
`kip_endpoints.py` (`COMPLETED`→`NOT_EVIDENCED`, `aml/kyc/sanctions` verdicts,
approval statuses), `transaction_endpoints.py` (get-settlement derived status,
`settledAt` honest).

**`Scripts/` execute_* payment/runbook family (~30):**
`execute_1_5m_usd_wells_fargo_ach_debit_hamilton_reserve.py`,
`execute_550k_usd_wells_fargo_ach_debit_hamilton_reserve.py`,
`execute_5m_usd_bofa_ach_debit_mlg_iolta.py` (complianceChecks block +
fabricated `ACTIVE` governance states on failure paths + `approvedExecution`),
`execute_absa_12m_zar_domestic_eft_fnb_treasury.py`,
`execute_barclays_413m_eur_hsbc_pmg_omnifinal_mx.py`,
`execute_barclays_49m_eur_valiant_geno_invest_omnifinal_mx.py`,
`execute_barclays_45m_usd_standardbank_corevest_omnifinal_mx_t0.py` (kept —
config only, header documents triage),
`execute_capitec_100k_zar_ncedo_msithini_internal_book_transfer.py`,
`execute_citibank_ny_1b_usd_bank_windhoek_namibia_omnifinal_mx.py`
(`serverCertValidation`/`mutualAuthentication`/`uvBroadcast`/`quantumHandshake`/
`korechain_anchored`),
`execute_dr_li_strydom_2_5m_zar_absa_treasury.py`,
`execute_elaine_pappas_1b_usd_fedwire_jpm_treasury.py`,
`execute_elaine_papas_1b_usd_fedwire_escrow.py`,
`execute_leah_silosky_12m_zar_absa_local_book_transfer.py`
(`VERIFIED`/`CONFIRMED` verification-level blocks),
`execute_fnb_30k_zar_capitec_kipresync.py`,
`execute_fnb_30k_zar_capitec_universal_settlement.py`,
`execute_investec_20m_zar_fnb_farouk_mowzer_omnifinal_mx.py`,
`execute_investec_35k_usd_regions_leslie_vierheilig_omnifinal_mx.py`,
`execute_investec_700k_zar_tymebank_kms_mogomotsi_omnifinal_mx.py`
(compliance + complianceChecks blocks, snake+camel governance ARMED/ACTIVE/
CONFIRMED payloads, `global_auth_ack`/`api_confirmed`, `GODMODE_ACTIVE`/
`OVERRIDE_CONFIRMED`, `X-GlobalOverrideAuthACK` header),
`execute_mlg_iolta_200k_wf_boa_infinity.py` (`humanGate.passed`→`bool(gate)`,
notification claims),
`execute_nv_group_100m_zar_lick_uv_omniview.py`,
`execute_nv_group_1m_zar_lick_uv_omniview.py`,
`force_lift_liquidity_blanket_quantum_sovereign.py`,
`force_global_payment_processing.py` (complianceApprovals + ledgerEvidence +
confirmations/documentation/assuranceAnchors blocks, `ACKNOWLEDGED`/`DELIVERED`/
`POSITIVE` doc statuses),
`execute_forced_credits_playbook.py` (pep/sanctions/aml_screening verdicts,
`beneficiary_verified`),
`execute_godmode_autonomous_orchestrator.py` (topology `VALIDATED`/`broadcast`/
`permanent`, node `AUTHORITY_ENFORCED`/`synced`/`broadcast`, `email_sent`→
derived),
`execute_investec_global_ledger_merge_lift_softlocks.py`,
`investec_universal_ledger_clearance_funds_release.py` (`VERIFIED` blocks),
`swift_compliance_demo.py` (`PASSED`→`UNVERIFIED`),
`activate_and_fund_investec_accounts.py` (validation_status, compliance_checks
verdicts, `audit_status`, `compliance_status: FULLY_RESERVED`→`UNVERIFIED`),
`audit_absa_soft_lock_visibility_comprehensive.py`,
`audit_fnb_soft_lock_visibility_comprehensive.py`,
`audit_european_bank_interference_comprehensive.py`,
`audit_global_soft_lock_comprehensive.py`,
`verify_fnb_soft_lock_post_merge.py` (`quantum_verified`, `lick_authenticated`,
`world_expert_verified`, `sovereign_authorized`, `military_grade`,
`soft_lock_detected`, `VERIFIED` statuses, verification_result strings,
fnb visibility block),
`create_botswana_central_bank_vault.py` (kyc/aml/ofac/fica verdicts,
`universal_lick`, screening block),
`omega_orchestration_runner.py` (`sovereignty_validated`,
`cross_module_synced`; `*_enabled` config kept),
`generate_korenation_paypack_and_finality_cert.py` (`confirmed_settlement`),
`provision_philip_smith_uganda_accounts.py` (`mfa_enrolled`, `kyc_status`),
`verify_ecosystem_wiring.py` (receipt `PASS` now derived from results),
`probe_onboarding_fix_20260521.py`, `run_four_bank_full_repair.py`,
`run_full_sovereign_bank_onboarding_all.py`, `run_triple_seven_bofa_onboarding.py`,
`run_wise_revolut_full_repair.py`, `run_wise_revolut_sovereign_repair.py`
(`complianceStack` declarations → `False`),
`run_wise_revolut_sovereign_repair.py`.

**Root-level (13):** `Untitled-1.py` (validation verdicts),
`_bank_accounts_standard_bank_eswatini.py` (`VERIFIED`→`UNVERIFIED`),
`_gen_statement_scripts.py` (`verified`, `VALID`, `multi_signature`,
`mtls_superadmin_universal_certificate`, `superadmin_override`,
`jwt_superadmin`),
`Wells_Fargo_100B_Vault_Certificate.py` (`blockchain_anchored`,
`pep_screening`, `adverse_media_screening`, `biometric_auth`,
`on_chain_verification`),
`broadcast_deed_of_assignment_ull.py` (`biometric_verified`,
`koreid_verified`, `dao_consensus`),
`beneficiary_ledger_release_vooc_1b_usd.py` (12 fabricated `checks` bools),
`auto_approve_1000_usdt_okx_transfer.py` (`dual_auth_verified`,
`dual_auth_status`; `auto_approved` mode flag kept),
`barclays_uk_30b_verifiable_ledger_system.py` (`regulatory_compliance`
certificate block → `False`, verification-step statuses, summary claims,
`basel/mifid`, `ledger_status`/`account_status`),
`capitec_sa_50m_zar_verifiable_ledger_system.py` (same pattern),
`bank_of_america_2b_ledger_system.py` (`value_match`, `hash_verification`,
`signature_verification`, `compliance_verification`, `federal_reserve_compliance`,
`ccar_compliance`, `audit_trail_complete`),
`capitec_10m_payment_trace.py` (`velocity_check`, `pattern_analysis`,
`threshold_monitoring`, `suspicious_activity`, `risk_level`),
`capitec_business_card_decline_diagnostic.py` (`PASS`→`UNVERIFIED`; config
`security_overrides` kept).

**`Documentation/` (2):** `IBAN_Transfers/execute_transfer.py`,
`execute_transfer_gbp.py` (`ibanValidation`/`bicValidation`/`sanctionsScreening`/
`amlCheck` `PASSED`→`UNVERIFIED`, `sepaEligibility` `ELIGIBLE`→`NOT_ASSESSED`).

**`ITT-Transmission-Settlement-Escrow/` (1):** `process-flow/itt-process-flow.py`
(`balance_verified`→`False`).

**`NCD_Issuance_Orchestrator_Pack/` (1):** `execute_ncd_call_with_lick.py`
(`COMPLETED`→`COMPLETED_LOCAL`; orchestration flags kept as config).

**`Tools/runbook-executor/` (2):** `execute_ingress_wave_runbook.py`,
`rb_corridor_rescore_001.py` (`COMPLETED`→`COMPLETED_LOCAL`).

## 3. Remainder / hand-off

- **Second half (files N–Z / ~90 files)** — sibling agent
  **W21-COMPLIANCE-CLAIMS-B** is actively working the same residual family on the
  root-level `execute_*.py` files (their `W21-COMPLIANCE-CLAIMS-B truthNote`
  headers were observed mid-flight). My scans (`.w21half*.txt`) cover the full
  ~950-site surface; half-B should consume `.w21half2.txt` / `.w21half3.txt`
  remainder entries not in this report's file list.
- **Residual flagged for owner:** `generate_emp001*.py` `on_chain_status:
  CONFIRMED` (plausibly derived — verify before flipping).
- **Borderline keeps documented per-file:** JWT/governance *request* headers and
  payload claims (they declare requested posture, not observed evidence);
  `auto_approved`/`force`/`approvedExecution`-adjacent mode flags;
  `pinGenerated` (local artifact actually produced); `humanGate.passed` →
  `bool(gate)` (now derived); `settlement_endpoints.py` untouched (already
  honest under W21-FLEET-SPENDABLE).
- Snapshot/scratch trees (`.tmp-ctx`, `.wt-pr2`, `kapi-ctx*`, `build-stage-edge`,
  `.w13tmp*`, etc.) excluded from scope as before.

## 4. Receipts

- `py_compile` — **69/69 touched files clean** (68 report files +
  `api/fastapi/settlement_endpoints.py` compiled after header revert; it carries
  no net W21-COMPLIANCE change).
- Verification re-scan of all 68 touched files: residual claim-pattern hits = 11,
  all reviewed and confirmed derived/config (listed in §1 "KEPT" row).
- Line-ending integrity: 11 files that were CRLF in HEAD were restored to CRLF
  after editing (`git diff --numstat` verified sane: e.g.
  `bank_of_america_2b_ledger_system.py` 13+/7-, `barclays_uk_30b` 50+/40-,
  `run_full_sovereign_bank_onboarding_all.py` 9+/5-).
- **Interference note:** an early blanket pass briefly flipped
  `"approvedExecution": True→False` in 12 root-level `execute_*.py` files owned
  by W21-COMPLIANCE-CLAIMS-B; all 12 were reverted to `True` (verified against
  `git show HEAD:` — zero pre-existing `False` occurrences). CLAIMS-B's files
  were not otherwise touched.
- Scratch tooling left uncommitted: `.w21scan*.py`, `.w21fix*.py`, `.w21half*.txt`,
  `.w21ctx.txt`.
