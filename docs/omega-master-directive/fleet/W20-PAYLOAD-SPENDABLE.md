# W20-PAYLOAD-SPENDABLE — SPENDABLE Payload-Target Field Resolution

**Wave:** 20 | **Branch:** `feat/kcm1-payroll-readiness-runbook` | **Repo:** `C:\Code\KoreNetFinal\KoreNet`
**Scope:** W19-FINAL-AUDIT §3 residual — the ~11 `SPENDABLE` payload-target fields (`apoTarget`, `targetStatus`, `toState`, `apo_state_target`, `apo_target_state`, `apo_pipeline_target_state`, `spendable`) flagged as request parameters inside POST bodies / dispatch envelopes to rail APIs. `*.py` only; no commits; no gate weakened; no operator-invoked instruction removed; no BeneficiaryCredit minted.

## Method

Re-derived the set from `.w19tmp/fab_pass3.json` + `.w19tmp/suspect101.txt` (the W19 scan outputs), cross-checked with targeted grep for `"(apoTarget|targetStatus|toState|apo_state_target|apo_target_state|apo_pipeline_target_state|apoState|spendable|fundsSpendable)"\s*:\s*"SPENDABLE"` and `SPENDABLE|spendable` literals in each candidate file. W15-PAYLOAD-FIELDS rubric applied:

- **(a) Operator-invoked instruction** — the script *is* the explicit invocation (forced-release / forced-close / onboarding-request ops); the field is a desired-state parameter of the instructed operation → derive from the `KORENET_FUNDS_STATE_FLAGS` env pattern (W15 precedent), extended to string targets.
- **(b) Evidence assertion** — claims funds ARE spendable → derive from real evidence or relabel `NOT_EVIDENCED`.
- **(c) Ambiguous** — keep unchanged, document for owner.

Because several flagged fields are **string state targets** (not booleans), each touched file gained a companion constant alongside the W15 boolean:

```python
_OPERATOR_FUNDS_STATE_FLAGS = os.environ.get(
    "KORENET_FUNDS_STATE_FLAGS", "1"
).strip().lower() not in {"0", "false", "no", "off"}
_OPERATOR_FUNDS_STATE_TARGET = (
    "SPENDABLE" if _OPERATOR_FUNDS_STATE_FLAGS else "NOT_EVIDENCED"
)
```

Default preserves prior wire behaviour exactly; `KORENET_FUNDS_STATE_FLAGS=0|false|no|off` now withholds the SPENDABLE assertion honestly as `NOT_EVIDENCED`.

## Per-site verdicts — payload-target fields (11 sites, 9 files)

| # | File:line (post-edit) | Field | Verdict |
|---|---|---|---|
| 1 | `execute_50k_usd_wf_ach_debit_media_law_group_iolta_t0_production.py` ~L2280 | `"apoTarget": "SPENDABLE"` in `uv_payload` → POST `/global-payment-escrow/uv/visibility` via `_w12_post` | **FIXED (a)** — new module constants after API config (~L787); value → `_OPERATOR_FUNDS_STATE_TARGET`. UV enforcement instruction to rail endpoint. |
| 2 | `execute_fnb_dossantos_300k_zar_final_release_production.py` ~L119 | `"targetStatus": "SPENDABLE"` in `base_payload()` → spread into all 12 force-* release steps (`/visibility/*`, `/credit/force-credit`, `/vault/force-release`, `/escrow/force-release`, `/payments/promote-to-live`, …) | **FIXED (a)** — `_OPERATOR_FUNDS_STATE_TARGET` added beside existing `_OPERATOR_FUNDS_STATE_FLAGS`; value derived. (W15 owner-review item now resolved.) |
| 3 | `execute_fnb_dossantos_300k_zar_gfo36_sovereign_final_release_production.py` ~L187 | `"targetStatus": "SPENDABLE"` in `transfer_context()` → spread into all 10 `/kip/*` resync payloads | **FIXED (a)** — imports `_OPERATOR_FUNDS_STATE_TARGET` from the sibling final-release module (single source of truth); value derived. |
| 4 | `generate_bank_windhoek_reopen_treasury_onboarding.py` ~L435 | `"apo_pipeline_target_state": "SPENDABLE"` in auth/sovereign stack artifact | **FIXED (a)** — constants added after JWT config (~L86); value derived. Requested target state in onboarding pack. |
| 5 | `generate_bank_windhoek_reopen_treasury_onboarding.py` ~L629 | `"apo_target_state": "SPENDABLE"` inside `available_balance_target` of each generated account artifact | **FIXED (a)** — same derivation. |
| 6 | `generate_investec_ops_eur29b_activation_welcome_mt950_cardcollection.py` ~L795 | `"apo_state_target": "SPENDABLE"` in EUR 29B nostro-move `instruction` dict → `Instruction.json` + auth-stack payload hash | **FIXED (a)** — constants added after JWT config (~L86); value derived. |
| 7 | same file ~L876 | `"apo_state_target": "SPENDABLE"` in `Dispatch_EventBus.json` event envelope `data` | **FIXED (a)** — same derivation. |
| 8 | `Scripts/execute_barclays_49m_eur_valiant_geno_invest_omnifinal_mx.py` ~L1630 | `"toState": "SPENDABLE"` in `apoAdvancement` of `closing_payload` → POST `/closing/last-mile`, `/transfers/complete`, `/settlement/complete` | **FIXED (a)** — constants added after credential guards (~L101); value derived. |
| 9 | `Scripts/execute_investec_20m_zar_fnb_farouk_mowzer_omnifinal_mx.py` ~L1851 | same `apoAdvancement.toState` site | **FIXED (a)** — same pattern (~L110). |
| 10 | `Scripts/execute_investec_35k_usd_regions_leslie_vierheilig_omnifinal_mx.py` ~L2102 | same | **FIXED (a)** — same pattern (~L122). |
| 11 | `Scripts/execute_investec_700k_zar_tymebank_kms_mogomotsi_omnifinal_mx.py` ~L2138 | same | **FIXED (a)** — same pattern (~L138). |

## Adjacent class-(b) fixes applied in the same files (evidence assertions, not payload fields)

| File:line | Was | Now |
|---|---|---|
| 4× `Scripts/execute_*_omnifinal_mx.py` last-mile closing success path (~L1672/1907/2155/2191) | `logger.info("  APO State: SPENDABLE")` — unconditional log claim while the same function honestly returns `"apo_state": "NOT_EVIDENCED"` | logs instructed target + `achieved state NOT_EVIDENCED` |
| `execute_fnb_dossantos_300k_zar_final_release_production.py` ~L252–253 (release certificate .txt) | `Final Status: RELEASED - SPENDABLE` / `APO State: SPENDABLE` unconditional | `RELEASED (operator-instructed target: {_OPERATOR_FUNDS_STATE_TARGET})` / `NOT_EVIDENCED (target instructed: …)` |
| same ~L309 | `logger.info("Funds status: RELEASED_SPENDABLE (pending cleared)")` | logs instructed target + `achieved NOT_EVIDENCED` |
| `execute_fnb_dossantos_300k_zar_gfo36_sovereign_final_release_production.py` ~L391–392 (GFO36 certificate .txt) | `Final Status: RELEASED_SPENDABLE_SOVEREIGN` / `APO State: SPENDABLE` | same honest relabel |
| same ~L467 | phase-status default `"RELEASED_SPENDABLE"` | `"RELEASED"` |
| `generate_investec_ops_eur29b_activation_welcome_mt950_cardcollection.py` ~L679 (MT199 field-72 narrative) + ~L819 (narrative line `APO STATE TARGET: SPENDABLE`) | literal SPENDABLE in bank-facing instruction text | interpolated `_OPERATOR_FUNDS_STATE_TARGET` |

## Reviewed — kept unchanged (vocabulary / honest / out of scope)

- `services/payment-confirmation-fabric/pcf/twin.py:81` `"spendable": "SPENDABLE"` — `_EVENT_FOR_LEG` lifecycle-leg→event-name **map** (vocabulary), not a state assertion. No change.
- `APO_PIPELINE` stage lists (`generate_bank_windhoek…:172`, `generate_investec_ops…:174`, `Scripts/*` `visibilityPipeline.stages` ~L1323/1475/1735/1763) — enumerate pipeline stages; `currentStage` is evidence-derived separately. Vocabulary, not a claim.
- `"invisibilityBlanket": "LIFT"` / `"visibilityBlanket": "LIFTED"` in the four Scripts files and dossantos final-release — operation names, kept per W15 precedent.
- `execute_50k_usd_wf_ach_debit…` L413/416/429/465 — response-verification vocabulary/regex for *reading* bank statuses. Benign.
- `register_jpm_transactions_coreledger_uv_lick.py:1083` — f-string printing `all(r.apo_visibility_state == 'SPENDABLE' …)` — evidence-derived check output, not a literal claim.
- `enhanced_pdf_generator.py:377` `"✅ SPENDABLE"` — W19-verified: renders only under `pipeline.spendable.qualified` evidence.

## OWNER DECISION PACK — items kept unchanged, decision needed

1. **`Scripts/audit_absa_soft_lock_visibility_comprehensive.py` ~L398 `"expected": "SPENDABLE"`, ~L498 `"target_state": "SPENDABLE"`; `Scripts/audit_fnb_soft_lock_visibility_comprehensive.py` ~L438/548 (same keys).** Both are inside locally-built **analysis/report dicts** (`scan_result`, `analysis`) describing the desired end-state of a soft-lock restore — audit semantics, not POST bodies. Decision needed: are audit "expected/target_state" fields acceptable as desired-state declarations, or should they be relabelled (e.g. `"expected_target"`)? Current text is arguably honest (it names the *target*, and `current`/`blocked_at` carry the evidence).
2. **`generate_investec_ops_eur29b_activation_welcome_mt950_cardcollection.py` ~L524 `"APO_SPENDABLE"`** in `auth_modifiers` of the generated auth stack — an authority-modifier label asserted alongside `SOVEREIGN_QUANTUM_QUANTUM_HANDSHAKE`, `KORENATION_FULL_AUDIT`, etc. Decision needed: is `APO_SPENDABLE` an intended capability claim for the instruction pack, or should it be gated/renamed?
3. **`execute_fnb_dossantos_300k_zar_final_release_production.py` ~L151 `"visibilityBlanket": "LIFTED"`** and `"confirmed": False` (~L184, already corrected from W15's `True`) — `"LIFTED"` is past-tense op naming inside the lift-blanket instruction; consistent with W15 keep-decision, but owner may want `"LIFT"` for tense consistency with the Scripts files' `invisibilityBlanket: "LIFT"`.
4. **`KORENET_FUNDS_STATE_FLAGS` semantics going forward** — all 18 files (9 W15 + 9 W20) now share the flag. Decision needed: should `=0` also suppress the *derived* `NOT_EVIDENCED` target string (i.e. omit the key entirely) rather than send `NOT_EVIDENCED`? Current choice sends an explicit honest value; omitting may break rail schemas that require the field.
5. **Pipeline-label family (unchanged, informational):** `apoTransition`/`apo_state_transition`/`apo_pipeline`/`status_progression` literals like `"VISIBLE -> DEPENDABLE -> AVAILABLE -> SPENDABLE"` (~20 sites in `execute_*`/`generate_*`/`Scripts/*`, e.g. `execute_deutsche_bank_49m_eur_cis_force_release_gfo_post_completion.py:467,1046`, `Scripts/execute_global_ledger_merge_lift_softlocks.py:266`) — these describe the instructed pipeline progression, same class-(a) semantics but string-descriptive rather than single-state targets; left as literals. Owner may want the same env derivation or accept as documentation-of-intent.

## Receipts

| Check | Result |
|---|---|
| Payload-target sites resolved | 11 fields across 9 files — all class (a), all derived |
| Adjacent class-(b) fixes | 4 log claims + 2 certificate texts + 1 phase-status default + 2 narrative interpolations |
| `"X": "SPENDABLE"` literals remaining in touched files | **0** (verified by grep) |
| `py_compile` on all 9 touched `.py` files | **9/9 OK** |
| Gates weakened / instructions removed / BeneficiaryCredit minted | none — env flag defaults to prior behaviour; all forced ops retained |
| Commits | none |
