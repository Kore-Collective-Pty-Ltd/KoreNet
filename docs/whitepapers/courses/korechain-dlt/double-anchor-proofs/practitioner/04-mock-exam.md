# KoreChain-DLT — Double Anchor & Proofs — Practitioner (KN-P-DLT-DAP) — Mock Examination

## 1. Abstract

This mock examination is the sovereign institutional rehearsal of the written assessment component of the Practitioner credential (`KN-P-DLT-DAP`). It carries the same structural weight as the live sitting: four sections (A, B, C, D), 200 marks, three hours, closed-book. Candidates sit the mock under invigilated conditions in the final week; the mark contributes to formative feedback only — not to the credential result.

## 2. Sovereign Pillars

1. Atomic double-anchor — DB write and chain anchor as one receipt.
2. Merkle root construction and witness retention.
3. Inclusion/exclusion proof production and verification.
4. Proof retention, rotation, and revocation.
5. Evidence must survive Board, regulator, and sovereign-auditor scrutiny.
6. Audit-chain integrity under institutional review.

## 3. Examination Instructions

### 3.1 Sitting rules

- Closed-book.  No electronic devices except the Academy-issued workstation in review mode.
- Individual sitting under invigilator supervision.
- Candidate identifies themselves with KoreID persona certificate.
- Handwritten or typed answers on Academy-issued materials only.
- The sitting is under Bond of Honour; any infraction is escalated immediately.

### 3.2 Mark allocation

| Section | Weight | Marks |
|---|---:|---:|
| A — Short-answer | 30% | 60 |
| B — Scenario | 35% | 70 |
| C — Artefact inspection | 15% | 30 |
| D — Doctrinal essay | 20% | 40 |
| **Total** | **100%** | **200** |

### 3.3 Thresholds

- Pass: 130 of 200 (65%).
- Distinction: 164 of 200 (82%).
- Section B gate: 35 of 70 (50%) minimum regardless of aggregate.

### 3.4 Time guidance

- Section A: 50 minutes.
- Section B: 70 minutes.
- Section C: 30 minutes.
- Section D: 30 minutes.

## 4. Section A — Short-Answer Questions (60 marks)

Twenty questions; each carries 3 marks. Answers are 3–6 sentences; model answers cite subsystems, enums, or regulatory anchors.

### A.01 — Define `DoubleAnchorReceipt` and explain its role in `KoreChain`.

*Model answer (3 marks).* `DoubleAnchorReceipt`: Pair (DB write, chain anchor) emitted atomically.  Within `KoreChain` it satisfies the pillar *'Atomic double-anchor — DB write and chain anchor as one receipt.'*.  The candidate must name the subsystem, state the purpose, and explain the consequence of its absence.


### A.02 — What sovereign action results from a `MerkleRoot` failure in `KoreChain.Validators`?

*Model answer (3 marks).* A `MerkleRoot` failure in `KoreChain.Validators` results in fail-closed rejection at the gateway, a Sentinel `CASE_OPEN` on the persona, and a logged attempt record at `state_code=0` (REJECTED).  The operator escalates per the sovereign runbook.


### A.03 — Which regulatory anchor governs `InclusionProof` operations?

*Model answer (3 marks).* `InclusionProof` operations are governed by NIST SP 800-107 (hash function security recommendations).  Candidates must know what evidence this anchor requires and its minimum retention period.


### A.04 — What doctrinal pillar does `ExclusionProof` satisfy?

*Model answer (3 marks).* `ExclusionProof` satisfies the pillar: *'Proof retention, rotation, and revocation.'*.  It does this by proof that a claimed leaf is not in a committed root.  The pillar is tested in Section D.


### A.05 — Describe the evidence artefact produced by a successful `ProofRetentionPolicy` operation.

*Model answer (3 marks).* A successful `ProofRetentionPolicy` operation produces a signed record with: (1) `proofretentionpolicy_id` (UUIDv4), (2) `corridor_ref`, (3) `state_code=1` (ACCEPTED), (4) `anchor_tx_id` populated within the SLO, (5) `recorded_at` timestamp.  Retained seven years under sovereign doctrine.


### A.06 — Define `ProofRevocation` and explain its role in `PostgreSQL (Fabric.Data)`.

*Model answer (3 marks).* `ProofRevocation`: Documented revocation of a previously published proof.  Within `PostgreSQL (Fabric.Data)` it satisfies the pillar *'Audit-chain integrity under institutional review.'*.  The candidate must name the subsystem, state the purpose, and explain the consequence of its absence.


### A.07 — An `AnchorCompactor` batch run has missed its 300-second SLO for the third consecutive cycle. What happens automatically, and what must the practitioner do next?

*Model answer (3 marks).* After three consecutive SLO breaches, all records still in `anchor_pending=true` state enter `anchor_failed` status and Sentinel raises `CASE_ELEVATED` for Sovereign Auditor review. The practitioner must not manually patch or delete the affected records; re-anchoring must proceed through the compaction service audit path so that the recovery itself is attributable and chain-anchored. A written root-cause report is submitted to the Board within 24 hours.


### A.08 — Which regulatory anchor governs `ChainWitness` operations?

*Model answer (3 marks).* `ChainWitness` operations are governed by NIST SP 800-107 (hash function security recommendations).  Candidates must know what evidence this anchor requires and its minimum retention period.


### A.09 — What doctrinal pillar does `HashChainLedger` satisfy?

*Model answer (3 marks).* `HashChainLedger` satisfies the pillar: *'Merkle root construction and witness retention.'*.  It does this by SHA-256 forward-chained audit log.  The pillar is tested in Section D.


### A.10 — Describe the evidence artefact produced by a successful `RootCommitSchedule` operation.

*Model answer (3 marks).* A successful `RootCommitSchedule` operation produces a signed record with: (1) `rootcommitschedule_id` (UUIDv4), (2) `corridor_ref`, (3) `state_code=1` (ACCEPTED), (4) `anchor_tx_id` populated within the SLO, (5) `recorded_at` timestamp.  Retained seven years under sovereign doctrine.


### A.11 — A practitioner runs `ForensicReplayKit` on a `DoubleAnchorReceipt` record and receives `REPLAY_FAILED: raw_leaf_hash_mismatch`. What does this indicate and what is the immediate sovereign response?

*Model answer (3 marks).* `REPLAY_FAILED: raw_leaf_hash_mismatch` indicates that the leaf data on the `HashChainLedger` no longer produces the same hash as the published `InclusionProof` — a potential chain integrity breach. The immediate response is: (1) do not release any downstream evidence from this record; (2) open `CASE_ELEVATED` on the Sovereign Auditor docket; (3) preserve the raw replay output as an evidence artefact; (4) do not attempt to correct the leaf manually — any remediation must proceed through a Sovereign Auditor-authorised path.


### A.12 — What HTTP status code does `ProofPortal` return when a request lacks a valid corridor entitlement? What code is returned when the per-corridor rate limit is exceeded?

*Model answer (3 marks).* A request without a valid corridor entitlement returns HTTP 403 with `reason=entitlement_not_found`. A request that exceeds the per-corridor rate limit returns HTTP 429 with a `Retry-After` header indicating the earliest retry window. In both cases the response body must not be stripped of `anchor_tx_id`, `chain_witness_ref`, or `state_code` fields, including when the response is served from cache.


### A.13 — What is the minimum number of `ChainWitness` co-signatures required for a valid `MerkleRoot` anchor confirmation in the Double Anchor & Proofs track, and how long is the quorum SLO?

*Model answer (3 marks).* The minimum is 3-of-5 independent `ChainWitness` observers. The quorum SLO is 60 minutes from root publication. A root published with fewer than 3 co-signatures is incomplete and must not be used as the basis for downstream `InclusionProof` or `ExclusionProof` records until quorum is reached. A root that fails quorum within the SLO enters `CASE_ELEVATED`.


### A.14 — An `AnchorCompactor` run fails three consecutive times. Describe the automatic outcome and the practitioner's mandatory next action.

*Model answer (3 marks).* After three consecutive failures, all records remaining in `anchor_pending=true` enter `anchor_failed` state and Sentinel raises `CASE_ELEVATED` for Sovereign Auditor review. The practitioner must: (1) not manually patch or delete the affected records; (2) submit a written root-cause report to the Board of Examiners within 24 hours; (3) re-queue all affected records through the compaction audit path with Sovereign Auditor countersignature; (4) retain the failure logs alongside the recovery artefacts for seven years.


### A.15 — A `HashChainLedger` leaf append returns HTTP 409 with `reason=chain_tip_mismatch`. What caused this error and what is the correct resolution procedure?

*Model answer (3 marks).* `chain_tip_mismatch` means the `prev_leaf_hash` in the submitted leaf does not match the current chain tip on the `HashChainLedger` — a concurrent append has already advanced the chain. The correct resolution is: (1) retrieve the current chain tip via `GET /v1/hashchain-ledger/tip`; (2) re-construct the leaf with the updated `prev_leaf_hash`; (3) re-sign the leaf body with the LICK key family; (4) resubmit. The practitioner must not skip the re-hash step; a mismatched `prev_leaf_hash` is an RFC 6962 violation and constitutes a sovereignty breach if allowed through.


### A.16 — What are the two SLO windows governed by `RootCommitSchedule`, and what sovereign evidence gap arises when a scheduled commit is missed?

*Model answer (3 marks).* `RootCommitSchedule` governs: (1) the 90-second write SLO for individual anchor writes, and (2) the 300-second batch compaction SLO for `AnchorCompactor` cycles. When a scheduled commit is missed, any records that were due to be included in that batch remain in `anchor_pending=true` beyond the SLO. This constitutes a sovereign evidence gap: any downstream reliance on those records as committed evidence is invalid until the gap is closed by a successful subsequent commit and Sovereign Auditor attestation.


### A.17 — Explain why `deleted=true` on a sovereign record is not a valid revocation mechanism. What state code does a `ProofRevocation` create, and in which data store?

*Model answer (3 marks).* Setting `deleted=true` on a sovereign record violates the append-only integrity requirement of the `HashChainLedger` (RFC 6962). Deletion removes the record from the chain rather than appending a cancellation record, which breaks the audit trail and is inadmissible in any regulatory or Bond Court context. The correct mechanism is `ProofRevocation`, which appends a new record with `state_code=3` (CANCELLED) in `PostgreSQL (Fabric.Data)`. The original proof record is preserved; the revocation is the authoritative cancellation evidence.


### A.18 — Which hash algorithms are deprecated under NIST SP 800-107 and must never appear in a `HashChainLedger` leaf? What is the procedure if they are detected in an existing record?

*Model answer (3 marks).* MD5 and SHA-1 are deprecated under NIST SP 800-107 and must not appear in any new `HashChainLedger` leaf. If detected in an existing record, the procedure is: (1) flag the affected records with `algorithm_deprecated=true`; (2) open `CASE_ELEVATED` immediately; (3) do not re-hash without a written sovereign waiver from the Sovereign Auditor. Re-hashing without a waiver is itself a breach. The deprecated records and all quarantine actions are retained for seven years.


### A.19 — What is the minimum `retention_days` value in a compliant `ProofRetentionPolicy`, and under what condition does retention extend beyond this minimum?

*Model answer (3 marks).* The minimum is 2555 days (seven years). A `ProofRetentionPolicy` with `retention_days` below 2555 is a compliance breach and the record must be flagged and corrected before it can be used as sovereign evidence. Retention extends beyond 2555 days for two categories: (1) any record relating to a Bond Court matter, which must be retained indefinitely until the matter is formally closed by Bond Court order; (2) any record with active regulatory dispute proceedings, which is held pending resolution.


### A.20 — A `DisputeResolutionPack` assembled without completing step 3 (obtaining `REPLAY_VERIFIED` from `ForensicReplayKit`) is submitted to Bond Court. What is the doctrinal consequence?

*Model answer (3 marks).* A `DisputeResolutionPack` submitted without `REPLAY_VERIFIED` is doctrinally incomplete: the integrity of the records being disputed has not been independently confirmed against the `HashChainLedger`. Bond Court will not accept this pack as admissible sovereign evidence. The submitting party bears the burden of recall and resubmission; the original submission is a Bond of Honour infraction if done knowingly. The complete five-step procedure is: (1) corridor_ref + time window; (2) retrieve all records in window; (3) `ForensicReplayKit` returning `REPLAY_VERIFIED` for each record; (4) Sovereign Auditor countersignature; (5) record closure with `state_code=1`.



## 5. Section B — Scenario Questions (70 marks)

Three scenarios with sub-questions. The candidate demonstrates sovereign analysis, not factual recall alone.

### B.01 — Scenario 1 (24 marks)

**Scenario.** A production operator submits a signed `ExclusionProof` envelope to `KoreChain`. The gateway accepts the LICK signature. `KoreChain` processes the request. Three seconds later, `KoreChain.Validators` emits a `ProofRetentionPolicy` event that contradicts the accepted state. Sentinel opens a `CASE_ELEVATED` on the operator persona.

**Sub-question B.01.1 (8 marks).** Identify the doctrinal conflict. Which two sovereign pillars are in tension? How does the operator resolve the conflict under the sovereign runbook?

*Model answer.* The conflict is between the pillar *'Atomic double-anchor — DB write and chain anchor as one receipt.'* and the pillar *'Merkle root construction and witness retention.'*. The operator halts the operation, opens an incident dossier, escalates to the Sovereign Auditor, and does not release any downstream evidence until the conflict is resolved. The resolution must be witnessed and anchored on KoreChain.

**Sub-question B.01.2 (8 marks).** What evidence artefacts must the operator produce for the Board of Examiners?

*Model answer.* The operator must produce: (1) the original `ExclusionProof` record with its anchor transaction; (2) the `ProofRetentionPolicy` event record; (3) the Sentinel case dossier; (4) the incident resolution narrative signed by a Sovereign Auditor; (5) the KoreChain anchor of the resolution. All artefacts are retained for seven years under sovereign doctrine.

**Sub-question B.01.3 (8 marks).** Which regulatory anchors apply? What is the retention period for each artefact?

*Model answer.* The applicable anchors are: *ISO 20022 — asset tokenisation messaging* and *Basel Committee — cryptoasset prudential treatment*. Under *ISO 20022 — asset tokenisation messaging*, all operational records are retained for the period specified by the standard (minimum seven years under Kore Nation sovereign doctrine). Under Bond of Honour, any matter that enters Bond Court adjudication is retained indefinitely until the matter is closed.


### B.02 — Scenario 2 (24 marks)

**Scenario.** During a routine audit, an examiner discovers that a `MerkleRoot` record — published six months ago and used as the basis for 47 downstream `InclusionProof` records — was anchored with only 2 `ChainWitness` co-signatures. The minimum quorum is 3-of-5. Several of the 47 `InclusionProof` records have already been submitted to external regulators as sovereign evidence.

**Sub-question B.02.1 (8 marks).** What doctrinal violation does this represent? Which sovereign pillar is breached, and why is the sub-quorum root legally insufficient even though it was anchored?

*Model answer.* The breach is of the pillar *'Merkle root construction and witness retention.'*. A `MerkleRoot` anchored without achieving the minimum 3-of-5 `ChainWitness` quorum is not sovereign evidence under the Basel Committee standard — the anchor only proves the data was written; the witness quorum proves independent observers confirmed the root's integrity. Without quorum, the root is a unilateral assertion. All 47 downstream `InclusionProof` records derived from it inherit the deficiency and are inadmissible until the root is retroactively quorum-completed or superseded.

**Sub-question B.02.2 (8 marks).** What evidence artefacts must the operator produce, and in what order, to remediate this for regulatory submission?

*Model answer.* The operator must: (1) retrieve the original `MerkleRoot` record and all 47 `InclusionProof` records with their `anchor_tx_id` references; (2) run `ForensicReplayKit` on each `InclusionProof` to confirm `REPLAY_VERIFIED` against the existing root — if any return `REPLAY_FAILED`, those records are a separate `CASE_ELEVATED`; (3) obtain retrospective `ChainWitness` co-signatures from independent observers (minimum 1 additional to reach 3-of-5); (4) anchor the quorum completion record on KoreChain; (5) notify external regulators with a corrective submission referencing the quorum-completion anchor; (6) retain all remediation artefacts for seven years.

**Sub-question B.02.3 (8 marks).** Which regulatory anchors apply to the original root, the 47 derived proofs, and the regulatory notification? State the retention period for each category.

*Model answer.* Three anchors apply: *Basel Committee — cryptoasset prudential treatment* (governs the capital root record; 7 years from reporting period end); *RFC 6962 (Certificate Transparency, Merkle tree patterns)* (governs the append-only integrity of both the root and the 47 derived proofs; no deletion permitted; remediations must be appended); *ISO/IEC 27037 (digital evidence handling)* (governs the chain-of-custody for the regulatory notification bundle; must be delivered in an `AuditBundleEnvelope`; 4-hour SLA for hot records). Any record relating to a Bond Court matter extends to indefinite retention.


### B.03 — Scenario 3 (24 marks)

**Scenario.** A chain break is discovered in the `HashChainLedger`: the leaf at position 847 has a `prev_leaf_hash` value that does not match the `leaf_hash` of leaf 846. Both leaves have valid `anchor_tx_id` values. The break was introduced 14 days ago. Affected records from both sides of the break have already been packaged in `AuditBundleEnvelopes` and submitted to external auditors. Those auditors have sent confirmations of receipt.

**Sub-question B.03.1 (8 marks).** What regulatory anchor is directly violated, and why is the existence of valid `anchor_tx_id` values on both leaves insufficient to resolve the breach?

*Model answer.* RFC 6962 (Certificate Transparency, Merkle tree patterns) is directly violated: the `HashChainLedger` must be append-only and each leaf must cryptographically link to its predecessor. A valid `anchor_tx_id` proves each leaf was individually anchored on KoreChain but does not prove the chain linkage between them — the two anchors could have been produced from independent, unconnected leaf submissions. The break means the chain between positions 846 and 847 is not a continuous RFC 6962-compliant log; any `InclusionProof` for a leaf in the affected range is compromised.

**Sub-question B.03.2 (8 marks).** The external auditors have confirmed receipt of bundles containing affected records. What sovereign obligations now apply, and what must the practitioner communicate to the auditors within what timeframe?

*Model answer.* The practitioner must: (1) immediately open `CASE_ELEVATED` and notify the Sovereign Auditor; (2) run `ForensicReplayKit` across the full affected range to determine the extent of the break; (3) notify external auditors within 24 hours that the previously submitted `AuditBundleEnvelopes` contain records from a compromised chain segment and are under investigation; (4) do not allow auditors to rely on the compromised records for any purpose until the chain is reconstituted and a new `AuditBundleEnvelope` is delivered with Sovereign Auditor countersignature; (5) the compromise notification itself must be delivered in a new signed `AuditBundleEnvelope` to preserve chain-of-custody.

**Sub-question B.03.3 (8 marks).** Which regulatory anchors apply and what is the retention period for the chain-break evidence, the forensic replay output, and the auditor notifications?

*Model answer.* Three anchors apply: *RFC 6962* (chain-break record, forensic replay output, and corrected chain segment — indefinite retention as a chain integrity event; no deletion); *ISO/IEC 27037* (all evidence including auditor notifications must be in `AuditBundleEnvelopes`; hot record 4-hour access SLA; any Bond Court referral extends to indefinite retention); *NIST SP 800-107* (the forensic replay must confirm SHA-256 was used throughout; if any deprecated algorithm is found in the affected range, it compounds the breach). Retention minimum for all categories: seven years from the date the chain break was discovered.



## 6. Section C — Artefact Inspection (30 marks)

Three artefacts for inspection. Each requires identification of compliance concerns and a corrective action.

### C.01 — `DoubleAnchorReceipt` artefact inspection (10 marks)

**Artefact extract (synthetic, examination purposes).**

```json
{
  "doubleanchor_id": "550e8400-e29b-41d4-a716-446655440001",
  "corridor_ref": "corridor:production:double-anchor-proofs-p",
  "persona_ref": "persona:kn:prod:double-anchor-proofs:operator-007",
  "state_code": 1,
  "evidence_ref": "anchor:korechain:root:2024-01-15T14:22:00Z:0x0007",
  "anchor_tx_id": null,
  "anchor_pending": true,
  "recorded_at": "2024-01-15T14:22:05.123Z"
}
```

**Question C.01.1 (4 marks).** Identify two compliance concerns with this artefact. Cite the doctrinal basis for each.

*Model answer.* (1) `anchor_tx_id` is `null` and `anchor_pending` is `true` — the record has not been anchored on KoreChain within the sovereign evidence SLO. This violates the pillar *'Atomic double-anchor — DB write and chain anchor as one receipt.'*. (2) The `state_code` of 1 requires verification against the canonical enum for `DoubleAnchorReceipt` in `KoreChain`. The candidate must state the SLO (90 seconds for write operations) and the anchor failure escalation procedure.

**Question C.01.2 (6 marks).** Draft the corrective action the Board of Examiners would require.

*Model answer.* The corrective action is: (1) Re-submit the `DoubleAnchorReceipt` record to the anchor queue within 15 minutes of detection. (2) If the anchor fails three times, open `CASE_ELEVATED` and engage a Sovereign Auditor. (3) Submit a written narrative explaining the gap to the Board within 24 hours. (4) The corrected record with `anchor_tx_id` populated is the mandatory evidence artefact. (5) The gap record and the corrected record are both retained for seven years alongside the corrective action narrative.


### C.02 — `ProofRetentionPolicy` artefact inspection (10 marks)

**Artefact extract (synthetic, examination purposes).**

```json
{
  "proofretenti_id": "550e8400-e29b-41d4-a716-446655440002",
  "corridor_ref": "corridor:production:double-anchor-proofs-p",
  "persona_ref": "persona:kn:prod:double-anchor-proofs:operator-007",
  "state_code": 2,
  "evidence_ref": "anchor:korechain:root:2024-01-15T14:22:00Z:0x000e",
  "anchor_tx_id": null,
  "anchor_pending": true,
  "recorded_at": "2024-01-15T14:22:05.123Z"
}
```

**Question C.02.1 (4 marks).** Identify two compliance concerns with this artefact. Cite the doctrinal basis for each.

*Model answer.* (1) `state_code=2` is not a valid value in the sovereign state machine. The canonical state codes are: 0 (REJECTED), 1 (ACCEPTED), 3 (CANCELLED), 5 (STUCK). A `ProofRetentionPolicy` record in an unrecognised state is a data integrity concern and must be escalated immediately — it cannot be treated as evidence in any regulatory context. (2) `anchor_tx_id` is `null` with `anchor_pending=true` — even if the state_code were valid, this record has not been anchored within the sovereign evidence SLO, violating the pillar *'Proof retention, rotation, and revocation.'*.

**Question C.02.2 (6 marks).** Draft the corrective action the Board of Examiners would require.

*Model answer.* (1) Quarantine the record immediately; flag `integrity_suspect=true` and open `CASE_ELEVATED`. (2) Retrieve the raw event log for this record to determine whether the `state_code=2` was written by a valid sovereign subsystem or by a rogue process. (3) If a valid transition path cannot be established, the record is invalid and must be superseded by a new correctly-formed `ProofRetentionPolicy` submission. (4) The superseding record must achieve `state_code=1` and `anchor_tx_id` populated within the SLO before it can be used as evidence. (5) Both the quarantined record and the corrective record are retained for seven years alongside the incident dossier.


### C.03 — `HashChainLedger` artefact inspection (10 marks)

**Artefact extract (synthetic, examination purposes).**

```json
{
  "hashchainled_id": "550e8400-e29b-41d4-a716-446655440003",
  "corridor_ref": "corridor:production:double-anchor-proofs-p",
  "persona_ref": "persona:kn:prod:double-anchor-proofs:operator-007",
  "state_code": 3,
  "evidence_ref": "anchor:korechain:root:2024-01-15T14:22:00Z:0x0015",
  "anchor_tx_id": null,
  "anchor_pending": true,
  "recorded_at": "2024-01-15T14:22:05.123Z"
}
```

**Question C.03.1 (4 marks).** Identify two compliance concerns with this artefact. Cite the doctrinal basis for each.

*Model answer.* (1) `state_code=3` (CANCELLED) combined with `anchor_pending=true` is a contradictory state: a CANCELLED record means a `ProofRevocation` has been applied, but `anchor_pending=true` means the revocation itself has not yet been anchored on KoreChain. A `ProofRevocation` that is not anchored is not a valid revocation under RFC 6962 — the original proof remains the authoritative record until the revocation is anchored. (2) `anchor_tx_id` is `null` — the revocation has not been committed to the chain within the 90-second write SLO. This violates the pillar *'Audit-chain integrity under institutional review.'*.

**Question C.03.2 (6 marks).** Draft the corrective action the Board of Examiners would require.

*Model answer.* (1) Do not treat the original proof as revoked until the `HashChainLedger` contains an anchored CANCELLED record with a valid `anchor_tx_id`. (2) Verify the `ProofRevocation` submission is in the compaction queue and has not been silently dropped. (3) If the compaction queue shows no pending revocation, re-submit the `ProofRevocation` through the correct sovereign path with a new LICK-signed body. (4) Once `anchor_tx_id` is populated within the SLO, confirm `state_code=3` and preserve the anchored revocation record. (5) Both the CANCELLED record and the anchor confirmation are retained for seven years and must be included in any `AuditBundleEnvelope` referencing the original proof.



## 7. Section D — Doctrinal Essay (40 marks)

### D.01 — Doctrinal essay (40 marks)

**Essay question.** Describe the doctrinal posture of the Kore Nation with respect to the Double Anchor & Proofs track. Your essay must:

1. State and defend each of the eight sovereign pillars for the track.
2. Explain how `DoubleAnchorReceipt` and `MerkleRoot` interact to produce sovereign evidence.
3. Identify the regulatory anchors that apply and explain the Kore Nation's compliance posture.
4. Describe a failure scenario in `KoreChain` and explain how the sovereign posture guards against it.
5. Explain what the Bond of Honour requires of a holder of this credential.

*Word limit.* 1,200 words (written examination) or equivalent depth in structured-answer format.

**Mark scheme.**

| Component | Marks |
|---|---:|
| Sovereign pillars — stated and defended | 10 |
| `DoubleAnchorReceipt`/`MerkleRoot` interaction explained | 8 |
| Regulatory anchors applied correctly | 8 |
| Failure scenario analysis | 8 |
| Bond of Honour requirements | 6 |
| **Total** | **40** |

*Distinction signal.* A distinction answer cites production-faithful evidence handling, names real enum values, and makes a self-consistent argument about why the sovereign posture is necessary — not merely describing it. Pass threshold: 130 of 200. Distinction threshold: 164 of 200.


## 8. Feedback and Closing Statement

Candidates receive written feedback on the mock within five working days. Feedback addresses: conceptual gaps, evidence discipline, regulatory anchoring, and examination prose standard. Candidates who pass the mock are on track for the live sitting. Candidates who do not pass are directed to handbook re-reading and additional lab exercises before the live sitting.

*End of mock examination.*
