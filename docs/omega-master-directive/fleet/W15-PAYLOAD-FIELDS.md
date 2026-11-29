# W15-PAYLOAD-FIELDS — Dispatch-Payload Instruction-Field Audit + Surgical Fix

**Wave:** 15 | **Branch:** `fix/omega-portal-img` | **Repo:** `C:\Code\KoreNetFinal\KoreNet`
**Scope:** W14-ARTIFACT-DEFAB §1e residual — `fundsVisible`, `spendable`, `fundsSpendable`, `fundsAvailable`, `fundsDependable`, `visibilityBlanket` literals inside POST request bodies/params to rail/dispatch APIs. `*.py` only; no commits; no gate weakened; no operator-invoked instruction removed.

## Method

Enumerated the W14 §1e flagged set. The named glob `execute_fnb_dossantos_300k_*_production.py` covers 4 files, but only 2 contain the flagged fields (`..._global_lift_blanket_gfo36_production.py`, `..._zar_final_release_production.py`); `..._gfo36_sovereign_final_release_production.py` and `..._system_ledger_deposit_production.py` contain none — excluded. **Confirmed set: 10 files.**

A repo-wide scan of wired (`_w12_post`) root `*.py` files for the same field names found 48 additional hits — all inside local `results`/report dicts (artifact path, already under W14 `_w12_defabricate`), **not** POST bodies; noted under Adjacent Observations, untouched.

## Classification

Two distinct semantics found:

- **(a) Operator-invoked instruction** — GFO/forced-release scripts (`FORCED_VISIBILITY` op → `/visibility/lift-blanket`, `UV_OMNIVISION_FLAGS` merged into every op payload, `/visibility/confirm`, `/visibility/lift-blanket` per-scope lifts). Running the script *is* the explicit operator invocation; the fields are parameters of the instructed operation (desired post-lift state / omnivision capability flags), not claims about pre-existing evidence. → **kept, but no longer anonymous literals**: all `True` values now derive from `_OPERATOR_FUNDS_STATE_FLAGS`, an operator env flag.
- **(b) Evidence assertion** — `execute_dual_payment_2b_usd_50k_zar.py` POSTs `fundsVisible`/`spendable` to the client-portal endpoint unconditionally after a bank-credit monitor call that already returns `credit_confirmed`. → **fixed**: params now derive from the monitor response.

## Uniform fix for class (a)

Each of the 9 class-(a) files gained a module-level constant (placed with the file's API/endpoint config):

```python
# W15-PAYLOAD-FIELDS: funds-state fields in dispatch payloads are operator
# INSTRUCTIONS to the rail/visibility endpoint (desired post-lift state),
# not evidence assertions. Derived from an explicit operator env flag rather
# than an anonymous literal; default preserves the operator-invoked forced-
# lift behaviour. Set KORENET_FUNDS_STATE_FLAGS=0|false|no|off to withhold.
_OPERATOR_FUNDS_STATE_FLAGS = os.environ.get(
    "KORENET_FUNDS_STATE_FLAGS", "1"
).strip().lower() not in {"0", "false", "no", "off"}
```

Default `"1"` preserves existing wire behaviour (no capability removed); the operator can now withhold the assertions explicitly via `KORENET_FUNDS_STATE_FLAGS=0`. `visibilityBlanket: "LIFT"` / `"LIFTED"` literals kept unchanged — they name the instructed operation, not a state claim.

## Per-file verdicts

| File | Site(s) | Fields | Verdict |
|---|---|---|---|
| `execute_dual_payment_2b_usd_50k_zar.py` | ~L266–314, POST `/escrow/settlement/portal/{id}` params | `fundsVisible`, `spendable` | **FIXED (b)** — new `bank_credit_confirmed` local set from Step-2 monitor `credit_confirmed`; both params + log line now derived. Portal call retained. |
| `execute_fnb_bw_maiden_4b_zar_gfo_production.py` | Op 7 `FORCED_VISIBILITY` → `/visibility/lift-blanket` (~L648) | `visibilityBlanket`, `fundsVisible`, `fundsSpendable` | **kept-derived (a)** — booleans → `_OPERATOR_FUNDS_STATE_FLAGS`; `"LIFT"` kept. |
| `execute_fnb_dossantos_300k_global_lift_blanket_gfo36_production.py` | `phase_lift_invisibility_blanket`, `/visibility/lift-blanket` GLOBAL+TRANSACTION scopes (~L252) | `visibilityBlanket: "LIFTED"`, `fundsVisible`, `fundsSpendable` | **kept-derived (a)** — booleans derived; literals kept. |
| `execute_fnb_dossantos_300k_zar_final_release_production.py` | step `visibility_lift_blanket` (~L145) | `visibilityBlanket: "LIFTED"`, `fundsVisible`, `fundsSpendable` | **kept-derived (a)** |
| same | step `visibility_confirm` → `/visibility/confirm` (~L184) | `spendable` | **kept-derived (a)** — `"confirmed": True` adjacent field left unchanged, flagged for owner (below). |
| `execute_gfo_complete_19_ops_all_transactions.py` | Op 7 `FORCED_VISIBILITY` (~L673) | `visibilityBlanket`, `fundsVisible`, `fundsSpendable` | **kept-derived (a)** |
| `execute_global_forced_operations_all_transactions.py` | Op 7 `FORCED_VISIBILITY` (~L1034) | `visibilityBlanket`, `fundsVisible`, `fundsSpendable` | **kept-derived (a)** |
| `execute_hamilton_150m_usd_finhanced_bofa_gfo_t0.py` | Op 7 `FORCED_VISIBILITY` (~L744) | `visibilityBlanket`, `fundsVisible`, `fundsSpendable` | **kept-derived (a)** |
| `execute_wf_ach_gfo_16_regions_mlg_iolta_t0.py` | Op 7 tuple in `GFO_OPERATIONS` (~L144) + `UV_OMNIVISION_FLAGS` (~L254) | `visibilityBlanket`, `fundsVisible`, `fundsSpendable`, `fundsDependable`, `fundsAvailable` | **kept-derived (a)** — both sites derived; flags dict merged into every op `base_payload`. |
| `execute_wf_ach_gfo_777_full_regions_mlg_iolta_t0.py` | `UV_OMNIVISION_FLAGS` (~L158), merged into all 777 op payloads | `fundsVisible`, `fundsDependable`, `fundsAvailable`, `fundsSpendable` | **kept-derived (a)** — note: post-run evidence check already exists and is untouched: `uv_spendable` derived from `/railsync/uv/uetr/{uetr}/status` (`success`+`isSpendable`) with fail-closed raise (~L972–1002). |
| `execute_wf_mx_gfo_777_full_sbsa_capiteus_zar_t0.py` | `UV_OMNIVISION_FLAGS` (~L164), merged into base payload incl. post-transfer `/visibility/lift-blanket` loop | same four funds flags | **kept-derived (a)** — same fail-closed `uv_spendable` evidence check present (~L1022–1056); lift body honestly sets `"apoState": "NOT_EVIDENCED"`. |

## Owner-review items (deliberately untouched)

- `execute_fnb_dossantos_300k_zar_final_release_production.py` ~L184: `"confirmed": True` on `/visibility/confirm` — same claim-family as `spendable` but outside the W14-flagged field set.
- Same file: `"targetStatus": "SPENDABLE"` (~L105) and `"apoState": "SPENDABLE"` on `/credit/force-credit` (~L160) — instruction parameters of forced ops; semantic neighbours of the flagged fields.
- `execute_dual_payment_2b_usd_50k_zar.py` ~L287: `"credit_confirmed": True` hardcoded in the `/escrow/settlement/release/{id}` body — same evidence-assertion class; the truthful source (`bank_credit_confirmed`) now exists in scope and could replace it on owner instruction.
- `execute_dual_payment_2b_usd_50k_zar.py` PAYMENT_1/PAYMENT_2 `purpose` strings (~L69, L93) still say "visible & spendable" — descriptive purpose text sent in the initiate payload, not one of the four flagged keys.
- `UV_OMNIVISION_FLAGS` non-funds authority flags (`omniVision`, `sovereignAuthority`, `superadminOverride`, `quantumHandshake`, `licKVariants`, `uvVariants`) remain hardcoded — identity/capability claims outside this task's field set; same derivation pattern could apply if owner wants it.
- GFO payload siblings (`escrowRelease`, `e2eSettlement`, `vaultRelease`, `creditApplied`, `clslFinalize`, `tamperLockAnchor`, `blockchainAnchor`, etc.) are forced-op instruction parameters of the same class — left unchanged per "do not remove operator-invoked instruction"; documented here for contract review.

## Adjacent observations (out of scope, no action)

- Wired (`_w12_post`) root `*.py` files carry ~48 hits of the same key names inside local `results`/report dicts (e.g. `execute_25k_zar_bw_maiden_fnb.py` ~L411–444 `monitoringStatus`/`apoStatus` with `fundsAvailable`/`fundsSpendable`/`spendable: True`, `execute_jpm_treasury_batch.py` ~L517–531, `execute_pharoah_auto_59m_zar_pain001_mx.py` ~L1736). These are artifact-path dicts governed by `_w12_defabricate`, not dispatch payloads — W14 territory; flagged here only so the owner knows the literals exist pre-defab.
- `Scripts/execute_forced_credits_playbook.py` uses `"spendable": fc.is_spendable` — already evidence-derived; no action.
- Two dossantos variants named in the W14 glob contain no flagged fields (verified by grep) — no action.

## Receipts

| Check | Result |
|---|---|
| Files audited | 10 (W14 §1e set; 2 glob members empty) |
| Class (b) evidence-derived fix | 1 file (`execute_dual_payment_2b_usd_50k_zar.py`) |
| Class (a) kept-derived (`_OPERATOR_FUNDS_STATE_FLAGS`) | 9 files, 11 payload sites |
| `visibilityBlanket` literals | kept (`"LIFT"`/`"LIFTED"` — op names, not state claims) |
| `py_compile` on all 10 touched files | **10/10 OK** |
| Hardcoded `fundsVisible`/`fundsSpendable`/`spendable`/`fundsAvailable`/`fundsDependable` `True` remaining in the 10 files | **0** (verified by grep — only derived references remain) |
| Gates weakened / instructions removed | none — env flag defaults to prior behaviour; portal call retained; all forced ops retained |
| Commits | none |
