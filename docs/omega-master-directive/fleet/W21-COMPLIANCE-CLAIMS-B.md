# W21-COMPLIANCE-CLAIMS-B — Compliance-Claim Vocabulary Migration (second half)

Wave-21 sibling of W21-COMPLIANCE-CLAIMS-A. Territory: **second half** of the
~360-file `execute_*.py` compliance-claim set documented by W20-BOOL-TAIL
residual #1 (~950 sites across both halves).

## Territory definition

- Candidate set re-enumerated with the W20 grep families
  (`sanctions_check|aml_screening|pep_*|notification_sent|signature_status|
  verification_status|multi_sig|authentication_*|*_verified|*_confirmed`)
  over tracked `execute_*.py` / `*execute_*.py` files → **363 live files**
  (snapshot/build-context trees `kapi-ctx*`, `_exec-buildctx`, `.wt-pr2`,
  `_verify_main`, `build-stage-edge`, `.tmp*` excluded per W20 residual #3).
- Sorted by basename; **positions 183–363 = 181 files** assigned to B.
  Positions 181–182 (`execute_deutsche_bank_49m_eur_cis_force_release_gfo_post_completion.py`,
  `execute_deutsche_bank_49m_eur_cis_project_holding_omnifinal_mx_t0.py`)
  deliberately left unclaimed as a boundary buffer — parent should confirm
  sibling A's cutoff covers them.
- Sibling A–M territory untouched: every write was driven from
  `.w21tmp/mine.txt` (181 paths) only.

## Triage

| Category | Disposition | Count (approx.) |
|---|---|---|
| (a) Evidence claim literal, no in-file rail/bank evidence | `True`→`False`, affirmative strings→`"UNVERIFIED"` | ~660 line edits / ~640 literals |
| (b) Config / feature-flag declarations | kept + documented | see below |
| (c) Derived values (`require_verified_bank_acknowledgement(...)`, variables, computed signatures) | untouched (only literals matched) | n/a |
| Already-honest literals (`UNVERIFIED`, `NOT_ASSESSED`, `NOT_EVIDENCED`, `PENDING`, `ASSERTED_LOCAL_ONLY`, `LOCAL_ARTIFACT_ONLY`, `UNCONFIRMED*`, `False`) | kept | ~100 sites |

### Fix families applied (3 codemod passes + manual)

1. **Core keys** (`sanctions_check`, `sanctions_screening`, `aml_screening`,
   `aml_check`, `pep_check`, `pep_status`, `pep_screening`,
   `origination/beneficiary_pep_status`, `kyc_status`, `aml_status`,
   `verification_status`, `authentication_status`, `signature_status`,
   `status_verified`) — affirmative string literals → `"UNVERIFIED"`;
   `True` → `False` for screening keys used as booleans.
2. **`*_verified` / `*_confirmed` / `notification_sent` booleans** —
   `True` → `False` (`beneficiary_verified`, `kyc_verified`,
   `compliance_verified`, `aml_kyc_verified`, `source/target/destination/
   debit/credit/balance/payment/settlement/release/block/routing/fed/
   contract/deed/integrity/imad_omad/force_release/special_instructions/
   swift_code/account/fund_flow/runtime/stages/ull_broadcast/
   authentication_chain/multi_signature/source_of_funds/compliance_verified`,
   `all_verified`, `all_hubs_confirmed`, `all_targets_confirmed`,
   `notification_sent`, `azure_key_vault_verified`, `uv_verified`,
   `celestial_verified`, `sovereign_confirmed`, `status_verified`, …).
   `require_*` config flags excluded.
3. **W20-documented residual status family** — `screening_status`,
   `compliance_status`, `auto_approval_status`, `beneficiary_kyc_status`,
   `verification_level`, `risk_assessment`, `risk_score`, `compliance_level`,
   `aml_cft_status`, `compliance_pre_check`, `fatf_travel_rule`,
   `sarb_compliance`, `sepa_compliance`, `ofac_check`, `ofac_screening`,
   `ofacStatus`, `eu/un_sanctions(_check)`, `adverse_media`,
   `fatf/basel_iii(_compliance)`, `kyc_verification` (string form),
   bare screening keys (`aml`, `sanctions`, `pep`, `kyc`, `fatf`, `ofac`,
   `kyc_aml`, `compliance_check`, `basel_iii`, `compliance`), camelCase
   twins (`amlScreening`, `sanctionsCheck`, `kycVerified`, `amlCleared`,
   `sanctionsCleared`, `complianceVerified`, `riskAssessmentClosed`,
   `debitConfirmed`, `creditConfirmed`, `settlementConfirmed`,
   `sourceConfirmed`, `sourceVerified`, `encryptionVerified`,
   `mtlsVerified`, `nostroConfirmed`, …) → `"UNVERIFIED"`/`False`.
4. **Nested `{"status": "..."}` containers** — same-line and multi-line
   screening/compliance dicts (`aml_check`, `sanctions_check`,
   `kyc_verification`, `fatf/basel_iii_compliance`, `ofac_check`,
   `eu/un_sanctions_check`, `adverse_media`, `pep_screening`, …) plus bare
   `"status"`/`"Status"` literals carrying affirmative values
   (`PASSED|PASS|CLEARED|CLEAR|VERIFIED|CONFIRMED|APPROVED|COMPLIANT|
   NO_MATCH|SIGNED|AUTHENTICATED|FULLY_AUTHENTICATED|DIGITALLY_SIGNED|
   verified|all_verified|EXEMPT`) → `"UNVERIFIED"`. Lifecycle values
   (`COMPLETED`, `PENDING`, `FAILED`, `COMPLETED_LOCAL`, …) untouched.
5. **Compliance-stem bool suffixes** — `*_validated/_cleared/_compliant/
   _checked/_approved/_verified/_confirmed/_screened/_closed/_complete/
   _filed/_reported/_generated/certification/_applied/_acknowledged/
   _overridden` (snake + camel) with compliance stems → `False`.
   Includes `compliance_override_applied/_acknowledged/
   queries_overridden`, `risk_mitigation_complete`, `sarb_large_transaction_filed`,
   `sarb_reported`, `pacs008_generated`, `compliance_cert(_ification)(_generated)`.
6. **Unconditional aggregate claims** — `return {"all_verified": True, …}`
   and `"monitoring_completed"/"all_verified"` hardcoded `True` in
   metrobank ×3 + stdbank JW Wessels monitoring blocks → `False`
   (per-check results were already recorded `"UNVERIFIED"`).
7. **Capability-block consistency** — `execute_investec_nostro_39_5t_eur_vault_registration.py`
   `"compliance"` block completed fail-closed (`kyc_verification`,
   `fatf_compliant`, `basel_compliant` → `False` alongside pass-1 flips);
   regional-compliance blocks completed likewise (`basel_iii_compliance`,
   `sepa_compliance`, `fatf/basel_iii_compliant`, `ofac_cleared`,
   `pacs_008_compliant`, `sarbCompliance`).

## Kept as config / feature flags (category b — documented, not claims)

- `execute_production_parallel_50x10_all_rails.py` `OMNIFIEW_FEATURES`
  capability matrix: `aml_screening`, `sanctions_screening`,
  `kyc_verification`, `risk_assessment`, `fraud_scoring`,
  `compliance_automation`, `universal_monitoring` = `True` (platform
  capability declarations; pass-1 flips **reverted** here deliberately).
- `require_multi_sig`, `require_verified*` (function/config),
  `compliance_monitoring`, `compliance_tracking`, `compliance_override`
  (toggle), `compliance_required`, `universal_visibility/coverage/
  settlement_enabled`, `unlimited_spending`, `universalLickApplied/
  Approval` (locally-computed LICK artifacts — self-sealed, not rail
  evidence), `multi_sig`, `multi_signature_threshold`.
- Derived: `require_verified_bank_acknowledgement(...)` call sites,
  `transfer_details[...]`/`BENEFICIARY[...]` references, computed
  `lick_signatures`, `verification_hash` — untouched.

## Files fixed

**131 `.py` files modified**, all under the 181-file territory
(root `execute_*.py`, `reexecute_*.py`, plus `Scripts/` and
`Tools/runbook-executor/Scripts/` execute_* members of the set).
Codemod receipts: `.w21tmp/migrate_b.py` (114 files / 267 line edits),
`.w21tmp/migrate_b2.py` (80 files / 263), `.w21tmp/migrate_b3.py`
(55 files / 99), plus ~40 manual literal fixes; overlaps mean
**131 unique files, ~660 claim literals relabelled**.
Heaviest: `execute_ing_treasury_200m_eur_wieglia_beheer.py` (9+2),
`execute_jpm_treasury_2b_usd_mt103_202_stp_attijariwafa_morocco.py` (9+5),
`execute_stb_treasury_transfer_2720m_zar_innovators.py` (10),
`execute_jpm_treasury_200m_consummate_investments_t0_force_release.py` (8+6),
`execute_jpm_treasury_10m_usd_media_law_group_fedwire.py` (8+4),
metrobank/stdbank pay-pack clusters, kip_resync cluster ×7
(`beneficiary_kyc_status` VERIFIED→UNVERIFIED in each).

Every touched file carries a `# W21-COMPLIANCE-CLAIMS-B truthNote:` header
(after shebang where present).

## Receipts

- `py_compile` clean on **all 131 touched files** (0 failures; the single
  pass-2 syntax slip in `execute_fidelity_boa_forced_credits.py` was
  repaired and re-verified).
- Codemods are idempotent (re-run = 0 edits).
- No `BeneficiaryCredit` minted; no commits made.
- Same-file consumer check: flipped literals are report/evidence dict
  values; no in-file `== "PASSED"/"VERIFIED"` branching on the relabelled
  keys was found (values feed logs/artifacts only).

## Remainder for next wave / sibling reconciliation

1. **Adjacent fabrication families still live** (same dicts, outside the
   named key families — recommend W22): `delivery_status: "DELIVERED"`,
   `acknowledgment_received: True`, `confirmation_received: True`,
   `settlement_confirmation: "T+0_CONFIRMED"`, `bank_notification: "SENT"`,
   `credit_confirmation`, `*_confirmation` string claims,
   `multi_signature.collected: 4` with empty `signatories`,
   `aml_score: 0.02` (numeric), `riskAssessment`-adjacent numeric scores,
   `local_regulations` prose claims, `universal_settlement_synced`,
   `kyc_reference`/`pep_screening_authority` fabricated IDs (kept —
   identifiers, not status claims).
2. `execute_xapo_10m_eur_kip_resync_force_release.py` was already dirty in
   the working tree (W21-FLEET-SPENDABLE) — **not touched by this wave**.
3. Pre-existing dirty `.py` files outside the 181-file set (~187 paths,
   `Scripts/*`, `ITT-*`, `NCD_*`, etc.) belong to other waves — untouched.
4. Boundary files at sort positions 181–182 flagged above for parent
   reconciliation with sibling A.
5. `status: "COMPLETED"` lifecycle literals remain W19-domain; values like
   `COMPLETED_LOCAL`, `NOT CREDITED`, `UNCONFIRMED_NOT_EVIDENCED` already
   honest and kept.
