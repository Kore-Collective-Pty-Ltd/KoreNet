# W3 — Dashboard / Evidence Truth Remediation

Date: 2026-11-22 (session)
Scope: surfaces flagged in `DASH-TRUTH.md` that asserted payment truth they could
not know. Canonical model: `services/shared/payment_truth.py` `EvidenceClass`
(TRANSPORT_ACK → RAIL_SETTLEMENT → DESTINATION_POSTING → BENEFICIARY_CREDIT →
END_TO_END). Rule applied everywhere: **no beneficiary credit / SETTLED /
completed claim without beneficiary-credit evidence; missing evidence renders
truthful PENDING_EVIDENCE / AWAITING_BENEFICIARY_CREDIT / NOT_VERIFIED /
UNVERIFIED states.**

All five edited files pass `python -m py_compile`.

---

## 1. `services/command-dashboard/app.py`

### `/transactions` page (was lines 1060–1099)
- **Before:** hardcoded stats row (`$2.4M` volume, `12ms` latency, `99.97%`
  success, `8 rails`) and a canned "Live Feed" table of 5 transactions marked
  `Settled`/`Confirmed`/`Processing` with invented TXN ids, banks and times.
- **After:** stats cards render `—` with "No telemetry source wired / Unverified"
  subs; the feed card is replaced by an explicit **UNVERIFIED — NO LIVE FEED**
  panel naming the missing dependency (settlement ledger + beneficiary-credit
  evidence source) and noting prior rows were static placeholders. Page badge
  `LIVE` → `UNVERIFIED`.
- JS handlers `initiateTx()` / `traceTx()` previously rendered fabricated
  success fields (`transactionId`, `uetr`, `lick_signature`, hop trail). They
  now render the real API contract: the `/api/v1/ops/*` endpoints already return
  `501 NOT_IMPLEMENTED` via `unimplemented_write`; the UI shows
  **"Operation Blocked — Not Executed" / "Trace Unavailable"** with the
  `capability`, `status`, `message`, and `requiredBackend` fields instead of
  inventing a settlement.

### `/settlements` page (same file, same failure mode — fixed proactively)
- **Before:** fabricated stats (`$1.8B settled`, `0 failed`, `T+0`), a canned
  6-row "Settlement Pipeline" table of `Settled`/`Confirmed` batches, an
  "Escrow Contracts 847 Active" table, and JS rendering "Settlement Complete".
- **After:** stats → `—`/unverified; pipeline card → UNVERIFIED panel naming
  the missing settlement-ledger + beneficiary-credit evidence source; escrow
  card → UNVERIFIED (no registry feed); `forceSettle()` renders the blocked
  `NOT_IMPLEMENTED` payload as "Settlement Blocked — Not Executed".

## 2. `services/superadmin-dashboard/app.py`

### Dashboard "Live Activity Feed" (was lines 377–388)
- **Before:** badge `Real-time` + 8 canned `[NOW]` entries asserting a completed
  settlement batch (284 txns), a processed MT103 (EUR 250,000 → Deutsche Bank),
  tenant onboarding, compliance scans, LICK auth, vault state, and "30/30
  services OK".
- **After:** badge `UNVERIFIED` (red) + truthful panel: no live activity source
  is wired; state unverified, blocked on EventBus / settlement-ledger telemetry;
  prior entries were static placeholders and are removed. Explicit note that
  beneficiary-credit and settlement claims require verified evidence.

## 3. `services/customer-portal/settlement_reconciliation.py`

### `normalize_reconciliation()` (was lines 13–45)
- **Before:** `bank_credit = raw.get("beneficiary_bank_credit") or settled` —
  a missing bank-credit figure silently defaulted to the full settled amount,
  producing `FULL_BANK_CREDIT` with `available_m1 = settled` and
  `m1_reduced_by = 0` for payments with zero credit evidence.
- **After:** `has_bank_credit = raw.get("beneficiary_bank_credit") is not None`.
  When absent: `bank_credit = 0.00`, `available_m1 = 0`, `m1_reduced_by = 0`,
  default status **`AWAITING_BENEFICIARY_CREDIT`**. When present, the original
  PARTIAL/FULL logic is preserved unchanged. Two additive response fields:
  `beneficiary_credit_verified` (bool) and `evidence_status`
  (`BENEFICIARY_CREDIT_RECORDED` / `PENDING_EVIDENCE`). Existing keys and the
  `is_partial` contract are unchanged; callers that explicitly pass
  `status`/`beneficiary_bank_credit` see identical behaviour.

## 4. `services/ncd-portal/ncd_final_pack_pdf.py`

### Evidence gate added (~line 523)
New derivation reads optional `ctx["beneficiary_credit_evidence"]` — a mapping
with `evidence_ref`, `source`, `authenticated is True` (optionally
`amount`/`currency`/`gpi_status`), matching the `FactLedger` BENEFICIARY_CREDIT
requirements. Produces `_credit_verified` plus four truthful labels:
`_settlement_claim`, `_mt103_status`, `_gpi_status`, `_transmission_note`.
The current caller (`app.py` `_pack_ctx`) passes no such key, so **all packs
now render unverified states by default** — fail closed.

### Custodial Certificate (was ~657–680)
- **Before:** unconditional `"APO State: SPENDABLE"`, `"Settlement: SETTLED — T+0"`,
  and body text asserting SPENDABLE state.
- **After:** `SPENDABLE` / `SETTLED — T+0 (beneficiary credit verified)` only when
  `_credit_verified`; otherwise `REGISTERED — spendability unverified` and
  `PENDING_EVIDENCE — beneficiary credit not verified`, with body text stating
  spendability/credit are NOT VERIFIED.

### MT103 Proof of Payment (was line ~1143)
- **Before:** `"Status: SETTLED - PAYMENT EXECUTED"`.
- **After:** `SETTLED - PAYMENT EXECUTED - BENEFICIARY CREDIT CONFIRMED` only
  with verified evidence; otherwise `TRANSMITTED - AWAITING BENEFICIARY CREDIT
  EVIDENCE (NOT VERIFIED)`.

### Proof of Transmission / GPI (was lines ~1238–1250)
- **Before:** `"GPI Status: ACSC - CREDIT CONFIRMED"` and prose claiming positive
  acknowledgement "(SWIFT GPI status ACSC - credit confirmed)".
- **After:** `DELIVERED - ACK RECEIVED` retained (transport-level ack is honest),
  but GPI status is `ACSC - CREDIT CONFIRMED` only when verified, else
  `PENDING - NO BENEFICIARY-CREDIT CONFIRMATION ON FILE`; the prose now states
  acknowledgement is transport-level only and settlement is NOT verified.

## 5. `generate_comprehensive_settlement_evidence_packs.py`

This generator had no real data source — payments, timestamps, audit trails,
blockchain anchors and affidavits were all fabricated. Now every artefact
reports truthful unverified states:

- `load_payment_data()`: each payment gains `beneficiary_credit_evidence: None`
  and `evidence_status: "AWAITING_BENEFICIARY_CREDIT_EVIDENCE"`.
- `generate_settlement_audit_trail()`: step 1 `EXECUTED`→`RECORDED` ("internal
  initiation record only"); step 2 `COMPLETED`/"SWIFT confirmation"→`RAIL_ACK_ONLY`
  ("NOT beneficiary-credit evidence"); step 3 `CREDIT_APPLIED`/`DELIVERED`→
  `BENEFICIARY_CREDIT_UNVERIFIED`/`PENDING_EVIDENCE`. `blockchain_anchoring`
  random UUIDs/block number → all `NOT_ON_FILE`, `immutable_record: False`.
  `compliance_verification` all → `NOT_VERIFIED`/`NOT_ASSESSED`.
- `generate_tracking_evidence()`: "Account credited with …"/MT900 confirmation →
  `NOT VERIFIED … (status: AWAITING_BENEFICIARY_CREDIT_EVIDENCE)`, timestamp
  `NOT_ON_FILE`, method `NONE`; operator actions no longer claim credit
  application; HSBC core interaction `APPLIED`→`NOT_VERIFIED`.
- `generate_suspicious_activity_analysis()`: summary and all five analyses →
  `NOT_ASSESSED` / `NONE - no evidence source`; fabricated timeline numbers →
  `NOT_AVAILABLE`.
- `generate_regulatory_metadata()`: `audit_trail_completeness` → `PARTIAL`,
  `blockchain_verification` → `NOT_ANCHORED`.
- `create_evidence_letterhead()`: adds explicit
  `Settlement Status: AWAITING_BENEFICIARY_CREDIT_EVIDENCE` line.
- `create_charge_sheet()`: "no charges warranted / ✓ delivered" → findings
  `NOT VERIFIED`/`NOT ASSESSED`, recommendation
  **"DO NOT SUBMIT AS SETTLEMENT PROOF - EVIDENCE INCOMPLETE"**.
- `create_affidavit()`: retitled "AFFIDAVIT OF SETTLEMENT STATUS"; rewritten to
  affirm only that transport/rail records exist and that beneficiary credit is
  NOT VERIFIED — it explicitly may not be cited as proof of delivery.
  "DIGITAL SIGNATURES ✓" → unsigned signatory slots.
- `generate_evidence_pack_pdf()` metadata: `pboc_ready`/`hkma_ready`/
  `compliance_verified`/`evidence_complete` all `True`→`False`; adds
  `settlement_truth` block; component renamed "Affidavit of delivery"→
  "Affidavit of settlement status".
- `main()` summary: `regulatory_submission_ready: False`,
  `settlement_truth` block, all `investigation_findings` → `NOT_ASSESSED`,
  `overall_status: EVIDENCE_INSUFFICIENT_NO_FINDINGS_AFFIRMED`; console output
  now prints BLOCKED/NOT VERIFIED and "NOT READY FOR REGULATORY SUBMISSION AS
  SETTLEMENT PROOF". Unused `uuid` import removed.

---

## Notes / residual risks
- `command-dashboard` and `superadmin-dashboard` contain many other canned
  dashboard surfaces (treasury vaults, tenant activity, module matrices) outside
  the audit's flagged ranges; they remain as-is pending a follow-up sweep.
- `ncd_final_pack_pdf.py` is fail-closed by default; wiring a real
  `beneficiary_credit_evidence` fact into `_pack_ctx` (e.g. from
  `euroclear_governance` `evidence_items` VERIFIED rows or `payment_truth`
  `FactLedger`) is a caller-side change in `services/ncd-portal/app.py`, which
  was outside this task's editable set.
- `settlement_reconciliation.py` trusts the presence of
  `reconciliation.beneficiary_bank_credit` as the upstream evidence signal; if a
  stronger contract (e.g. evidence_ref/authenticated flag) is added upstream,
  the `has_bank_credit` check should be tightened to match.
- `generate_pops_20261122_abn_amro_sepa.py` was NOT touched (owned by another
  session). No git commits made.
