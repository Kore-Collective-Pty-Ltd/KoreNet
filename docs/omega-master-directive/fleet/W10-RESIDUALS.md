# W10-RESIDUALS — wave-8/9 handoff residual fixes

**Wave:** 10 · **Agent:** W10-RESIDUALS · **Branch:** `fix/omega-portal-img` (uncommitted working tree; no commits made)

Four small residual items carried over from W8-PACS008 / W9-GFO36-CALLEES handoffs. All changes are minimal, evidence-honesty or fail-closed fixes; no gates touched.

---

## Task 1 — `VaultOrchestrator.lock_funds` duplicate evidence locks

**File:** `korenet_infrastructure/sovereign/vault_orchestrator.py` (`lock_funds`, ~line 203)

**Finding:** `lock_funds` minted a fresh `VLCK-{uuid}` + sealed evidence pack on every call — reruns of the same payment produced duplicate evidence locks (evidence-only; no transport).

**Change:** Added a dedupe scan before minting. If a still-`locked` `VaultLock` already exists matching `(vault_id, payment_id, currency, amount)`, the existing lock is returned unchanged — no new lock_id, no new evidence pack, no duplicate `vault_funds_locked` event. Identity is the caller-supplied `payment_id` (the orchestrator's stable key, e.g. `EPR-LEG:{period}:{beneficiaryId}`), plus the economic tuple `(vault_id, currency, amount)` so a genuinely different lock is never masked. `settle`/unlock semantics untouched — `locked=False` entries do not match, so a released lock can be re-locked.

**Receipt (live smoke):**

```
dedupe same: True | distinct: True | diff-amount new: True | locks: 3
```

Same `(vault, payment, currency, amount)` → same lock returned; different beneficiary or different amount → new lock minted.

`python -m py_compile` clean.

---

## Task 2 — `execute_jpm_groth_iolta_600m_usd_final_pack_t0.py` residuals

**File:** repo root `execute_jpm_groth_iolta_600m_usd_final_pack_t0.py`

Per W9-GFO36-CALLEES "Residual fabrications" note (line 83).

### IMAD/OMAD — now labelled, never bank-issued

The script never receives IMAD/OMAD from any rail response (the only dispatch is the guarded `/v1/payments/settle` POST, which returns none), yet `self.imad`/`self.omad` were minted as `IMAD{date}{uuid}` / `OMAD{date}{uuid}` — indistinguishable from Fedwire bank IDs in every generated artifact (fedwire instruction dict, bank-confirmation placeholder, payment-slip PDF rows, final JSON `transfer_summary`).

**Change:** values are now `NOT_ISSUED_SELF_ASSERTED_IMAD_{date}{uuid}` / `NOT_ISSUED_SELF_ASSERTED_OMAD_{date}{uuid}` with an inline comment stating they are local placeholders and a real IMAD/OMAD may only come from a bank ack (pacs.002/camt.053). They remain excluded from `GROTH_PAYMENT_ID`/`GROTH_INSTRUCTION` hashes as before. Every consumer (phase5 `imad`/`omad` fields, phase7 confirmation, PDF slip rows, `transfer_summary`) now carries the label automatically.

### Self-asserted compliance literals → UNVERIFIED

| Location | Was | Now |
|---|---|---|
| `phase2_compliance_checks` → `sanctions_check` | `ofac_check/eu_sanctions/un_sanctions: "PASSED"`, `pep_screening: "CLEARED"` | all `"UNVERIFIED"` |
| `phase2_compliance_checks` → `kyc_clearance` | `verification_level: "ENHANCED"`, `last_verified: <timestamp>`, `risk_rating: "LOW"` | `"DECLARED"`, `None`, `"UNVERIFIED"` |
| `phase3_escrow_contract` → `audit_trail` | `"always-on, immutable, LICK signature"` | `"locally generated log — not immutable, no LICK attestation"` |
| `generate_compliance_certificate` → `compliance_checks` | `kyc/aml/sanctions/source_of_funds/pep_screening: PASSED/CLEARED/VERIFIED` | all `"UNVERIFIED"` |

All sit inside blocks already carrying `status: SELF_ASSERTED` / `canonicalEvidenceClass: None` / `truthNote`; the literal verdicts no longer contradict that.

### PDF "Authentication"/notarization assertions — labelled

No table literally titled "Authentication Stack" exists in the current file (W9's description maps to SECTION 14 DIGITAL NOTARIZATION + DOCUMENT AUTHENTICATION). That section asserted unverified facts, so it was labelled rather than left alone:

- "This document has been digitally notarized and authenticated." → "locally generated … SELF_ASSERTED, not notarized and not independently verified."
- Added `Status: SELF_ASSERTED — LOCALLY DECLARED, NOT NOTARIZED` row to the notarization table.
- "Document Hash:" is now prefaced "local integrity hash — SELF_ASSERTED, not a verified signature"; "electronically signed and verified." → "self-generated; no signature or verification authority has attested it."

`python -m py_compile` clean.

---

## Task 3 — `paypack.py` FNB nostro `or "62792142095"` fallback — NO CHANGE (finding documented)

**File:** `korenet_infrastructure/sovereign/emergency_payroll_paypack.py` (fallbacks at lines ~687, ~1590, ~2311)

**Finding:** `62792142095` is genuinely the FNB nostro/treasury account and **is test-asserted**, per W9's flag:

- `tests/test_payroll_account_routing.py:98` asserts `KORE_PAYROLL_USD_SOURCE_ACCOUNT == "62792142095"`.
- `tests/test_emergency_payroll_paypack_mt910_mt950.py`, `tests/test_emergency_payroll_rails.py`, `tests/test_payment_settlement_policy.py`, `tests/test_payroll_compliance_settlement.py`, `tests/test_bank_documentation_api.py` all pass/assert `62792142095` as the source/nostro account.
- Repo-wide usage consistently identifies it as "FNB Treasury account" / "Kore Collective Pty Ltd FNB 62792142095 (Sovereign Treasury — anchor)".

Per task instruction: left unchanged, no comment added. Deferred to owner only if the account number itself is ever rotated — the constant is also duplicated in `tests/` and ~dozens of generated scripts, so a change would be a coordinated migration, not a one-line edit.

---

## Task 4 — `rb_abnamro_swift_initiate_001.py` idempotency `rejected` release

**Files:** `Scripts/rb_abnamro_swift_initiate_001.py`, `Scripts/payment_idempotency.py`

**Finding (W8-PACS008 residual):** the runbook claims the `PaymentIdempotency` key via `assert_not_executed` before the mTLS POST, but a definitive bank refusal (HTTP 4xx) returned exit 2 **without releasing the key** — `assert_not_executed` blocks on *any* existing record, so the key stayed `claimed` until manual store surgery, permanently blocking a corrected resubmission.

**Change:**

1. `Scripts/payment_idempotency.py` — `PaymentIdempotency`:
   - New `record_rejected(key, evidence)` — writes `status: "rejected"` + `rejected_at` + evidence via the same merged `_put` path as `record_executed`. Docstring restricts it to definitive bank refusals (HTTP 4xx); ambiguous outcomes must stay claimed.
   - `assert_not_executed` now permits re-claim only when the stored status is exactly `"rejected"` (falls through to a fresh `claimed` record; prior rejection evidence is retained by `_put` merge). `claimed`, `executed`, and unknown/missing statuses still raise `PaymentAlreadyExecuted` — fail-closed preserved. This mirrors `PaymentGuard.finish(STATUS_REJECTED)` semantics where a rejected record lets `claim()` return `proceed`.
2. `Scripts/rb_abnamro_swift_initiate_001.py` — non-2xx branch split:
   - **HTTP 400–499** → `_idem.record_rejected(_idem_key, {"httpStatus": status})`, output gains `"idempotencyKeyReleased": true`, exit 2 (unchanged code for definitive refusal).
   - **Ambiguous (status 0 transport error, HTTP 5xx, other non-2xx)** → key stays `claimed`, output `executionStatus/instructionStatus: "UNKNOWN"`, `"idempotencyKeyReleased": false`, exit **3** (was 2) — matching the module docstring's "submitted but outcome ambiguous — DO NOT RETRY — reconcile" contract. The bank may have received the instruction; auto-retry stays blocked.

**Receipt (in-memory store smoke test, temp JSONL path):**

```
claimed blocks: OK
rejected releases key: OK
executed still blocks: OK
```

`python -m py_compile` clean on both files. No durable store rows were written during testing (temp path).

---

## Verification summary

- `python -m py_compile` clean: `vault_orchestrator.py`, `execute_jpm_groth_iolta_600m_usd_final_pack_t0.py`, `Scripts/rb_abnamro_swift_initiate_001.py`, `Scripts/payment_idempotency.py`.
- Live smoke tests run for tasks 1 and 4 (receipts above).
- No commits. No gate/confirmation-phrase/PNR logic touched. `KORENET_PAYMENT_IDEMPOTENCY=off` degraded path unchanged (in-memory `_mem` honours `rejected` identically).

## Deferred / notes for parent

- Task 3: `62792142095` confirmed real + test-asserted — no change; flagged for owner awareness only (see above).
- Task 2: W9's "audit `events` list retains declared lifecycle names under a `DECLARED lifecycle template` truthNote" was already honestly labelled by W9 — left as-is.
- `PaymentIdempotency.assert_not_executed` semantics widened only for the new `rejected` status; no pre-existing store record can carry that status (nothing wrote it before this change), so no legacy record changes behaviour.
- Sibling gfo777 executors flagged in W9 ("Further unwired callees") remain out of scope.
