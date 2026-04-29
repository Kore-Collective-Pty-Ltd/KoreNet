---
document_ref: KN-CM-DLT-DAP-P-004
credential: KN-P-DLT-DAP
track: KoreChain-DLT / Double Anchor & Proofs
tier: Practitioner
type: Mock Examination
total_marks: 200
pass_mark: 120
distinction_mark: 160
time_allowed: 3 hours
---

# KoreChain-DLT — Double Anchor & Proofs Practitioner
# Mock Examination

## 1. Abstract

This mock examination constitutes the written assessment instrument for the KoreChain-DLT Double Anchor & Proofs Practitioner credential (`KN-P-DLT-DAP`, reference `KN-CM-DLT-DAP-P-001`). It is calibrated to the Practitioner tier: candidates demonstrate operational competence in day-to-day management of the double-anchor proof infrastructure, including health-check interpretation, compaction scheduling, SLO monitoring, proof-rotation cycles, incident first-response, and escalation judgment.

The mock examination serves as the primary calibration instrument before the live sitting. Faculty mark it against the model answers in this document without deviation. Candidates are returned written feedback within five working days. Candidates scoring below the Section B gate threshold on this mock receive mandatory remediation with the Lead Faculty before the live sitting.

## 2. Sovereign Pillars

1. Atomic double-anchor — DB write and chain anchor as one receipt.
2. Merkle root construction and witness retention.
3. Inclusion/exclusion proof production and verification.
4. Proof retention, rotation, and revocation.
5. Evidence must survive Board, regulator, and sovereign-auditor scrutiny.
6. Audit-chain integrity under institutional review.

All six pillars are examined across all four sections. Candidates who cannot state, apply, and defend all six pillars without prompting cannot achieve a passing mark.

## 3. Examination Instructions

### 3.1 Mark allocation and time guidance

| Section | Content | Marks | Suggested time |
|---|---|---:|---|
| A | Short-answer knowledge questions | 60 | 50 minutes |
| B | Applied scenario questions | 70 | 70 minutes |
| C | Artefact inspections | 30 | 30 minutes |
| D | Extended essay | 40 | 30 minutes |
| **Total** | | **200** | **3 hours** |

### 3.2 Pass thresholds

| Threshold | Marks required | Percentage |
|---|---:|---:|
| Pass | 120 | 60% |
| Distinction | 160 | 80% |
| Section B gate (prerequisite for overall pass) | 35 | 50% of Section B |

A candidate who achieves the overall pass mark of 120 but scores fewer than 35 marks in Section B does not pass. Section B examines applied operational judgment; a practitioner who cannot apply doctrine to production scenarios does not meet the threshold for this credential regardless of their knowledge-recall performance in Section A.

### 3.3 Conduct and bond obligations

The examination is closed book. No reference materials are permitted. Candidates are expected to recall without assistance: the six sovereign pillars, the fifteen named concepts, the five regulatory anchors, all canonical state codes, all SLO values, the compaction threshold rules, and the complete failure-mode-to-procedure matrix.

All answers are given under Bond of Honour. Every candidate recites the Bond of Honour before the examination commences. Academic misconduct — including use of reference materials, communication between candidates, fabrication of state codes, or citation of non-existent regulatory references — results in immediate disqualification and referral to the Board of Examiners. The invigilator records all persons present at the commencement recitation.

---

## Section A — Short-Answer Knowledge Questions (60 marks)

*Twenty questions, 3 marks each. Answer each question in two to four sentences. Full marks require a complete and doctrinally precise answer. Partial credit is awarded for answers that are correct in substance but incomplete in one element. Zero marks are awarded for answers that misname a concept, misstate a state code, or cite a non-existent regulatory anchor.*

---

### A-01 (3 marks)

**Question.** State the single-record write SLO for `DoubleAnchorReceipt` anchor confirmation and describe the practitioner's immediate obligation if the SLO is breached.

**Model answer.** The single-record write SLO is 90 seconds: `anchor_tx_id` must be populated and `anchor_pending` must be `false` within 90 seconds of submission. If the SLO is breached, the practitioner records the breach in the corridor operational log with timestamp, `record_id`, elapsed time, and their persona handle, then re-submits using the original `idempotency_key`. If the re-submission also fails to resolve within 90 seconds, `CASE_ELEVATED` must be opened and the Sovereign Auditor notified.

---

### A-02 (3 marks)

**Question.** Define `AnchorCompactor`, name the module it belongs to, and state its batch compaction SLO.

**Model answer.** `AnchorCompactor` is the `KoreChain` component responsible for periodic compaction of individual anchor artefacts into `AuditBundleEnvelope` records. It gathers `DoubleAnchorReceipt` and `MerkleRoot` records accumulated since the previous run and bundles them into signed audit packages suitable for long-term retention and regulatory delivery. Its batch compaction SLO is 300 seconds.

---

### A-03 (3 marks)

**Question.** A practitioner observes `compaction_lag_seconds=950`. Describe the correct response, including the specific threshold reasoning.

**Model answer.** A lag of 950 seconds exceeds the 900-second threshold, which is three times the 300-second batch SLO and represents three consecutive missed compaction windows. At this threshold, Sentinel auto-raises `CASE_ELEVATED` and all pending records enter `anchor_failed` state. The practitioner records the incident in the corridor operational log, suspends non-critical anchoring activity on the affected corridor, and awaits Sovereign Auditor direction before attempting any further compaction retry. Unilateral retry after auto-`CASE_ELEVATED` is outside the practitioner's mandate.

---

### A-04 (3 marks)

**Question.** Explain the difference between `state_code=1` (ACCEPTED) and `state_code=5` (STUCK) for a `DoubleAnchorReceipt` record, and state the practitioner's action for each.

**Model answer.** `state_code=1` (ACCEPTED) indicates the submission was received and validated; the record awaits chain anchor confirmation with `anchor_pending=true`. The practitioner polls for `anchor_tx_id` and acts on SLO breach if needed — this is within the practitioner's routine mandate. `state_code=5` (STUCK) indicates the record has entered an unresolvable waiting state, typically because the anchor did not complete and the idempotency window has expired. A STUCK record cannot be recovered through standard re-submission; the practitioner opens `CASE_ELEVATED` and escalates to the Sovereign Auditor for directed remediation.

---

### A-05 (3 marks)

**Question.** What is a `ProofRetentionPolicy`, which module governs it, and what is the minimum `retention_days` value permitted for a standard corridor?

**Model answer.** A `ProofRetentionPolicy` is the `KoreChain.Validators` component governing the retention schedule for proof artefacts per asset class; it specifies how long each category of proof must be retained before it may be archived or disposed of. The minimum permitted `retention_days` for a standard corridor is 2555 days (seven years), in accordance with the combined requirements of ISO 20022, Basel Committee, and ISO/IEC 27037. Any policy with `retention_days` below 2555 is a compliance breach.

---

### A-06 (3 marks)

**Question.** State the standard `RootCommitSchedule` cadence and explain why a 45-minute delay in root commitment is a sovereign evidence concern requiring immediate action.

**Model answer.** The standard `RootCommitSchedule` cadence is every 15 minutes: KoreChain commits and externally anchors a new `MerkleRoot` every 15 minutes under normal operating conditions. A 45-minute delay means three successive commit windows have been missed. Events accumulated during that window are not sovereign evidence because they lack a committed `MerkleRoot`; they carry `anchor_pending=true` and must not be released downstream to counterparties or regulators as settled or confirmed. The practitioner must escalate to the Sovereign Auditor for a forced root commit, as that action requires co-authorisation.

---

### A-07 (3 marks)

**Question.** Describe the `ChainWitness` independence requirement and explain the consequence of a self-attestation violation.

**Model answer.** The `ChainWitness` independence requirement prohibits the persona that submitted an anchor operation from appearing as a co-signer in the `WitnessLedger` for the same root. Co-signers must be wholly independent of the anchor submitter. A self-attestation violation — the submitter co-signing their own root — is a direct sovereignty breach: the root is inadmissible as sovereign evidence and all `InclusionProof` and `ExclusionProof` records derived from it inherit the deficiency. The practitioner must open `CASE_ELEVATED` immediately and may not derive any proof records from the affected root until the Sovereign Auditor directs remediation.

---

### A-08 (3 marks)

**Question.** When does a practitioner have authority to invoke `ForensicReplayKit`? State clearly what the practitioner must do instead of invoking it unilaterally.

**Model answer.** A practitioner does not have unilateral authority to invoke `ForensicReplayKit`. Invocation is authorised by the Sovereign Auditor; the practitioner requests authorisation and cannot act without it. When the practitioner identifies a situation requiring `ForensicReplayKit` — for example `chain_integrity=false` in a health check, or a partial-match in a replay report — the correct action is to document the discrepancy in the corridor operational log, suspend affected corridor operations, and escalate to the Sovereign Auditor with a full incident brief including the corridor reference, root identifiers, and observed symptom.

---

### A-09 (3 marks)

**Question.** Describe the correct procedure for a `ProofRevocation` and explain why setting `deleted=true` on a database record is not an acceptable substitute.

**Model answer.** A valid `ProofRevocation` requires: submission via `POST /v1/proof-revocation` with an appropriate `revocation_reason`, confirmation that the resulting record carries `state_code=3` (CANCELLED), and confirmation that `anchor_tx_id` is populated, meaning the revocation is itself anchored on KoreChain. Setting `deleted=true` on a database record is not an acceptable substitute because it does not create a sovereign revocation record on KoreChain, does not satisfy the ISO/IEC 27037 chain-of-custody requirement for documenting the cancellation, and is not admissible as cancellation evidence in Bond Court or regulatory proceedings.

---

### A-10 (3 marks)

**Question.** Define `HashChainLedger` and explain the sovereign significance of the `prev_leaf_hash` field.

**Model answer.** `HashChainLedger` is the `PostgreSQL (Fabric.Data)` component that maintains a SHA-256 forward-chained audit log of sovereign events, constructed in accordance with NIST SP 800-107. Each entry carries the `prev_leaf_hash` field, which contains the SHA-256 hash of the immediately preceding leaf, creating an append-only back-link chain. Any attempt to insert, delete, or modify a historical entry changes the `prev_leaf_hash` of all subsequent entries, making the alteration immediately detectable. A mismatched `prev_leaf_hash` is a direct RFC 6962 violation and constitutes a sovereign evidence chain integrity breach requiring immediate escalation.

---

### A-11 (3 marks)

**Question.** State the LICK cryptographic floor algorithm, the sovereign ceiling algorithm, and describe in which circumstance the ceiling must be used rather than the floor.

**Model answer.** The LICK cryptographic floor algorithm is HMAC-SHA256. The sovereign ceiling is RSA-4096 HSM (FIPS 140-2 Level 3 minimum). The ceiling must be used for any operation whose output will be submitted to a regulatory authority, used in Bond Court proceedings, included in an `AuditBundleEnvelope` for external delivery, or asserted as evidence in any institutional review. Operations remaining entirely within internal operational corridors may use the HMAC-SHA256 floor, but any evidence artefact with external, regulatory, or legal significance requires the RSA-4096 sovereign ceiling.

---

### A-12 (3 marks)

**Question.** A compaction run completes and the practitioner finds three records in the resulting `AuditBundleEnvelope` carry `anchor_pending=true`. What must the practitioner do before releasing the bundle?

**Model answer.** Records with `anchor_pending=true` are not sovereign evidence and must not appear in a bundle delivered to any external party. The practitioner holds the bundle, isolates the three pending records, and waits for their `anchor_tx_id` fields to be populated within the 90-second write SLO. If any record remains pending beyond the SLO, the practitioner opens an SLO breach incident, excludes the non-compliant record from the bundle, and documents the exclusion with full evidence in the corridor operational log. The bundle may only be released when all included records carry `anchor_pending=false` and a populated `anchor_tx_id`.

---

### A-13 (3 marks)

**Question.** State the minimum `ChainWitness` quorum required for a `MerkleRoot` to be sovereign evidence and explain the downstream consequence of a quorum-deficient root.

**Model answer.** The minimum quorum is 3-of-5: at least three independent `ChainWitness` observers must co-sign the root in the `WitnessLedger`. A root with fewer than three valid, independent co-signers is quorum-deficient and is not sovereign evidence. All `InclusionProof` and `ExclusionProof` records derived from a quorum-deficient root inherit the deficiency and are inadmissible until the root is formally remediated under Sovereign Auditor direction. The practitioner must open `CASE_ELEVATED` and flag all affected proof records.

---

### A-14 (3 marks)

**Question.** What is the practitioner's obligation regarding corridor entitlement verification before performing an anchor operation on a corridor segment?

**Model answer.** Before performing any anchor operation, the practitioner must verify that the entitlement `entitlement:double-anchor-proofs:<corridor_ref>:p` is granted for their persona handle via `GET /v1/entitlement/check`. An operation performed without a valid, confirmed entitlement is not sovereign evidence: the resulting `DoubleAnchorReceipt` is inadmissible and must be revoked via a properly anchored `ProofRevocation`. The practitioner must never bypass entitlement verification under operational pressure; an unverified operation that produces a non-admissible receipt creates a more serious evidence gap than a delayed operation.

---

### A-15 (3 marks)

**Question.** Explain the role of `DisputeResolutionPack` and list any four of its six required artefact types.

**Model answer.** A `DisputeResolutionPack` is the evidence bundle assembled in `KoreChain.Validators` to support cryptographic dispute resolution when a counterparty or regulator contests the state of a sovereign operation. It provides a self-contained, independently verifiable record of the disputed event and its chain context. Any four of the six required artefact types are acceptable: `DoubleAnchorReceipt`; `MerkleRoot`; `InclusionProof`; `HashChainLedger` segment (minimum five entries either side of the disputed leaf); `AuditBundleEnvelope` covering the period; `WitnessLedger` co-signatures for the relevant root.

---

### A-16 (3 marks)

**Question.** Describe the criterion that determines whether a practitioner must escalate to the Sovereign Auditor rather than attempting self-correction, citing one concrete operational example.

**Model answer.** The criterion is whether the proposed corrective action falls within the practitioner's authorised mandate under the three-layer sovereign operating model. Actions within mandate — a single SLO breach retry, a pre-flight correction, a routine health-check remediation — require no escalation. Actions outside mandate — forced root commits, ForensicReplayKit invocation, quorum-deficient root remediation, physical evidence deletion, cross-corridor policy changes — require Sovereign Auditor co-authorisation. For example, if a root commit is overdue by more than 60 minutes, the practitioner must not submit `POST /v1/root-commit/force` unilaterally; that endpoint requires a Sovereign Auditor co-signature header, and any submission without it is rejected and constitutes a mandate breach.

---

### A-17 (3 marks)

**Question.** What does `compaction_lag_seconds` measure, at what value does it trigger automatic `CASE_ELEVATED`, and which regulatory anchor governs the underlying retention obligation the lag puts at risk?

**Model answer.** `compaction_lag_seconds` measures the elapsed time since the `AnchorCompactor`'s last successful compaction run relative to its next scheduled window. It indicates how far behind the compaction service has fallen against its 300-second batch SLO. The value 900 seconds (three times the SLO) triggers automatic `CASE_ELEVATED` and moves all pending records to `anchor_failed` state. The underlying retention obligation at risk is ISO 20022 (minimum 7-year compacted bundle retention) and ISO/IEC 27037 (chain-of-custody integrity for digital evidence); a prolonged lag risks creating a gap in the compacted bundle sequence that regulators cannot audit continuously.

---

### A-18 (3 marks)

**Question.** Describe the evidence completeness check a practitioner must perform before closing a shift incident related to an anchor SLO breach.

**Model answer.** Before closing a shift incident, the practitioner must confirm all five of the following: (1) the incident dossier carries the breach timestamp, affected `record_id`, elapsed time, and the practitioner's persona handle; (2) all affected records now carry `anchor_pending=false` and a populated `anchor_tx_id`; (3) the corridor operational log contains the initial breach entry, all recovery actions taken, and a formal closure entry with timestamp; (4) any `CASE_ELEVATED` raised during the incident has been formally closed by the Sovereign Auditor, or a documented handover note has been passed to the incoming shift if the case remains open; (5) no downstream system received any evidence artefact from this record before the anchor was confirmed and `anchor_pending` cleared to `false`.

---

### A-19 (3 marks)

**Question.** What is a `WitnessLedger` and why must all proof retrievals be made through `ProofPortal` rather than directly from `PostgreSQL (Fabric.Data)`?

**Model answer.** The `WitnessLedger` is the `PostgreSQL (Fabric.Data)` component that records every `ChainWitness` co-signature for each `MerkleRoot`, including the co-signer's persona handle and the signed-at timestamp, providing an immutable record of quorum attestation for each root. Proof retrievals must be made through `ProofPortal` because `ProofPortal` creates an immutable audit log entry for every retrieval, recording the requesting persona handle, the retrieved artefact reference, and the timestamp. Direct database retrieval bypasses this audit trail, breaking the ISO/IEC 27037 chain-of-custody requirement. A retrieval without a `ProofPortal` audit entry is inadmissible as evidence of authorised access in any regulatory or Bond Court proceeding.

---

### A-20 (3 marks)

**Question.** A practitioner observes that the `ProofRetentionPolicy` for asset class `TOKENISED_BOND` on a corridor carrying an active Bond Court matter carries `retention_days=2555` and `bond_court_override=false`. State the compliance status, the specific obligations that are breached, and the immediate actions required.

**Model answer.** The policy is non-compliant on the `bond_court_override` dimension. While `retention_days=2555` meets the standard floor, `bond_court_override=false` is a critical compliance failure on a corridor with an active Bond Court matter. ISO/IEC 27037 and the Kore Nation Bond Court retention directive require that all proof artefacts on corridors with active legal proceedings be retained indefinitely; `bond_court_override=false` leaves proof artefacts subject to the standard 7-year disposal schedule, which could result in evidence destruction during live legal proceedings. The practitioner must immediately open `CASE_ELEVATED`, notify the Sovereign Auditor, and request an emergency policy update setting `bond_court_override=true`. No proof disposal may occur on this asset class until the corrected policy is active and confirmed.

---

## Section B — Applied Scenario Questions (70 marks)

*Three scenarios, marks as indicated. Answer in continuous prose unless a table format is specified. Each answer is marked against doctrinal accuracy, sovereign evidence discipline, operational precision, and correct regulatory anchoring.*

---

### Scenario B-01 — Compaction SLO Breach: Steps, Evidence, Escalation Decision (24 marks)

**Context.** You are the on-shift practitioner for corridor `KN-COR-SETTLE-001`. At 09:15 UTC on a Tuesday, Sentinel raises the following alert:

```
ALERT: COMPACTION_SLO_BREACH
Corridor:        KN-COR-SETTLE-001
Compaction run:  COMP-20250401-091200
Scheduled at:    2025-04-01T09:12:00Z
SLO window:      300 seconds
Elapsed:         315 seconds
Status:          anchor_batch_pending
Pending records: 47
```

This is the first compaction breach on this corridor in 14 days. The current `compaction_lag_seconds` value is 315.

**Question B-01a (8 marks).** Describe the first five actions you take, in order, from the moment you receive the alert. For each action, state the specific corridor operational log entry required.

**Model answer.** (1) Acknowledge the alert and record it. Log entry: `2025-04-01T09:15:23Z | KN-COR-SETTLE-001 | COMPACTION_SLO_BREACH acknowledged | run: COMP-20250401-091200 | elapsed: 315s | pending: 47 | persona: <handle>`. This establishes the practitioner's awareness timestamp. (2) Confirm current lag and pending record state. Query `GET /v1/anchor-compactor/lag?corridor_ref=KN-COR-SETTLE-001` and `GET /v1/hash-chain/entries?corridor_ref=KN-COR-SETTLE-001&state=anchor_pending`. Log entry: `2025-04-01T09:15:45Z | KN-COR-SETTLE-001 | lag_seconds=315 | pending_records confirmed: 47 | all anchor_pending=true | auto-CASE_ELEVATED threshold: 900s — not yet triggered`. (3) Confirm this is the first breach in the current cycle. Review the corridor SLO history for the preceding 24 hours. Log entry: `2025-04-01T09:16:02Z | KN-COR-SETTLE-001 | Breach count in current shift: 1 | last breach: 14 days ago | consecutive-failure counter: 1 of 3`. (4) Confirm the 47 pending records are within their individual 90-second write SLO window (i.e. their `anchor_pending` state has not breached the record-level SLO). Log entry: `2025-04-01T09:16:20Z | KN-COR-SETTLE-001 | Record-level SLO check: 47 records submitted within batch window — no individual record-level breach yet`. (5) Submit a manual compaction retry within mandate. Submit `POST /v1/anchor-compactor/retry?corridor_ref=KN-COR-SETTLE-001&run_id=COMP-20250401-091200`. Log entry: `2025-04-01T09:16:35Z | KN-COR-SETTLE-001 | Manual compaction retry submitted | run_id: COMP-20250401-091200 | by: <persona_handle> | within practitioner mandate — first breach`.

**Question B-01b (8 marks).** The manual compaction retry completes at 09:22 UTC. All 47 records now carry `anchor_tx_id` populated. Describe the evidence checks required before releasing any of these records downstream, and for each check state the regulatory obligation it satisfies.

**Model answer.** Before releasing any of the 47 records, the practitioner performs the following checks. (1) Confirm every record carries `anchor_pending=false` and a non-null `anchor_tx_id`. Regulatory obligation: ISO 20022 requires that only anchored records constitute valid settlement evidence. (2) Confirm the `AuditBundleEnvelope` produced by the compaction run carries a valid LICK signature at the appropriate algorithm level. Regulatory obligation: the LICK sovereign signing obligation requires every sovereign bundle to be signed at minimum HMAC-SHA256, and at RSA-4096 if the bundle is for external delivery. (3) Confirm the `MerkleRoot` produced by the compaction run has achieved 3-of-5 `ChainWitness` quorum in the `WitnessLedger`. Regulatory obligation: Basel Committee requires independent witness verification for capital-adequacy records; a root without quorum is inadmissible. (4) Confirm `HashChainLedger` back-link integrity is intact after the compaction: `GET /v1/hash-chain/integrity-check?corridor_ref=KN-COR-SETTLE-001` must return `integrity=true`. Regulatory obligation: RFC 6962 requires an unbroken back-link chain; any gap discovered after compaction must be reported before records are released. (5) Confirm the `ProofRetentionPolicy` for the asset class of the 47 records carries `retention_days>=2555`. Regulatory obligation: ISO/IEC 27037 requires that evidence artefacts are subject to a compliant retention policy from the moment they are asserted as sovereign evidence.

**Question B-01c (8 marks).** A second compaction breach occurs on the same corridor at 14:47 UTC the same day, and completes at 14:53 UTC. Describe the escalation decision the practitioner faces and the criteria that determine whether escalation is required beyond the practitioner's routine mandate.

**Model answer.** The second breach in the same shift creates an elevated operational obligation. A second breach does not automatically trigger `CASE_ELEVATED` — that requires three consecutive failures — but it activates three specific escalation considerations. First, the practitioner must assess whether the two breaches share a common root cause. If the root cause is identifiable and falls within the practitioner's corrective mandate (a transient network issue, a queue backlog from a high-volume settlement window), the practitioner may log and close the second incident after recovery, with a note recording both breach events. If the root cause is at the infrastructure or configuration layer — a compaction service misconfiguration, a scheduler failure, a database connectivity issue — the practitioner must escalate to the Engineer or Architect tier, as configuration remediation is outside the practitioner's mandate. Second, the practitioner must notify the Sovereign Auditor of the two-breach pattern, even without an automatic `CASE_ELEVATED`. A pattern of repeated compaction failures on the same corridor in a single shift is a regulated operational concern: ISO 20022 requires that compaction operations are performed reliably within defined windows, and two failures in one shift indicate either infrastructure instability or operational drift. Third, the practitioner must ensure the incoming shift's handover brief clearly notes that the corridor is one breach away from automatic `CASE_ELEVATED` on the next failure, and that no further unilateral compaction retries should be attempted if a third failure occurs.

---

### Scenario B-02 — ProofRetentionPolicy Rotation Cycle with a Gap (24 marks)

**Context.** You are managing the `ProofRetentionPolicy` rotation cycle for corridor `KN-COR-BOND-007`. The policy management extract shows:

| Asset class | Last rotation | Next due | `retention_days` | `bond_court_override` | Status |
|---|---|---|---:|---|---|
| `TOKENISED_BOND` | 2023-04-01 | 2025-04-01 | 2555 | false | **OVERDUE — 18 days** |
| `SOVEREIGN_DEBT` | 2024-10-15 | 2026-10-15 | 2555 | false | Current |
| `SETTLEMENT_MARGIN` | 2024-03-22 | 2026-03-22 | 2555 | false | Current |

The corridor is confirmed to carry a Bond Court matter opened on 2025-03-15, which is 17 days before the `TOKENISED_BOND` rotation fell due.

**Question B-02a (8 marks).** Identify every non-compliance item in this extract and explain the sovereign obligation arising from each.

**Model answer.** There are two distinct non-compliance items. First, the `TOKENISED_BOND` policy is 18 days overdue for rotation. This is a `ProofRetentionPolicy` re-attestation gap. Under ISO/IEC 27037, retention policies must be re-attested on their scheduled cycle without interruption. Operating on an overdue retention policy means that proof artefacts for the `TOKENISED_BOND` asset class may be subject to disposal rules that have not been validated against the current operational, regulatory, and legal state of the corridor. No `TOKENISED_BOND` proof artefacts may be certified as policy-compliant until re-attestation is complete, and all new artefacts must carry a `policy_review_pending=true` marker. Second, and more critically, `bond_court_override=false` on a corridor carrying an active Bond Court matter is a critical compliance failure. The Bond Court matter was opened on 2025-03-15 — before the rotation due date of 2025-04-01. Once a Bond Court matter is opened on a corridor, the `ProofRetentionPolicy` for all asset classes on that corridor must carry `bond_court_override=true` immediately, making retention effectively indefinite. Operating with `bond_court_override=false` during an active Bond Court matter means `TOKENISED_BOND` proof artefacts remain subject to standard 7-year disposal scheduling, which could result in destruction of sovereign evidence in active legal proceedings. This is an immediate `CASE_ELEVATED` trigger and a potential Bond of Honour infraction for any practitioner who was aware of the Bond Court matter and did not update the policy.

**Question B-02b (8 marks).** Describe the steps to remediate both non-compliance items. State who must authorise each step and in what sequence the steps must occur.

**Model answer.** Remediation is performed in two phases, with the `bond_court_override` failure addressed first as it is the more urgent sovereign risk. Phase one — `bond_court_override` remediation. (1) Open `CASE_ELEVATED` immediately; no authorisation is required for this step — it is the practitioner's obligation. Record: `CASE_ELEVATED opened | corridor: KN-COR-BOND-007 | reason: bond_court_override=false on active Bond Court matter | opened_at: <timestamp>`. (2) Notify the Sovereign Auditor in writing, providing the corridor reference, the Bond Court matter reference, and the policy extract. (3) The Sovereign Auditor issues a co-authorisation token. (4) Submit the policy update: `PATCH /v1/proof-retention/policy?asset_class=TOKENISED_BOND&corridor_ref=KN-COR-BOND-007` with `{"bond_court_override": true}` and the Sovereign Auditor co-signature header. (5) Confirm `bond_court_override=true` is active and record the Sovereign Auditor's authorisation reference. (6) Notify the Bond Court case handler of the gap period and the remediation. Phase two — overdue rotation remediation. (1) Initiate the full `ProofRetentionPolicy` re-attestation process for `TOKENISED_BOND`. This requires Lead Faculty authorisation at the Academy layer and Sovereign Auditor sign-off at the operational layer. (2) Compile an evidence package covering all operations on the `TOKENISED_BOND` asset class during the 18-day gap period. (3) Submit the re-attestation dossier with gap-period evidence to the Board of Examiners via the Academy Registrar. (4) Until re-attestation completes, all new `TOKENISED_BOND` proof artefacts carry `policy_review_pending=true` and may not be asserted as fully policy-compliant.

**Question B-02c (8 marks).** Draft the corridor operational log entry for the discovery of these two items and describe the minimum evidence package the practitioner must assemble within 24 hours of discovery.

**Model answer.** Corridor operational log entry: `2025-04-19T10:32:00Z | KN-COR-BOND-007 | POLICY_NON_COMPLIANCE — two items identified | (1) ProofRetentionPolicy TOKENISED_BOND overdue 18 days: last_rotation=2023-04-01, due=2025-04-01, status=OVERDUE | (2) bond_court_override=false on corridor with active Bond Court matter opened 2025-03-15 — critical compliance breach | CASE_ELEVATED opened: [case-reference] | Sovereign Auditor notified | Bond Court case handler notified | remediation phase 1 in progress | persona: <handle>`. Within 24 hours the minimum evidence package must contain: (1) A copy of the policy extract as it appeared at discovery, showing `retention_days=2555`, `bond_court_override=false`, `last_rotation=2023-04-01`, and `next_due=2025-04-01`. (2) A copy of the Bond Court matter record showing `opened_at=2025-03-15` and the corridor reference. (3) A timestamped timeline confirming the sequence: Bond Court matter opened (2025-03-15) → rotation due date (2025-04-01) → discovery date (2025-04-19). (4) The `CASE_ELEVATED` record with its assigned case reference number. (5) The Sovereign Auditor's written acknowledgement of notification. (6) A root-cause statement explaining why `bond_court_override` was not updated when the Bond Court matter was opened and why the rotation was not performed by its due date. The root-cause statement is a Bond of Honour obligation; it must be accurate and must not minimise the severity of the gap.

---

### Scenario B-03 — ForensicReplayKit Discrepancy Report (22 marks)

**Context.** The Sovereign Auditor has notified you of a `ForensicReplayKit` discrepancy report for corridor `KN-COR-SETTLE-003`. The report reads:

```
FORENSIC_REPLAY_REPORT
Corridor:               KN-COR-SETTLE-003
Root analysed:          root-9a2f
Replay result:          PARTIAL_MATCH
proof_regeneration_rate: 94.7%
gaps_detected:          3
gap_leaf_ids:           [leaf-0041, leaf-0099, leaf-0213]
chain_integrity:        true
witness_quorum:         SATISFIED (4 of 5)
```

The Sovereign Auditor asks you to determine whether the three gap leaves represent a local data issue or a sovereign evidence integrity failure.

**Question B-03a (8 marks).** Describe the diagnostic steps and explain what each step is designed to establish.

**Model answer.** The report shows `chain_integrity=true` and satisfied witness quorum, with `proof_regeneration_rate=94.7%` rather than 100%. This pattern indicates the chain itself is intact but three leaf records cannot be locally reproduced — suggesting a local data issue rather than chain corruption. The practitioner performs the following diagnostic steps, in order. (1) Query local `HashChainLedger` entries for the three gap leaves: `GET /v1/hash-chain/entries?corridor_ref=KN-COR-SETTLE-003&leaf_ids=leaf-0041,leaf-0099,leaf-0213`. This establishes whether the leaves exist locally and what their `anchor_pending` and `anchor_tx_id` states are. (2) For any leaves found locally with `anchor_tx_id=null`, check whether a chain-anchor transaction exists on KoreChain: `GET /v1/double-anchor-proofs/korechain/evidence?leaf_ids=leaf-0041,leaf-0099,leaf-0213`. If KoreChain holds valid anchor records, the gap is a local synchronisation failure between KoreChain and `PostgreSQL (Fabric.Data)`, not a sovereign evidence gap. (3) For any leaves absent from both the local `HashChainLedger` and KoreChain, report to the Sovereign Auditor immediately: an absent anchor record in both systems is an evidence gap with no recovery path through local data. (4) Document the findings for each of the three leaves independently, as they may have different root causes. Each leaf requires its own log entry and escalation decision.

**Question B-03b (8 marks).** Diagnostics reveal: `leaf-0041` has a valid `anchor_tx_id` in KoreChain but `anchor_tx_id=null` in `PostgreSQL (Fabric.Data)`. `leaf-0099` and `leaf-0213` are absent from both systems. Describe the practitioner's escalation decision for each leaf and the specific actions required.

**Model answer.** For `leaf-0041`: the presence of a valid `anchor_tx_id` in KoreChain and `anchor_tx_id=null` in `PostgreSQL (Fabric.Data)` is a synchronisation failure. The chain anchor is valid and sovereign evidence exists; the local persistence layer has not received or applied the update. This falls within the practitioner's corrective mandate. The practitioner submits a synchronisation request: `POST /v1/fabric-data/sync?leaf_id=leaf-0041&source=korechain`. After synchronisation completes, the practitioner confirms `anchor_tx_id` is now populated in `PostgreSQL (Fabric.Data)` and records the full resolution sequence in the corridor operational log, including the synchronisation request timestamp and the confirmation timestamp. For `leaf-0099` and `leaf-0213`: absence from both `PostgreSQL (Fabric.Data)` and KoreChain means no anchor record exists anywhere in the system for these events. This is a sovereign evidence gap: there is no proof that these events were anchored. This is entirely outside the practitioner's corrective mandate. The practitioner must immediately: (1) Inform the Sovereign Auditor with a written brief identifying both leaf identifiers and the diagnostic findings. (2) Flag both leaves as `evidence_gap=true` in the corridor operational log. (3) Suspend all corridor operations that rely on these two leaves as settled or confirmed. (4) Not attempt any form of direct record creation for these leaves; fabricating anchor records is a Bond of Honour infraction. (5) Await Sovereign Auditor direction; if the corridor carries Bond Court matters, the Bond Court case handler must also be notified.

**Question B-03c (6 marks).** After `leaf-0041` synchronisation completes successfully, the Sovereign Auditor requests a `DisputeResolutionPack` for the record associated with `leaf-0041`. Describe the assembly steps and identify which single artefact confirms that the synchronisation gap has been remediated.

**Model answer.** Assembly steps for the `DisputeResolutionPack`: (1) Retrieve the `record_id` associated with `leaf-0041` from `PostgreSQL (Fabric.Data)` and confirm `anchor_pending=false` and `anchor_tx_id` non-null. (2) Retrieve `root-9a2f` and confirm `chain_integrity=true` and witness quorum of 4-of-5. (3) Request Sovereign Auditor re-authorisation for a `ForensicReplayKit` invocation on `leaf-0041` in `root-9a2f`; confirm `verified=true` and `proof_path` non-empty. (4) Retrieve the `HashChainLedger` segment covering a minimum of five entries either side of `leaf-0041`. (5) Retrieve the `AuditBundleEnvelope` for the compaction window containing `root-9a2f`. (6) Retrieve the `WitnessLedger` co-signature entries for `root-9a2f`. Package all six artefacts and deliver via `ProofPortal`, recording the portal retrieval reference in the corridor operational log. The single artefact that confirms the synchronisation gap has been remediated is the `ForensicReplayKit` `InclusionProof` with `verified=true`: it demonstrates that `leaf-0041` can now be reproduced from local data, meaning the synchronisation gap no longer exists and the leaf is sovereign evidence.

---

## Section C — Artefact Inspections (30 marks)

*Three artefact inspections, 10 marks each. For each artefact, identify what is correct, what is wrong or missing, and the complete set of actions the practitioner must take. Answers that state findings without specifying actions receive no more than half the available marks.*

---

### Artefact C-01 — Compaction Schedule Record (10 marks)

The following `AnchorCompactor` schedule record is retrieved at 08:25:30 UTC:

```json
{
  "corridor_ref": "KN-COR-SETTLE-001",
  "compactor_id": "comp-service-01",
  "schedule_cadence_seconds": 300,
  "last_run_at": "2025-04-19T08:15:00Z",
  "last_run_status": "COMPLETED",
  "last_bundle_ref": "bundle-cc4a",
  "records_in_last_run": 143,
  "next_run_scheduled_at": "2025-04-19T08:20:00Z",
  "current_lag_seconds": 47,
  "bundle_lick_signed": false,
  "retention_policy_version": "v3.1"
}
```

**Question.** Identify what is correct, what is wrong, and what the practitioner must do.

**Model answer.** What is correct: `schedule_cadence_seconds=300` matches the 300-second batch SLO. `last_run_status=COMPLETED` indicates the last compaction succeeded. `records_in_last_run=143` is a plausible batch size. `retention_policy_version=v3.1` indicates a versioned, traceable policy is in use. What is wrong: (1) `bundle_lick_signed=false`. This is a critical failure. The `AuditBundleEnvelope` produced by the most recent compaction run (`bundle-cc4a`) has not been LICK-signed. An unsigned bundle is not sovereign evidence and must not under any circumstances be released downstream, delivered to regulators, or included in a `DisputeResolutionPack`. (2) `next_run_scheduled_at=2025-04-19T08:20:00Z` is 5 minutes 30 seconds in the past at the time of retrieval (current time 08:25:30Z). The next run is overdue. Although `current_lag_seconds=47` appears inconsistent with a 5-minute 30-second delay, the `current_lag_seconds` field may report lag within the currently executing run rather than total elapsed time since the scheduled start; the practitioner must query the canonical lag endpoint to obtain a definitive figure. What the practitioner must do: (1) Immediately trigger LICK signing of `bundle-cc4a`: `POST /v1/audit-bundle/sign?bundle_ref=bundle-cc4a`. Wait for confirmation that `bundle_lick_signed=true` before marking the bundle as releasable. Record the signing action in the corridor operational log. (2) Query `GET /v1/anchor-compactor/lag?corridor_ref=KN-COR-SETTLE-001` to obtain the canonical lag. If the canonical lag exceeds 300 seconds from the scheduled start time of `08:20:00Z`, open an SLO breach incident. (3) Record both findings — unsigned bundle and overdue next run — in the corridor operational log with timestamps and the actions taken.

---

### Artefact C-02 — MerkleRoot Anchor Health Report (10 marks)

The following health report covers a 24-hour window for `KN-COR-BOND-007`:

```json
{
  "corridor_ref": "KN-COR-BOND-007",
  "report_window": "2025-04-18T00:00:00Z to 2025-04-19T00:00:00Z",
  "roots_committed": 92,
  "roots_anchored": 89,
  "roots_pending": 3,
  "roots_quorum_satisfied": 91,
  "roots_quorum_deficient": 1,
  "oldest_pending_root_age_seconds": 4320,
  "chain_integrity_check": "PASSED",
  "witness_ledger_entries_24h": 441,
  "average_witnesses_per_root": 4.8
}
```

**Question.** Identify what is correct, what is wrong, and what the practitioner must do.

**Model answer.** What is correct: `chain_integrity_check=PASSED` indicates the `HashChainLedger` back-link chain is intact across the full 24-hour window. `average_witnesses_per_root=4.8` is above the minimum 3-of-5 quorum threshold, indicating healthy overall witness participation. `roots_committed=92` over 24 hours is consistent with the 15-minute `RootCommitSchedule` (theoretical maximum ~96 roots per day; 92 is within normal operational range). What is wrong: (1) `roots_pending=3` with `oldest_pending_root_age_seconds=4320` (72 minutes). Three roots are unanchored. The oldest has been pending for 72 minutes — well beyond the 15-minute commit cadence. These roots are not sovereign evidence. All `InclusionProof` and `ExclusionProof` records associated with these roots are inadmissible until they are anchored. (2) `roots_quorum_deficient=1`. One committed root lacks the minimum 3-of-5 witness quorum. All proof records derived from this root inherit the quorum deficiency and are inadmissible. This quorum-deficient root requires immediate identification and `CASE_ELEVATED`. (3) `roots_anchored=89` against `roots_committed=92`: three roots are unanchored, which is consistent with `roots_pending=3`. However `roots_quorum_satisfied=91` against `roots_committed=92` implies the quorum-deficient root and the pending roots partially overlap; the practitioner must identify whether the quorum-deficient root is also one of the three unanchored roots or a separate issue. What the practitioner must do: (1) Query the three pending roots by identifier and confirm `anchor_tx_id=null`. Open an SLO breach incident for each root pending beyond 90 seconds. The oldest root at 4320 seconds requires immediate Sovereign Auditor escalation; this age far exceeds the practitioner's unilateral corrective window. (2) Identify the quorum-deficient root, flag all its associated proof records, and open `CASE_ELEVATED`. No records from this root may be released downstream. (3) Record all three findings — pending roots, oldest root age, and quorum deficiency — in the corridor operational log with a note confirming the Sovereign Auditor has been notified.

---

### Artefact C-03 — ProofRetentionPolicy Compliance Extract (10 marks)

A compliance extract from `KN-COR-SETTLE-005`, generated at `2025-04-19T11:00:00Z`:

```
ProofRetentionPolicy Compliance Extract
Corridor: KN-COR-SETTLE-005  Generated: 2025-04-19T11:00:00Z

Asset class       Retention   Last rotation  Next due     Bond court  Status
FIAT_TRANSFER     2555 days   2024-01-10     2026-01-10   false       CURRENT
TOKENISED_ASSET   1825 days   2023-11-20     2025-11-20   false       CURRENT
SETTLEMENT_FEE    2555 days   2024-06-01     2026-06-01   false       CURRENT
MARGIN_CALL       2555 days   2023-09-14     2025-09-14   false       OVERDUE (216 days)
```

The corridor is not currently flagged as carrying any Bond Court matter. The corridor processes tokenised assets under ISO 20022.

**Question.** Identify what is correct, what is wrong, and what the practitioner must do.

**Model answer.** What is correct: `FIAT_TRANSFER`, `SETTLEMENT_FEE`, and `MARGIN_CALL` all carry `retention_days=2555` (seven years), which meets the minimum floor. `FIAT_TRANSFER` and `SETTLEMENT_FEE` are current. What is wrong: (1) `TOKENISED_ASSET` carries `retention_days=1825` (five years). This is non-compliant: the minimum is 2555 days under ISO 20022, which explicitly governs tokenised-asset messaging, and corroboratively under Basel Committee and ISO/IEC 27037. No practitioner may approve or apply a `TOKENISED_ASSET` retention policy with `retention_days=1825`. (2) `MARGIN_CALL` is overdue by 216 days. The re-attestation cycle is 24 months; `last_rotation=2023-09-14` gives `next_due=2025-09-14`. At the time of the extract (2025-04-19), the due date is approximately 5 months in the future, which would mean `OVERDUE 216 days` suggests the due date was approximately September 2024 — indicating a two-year rotation from September 2022 may have been the prior policy, and the rotation that was due September 2024 was missed. In either case, the 216-day overdue status is a serious compliance failure requiring immediate action. (3) All four asset classes carry `bond_court_override=false`. While the corridor is not currently carrying a Bond Court matter, the practitioner must document a standing obligation: if a Bond Court matter is opened, all four policies must be updated to `bond_court_override=true` immediately. What the practitioner must do: (1) Flag `TOKENISED_ASSET` as non-compliant immediately. Submit an emergency policy update raising `retention_days` to 2555, requiring Sovereign Auditor co-authorisation. Record the finding and the escalation in the corridor operational log. (2) Initiate the full `MARGIN_CALL` re-attestation process. Compile evidence of all operations on the `MARGIN_CALL` asset class during the 216-day gap. Notify the Sovereign Auditor and the Academy Registrar. All new `MARGIN_CALL` artefacts carry `policy_review_pending=true` until re-attestation completes. (3) Add a standing alert to the corridor health dashboard: any Bond Court matter opening on this corridor triggers immediate `bond_court_override=true` updates for all four asset classes.

---

## Section D — Extended Essay (40 marks)

*One essay question. Answer in continuous prose. Target: 450–650 words. Doctrinal precision and correct regulatory citation are weighted over length. The mark scheme contains four explicit criteria.*

---

### Essay D-01 (40 marks)

**Question.** Describe the practitioner's obligations when the `AnchorCompactor` misses its 300-second SLO batch window three times consecutively. Your answer must address: the sequence of events from first breach to third breach; the evidence the practitioner must record at each stage; the escalation decision points and who holds authority at each stage; and the regulatory obligations that arise from a three-consecutive-breach pattern.

**Mark scheme.**

| Criterion | Description | Marks |
|---|---|---:|
| 1 — Breach sequence and practitioner evidence | Accurately describes first-to-third breach sequence. States what Sentinel does automatically at each stage. States the specific log entries required at each stage. Identifies the 900-second threshold and its effect. | 12 |
| 2 — Escalation authority and mandate boundaries | Correctly identifies who holds authority at each stage. Distinguishes practitioner mandate from actions requiring Sovereign Auditor co-authorisation. Names the specific escalation target at each stage and the mechanism for escalation. | 10 |
| 3 — Regulatory obligations | Names at least three of the five regulatory anchors and explains what each requires in the context of a three-consecutive-breach pattern. Explains the retention and evidence implications for the records held pending during the full breach window. | 10 |
| 4 — Bond of Honour posture | States the practitioner's personal Bond of Honour obligations arising from the three-breach pattern, including the root-cause report obligation, the prohibition on mandate-exceeding self-correction, and the obligation to preserve accurate evidence of all breach events. | 8 |
| **Total** | | **40** |

**Model answer guidance.** A distinction-level answer covers all of the following elements in ordered, doctrinally precise prose.

**First breach.** Sentinel raises `COMPACTION_SLO_BREACH` at elapsed = 300 seconds (the batch SLO). The practitioner acknowledges, records the breach in the corridor operational log with timestamp, run identifier, pending record count, and their persona handle. The compaction consecutive-failure counter increments to one. The practitioner confirms this is not a second or third consecutive failure and confirms `lag_seconds` has not yet reached 900 seconds. Within the practitioner's mandate: the practitioner submits a manual compaction retry via `POST /v1/anchor-compactor/retry`, logging the retry submission. If the retry succeeds within the 300-second window, the practitioner logs the resolution and closes the incident.

**Second breach.** The retry failed or a new run window also fails. Sentinel raises `COMPACTION_SLO_BREACH` again; the consecutive-failure counter increments to two. The practitioner logs the second breach, performs a root-cause assessment, and notifies the Sovereign Auditor of the emerging pattern — this notification is not optional at the second breach; the Sovereign Auditor must be informed of a repeating compaction failure before it becomes an automatic `CASE_ELEVATED`. If the root cause is identifiable and within the practitioner's corrective mandate, the practitioner may attempt a second retry. If the root cause requires configuration-layer or infrastructure-layer access, the practitioner escalates to the Engineer or Architect tier and documents the escalation.

**Third consecutive breach.** At the third consecutive failure, Sentinel automatically raises `CASE_ELEVATED` and transitions all pending records into `anchor_failed` state. At this point the practitioner's unilateral corrective authority is suspended entirely. The practitioner must: record the third breach and the automatic `CASE_ELEVATED` trigger in the corridor operational log; not submit any further compaction retries without explicit Sovereign Auditor direction; notify all downstream systems that records in the breach window are in `anchor_failed` state and are not sovereign evidence; and submit a root-cause report within 24 hours — this is a personal Bond of Honour obligation.

**Escalation authority at each stage.** First breach: practitioner authority. Second breach: practitioner may act but must notify Sovereign Auditor; if root cause requires infrastructure access, escalate to Engineer tier. Third breach: practitioner authority suspended; Sovereign Auditor and Engineer/Architect tier hold authority for compaction and anchor service remediation.

**Regulatory obligations.** ISO 20022 requires compaction bundles (`AuditBundleEnvelope`) to be produced reliably within defined retention windows; three consecutive failures create a bundle production gap that may delay regulatory reporting. Basel Committee requires that capital-adequacy anchor records are produced, quorum-validated, and retainable; records in `anchor_failed` state cannot support prudential reporting until fully remediated. ISO/IEC 27037 requires that the chain-of-custody evidence sequence is unbroken; a compaction failure creates a gap in the bundled evidence sequence. NIST SP 800-107 requires SHA-256 integrity throughout the `HashChainLedger`; records re-submitted after `anchor_failed` remediation must carry verified hash integrity.

**Bond of Honour posture.** The practitioner's Bond of Honour obligations at the three-breach stage are: to produce an accurate, un-minimised root-cause report within 24 hours; to preserve all breach evidence including retry attempt logs, Sentinel alert records, and the consecutive-failure counter history; to refrain from any action — database writes, direct chain operations, manual anchor injection — that exceeds the practitioner's mandate; and to ensure the incoming shift is fully briefed on the open `CASE_ELEVATED` and the records in `anchor_failed` state before the practitioner's shift ends.

---

## Document Control

| Field | Value |
|---|---|
| Document reference | KN-CM-DLT-DAP-P-004 |
| Credential | KN-P-DLT-DAP |
| Track | KoreChain-DLT / Double Anchor & Proofs |
| Tier | Practitioner |
| Total marks | 200 |
| Pass mark | 120 (60%) |
| Distinction mark | 160 (80%) |
| Section B gate | 35 marks (50% of Section B) |
| Time allowed | 3 hours |
| Distribution | Enrolled candidates and credentialled faculty |
| Classification | Sovereign Institutional — Restricted |

*Issued under Bond of Honour.*

---

## Appendix A — Section A Per-Question Assessment Notes (Faculty Use)

*These notes supplement the model answers. They record the most common marking disputes and distinguish a full-mark from a partial-mark answer for each question.*

---

**A-01 assessment note.** Full marks require the candidate to state the SLO value (90 seconds) and to specify that the re-submission uses the original `idempotency_key` — not a new key. A common partial-mark answer omits `idempotency_key` entirely, stating only that the record is re-submitted. A common zero-mark answer confuses the write SLO with the batch compaction SLO (300 seconds). The word "anchor confirmation" in the question is a deliberate signal that the answer concerns the chain anchor, not the database write.

---

**A-02 assessment note.** Full marks require the module name (`KoreChain`) and the SLO value (300 seconds). A partial-mark answer names `AnchorCompactor` correctly but does not name the module, or names the module correctly but omits the SLO. A zero-mark answer names the wrong SLO (e.g. 90 seconds) or the wrong module (e.g. `KoreChain.Validators`). The question asks the candidate to name the module; "KoreChain" alone (without clarifying it is the module) does not receive full module-identification credit.

---

**A-03 assessment note.** Full marks require three elements: (1) the candidate correctly identifies that 950 seconds exceeds the 900-second threshold; (2) the candidate states that Sentinel auto-raises `CASE_ELEVATED` at this threshold; (3) the candidate states that unilateral retry after auto-`CASE_ELEVATED` is outside the practitioner's mandate. A partial-mark answer correctly calculates the threshold but states the practitioner should attempt a retry — this receives no mandate-discipline credit. The threshold calculation (3 × 300 = 900 seconds) need not be shown explicitly but must be used correctly.

---

**A-04 assessment note.** Full marks require correct identification of both `state_code=1` and `state_code=5` with their precise names (ACCEPTED and STUCK). A common partial-mark answer conflates STUCK (5) with REJECTED (0). A zero-mark answer inverts the codes. The question explicitly provides both code values in parentheses; a candidate who states the wrong name for a code provided in the question receives zero marks for that code. The action distinction — routine polling for state_code=1 vs `CASE_ELEVATED` for state_code=5 — is required for full marks.

---

**A-05 assessment note.** Full marks require the module name (`KoreChain.Validators`) and the minimum value (2555 days). The common partial-mark error is to state "seven years" without converting to days. The question asks for `retention_days` (a field name implying a numeric value); an answer of "seven years" without specifying 2555 receives no days-value credit. The three regulatory anchors (ISO 20022, Basel Committee, ISO/IEC 27037) need not all be cited but the answer must indicate the minimum is regulatory, not arbitrary.

---

**A-06 assessment note.** Full marks require: (1) the cadence stated as "every 15 minutes"; (2) the explanation that 45 minutes = three missed windows; (3) the consequence stated as accumulating events that lack a committed `MerkleRoot`. A partial-mark answer that states "the practitioner should wait" without explaining why 45 minutes is a concern receives no sovereign-evidence-discipline credit. The phrase "sovereign evidence concern" in the question signals that the candidate must explain why uncommitted events are not sovereign evidence.

---

**A-07 assessment note.** Full marks require: (1) the independence prohibition stated precisely (the submitter cannot co-sign); (2) the consequence stated as inadmissibility of the root AND all derived proofs. A common partial-mark answer states only that the violation affects the root but does not extend the consequence to derived `InclusionProof` and `ExclusionProof` records. The inheritance of deficiency from root to derived proofs is a core doctrine; its omission is a substantive gap.

---

**A-08 assessment note.** Full marks require a clear statement that the practitioner has no unilateral authority, and a description of the escalation action (document, suspend, escalate to Sovereign Auditor). A common error is to state that the practitioner "can invoke ForensicReplayKit if needed" — this receives zero marks for the mandate-discipline element. The question does not ask the candidate to define ForensicReplayKit; it asks about authority. An answer that focuses on definition without addressing authority is off-target.

---

**A-09 assessment note.** Full marks require: (1) the three elements of a valid `ProofRevocation` (submission via POST endpoint, state_code=3, anchor_tx_id populated); (2) the reason `deleted=true` is insufficient (no KoreChain record, ISO/IEC 27037 chain-of-custody, not admissible). A common partial-mark answer lists only the database-inadequacy reason without mentioning KoreChain or the regulatory obligation. A zero-mark answer states that `deleted=true` is acceptable practice for internal records.

---

**A-10 assessment note.** Full marks require: (1) `HashChainLedger` correctly attributed to `PostgreSQL (Fabric.Data)`; (2) `prev_leaf_hash` explained as a SHA-256 back-link that makes historical modification detectable; (3) a link to RFC 6962 or NIST SP 800-107. A common partial-mark answer explains `prev_leaf_hash` correctly but attributes `HashChainLedger` to the wrong module (e.g. KoreChain). The module attribution is explicitly tested in this question.

---

**A-11 assessment note.** Full marks require: floor (HMAC-SHA256), ceiling (RSA-4096 HSM, FIPS 140-2 Level 3), and a specific scenario requiring the ceiling. A common partial-mark answer states HMAC-SHA256 and RSA-4096 but omits the FIPS 140-2 Level 3 qualifier. The question says "sovereign ceiling"; the ceiling includes the hardware security module and FIPS level requirements. An answer stating merely "RSA-4096" without mentioning HSM receives partial credit only.

---

**A-12 assessment note.** Full marks require: (1) the bundle must be held — not released; (2) wait for the SLO resolution (90 seconds) for pending records; (3) if SLO is missed, exclude the record and document the exclusion — do not release an unanchored record. A common zero-mark answer states the practitioner should release the other 140 records immediately and deal with the three later. The instruction is clear: the bundle as a whole must be held. A practitioner who releases a bundle containing unanchored records — even if most records are anchored — has failed the evidence completeness obligation.

---

**A-13 assessment note.** Full marks require: quorum value (3-of-5), consequence to the root (inadmissible), consequence to derived proofs (inherit the deficiency). A common partial-mark answer states the quorum correctly but says only that the root is "invalid" without explaining that all derived proof records are also affected. The practitioner action (`CASE_ELEVATED`) is required for full marks.

---

**A-14 assessment note.** Full marks require: the specific entitlement string format including `<corridor_ref>:p`, the verification endpoint, and the consequence of skipping (non-sovereign receipt that must be revoked). A common error is to state the entitlement check is a "best practice" rather than a mandatory pre-condition. Under the sovereignty model, no operation without verified entitlement produces sovereign evidence — this is an absolute rule, not a guideline.

---

**A-15 assessment note.** Any four of the six artefact types receive full artefact-list credit. The six types are: `DoubleAnchorReceipt`; `MerkleRoot`; `InclusionProof`; `HashChainLedger` segment; `AuditBundleEnvelope`; `WitnessLedger` co-signatures. An answer that lists `ExclusionProof` instead of `InclusionProof` receives credit for that slot. An answer that lists only three artefact types receives partial credit. The question also tests the definition of `DisputeResolutionPack`; an answer that lists four artefacts but does not define the pack's purpose does not receive the definition credit.

---

**A-16 assessment note.** Full marks require a general principle (mandate boundary) plus a specific example that is operationally precise. Acceptable examples include: forced root commit requiring Sovereign Auditor co-authorisation; ForensicReplayKit invocation; quorum-deficient root remediation. An example that is correct in principle but imprecisely described (e.g. "anything to do with the chain") does not receive the specificity credit. The question asks for "one concrete operational example" — vague examples receive partial marks.

---

**A-17 assessment note.** Full marks require: the measurement description (elapsed since last successful run against the next scheduled window), the 900-second threshold, and at least two regulatory anchors with their retention-obligation context. A common partial-mark answer names one regulatory anchor (ISO 20022) but omits the chain-of-custody obligation (ISO/IEC 27037). The field name `compaction_lag_seconds` must be defined in terms of the schedule, not as "time since last run" in isolation — the lag is meaningful only relative to the next scheduled window.

---

**A-18 assessment note.** Full marks require all five closure-check elements. A common partial-mark answer covers items (1) and (2) — record completeness and anchor confirmation — but omits items (4) and (5) — `CASE_ELEVATED` closure and the downstream non-delivery obligation. The question asks for the complete checklist; listing three of five items receives proportional partial credit. The downstream non-delivery obligation is frequently omitted; this is a critical safety item — a practitioner who closed an incident while downstream systems had already received unanchored evidence has a more serious obligation to resolve.

---

**A-19 assessment note.** Full marks require: `WitnessLedger` attributed to `PostgreSQL (Fabric.Data)`, the content described (co-signature with persona handle and timestamp), and the chain-of-custody argument for `ProofPortal`. A common error is to state that direct database retrieval is "inconvenient" rather than inadmissible. The answer must use the language of ISO/IEC 27037 chain-of-custody; an answer that describes only a "best practice" rather than an admissibility requirement receives partial credit.

---

**A-20 assessment note.** Full marks require: (1) identifying `bond_court_override=false` as the primary compliance breach (not the `retention_days=2555`, which meets the floor); (2) naming the Bond Court retention obligation (indefinite retention); (3) opening `CASE_ELEVATED`; (4) requesting emergency policy update with Sovereign Auditor co-authorisation. A common error is to flag `retention_days=2555` as non-compliant when it is in fact compliant — the non-compliance is solely in the `bond_court_override` dimension. This question is designed to test discriminant reading of the policy record.

---

## Appendix B — Candidate Preparation Checklist

*Candidates should satisfy every item on this checklist before sitting the mock examination or the live assessment.*

**Concept recall (oral drill with a study partner)**

- State all six sovereign pillars in order, from memory, without prompting.
- Name and define all fifteen named concepts, identifying the module each belongs to.
- State all five state codes (0, 1, 3, 5 and their names: REJECTED, ACCEPTED, CANCELLED, STUCK).
- State both SLO values (90 seconds single-record, 300 seconds batch compaction) and all threshold multiples.
- Name all five regulatory anchors and state the primary obligation each imposes.
- State the `ChainWitness` quorum requirement (3-of-5) and the independence rule.
- Describe the LICK floor and sovereign ceiling with full technical specifications.
- State the minimum `retention_days` value for standard corridors and for Bond Court corridors.
- Describe the three-consecutive-breach sequence from first alert to auto-`CASE_ELEVATED`.
- Name the two endpoints that require Sovereign Auditor co-authorisation.

**Operational practice (lab runbook exercises)**

- Complete Lab L-04 (anchor health check and SLO monitoring) without reference notes.
- Complete Lab L-07 (compaction schedule verification) to the point of identifying a simulated lag breach.
- Complete Lab L-10 (ProofRetentionPolicy compliance audit) on a corridor with at least one non-compliant entry.
- Draft two corridor operational log entries from memory, one for a successful SLO breach resolution and one for a `CASE_ELEVATED` trigger.
- Construct a minimal `DisputeResolutionPack` from a supplied set of raw corridor data.

**Written practice (essay technique)**

- Write the Section D essay prompt from memory, mark it against the four-criterion scheme, and identify any criterion that scores below half.
- Practise writing under time pressure: Section A should be completed in under 50 minutes.
- Review at least three past Section B scenarios and verify that your model answers include specific log-entry wording, not general descriptions.

---

## Appendix C — Section B and C Marking Calibration Reference

*For faculty use. These notes summarise the most important discriminators between mark bands in Section B and C.*

**Section B — Mark band discriminators**

| Mark band | Descriptor |
|---|---|
| 85–100% of available marks | Answer names specific API endpoints, state codes, and regulatory anchors by their correct identifiers. Log-entry wording is precise and includes all required fields. Escalation decisions are correct and the authority hierarchy is named accurately. |
| 65–84% | Answer covers the main operational steps correctly but omits one or two specific endpoint names, or states a log-entry requirement in general terms rather than with specific field content. Regulatory anchors are cited but without precision on the obligation each imposes. |
| 45–64% | Answer demonstrates awareness of the relevant concepts but applies them imprecisely. Common issues: wrong module attribution, wrong SLO value, states "escalate to management" rather than identifying Sovereign Auditor specifically, omits the downstream non-delivery obligation. |
| 25–44% | Answer contains some correct doctrine but shows substantive gaps. Commonly: mentions `CASE_ELEVATED` without knowing the trigger condition, states `bond_court_override` without knowing what it controls, describes a `DisputeResolutionPack` by listing fewer than three artefacts. |
| 0–24% | Answer is largely incorrect, fabricates state codes, inverts module attributions, or states that the practitioner can invoke `ForensicReplayKit` unilaterally. |

**Section C — Common identification errors**

The three most common errors across Section C inspections:

1. Candidates identify unsigned bundles as a "warning" rather than a "critical failure". An unsigned `AuditBundleEnvelope` is never releasable; this is not a warning condition.
2. Candidates fail to connect a pending root's age to the 15-minute commit cadence, treating any pending root as routine. A root pending beyond one missed commit window (15 minutes) is an SLO concern; a root pending beyond 45 minutes requires Sovereign Auditor escalation.
3. Candidates identify a non-compliant `retention_days` value but do not state that Sovereign Auditor co-authorisation is required for the remediation. The self-correction error is common; candidates must demonstrate knowledge of the co-authorisation requirement.

---

*End of mock examination document.*

---

## Appendix D — Section D Extended Mark Scheme

*Faculty must apply all four criteria independently. A candidate who scores well on criteria 1 and 2 but omits all regulatory anchors (criterion 3) cannot compensate through length.*

### Criterion 1 — Breach sequence and practitioner evidence (12 marks)

| Band | Description | Marks |
|---|---|---:|
| Full (10–12) | States all three breach stages correctly. Names the 900-second threshold and states its effect (auto-`CASE_ELEVATED`, `anchor_failed` state). States specific log-entry requirements at each stage including timestamp, run identifier, persona handle. Correctly identifies what Sentinel does automatically vs what the practitioner does. | 10–12 |
| Good (7–9) | Covers first-to-third breach in order with most elements correct. May omit one log-entry field or may not state what Sentinel does automatically at the third breach. | 7–9 |
| Partial (4–6) | Describes the breach sequence at a general level but does not distinguish Sentinel's automatic actions from practitioner obligations. Log-entry requirements not described. | 4–6 |
| Weak (0–3) | Confuses the stages, states the wrong threshold, or conflates `CASE_ELEVATED` with a manual escalation rather than an automatic trigger. | 0–3 |

### Criterion 2 — Escalation authority and mandate boundaries (10 marks)

| Band | Description | Marks |
|---|---|---:|
| Full (8–10) | Correctly attributes authority at each of the three breach stages. Names Sovereign Auditor as the correct escalation target at stage 2 and stage 3. Names Engineer/Architect tier for infrastructure-level root causes. States that practitioner authority is suspended after auto-`CASE_ELEVATED`. | 8–10 |
| Good (5–7) | Names Sovereign Auditor correctly at stage 3 but may attribute stage 2 incorrectly, or may not distinguish practitioner mandate from Engineer-tier mandate for infrastructure causes. | 5–7 |
| Partial (2–4) | States "escalate" without naming the specific target, or conflates the Sovereign Auditor with line management. Does not state that practitioner authority is suspended. | 2–4 |
| Weak (0–1) | States the practitioner retains full authority throughout, or does not mention escalation at all. | 0–1 |

### Criterion 3 — Regulatory obligations (10 marks)

| Band | Description | Marks |
|---|---|---:|
| Full (8–10) | Names at least three regulatory anchors by their correct identifiers (ISO 20022, Basel Committee, ISO/IEC 27037, NIST SP 800-107, RFC 6962). For each anchor cited, states the specific obligation relevant to a three-breach compaction failure — not a generic description. Explains the retention implication for records in `anchor_failed` state. | 8–10 |
| Good (5–7) | Names two anchors correctly with their obligations. May omit the retention implication for pending records. | 5–7 |
| Partial (2–4) | Names one anchor correctly or names anchors without specifying their obligations in this context. | 2–4 |
| Weak (0–1) | Does not cite any regulatory anchor, or fabricates anchor names. | 0–1 |

### Criterion 4 — Bond of Honour posture (8 marks)

| Band | Description | Marks |
|---|---|---:|
| Full (7–8) | States the root-cause report obligation (24 hours, personal obligation). States the prohibition on mandate-exceeding self-correction. States the obligation to preserve accurate evidence. States the handover obligation to the incoming shift if `CASE_ELEVATED` remains open. | 7–8 |
| Good (4–6) | Covers the root-cause report and the prohibition on mandate-exceeding action but omits the evidence-preservation or handover elements. | 4–6 |
| Partial (2–3) | References "Bond of Honour" without specifying any of the four obligations. | 2–3 |
| Weak (0–1) | Does not address Bond of Honour obligations or states the practitioner is not personally responsible for root-cause reporting. | 0–1 |

---

## Appendix E — Time Management Guidance for Candidates

*This guidance is read aloud by the invigilator at the start of the examination.*

The examination runs for three hours. The time allocations in §3.1 are guidance, not constraints; you may redistribute time if you finish a section early. However, experience from prior sittings shows that Section B consistently takes candidates longer than expected. Budget at minimum 70 minutes for Section B and do not sacrifice Section B time to extend Section A.

Section A is marked for precision. An answer that is correct in direction but imprecise in value (e.g. stating "a few weeks" instead of "2555 days") does not receive full marks. Invest in precision even at the cost of brevity.

Section B model answers that list general principles without naming specific endpoints, state codes, or regulatory anchors score in the 45–64% band regardless of length. Write specific, operational answers.

Section C requires you to identify findings and state actions. An answer that only identifies findings without stating actions receives no more than 5 marks out of 10.

Section D is marked on four criteria. Review the criteria before you write. A long answer that covers only criteria 1 and 2 is unlikely to score above 25 marks (62% of 40). Ensure all four criteria are represented.

---

*End of appendices. Total document.*

---

## Appendix F — Glossary of Examination Terms

The following terms appear throughout this examination. Candidates must know all definitions precisely.

| Term | Definition |
|---|---|
| `anchor_pending` | Boolean field on a `DoubleAnchorReceipt` record. `true` indicates the chain anchor transaction has not yet been confirmed. Records with `anchor_pending=true` are not sovereign evidence. |
| `anchor_tx_id` | The chain transaction identifier confirming the anchor is committed to KoreChain. Null until the anchor is confirmed. Must be non-null for a record to be sovereign evidence. |
| `compaction_lag_seconds` | Elapsed seconds since the `AnchorCompactor` last completed a successful compaction run relative to its next scheduled window. Threshold 900 seconds triggers `CASE_ELEVATED`. |
| `bond_court_override` | Boolean field on a `ProofRetentionPolicy`. When `true`, the retention period is effectively indefinite. Must be `true` on all corridors carrying active Bond Court matters. |
| `idempotency_key` | A client-generated unique identifier submitted with an anchor operation. Ensures that network retries of the same operation do not create duplicate anchor records. Must not be regenerated on retry. |
| `CASE_ELEVATED` | A sovereign operational alert status indicating an issue that has exceeded the practitioner's corrective mandate. Requires Sovereign Auditor direction before further action. |
| `ProofPortal` | The `KoreChain` interface through which all proof retrievals must be made. Every retrieval creates an immutable audit-log entry. Direct database retrieval bypasses this audit trail. |
| `WitnessLedger` | The `PostgreSQL (Fabric.Data)` component recording every `ChainWitness` co-signature per `MerkleRoot`. Quorum: 3-of-5 independent co-signers. |
| `ForensicReplayKit` | Sovereign Auditor-authorised tool for regenerating proof records from archived anchor data. Practitioners cannot invoke it unilaterally. |
| `AuditBundleEnvelope` | The compacted, LICK-signed package produced by `AnchorCompactor`. Must be LICK-signed before release. Not sovereign evidence until signed. |

---

*This examination document is a Kore Nation Academy sovereign instrument. All rights reserved. Document reference KN-CM-DLT-DAP-P-004.*

---

## Appendix G — Regulatory Anchor Quick Reference

| Anchor | Full title | Primary obligation in this track |
|---|---|---|
| ISO 20022 | Universal financial industry message scheme | Minimum 7-year retention for all settlement and payment records; standardised message fields for anchor data. |
| Basel Committee | Basel Committee on Banking Supervision guidance | Independent verification of capital-adequacy anchor records; quorum-validated witnesses required for prudential reporting. |
| NIST SP 800-107 | Recommendation for Applications Using Approved Hash Algorithms | SHA-256 integrity throughout HashChainLedger; hash algorithm selection governs LICK floor requirement. |
| RFC 6962 | Certificate Transparency | Unbroken append-only back-link chain; any gap in prev_leaf_hash linkage constitutes a transparency violation. |
| ISO/IEC 27037 | Guidelines for identification, collection, acquisition and preservation of digital evidence | Chain-of-custody for all proof artefacts; ProofPortal audit-log requirement; ProofRetentionPolicy must be attested without interruption. |
