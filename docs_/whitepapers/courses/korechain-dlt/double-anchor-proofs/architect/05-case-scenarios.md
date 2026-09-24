# KoreChain-DLT — Double Anchor & Proofs — Architect (KN-X-DLT-DAP) — Case Scenarios

## 1. Abstract

This document contains the case scenario corpus for the KoreChain-DLT Double Anchor & Proofs Architect credential (`KN-X-DLT-DAP`). Cases are the primary vehicle through which Architect-tier candidates demonstrate the sovereign capacity to reason under uncertainty, design under constraint, and defend design decisions before a Board-equivalent panel.

The corpus comprises twenty cases: ten active cases (C-01 through C-10) used in assessed cohort sessions, and ten self-study cases (C-11 through C-20) used for independent preparation. Both sets operate at the same difficulty register; the distinction is assessment context only.

Each active case follows the canonical case structure: Sovereign Context, Candidate Brief, Regulatory Context, Architectural Constraints, Model Defence Path, Evidentiary Recording Requirements, Panel Questions, and Rubric. Self-study cases carry the same fields with the Panel Questions replaced by Reflection Questions.

All cases are set in the sovereign institutional voice. Candidates are addressed as Architects. The panel is addressed as the Board. The Bond of Honour governs all case sessions.

## 2. Active Cases

---

### C-01 — Establishing Proof Infrastructure for a New Regulated Corridor

**Sovereign Context.** KoreNet's Board of Governors has resolved to open a new corridor — `CORRIDOR-REGEN-09` — for settlement of regulated securities between two sovereign zones. The corridor has received regulatory pre-approval on the condition that a compliant double-anchor proof infrastructure is established and ratified before the first settlement event is submitted.

**Candidate Brief.** You are the Architect assigned to design the double-anchor proof infrastructure for `CORRIDOR-REGEN-09`. The corridor carries Basel Committee–classified cryptoassets. Peak throughput is projected at 12,000 events per 15-minute window. Bilateral confirmation is required for all settlement events. Two geographic regions are available; the Board has mandated a 30-minute RTO. You must produce a full architecture package for Board ratification before the corridor opens.

**Regulatory Context.**
- ISO 20022: all settlement messages must conform to the canonical format; proof receipts carry the ISO 20022 reference.
- Basel Committee: Elevated quorum required; 7-year retention minimum.
- NIST SP 800-107: SHA-256 with domain separation.
- RFC 6962: Merkle tree topology and proof construction.
- ISO/IEC 27037: forensic integrity of all proof records.

**Architectural Constraints.**
1. Topology must support 12,000 events per 15-minute window within the write-path SLO.
2. `ChainWitness` quorum must be Elevated (3-of-5 minimum).
3. `AnchorCompactor` must be configured to meet the compaction SLO at peak throughput.
4. `ForensicReplayKit` must be deployed outside the primary failure domain.
5. `ProofRetentionPolicy` must specify 7 years minimum for all asset classes.
6. All design decisions must be documented as ADRs submitted to the ADR Registry before the corridor opens.

**Model Defence Path.** The Architect presents the following design: Topology D (saga pattern) for bilateral confirmation events; Topology C (async queue) for reporting events. `ChainWitness` quorum configured at 3-of-5 with three witnesses in Region A and two in Region B; a note is included that a Region A total failure drops to 2-of-5 available, which is below Elevated threshold, requiring a degraded quorum window attestation format approved by the Board. `AnchorCompactor` with a 2-minute run interval and 1,500 batch size at baseline, scale trigger at 3,000. `ForensicReplayKit` deployed in Region B. `ProofRetentionPolicy` set to 7 years for all event classes; hot tier 90 days, warm tier 3 years, cold archive thereafter. Six ADRs submitted to the ADR Registry.

The Architect anticipates the Board's question about the Region A quorum degradation scenario and proactively proposes a contingency: on Region A failure, the quorum automatically downgrades to Standard attestation with an automatic Board notification and a 24-hour window to register a sixth witness or restore Region A. This contingency is documented in ADR-06 and ratified before corridor opening.

**Evidentiary Recording Requirements.**
- Architecture package (topology spec, quorum spec, compactor spec, retention spec).
- Six ADR submissions with `adr_status=PENDING_RATIFICATION`.
- Board approval record for the degraded quorum contingency.
- LICK-signed architecture package hash stored in the `WitnessLedger`.

**Panel Questions.**
1. The corridor's peak throughput increases to 20,000 events per 15-minute window six months after opening. Walk the panel through the architectural changes required and the ADRs that govern them.
2. A counterparty disputes a settlement event that occurred at the moment of the Region A failure. The event's `DoubleAnchorReceipt` is on a `HashChainLedger` row that is in the RPO gap. How is the dispute resolved?
3. The Board's lawyers ask whether an `ExclusionProof` can be produced to demonstrate that a specific instruction was never submitted to `CORRIDOR-REGEN-09`. Design the proof architecture to support this request.

**Rubric.**

| Criterion                                  | Marks | Pass Threshold                              |
|--------------------------------------------|-------|---------------------------------------------|
| Topology selection justified correctly     | 10    | Topology D for bilateral; documented         |
| Quorum configuration meets Basel requirement | 10  | 3-of-5 with correct zone distribution       |
| Degraded quorum scenario addressed         | 10    | Contingency designed and ADR submitted       |
| Compactor capacity plan meets SLO          | 10    | Batch size and interval arithmetically valid |
| ForensicReplayKit DR placement correct     | 5     | Deployed outside primary failure domain      |
| Retention policy complete                  | 5     | 7 years; all tiers specified                 |
| ADR corpus submitted                       | 10    | Minimum 5 ADRs                               |
| **Total**                                  | **60**|                                             |

---

### C-02 — Compliance Architecture Review of an Existing Corridor

**Sovereign Context.** `CORRIDOR-LEGACY-04` has been operating for three years under a proof infrastructure architecture that predates the current sovereign doctrine. The Board has commissioned an Architect-tier compliance review in preparation for the corridor's triennial regulatory renewal.

**Candidate Brief.** You are the Architect conducting the compliance review of `CORRIDOR-LEGACY-04`. You have been provided with the corridor's current architecture documentation. The documentation reveals: (a) the `ChainWitness` quorum is 2-of-3 (Standard); (b) the `AnchorCompactor` batch size is fixed at 500 and is never scaled; (c) the `ProofRetentionPolicy` specifies 5 years; (d) the `ForensicReplayKit` does not exist in the documented architecture; (e) `DoubleAnchorReceipt` records are not LICK-signed. Your review must produce a formal compliance gap report for the Board.

**Regulatory Context.** The corridor carries regulated securities under Basel Committee treatment. All five regulatory anchors apply.

**Model Defence Path.** The Architect produces a structured gap report with five gaps identified, classified by severity:

Gap 1 (Critical): Quorum is Standard (2-of-3) but Basel Committee requires Elevated (3-of-5). Remedy: register two additional witnesses and reconfigure quorum threshold. ADR required.

Gap 2 (Critical): `DoubleAnchorReceipt` records are unsigned. Under LICK invariant and ISO/IEC 27037 forensic integrity obligations, unsigned receipts cannot be presented as evidence. Remedy: implement LICK signing on the receipt issuance path. ADR required.

Gap 3 (Critical): `ForensicReplayKit` is absent. Without the replay toolkit, dispute resolution under the Basel Committee dispute resolution obligation cannot be satisfied. Remedy: deploy `ForensicReplayKit` in both the primary and the secondary region. ADR required.

Gap 4 (Major): `ProofRetentionPolicy` specifies 5 years; Basel Committee requires 7 years. Remedy: extend policy to 7 years; provision cold archive tier. ADR required.

Gap 5 (Major): Fixed compactor batch size of 500 with no scale triggers. The SLO at peak throughput cannot be guaranteed. Remedy: implement scale triggers per ADR-003.

The report concludes with an overall verdict: Rejected for regulatory renewal in its current form. Conditional approval granted pending completion of all Critical remediations and Major remediations within 90 days.

**Panel Questions.**
1. The corridor's operations team argues that signing all receipts will increase the write-path latency beyond the 90-second SLO. How do you respond?
2. The Board asks whether the absence of `ForensicReplayKit` means that all historical receipts are irrecoverable. Assess the actual evidentiary exposure.
3. How does the Architect prioritise the five remediations if the corridor must remain open during the remediation period?

**Rubric.**

| Criterion                                    | Marks | Pass Threshold                          |
|----------------------------------------------|-------|-----------------------------------------|
| All five gaps identified                     | 25    | Minimum 4 of 5; fail below 3            |
| Each gap classified with correct severity    | 10    | At least Critical/Major distinction     |
| Architectural remedy for each gap            | 10    | Specific, not generic                   |
| Evidence artefact for each gap specified     | 10    | Named artefact for each                 |
| Overall verdict reasoned correctly           | 5     | Rejection with conditions per doctrine  |
| **Total**                                    | **60**|                                         |

---

### C-03 — Disaster Recovery Execution for Hash-Chain Break

**Sovereign Context.** During routine overnight maintenance on `CORRIDOR-SETTLE-11`, a database administrator inadvertently deleted 48 hours of `HashChainLedger` rows. The deletion was discovered at 06:00 UTC the following morning. KoreChain anchors for the deleted period are intact. The corridor carries regulated securities; all events in the deleted window have been settled; no disputes are currently open.

**Candidate Brief.** You are the on-call Architect. The deletion is confirmed irreversible at the database layer. You must execute the DR plan for a hash-chain break and restore proof verifiability for all affected events within the declared RTO of 90 minutes.

**Architectural Constraints.**
1. `ForensicReplayKit` is deployed and connected to a live KoreChain reader.
2. The `HashChainLedger` backup from 48 hours prior is intact and recoverable.
3. The `ChainWitness` quorum is Elevated; all five witnesses are online.
4. Peak throughput during the deleted window was 8,000 events per 15-minute window.

**Model Defence Path.** The Architect executes the following procedure:

1. Open Sentinel case immediately; record detection time and the first and last affected `HashChainLedger` row timestamps.
2. Invoke `ForensicReplayKit` against the KoreChain anchors for the deleted window, re-deriving all `HashChainLedger` rows from genesis of the affected period.
3. Validate the re-derived rows: run a full incremental integrity check from the row immediately before the deletion to the row immediately after the deletion. Confirm that the hash chain is continuous.
4. Reinsert the re-derived rows into the `HashChainLedger` at the correct chain position. Confirm that the row IDs match the original IDs recorded in the `DoubleAnchorReceipt` records.
5. Run a post-recovery verification: for a sample of 100 events uniformly distributed across the deleted window, issue `InclusionProof` queries and confirm that all 100 return valid proofs.
6. Declare the corridor as recovered; record the recovery time in the Sentinel case.
7. Produce a post-incident report documenting: cause, timeline, recovery procedure, evidence of verification, and regulatory notification plan.
8. Issue regulatory notifications per the applicable obligation window (ISO/IEC 27037 and Basel Committee notification obligations).

The Architect notes that the re-derivation time for 48 hours of events at 8,000 events per 15 minutes (38,400 events per hour, approximately 92,160 events total) at `ForensicReplayKit` throughput of 200 events per second is approximately 460 seconds (under 8 minutes). The RTO of 90 minutes is therefore achievable.

**Panel Questions.**
1. Two weeks after recovery, a counterparty submits a dispute for a settlement event in the deleted window. Walk through the dispute resolution process.
2. The database administrator who caused the deletion was acting in good faith. What governance controls should be implemented to prevent recurrence?
3. The Basel Committee regulator asks whether the 48-hour deletion constitutes a reportable event. What is your assessment?

**Rubric.**

| Criterion                                         | Marks | Pass Threshold                                   |
|---------------------------------------------------|-------|--------------------------------------------------|
| Sentinel case opened and impact assessment correct | 10   | Correct identification of affected time window   |
| ForensicReplayKit invocation plan correct          | 15   | Correct sequence; replay before restore principle |
| Post-recovery verification method specified        | 10   | Sample verification at minimum                   |
| RTO arithmetic correct                             | 10   | Replay time calculated using correct throughput   |
| Regulatory notification analysis correct           | 10   | Correct anchors identified                        |
| Post-incident report produced                      | 5    | All six fields present                            |
| **Total**                                          | **60**|                                                 |

---

### C-04 — Proof Availability SLO Degradation Investigation

**Sovereign Context.** The observability system for `CORRIDOR-EQUITY-03` has triggered an alert: `ProofPortal` availability has dropped to 99.87% over the previous rolling 72 hours, below the sovereign mandate of 99.95%. The degradation coincides with a quarterly regulatory audit cycle in which the regulator's system is issuing high-volume batch proof queries.

**Candidate Brief.** You are the Architect assigned to investigate the availability degradation, identify the root cause, and design the remediation. The investigation must be completed within 4 hours; the remediation design must be ratified before the next quarterly audit cycle.

**Model Defence Path.** The Architect's investigation proceeds as follows:

Step 1: Query the observability dashboard for `ProofPortal` response latency during the audit window. Result: the 95th-percentile latency for `InclusionProof` queries increased from 1.2 seconds to 45 seconds during the audit window.

Step 2: Identify the query pattern of the regulator's automated system. Result: the system issues 50,000 `InclusionProof` queries in batches of 100 within a 2-hour window, all for events in the previous 12 months.

Step 3: Inspect the `HashChainLedger` query plan for the `InclusionProof` query. Result: the query is performing a full-table scan because the index does not cover the (corridor_id, event_timestamp, event_leaf_hash) compound key required for the audit query pattern.

Root cause: the `ProofPortal` read replicas are using an index optimised for operational queries (event_id lookups) but not for audit queries (time-range scans for a specific corridor). The high-volume audit queries are saturating the replica CPU with full-table scans.

Remediation: add a covering index for the audit query pattern; deploy a separate audit-tier `ProofPortal` replica pool; implement the pre-materialised proof cache populated at compaction time. The remediation is governed by a new ADR referencing Handbook Section 6.3.

**Panel Questions.**
1. The regulator's system cannot be modified to change its query pattern. How does the remediation architecture accommodate this constraint?
2. The covering index requires a schema migration on the `HashChainLedger`. What is the risk to chain integrity during the migration?
3. How does the Architect verify that the remediation has restored the 99.95% availability target before the next audit cycle?

**Rubric.**

| Criterion                                  | Marks | Pass Threshold                            |
|--------------------------------------------|-------|-------------------------------------------|
| Root cause correctly identified            | 20    | Index scan pattern identified             |
| Remediation design architecturally sound  | 20    | Audit-tier replica + pre-materialised cache |
| Chain integrity risk during migration     | 10    | Risk assessed; mitigation described       |
| Verification method specified             | 10    | Synthetic query monitoring method         |
| **Total**                                  | **60**|                                           |

---

### C-05 — ChainWitness Quorum Failure During a Compaction Cycle

**Sovereign Context.** During a compaction cycle on `CORRIDOR-BOND-07`, two of the five registered `ChainWitness` nodes become unreachable simultaneously due to a network partition. The compactor has accumulated 2,400 receipts and is mid-cycle. The quorum threshold is 3-of-5; with two nodes unreachable, only 3 nodes are available, exactly meeting the threshold.

**Candidate Brief.** You are the on-call Architect. The compactor has paused the cycle and is awaiting quorum confirmation. You must assess the situation, decide whether to proceed with the 3-of-5 attestation or defer the compaction, and design the recovery procedure for the unreachable nodes.

**Model Defence Path.** The Architect assesses that 3-of-5 concurrence exactly meets the Elevated quorum threshold and is therefore valid for the `AuditBundleEnvelope`. Proceeding with the 3-of-5 attestation is the correct decision for a corridor under Basel Committee treatment, provided the two unreachable nodes reconnect before the next compaction cycle and co-sign the deferred attestation record.

However, the Architect documents that proceeding at exactly the threshold creates a risk: if a third node becomes unreachable before the cycle completes, the compaction will fail below quorum. The Architect therefore issues a preemptive Sentinel alert and requests that the two unreachable nodes be investigated immediately. The compaction proceeds at 3-of-5 with a Sentinel annotation.

The deferred co-signature protocol requires the two unreachable nodes to, on reconnection, verify the `AuditBundleEnvelope` hash for the missed cycle and co-sign it within 30 minutes of reconnection. The deferred co-signature is appended to the `WitnessLedger` with the reconnection timestamp.

**Panel Questions.**
1. If the two unreachable nodes do not reconnect within 24 hours, what is the regulatory status of the `AuditBundleEnvelope` produced at 3-of-5?
2. The network partition turns out to have been caused by a shared network infrastructure dependency between the two unreachable nodes. What architectural change is required?
3. Design a monitoring alert for the "quorum at threshold" condition that provides earlier warning.

**Rubric.**

| Criterion                                    | Marks | Pass Threshold                                   |
|----------------------------------------------|-------|--------------------------------------------------|
| Decision to proceed at exactly threshold justified | 15 | 3-of-5 = Elevated; correct                    |
| Deferred co-signature protocol designed      | 15    | Protocol steps specified; WitnessLedger record  |
| Infrastructure dependency root cause addressed | 15  | Separation of witness infrastructure required   |
| Monitoring alert design                      | 15    | Alert triggered before threshold; specific      |
| **Total**                                    | **60**|                                                 |

---

### C-06 — ProofRevocation Architecture Decision

**Sovereign Context.** A fraud investigation has determined that a settlement event on `CORRIDOR-FX-02` was submitted using a compromised LICK key. The key compromise has been confirmed to predate the anchor timestamp of the disputed event by approximately 72 hours. The `DoubleAnchorReceipt` for the event is embedded in five `AuditBundleEnvelope` records and has been cited in one regulatory filing.

**Candidate Brief.** You are the Architect assigned to design and execute the `ProofRevocation` for the fraudulent receipt. You must produce the revocation record, update the `WitnessLedger`, notify affected parties, and produce a statement for the regulatory filing.

**Architectural Constraints.**
1. Revocation must preserve the forensic integrity of the original `AuditBundleEnvelope` records.
2. The `ProofPortal` must reflect the revocation status within 60 seconds of the revocation event.
3. The regulatory filing must be amended with a formal revocation notice.
4. A `DisputeResolutionPack` must be produced for the fraud investigation team.

**Model Defence Path.** The revocation record is constructed with the following fields: compromised key handle, confirmation timestamp of key compromise, anchor timestamp of the disputed event, the `DoubleAnchorReceipt` identifier, the revoking authority identifier (the Board-authorised security officer), the revocation reason (key compromise predating anchor), and the LICK signature of the revoking authority under a non-compromised key.

The revocation record is appended to the `WitnessLedger` (not substituted into the receipt or the envelopes). Each `AuditBundleEnvelope` containing the revoked receipt is flagged in the `WitnessLedger` with a revocation reference. `ProofPortal` queries for the revoked receipt return the original `InclusionProof` annotated with the revocation status.

The regulatory filing amendment states: the proof cited in filing reference [X] for event [Y] has been revoked due to confirmed key compromise predating the anchor timestamp. The original anchor is preserved in the chain; the revocation is available in the `WitnessLedger`. A `DisputeResolutionPack` containing the revocation record, the original receipt, and the `ForensicReplayKit` re-derivation output is provided to the fraud investigation team.

**Panel Questions.**
1. The fraud investigation team asks whether the original receipt can be re-issued under a valid key. Assess the architectural and regulatory implications.
2. Three months after the revocation, a second counterparty disputes a settlement that occurred on the same corridor 24 hours after the key compromise was confirmed. How is this dispute processed?
3. Design the key compromise detection architecture that would reduce the detection-to-revocation time.

**Rubric.**

| Criterion                                      | Marks | Pass Threshold                                |
|------------------------------------------------|-------|-----------------------------------------------|
| Revocation record fields complete              | 10    | All required fields present                   |
| WitnessLedger update procedure correct         | 15    | Append semantics; no envelope modification    |
| ProofPortal revocation propagation correct     | 10    | 60-second propagation; annotated response     |
| DisputeResolutionPack composition correct      | 10    | All required elements                         |
| Regulatory filing amendment produced           | 10    | Clear and accurate                            |
| Key compromise detection architecture proposed | 5     | Specific mechanism                            |
| **Total**                                      | **60**|                                               |

---

### C-07 — AnchorCompactor Throughput Planning for a Throughput Surge

**Sovereign Context.** `CORRIDOR-MUNI-05` is forecast to experience a 300% throughput surge over a 48-hour window due to a scheduled sovereign bond settlement event. Current peak throughput is 5,000 events per 15-minute window; the surge will bring peak throughput to 20,000 events per 15-minute window.

**Candidate Brief.** You are the Architect responsible for the throughput surge plan. You must produce an `AnchorCompactor` capacity plan and an ADR for the compactor configuration changes required for the surge window, reverting to the baseline configuration at the end of the surge.

**Model Defence Path.** The Architect computes: baseline batch size 1,000 at 5-minute interval. At 20,000 events per 15 minutes, the queue accumulates at 6,667 events per 5 minutes, exceeding the 1,000 batch size. Scale triggers will fire, but they are not designed for a sustained 4× throughput increase. The surge plan specifies: (a) pre-scale the compactor to batch size 4,000 and interval 3 minutes before the surge window opens (T-60 minutes); (b) set scale triggers at 8,000 (2× batch size) for early compaction; (c) monitor compaction duration and scale batch size up to 6,000 if duration approaches SLO; (d) deploy a dedicated compactor instance to ensure the SLO is met; (e) revert to baseline configuration at T+48 hours.

ADR for the surge configuration follows the canonical four-field format and references ADR-003 as the baseline.

**Panel Questions.**
1. The surge begins 2 hours earlier than forecast. What is the operational procedure?
2. After the surge, the compactor queue depth does not drain immediately. Design the drain procedure.
3. The Board asks whether the `AuditBundleEnvelope` records produced during the surge carry the same evidentiary weight as those produced at baseline. Assess.

**Rubric.**

| Criterion                             | Marks | Pass Threshold                              |
|---------------------------------------|-------|---------------------------------------------|
| Capacity calculation correct          | 15    | 20,000/15 min = correct derivation          |
| Pre-scale procedure specified         | 10    | T-60 pre-scale with correct parameters      |
| Scale triggers configured for surge   | 10    | Trigger levels set for surge-scale          |
| Revert procedure specified            | 10    | T+48 revert with drain confirmation         |
| ADR complete and ratifiable           | 15    | Four-field format; ADR-003 referenced       |
| **Total**                             | **60**|                                             |

---

### C-08 — Cross-Module Integration Failure Diagnosis

**Sovereign Context.** `CORRIDOR-CREDIT-08` is producing `DoubleAnchorReceipt` records with inconsistent `MerkleRoot` values: the root in the receipt does not match the root committed to KoreChain for the same window. The discrepancy was detected by the observability system's consistency check. Approximately 400 receipts in the past 2 hours are affected.

**Candidate Brief.** You are the Architect assigned to diagnose the root cause of the inconsistency. You must identify the failure point in the cross-module integration, design the remediation, and assess the evidentiary status of the 400 affected receipts.

**Model Defence Path.** The Architect diagnoses the failure as a race condition in the Topology B integration: the `KoreChain` anchor is issued before the `HashChainLedger` write has been committed, and a high-load condition is causing the `MerkleRoot` to be computed over an incomplete leaf set. The root is committed to KoreChain before all leaves for the window are present in the `HashChainLedger`, causing the receipt root to differ from the chain root.

Remediation: the `MerkleRoot` computation must be gated on the `HashChainLedger` write commit confirmation. The `KoreChain` anchor must not be issued until all leaves for the window are confirmed in the `HashChainLedger`. This is a topology configuration change requiring an ADR.

The evidentiary status of the 400 affected receipts: they carry a root that does not match the chain commit. They are therefore provisionally invalid. `ForensicReplayKit` is invoked to re-derive the correct root for each affected window and confirm whether the event leaf is present in the correct root. Events whose leaves are present in the chain root are re-issued with a corrected receipt. Events whose leaves are not present in any chain root are escalated to the Board as potentially unanchored events.

**Panel Questions.**
1. The counterparty for 50 of the 400 affected events has already received the original receipts. How is the re-issuance communicated?
2. Design the observability alert that would detect this race condition before it affects 400 receipts.
3. The Board asks whether the race condition affects only Topology B or whether it is a risk for Topology D as well. Assess.

**Rubric.**

| Criterion                              | Marks | Pass Threshold                               |
|----------------------------------------|-------|----------------------------------------------|
| Root cause correctly identified        | 20    | Race condition in leaf accumulation          |
| Remediation technically correct        | 20    | Gate anchor on commit confirmation           |
| Evidentiary status assessed correctly  | 15    | Provisional invalid; re-derivation required  |
| Re-issuance process described          | 5     | Communication plan for counterparties        |
| **Total**                              | **60**|                                              |

---

### C-09 — Regulatory Inspection Preparation

**Sovereign Context.** `CORRIDOR-FI-12` is scheduled for an unannounced regulatory inspection by the Basel Committee supervisory authority within the next 30 days. The inspection will include a live proof audit (the inspector will submit event identifiers and demand inclusion proofs in real time) and a documentation audit (the inspector will request all ADRs and `AuditBundleEnvelope` records for the past 12 months).

**Candidate Brief.** You are the Architect preparing the corridor for the inspection. You must conduct a self-assessment against all five regulatory anchors, confirm that the ADR corpus is complete and up to date, and ensure that the `ProofPortal` can respond to live proof queries within the 30-second SLO.

**Model Defence Path.** The Architect's self-assessment identifies the following preparatory actions:

1. Validate that all `AuditBundleEnvelope` records for the past 12 months are complete, signed, and present in the ADR Registry. Spot-check 10 envelopes using `korecli adr fetch` and confirm their content matches the `WitnessLedger` attestations.
2. Run a full `HashChainLedger` integrity check to confirm there are no chain breaks in the past 12 months.
3. Issue 20 synthetic `InclusionProof` queries against the `ProofPortal` for events distributed uniformly across the past 12 months; confirm all return within 5 seconds.
4. Review the ADR corpus: confirm that every major design decision has a corresponding ADR in `PENDING_RATIFICATION` or `RATIFIED` status. Identify any gaps and produce the missing ADRs before the inspection window.
5. Prepare a `DisputeResolutionPack` template so that during the live proof audit, any challenged event can have a full pack assembled within 90 seconds.
6. Confirm with the `ChainWitness` quorum that all five nodes are online and responsive.

**Panel Questions.**
1. The inspector requests a proof for an event that occurred 6.5 years ago. The event is in the warm tier of the `HashChainLedger`. Walk through the proof retrieval path.
2. The inspector notices that one ADR is in `DRAFT` status rather than `PENDING_RATIFICATION`. What is the correct response?
3. Design a formal inspection-readiness assessment framework that could be run as a quarterly automated check.

**Rubric.**

| Criterion                                   | Marks | Pass Threshold                              |
|---------------------------------------------|-------|---------------------------------------------|
| Self-assessment covers all five anchors     | 15    | Each anchor assessed explicitly             |
| `AuditBundleEnvelope` validation complete   | 10    | Spot-check method described                 |
| `ProofPortal` performance verified          | 10    | Synthetic query method; SLO confirmed       |
| ADR corpus review conducted                 | 10    | Gap identification and closure process      |
| `DisputeResolutionPack` preparation        | 10    | Template; 90-second assembly confirmed      |
| Quorum health confirmed                     | 5     | All nodes confirmed online                  |
| **Total**                                   | **60**|                                             |

---

### C-10 — Architect Ratification of a Colleague's ADR

**Sovereign Context.** A Senior Engineer on `CORRIDOR-DEBT-06` has submitted an ADR proposing to change the `RootCommitSchedule` interval from 15 minutes to 60 minutes, citing lower KoreChain transaction costs. The ADR has been submitted to the ADR Registry in `PENDING_RATIFICATION` status. As the Corridor Architect, you must review the ADR and issue a ratification decision.

**Candidate Brief.** You are the Corridor Architect reviewing the ADR. Your ratification decision carries the weight of sovereign doctrine; if you ratify an ADR that violates sovereign invariants, you bear institutional responsibility. You must produce a formal ratification decision: Ratified, Ratified with Conditions, or Rejected.

**ADR summary provided.** Context: KoreChain transaction costs are a budget concern. Options considered: 30-minute, 45-minute, 60-minute intervals. Decision: 60 minutes. Consequences: lower transaction costs; larger window size.

**Model Defence Path.** The Architect's review finds the following deficiencies:

1. The ADR does not reference ADR-002 (the canonical 15-minute interval and its justification).
2. The Consequences field does not address the impact on the dispute resolution window: a 60-minute interval means a dispute about an event cannot be resolved until the window closes, extending the dispute resolution time from a maximum of 15 minutes to a maximum of 60 minutes. For a Basel Committee–regulated corridor, this breaches the dispute resolution SLO.
3. The Options field does not compare the proposed interval against the sovereign canonical; it compares three non-canonical options against each other.
4. The ADR does not carry the Corridor Architect's sign-off in the pre-submission field.

Ratification decision: **Rejected.** Reasons: (1) interval exceeds the sovereign canonical and would breach the dispute resolution SLO for a Basel Committee corridor; (2) ADR does not address the sovereign canonical interval or justify the deviation; (3) Consequences field incomplete; (4) pre-submission sign-off absent.

The Architect returns the ADR with specific revision instructions and confirms that the cost concern is legitimate but must be addressed through a different mechanism (e.g., compactor batching optimisation) that does not extend the commit interval.

**Panel Questions.**
1. The Senior Engineer challenges the rejection, arguing that no sovereign standard mandates 15 minutes. How does the Architect respond?
2. Propose an alternative cost-reduction mechanism that does not extend the commit interval.
3. What governance control should be implemented to prevent non-canonical ADRs from reaching the Architect ratification stage?

**Rubric.**

| Criterion                                        | Marks | Pass Threshold                             |
|--------------------------------------------------|-------|--------------------------------------------|
| ADR review identifies all four deficiencies      | 20    | Minimum 3 of 4                             |
| Ratification decision is Rejected and justified  | 20    | Correct decision; ADR-002 referenced       |
| Revision instructions specific and actionable    | 10    | Each deficiency has a correction           |
| Alternative cost-reduction mechanism proposed    | 10    | Specific mechanism                         |
| **Total**                                        | **60**|                                            |

---

## 3. Self-Study Cases

*(Abbreviated format. Each self-study case provides a scenario and reflection questions. Candidates produce a written response and review it against the model defence path.)*

---

### C-11 — Designing a Minimal Corridor for a Non-Regulated Asset Class

**Scenario.** A KoreNet subsidiary requests a proof infrastructure for a non-regulated internal asset tracking corridor. The corridor does not carry Basel Committee–classified assets. What is the minimum compliant double-anchor proof infrastructure?

**Reflection Questions.** (1) Which regulatory anchors still apply to a non-regulated corridor? (2) Can the quorum classification be reduced to Minimum (1-of-N)? (3) What is the minimum retention period in the absence of Basel Committee obligations?

---

### C-12 — Upgrading a Standard Corridor to Elevated Quorum

**Scenario.** `CORRIDOR-SME-01` is being reclassified from Standard to Elevated quorum status due to a change in the asset class it carries. What is the upgrade path?

**Reflection Questions.** (1) What infrastructure changes are required to register two additional witnesses? (2) How is the upgrade performed without a compaction pause? (3) What ADR documents the quorum upgrade?

---

### C-13 — HashChainLedger Performance Degradation

**Scenario.** The write-path latency on `CORRIDOR-TRADE-09` has increased to 85 seconds (approaching the SLO of 90 seconds). The `HashChainLedger` has grown to 40 million rows. What architectural changes restore write-path performance?

**Reflection Questions.** (1) What is the impact of row count on the hash-chain append operation? (2) How does partition management reduce write latency? (3) Does archiving warm-tier rows to cold storage affect proof retrieval correctness?

---

### C-14 — ProofPortal Integration with an External Audit System

**Scenario.** An external audit system operated by a counterparty regulator requires direct API access to `CORRIDOR-EQUITY-07`'s `ProofPortal`. Design the integration architecture.

**Reflection Questions.** (1) What authentication mechanism governs external access? (2) How is the external system's query rate limited without degrading proof availability? (3) What data is the external system permitted to access?

---

### C-15 — Compaction SLO Breach Investigation

**Scenario.** The compaction SLO on `CORRIDOR-SETTLE-03` was breached twice in the past week. Each breach lasted approximately 90 seconds before self-resolving. What is the diagnostic and remediation process?

**Reflection Questions.** (1) What observability data is required to diagnose a transient SLO breach? (2) How do the `AnchorCompactor` scale triggers help and what are their limitations? (3) Should the batch size be permanently reduced or is a dynamic adjustment sufficient?

---

### C-16 — Forensic Replay for a Multi-Year Historical Dispute

**Scenario.** A regulator raises a dispute about a settlement event on `CORRIDOR-BOND-02` that occurred 4 years ago. The event's `HashChainLedger` rows are in the cold archive. What is the `ForensicReplayKit` invocation procedure for a cold-archive event?

**Reflection Questions.** (1) How is the cold archive event promoted to warm tier for replay? (2) What is the expected replay duration for a single cold-archive event? (3) Does the cold archive status affect the evidentiary weight of the replay output?

---

### C-17 — ADR Registry Unavailability During a Corridor Incident

**Scenario.** During an active disaster recovery event on `CORRIDOR-FX-05`, the ADR Registry becomes temporarily unavailable. The DR plan requires submitting an incident record to the ADR Registry. How does the Architect proceed?

**Reflection Questions.** (1) What is the fallback mechanism for ADR Registry unavailability? (2) How is the incident record submitted retroactively when the registry recovers? (3) Does the unavailability affect the regulatory notification obligation?

---

### C-18 — Designing a Proof Infrastructure for an ISO 20022 Cross-Border Payment

**Scenario.** A new corridor is being established for cross-border payment instruction flows under ISO 20022. The corridor does not carry securities; it carries payment instructions. What ISO 20022 obligations apply to the proof receipts?

**Reflection Questions.** (1) Which ISO 20022 message types carry the proof reference? (2) How is the ISO 20022 transaction reference embedded in the `DoubleAnchorReceipt`? (3) What proof query types must the `ProofPortal` support for an ISO 20022 payment auditor?

---

### C-19 — ChainWitness Key Rotation

**Scenario.** The LICK key family for one of the five `ChainWitness` nodes on `CORRIDOR-CREDIT-11` is approaching its rotation deadline. Design the key rotation procedure that does not interrupt the compaction cycle.

**Reflection Questions.** (1) What is the LICK key rotation window relative to the expiry date? (2) How is the new key registered in the `WitnessLedger`? (3) How are `AuditBundleEnvelope` records produced with the old key verified after rotation?

---

### C-20 — Full Architecture Review for a Corridor Acquisition

**Scenario.** KoreNet is acquiring the operations of `CORRIDOR-LEGACY-XYZ` from an external operator. The external operator's proof infrastructure does not conform to the sovereign architecture. Design the architecture remediation plan for the acquisition.

**Reflection Questions.** (1) What is the prioritisation framework for remediating a non-conforming acquired corridor? (2) Which gaps can be remediated while the corridor remains open and which require a planned pause? (3) What is the minimum conformance required before the acquired corridor is admitted to KoreNet's sovereign corridor registry?

---

## 3. Case Preparation Notes

### 3.1 How to approach a case session

A case session at Architect tier is structured as a design review before a sovereign panel. The panel is not asking the candidate to recite doctrine; it is assessing whether the candidate can apply doctrine to a novel situation, defend a design decision under challenge, and concede gracefully when a better design is proposed. The following preparation notes describe the canonical approach to each phase of a case session.

**Phase 1: Context absorption (5 minutes).** The candidate reads the Sovereign Context and Candidate Brief carefully. The candidate identifies the regulatory classification of the corridor, the throughput profile, the availability requirements, and any constraints that are unusual. A constraint that is unusual (for example, an RTO that is significantly shorter than the sovereign reference, or a quorum requirement that exceeds the regulatory minimum) is a signal that the case is testing the candidate's ability to reason beyond the standard architecture. The candidate notes each unusual constraint before beginning the design.

**Phase 2: Regulatory anchor mapping (3 minutes).** The candidate maps each requirement to its regulatory anchor. For example, a 7-year retention requirement maps to the Basel Committee obligation; an SHA-256 mandate maps to NIST SP 800-107; a specific proof structure requirement maps to RFC 6962. The candidate does not proceed to design without completing this mapping, because the regulatory anchor determines the minimum design specification. A design that satisfies the functional requirement but violates the regulatory anchor is non-compliant.

**Phase 3: Architecture design (10 minutes).** The candidate produces the design, working through the four topology options, the quorum configuration, the compactor capacity plan, and the DR plan. The candidate notes each design decision and the reason for it. The reason must be traceable to a sovereign pillar, a regulatory anchor, or an SLO. A design decision with no stated reason is not defensible.

**Phase 4: ADR identification (3 minutes).** The candidate identifies which design decisions require ADRs. Every significant design decision requires an ADR; the candidate should be able to name the ADR titles before the session begins. Arriving at a case session without a planned ADR corpus is a preparation failure.

**Phase 5: Panel defence.** The candidate presents the design in continuous formal prose. The panel asks questions from the Panel Questions list and may improvise additional questions. The candidate answers each question directly and concisely. If the candidate does not know an answer, they state this and offer to reason through it from first principles. Bluffing is a Bond infraction.

### 3.2 Regulatory anchor reference for case preparation

| Anchor | Obligation Summary | Triggered By |
|---|---|---|
| ISO 20022 | Message schema compliance at the corridor boundary; ISO 20022 reference in DoubleAnchorReceipt | Any asset tokenisation corridor |
| Basel Committee | Elevated quorum; 7-year retention; separation of duties | Any Basel-classified cryptoasset corridor |
| NIST SP 800-107 | SHA-256 with domain separation; no deprecated hash functions | Any corridor using Merkle proofs |
| RFC 6962 | Binary Merkle tree; RFC 6962 proof path construction | Any corridor using InclusionProof or ExclusionProof |
| ISO/IEC 27037 | Forensic integrity of all proof records; annual cold archive retrieval test | Any corridor with 7-year retention obligation |

### 3.3 Architecture pattern reference for case preparation

| Pattern | Select When | Key Constraint |
|---|---|---|
| Topology A (in-process sync) | Low throughput; no separate chain node | Throughput ceiling at chain write latency |
| Topology B (out-of-process sync) | Separate chain node; moderate throughput | Synchronous inter-process call adds latency |
| Topology C (async queue) | High throughput; provisional receipts acceptable | Provisional receipt state must be tracked |
| Topology D (saga) | High resilience; bilateral confirmation; Basel-classified | Implementation complexity is highest |
| 3-of-5 Elevated quorum | Basel Committee prudential corridors | Zone A failure reduces to threshold margin |
| 4-of-7 Maximum quorum | Sovereign tribunal; cross-border | Governance overhead of 7 witnesses |
| 3-tier storage (hot/warm/cold) | 7-year retention with forensic audit access | Cold retrieval requires ForensicReplayKit |

### 3.4 Common candidate errors in case sessions

| Error | Panel Response | Correct Approach |
|---|---|---|
| Selecting Topology A for a high-throughput Basel corridor | Panel challenges with throughput arithmetic | Apply the throughput ceiling test to Topology A; select Topology C or D |
| Configuring Standard quorum for a Basel-classified corridor | Panel cites Basel Committee Elevated obligation | Upgrade to Elevated (3-of-5 minimum) and note the ADR requirement |
| Omitting the ForensicReplayKit DR placement from the design | Panel asks how a primary-region failure is recovered | State the deployment requirement: outside the primary failure domain |
| Declaring RTO without calculating re-derivation time | Panel asks for arithmetic | State throughput, RPO gap, re-derivation time, and overhead steps |
| Presenting an ADR with missing Consequences field | Panel returns ADR for revision | Use the four-field template in all ADR submissions |
| Stating a retention period of 5 years for a Basel corridor | Panel cites the 7-year minimum obligation | Basel Committee mandates 7-year minimum; update the policy |

---

*End of Case Scenario Corpus*
