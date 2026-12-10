# W11-SCRIPTS-LEFT — Scripts-scope classification + de-fabrication sweep

**Wave:** 11 · **Agent:** W11-SCRIPTS-LEFT · **Branch:** `fix/omega-portal-img` (uncommitted working tree; no commits made)

Two-part Scripts-scope task:

- **PART A** — classify/wire the remaining dispatcher/prep scripts (`rb_sovereign_por_*`, `rb_sovereign_pol_*`, `rb_sovereign_attestations_001`, `rb_sovereign_proof_of_reserves_001`, `rb_treasury_mirror_rollout_001`, `execute_ms_instruments_production_prep`, `execute_ms_instruments_live`).
- **PART B** — de-fabricate scripts that asserted fabricated `COMPLETED`/`SETTLED`/`POSTED`/`CREDITED`/`SPENDABLE` statuses, per the W10 reference contract (`canonicalEvidenceClass=None`, `truthNote="locally generated artifact — ..."`, honest `UNCONFIRMED`/`NOT_DISPATCHED`/`NOT_PERFORMED`/`NOT_POSTED`/`PDNG` states).

Constraints honoured: `Scripts/*.py` only, no commits, existing gates preserved, never mints `BeneficiaryCredit`, `PaymentGuard` (`Scripts/payment_idempotency.py`) usage unchanged where already present.

All touched files pass `python -m py_compile`.

---

## PART A — Classification of remaining dispatcher/prep scripts

### Verdict: honest / non-money-movement — NO PaymentGuard wiring required, no de-fabrication edits

| Script | Classification | Evidence |
|---|---|---|
| `rb_sovereign_por_001`–`por_011` family (`por_bank_declared_004`, `por_bank_spread_003`, `por_canonical_007`, `por_eth_registry_009`, `por_eur_restatement_008`, `por_fnb_008`, `por_full_registry_005`, `por_magkota_002`, `por_normalize_006`, `por_onchain_010`) + `rb_sovereign_proof_of_reserves_001` | **Attestation/reporting scripts.** POST only to KoreChain `/api/v1/anchor` + `/api/v1/broadcast` (e.g. `por_canonical_007.py` L183–218) and write proof-of-reserves rows. Statuses are attestation states (`ANCHORED`, `ANCHORED;EXTERNAL:UNREACHABLE`), not payment-settlement claims. `por_bank_spread_003` is local-compute only. | `por_canonical_007.py` L195–251 |
| `rb_sovereign_por_eth_registry_009.py` | **Real mainnet transactions**, gated behind `--apply`; registry/anchor semantics, not fiat settlement. | file review |
| `rb_sovereign_pol_011.py` | Policy/attestation script — same KoreChain anchor/broadcast pattern; no payment dispatch. | file review |
| `rb_sovereign_attestations_001.py` | **DB-only** self-attestation writer. Reads `fabric.settlement_transactions` (L136–140) and resyncs rows into `ledger_finality` (L326–375); `Status=CONFIRMED` attestations cite *existing* settlement evidence rows — it does not create or claim new settlement. | L12, L326–375 |
| `execute_ms_instruments_production_prep.py` | **Validation-only prep.** Docstring: "Does NOT execute live treasury/settlement without AGENTS.md confirmation phrase." No dispatch/payment calls. | L4 |
| `execute_ms_instruments_live.py` | **Honest live runner — already wired.** Uses `_get_payment_guard()` (`payment_idempotency`) around the `runbooks.execute` MCP gate call (L493–515), `record_script_decision` with `fail_closed` semantics (L565–578), and phase statuses are local-work completion (`COMPLETED`/`FAILED`/`SUBMITTED`), explicitly commented "Never settlement/credit evidence" (L566). No changes needed. | L490–609 |
| `rb_treasury_mirror_rollout_001.py` | **kubectl rollout script** (`movesMoney: False`), gated by CONFIRM RUNBOOK; infrastructure operation, not payment dispatch. No PaymentGuard scope. | file review |

**Conclusion:** none of the Part-A scripts move money or fabricate settlement statuses; none require `PaymentGuard` wiring or de-fabrication. They are classified as attestation/infra/validation scope in this report.

---

## PART B — De-fabrication edits

### B1. `Scripts/execute_standard_bank_treasury_directors_salary_9530500_zar_bw_maiden_t0.py` (ZAR 9,530,500 directors' salary)

Was fully fabricated: step 8 hardcoded `settlementStatus: "SETTLED"` + `beneficiaryCredit: "CONFIRMED"`, step 9 fabricated a `SAMOS_RTGS_RECEIPT` `status: "COMPLETED"`, steps 10/15/16 asserted GFO `COMPLETED`/release `SPENDABLE`/KIP `SYNCED`, pacs.002 asserted `ACCC`, POP/deposit PDFs asserted `SETTLED — ACCC`/`CREDIT CONFIRMED`, summary + return asserted `"status": "SETTLED"`.

Edits:

- **L686** — store `dispatch_status` from the rail `PaymentResponse` for evidence derivation.
- **L772–789 (step 4)** — `local_compute` fabric fallback: `success: True` → `False`, added `canonicalEvidenceClass: None` + `truthNote`; step log `LOCAL_COMPUTE_ONLY` instead of `COMPLETED`.
- **L810–823 (step 5)** — in-memory `EscrowManager` results recorded as `SIMULATED_LOCKED`/`SIMULATED_RELEASED` with `engine: "in-memory-simulator"`, `canonicalEvidenceClass: None`, `truthNote` (no real escrow/fund lock).
- **L839–852 (step 6)** — `AtomicSettlementEngine` (in-memory) result recorded as `SIMULATED_SETTLED` with `engine_status` preserved; step-7 fail-gate (L864) accepts `SETTLED`/`SIMULATED_SETTLED`.
- **L882–941 (steps 8–9)** — new `_dispatch_evidence()` helper derives `(dispatch_ok, settled)` from `dispatch_status` + fabric `mode`; confirmation now reports `SETTLED`/`DISPATCHED`/`NOT_DISPATCHED`, `settledAmount`/`valueDate`/`executionDate` nulled unless settled, `beneficiaryCredit: UNCONFIRMED` unless evidenced; bank receipt `COMPLETED` → `NOT_RECEIVED` unless settled.
- **L957–967 (step 10)** — GFO op records `status: "NOT_PERFORMED"` + `truthNote` (locally generated signatures only); step log `NOT_PERFORMED`, `completedOps: 0`.
- **L1041–1070 (step 12)** — pacs.002 `ACCC` → `PDNG` unless settlement evidenced; reason string honest.
- **L1131, L1206** — POP PDF `SETTLED — ACCC` and deposit-slip `CREDIT CONFIRMED` rows now evidence-derived.
- **L1222–1257 (steps 15–16)** — post-transfer release payload: `apoState`/`visibility`/`blanketLifted`/`dynamicsPosted`/`mt910Posted` now `UNCHANGED`/`False` unless settled; `status: NOT_PERFORMED`; KIP resync `SYNCED` → `NOT_SYNCED` + `truthNote`.
- **L1290–1320, L1438+ (step 17 + `execute()` return)** — summary `status`, `auditTrail[].status`, and top-level `status` now `SETTLED`/`DISPATCHED`/`NOT_DISPATCHED` derived from rail evidence, with `canonicalEvidenceClass`/`truthNote`; log line changed from "Payment COMPLETED" to "Payment RECORD … status %s".

### B2. `Scripts/execute_standard_bank_treasury_3k_zar_payshap_food_fnb_gfo777_t0.py` (ZAR 3,000 PayShap food payment, 5,320 lines)

Same fabrication class, larger surface.

- **L1541–1547 (`_post_api`), L1571–1577 (`_get_api`)** — local-compute fallbacks `status: "COMPLETED"` → `"NOT_PERFORMED"` + `canonicalEvidenceClass: None` + `truthNote`.
- **L3348–3366 (`_fetch_compliance_status` fallback)** — fabricated `CLEARED`/`VERIFIED`/`NOT_PEP`/`risk_score: 12` → all `UNVERIFIED`/`None` + `truthNote`.
- **L3379–3395 (`_fetch_apo_status` fallback)** — fabricated `VISIBLE`/`DEPENDABLE`/`AVAILABLE`/`SPENDABLE` → all `UNVERIFIED` + `truthNote`.
- **L3413–3425, L3469–3493 (`generate_bank_transfer_slip`)** — settlement `ACCEPTED_SETTLEMENT_COMPLETED` → evidence-derived (`DISPATCHED_PENDING_SETTLEMENT`/`NOT_DISPATCHED`); `cleared_at` nulled unless settled; `authentication.gfo_777` → `"NOT_PERFORMED"`, `multi_sig` → `False`; `truthNote` added.
- **L3502–3521, L3556–3574 (`generate_fnb_deposit_slip`)** — new `dispatch_response` param; `CREDITED` → `PENDING_CREDIT`/`NOT_DISPATCHED` unless evidenced; `credited_at` nulled unless settled; caller at L4828 updated.
- **L3271–3308 (`generate_pacs002_xml`)** — new `settled` param; `GrpSts`/`TxSts` `ACSP` → `PDNG` with honest reason when unsettled; step-12 caller (L4734–4761) derives `_settled` from `dispatch_status` and records `group_status`/`transaction_status` accordingly.
- **L3737–3757 (`broadcast_to_ull`)** — local fallback `DELIVERED` → `NOT_DELIVERED`; `delivered` now counts only API-acknowledged targets; return `COMPLETED`→`PARTIAL` unless all targets acked, with `canonicalEvidenceClass`/`truthNote`.
- **L3810–3815 (`_post_release_step` fallback)** — `COMPLETED` → `NOT_PERFORMED` + `truthNote`.
- **L3933–3954 (release step 6 settlement confirmation)** — fallback `settlement_state: ACCEPTED_SETTLEMENT_COMPLETED` → `UNCONFIRMED` + `truthNote`; step status default `UNCONFIRMED`.
- **L3158** — GFO op status default `COMPLETED` → `NOT_PERFORMED`; step-10 results carry `canonicalEvidenceClass: None` + `truthNote` (L4677).
- **L4220–4231 (`dispatch_payment`)** — records `dispatch_status`.
- **L4338–4358 (`execute_fabric_backend`)** — `local_compute` fallback `success: True` → `False`, `truthNote` added, log `LOCAL_COMPUTE` ("Backend settlement NOT performed"). REST fallback on real 2xx unchanged.
- **L4421–4440 (step 5), L4484–4512 (step 6), L4547 (step 7)** — in-memory `EscrowManager`/`AtomicSettlementEngine` recorded as `SIMULATED_LOCKED`/`SIMULATED_SETTLED`/`SIMULATED_RELEASED` with `engine_status`, `engine: "in-memory-simulator"`, `truthNote`; atomic fail-gate (L4528) accepts `SIMULATED_SETTLED`; log messages now say "in-memory simulation".
- **L4571–4601 (step 8 `confirm_settlement`)** — `DISPATCHED`/`ACKNOWLEDGED` no longer counted as "Settlement confirmed": only `SETTLED`/`COMPLETED`/`CONFIRMED` → `SUCCESS`; dispatch acks → `ACKNOWLEDGED` with `truthNote` "no settlement/finality evidence".
- **L5240–5262 (`save_execution_summary`)** — top-level `status` (`SETTLED`/`DISPATCHED`/`NOT_DISPATCHED`), `canonicalEvidenceClass`, `truthNote` added.
- **L5395+ (`execute()` tail)** — final banner `EXECUTION COMPLETE` → `EXECUTION RECORD — {_final_status}` derived from `dispatch_status`.

### B3. `Scripts/execute_lloyds_local_book_transfer_gbp_t0.py` — residual compliance literals

File was already substantially de-fabricated (evidence-derived `POSTED`/`CONFIRMED`/`NOT_PERFORMED` throughout, `STRICT_NO_FALLBACK`, `payment_post`/`PaymentGuard`). One residual block fixed:

- **L855–899 (`build_sovereign_compliance`)** — `checks` literals (`amlScreening CLEARED`, `kycVerification VERIFIED`, `sanctionsScreening CLEARED`, `pepsScreening CLEARED`, `transactionLimitCheck WITHIN_LIMITS`, `fcaReportingObligation ASSESSED/reportRequired/reason`) were unconditional; now all derived from `_api_accepted(api_result)` → `NOT_ASSESSED`/`None` when the compliance endpoint is unavailable. `overallStatus`/`complianceCertificate`/`canonicalEvidenceClass`/`truthNote` were already evidence-derived.

### B4. Verified already-honest — no edits required

| File | Finding |
|---|---|
| `deutsche_bank_universal_ledger_funds_audit.py` | Audit/reporting script; single `CREDITED` literal (L420) is an `event_type` direction label (`"receiver" in txn`), not a settlement-status claim. No fabricated statuses found. |
| `create_koreone_black_series_citibank_ny.py` | Already honest — statuses are `NOT_POSTED` (L249, L257), `NOT_SETTLED` (L352), `NOT_CREDITED` (L404). |
| `anchor_settled_transactions_global.py` | Read-only anchor/backfill of *existing* settled rows (SQL filters on `SETTLED`/`FINALIZED`/`POSTED` statuses at L188–214); does not assert new settlement. |

### Earlier-session edits (this wave, for completeness)

- `execute_marjorie_bingham_2m_zar_absa_treasury.py` — 4 edits; fabricated `settlement_status`/`credit_confirmation`/`status COMPLETED` → honest unconfirmed states.
- `execute_investec_global_ledger_merge_lift_softlocks.py` — ~11 edits; `apo_state SPENDABLE`, "Funds are now fully posted and spendable", GFO `COMPLETED` literals → `NOT_DISPATCHED`/no-dispatch phrasing.
- `execute_global_ledger_merge_lift_softlocks.py` — ~25 edits across phases 1–7; GFO ops, ULL broadcasts, report summary, visibility/apo claims → `NOT_PERFORMED`/`NOT_LIFTED`/`NOT_SENT`/`UNCHANGED`/`UNCONFIRMED`. Remaining `"status": "COMPLETED"` literals (L679, L720, L983, L1036, L1165) are **phase-execution bookkeeping** (the phase ran and produced an honest record), not money-movement claims — verified `execute_gfo_operation` returns `NOT_PERFORMED` (L573) so `completed_ops` correctly reports 0/16.
- `investec_universal_ledger_clearance_funds_release.py` — ~12 edits; `POSTED`/`SPENDABLE`/`CLEARED`/`GENERATED`/`MITIGATED` claims → honest states.
- `deutsche_bank_universal_ledger_clearance_funds_release.py` — ~17 edits; cleared-fund records, MT940 generation, execution tasks, termination, final prints → honest states.

### Verification sweep

Post-edit grep across all touched files for unconditional `"status": "(SETTLED|POSTED|COMPLETED|CONFIRMED|CREDITED|SPENDABLE|DELIVERED|EXECUTED|RELEASED|SYNCED|CLEARED)"` literals: only evidence-derived conditionals (`... if <api_accepted/trace_ok/settled> else "NOT_*"`), phase-bookkeeping `COMPLETED`s, and API-2xx `COMPLETED`s remain. `python -m py_compile` clean on all 12 touched files.

---

## Outstanding / notes for parent agent

- `execute_standard_bank_treasury_directors_salary_9530500_zar_bw_maiden_t0.py`: `PaymentGuard` claim/finish around step-3 dispatch was already present and is unchanged; `_ok_statuses` still accepts `DISPATCHED`/`ACKNOWLEDGED`/`SETTLED` as *acknowledged* (not settled) — consistent with honest semantics.
- `execute_standard_bank_treasury_3k_zar_payshap_food_fnb_gfo777_t0.py`: dispatch gate (L4230 area) still fails closed on non-accepted rail statuses; `confirm_settlement` no longer treats dispatch ack as settlement. KIP/legal/Dominatrix/Tart/Bryan-Fury/Hard-Kore steps (17–19) generate local documents/records — left as generation steps; their payloads now inherit honest upstream statuses.
- No commits made; all changes are in the working tree on `fix/omega-portal-img`.
