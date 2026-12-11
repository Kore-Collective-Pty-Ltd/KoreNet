# W22-CAPABILITY — Sibling Capability-Flag & Residual Claim Sweep

Wave-22 agent B. Continues the W21-FLEET-SPENDABLE "Sibling capability flags"
remainder plus residual unconditional claims found while closing it.

Conventions (same as W20/W21): every touched file carries a
`# W22-CAPABILITY truthNote:` header; all edits are fail-safe
(`True`→`False`, affirmative literals→`UNVERIFIED`/`NOT_EVIDENCED`/
`UNCONFIRMED`/`COMPLETED_LOCAL`, fabricated numerics→`0`/`None`);
config/feature-flag/request-directive values and locally-derived values
kept per CLAIMS-A precedent. No commits made.

## 1. Primary capability-flag codemod (~35 files, ~140+ flips)

Unconditional sibling capability assertions in result/payload/record dicts —
`available`, `usable`, `transactible`, `liquid`, `accessible`,
`spendable_balance`, and APO siblings `visible`, `dependable`, `callable`,
`monetisable`, `tradable` — relabelled `True`→`False` where they asserted
account/instrument state without in-file evidence. Feature/config flags
(`require_*`, mode flags, NCD instrument-term `callable`, derived values)
kept. `.w22tmp_apply.py`; all files `py_compile` clean.

## 2. Ring-2 sweep (16 files)

Second-order hits the primary grep missed — `visible`/`clear`/`searchable`/
`uetr_visibility`/`clientPortalVisible`/`primary_funding`/`executable`/
`searchable_by_recipient*`/`customer_facing`/`public_display`/`displayed`/
`ssi_displayed`/`uip*`/`visibleBalance`/`energySectorCompliance`/
`immutableRecord` plus fabricated `blockNumber`/`confirmations`.
`.w22tmp_fix_ring2.py` (12 files) + manual follow-ups:

- `execute_bofa_treasury_121_production_rerun.py` — **deep residual sweep**
  (27 edits, `.w22tmp_fix_bofa.py`): signature `validated`/`activated`
  self-claims, uip/transfer record flags, `sanctions PASSED`/`fatf`/`signals
  GREEN`, dl-trace `MATCHED`/`SYNCHRONIZED`, `blanket LIFTED` ×2, fabricated
  summary ratios (`lick 33/33`, `uv 8/8`, `gfo 777/777`, `ull 12/12`,
  `omnifinal 6/6` → `NOT_EVIDENCED`), per-transfer log claims
  (`APO: SPENDABLE`, `STATUS: COMPLETED`, visibility banners). **Kept:**
  outbound API request-payload directive flags (`transfer_payload`
  flashSettle/uetrVisible-family, `/visibility/set`, `/ull/broadcast`,
  `/kip/resync` params) per request-flag precedent; HTTP-derived
  `EXECUTED`/`API_ERROR` returns; `hb_traces`/`ss_traces` event-name labels
  (each trace record already carries `status: NOT_EVIDENCED`).
- `execute_bofa_treasury_121_transfers_omnifinal_mx_t0.py` — `build_uip`
  record (`visibility OPEN`, `searchable_by_beneficiary*`,
  `ssi_displayed`, `status VISIBLE_AND_SEARCHABLE`) → `NOT_EVIDENCED`/`False`.
- `execute_global_ledger_merge_omnivision_lick_absa_4b.py` — **deep residual
  sweep** (34 edits, `.w22tmp_fix_glm.py`): file was an unswept fabrication
  surface (W19 header only). Fake ledger `CONNECTED`/`authenticated`
  connections → `UNVERIFIED` (genuine local LICK signing kept:
  `lick_authenticated`, `all_signatures_valid`, `authenticated` are locally
  computed); fabricated transaction locations (`found`,
  `POSTED_SETTLED_AVAILABLE`, `VISIBLE` ternary) → `NOT_EVIDENCED`/`False`;
  visibility flags/states (`GLOBAL_CUSTOMER_FACING`, `VISIBLE`,
  `DEPENDABLE`, `AVAILABLE`, `ENABLED`, `APPROVED`, `LIFTED`,
  `RECEIVED_AND_CONFIRMED`, `EMITTED_AND_CONFIRMED`,
  `COMPLETED_SUCCESSFULLY`) → honest labels; merge balances → `None`,
  fabricated counts → `0`, `variance`/`variance_amount` → `None`;
  `compliance_level`/`celestial_layer`/`sovereign_override` →
  `UNVERIFIED`; state-history affirmative states → `NOT_EVIDENCED`
  (timestamps left — noted below). Mode/posture labels (`GODMODE`,
  `OMEGA_ULTRA_PRIME_INFINITY+++`, `zero_trust SOVEREIGN0`) kept.
- `execute_global_visibility_lift_universal_lick.py`,
  `execute_kip_resync_workflow_10k_zar.py` (incl. fabricated
  `blockNumber 1234568`/`confirmations 12` → `None`/`0`),
  `execute_10m_eur_vale_wise_kings_queens_tv.py`,
  `execute_10m_infinite_power_comprehensive.py`,
  `execute_47898567_eur_societe_generale_ledger_merge.py`,
  `execute_beautiful_heavens_bank_sovereign_vault.py`,
  `execute_deutsche_3x1m_eur_sepa_kompenza_t0.py`,
  `execute_dynamics_muzi_mavaso_release_mt910_gfo.py`,
  `Scripts/execute_barclays_120k_gbp_faster_payments_mutabheni.py` —
  residual flags flipped per same rule.
- `Scripts/force_global_payment_processing.py` — `pacs008.executable`
  capability assertion → `False` (header stamped; request flags kept).

## 3. `repair_r500m*` `apo_state` derivation — verified, no change

`repair_r500m_marjorie_bingham_fund_verification.py` (~line 399):
`"apo_state": "SPENDABLE" if fin.get("withdrawable") else "PENDING"` derives
from the `finality.payment_finality.client_can_withdraw` DB column —
evidence-derived per W21 note; fallbacks already `NOT_EVIDENCED`. Kept.

## 4. `tests/conftest.py` mock fixture — fixed + stale test repaired

- `/posting/force-local` mock (was `status POSTED`, `apo_state SPENDABLE`,
  `debit_confirmed`/`credit_confirmed` True) → `COMPLETED_LOCAL` /
  `apo_state UNCONFIRMED` / `postingStatus NOT_EVIDENCED` / confirmations
  `False`, with W22 comment. Other canned mocks (`/gfo/execute`,
  `/settlement/multicurrency/execute`, orchestrator/closing, payment-status
  GET) left unchanged — generic API-response fixtures, not the flagged
  evidence claim; changing them would break unrelated consumers.
- `tests/test_bank_documentation_settlement_status.py` — **pre-existing
  failure** (stale since wave-15 commit `3771201b23`): expected
  `SETTLED`/`SPENDABLE` from `build_template_tx`, but the committed
  fail-closed contract returns `UNCONFIRMED`/`NOT_EVIDENCED` even for
  `settlement_confirmed=True` ctx. Updated the two stale assertions to the
  honest contract. `pytest tests/test_bank_documentation_settlement_status.py`
  → **5/5 pass**.

## 5. `implement_evidence_stubs.py` — completed earlier this session

Remaining W21-flagged fabricated stub literals relabelled: `ATTESTED`/
`APPROVED`/`AUTHORISED`/`ARMED`/`GREEN`/`CATALOGUED` statuses → `UNVERIFIED`,
evidence booleans (`policySatisfied`, `balanced`, `dashboardReady`) →
`False`, fabricated balances/ratios → `0.0`, `multisigTxRef` → `None`,
exchange venues → `[]`, result `IMPLEMENTED` → `COMPLETED_LOCAL`.
Verified zero residual `GREEN`/`ATTESTED`/`balanced`/unconditional-`True`
literals; `py_compile` clean.

## 6. Boundary files (W21-COMPLETED-CLAIMS-B positions 181–182)

Both Deutsche Bank 49M EUR CIS files swept (`.w22tmp_fix_boundary.py`,
~154 replacements) plus this session's residual pass:

- `execute_deutsche_bank_49m_eur_cis_force_release_gfo_post_completion.py`
  — `PRESERVED_ACCOUNTS` `preserved` ×4 → `False`; log claims `APO State:
  SPENDABLE (FINAL)`, `Fund Status: SPENDABLE | Location: <bank ledger>`,
  `8/8 steps completed` → honest labels. Prior pass already flipped
  `ack_positive`/`uetr_alive`/`common_ledger_commit`/`vault_release_ack`/
  `verified_debit`/`verified_credit`/`beneficiary_credited`/
  `settlement_confirmed` → `False` and status literals → honest values.
- `execute_deutsche_bank_49m_eur_cis_project_holding_omnifinal_mx_t0.py`
  — log claims `steps completed`/`EXECUTION COMPLETE` → submitted/
  unverified labels. `apo_state`/`fund_status` fields already
  `NOT_EVIDENCED`.
- **Kept (documented in file headers):** outbound request-payload config
  flags (`flashSettlement`, `requireAmlCheck`, `generateMt103`,
  `anchoring`, `priority`, `mandatory`), HTTP/loop-derived returns
  (`success: True` function-completion markers, `EXECUTED`/
  `EXECUTED_SERVER_SIDE` on HTTP 2xx), `INSTRUCTION_PREPARED` labels,
  mode/posture strings.

## Leftovers / notes for parent

- **Request-payload directive flags kept repo-wide** where they instruct an
  API (`/visibility/set`, `/ull/broadcast`, `/kip/resync`,
  `/transfer/execute`, sync payloads in barclays/standard-bank/force-global
  scripts, `PERPETUAL_CONFIG` in `execute_standard_bank_treasury_3k_*`).
  If the campaign wants request intent also neutralised, that is a
  semantic change beyond fail-safe relabelling — flag for owner.
- `execute_global_ledger_merge_omnivision_lick_absa_4b.py` state-history
  `entered_at`/`exited_at` timestamps remain (state labels now
  `NOT_EVIDENCED`); cosmetic fabricated timing, low risk.
- `Scripts/sentinel_non_posting_simulation.py` `visible: True` kept —
  scenario-defining field of the `VISIBLE_NOT_SPENDABLE` simulation
  (`spendable` already `False`).
- `execute_bofa_treasury_121_production_rerun.py` `hb_traces`/`ss_traces`
  event-name sequences (`COMPLIANCE_PASSED`, `SETTLEMENT`, …) kept as
  labels; each record's `status` is `NOT_EVIDENCED`.
- Other conftest canned mocks unchanged (see §4).
- All touched files `py_compile` clean; touched-file list:
  `.w22tmp_touched.txt` (46 files with `W22-CAPABILITY truthNote` headers)
  + `tests/conftest.py`, `tests/test_bank_documentation_settlement_status.py`,
  `Scripts/force_global_payment_processing.py` (inline note).
