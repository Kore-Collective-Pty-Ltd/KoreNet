# W7-FAB-OFFENDERS — Fabrication-Offender Audit & Remediation Report

**Scope:** the three scripts flagged in `W6-PY-EXEC.md` §"Honest remaining
list" as known fabrication offenders from `IDEMP-FENCING.md`:

- `Scripts/finalize_csrb_disbursements_20261020.py` (audit H1)
- `Scripts/rb_csrb_paired_wallet_funding_001.py` (audit H2)
- `Scripts/promote_emergency_payroll_customer_layer_omega777.py` (audit H4)

**Branch:** `fix/omega-portal-img`. No commits made. `Scripts/` edits are
working-tree only per repo convention.

---

## Prior state (what waves 3/6 already fixed)

All three files were last touched by `a6578f7d37` (2026-11-24,
`fix(payment-truth): truthful blocked/simulated behaviour on stub payment
surfaces`), which carried the W3-BYPASS-FIX remediation. Verified against
`docs/omega-master-directive/fleet/W3-BYPASS-FIX.md` and `BYPASS-AUDIT.md`:

| Script | Already fixed by W3 (verified in current source) |
|---|---|
| `finalize_csrb_disbursements_20261020.py` | No `SETTLED`/`is_spendable=1` write remains. Vault-held credits write `VAULT_DELIVERED`/`INTERNAL_VAULT_DELIVERY`/`is_spendable=0`/`settled_at=NULL` via `_vault_delivered()`; each row records `accept_for_purpose` (internal classification) + `fail_closed` (refused beneficiary-credit promotion); `SUPERSEDED`/`VOID-UNFUNDED-VAULT` demotions unchanged; predicate-guarded idempotent UPDATEs; `require_autonomy` latch; report carries `blockedSettlementPromotions` + `beneficiaryCreditPromotion=BLOCKED_NO_AUTHENTICATED_EVIDENCE`. |
| `rb_csrb_paired_wallet_funding_001.py` | Rail/crypto `SETTLED`-class statuses (`RAIL_SETTLED_STATUSES`) can no longer write spendable state — `fail_closed` decision + advance only to non-spendable `IN_TRANSIT_TO_PAIRED_WALLET`; post-authentication `beneficiary_account_number` mutation rejected without an authorised `DestinationAmendment`; `instruct` lane writes honest `INSTRUCTION_RECORDED`/`PENDING_EVIDENCE`/`bankInstructionSent:false`; deterministic uuid5 UETR per correlation; executionIntentObject fail-closed binding. |
| `promote_emergency_payroll_customer_layer_omega777.py` | `ASSUMED_FULL_BANK_CREDIT`/`korenet_settlement_equals_beneficiary_credit` fallback removed — missing credit evidence yields `NOT_EVIDENCED`, `available_m1=0`, `PENDING_EVIDENCE` visibility, `customerLayer=BLOCKED`, and no `/api/v1/client-apps/update` post; per-employee `InternalOutcomeDecision` recorded; exits 1 when `payment_truth` unavailable (non-dry-run). |

**Gap W3 explicitly deferred** (W3-BYPASS-FIX.md "Notes / follow-ups"):
`OutcomeDecisionLog` in the scripts was **in-process only** — "If cross-run
durability is required, persist the decision dicts to a JSONL/DB sink".
**Gap W6 flagged**: these three were "not re-audited this wave" for the
`payment_idempotency` durable fencing applied to the other executors.

## What this wave fixed

### 1. `Scripts/finalize_csrb_disbursements_20261020.py`

- **Prior state:** all terminal claims already truthful (see table); the two
  decisions per row went to an in-memory `OutcomeDecisionLog` only.
- **Fixed:** `record_decision()` now routes through
  `payment_idempotency.record_script_decision` — the same KoreID-chained
  `InternalOutcomeDecision` (via `payment_truth.OutcomeDecisionLog`) **plus**
  a durable JSONL append (`KORENET_SCRIPT_DECISION_LOG_PATH`, default
  `data/script-payment-decisions.jsonl`). Unavailability degrades to an
  explicit `durable: False` marker in `report["decisions"]` — never a silent
  drop. `_DECISIONS`/`OutcomeDecisionLog` direct use removed.
- **Idempotency:** none added — the script performs no payment dispatch and
  has no payment identity; its UPDATEs are already predicate-guarded on
  `status='PENDING'` (re-run affects 0 rows).

### 2. `Scripts/rb_csrb_paired_wallet_funding_001.py`

- **Prior state:** truth-claim remediation complete (see table); decisions
  in-memory only; rail/crypto dispatches (`/api/v1/samos/submit`,
  `/api/Transfer/liquidity-bridge-crypto-transfer`) used raw `_post()` with
  only the deterministic UETR + `IN_TRANSIT…` skip as replay protection — a
  crash between dispatch and the row UPDATE could double-dispatch on re-run.
- **Fixed:**
  - `_record_decision()` now uses durable `record_script_decision`
    (JSONL); all call sites (`_block_spendable_promotion`, IN_TRANSIT branch,
    beneficiary-destination accept/reject) inherit durability. Degraded
    fallback marker preserved.
  - New `_guarded_dispatch()` wraps every money-moving POST in a durable
    `PaymentGuard` claim **before** dispatch and `finish()` after, keyed on
    `payment_id = "{RUNBOOK_ID}:{corr}:{RAIL}"` with the full dispatch body
    (incl. uuid5 UETR) as the instruction hash:
    - `duplicate` (prior acknowledged) → row skipped, outcome
      `idempotencyGuardRefused`, **no re-dispatch**;
    - `indeterminate` (prior claimed/timeout/5xx/HTTP 0) → same refusal —
      reconcile, never auto-resubmit;
    - `PaymentConflict` (mutated instruction under same payment_id) →
      refused, fail-closed;
    - outcome mapping `_dispatch_outcome()`: business `REJECTED/FAILED/ERROR`
      or `success:false` or HTTP 4xx → `rejected` (safe retry); HTTP 2xx +
      lane ack predicate → `acknowledged`; everything else → `indeterminate`.
    - Crypto lane ack predicate requires a tx artefact
      (`blockchainTxId`/`txHash`/`transactionHash`/`hash`/`transferId`/`id`)
      — a 2xx without one is `indeterminate`, not acknowledged.
  - ZAR `REJECTED` → `fallback_to_instruct` behaviour preserved (guard records
    `rejected`, instruction lane proceeds in the same run).
  - `instruct` lane unchanged: it is a DB `canonical_payment` INSERT
    (`INSTRUCTION_RECORDED`, `bankInstructionSent:false`), not a rail
    dispatch; dedupe is the existing `SELECT … WHERE uetr=? OR kore_id=?`
    on the deterministic uuid5 UETR / `CSRB-{alloc}` kore_id.

### 3. `Scripts/promote_emergency_payroll_customer_layer_omega777.py`

- **Prior state:** truth-claim remediation complete (see table); decisions
  in-memory only; `/api/v1/client-apps/update` BALANCE_UPDATE posts carried
  `transactionKoreId` but had no durable dedupe — a rerun re-posted every
  evidenced employee balance update.
- **Fixed:**
  - Outcome decisions in `main()` now recorded via durable
    `record_script_decision`; availability gate tightened to
    `_pt is None or record_script_decision is None` → exit 1 on non-dry-run
    (cannot govern promotions ungoverned). Degraded `durable: False` marker
    preserved in `outcomeDecisions[]`.
  - `post_customer_layer()` claims each evidenced employee's balance update
    under `PaymentGuard` before POSTing:
    `payment_id = "{RUNBOOK_ID}:client-layer:{emp_id}:{koreId|reference}"`,
    instruction = full update body.
    - `duplicate` → counted, `customerLayerDuplicate: true`, **not re-posted**;
    - `indeterminate` → counted, `customerLayerIndeterminate: true`, **not
      re-posted** (reconcile, never auto-resubmit);
    - claim exception (`PaymentConflict` etc.) → `guardRefused`, fail-closed;
    - `finish()` outcome: any 2xx → `acknowledged`; all-4xx → `rejected`
      (safe retry); else `indeterminate`.
  - Result gains `duplicates`, `indeterminate`, `guardRefused` counters.
  - If `payment_idempotency` is unimportable, non-dry-run posting is refused
    wholesale (`guardRefused = len(targets)`) — fail closed.
  - `promote_visibility()` GLOBAL lift POSTs intentionally unguarded: they
    carry no per-payment identity (scope=GLOBAL, blank koreId/uetr) — noted,
    not a payment dispatch.

## Verification — `py_compile` receipts

```
$ python -m py_compile \
    Scripts/finalize_csrb_disbursements_20261020.py \
    Scripts/rb_csrb_paired_wallet_funding_001.py \
    Scripts/promote_emergency_payroll_customer_layer_omega777.py
(exit 0 — COMPILE_OK)
```

Import-resolution check:

```
$ python -c "import sys; sys.path.insert(0,'Scripts'); \
    import payment_idempotency as pi; \
    print(pi.PaymentGuard is not None, pi.record_script_decision is not None, pi._pt is not None)"
True True True
```

## Constraints honoured

- `Scripts/*.py` + this report only; **no commits** (Scripts/ is gitignored
  working-tree anyway).
- No gate, approval phrase, env requirement, or `require_autonomy`/PNR latch
  weakened — all pre-existing fail-closed checks untouched.
- No `BeneficiaryCredit`/`EndToEndCompletion` minted anywhere; rail "settled"
  statuses still cap at non-spendable `IN_TRANSIT_TO_PAIRED_WALLET` /
  `PENDING_EVIDENCE`; beneficiary credit still requires authenticated evidence
  that does not exist → stays `UNVERIFIED`/`NOT_EVIDENCED`/`fail_closed`.
- Idempotency guards are additive: deterministic payment_ids derived from
  existing identities (correlation_id+rail UETR, settlement koreId); no new
  required parameters.

## Notes for the parent agent

- `data/script-payment-decisions.jsonl` and `data/payment-idempotency.jsonl`
  are new runtime artifacts (defaults under `<repo>/data/`); overridable via
  `KORENET_SCRIPT_DECISION_LOG_PATH` / `KORENET_PAYMENT_IDEMPOTENCY_PATH`.
  `KORENET_PAYMENT_IDEMPOTENCY=off` degrades to in-memory (documented,
  warned) — same posture as wave-6 executors.
- A guard `indeterminate`/`duplicate` refusal leaves the DB row at its prior
  classification (`IN_VAULT_ONLY`/`IN_TRANSIT_TO_PAIRED_WALLET`) — intentional:
  the row is the reconcile marker for the ambiguous prior attempt.
- `finalize_csrb` needed no `PaymentGuard`: it moves no money (state
  classification only) and its writes are already predicate-idempotent.
