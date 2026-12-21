# W8-MEGA-2 — mega-orchestrator / runbook-batch truth wiring

**Wave:** 8 · **Agent:** W8-MEGA-2 · **Branch:** `fix/omega-portal-img` (uncommitted, `*.py` only — `Scripts/` is gitignored, all changes are working-tree)
**Scope:** the two money-touching mega-orchestrators flagged in `W7-SCRIPTS-SWEEP.md` known-gap #7 (exact paths verified against the sweep):

- `Scripts/execute_customer_visible_full_stack_go_live_v1.py` (201 → ~330 lines)
- `Scripts/execute_gfo36_confirmed_runbooks.py` (345 → ~540 lines)

Canonical refs used: `services/shared/payment_truth.py`, `services/shared/truth_wiring.py`, `Scripts/payment_idempotency.py` (`PaymentGuard`, `record_script_decision`, `wire_idempotency_key`), pattern per `Scripts/execute_godmode_autonomous_orchestrator.py` (W7-GODMODE).

## Shared wiring pattern applied

- `PaymentGuard().claim(payment_id, instruction, channel=...)` **before** any
  delegated dispatch; `finish(acknowledged | rejected | indeterminate)` after.
- `payment_id` / instruction are **stable run identities** — volatile per-run
  values (correlation id in the POST body, fresh `uetr`/`koreId`/
  `transactionId` UUIDs minted inside the gfo777 legs) are deliberately
  excluded from the instruction hash, so re-runs dedupe instead of
  double-dispatching.
- `duplicate` claim → leg skipped, labelled `canonicalEvidenceClass: None` +
  `truthNote`, never re-dispatched. `indeterminate` claim → leg fails closed.
  `PaymentConflict` (same identity, mutated instruction) → `GUARD_CONFLICT`,
  fail closed.
- Non-zero subprocess exit / in-process exception → guard `indeterminate`
  (the delegated leg may have dispatched then failed — outcome ambiguous,
  never auto-resubmit). HTTP 4xx → `rejected` (definitive refusal, retry-safe);
  5xx/transport error → `indeterminate`.
- `record_script_decision` on real outcomes only (`accept_for_purpose` cites a
  real evidence ref — evidence file path / `uetr:koreId` / `script_result.json`;
  `fail_closed` needs none). No `BeneficiaryCredit`/`EndToEndCompletion` minted
  anywhere; every leg/report carries `canonicalEvidenceClass: None` +
  `truthNote` stating dispatch-level-only semantics.
- All gates preserved untouched: confirmation phrases, PNR preflight
  (`--execute` + exact phrase + Armed state), dry-run default (dry-run never
  claims — `_post` returns `ATTESTED_DRY_RUN` before the guard is touched).

## Script 1 — `execute_customer_visible_full_stack_go_live_v1.py`

**Structure:** 8-phase go-live runbook. Phases 1–3, 7, 8 are read-only checks
(health GETs, artifact existence, registry parse, ULL attestation status,
post-go-live GETs). Phases 4 (`/api/ledger/post`, `/api/posting/apply`), 5
(visibility promote / client-apps update), 6 (CRM NCD + M365 sync POSTs) are
the mutation legs, gated by `--execute` + phrase + PNR.

**Changes:**

- Added `payment_idempotency` import (PaymentGuard, record_script_decision)
  with Scripts-dir sys.path fallback; lazy `_get_payment_guard()` singleton.
- `_post()` gained an optional `leg` parameter carrying a stable
  `payment_id` (`{RUNBOOK_ID}:phase{n}:{leg-name}:{url}`) and instruction
  (`runbook/phase/leg/method/url` — correlation id excluded). In execute mode
  every mutation POST is now claimed/finished; `duplicate` →
  `ALREADY_ACKNOWLEDGED` (ok, not re-dispatched), `indeterminate` →
  `INDETERMINATE` (ok=False, blocks `allPhasesGreen`), claim exception →
  `GUARD_CONFLICT` (ok=False). Dry-run path unchanged — returns before any
  claim.
- `phase4`/`phase5`/`phase6` rewritten from dict-comprehensions to loops that
  pass `_mutation_leg(...)` per endpoint.
- `phase7` honesty fix: was `"ok": True` unconditionally — now
  `ok = ull["ok"]` so an unreachable/unverified ULL attestation blocks the
  success claim; added `truthNote` (seal is declarative, attestation is
  reachability-level only).
- `main()` report: added stable `runId` (sha256 of runbook+correlation),
  `dedupedLegs` / `indeterminateLegs` / `guardConflicts` counts scraped from
  per-endpoint statuses, and a `truthModel` block (`canonicalEvidenceClass:
  None` + aggregation truthNote).
- **Receipt fix:** `evidencePath` is now set *before* `reportSha256` is
  computed and before the file is written — previously the hash covered a
  report that differed from both the file on disk and the printed stdout
  (evidencePath was appended after hashing/writing). File and stdout are now
  identical and the hash covers the full report.
- `record_script_decision` on execute runs only: `accept_for_purpose` with
  `evidence_ref=evidence:{out}` when `allPhasesGreen`, else `fail_closed`.

**Gates preserved:** confirmation phrase (exit 3), PNR Armed + kill-switch
check (exit 4), dry-run default — all untouched; truth recording wraps around
them.

## Script 2 — `execute_gfo36_confirmed_runbooks.py`

**Structure:** runbook batch of 4 legs (`RUNBOOKS`):

| key | runbookId | mode | delegated dispatch |
|---|---|---|---|
| `pappas_1b` | RB-CITI-PAPPAS-1B-USD-GFO36-T0 | `script` | subprocess `Scripts/citibank/execute_citibank_pacs008_1b_elaine_papa.py` |
| `mlg_wf_10m` | RB-CITI-MLG-WF-10M-USD-GFO36-T0 | `gfo777` | in-process `execute_wf_ach_gfo_777_full_regions_mlg_iolta_t0` + `rerun_18_payments_gfo_777_full_t0._run_777_for_payment` |
| `mlg_bofa_10m` | RB-CITI-MLG-BOFA-10M-USD-GFO36-T0 | `gfo777` | same gfo777 path, `build_payments()` slug `p10_10m_usd_medialaw_bofa_iolta` |
| `groth_600m` | RB-JPM-GROTH-600M-USD-GFO36-T0 | `script` | subprocess `execute_jpm_groth_iolta_600m_usd_final_pack_t0.py` (repo root) |

Per leg: confirmation-phrase check → MCP `runbooks_execute` receipt (optional,
non-fatal) → `confirmation_ack.json` → dispatch. Aggregate: `execution_seal.json`
+ exit 0/1.

**Changes:**

- Added `payment_idempotency` import + `_get_payment_guard()`,
  `_leg_payment_id()` (`GFO36-CONFIRMED-RUNBOOKS-BATCH:{key}:{runbookId}`),
  `_leg_params()`, `_leg_instruction()`, `_finish_guard()`,
  `_record_leg_decision()`.
- **Stable instruction identity:** for `gfo777` legs the instruction is built
  from prep `parameters.json` (amount, currency, referenceLine, beneficiary
  name/account/routing/swift) + slug — the fresh `uuid4()` uetr/koreId/
  transactionId minted per run by `_build_mlg_wf_txn`/`build_payments` are
  excluded, so a rerun dedupes instead of dispatching a second $10M payment.
  For `script` legs the instruction is `{batch,key,mode,runbookId,script}`.
- **Params preflight before claim:** gfo777 legs whose
  `deployments/sovereign_evidence/payment_prep_GFO36_20260521/{key}/parameters.json`
  is missing/unreadable now fail as `FAILED` *before* consuming an idempotency
  claim — nothing was dispatched, so a fixed rerun may proceed. (Note: that
  prep directory does not exist in this working tree; the legs would have
  failed at `_load_params` anyway — now they fail earlier and cleaner.)
- **Claim outcomes per leg:** `duplicate` → `ALREADY_DISPATCHED` (not a
  failure, not re-dispatched, `truthNote` says verify the original attempt);
  `indeterminate` → `INDETERMINATE` + failure; claim exception →
  `GUARD_CONFLICT` + failure + `fail_closed` decision.
- **Dispatch outcomes:** gfo777 leg returning a summary → guard
  `acknowledged` + `accept_for_purpose` decision with
  `evidence_ref=gfo36:{key}:uetr:{uetr}:koreid:{koreId}`; status stays
  `COMPLETE` only when `finalStatus == "COMPLETED"`, else `SUBMITTED` (still
  counted as failure — honest, unchanged semantics). Script leg exit 0 →
  `acknowledged` + decision with `evidence_ref=script-exit:0:{out_dir}/script_result.json`;
  non-zero exit → guard **`indeterminate`** (ambiguous — may have dispatched
  then failed) + `fail_closed` decision + failure. In-process exception →
  `indeterminate` + `fail_closed` decision.
- Every result entry now carries `canonicalEvidenceClass: None` +
  `truthNote` (dispatch-level-only semantics).
- **Seal aggregation:** added `batchId`, `legCount`, `completedCount`,
  `dedupedCount`, `allLegsComplete` (true only when every spec produced a
  `COMPLETE`), and a `truthModel` block. `failureCount`/`successCount`/
  exit-code semantics preserved (`0` iff `failures == 0`).

**Gates preserved:** per-runbook confirmation phrases (`GFO36_CONFIRMATION_PHRASES`
or all-required default), `GFO36_ONLY_KEYS` filtering, MCP receipt +
`confirmation_ack.json` writes — all untouched.

## Unwired callees found (delegation-chain audit — for parent/W9)

All four money-moving delegated targets are **unwired** (no
`payment_idempotency`/`PaymentGuard`/`record_script_decision` references):

1. `Scripts/citibank/execute_citibank_pacs008_1b_elaine_papa.py` (510 lines) — pacs.008 $1B leg; connector-delegating per W7 gap #9.
2. `execute_jpm_groth_iolta_600m_usd_final_pack_t0.py` (repo root, 2214 lines) — $600M JPM leg.
3. `execute_wf_ach_gfo_777_full_regions_mlg_iolta_t0.py` (repo root, 1136 lines) — gfo777 module/config.
4. `rerun_18_payments_gfo_777_full_t0.py` (repo root, 1304 lines) — actual `_run_777_for_payment`/`KoreNetClient`/`build_payments` dispatch path for both gfo777 legs.

The batch-boundary `PaymentGuard` claims added here are the outer fence: a
rerun of `execute_gfo36_confirmed_runbooks.py` cannot re-dispatch an
acknowledged leg. However, the *inner* dispatch paths remain unguarded — a
direct invocation of any callee bypasses this fence entirely. Recommend a W9
targeted patch on `rerun_18_payments_gfo_777_full_t0.py` (single funnel for
both gfo777 legs) and the two script legs.

Non-dispatch helpers (verified, no wiring needed):
`Scripts/resolve_korenet_sovereign_api_base.py`, `generate_superadmin_jwt_token.py`,
`Scripts/korenet_lick_client.py` (auth bootstrap only).

## Verification

- `python -m py_compile Scripts/execute_customer_visible_full_stack_go_live_v1.py Scripts/execute_gfo36_confirmed_runbooks.py` — **clean**.
- No commits made; `Scripts/` is gitignored (working-tree only).
- No `BeneficiaryCredit`/`EndToEndCompletion` minted; all evidence refs point
  at real artifacts (evidence JSON, `uetr`/`koreId` from the delegated run,
  `script_result.json`).
- PNR preflight, confirmation phrases, kill-switch, dry-run paths untouched.
- `orchestrate_sovereign_full_stack_v1.py` (W7 gap #7 sibling, 771 lines) was
  **not** in this task's scope — flagging for the parent in case another wave
  owns it.
