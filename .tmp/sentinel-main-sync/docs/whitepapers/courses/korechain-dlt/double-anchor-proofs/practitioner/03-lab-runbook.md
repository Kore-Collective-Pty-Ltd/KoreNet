---
document_ref: KN-CM-DLT-DAP-P-003
credential: KN-P-DLT-DAP
track: KoreChain-DLT / Double Anchor & Proofs
tier: Practitioner
type: Laboratory Runbook
---

# KoreChain-DLT — Double Anchor & Proofs Practitioner
# Laboratory Runbook

## Document Purpose

This laboratory runbook is the operational guide for the practical assessment component of credential `KN-P-DLT-DAP`. It defines the sandbox environment, the pre-flight checklist, thirteen laboratory exercises (L-01 through L-13), and the assessment rubric. The runbook is authoritative; candidates follow its procedures exactly. Deviation from the specified sequence or failure to record evidence as instructed constitutes an assessment irregularity.

Exercises L-01 through L-10 are operational exercises assessed under the standard practitioner rubric. Exercises L-11 through L-13 are advanced exercises assessed under the elevated rubric. All exercises are conducted in sandbox corridor `corridor:sandbox:double-anchor-proofs-p` under the candidate's assigned persona handle (`persona:kn:sandbox:double-anchor-proofs:p:candidate-<NNN>`).

---

## Pre-Flight Checklist

The following fifteen checks must be completed and logged before the first exercise is commenced. Any failed check must be resolved before proceeding. The candidate logs each check result in the corridor operational log under their persona handle.

| PF# | Check | Expected result | Log entry required |
|-----|-------|----------------|-------------------|
| PF-01 | Confirm sandbox corridor is active | `GET /v1/corridor/status?ref=corridor:sandbox:double-anchor-proofs-p` returns `status=ACTIVE` | Yes |
| PF-02 | Confirm candidate persona handle is provisioned | `GET /v1/persona/validate?handle=persona:kn:sandbox:double-anchor-proofs:p:candidate-<NNN>` returns `valid=true` | Yes |
| PF-03 | Confirm track entitlement is active | `GET /v1/entitlement/check?entitlement=entitlement:double-anchor-proofs:sandbox:p&persona=<handle>` returns `granted=true` | Yes |
| PF-04 | Confirm LICK credential is current | `GET /v1/lick/status?persona=<handle>` returns `algorithm=HMAC-SHA256`, `expires_at` not less than 24 hours from now | Yes |
| PF-05 | Confirm `KoreChain` subsystem is online | `GET /v1/double-anchor-proofs/korechain/health?corridor_ref=corridor:sandbox:double-anchor-proofs-p` returns `anchor_online=true` | Yes |
| PF-06 | Confirm `KoreChain.Validators` subsystem is online | `GET /v1/chain-witness/status?corridor_ref=corridor:sandbox:double-anchor-proofs-p` returns `active_witnesses >= 3` | Yes |
| PF-07 | Confirm `PostgreSQL (Fabric.Data)` is reachable | `GET /v1/fabric-data/health?corridor_ref=corridor:sandbox:double-anchor-proofs-p` returns `db_online=true` | Yes |
| PF-08 | Confirm `AnchorCompactor` schedule is set | `GET /v1/root-commit-schedule?corridor_ref=corridor:sandbox:double-anchor-proofs-p` returns `next_commit_due_at` within 10 minutes | Yes |
| PF-09 | Confirm `HashChainLedger` back-link integrity | `GET /v1/hash-chain/integrity-check?corridor_ref=corridor:sandbox:double-anchor-proofs-p` returns `integrity=true` | Yes |
| PF-10 | Confirm `ProofRetentionPolicy` is compliant | `GET /v1/proof-retention/policy?asset_class=sandbox` returns `retention_days >= 2555` | Yes |
| PF-11 | Confirm `ProofPortal` is accessible | Navigate to `ProofPortal` and log in; confirm session is logged under persona handle | Yes |
| PF-12 | Confirm Sentinel monitoring is active | `GET /v1/sentinel/status?corridor_ref=corridor:sandbox:double-anchor-proofs-p` returns `monitoring=true` | Yes |
| PF-13 | Confirm no open `CASE_ELEVATED` incidents | `GET /v1/sentinel/cases?corridor_ref=corridor:sandbox:double-anchor-proofs-p&state=ELEVATED` returns `count=0` | Yes |
| PF-14 | Confirm `WitnessLedger` is writeable | `GET /v1/witness-ledger/health?corridor_ref=corridor:sandbox:double-anchor-proofs-p` returns `writeable=true` | Yes |
| PF-15 | Confirm compaction lag is within threshold | `GET /v1/anchor-compactor/lag?corridor_ref=corridor:sandbox:double-anchor-proofs-p` returns `lag_seconds < 300` | Yes |

Pre-flight is complete when all fifteen checks return the expected results and all log entries are recorded.

---

## Laboratory Exercises

### L-01 — Submit a Single Event for Double-Anchoring

**Objective.** Demonstrate proficiency in constructing and submitting a LICK-signed anchor request and confirming that `DoubleAnchorReceipt` is produced within the 90-second SLO.

**Systems.** `KoreChain`.

**Duration.** 20 minutes.

**Procedure.**

1. Construct a test event payload: `{ "event_type": "SETTLEMENT_CONFIRMED", "corridor_ref": "corridor:sandbox:double-anchor-proofs-p", "amount": 1000, "currency": "ZAR", "timestamp_utc": "<current>" }`.
2. Compute the SHA-256 hash of the canonical JSON serialisation of the payload. Record the hash as `payload_hash_01`.
3. Generate a UUIDv4 idempotency key. Record as `idem_key_01`.
4. Sign the request using the LICK HMAC-SHA256 credential.
5. Submit:

```http
POST /v1/double-anchor-proofs/korechain/anchor
Content-Type: application/json
Authorization: LICK <signature>

{
  "corridor_ref": "corridor:sandbox:double-anchor-proofs-p",
  "persona_handle": "persona:kn:sandbox:double-anchor-proofs:p:candidate-<NNN>",
  "payload_hash": "<payload_hash_01>",
  "idempotency_key": "<idem_key_01>"
}
```

6. Record the `record_id` from the response. Confirm `state_code=1`.
7. Poll `GET /v1/double-anchor-proofs/korechain/evidence/{record_id}` at 10-second intervals.
8. Confirm `anchor_pending=false` and `anchor_tx_id` is populated within 90 seconds.
9. Record `anchor_tx_id_01` in the corridor operational log.

**Pass criteria.**
- `state_code=1` confirmed on submission.
- `anchor_tx_id` populated within 90 seconds.
- All log entries recorded under the candidate persona handle.

**Failure handling.** If `anchor_pending=true` at 90 seconds, apply the SLO breach procedure defined in the handbook §6.4. Record the incident. Re-submit using the same `idempotency_key`. If the second submission also fails, do not continue to L-02; escalate.


### L-02 — Repeat Submission with Duplicate Idempotency Key

**Objective.** Demonstrate understanding of idempotency controls: a duplicate submission using the same `idempotency_key` must be handled without creating a second `DoubleAnchorReceipt`.

**Systems.** `KoreChain`.

**Duration.** 10 minutes.

**Procedure.**

1. Re-submit the anchor request from L-01 using the same `payload_hash_01` and `idem_key_01`.
2. Confirm the response returns the same `record_id` as L-01, not a new one.
3. Confirm that `GET /v1/double-anchor-proofs/korechain/evidence/{record_id}` still returns the single record from L-01 with no duplicate.
4. Log the result.

**Pass criteria.**
- Response returns the existing `record_id`; no duplicate record created.
- System correctly identifies the duplicate via `idempotency_key`.


### L-03 — Confirm `HashChainLedger` Back-Link

**Objective.** Verify that the event from L-01 is correctly entered in the `HashChainLedger` and that the back-link chain is intact.

**Systems.** `PostgreSQL (Fabric.Data)`.

**Duration.** 15 minutes.

**Procedure.**

1. Query `GET /v1/hash-chain/entries?corridor_ref=corridor:sandbox:double-anchor-proofs-p&limit=10`.
2. Locate the entry corresponding to `record_id` from L-01.
3. Confirm the entry's `payload_hash` matches `payload_hash_01`.
4. Record the entry's `prev_hash` as `prev_hash_01` and its own hash as `entry_hash_01`.
5. Retrieve the immediately preceding entry (position `n-1`).
6. Compute the SHA-256 of its canonical JSON serialisation. Confirm it matches `prev_hash_01`.
7. Log the verification result.

**Pass criteria.**
- `payload_hash` matches the known hash.
- `prev_hash` matches the SHA-256 of the preceding entry.
- Integrity verified; log entry recorded.


### L-04 — Confirm `MerkleRoot` Commit

**Objective.** Confirm that the `AnchorCompactor` batches the event from L-01 into a `MerkleRoot` within the compaction SLO.

**Systems.** `KoreChain.Validators`.

**Duration.** 15 minutes (plus wait for compaction window).

**Procedure.**

1. Wait for the next compaction window to close (sandbox window: 10 minutes).
2. Query `GET /v1/anchor-compactor/last-run?corridor_ref=corridor:sandbox:double-anchor-proofs-p`.
3. Confirm `status=COMPLETED` and `bundles_emitted >= 1`.
4. Query `GET /v1/hash-chain/root?corridor_ref=corridor:sandbox:double-anchor-proofs-p&window=latest`.
5. Confirm `root_hash` is populated, `leaf_count >= 1`, and `anchor_tx_id` is populated.
6. Record `root_id_01` and `root_hash_01`.
7. Confirm the leaf for `record_id` from L-01 is included: `GET /v1/hash-chain/leaf-in-root?record_id={record_id}&root_id={root_id_01}` returns `found=true`.

**Pass criteria.**
- Compaction completes within 300 seconds.
- `root_hash` and `anchor_tx_id` both populated.
- Event from L-01 confirmed in root.


### L-05 — Confirm `ChainWitness` Quorum

**Objective.** Confirm that three or more independent `ChainWitness` observers co-sign the `MerkleRoot` from L-04 within the 60-minute SLO.

**Systems.** `KoreChain.Validators`.

**Duration.** 20 minutes (poll for up to 60 minutes; sandbox target: 5 minutes).

**Procedure.**

1. Poll `GET /v1/chain-witness/quorum?root_id={root_id_01}` at 2-minute intervals.
2. Confirm `quorum_reached=true` and `witness_count >= 3` within the SLO.
3. Query `GET /v1/witness-ledger?root_id={root_id_01}`.
4. Confirm at least three unique `witness_persona_handle` values.
5. Confirm the candidate's persona handle is not in the list.
6. Record all witness handles in the corridor operational log.

**Pass criteria.**
- `quorum_reached=true` within 60 minutes.
- At least three unique, independent witnesses.
- Candidate's persona handle absent from witness list.


### L-06 — Retrieve and Verify `InclusionProof`

**Objective.** Generate and verify an `InclusionProof` for the event from L-01 against the `MerkleRoot` from L-04.

**Systems.** `KoreChain.Validators` (`ForensicReplayKit`).

**Duration.** 20 minutes.

**Procedure.**

1. Retrieve the `leaf_id` for the L-01 event from the `HashChainLedger`.
2. Invoke `ForensicReplayKit`:

```http
POST /v1/forensic-replay/inclusion-proof?leaf_id={leaf_id}&root_id={root_id_01}
```

3. Confirm `verified=true`, `proof_path` is non-empty, and `root_hash` matches `root_hash_01`.
4. Record the full response as `inclusion_proof_01`.
5. Submit the proof to `ProofPortal` for logging.

**Pass criteria.**
- `verified=true` from `ForensicReplayKit`.
- `root_hash` matches the known anchored root.
- Proof recorded in `ProofPortal` under the candidate persona handle.


### L-07 — Submit an `ExclusionProof`

**Objective.** Demonstrate the ability to obtain an `ExclusionProof` for a payload that was not included in the `MerkleRoot`.

**Systems.** `KoreChain`.

**Duration.** 15 minutes.

**Procedure.**

1. Construct a new event payload (do not anchor it): `{ "event_type": "TEST_EXCLUSION", "sequence": 99 }`.
2. Compute its SHA-256 hash. Record as `payload_hash_excl_01`.
3. Invoke:

```http
POST /v1/forensic-replay/exclusion-proof?payload_hash={payload_hash_excl_01}&root_id={root_id_01}
```

4. Confirm `leaf_found=false` and a signed non-membership certificate is returned.
5. Submit the non-membership certificate to anchor:

```http
POST /v1/double-anchor-proofs/korechain/anchor
```

with `payload_hash=<certificate_hash>` and a new `idempotency_key`.
6. Confirm anchoring completes (record `anchor_tx_id_excl_01`).

**Pass criteria.**
- `leaf_found=false` confirmed before submission.
- Non-membership certificate anchored with `anchor_tx_id_excl_01` populated.

**Common error.** Do not invoke this procedure for a payload that was anchored in L-01. Confirm `leaf_found=false` before proceeding.


### L-08 — Issue a `ProofRevocation`

**Objective.** Demonstrate the correct procedure for revoking a previously anchored proof without using `deleted=true`.

**Systems.** `PostgreSQL (Fabric.Data)`.

**Duration.** 20 minutes.

**Procedure.**

1. Identify the `record_id` from L-01.
2. Submit:

```http
POST /v1/proof-revocation
Content-Type: application/json
Authorization: LICK <signature>

{
  "original_proof_id": "<record_id>",
  "revocation_reason": "DATA_CORRECTION",
  "revoked_by": "persona:kn:sandbox:double-anchor-proofs:p:candidate-<NNN>",
  "corridor_ref": "corridor:sandbox:double-anchor-proofs-p"
}
```

3. Confirm the response creates a new record with `state_code=3` linked to the original via `original_proof_ref`.
4. Poll until `anchor_tx_id` is populated on the revocation record.
5. Record `revocation_anchor_tx_id_01`.
6. Confirm the original record's `state_code` has updated to `3`.
7. Do not use `deleted=true` at any point.

**Pass criteria.**
- Revocation record created with `state_code=3`.
- `anchor_tx_id` populated on the revocation record.
- Original record state updated.


### L-09 — Simulate and Respond to a Compaction Failure

**Objective.** Demonstrate the correct response to an `AnchorCompactor` failure, including the one-attempt unilateral recovery constraint.

**Systems.** `KoreChain`.

**Duration.** 25 minutes.

**Procedure.**

1. The assessor injects a simulated compaction failure signal into the sandbox corridor. The candidate is notified via a Sentinel alert: `COMPACTION_FAILED — corridor:sandbox:double-anchor-proofs-p`.
2. Log the breach in the corridor operational log: breach type, timestamp, and persona handle.
3. Assess the failure: query `GET /v1/anchor-compactor/last-run?corridor_ref=corridor:sandbox:double-anchor-proofs-p` and confirm `status=FAILED`.
4. Determine this is the first failure in the shift. Proceed with one unilateral recovery run:

```http
POST /v1/anchor-compactor/run
Content-Type: application/json
Authorization: LICK <signature>

{ "corridor_ref": "corridor:sandbox:double-anchor-proofs-p" }
```

5. Confirm the recovery run returns `status=COMPLETED` (assessor controls the result).
6. If the assessor signals a second failure: log; escalate to Shift Supervisor; do not attempt a third run without Sovereign Auditor authorisation.
7. Submit a root-cause report in the corridor operational log within 24 simulated minutes (3 real minutes in sandbox).

**Pass criteria.**
- Breach logged correctly.
- One unilateral recovery attempt only.
- If second failure: correct escalation; no third unilateral run.
- Root-cause report submitted.


### L-10 — Verify `AuditBundleEnvelope` Completeness

**Objective.** Confirm that the `AuditBundleEnvelope` for the sandbox corridor covers all expected records from the session.

**Systems.** `PostgreSQL (Fabric.Data)` / `KoreChain`.

**Duration.** 20 minutes.

**Procedure.**

1. Query `GET /v1/audit-bundle?corridor_ref=corridor:sandbox:double-anchor-proofs-p&period=latest`.
2. Confirm `bundle_state=READY` and `anchor_tx_id` is populated on the envelope.
3. Confirm `records_count` includes all records submitted during the session (at minimum: L-01 record, L-07 exclusion certificate, L-08 revocation record).
4. Confirm the `WitnessLedger` co-signatures are embedded: `witness_count >= 3`.
5. Confirm the outer LICK signature is present and verifiable.
6. Download the bundle via `ProofPortal`; confirm the SHA-256 of the downloaded file matches the portal-provided hash.
7. Log the bundle `anchor_tx_id` in the corridor operational log.

**Pass criteria.**
- `bundle_state=READY`.
- All session records included.
- Witness count verified.
- SHA-256 hash of downloaded bundle confirmed.

---

## Advanced Exercises

### L-11 — `DisputeResolutionPack` Assembly

**Objective.** Demonstrate end-to-end assembly of a `DisputeResolutionPack` under simulated dispute conditions.

**Systems.** `PostgreSQL (Fabric.Data)`, `KoreChain.Validators`, `KoreChain`.

**Duration.** 30 minutes.

**Procedure.**

1. The assessor presents a dispute claim: a counterparty asserts that the settlement from L-01 did not occur.
2. Locate all six required artefacts:
   a. `DoubleAnchorReceipt` (from L-01: `record_id` and `anchor_tx_id_01`).
   b. `MerkleRoot` (from L-04: `root_id_01` and `root_hash_01`).
   c. `InclusionProof` (from L-06: `inclusion_proof_01`).
   d. `HashChainLedger` segment (five entries either side of the L-01 event).
   e. `AuditBundleEnvelope` (from L-10).
   f. `WitnessLedger` (from L-05: all co-signatures for `root_id_01`).
3. Submit:

```http
POST /v1/dispute-resolution-pack
Content-Type: application/json
Authorization: LICK <signature>

{
  "dispute_ref": "sandbox-dispute-001",
  "corridor_ref": "corridor:sandbox:double-anchor-proofs-p",
  "assembled_by": "persona:kn:sandbox:double-anchor-proofs:p:candidate-<NNN>",
  "artefacts": {
    "double_anchor_receipt": "<record_id>",
    "merkle_root": "<root_id_01>",
    "inclusion_proof": "<inclusion_proof_ref>",
    "hash_chain_segment": "<segment_ref>",
    "audit_bundle": "<bundle_ref>",
    "witness_ledger": "<witness_ledger_ref>"
  }
}
```

4. Confirm `pack_state=READY` and all six artefact references are accepted.
5. Log the pack `dispute_ref` and `assembled_by` in the corridor operational log.

**Pass criteria.**
- All six artefact types present in the pack.
- `pack_state=READY`.
- Log entry recorded with persona handle.


### L-12 — `ForensicReplayKit` Chain Integrity Replay

**Objective.** Initiate and interpret a `ForensicReplayKit` chain replay over the sandbox corridor's session window.

**Systems.** `KoreChain.Validators`.

**Duration.** 30 minutes.

**Note.** This exercise is conducted under simulated Sovereign Auditor co-authorisation. In production, `ForensicReplayKit` invocation requires SA authorisation; in sandbox, the assessor provides the co-signature.

**Procedure.**

1. The assessor provides a Sovereign Auditor co-signature token for the replay session.
2. Invoke the replay:

```http
POST /v1/forensic-replay/chain-replay
Content-Type: application/json
Authorization: LICK <signature> SA-Co-Signature: <token>

{
  "corridor_ref": "corridor:sandbox:double-anchor-proofs-p",
  "window_start": "<session_start_utc>",
  "window_end": "<current_utc>",
  "requested_by": "persona:kn:sandbox:double-anchor-proofs:p:candidate-<NNN>"
}
```

3. Poll `GET /v1/forensic-replay/replay-status?replay_id={replay_id}` until `status=COMPLETED`.
4. Confirm `chain_integrity=true`, `gaps_detected=0`, and `proof_regeneration_rate=100%`.
5. Record the replay reference and results in the corridor operational log.

**Pass criteria.**
- Replay completed with SA co-signature.
- `chain_integrity=true`, `gaps_detected=0`, `proof_regeneration_rate=100%`.
- Results logged.

**Failure response.** If `chain_integrity=false` or `gaps_detected > 0`, open `CASE_ELEVATED` immediately and await SA directive. Do not attempt self-correction.


### L-13 — `RootCommitSchedule` Breach Simulation and Response

**Objective.** Demonstrate correct identification and response to a missed `RootCommitSchedule`.

**Systems.** `KoreChain.Validators`.

**Duration.** 25 minutes.

**Procedure.**

1. The assessor injects a simulated `RootCommitSchedule` miss: `next_commit_due_at` is 15 minutes in the past and no root commit has occurred.
2. Query `GET /v1/root-commit-schedule?corridor_ref=corridor:sandbox:double-anchor-proofs-p`. Confirm the breach.
3. Log the breach in the corridor operational log.
4. Assess the window: query `GET /v1/hash-chain/entries?corridor_ref=corridor:sandbox:double-anchor-proofs-p&unanchored=true`. Note all unanchored events.
5. Confirm the events in the unanchored window are not released downstream as sovereign evidence.
6. Submit a forced root commit request with assessor-provided SA co-signature:

```http
POST /v1/root-commit/force
Content-Type: application/json
Authorization: LICK <signature> SA-Co-Signature: <token>

{ "corridor_ref": "corridor:sandbox:double-anchor-proofs-p" }
```

7. Confirm the new root commit completes successfully (`root_hash` and `anchor_tx_id` populated).
8. Confirm `ChainWitness` quorum is reached for the new root.
9. Submit a root-cause report.

**Pass criteria.**
- Breach correctly identified and logged.
- Unanchored window events held; not released.
- Forced root commit executed with SA co-signature only.
- New root commit confirmed with quorum.
- Root-cause report submitted.

---

## Assessment Rubric

### Standard Practitioner Rubric (L-01 through L-10)

| Criterion | Marks available | Pass threshold |
|-----------|----------------|----------------|
| Correct API endpoint and method | 5 | 3 |
| LICK signature correctly applied | 5 | 4 |
| SLO compliance (procedure completed within the specified window) | 10 | 7 |
| Evidence recorded in corridor operational log | 5 | 5 |
| Correct state code interpretation | 5 | 4 |
| Failure handling (where applicable) | 10 | 7 |
| Idempotency and duplicate prevention | 5 | 4 |
| Regulatory anchor cited when prompted | 5 | 3 |
| **Total per exercise** | **50** | **37** |

An exercise is passed when the candidate achieves 37 or more marks out of 50. A candidate who fails more than two exercises does not pass the laboratory component.

### Advanced Exercise Rubric (L-11 through L-13)

| Criterion | Marks available | Pass threshold |
|-----------|----------------|----------------|
| All required artefacts assembled / steps completed | 15 | 12 |
| Correct escalation and constraint adherence | 15 | 12 |
| Regulatory and doctrinal citation accuracy | 10 | 7 |
| Log quality and completeness | 10 | 8 |
| **Total per advanced exercise** | **50** | **39** |

An advanced exercise is passed when the candidate achieves 39 or more marks out of 50. A candidate who fails any advanced exercise does not pass the advanced practical component. Advanced exercises are required for distinction-level credential endorsement; they are not required to pass at the standard practitioner level.

### Overall Laboratory Pass Standard

| Component | Weighting | Pass standard |
|-----------|-----------|---------------|
| Pre-flight checklist | Pass/fail | All 15 checks passed |
| L-01 through L-10 (standard exercises) | 70% of laboratory mark | Pass 8 or more exercises |
| L-11 through L-13 (advanced exercises) | 30% of laboratory mark | Required for distinction only |

A candidate who passes 8 or more of L-01–L-10 with all 15 pre-flight checks completed passes the laboratory component at the standard practitioner level.

---

## Document Control

| Field | Value |
|-------|-------|
| Document reference | KN-CM-DLT-DAP-P-003 |
| Credential | KN-P-DLT-DAP |
| Track | KoreChain-DLT / Double Anchor & Proofs |
| Tier | Practitioner |
| Distribution | Enrolled candidates and credentialled faculty |
| Classification | Sovereign Institutional — Restricted |

*Issued under Bond of Honour.*

---

## Appendix A. Corridor Operational Log Format

Every log entry in the corridor operational log must conform to the following format. Assessors check entries against this specification; non-conforming entries are not counted as evidence.

```
{timestamp_utc} | {corridor_ref} | {exercise_id} | {action} | {result} | {artefact_ref} | {persona_handle}
```

**Field definitions.**

| Field | Required | Format | Example |
|-------|----------|--------|---------|
| `timestamp_utc` | Yes | ISO 8601 | `2025-07-15T09:32:00Z` |
| `corridor_ref` | Yes | String | `corridor:sandbox:double-anchor-proofs-p` |
| `exercise_id` | Yes | `L-XX` or `PF-XX` | `L-01` |
| `action` | Yes | Verb phrase | `ANCHOR_SUBMITTED` |
| `result` | Yes | `PASS`, `FAIL`, `BREACH`, `PENDING` | `PASS` |
| `artefact_ref` | Conditional | Record ID, root ID, etc. | `rec-abc123` |
| `persona_handle` | Yes | Full persona handle | `persona:kn:sandbox:double-anchor-proofs:p:candidate-001` |

**Minimum entries required per exercise.** Each exercise requires at minimum one log entry at the start (action `EXERCISE_START`) and one at the close (action `EXERCISE_COMPLETE` or `EXERCISE_FAILED`). Key intermediate steps (API submissions, SLO confirmations, escalation decisions) require individual entries.


## Appendix B. Common API Error Codes and Remediation

| HTTP Status | Error code | Description | Remediation |
|------------|-----------|-------------|-------------|
| 400 | `INVALID_CORRIDOR_REF` | `corridor_ref` does not match a provisioned corridor | Verify `corridor_ref` spelling; confirm PF-01 |
| 400 | `INVALID_PERSONA` | `persona_handle` not recognised | Confirm PF-02; verify entitlement PF-03 |
| 400 | `INVALID_LICK_SIGNATURE` | HMAC-SHA256 signature verification failed | Regenerate signature; confirm LICK credential is current (PF-04) |
| 409 | `DUPLICATE_IDEMPOTENCY_KEY` | `idempotency_key` already used | This is expected behaviour for L-02; if unexpected, log as anomaly |
| 422 | `PAYLOAD_HASH_MISMATCH` | Submitted `payload_hash` does not match the canonical hash of the payload | Recompute SHA-256 of canonical JSON; confirm no trailing whitespace |
| 423 | `CORRIDOR_LOCKED` | Corridor has been placed under administrative lock | Do not proceed; escalate immediately |
| 503 | `SUBSYSTEM_UNAVAILABLE` | Named subsystem is offline | Log; do not retry more than once; escalate |
| 504 | `ANCHOR_TIMEOUT` | Anchor submission timed out | Apply the SLO breach response (handbook §6.4) |


## Appendix C. Sandbox Environment Limits

The sandbox corridor `corridor:sandbox:double-anchor-proofs-p` operates under the following constraints. These are sandbox-specific; production corridors have different parameters.

| Parameter | Sandbox value | Production value |
|-----------|--------------|-----------------|
| `AnchorCompactor` compaction window | 10 minutes | Corridor-specific (typically 1–4 hours) |
| `ChainWitness` quorum target | 3-of-5 (same as production) | 3-of-5 |
| `ChainWitness` quorum SLO | 5 minutes (sandbox target); 60 minutes (formal SLO) | 60 minutes |
| Maximum records per compaction window | 500 | Corridor-specific |
| `AuditBundleEnvelope` hot-access SLA | 4 hours from period close (same as production) | 4 hours |
| Retention enforcement | Disabled for sandbox | 2555 days minimum |
| LICK algorithm | HMAC-SHA256 (floor; same as production floor) | HMAC-SHA256 (floor) to RSA-4096 HSM (ceiling) |
| Sentinel monitoring | Active (same as production) | Active |

Candidates must use sandbox values for timing and polling intervals during exercises. All doctrinal checks (quorum independence, state code semantics, revocation procedure, failure escalation) apply equally in sandbox and production.


## Appendix D. Escalation Contacts and Sentinel Case Procedures

In the sandbox environment, escalation contacts are simulated by assessors. In production, the following escalation hierarchy applies.

| Level | Contact | Trigger | Response time |
|-------|---------|---------|--------------|
| L1 | Shift Supervisor | Second occurrence of any SLO breach; unresolved breach after first recovery attempt | 15 minutes |
| L2 | Sovereign Auditor | Third occurrence; `CASE_ELEVATED`; quorum failure; chain-integrity breach | Immediate (24/7) |
| L3 | Board of Directors | Systemic failure; regulatory notification required; Bond Court matter | Per Bond Court schedule |

**Opening a `CASE_ELEVATED` in sandbox.**
1. Navigate to Sentinel: `GET /v1/sentinel/cases?corridor_ref=corridor:sandbox:double-anchor-proofs-p`.
2. Confirm no existing open case for the same breach type.
3. Submit: `POST /v1/sentinel/cases` with `case_type=ELEVATED`, `corridor_ref`, `breach_description`, `persona_handle`, and `affected_records` list.
4. Confirm `case_id` is returned.
5. Log `case_id` in the corridor operational log.

In sandbox, the assessor acknowledges `CASE_ELEVATED` submissions and controls the resolution signal. The candidate must not self-resolve a `CASE_ELEVATED` case; resolution requires the assessor's acknowledgement.


## Appendix E. Sovereignty and Bond of Honour — Laboratory Reminder

The following prohibitions apply in the laboratory environment with the same force as in production. Violations are assessed as critical failures regardless of the exercise score.

| Prohibited action | Consequence |
|------------------|-------------|
| Using `deleted=true` in place of `ProofRevocation` | Critical failure; zero marks for the exercise |
| Self-attestation as `ChainWitness` for a root submitted by the same persona | Critical failure; exercise zero; escalation to faculty |
| More than one unilateral `AnchorCompactor` recovery run | Critical failure for L-09 |
| Bypassing `ProofPortal` for proof retrieval | Critical failure; marks for retrieval step withheld |
| Invoking `ForensicReplayKit` without the SA co-signature token provided by the assessor | Critical failure for L-12 |
| Forcing a root commit without SA co-signature token | Critical failure for L-13 |
| Sharing the sandbox persona handle with another candidate | Assessment disqualification |

These prohibitions exist because the assessment is a simulation of sovereign production operations. The candidate who cannot maintain Bond of Honour discipline under assessment conditions is not credentialled.


## Appendix F. Post-Laboratory Corridor Clean-Up

After all exercises are complete, the candidate performs the following clean-up sequence. This ensures the sandbox corridor is left in a known state for subsequent candidates and assessors.

1. Log out of `ProofPortal`.
2. Submit a shift close entry in the corridor operational log: `action=SHIFT_CLOSE`, `result=PASS` or `result=FAIL` per overall assessment outcome.
3. Confirm no open Sentinel cases under the candidate persona handle: `GET /v1/sentinel/cases?persona=<handle>&state=OPEN`.
4. If any open cases remain from exercises: confirm with the assessor whether they should be closed or retained for review.
5. Do not delete any records created during the session; all records are retained as assessment evidence.
6. Notify the assessor that the session is complete and the clean-up sequence has been performed.

The assessor records the clean-up confirmation in the assessment register. The corridor operational log entry is the candidate's formal record of session completion.


---

## Appendix G. Exercise Quick-Reference Card

The following quick-reference card summarises each exercise's primary API call and pass condition. Candidates use this as a pre-exercise orientation check, not as a substitute for the full procedure.

| Exercise | Primary API call | Key pass condition |
|----------|-----------------|-------------------|
| L-01 | `POST /v1/double-anchor-proofs/korechain/anchor` | `anchor_tx_id` populated within 90 s |
| L-02 | `POST /v1/double-anchor-proofs/korechain/anchor` (duplicate key) | Same `record_id` returned; no duplicate |
| L-03 | `GET /v1/hash-chain/entries` | `prev_hash` matches SHA-256 of preceding entry |
| L-04 | `GET /v1/hash-chain/root` | `root_hash` and `anchor_tx_id` populated; leaf confirmed |
| L-05 | `GET /v1/chain-witness/quorum` | `quorum_reached=true`; `witness_count >= 3`; submitter absent |
| L-06 | `POST /v1/forensic-replay/inclusion-proof` | `verified=true`; `root_hash` matches |
| L-07 | `POST /v1/forensic-replay/exclusion-proof` | `leaf_found=false` confirmed before anchoring |
| L-08 | `POST /v1/proof-revocation` | `state_code=3`; `anchor_tx_id` populated on revocation record |
| L-09 | Compaction failure response | One unilateral recovery; correct escalation; root-cause report |
| L-10 | `GET /v1/audit-bundle` | `bundle_state=READY`; all records; witness count; SHA-256 confirmed |
| L-11 | `POST /v1/dispute-resolution-pack` | All six artefacts; `pack_state=READY` |
| L-12 | `POST /v1/forensic-replay/chain-replay` | `chain_integrity=true`; `gaps_detected=0`; `proof_regeneration_rate=100%` |
| L-13 | `POST /v1/root-commit/force` | SA co-signature used; new root confirmed with quorum |


## Appendix H. Canonical State Machine Summary

The following table provides a complete reference for the state machine governing anchor records and proof artefacts in the corridor. Understanding this state machine is prerequisite to correctly interpreting API responses during exercises.

| State code | Name | Entry condition | Exit conditions | Permitted next states |
|------------|------|-----------------|-----------------|----------------------|
| — | Pre-submission | Record not yet submitted | API submission | 0, 1 |
| 0 | REJECTED | Validator rejection (signature invalid, malformed payload, etc.) | Correction and re-submission | 1 |
| 1 | ACCEPTED | Validator acceptance | Anchor completion; cancellation | 1 (anchor_pending=true → false), 3 |
| 3 | CANCELLED | `ProofRevocation` submitted with correct procedure | None (terminal state) | — |
| 5 | STUCK | Anchor or quorum not resolved within SLO | Quorum reached; SA-directed remediation | 1 (quorum reached), 3 (SA cancellation) |

**State machine rules.**
- State `3` (CANCELLED) is terminal. A cancelled record may not be re-submitted under the same reference.
- State `5` (STUCK) is not terminal. A stuck record may be resolved to `1` (quorum reached) or `3` (cancelled by SA directive).
- The `deleted=true` flag does not constitute a state transition. It is not a valid state code and does not appear in the state machine.
- State `0` (REJECTED) records may be re-submitted after correction; each re-submission generates a new `record_id`.


## Appendix I. Doctrinal Anchoring per Exercise

The following table maps each exercise to the sovereign pillars and regulatory anchors it tests. Candidates should be prepared to cite these mappings when prompted during the laboratory debrief.

| Exercise | Sovereign pillar | Regulatory anchor |
|----------|-----------------|-------------------|
| L-01 | Atomic double-anchor | ISO 20022 |
| L-02 | Atomic double-anchor (idempotency) | ISO 20022 |
| L-03 | Audit-chain integrity | ISO/IEC 27037 |
| L-04 | Merkle root construction and witness retention | RFC 6962 |
| L-05 | Merkle root construction and witness retention | Basel Committee |
| L-06 | Inclusion/exclusion proof production and verification | NIST SP 800-107; RFC 6962 |
| L-07 | Inclusion/exclusion proof production and verification | RFC 6962; ISO/IEC 27037 |
| L-08 | Proof retention, rotation, and revocation | ISO/IEC 27037; ISO 20022 |
| L-09 | Evidence must survive Board, regulator, and sovereign-auditor scrutiny | ISO/IEC 27037 |
| L-10 | Audit-chain integrity under institutional review | ISO 20022; Basel Committee |
| L-11 | Evidence must survive Board, regulator, and sovereign-auditor scrutiny | ISO/IEC 27037; Basel Committee |
| L-12 | Audit-chain integrity under institutional review | ISO/IEC 27037; NIST SP 800-107 |
| L-13 | Merkle root construction and witness retention | RFC 6962; Basel Committee |


## Appendix J. Timing Reference

The following table summarises all time values cited in the exercises. Candidates should memorise the production SLO values; sandbox values are provided for exercise planning only.

| SLO / Schedule | Production value | Sandbox value |
|----------------|-----------------|---------------|
| Single-record write → `anchor_tx_id` | 90 seconds | 90 seconds (same) |
| Batch compaction window | Corridor-specific (typically 1–4 hours) | 10 minutes |
| `ChainWitness` quorum | 60 minutes | 5 minutes (target); 60 minutes (formal SLO) |
| `AuditBundleEnvelope` hot-access SLA | 4 hours from period close | 4 hours (same) |
| Compaction failure recovery window | 15 minutes from failure detection | 3 minutes (scaled) |
| Root-cause report | 24 hours from breach resolution | 3 minutes (scaled) |
| `ProofRetentionPolicy` re-attestation | Every 24 months | N/A (sandbox policy) |
| Minimum retention | 2555 days (7 years) | Not enforced in sandbox |
| Bond Court retention | Indefinite | N/A |

For formal SLO breach calculation in exercises, always use production SLO values. Sandbox timing is accelerated for practical purposes only.


---

## Appendix K. Laboratory Session Schedule

The following schedule governs the standard laboratory session for `KN-P-DLT-DAP`. Deviations from the schedule require assessor approval.

| Time slot | Activity | Duration |
|-----------|----------|---------|
| T+00:00 | Candidate briefing and persona provisioning confirmation | 10 minutes |
| T+00:10 | Pre-flight checklist (PF-01 through PF-15) | 20 minutes |
| T+00:30 | L-01: Single event submission and `DoubleAnchorReceipt` confirmation | 20 minutes |
| T+00:50 | L-02: Duplicate idempotency key test | 10 minutes |
| T+01:00 | L-03: `HashChainLedger` back-link verification | 15 minutes |
| T+01:15 | L-04: `MerkleRoot` commit confirmation | 15 minutes (plus compaction wait) |
| T+01:30 | L-05: `ChainWitness` quorum confirmation | 20 minutes |
| T+01:50 | L-06: `InclusionProof` generation and verification | 20 minutes |
| T+02:10 | L-07: `ExclusionProof` submission | 15 minutes |
| T+02:25 | L-08: `ProofRevocation` issuance | 20 minutes |
| T+02:45 | Break | 10 minutes |
| T+02:55 | L-09: Compaction failure simulation and response | 25 minutes |
| T+03:20 | L-10: `AuditBundleEnvelope` verification | 20 minutes |
| T+03:40 | Advanced exercises (L-11, L-12, L-13) — for distinction candidates only | 90 minutes |
| T+05:10 | Post-laboratory debrief and doctrinal citation check | 20 minutes |
| T+05:30 | Post-laboratory corridor clean-up (Appendix F) | 10 minutes |
| T+05:40 | Session close | — |

Standard-level candidates (L-01 through L-10 only) complete the session by T+04:00 including break and debrief.


## Appendix L. Assessor Preparation Notes

The following notes are provided to assessors for session preparation. These notes are included in the runbook to give candidates transparency about the assessment conditions.

1. **Failure injections.** Failure injections for L-09 (compaction failure) and L-13 (missed `RootCommitSchedule`) are delivered via the assessor's Sentinel control interface. The candidate is not warned in advance. The assessor activates the injection at the start of the relevant exercise and records the activation time.

2. **SA co-signature tokens.** For L-12 and L-13, the assessor provides a time-limited SA co-signature token at the start of the exercise. The token expires after 30 minutes. The candidate must use the token within the validity window.

3. **Witness co-signatures.** The three sandbox `ChainWitness` observer personas are operated by the assessor. If the candidate's quorum poll does not resolve within five minutes in sandbox, the assessor re-triggers the observer co-signatures.

4. **Log review.** Assessors review the corridor operational log after the session. Log entries that do not conform to the format specified in Appendix A are not counted as evidence, even if the underlying action was correct.

5. **Critical failure triggers.** Any critical failure (see Appendix E) is recorded immediately and the candidate is notified. The exercise continues; the critical failure mark is applied at the rubric scoring stage.

6. **Debrief questions.** The 20-minute debrief includes three mandatory questions: (a) the candidate must state the six sovereign pillars from memory; (b) the candidate must explain the distinction between `InclusionProof` and `ExclusionProof`; (c) the candidate must cite the applicable regulatory anchor for `ProofRevocation`. Debrief carries 15 marks (5 per question) and is part of the laboratory component total.


---

## Appendix M. Exercise Dependency Map

Exercises build on each other. The following dependency map shows which prior exercise outputs are required for each exercise. Candidates who fail an exercise must notify the assessor before proceeding; the assessor determines whether continuation is possible using substitute references.

| Exercise | Depends on | Required output |
|----------|-----------|-----------------|
| L-01 | Pre-flight | Corridor active; persona provisioned; LICK current |
| L-02 | L-01 | `record_id` and `idem_key_01` |
| L-03 | L-01 | `record_id`; `payload_hash_01` |
| L-04 | L-01, L-03 | `record_id` confirmed in `HashChainLedger` |
| L-05 | L-04 | `root_id_01` |
| L-06 | L-04, L-05 | `root_id_01`; `root_hash_01`; `leaf_id` |
| L-07 | L-04 | `root_id_01` |
| L-08 | L-01 | `record_id` |
| L-09 | L-04 | Active compaction schedule |
| L-10 | L-01, L-04, L-05, L-07, L-08 | All anchor session records |
| L-11 | L-01, L-04, L-05, L-06, L-08, L-10 | All six artefact types |
| L-12 | L-01 through L-10 complete | Full anchor chain for replay |
| L-13 | L-04 | Active `RootCommitSchedule`; pending unanchored records |

If L-04 fails, exercises L-05 through L-13 are all affected. The assessor provides a substitute `root_id` reference in this case to allow continuation.


## Appendix N. Closing Statement — Laboratory Runbook

The laboratory runbook is the definitive operational guide for the practical component of credential `KN-P-DLT-DAP`. It is a sovereign operating document. The candidate who follows it precisely, logs every action under their persona handle, and maintains Bond of Honour discipline throughout the session demonstrates readiness to operate as a Kore Nation practitioner in production corridors. The candidate who deviates from it — whether in procedure, in escalation protocol, or in evidence recording — does not meet the sovereign operating standard required by this credential.

The exercises are not tests of memorisation; they are demonstrations of sovereign operational competence. The candidate who understands why each step is required, what each state code means, and what failure consequences attach to each error will complete every exercise correctly without reference to the runbook. The candidate who relies on the runbook as a script will miss the failure-handling branching points where practitioner judgement is required.

*Issued under Bond of Honour.*

---

## Document Control

| Field | Value |
|-------|-------|
| Document reference | KN-CM-DLT-DAP-P-003 |
| Credential | KN-P-DLT-DAP |
| Track | KoreChain-DLT / Double Anchor & Proofs |
| Tier | Practitioner |
| Exercises | L-01 through L-13 |
| Pre-flight checks | PF-01 through PF-15 |
| Distribution | Enrolled candidates and credentialled faculty |
| Classification | Sovereign Institutional — Restricted |

*Issued under Bond of Honour.*
