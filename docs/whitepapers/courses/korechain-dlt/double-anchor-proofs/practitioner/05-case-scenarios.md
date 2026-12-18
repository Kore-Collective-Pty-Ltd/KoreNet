---
document_ref: KN-CM-DLT-DAP-P-005
credential: KN-P-DLT-DAP
track: KoreChain-DLT / Double Anchor & Proofs
tier: Practitioner
type: Case Scenarios
---

# KoreChain-DLT — Double Anchor & Proofs Practitioner
# Case Scenarios

## 1. Abstract

This document provides the case scenario library for the KoreChain-DLT Double Anchor & Proofs Practitioner credential (`KN-P-DLT-DAP`). Ten active cases (C-01 through C-10) are used in facilitated panel sessions and written assessments. Ten self-study cases (C-11 through C-20) are provided for independent revision and are not assessed directly. All cases are set at Practitioner tier: they test operational judgment, escalation calibration, evidence discipline, and the ability to apply the six sovereign pillars under realistic corridor-operating conditions.

## 2. Sovereign Pillars

1. Atomic double-anchor — DB write and chain anchor as one receipt.
2. Merkle root construction and witness retention.
3. Inclusion/exclusion proof production and verification.
4. Proof retention, rotation, and revocation.
5. Evidence must survive Board, regulator, and sovereign-auditor scrutiny.
6. Audit-chain integrity under institutional review.

## 3. How to Use This Document

**Active cases (C-01 through C-10)** are used as follows.

In panel sessions, the panel chair reads the scenario to the candidate and then poses the panel questions. The candidate responds orally. The panel marks against the rubric and records marks per criterion. Marks are not disclosed until after all candidates have completed the session. The full model defence path is shared with all candidates at the post-session debrief.

In written assessments, the candidate receives the scenario, regulatory context, and panel questions in writing. Answers are returned in prose. Faculty apply the rubric identically to the oral setting.

**Self-study cases (C-11 through C-20)** are not marked in assessments. They are provided so candidates can practise applying doctrine to new operational situations before the live panel. The model notes indicate the primary doctrine being tested and the key escalation question in each case.

## 4. Rubric — Active Cases

Each active case carries 15 marks distributed across five criteria.

| Criterion | Weight |
|---|---|
| Doctrine accuracy — correct concepts, state codes, and module attributions | 3 marks |
| Operational precision — specific log entries, endpoints, SLO values | 3 marks |
| Escalation judgment — correct identification of mandate boundary | 3 marks |
| Regulatory anchoring — correct citation of governing anchors and obligations | 3 marks |
| Bond of Honour posture — evidence preservation, root-cause accountability | 3 marks |

---

## Active Cases

---

### C-01 — Single SLO Breach: Self-Correct or Escalate

**Scenario.** A practitioner is on shift for corridor `KN-COR-SETTLE-002`. At 11:04 UTC, a `DoubleAnchorReceipt` record submitted at 11:02 UTC is still showing `anchor_pending=true`. The `anchor_tx_id` field is null. The practitioner has not seen any Sentinel alert. The corridor health dashboard shows no current compaction lag.

**Candidate brief.** You are the on-shift practitioner. The record has now been pending for 122 seconds. You must decide whether to act unilaterally, and if so what action to take, or whether to escalate immediately.

**Regulatory context.** ISO 20022 requires that anchored records are produced within defined SLO windows. ISO/IEC 27037 requires that all corrective actions on evidence-producing systems are logged with timestamp, persona handle, and the reason for the action.

**Model defence path.**

The practitioner first confirms the 90-second write SLO has been breached: 122 seconds elapsed since submission. This is a standard first-breach scenario. The practitioner is within mandate to act.

The correct sequence: (1) Record the breach in the corridor operational log with the `record_id`, elapsed time, and persona handle. (2) Resubmit the original operation using the same `idempotency_key` — a new key would create a duplicate anchor record. (3) Monitor for `anchor_tx_id` population within the next 90-second window. (4) If the re-submission also fails to resolve within 90 seconds, open `CASE_ELEVATED` and notify the Sovereign Auditor.

The escalation boundary is the second failure to resolve. A single breach within the 90-second SLO is squarely within the practitioner's mandate. The practitioner does not escalate after a first breach — premature escalation is as much a competency failure as late escalation.

**Evidentiary recording.**

Log entry: `2025-04-01T11:04:02Z | KN-COR-SETTLE-002 | ANCHOR_SLO_BREACH | record_id: [id] | submitted: 11:02:00Z | elapsed: 122s | anchor_pending=true | anchor_tx_id=null | re-submission queued | idempotency_key: [original_key] | persona: <handle>`.

**Panel questions.**

1. What is the precise SLO value, and at what elapsed time did the breach occur relative to that value?
2. Why must the original `idempotency_key` be used rather than a new one?
3. At what point, and under what conditions, must the practitioner escalate rather than retry again?

**Rubric notes.** Common error: candidate states the practitioner should immediately notify the Sovereign Auditor on first breach. This is incorrect; Sovereign Auditor notification is required at the second consecutive failure. Correct escalation calibration is the primary competency being tested in this case.

---

### C-02 — Health-Check Gap Found Mid-Shift

**Scenario.** At 14:30 UTC, a practitioner performs the routine end-of-morning health check on corridor `KN-COR-BOND-004`. The health-check command returns the following partial output:

```
corridor_ref:        KN-COR-BOND-004
chain_integrity:     false
witness_quorum_rate: 0.94
oldest_pending_root: 72 minutes
compaction_lag:      0 seconds
lick_compliance:     true
```

**Candidate brief.** The corridor was signed off as clean at the 09:00 health check. You must determine what each anomaly means, which require immediate action, and whether any exceed your corrective mandate.

**Regulatory context.** RFC 6962 requires an unbroken append-only back-link chain; `chain_integrity=false` constitutes a direct violation. ISO/IEC 27037 requires immediate documentation of any evidence chain integrity failure.

**Model defence path.**

`chain_integrity=false` is the most critical finding. It means the `HashChainLedger` back-link chain has a detectable integrity break. This is not a practitioner-correctable issue: the practitioner immediately suspends all corridor operations, records the finding, and escalates to the Sovereign Auditor. No new proof records may be derived from this corridor until `chain_integrity=true` is confirmed.

`oldest_pending_root: 72 minutes` is the second critical finding. A root pending for 72 minutes has missed at least four 15-minute commit windows. The practitioner identifies the affected root's `root_id` and records it. The pending root itself falls under the `chain_integrity=false` investigation; the Sovereign Auditor will direct its remediation.

`witness_quorum_rate: 0.94` indicates that over the reporting window, 6% of roots did not achieve the 3-of-5 quorum. The practitioner identifies which roots are quorum-deficient and records their identifiers.

`compaction_lag: 0 seconds` and `lick_compliance: true` are correct. The practitioner records them as satisfactory.

**Evidentiary recording.**

Log entry: `2025-04-01T14:30:15Z | KN-COR-BOND-004 | HEALTH_CHECK_ANOMALY — multiple findings | (1) chain_integrity=false — CRITICAL | (2) oldest_pending_root 72min | (3) quorum_rate=0.94 | corridor operations suspended | Sovereign Auditor notified | persona: <handle>`.

**Panel questions.**

1. What does `chain_integrity=false` mean operationally, and which RFC governs this finding?
2. Which of the four anomalous findings exceed the practitioner's corrective mandate, and why?
3. How should the practitioner record this health check in the corridor operational log?

**Rubric notes.** Candidates who attempt to self-correct `chain_integrity=false` — for example by querying the database directly to find the break — have committed a mandate breach. This case tests whether the candidate correctly identifies the escalation boundary. `witness_quorum_rate=0.94` is often incorrectly assessed as satisfactory because the average is above 0.6; the correct analysis requires identifying the specific quorum-deficient roots.

---

### C-03 — Two Consecutive Compaction Failures

**Scenario.** A practitioner on corridor `KN-COR-SETTLE-007` has manually retried a compaction run at 10:20 UTC following the first 300-second SLO breach at 10:17 UTC. The retry completes at 10:25 UTC. At 10:32 UTC, Sentinel raises a second `COMPACTION_SLO_BREACH` for the next scheduled run. The practitioner checks `compaction_lag_seconds=340`.

**Candidate brief.** This is the second consecutive compaction failure. You must decide on your next actions, including whether and how to escalate, and what evidence you must record.

**Regulatory context.** ISO 20022 requires reliable compaction operations within defined windows. Basel Committee requires that capital-adequacy records reach `anchor_confirmed` state within defined SLO windows to support prudential reporting.

**Model defence path.**

At the second consecutive failure, the practitioner faces a heightened obligation. The 340-second lag is above the 300-second SLO but well below the 900-second threshold; auto-`CASE_ELEVATED` has not been triggered. The practitioner may attempt a second retry, but must simultaneously:

(1) Notify the Sovereign Auditor of the two-breach pattern in writing. This is not optional at the second breach: a pattern of consecutive failures is a regulated concern requiring Sovereign Auditor awareness even without auto-`CASE_ELEVATED`. (2) Perform a root-cause assessment. If the root cause is identifiable and within the practitioner's mandate to correct (transient queue congestion, network blip), the practitioner corrects it and proceeds. If the root cause requires infrastructure-layer access (service configuration, scheduler issue), the practitioner must escalate to the Engineer tier. (3) Prepare the corridor handover brief with a specific note that one more consecutive failure triggers auto-`CASE_ELEVATED`.

The practitioner must not assume the second retry will succeed and take no further action. Two consecutive failures require active pattern recognition and notification.

**Evidentiary recording.**

Log entry: `2025-04-01T10:32:05Z | KN-COR-SETTLE-007 | COMPACTION_SLO_BREACH (second consecutive) | lag=340s | threshold=900s | consecutive-failure count: 2 of 3 | Sovereign Auditor notification sent | root-cause assessment in progress | second retry submitted | persona: <handle>`.

**Panel questions.**

1. At what point does the consecutive-failure counter trigger auto-`CASE_ELEVATED`, and what effect does that have on pending records?
2. What must the practitioner notify the Sovereign Auditor about at the second breach, and why is this notification mandatory rather than discretionary?
3. If the root cause is identified as a scheduler configuration error, what is the correct escalation path?

**Rubric notes.** Candidates who treat the second breach as identical to the first — submit a retry, record it, move on — are demonstrating insufficient escalation calibration. The Sovereign Auditor notification obligation at the second breach is specific and must be stated. Candidates who escalate to the Sovereign Auditor after the first breach are also penalised for premature escalation.

---

### C-04 — Corridor Entitlement Gap Discovered Post-Operation

**Scenario.** A practitioner has submitted an anchor operation on corridor `KN-COR-SETTLE-009` and received a `DoubleAnchorReceipt` with `state_code=1` and `anchor_pending=true`. Fifteen minutes later, a routine entitlement review reveals that the practitioner's persona handle was not granted `entitlement:double-anchor-proofs:KN-COR-SETTLE-009:p` at the time of submission. The entitlement was provisioned three minutes after submission.

**Candidate brief.** You are the practitioner who submitted the operation. You discover the entitlement gap. You must determine whether the `DoubleAnchorReceipt` is valid sovereign evidence and what actions are required.

**Regulatory context.** ISO/IEC 27037 requires that all evidence-producing operations are authorised at the time of their execution. An operation performed without valid entitlement cannot be retroactively authorised.

**Model defence path.**

The `DoubleAnchorReceipt` produced by an unentitled operation is not sovereign evidence regardless of its `anchor_tx_id` status. The entitlement must be valid at submission time; retroactive provisioning three minutes later does not cure the deficiency.

The practitioner must: (1) Immediately suspend any downstream use of this `DoubleAnchorReceipt` as sovereign evidence. (2) Record the finding in the corridor operational log with the submission timestamp, the entitlement-check result, and the entitlement-provisioning timestamp demonstrating the three-minute gap. (3) Submit a `ProofRevocation` for the receipt: `POST /v1/proof-revocation` with `revocation_reason="operation_submitted_without_valid_entitlement"`. (4) Notify the Sovereign Auditor of the unauthorised operation. (5) Once entitlement is confirmed active, re-submit the operation with the active entitlement using a new `idempotency_key` (this is a fresh operation, not a retry).

The practitioner does not attempt to "backdate" the entitlement or ask the entitlement administrator to adjust the provisioning timestamp. Such an action would be a Bond of Honour infraction.

**Evidentiary recording.**

Log entry: `2025-04-01T11:45:00Z | KN-COR-SETTLE-009 | ENTITLEMENT_GAP_DISCOVERED | receipt_id: [id] | submitted: 11:30:00Z | entitlement_provisioned: 11:33:00Z | gap: 3 minutes | receipt is NOT sovereign evidence | ProofRevocation submitted | Sovereign Auditor notified | persona: <handle>`.

**Panel questions.**

1. Can the entitlement gap be cured by the retroactive provisioning? Justify your answer by reference to sovereign doctrine and ISO/IEC 27037.
2. What is the correct procedure for handling the existing `DoubleAnchorReceipt`?
3. How should the practitioner proceed to produce a valid sovereign receipt for the same underlying operation?

**Rubric notes.** The most common error is to state that the `DoubleAnchorReceipt` is valid because the anchor completed successfully. The anchor completion is irrelevant to entitlement; an unentitled operation that successfully anchors produces an inadmissible receipt. The distinction between "the chain accepted it" and "it is sovereign evidence" is the core competency tested.

---

### C-05 — ProofRetentionPolicy Rotation Overdue: Discovery During Audit

**Scenario.** During a quarterly internal audit of corridor `KN-COR-INVEST-001`, the lead auditor identifies that the `EQUITY_SETTLEMENT` asset class has `last_rotation=2022-11-15` and `next_due=2024-11-15`. The current date is 2025-04-19. The rotation is 155 days overdue. The policy currently has `retention_days=2555` and `bond_court_override=false`. The corridor does not carry any Bond Court matters.

**Candidate brief.** You are the on-shift practitioner notified by the auditor. You must assess the compliance status, identify immediate actions, and describe the re-attestation process.

**Regulatory context.** ISO/IEC 27037 requires that retention policies be re-attested on schedule. ISO 20022 requires reliable policy governance for all settlement asset classes.

**Model defence path.**

A 155-day rotation gap on an active settlement corridor is a serious compliance failure. The immediate actions are:

(1) Document the finding in the corridor operational log with full details of the overdue status. (2) Apply `policy_review_pending=true` to all new `EQUITY_SETTLEMENT` proof artefacts until re-attestation completes. (3) Notify the Sovereign Auditor and the Academy Registrar. (4) Compile a gap-period evidence package covering all `EQUITY_SETTLEMENT` operations performed during the 155-day gap period, confirming that each carries a valid `anchor_tx_id` and was produced under the then-current (if overdue) policy. (5) Initiate the full re-attestation process: policy review, regulatory alignment check, updated policy document, and Sovereign Auditor sign-off.

The practitioner must also investigate why the rotation was missed. A 155-day gap suggests the automatic rotation reminder was not acted on. The root-cause report must address whether this was a process failure, a staffing gap, or a system alert failure.

**Evidentiary recording.**

Log entry: `2025-04-19T09:15:00Z | KN-COR-INVEST-001 | POLICY_ROTATION_OVERDUE | asset_class: EQUITY_SETTLEMENT | last_rotation: 2022-11-15 | due: 2024-11-15 | overdue: 155 days | policy_review_pending=true applied | Sovereign Auditor and Registrar notified | re-attestation initiated | persona: <handle>`.

**Panel questions.**

1. What is the compliance consequence for `EQUITY_SETTLEMENT` proof artefacts produced during the 155-day gap period?
2. What is the minimum evidence package required for the re-attestation dossier?
3. If the rotation had been missed because of a staffing gap rather than a system error, what Bond of Honour obligations arise?

**Rubric notes.** Candidates who state that the existing `retention_days=2555` makes the gap "low risk" are demonstrating incorrect prioritisation. The compliance obligation is for timely re-attestation on the schedule, not merely for maintaining the correct `retention_days` value at some point. The re-attestation is mandatory regardless of the fact that the policy value itself is compliant.

---

### C-06 — SLO Breach Response: High-Volume Settlement Window

**Scenario.** At 15:00 UTC on a settlement day, `AnchorCompactor` fails to complete its scheduled compaction run on corridor `KN-COR-SETTLE-001`. Sentinel raises `COMPACTION_SLO_BREACH` with 312 records pending. The `compaction_lag_seconds` is 420. The cause is identified as queue saturation during a high-volume settlement window: 847 transactions were submitted in the preceding five minutes.

**Candidate brief.** The lag is 420 seconds — above the 300-second SLO but below the 900-second auto-`CASE_ELEVATED` threshold. You are the on-shift practitioner. You must decide how to respond given the volume context, and whether this situation requires any different handling from a standard single-breach scenario.

**Regulatory context.** ISO 20022 SLO obligations apply regardless of volume conditions. Basel Committee requires that high-volume settlement periods do not degrade the sovereignty of anchor records.

**Model defence path.**

The volume context does not change the practitioner's obligations. A breach is a breach regardless of cause; the SLO does not carry a "high-volume exception". The practitioner records the breach with the identified cause and initiates the standard response: (1) Record in the corridor operational log with the volume context documented as a contributing factor. (2) Submit a compaction retry. (3) Monitor `compaction_lag_seconds` continuously; if it reaches 600 seconds (two SLO windows), notify the Sovereign Auditor proactively — not at 900 seconds (three windows) when auto-`CASE_ELEVATED` fires, but at 600 seconds to allow for managed escalation before automatic action.

The volume context is relevant to the root-cause analysis and the risk assessment for the incoming shift: if a high-volume window is expected to recur, the practitioner should flag this to the Engineer tier for compaction capacity review. However, volume does not reduce the practitioner's immediate obligations.

The 312 pending records are not sovereign evidence until anchored. No downstream system should be notified of these records as settled until each carries `anchor_tx_id` populated.

**Evidentiary recording.**

Log entry: `2025-04-01T15:00:45Z | KN-COR-SETTLE-001 | COMPACTION_SLO_BREACH | lag=420s | pending_records=312 | cause: queue_saturation_high_volume_window | transactions_in_5min=847 | compaction retry submitted | downstream notification held | persona: <handle>`.

**Panel questions.**

1. Does the high-volume cause change any of the practitioner's immediate obligations? Justify your answer.
2. At what lag threshold should the practitioner proactively notify the Sovereign Auditor, and why not wait for the auto-`CASE_ELEVATED` threshold?
3. What must the practitioner communicate to the incoming shift regarding the 312 pending records?

**Rubric notes.** Candidates who argue that the volume context provides grounds for a different SLO standard are confusing root-cause explanation with SLO exemption. The SLO is absolute; the volume context informs the root-cause report and the capacity-review recommendation, not the SLO compliance assessment.

---

### C-07 — ChainWitness Quorum Near-Miss with Suspected Conflict of Interest

**Scenario.** A practitioner reviewing the `WitnessLedger` for `MerkleRoot root-4c7e` finds the following co-signers: Witness-A, Witness-B, Witness-C, and Witness-D. All four co-signatures are present, giving a quorum of 4-of-5. However, the practitioner recognises that Witness-D's persona handle is the same entity that submitted the anchor operation that produced `root-4c7e`.

**Candidate brief.** You must assess whether `root-4c7e` satisfies the independence requirement, what the consequence is, and what actions are required.

**Regulatory context.** The KoreChain independence requirement prohibits the anchor submitter from co-signing as a `ChainWitness` for the same root. Self-attestation is a sovereignty breach regardless of the numerical quorum level.

**Model defence path.**

`root-4c7e` has a self-attestation violation. Even though four co-signers are present (numerically satisfying the 3-of-5 quorum), Witness-D's co-signature is invalid because they submitted the anchor. The effective quorum is 3 valid, independent co-signatures: Witness-A, Witness-B, Witness-C. This is the minimum compliant quorum of 3-of-5 — but the presence of the invalid co-signature introduces a sovereignty question that requires documentation.

The practitioner must: (1) Record the finding in the corridor operational log. (2) Flag `root-4c7e` as having a `witness_independence_violation=true`. (3) Verify that the remaining three independent co-signatures (Witness-A, Witness-B, Witness-C) are all valid and that none of them are also the anchor submitter or related entities. (4) Notify the Sovereign Auditor. The Sovereign Auditor must determine whether the root can be treated as quorum-compliant with three valid co-signatures, or whether it must be re-attested with a fourth independent witness. (5) Suspend derivation of new `InclusionProof` and `ExclusionProof` records from `root-4c7e` until the Sovereign Auditor rules.

**Evidentiary recording.**

Log entry: `2025-04-01T13:22:00Z | KN-COR-SETTLE-003 | WITNESS_INDEPENDENCE_VIOLATION | root_id: root-4c7e | Witness-D identified as anchor submitter | effective_valid_quorum: 3 (Witness-A, Witness-B, Witness-C) | root flagged as witness_independence_violation=true | derivation suspended | Sovereign Auditor notified | persona: <handle>`.

**Panel questions.**

1. Is `root-4c7e` sovereign evidence? Justify your answer by reference to the quorum requirement and the independence rule.
2. What is the role of the Sovereign Auditor in resolving this situation, and what options are available?
3. If the Sovereign Auditor rules that three valid independent co-signatures are sufficient in this case, what documentation must be retained?

**Rubric notes.** The numerical quorum question (4-of-5 vs 3-of-5) is a deliberate distractor. Candidates who state `root-4c7e` is quorum-compliant because four co-signers are present have failed to apply the independence rule. The independence rule is not subordinate to the numerical quorum; a self-attesting co-signature is counted as zero, not one.

---

### C-08 — ProofRevocation Procedural Question: Incorrect Method Proposed

**Scenario.** A junior practitioner asks their senior colleague (the candidate) to review their proposed procedure for cancelling an erroneous `DoubleAnchorReceipt` record on corridor `KN-COR-SETTLE-004`. The proposed procedure is: "Set `state_code=0` in the database for the record, then set `deleted=true` and record the cancellation reason in an internal notes field."

**Candidate brief.** You are the senior practitioner reviewing this proposal. You must assess whether it is correct, and if not, describe the correct procedure and explain why the proposed procedure is insufficient.

**Regulatory context.** ISO/IEC 27037 requires an unbroken chain of custody for evidence cancellations. A valid `ProofRevocation` must itself be anchored on KoreChain to be admissible as a cancellation event.

**Model defence path.**

The proposed procedure is entirely incorrect. It has three critical failures: (1) Setting `state_code=0` (REJECTED) directly in the database bypasses the KoreChain anchor layer. A direct database state change does not create a sovereign revocation record; it is operationally invisible to the chain. (2) Setting `deleted=true` is not a recognised cancellation procedure in the sovereign operating model; this field has no admission value for regulatory or Bond Court purposes. (3) An internal notes field is not sovereign evidence; it does not satisfy ISO/IEC 27037's chain-of-custody requirement.

The correct procedure: (1) Submit `POST /v1/proof-revocation` with the `record_id` and a specific `revocation_reason`. (2) Wait for the system to transition the record to `state_code=3` (CANCELLED). (3) Confirm `anchor_tx_id` is populated on the revocation record — the revocation must itself be anchored. (4) Record the complete revocation sequence in the corridor operational log. A revocation without a populated `anchor_tx_id` is not complete.

**Evidentiary recording.**

Log entry after completed revocation: `2025-04-01T10:05:00Z | KN-COR-SETTLE-004 | PROOF_REVOCATION_SUBMITTED | record_id: [id] | reason: erroneous_submission | ProofRevocation submitted via POST /v1/proof-revocation | awaiting state_code=3 and anchor_tx_id | persona: <handle>`.

**Panel questions.**

1. Identify each failure in the junior practitioner's proposed procedure and state the correct alternative for each.
2. What is the minimum evidence that must exist in the `ProofRevocation` record for it to be admissible as a cancellation event?
3. If the junior practitioner had already executed their proposed procedure before the review, what must the senior practitioner do?

**Rubric notes.** Candidates should identify all three failures in the proposed procedure. Missing any one of them (database bypass, `deleted=true` inadequacy, internal-notes inadmissibility) receives a deduction from the doctrine-accuracy criterion. The remediation question (what to do if it was already executed) tests whether the candidate understands that a database-only deletion creates an evidence gap that cannot be self-corrected by the practitioner.

---

### C-09 — ForensicReplayKit Alert: Partial Match in Routine Health Report

**Scenario.** The Sovereign Auditor sends a `ForensicReplayKit` partial-match report for corridor `KN-COR-BOND-003`. The report shows `proof_regeneration_rate=97.2%`, `gaps_detected=2`, `chain_integrity=true`, and `witness_quorum=SATISFIED`. The Sovereign Auditor asks the practitioner to investigate the two gap leaves before the next scheduled remediation session.

**Candidate brief.** You are the practitioner asked to investigate. The Sovereign Auditor has authorised you to query system state but has not yet authorised a ForensicReplayKit invocation. You must determine whether the two gaps are local data issues or sovereign evidence gaps.

**Regulatory context.** ISO/IEC 27037 requires that any chain integrity investigation is logged with full provenance. The practitioner's investigation mandate is limited to read-only diagnostic queries; write operations require Sovereign Auditor direction.

**Model defence path.**

The practitioner first queries the local `HashChainLedger` for each gap leaf identifier. If a leaf is present locally with `anchor_tx_id=null`, this is a KoreChain-to-PostgreSQL synchronisation failure — the chain anchor may exist on KoreChain even though the local database has not recorded it. The practitioner then queries the KoreChain evidence endpoint for the leaf: if a valid `anchor_tx_id` is found on KoreChain, the gap is local and the practitioner submits a synchronisation request.

If a leaf is absent from both local PostgreSQL and KoreChain, it is a sovereign evidence gap. The practitioner must not attempt any write operation to fill this gap. The finding is reported to the Sovereign Auditor with the leaf identifier and the diagnostic findings, and the Sovereign Auditor directs the remediation.

The practitioner documents both investigations — regardless of outcome — in the corridor operational log with timestamps and the system state found at each query. The investigation log is itself a sovereign evidence record.

**Evidentiary recording.**

Log entry: `2025-04-01T09:45:00Z | KN-COR-BOND-003 | FORENSIC_REPLAY_GAP_INVESTIGATION | gap_leaves: [leaf-id-1, leaf-id-2] | querying local HashChainLedger and KoreChain per Sovereign Auditor instruction | write operations suspended pending SA direction | persona: <handle>`.

**Panel questions.**

1. What is the practitioner's authority scope in this investigation? What can they do, and what must they escalate?
2. What diagnostic query sequence should the practitioner follow for each gap leaf?
3. If both gap leaves are found to be absent from both systems, what is the practitioner's immediate obligation?

**Rubric notes.** The key competency is understanding that the investigation is read-only until the Sovereign Auditor authorises write operations. Candidates who propose submitting synchronisation requests before confirming the leaf exists on KoreChain are acting without adequate diagnostic evidence. Candidates who propose invoking ForensicReplayKit without Sovereign Auditor authorisation are demonstrating a mandate breach.

---

### C-10 — AnchorCompactor Configuration Drift

**Scenario.** During a routine operational review, a practitioner discovers that the `schedule_cadence_seconds` for corridor `KN-COR-SETTLE-008`'s `AnchorCompactor` configuration reads 600 seconds rather than the standard 300 seconds. A review of the change log shows the value was changed by an automated deployment script 12 days ago. No change-management record exists for this change.

**Candidate brief.** The compactor has been running on a 600-second (10-minute) cadence for 12 days rather than the standard 300-second (5-minute) cadence. You must assess the compliance impact, the evidence implications for the 12-day period, and the corrective path.

**Regulatory context.** ISO 20022 and ISO/IEC 27037 require that compaction cadence is maintained at the documented operational standard. A change to compaction cadence without change-management authorisation is an undocumented operational change.

**Model defence path.**

The configuration drift has three implications:

First, the SLO profile for the 12-day period is incorrect. All compaction runs with a `schedule_cadence_seconds=600` have an effective SLO of 600 seconds, not 300. Any run that completed within 600 seconds was not technically in breach under the actual (drifted) schedule — but it was operating outside the documented sovereign standard. The `AuditBundleEnvelope` records produced during this period must be reviewed for compliance statements that may have asserted the standard 300-second SLO.

Second, the change was made by an automated deployment script without change-management authorisation. This is an undocumented operational change to a sovereign infrastructure component. The practitioner must open a formal incident, identify the deployment event, and escalate to the Sovereign Auditor and the Engineer tier.

Third, the remediation requires restoring the standard `schedule_cadence_seconds=300`. This configuration change requires formal change-management authorisation before it is applied; the practitioner cannot make the correction unilaterally.

**Evidentiary recording.**

Log entry: `2025-04-19T10:30:00Z | KN-COR-SETTLE-008 | CONFIG_DRIFT_DISCOVERED | component: AnchorCompactor | field: schedule_cadence_seconds | drifted_value: 600 | standard_value: 300 | change_date: ~2025-04-07 | change_source: automated_deployment_script | no change-management record found | formal incident opened | Sovereign Auditor and Engineer tier notified | persona: <handle>`.

**Panel questions.**

1. What are the evidence implications for `AuditBundleEnvelope` records produced during the 12-day drift period?
2. Who must authorise the configuration correction, and why cannot the practitioner apply it unilaterally?
3. What root-cause obligations does the practitioner have regarding the automated deployment script?

**Rubric notes.** Candidates who state the practitioner should immediately restore the standard configuration are demonstrating insufficient understanding of change-management requirements for sovereign infrastructure. The configuration correction is itself a sovereign infrastructure change; it requires the same governance as any planned change. The "fix it now" instinct is understandable but wrong.

---

## Self-Study Cases

*The following ten cases are for independent revision. Candidates should work through each case without reference notes, then compare their reasoning with the key questions and model notes provided.*

---

### C-11 — Proof Record State Sequence Anomaly

**Scenario.** A practitioner observes a `DoubleAnchorReceipt` with `state_code=3` (CANCELLED) and `anchor_tx_id=null`.

**Key questions.** Is this state combination valid? What sovereign obligation has been violated? What must the practitioner do?

**Model notes.** `state_code=3` (CANCELLED) with `anchor_tx_id=null` is an invalid state combination. A valid `ProofRevocation` requires `state_code=3` AND a populated `anchor_tx_id`. A CANCELLED record without an `anchor_tx_id` means the revocation was not anchored on KoreChain — it is an incomplete revocation and does not satisfy ISO/IEC 27037 chain-of-custody. The practitioner escalates to the Sovereign Auditor to direct completion of the revocation anchoring.

---

### C-12 — Re-Attestation Request During Active Bond Court Matter

**Scenario.** A `ProofRetentionPolicy` rotation is due for an asset class on a corridor with an active Bond Court matter. The policy currently has `bond_court_override=true`.

**Key questions.** Can the rotation proceed normally? What special obligations apply when re-attesting a policy on a corridor with an active Bond Court matter?

**Model notes.** The rotation can proceed, but the updated policy must maintain `bond_court_override=true`. The re-attestation dossier must be reviewed by the Bond Court case handler (not just the Sovereign Auditor) to ensure the new policy does not reduce the effective retention period applicable to Bond Court proceedings. The 24-month re-attestation cycle applies normally, but the `bond_court_override` dimension must be preserved in every rotation.

---

### C-13 — Forced Root Commit Request Without Sovereign Auditor Co-Signature

**Scenario.** A practitioner receives an urgent request from a department head to submit `POST /v1/root-commit/force` to release blocked downstream settlement.

**Key questions.** What must the practitioner's response be? What does the endpoint require? What is the Bond of Honour obligation?

**Model notes.** The practitioner must decline the request as stated. `POST /v1/root-commit/force` requires a Sovereign Auditor co-signature header; the endpoint will reject any submission without it. The practitioner's obligation is to explain this to the department head, offer to request Sovereign Auditor authorisation through the correct channel, and document the request and the response in the corridor operational log. Submitting the request without co-authorisation — even knowing it will be rejected — may constitute a mandate breach if done deliberately to test the system's controls.

---

### C-14 — Compaction Bundle Delivered Before LICK Signing

**Scenario.** A counterparty confirms receipt of an `AuditBundleEnvelope` that the practitioner later discovers carried `bundle_lick_signed=false` at the time of delivery.

**Key questions.** What is the sovereign status of the delivered bundle? What is the practitioner's immediate obligation? What regulatory breach has occurred?

**Model notes.** The delivered bundle is not sovereign evidence. The counterparty has received an unsigned package. The practitioner must immediately notify the counterparty that the delivered bundle is not compliant sovereign evidence and must not be used for settlement, regulatory reporting, or legal proceedings. The practitioner opens a formal incident, triggers LICK signing of the bundle, and coordinates with the counterparty for re-delivery of the signed bundle. ISO/IEC 27037 and the LICK sovereign signing obligation both require that the signed bundle replace the unsigned one in the counterparty's records, with a documented re-delivery timestamp.

---

### C-15 — HashChainLedger Gap Spanning Three Days

**Scenario.** An internal audit identifies a three-day gap in `HashChainLedger` entries for corridor `KN-COR-INVEST-002`, spanning from `2025-01-14` to `2025-01-17`. All events during this period were submitted and processed, but no `HashChainLedger` entries were generated.

**Key questions.** What does a three-day `HashChainLedger` gap mean for events in that window? What is the evidence status of those events? Who must direct remediation?

**Model notes.** Events during the gap period lack chain-linkage in the `HashChainLedger`. Their `prev_leaf_hash` references are broken; they cannot be cryptographically linked to the preceding and following chain segments. RFC 6962 requires an unbroken back-link chain; events with broken linkage are not independently verifiable by an external auditor. The Sovereign Auditor must direct remediation; the practitioner cannot attempt chain reconstruction unilaterally. If this corridor carried Bond Court matters during the gap period, the Bond Court case handler must be notified.

---

### C-16 — Dual-Shift SLO Breach Handover

**Scenario.** An outgoing practitioner did not close a `CASE_ELEVATED` that was raised on their shift. The incoming practitioner discovers it open at the start of their shift with no handover note.

**Key questions.** What is the incoming practitioner's obligation? What are the outgoing practitioner's Bond of Honour obligations? What must the incoming practitioner record?

**Model notes.** The incoming practitioner must first document the state of the open `CASE_ELEVATED` at shift start, noting the absence of a handover note. They then proceed with the case as though they raised it, notifying the Sovereign Auditor that they are now the case custodian. The outgoing practitioner has a Bond of Honour obligation to provide a handover note before ending their shift; failure to do so is a Bond infraction. The incoming practitioner does not abandon the open case because of the handover failure — sovereign evidence obligations attach to the corridor, not to the individual who opened the case.

---

### C-17 — Proof Rotation: Gap in Re-Attestation Cycle Discovered by Regulator

**Scenario.** A regulator's external audit discovers that the `ProofRetentionPolicy` for corridor `KN-COR-SETTLE-003` was not re-attested on schedule 18 months ago. The corridor has operated under the gap policy since then.

**Key questions.** What is the sovereign evidence status of proof artefacts produced during the 18-month gap? What immediate actions are required? Who must be notified?

**Model notes.** All proof artefacts produced during the 18-month gap carry a policy-gap marker for sovereign evidence purposes; they were not produced under a currently attested policy. The Sovereign Auditor and the Academy Registrar must be notified immediately. The regulator's finding itself is a formal notice and must be entered in the corridor operational log. The re-attestation process must be initiated for the gap period, and the regulator must be provided with a remediation timeline. The practitioner's role is to document, escalate, and initiate process — not to self-assess whether the gap is material.

---

### C-18 — ProofPortal Access Log Review: Unexplained Retrieval

**Scenario.** During a routine `ProofPortal` access log review, the practitioner finds a retrieval of a `DisputeResolutionPack` by a persona handle that is not listed in the corridor access register for the period of the retrieval.

**Key questions.** What sovereign concern does an unexplained retrieval raise? What must the practitioner do? What regulatory obligation governs access logging?

**Model notes.** An unexplained retrieval from `ProofPortal` by an unregistered persona handle is a potential unauthorised access event. ISO/IEC 27037 requires that all access to evidence artefacts is authorised and logged. The practitioner must: (1) Record the finding immediately. (2) Not modify the `ProofPortal` access log. (3) Escalate to the Sovereign Auditor with the retrieval log entry, the handle, and the retrieved artefact reference. (4) Preserve the access log as-is; the Sovereign Auditor and potentially the Board must review it in its unmodified state. The practitioner does not investigate the handle's identity independently; that is the Sovereign Auditor's mandate.

---

### C-19 — AnchorCompactor Consecutive Failure Leading to Auto-`CASE_ELEVATED`

**Scenario.** A practitioner is mid-shift when Sentinel fires auto-`CASE_ELEVATED` after three consecutive compaction failures. All pending records enter `anchor_failed` state. The practitioner has never experienced an auto-`CASE_ELEVATED` before.

**Key questions.** What does the practitioner do immediately? What does auto-`CASE_ELEVATED` change about the practitioner's authority? What are the practitioner's obligations before their shift ends?

**Model notes.** The practitioner records the event, confirms the `anchor_failed` state of all pending records, and immediately contacts the Sovereign Auditor. Auto-`CASE_ELEVATED` suspends the practitioner's unilateral corrective authority entirely; no further compaction retries or record operations may be attempted without Sovereign Auditor direction. Before the shift ends, the practitioner must: produce a written root-cause report (personal Bond of Honour obligation), ensure the incoming shift is fully briefed on the open `CASE_ELEVATED`, and confirm no downstream system has received any `anchor_failed` records as sovereign evidence.

---

### C-20 — Bond Court Notification Obligation on Evidence Gap Discovery

**Scenario.** A practitioner discovers during a health check that two records in a corridor supporting an active Bond Court matter have `anchor_tx_id=null` and have been in that state for 48 hours. The records relate to transactions cited in the Bond Court filing.

**Key questions.** Who must be notified? In what sequence? What is the practitioner's obligation regarding Bond Court-specific evidence gaps?

**Model notes.** The notification sequence is: (1) Sovereign Auditor — immediate, because the gap is an evidence integrity concern. (2) Bond Court case handler — within the same hour, because Bond Court proceedings may rely on these specific records. (3) Legal counsel if directed by the Sovereign Auditor. The practitioner must not notify the Bond Court case handler before the Sovereign Auditor, as the Sovereign Auditor must direct the communication with legal proceedings. The two records must be flagged as `evidence_gap=true` in the corridor operational log. No corrective action on the records themselves may be taken without Sovereign Auditor co-authorisation.

---

## Document Control

| Field | Value |
|---|---|
| Document reference | KN-CM-DLT-DAP-P-005 |
| Credential | KN-P-DLT-DAP |
| Track | KoreChain-DLT / Double Anchor & Proofs |
| Tier | Practitioner |
| Active cases | C-01 through C-10 (15 marks each) |
| Self-study cases | C-11 through C-20 |
| Distribution | Enrolled candidates and credentialled faculty |
| Classification | Sovereign Institutional — Restricted |

*Issued under Bond of Honour.*
