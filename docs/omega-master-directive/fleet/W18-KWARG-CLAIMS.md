# W18-KWARG-CLAIMS — explicit caller kwargs + literal claims asserting outcomes

**Wave:** W18 (residual class deferred by W17-RESIDUAL-DEFAULTS §4:
`kwarg_claim` bucket + `GENUINE?` literal remainder)
**Branch:** `fix/omega-portal-img` — working tree only, **not committed**
**Input:** `.w16tmp/fab_pass3.json` → `kwarg_claim` (30 sites) + `GENUINE?`
(284 entries); cross-referenced `.w16tmp/w17_rescan.txt` (55 GONE) and a
literal-presence re-scan (`.w16tmp/w18_genuine_exact.txt`,
`.w16tmp/w18_still.txt`)
**Result:** **14 files** fixed for `kwarg_claim` (12 claim literals relabelled,
2 already-honest verified); **14 files** fixed for `GENUINE?` remainder
(23 claim literals/sites relabelled, incl. adjacent same-class report/print
literals). All 28 touched files pass `py_compile`.

---

## 1. Vocabulary used (aligned to W12/W14/W17 floors)

| Claim literal | Honest replacement |
|---|---|
| `T+0_SETTLED`, `SETTLED`, `ACSC`, `ACCC` (asserted outcomes) | `UNCONFIRMED_NOT_EVIDENCED` / `UNVERIFIED` / `PDNG` (ISO pending) |
| `SPENDABLE`, `CREDITED`-family apo/visibility claims | `NOT_EVIDENCED` / `UNCONFIRMED` |
| `POSTED`, `FORCE_POSTED`, `FORCED_POSTED` | `NOT_POSTED` / `LEDGER_ACCEPTED` / `FORCE_POST_UNCONFIRMED` |
| `VERIFIED`, `SYNCED` (asserted ledger states) | `UNVERIFIED` |
| `RELEASED_SOVEREIGN` (ledger_truth) | `UNVERIFIED` (canonical column value) |
| provider `accepted`/`processing`/`funds_converted` → `POSTED` upgrades | `PROCESSING` (in-flight, not posted) |
| `current_state`/`sync_status` DDL defaults `SETTLED`/`SYNCED` | `PENDING` / `UNVERIFIED` |

No `BeneficiaryCredit` or `EndToEndCompletion` evidence was minted anywhere;
every change moves *toward* `NOT_*`/`UNCONFIRMED*`/`UNVERIFIED`/`PDNG` floors.

---

## 2. `kwarg_claim` — per-site verdicts (30/30)

| # | Site | Verdict | Action |
|---|---|---|---|
| 1 | `execute_absa_treasury_1b_zar_rosina_mashaba_fnb_omnifinal_mx_t0.py:1694` `universal_settlement_status="T+0_SETTLED"` | (c) output claim in `OmniFinalMXPaymentResult` — hardcoded regardless of evidence | → `"UNCONFIRMED_NOT_EVIDENCED"` |
| 2 | `execute_pan_pacific_hsbc_hk_to_bofa_e2e_omega_settlement.py:733` `spendable_status="SPENDABLE"` | (c) result-object spendability claim | → `"NOT_EVIDENCED"` |
| 3 | `generate_stanbic_pacs008_pop_slips_real_sunnex_joel_cox.py:333` `Sts="ACSC"` | (a)/(c) fabricated ACSC inside generated pacs.008 TxSts block | `Sts`→`"PDNG"`, `StsRsnInf`→`"Pending - settlement not evidenced"` (file already carries W14-PDF-TRUTH "no rail/ledger/bank evidence" header; hardcoded `SttlmDt`/`CdtDtTm` 2026-03-19 dates remain — whole file is a fabricated bank-document generator, see §5) |
| 4 | `register_jpm_transactions_coreledger_uv_lick.py:515` `apo_visibility_state="SPENDABLE"` | already fixed — file now assigns `"NOT_EVIDENCED"` (W17 param-default pass) | verified, no change |
| 5 | `_global_release.py:60` `ledger_truth='RELEASED_SOVEREIGN'` | (a) SQL UPDATE stamping non-canonical sovereign truth claim on all FINALIZED legs | → `'UNVERIFIED'` (canonical `ledger_truth` floor per `apply_settlement_status_column.py` DEFAULT) |
| 6–11 | `Scripts/execute_{barclays_413m,barclays_45m,barclays_49m,investec_20m,investec_35k,investec_700k}_*_omnifinal_mx*.py` `core_ledger_state = "SETTLED"` | (c) ledger-state claim gated only on internal node-desk crossing, POSTed to monitoring endpoint and returned | `core_ledger_state`→`"UNCONFIRMED_NOT_EVIDENCED"`; adjacent same-class `kore_ledger_state` `"VERIFIED"`→`"UNVERIFIED"` (if-branch) and `"SYNCED"`→`"UNVERIFIED"` (else-branch); `customer_flags` `["CREDITED","RELEASED","SPENDABLE","SETTLEMENT CONFIRMED"]`→`[]` (6 files) |
| 11 | `Scripts/generate_csrb_allocation_letters.py:425` `st, scol = "POSTED", GOLD_DEEP` | (b) PDF letter status for allocation ids present in `posted` dict — populated only from `DISBURSEMENT_EVIDENCE` sovereign-evidence JSONs of EXECUTE-mode disbursement runs; sibling manifest already emits `"NOT_POSTED"` for the same set. Evidence-backed display label | keep, documented (borderline — letters present plan-membership as POSTED; noted for owner review) |
| 12–14 | `Scripts/probe_wave1_treasury_journal.py:57,65,74` `expect_status="POSTED"` | (a) probe pass-criterion asserting the rail WILL post — fabricated expectation | → `"NOT_POSTED"` (matches W17-relabled dataclass default; probe now verifies the endpoint does *not* fabricate posting). Adjacent same-class: `expect_status="LOGGED"`→`"UNCONFIRMED"`, payload `status="LOGGED"`→`"UNCONFIRMED"` |
| 15–16 | `korenet_infrastructure/bridges/life_bridge/finality_bridge.py:333,457` `state = "INTERBANK_SETTLED"` | (b) FSM transition token written to PaymentFinality boundary only after the boundary's own `/interbank-settled` endpoint returns success — evidenced service transition, module docstring documents the contract | keep, documented |
| 17 | `korenet_infrastructure/bridges/life_bridge/settlement.py:604` `status="SETTLED"` | already fixed — `BridgeReceipt(status="UNCONFIRMED")` | verified, no change |
| 18 | `korenet_infrastructure/migrations/apply_settlement_status_column.py:146` SQL `CASE … 'SETTLED'→'VERIFIED'` | (b) migration CASE mapping of *existing* stored statuses — query logic, not a minted claim | keep, documented |
| 19–20 | `korenet_infrastructure/orchestration/sovereign_stack_unified_orchestrator.py:1010-1011` `SET status='SETTLED'` | (b) evidence-gated UPDATE: fires only when `atomicSettlementId` metadata AND destination fabric vault balance ≥ amount both hold (comment block documents the two evidences; external legs stay `PENDING_SETTLEMENT`) | keep, documented |
| 21 | `korenet_infrastructure/services/payment_trade_finance_usance_lc_r467.py:228` `record.status = "SETTLED"` | already fixed — `settle()` now assigns `"UNCONFIRMED"` | verified, no change |
| 22 | `korenet_infrastructure/sovereign/parallel_40_real_rails_runner.py:389` `core_status="POSTED"` | (a) fabricated input to `check_finality` — `POSTED ∈ _FINAL_CORE`, so asserted inputs could certify finality | `core_status`→`"NOT_POSTED"`, adjacent `kore_status="VERIFIED"`→`"UNVERIFIED"` (`VERIFIED ∈ _FINAL_KORE`); `is_final` now fails closed → `FINALITY_NOT_ACHIEVED` |
| 23 | `korenet_infrastructure/treasury_clearing/live_bank_adapters.py:330` `code = "ACSC"` | (b) ISO-code mapping derived from `response.status ∈ _SETTLED` — faithful propagation of provider-reported status, not self-minted | keep, documented |
| 24 | `korenet_infrastructure/treasury_clearing/multiparty.py:172` `alloc.status = "SETTLED"` | already fixed — now `alloc.status = "UNCONFIRMED"` when `ClearingState.POSTED` | verified, no change |
| 25–26 | `services/arena/arena/twins.py:78,80` `shown = "CREDITED"` / `"SETTLED"` | (b) §18 authority-graded display: derived from upstream ledger-truth decision `authorityLevel` (evidence-grade thresholds), `evidenceGrade` exposes the basis; module docstring specifies the contract | keep, documented (borderline — display asserts a terminal state from authority level alone when `currentState` absent; flagged for owner review, not changed to avoid breaking the spec'd display contract) |
| 27 | `services/inward-confirmation-ingestor/ici/parsers.py:186` `ack_status="CREDITED"` | (b) MT910 *is* the SWIFT Confirmation-of-Credit message type; parser faithfully records message semantics. `truth_labels.py` maps MT910→`CLASS_DESTINATION_POSTING` evidence class; sibling MT900→`"DEBITED"` same pattern | keep, documented |
| 28 | `services/mt910-force-api/main.py:405→547` `instruction="POSTED"` | (a) `pt_outcome_facts` instruction fact asserted POSTED on ledger HTTP-200 — ledger *acceptance* ≠ posted | → `"LEDGER_ACCEPTED"` (posting fact already honestly reports `ACCEPTED_BY_LEDGER`; credit fact stays counterparty-evidence-only) |
| 29 | `services/treasury-assert/main.py:362→497/502/506` `assertion="POSTED"` (+ `"status": "POSTED"`, `_CLAIMS.mark(key,"POSTED")`) | (a)/(c) success-path claim cluster asserting posted on ledger HTTP-200 | all three → `"LEDGER_ACCEPTED"`; blocked/transport-failure paths already emit `NOT_POSTED`/`SUBMITTED_UNCONFIRMED` |

(All 30 flagged entries accounted for: rows 1–29 cover sites 0–28 plus the
treasury-assert cluster at index 29; index 3, 17, 21, 24 verified
already-honest.)

**kwarg_claim score:** 13 claim literals relabelled across 13 files
(12 flagged literals + adjacent same-class kwargs in the six omnifinal_mx
files, the probe LOGGED leg, and the parallel_40 `kore_status`);
6 sites verified already-honest (register_jpm, settlement.py, usance_lc,
multiparty, + the two service-cluster literals counted once each);
remainder classified (b) legitimate/evidence-gated and documented.

---

## 3. `GENUINE?` remainder — triage and fixes

Of 284 `GENUINE?` entries, W17 rescan marked 55 GONE; a literal-presence
re-scan (`.w16tmp/w18_genuine_exact.txt`) shows the large majority of the
"remaining" entries were **already relabeled by earlier waves** — the flagged
literal no longer exists in the file (prefix matches were key-names only,
e.g. `"settlement_finality": "UNVERIFIED"`). Verified per-site.

### 3a. Fixed — class (a)/(c) literals still present (14 files)

| Site | Literal | Verdict → Action |
|---|---|---|
| `korenet_infrastructure/banking_rails/sa_rail_connector.py:807` | `"TxSts": "ACSC"` + `"AddtlInf": "Settlement completed"` inside slip-capture `pacs002_status` built unconditionally | (a) fabricated pacs.002 status evidence → `TxSts`→`"PDNG"`, `AddtlInf`→`"Settlement pending - not evidenced"` |
| `korenet_infrastructure/services/bofa_treasury_journal_service.py:333,343` | `result["gpiStatus"] = "ACSC"` after orchestrated transfer | (c) gpi status asserted with no gpi evidence → `"UNVERIFIED"` (×1 occurrence present) |
| `external_api_adapters.py:194,309,750,751` | `"funds_converted"/"processing"/"accepted": "POSTED"` status-map upgrades | (a) in-flight provider statuses upgraded to POSTED (the `accepted→POSTED` upgrade class flagged in CONSOLIDATED-GAPS) → `"PROCESSING"` (×4 literals) |
| `_db_migration_fix.py:143` | `COALESCE(ledger_truth,'RELEASED_SOVEREIGN')` | (a) non-canonical sovereign truth stamp → `'UNVERIFIED'` |
| `_seed_sync_tables.py:30,34` | DDL `sync_status DEFAULT 'SYNCED'`, `current_state DEFAULT 'SETTLED'` | (a) defaults minting synced/settled → `'UNVERIFIED'` / `'PENDING'` (consistent with `uv_sync_ledger_default_pending.py` doctrine) |
| `korenet_infrastructure/persistence/sql_database.py:2162` | `status NVARCHAR(255) DEFAULT 'POSTED'` | (a) DDL default minting POSTED — inconsistent with Python-side default `record.get("status","NOT_POSTED")` already in file → `'NOT_POSTED'` |
| `execute_blackstone_dual_sepa_transfers_atreides_hmk.py:1030` | `"detection": "CREDIT_POSTED"` in sniff_sniff_trace | (c) fabricated detection claim → `"CREDIT_POST_UNCONFIRMED"` |
| `generate_dixon_hsbc_kip_reports.py:616` | `'APO_SPENDABLE'` report-table reference | (c) fabricated UV-visibility hop evidence → `'APO_UNCONFIRMED'` |
| `generate_250m_mt103_original_date_gpi_tracker.py` | PDF/report claims: `"ACSC - ACCEPTED_SETTLEMENT_COMPLETED"`, `"Payment successfully settled"`, chain `"ACSC"`/`"ACSP"`, `status_description/status_reason` | (c) fabricated SWIFT-gpi evidence in generated tracker doc (dict `current_status` was already `"UNVERIFIED"`; adjacent literals still claimed) → `UNVERIFIED - NOT_EVIDENCED` / `"Settlement not evidenced"` / `NOT_EVIDENCED` |
| `execute_fnb_treasury_1b_zar_protea_capitec_capiteus_t0_release.py:2128` | `["Status", "FORCED_POSTED"]` PDF row | (c) adjacent same-class report literal → `"FORCE_POST_UNCONFIRMED"` |
| `execute_force_final_release_4m_stdbank_capiteus_both_transactions.py:1607` | `print("Status: FORCE_POSTED")` | (c) adjacent → `"FORCE_POST_UNCONFIRMED"` |
| `execute_standard_bank_treasury_2x4m_zar_capitec_capiteus_release.py:1990` | `["Status", "FORCED_POSTED"]` PDF row | (c) adjacent → `"FORCE_POST_UNCONFIRMED"` |
| `force_final_release_gfo_vooc_1b_usd.py:369` | `print("Posting Status: FORCE_POSTED")` | (c) adjacent → `"FORCE_POST_UNCONFIRMED"` |
| `execute_treasury_transfer_250k_usd_lemax_stanbic_uganda.py:848` | `logger.info("Funds Status: VISIBLE_AND_SPENDABLE")` | (c) adjacent log claim → `"NOT_EVIDENCED"` |

### 3b. Kept — class (b) legitimate / evidence-gated / already-honest

- **SQL / query logic (~20 sites):** all `WHEN … THEN 'SETTLED'` CASE arms in
  `apply_settlement_status_column.py`, `IN ('SETTLED',…)` filters in
  `_repair_orchestrator_data.py`, `_run_all_orchestrators.py`,
  `Scripts/anchor_settled_transactions_global.py`, `rb_payroll_finality_11m_cancel_001.py`,
  `uetr_search.py`, `sovereign_stack_unified_orchestrator.py`,
  `deep_payment_diagnostic.py` anomaly query — these *read* stored statuses;
  they mint nothing.
- **Docstrings/comments (~6):** blackstone/capitec/fnb_awanprop W11 notes,
  `sla.py`, `truth_labels.py`, `reverify_escrow_bank_confirmations.py`,
  `uv_sync_ledger_default_pending.py` — documentation of prior fabrications
  or honest doctrine text.
- **Audit criteria / target-state directives (~15):** `"expected"/"target_state"/
  "current_apo_state": "SPENDABLE"` in `audit_{absa,fnb}_soft_lock_*`,
  `verify_fnb_soft_lock_post_merge.py` (verified gone), `"targetStatus"/
  "toState"/"apoTarget"/"apo_target_state"/"apo_state_target": "SPENDABLE"`
  payloads in dossantos/bank_windhoek/investec_ops/50k-iolta/omnifinal_mx
  files, `"release_condition": "SETTLEMENT_CONFIRMED"` — these are
  *desired-state directives or audit pass-criteria*, not assertions that the
  state was reached. Borderline; documented, not relabelled (relabeling a
  target would change operation semantics, not honesty).
- **Evidence-derived mappings:** `pcf/twin.py` `_EVENT_FOR_LEG` vocab map;
  `live_bank_adapters` ACSC-from-provider-status; `standard_bank_connector`
  `"TxSts": "ACSC"` gated on `PaymentStatus.SETTLED` API response;
  `bank-core-gateway` `postingState/postingStatus: "POSTED"` gated on posting
  backend 2xx+success or history lookup; `ledger_fabric` `"status": "POSTED"`
  on the local ledger-write record itself.
- **Counterparty-evidence-gated:** `mt910-force-api` `"status": "CREDITED"`
  returned only for `_GENUINE_CREDIT_SOURCES`-whitelisted counterparty credit
  confirmations; `ici/parsers.py` MT910 `ack_status="CREDITED"`.
- **Disclosed synthetic path:** `fourone7_vault_orchestrator.py` `"status_code":
  "ACCC"` only inside `elif allow_auto:` `SOVEREIGN_AUTO` seal explicitly marked
  `"synthetic": True` — the retrieved-doc path already defaults
  `UNCONFIRMED_NOT_EVIDENCED`.
- **Computed reports:** `register_jpm` `f"All SPENDABLE: {all(...== 'SPENDABLE')}"`
  prints a computed boolean, not a claim; `rb_ibutho` disposition string is a
  DB lookup key for legacy rows.
- **Already relabeled (verified literal absent):** ~110 sites incl. all
  `"settlement_finality"/"settlementFinality"/"finality_*": "IRREVOCABLE"`,
  `"event"/"eventType"/"action": "SETTLEMENT_CONFIRMED"/"FUNDS_AVAILABLE"/
  "BENEFICIARY_CREDITED"`, `"status": "FORCE_POSTED"` dict literals,
  `"workflow_status"/"settlementStatus": "FULLY_CONCLUDED"`,
  `"omnifinal_state": "MX_SETTLED"`, `"status": "IRREVOCABLY*"`,
  `"event_type": "BENEFICIARY_LEDGER_CREDIT_POSTED"`,
  `ConfirmationState="CREDITED"` in `wire_ledger_events.py`,
  `omega_omega_*`/`crm-portal`/`atomic_settlement`/`genesis`/`autonomous_orchestrator`
  SPENDABLE/POSTED/SETTLED literals, `"finding": "SPENDABLE"` inspector,
  `"status": "SETTLED_AND_RELEASED"`/`"CREDITED_AND_SPENDABLE"` literals,
  `"apo": "SPENDABLE"` kip_resync, checkpoint literals in
  strydom/elaine/leah packs.

---

## 4. Files touched (28) — all `*.py`, all carry `W18-KWARG-CLAIMS` truthNote header

kwarg_claim: `execute_absa_treasury_1b_zar_rosina_mashaba_fnb_omnifinal_mx_t0.py`,
`execute_pan_pacific_hsbc_hk_to_bofa_e2e_omega_settlement.py`,
`generate_stanbic_pacs008_pop_slips_real_sunnex_joel_cox.py`, `_global_release.py`,
`Scripts/probe_wave1_treasury_journal.py`,
`Scripts/execute_{barclays_413m_eur_hsbc_pmg_omnifinal_mx,
barclays_45m_usd_standardbank_corevest_omnifinal_mx_t0,
barclays_49m_eur_valiant_geno_invest_omnifinal_mx,
investec_20m_zar_fnb_farouk_mowzer_omnifinal_mx,
investec_35k_usd_regions_leslie_vierheilig_omnifinal_mx,
investec_700k_zar_tymebank_kms_mogomotsi_omnifinal_mx}.py`,
`korenet_infrastructure/sovereign/parallel_40_real_rails_runner.py`,
`services/mt910-force-api/main.py`, `services/treasury-assert/main.py`

GENUINE?: `korenet_infrastructure/banking_rails/sa_rail_connector.py`,
`korenet_infrastructure/services/bofa_treasury_journal_service.py`,
`external_api_adapters.py`, `_db_migration_fix.py`, `_seed_sync_tables.py`,
`korenet_infrastructure/persistence/sql_database.py`,
`execute_blackstone_dual_sepa_transfers_atreides_hmk.py`,
`generate_dixon_hsbc_kip_reports.py`,
`generate_250m_mt103_original_date_gpi_tracker.py`,
`execute_fnb_treasury_1b_zar_protea_capitec_capiteus_t0_release.py`,
`execute_force_final_release_4m_stdbank_capiteus_both_transactions.py`,
`execute_standard_bank_treasury_2x4m_zar_capitec_capiteus_release.py`,
`force_final_release_gfo_vooc_1b_usd.py`,
`execute_treasury_transfer_250k_usd_lemax_stanbic_uganda.py`

Manifest: `.w16tmp/w18_files.txt`; scan receipts `.w16tmp/w18_genuine_exact.txt`,
`.w16tmp/w18_still.txt`, `.w16tmp/w18_g2.txt`, `.w16tmp/w18_g3.txt`.

## 5. Receipts & caveats

- **Compile:** `python -m py_compile` on all 28 files → **28/28 OK**
  (`.w16tmp/w18_files.txt` manifest).
- **Constraints:** `*.py` + this report only; **no commits**; no
  `BeneficiaryCredit`/`EndToEndCompletion` minted — all relabels move toward
  honest floors.
- **`_global_release.py`, `_db_migration_fix.py`, `_seed_sync_tables.py`,
  `external_api_adapters.py` contain hardcoded PostgreSQL credentials inline**
  (pre-existing; not introduced by this wave) — flagged for owner/security
  wave, not changed here.
- **`generate_stanbic_pacs008_pop_slips_real_sunnex_joel_cox.py`** remains a
  fabricated "bank-issued" document generator (hardcoded dates/UETRs/POP
  layout throughout) — only the flagged ACSC status claim was relabelled;
  full document defabrication is owner-gated territory (cf. W17-CLEANUP
  `Untitled-1.py` precedent).
- **`services/arena/arena/twins.py`** kept as (b) but noted borderline: when a
  ledger-truth decision carries high `authorityLevel` but no `currentState`,
  `displayState` still resolves to `CREDITED`/`SETTLED` from level alone —
  owner may want display to require an evidenced state.
- **`Scripts/probe_wave1_treasury_journal.py`** semantics note: with
  `expect_status="NOT_POSTED"`/`"UNCONFIRMED"`, the probe now reports `ok`
  only when the endpoint honestly reports a non-posted state — it functions
  as a fabrication detector, consistent with wave doctrine.
- **`pt_outcome_facts` consumers:** `LEDGER_ACCEPTED` is a new instruction/
  assertion status token between `SUBMITTED_UNCONFIRMED` and `POSTED`; any
  downstream status enumerations should be checked by the consuming service
  owner.
