# KoreChain-DLT -- Validator Operations -- Architect (KN-X-DLT-VO) -- Case Scenarios

## 1. Abstract

This document contains the case scenario library for the KoreChain-DLT Validator Operations Architect
credential (`KN-X-DLT-VO`, reference `KN-CM-DLT-VO-X-001`). It contains twenty cases: ten active
cases (C-01 through C-10) used in facilitated learning sessions and assessed examinations, and ten
self-study cases (C-11 through C-20) for independent preparation.

At the Architect tier, case scenarios present regulatory, architectural, and evidentiary challenges
that require synthesis across multiple subsystems and multiple regulatory anchors. Each active case
carries a 15-mark rubric. The candidate must not only identify the issue but design the correct
architectural response, cite the precise regulatory basis, and specify the evidence obligations.

The Bond of Honour applies in every case scenario session. Candidates on Bond produce designs and
responses as if they are sovereign Architects making real commitments. The Board reserves the right
to use examination-session case scenario performance as evidence in credential review proceedings.

---

## 2. Sovereign Pillars

1. Genesis pipeline -- stage-gated validator activation.
2. BFT quorum maths and threshold-signature operation.
3. Epoch rotation and key hygiene.
4. Slashing conditions and forfeiture ledger.
5. Validator observability -- DriftScore, QuestLedger.
6. Disaster recovery with deterministic replay.
7. Evidence must survive Board, regulator, and sovereign-auditor scrutiny.

---

## 3. Active Cases

### C-01 -- The Undersized Quorum

**Scenario.** A corridor was deployed 18 months ago with N=5 validators across two fault domains
(3 and 2). The original Architect has since left the organisation. A routine architecture review
reveals that: (a) the threshold of 4 is mathematically correct but (b) loss of Domain 1 (three
validators) leaves only 2 validators, which is below the threshold of 4, meaning single-site-loss
tolerance is not satisfied. The corridor processes 50 transactions per second and has been operating
without incident.

**Candidate brief.** The candidate is the incoming Architect assigned to conduct the review. The
review must: assess the full extent of the non-compliance; design the remediation; specify the
evidence obligations; and produce a Board-ready briefing on the risk that existed during the 18-month
non-compliant operating period.

**Regulatory context.** BIS Principles for Financial Market Infrastructures Principle 17 (Operational
Risk) requires that a financial market infrastructure identify, monitor, and manage its operational
risks and ensure adequate system resilience. The corridor's non-compliance with single-site-loss
tolerance represents an unmitigated Principle 17 risk that must be disclosed to the Board and,
depending on regulatory jurisdiction, to the relevant financial regulator.

**Model defence path.**

1. Confirm the non-compliance: compute âŒˆ2*5/3âŒ‰+1=4; show that Domain 1 loss leaves 2<4.
2. Quantify the risk: any event causing simultaneous unavailability of the three Domain 1 validators
   during the 18-month period would have halted the corridor.
3. Design the remediation: expand to N=7, minimum, with three fault domains (3-2-2 fails; minimum
   must satisfy âŒŠ7/3âŒ‹=2 per domain -- use 2-2-3 placement). For single-site-loss tolerance,
   the largest single domain must hold no more than âŒŠN/3âŒ‹=2 validators. A 3-2-2 placement fails
   because Domain 1 holds 3 > âŒŠ7/3âŒ‹=2. Use 2-3-2 and verify: loss of Domain 2 (3 validators) leaves
   4 < threshold of 5. Still fails. Correct solution: N=10 with five domains (2-2-2-2-2), threshold=7.
   Loss of any single domain leaves 8 >= 7. Satisfied.
4. Specify the activation path: add cold-standby validators via `GenesisPipeline`; activate at the
   next epoch boundary using the two-phase activation pattern.
5. Produce Board briefing: timeline, risk assessment, remediation design, regulatory disclosure
   recommendation.

**Evidentiary recording.** Architecture review report (signed ADR); Board briefing record;
remediation ADR; all records anchored to `KoreChain` within 90-second SLO; retained 7 years.

**Panel questions.**

1. What is the minimum N required for this corridor to satisfy single-site-loss tolerance with three
   fault domains, and how is the maximum domain size determined?
2. Should the Architect recommend regulatory disclosure of the 18-month non-compliant period? Under
   what regulatory anchor?
3. How does the two-phase validator activation pattern ensure that adding new validators does not
   temporarily reduce the live quorum below threshold?

**Rubric (15 marks).**

| Criterion | Marks |
|---|---:|
| Correct identification of non-compliance with mathematical demonstration | 3 |
| Correct remediation design (N, threshold, placement) | 4 |
| Regulatory anchor correctly cited (BIS Principles Principle 17) | 2 |
| Evidence obligations specified (artefacts, SLOs, retention) | 3 |
| Board briefing structure (timeline, risk, disclosure recommendation) | 3 |

---

### C-02 -- The Missing Epoch Key

**Scenario.** At 11:52 UTC on a Thursday, an epoch boundary is approaching at 12:00 UTC. The epoch
key distribution service reports that validators 7, 8, and 9 (of 10) have not acknowledged receipt
of the new epoch's key during the pre-distribution window (which opened at 11:06 UTC). The Architect
receives an alert at 11:52 UTC indicating that the pre-distribution window is closing in 8 minutes
and three validators have not acknowledged.

**Candidate brief.** The Architect must: diagnose the likely cause; determine whether the epoch
boundary should proceed; specify the immediate response; and produce the evidence record for the event.

**Regulatory context.** MAS Notice PSN02 Section 4.3 (Operational Risk Management) requires that key
management procedures are documented and followed, and that any deviation is recorded and reviewed.

**Model defence path.**

1. Immediately query the distribution service for the status of validators 7, 8, 9:
   - Are they online? Is the distribution endpoint reachable?
   - Has the distribution service logged a delivery attempt and a timeout?
2. Assess the options: (a) delay the epoch boundary (requires sovereign authority); (b) proceed with
   7 active validators (threshold=7 exactly, zero fault tolerance); (c) mark validators 7-9 SUSPENDED
   before the boundary and proceed with N=7, threshold=5, which has margin.
3. Recommended action: mark validators 7, 8, 9 SUSPENDED before the boundary. This reduces the live
   set to 7, which meets the minimum sovereign production threshold (N=7, threshold=5) and preserves
   fault tolerance. Proceed with the epoch boundary.
4. Investigate the root cause post-boundary: network segment issue, HSM connectivity, or distribution
   service defect.
5. Reinstate validators 7-9 via the `GenesisPipeline` expedited path once the epoch key is confirmed
   delivered.
6. Produce the incident record anchored to `KoreChain`: distribution failure evidence, suspension
   records, post-reinstatement records.

**Evidentiary recording.** Distribution failure log; suspension event records (state_code transition);
post-reinstatement records; incident report anchored within 90 seconds; retained 7 years.

**Panel questions.**

1. What is the minimum number of acknowledged validators before proceeding with an epoch boundary?
2. How is the suspension of validators 7-9 recorded in the `KoreChain.Validators` data model?
3. Under what condition would delaying the epoch boundary be the correct action instead of marking
   validators SUSPENDED?

**Rubric (15 marks).**

| Criterion | Marks |
|---|---:|
| Correct diagnosis options presented | 2 |
| Correct recommended action (suspend 7-9, proceed with N=7) with reasoning | 4 |
| Distribution failure evidence specified correctly | 3 |
| MAS PSN02 mapping stated correctly | 2 |
| Evidence recording obligations (artefacts, SLOs, retention) | 4 |

---

### C-03 -- The Double-Sign Alert

**Scenario.** At 14:23 UTC, `DoubleSignGuard` on validator node 3 raises a Tier 2 alert: two
conflicting attestations, signed with the same operational key, have been received for block height
18,441. The two attestations differ in the proposed block hash and originate from what appears to be
a network partition that was resolved at 14:22:47 UTC. The corridor has N=10, threshold=7.

**Candidate brief.** The Architect must: determine whether this is a Tier 2 (equivocation) or an
ambiguous event arising from the partition; specify the evidentiary response; determine the slash
event eligibility; and produce the incident record.

**Regulatory context.** ISO/IEC 27035 (Incident management) governs the incident response procedure.
IOSCO Principles Principle 7 (finality certainty) governs the determination of finality for the
affected block.

**Model defence path.**

1. Retrieve the `DoubleSignGuard` evidence package: both conflicting attestations, their block hashes,
   timestamps, and the validator's persona reference.
2. Verify the partition timeline: did the validator broadcast both attestations during a period when
   it could not observe the broader network? If attestations were both produced before the partition
   healed and both are on the same block height but the validator could not have known which fork was
   correct -- this is an ambiguous equivocation arising from network conditions.
3. Check the `CheckpointManifest`: was block 18,441 finalised (i.e., does it appear in a
   `FinalityCertificate`)? If neither fork achieved a `FinalityCertificate`, the event is an
   unresolved fork, not a Tier 3 event. If one fork achieved finality after the partition, the
   validator's losing attestation is equivocation but the finalised fork is intact.
4. Determine slash eligibility: if the validator's operational key signed two conflicting attestations
   for the same height, Tier 2 applies regardless of partition cause. The `BondSlashSchedule` does
   not provide a network-partition exception for equivocation.
5. Produce the `SlashingLedger` entry citing `BondSlashSchedule` version, penalty (5% bonded stake,
   immediate), and evidence reference.
6. Write the ISO/IEC 27035 incident record: timeline, evidence, resolution.

**Evidentiary recording.** `DoubleSignGuard` evidence package; `SlashingLedger` entry; ISO 27035
incident record; all anchored to `KoreChain` within 90 seconds; retained 7 years.

**Panel questions.**

1. Is a network partition a recognised defence against a Tier 2 slash event under the
   `BondSlashSchedule`?
2. What is the `CheckpointManifest` check's relevance to determining whether a Tier 3 event has
   occurred?
3. How does the `QuestLedger` track this event in the observability dashboard?

**Rubric (15 marks).**

| Criterion | Marks |
|---|---:|
| Evidence retrieval steps correctly specified | 3 |
| Correct determination of Tier 2 vs Tier 3 eligibility | 4 |
| `SlashingLedger` entry contents correct | 3 |
| ISO/IEC 27035 incident record structure correct | 3 |
| IOSCO Principles mapping for finality determination | 2 |

---

### C-04 -- The Stale Dossier

**Scenario.** The annual `ValidatorDossier` review cycle reveals that validator node 5's legal entity
dossier was last reviewed 14 months ago. The review deadline was month 12. The validator has been
operating normally throughout the intervening 2 months. MAS Notice PSN02 compliance is under review.

**Candidate brief.** The Architect must: assess the compliance exposure; specify the remediation;
determine whether the validator must be suspended; and produce the regulatory disclosure advice.

**Regulatory context.** MAS Notice PSN02 Section 4.3 (Operational Risk Management) requires that all
validator entities are identified to KYC/KYB standard and that dossiers are reviewed at least annually.

**Model defence path.**

1. Confirm the staleness: 14 months since last review, 2 months past the annual deadline.
2. Assess the compliance exposure: the validator has operated for 2 months without a current dossier,
   which is a MAS PSN02 Section 4.3 breach.
3. Determine suspension: the sovereign suspension rule triggers at T+90 days (3 months) without
   review. At 14 months, the validator is at month 2 of non-compliance (12+2=14). Suspension would
   trigger at month 12+3=15. The Architect has 1 month before automatic suspension.
4. Initiate an expedited dossier review immediately. Document the missed deadline and the expedited
   review as a remediation action.
5. Produce the compliance exposure report for the Board, citing the PSN02 breach period (2 months)
   and the remediation action.
6. Consider regulatory disclosure: depending on corridor jurisdiction and the materiality threshold
   of the PSN02 programme, disclosure of the breach to the relevant regulator may be required. The
   Architect records the disclosure decision with rationale.

**Evidentiary recording.** Staleness detection log; expedited review initiation record; compliance
exposure report; Board notification record; all anchored to `KoreChain` within 90 seconds; retained
7 years.

**Panel questions.**

1. At what point does the sovereign automatic-suspension rule trigger for a validator with a stale dossier?
2. What is the Architect's obligation if the dossier review reveals a material change in the legal
   entity's status (e.g., a change of ultimate beneficial owner)?
3. How is the MAS PSN02 breach period recorded in the `ValidatorDossier` entry?

**Rubric (15 marks).**

| Criterion | Marks |
|---|---:|
| Correct staleness assessment (months elapsed, deadline missed) | 3 |
| Correct suspension timeline (T+90 days rule) | 3 |
| Remediation action correctly specified | 3 |
| MAS PSN02 mapping explicit and correct | 3 |
| Regulatory disclosure decision with rationale | 3 |

---

### C-05 -- The Protocol Upgrade Race

**Scenario.** A protocol upgrade from v2.4 to v2.5 was planned for epoch 441. The feature flag was
deployed at epoch 439. However, at the epoch 441 boundary, three validators (nodes 1, 2, 3) are
confirmed on v2.5 but seven validators (nodes 4 through 10) remain on v2.4. The epoch boundary
proceeds -- the `GenesisPipeline` gate was not armed correctly. The corridor now has validators on
two incompatible protocol versions.

**Candidate brief.** The Architect must: assess the network state; determine the immediate risk;
specify the recovery procedure; and identify the governance failure that permitted the boundary to
proceed with split protocol versions.

**Regulatory context.** SOC 2 Type II CC7.2 (System incident response) governs the immediate
response. BIS Principles Principle 17 (Operational Risk) governs the structural vulnerability.

**Model defence path.**

1. Assess the network state: with validators on two incompatible protocol versions, threshold-signature
   aggregation may fail if the signature scheme is version-specific. Check whether blocks 441-current
   have accumulated âŒˆ2*10/3âŒ‰+1=7 threshold signatures.
2. Immediate risk: if the v2.5 validators refuse to counter-sign v2.4 block proposals (or vice versa),
   the effective quorum is reduced. This is effectively a quorum-insufficiency scenario.
3. Recovery procedure:
   - Pause new block proposals (sovereign authority required).
   - Roll back nodes 1, 2, 3 to v2.4 (if v2.5 is backward-compatible in signature verification).
   - OR advance nodes 4-10 to v2.5 under emergency procedure (faster if packages are pre-staged).
   - Re-arm the `GenesisPipeline` gate correctly.
   - Resume at a clean epoch boundary.
4. Governance failure: the `GenesisPipeline` gate requires threshold-signature governance approval
   before arming. The gate was not armed, meaning the approval threshold was not enforced. This is a
   `GenesisPipeline` configuration failure. An ADR must be produced documenting the failure mode and
   the corrective control.

**Evidentiary recording.** Network state assessment record; recovery procedure log; governance failure
ADR; all anchored to `KoreChain` within 90 seconds; retained 7 years.

**Panel questions.**

1. How does the `GenesisPipeline` feature-flag gate prevent a split-protocol epoch boundary under
   normal operation, and what control failed in this scenario?
2. What is the `SafetyLivenessPair` status during the period when validators are on incompatible
   versions?
3. What evidence must be produced to satisfy SOC 2 Type II CC7.2 for this incident?

**Rubric (15 marks).**

| Criterion | Marks |
|---|---:|
| Correct network state assessment | 3 |
| Correct recovery procedure with named subsystems | 4 |
| Governance failure correctly identified (`GenesisPipeline` gate) | 3 |
| SOC 2 and BIS Principles anchors cited correctly | 2 |
| Evidence recording obligations specified | 3 |

---

### C-06 -- The Anchor SLO Breach

**Scenario.** The compaction watchdog raises a Sentinel alert: 147 records in `KoreChain.Validators`
have `anchor_pending=true` and the oldest record is 23 minutes old. The anchor service is reporting
intermittent connectivity to the `KoreChain` write endpoint. The corridor is live and continuing to
process transactions.

**Candidate brief.** The Architect must: assess the compliance exposure; determine whether to invoke
the sovereign compaction-lag waiver; specify the recovery procedure; and produce the incident record.

**Regulatory context.** The sovereign compaction-lag waiver requires countersignature by the Lead
Faculty or Board of Examiners. ISO/IEC 27035 governs the incident response.

**Model defence path.**

1. Assess the exposure: the 90-second individual write SLO is breached for all 147 records. The
   300-second batch SLO is also breached for records older than 300 seconds. The 15-minute KoreChain
   anchor cadence is breached because the last anchor was 23 minutes ago.
2. Invoke the sovereign compaction-lag waiver: because the anchor service connectivity is impaired
   (a system-level failure), a waiver is appropriate. Contact the Lead Faculty or Board of Examiners
   for countersignature. Record the waiver request and the reasons in a LICK-signed waiver record.
3. Recovery procedure:
   - Diagnose the anchor service connectivity failure (network path, TLS certificate, endpoint health).
   - Restore the anchor service connectivity.
   - Process the backlog of 147 records through the compaction pipeline.
   - Verify all 147 records are anchored within the next 300-second window.
4. Post-recovery: count the records with SLO breach periods; include in the ISO 27035 incident report.
5. Board notification: report the 23-minute cadence breach to the Board. The Board may require
   regulatory disclosure depending on the corridor's regulatory regime.

**Evidentiary recording.** Sentinel alert record; waiver request record; recovery procedure log;
anchor backlog resolution log; ISO 27035 incident report; all anchored once connectivity restored;
retained 7 years.

**Panel questions.**

1. Who must countersign the sovereign compaction-lag waiver, and what must the waiver record contain?
2. How does the Architect distinguish between a temporary anchor connectivity failure and a systemic
   anchor infrastructure failure requiring escalation to the Board?
3. What is the retention obligation for records that experienced an anchor SLO breach?

**Rubric (15 marks).**

| Criterion | Marks |
|---|---:|
| Correct exposure assessment (all three SLO levels) | 3 |
| Correct waiver invocation procedure and authority | 3 |
| Recovery procedure with connectivity diagnosis | 3 |
| ISO/IEC 27035 incident record structure | 3 |
| Board notification requirement identified | 3 |

---

### C-07 -- The ValidatorUptimeSLO Breach

**Scenario.** End-of-epoch analysis for epoch 388 reveals that validator node 8 signed only 94.7%
of blocks during the epoch (SLO is 99.95%). The `DriftScore` for node 8 has been declining over the
past three epochs: epoch 386 (99.91%), epoch 387 (99.88%), epoch 388 (94.7%). The node operator
claims a planned maintenance window accounts for the epoch 388 performance.

**Candidate brief.** The Architect must: determine the Tier 1 slash eligibility; assess whether the
maintenance window claim is valid; specify the observability investigation; and produce the
`SlashingLedger` entry or the waiver record.

**Regulatory context.** `ValidatorUptimeSLO` enforcement aligned with SOC 2 Type II availability
controls. The `BondSlashSchedule` specifies a 2-epoch grace window for Tier 1 (uptime < 99.95%).

**Model defence path.**

1. Determine Tier 1 eligibility: epoch 388 uptime of 94.7% is below 99.95%, so Tier 1 applies.
   The 2-epoch grace window means that the first epoch of breach is within grace; the second epoch
   of continuous breach triggers the penalty. Epochs 386 and 387 were at 99.91% and 99.88% -- both
   also below 99.95%. Therefore, epoch 387 was the first breach, epoch 388 is the second. The
   grace window has been exhausted; Tier 1 applies to epoch 388 and potentially to 387.
2. Maintenance window claim: a planned maintenance window is not a recognised defence under the
   `BondSlashSchedule`. The grace window absorbs routine maintenance. If the operator required a
   maintenance window longer than the grace window accommodates, they should have applied for a
   sovereign-authority maintenance waiver in advance.
3. `DriftScore` investigation: the declining `DriftScore` over three epochs is a leading indicator
   of infrastructure degradation. The `QuestLedger` should show the trend. Investigate the root
   cause of the degradation.
4. Produce the Tier 1 `SlashingLedger` entry for epoch 388 (and conditionally epoch 387 after
   review): penalty 0.5% bonded stake, `BondSlashSchedule` version cited.

**Evidentiary recording.** `DriftScore` trend log; maintenance window claim record; `SlashingLedger`
entries; all anchored to `KoreChain` within 90 seconds; retained 7 years.

**Panel questions.**

1. In which epoch does the Tier 1 slash first apply, given the 2-epoch grace window?
2. What is the correct procedure for a validator operator who requires a planned maintenance window
   longer than the grace window?
3. How does the `QuestLedger` capture the declining `DriftScore` trend?

**Rubric (15 marks).**

| Criterion | Marks |
|---|---:|
| Correct grace-window analysis (epoch 387 first breach, 388 second) | 4 |
| Maintenance window claim assessment (not a valid defence) | 3 |
| `DriftScore` investigation specified correctly | 3 |
| `SlashingLedger` entry contents correct | 3 |
| SOC 2 Type II availability mapping | 2 |

---

### C-08 -- The Disaster Recovery Test

**Scenario.** The quarterly DR test for a corridor requires simulating a "split quorum" scenario
in a controlled environment (4 of 10 validators taken offline simultaneously). The test must
demonstrate that `ConsensusReplay` can reconstruct the blockchain state to the halt point from the
last `CheckpointManifest`. The previous checkpoint was at block height 22,000 (epoch 210); the
simulated halt occurs at block height 22,841 (epoch 218).

**Candidate brief.** The Architect must: plan the DR test; specify the `ConsensusReplay` invocation
parameters; define the pass criteria; and produce the DR test evidence record.

**Model defence path.**

1. Plan: co-ordinate the controlled takedown of validators 7-10 (below quorum threshold of 7,
   leaving only 6 active validators). Record the halt block height.
2. `ConsensusReplay` invocation:
   ```bash
   korecli validator-operations consensus-replay \
     --checkpoint-seq 210 \
     --target-block 22841 \
     --evidence-store s3://sovereign-evidence/validator-ops/ \
     --retro-attest-store s3://sovereign-evidence/retro-attest/ \
     --out ./dr-test-output/ \
     --verify-hash <checkpoint_210_manifest_hash>
   ```
3. Pass criteria: the replay output hash at block 22,841 must match the `CheckpointManifest`
   extension hash recorded during live operation. Replay elapsed time must be under 4 hours (RTO for
   split-quorum scenario).
4. Produce the DR test evidence record: replay invocation parameters, elapsed time, hash comparison,
   pass/fail determination.
5. Archive the DR test evidence alongside the corridor DR plan with seven-year retention.

**Evidentiary recording.** DR test plan; `ConsensusReplay` invocation log; hash comparison record;
DR test evidence record; all anchored to `KoreChain` within 90 seconds; retained 7 years.

**Panel questions.**

1. What is the maximum replay window (in epochs) allowed by the checkpoint interval design, and why?
2. What constitutes a `ConsensusReplay` divergence, and what escalation does it trigger?
3. How frequently must DR tests be conducted under sovereign doctrine?

**Rubric (15 marks).**

| Criterion | Marks |
|---|---:|
| DR test plan correctly structured | 3 |
| `ConsensusReplay` invocation parameters correct | 4 |
| Pass criteria correctly defined (hash comparison, RTO) | 3 |
| Evidence record obligations specified | 3 |
| Correct invocation of `EpochRetroAttestation` as replay input | 2 |

---

### C-09 -- The Root Key Ceremony Failure

**Scenario.** The annual root key rotation ceremony has commenced with five designated custodians.
Custodian 3 is unable to attend due to a travel emergency; the ceremony requires M=3 of N=5 quorum.
Four custodians are present. The ceremony is scheduled to complete within 4 hours. The current root
key expires in 36 hours.

**Candidate brief.** The Architect must: assess whether the ceremony can proceed; determine whether
a sovereign emergency key-custody procedure is required; specify the evidence obligations; and
produce the ADR covering the contingency decision.

**Model defence path.**

1. With 4 of 5 custodians present, M=3-of-5 quorum is satisfied (4 >= 3). The ceremony can proceed.
2. The Architect must document the custodian 3 absence and the basis for proceeding without the fifth
   custodian. The ceremony record must note the attendance roster, the quorum count, and the reason
   for the absent custodian.
3. Custodian 3's absence must be notified to the Board and recorded as a ceremony exception. If the
   policy requires all five custodians to attend unless a substitute is pre-approved, a substitute
   must be identified and approved before proceeding.
4. If the ceremony cannot produce the required M=3 for any reason during the ceremony (e.g., two
   additional custodians become unavailable), the sovereign emergency key-custody procedure is invoked.
   The emergency procedure must be documented in the Architect's ADR library.
5. Post-ceremony: the new root key is anchored to `KoreChain`; the ceremony record is LICK-signed
   by all attending custodians and the presiding Architect.

**Evidentiary recording.** Ceremony initiation record; attendance roster; custodian exception record;
Board notification; new root key anchor record; all anchored to `KoreChain` within 90 seconds;
retained 7 years.

**Panel questions.**

1. Does a four-custodian ceremony with M=3-of-5 quorum satisfy the sovereign key custody requirement?
2. What would change if only three of five custodians were present?
3. What is the consequence if the root key ceremony fails and the current root key expires?

**Rubric (15 marks).**

| Criterion | Marks |
|---|---:|
| Correct assessment of quorum (4 >= 3, ceremony can proceed) | 3 |
| Custodian absence documentation specified correctly | 3 |
| Board notification obligation identified | 2 |
| Emergency procedure scope correctly described | 3 |
| Evidence artefacts and anchor obligations specified | 4 |

---

### C-10 -- The Compliance Architecture Review for a New Regulator

**Scenario.** The corridor is expanding to serve a new regulatory jurisdiction. The new jurisdiction's
regulator has requested a compliance architecture review covering: validator identity controls; finality
guarantees; incident management; and seven-year evidence retention. The Architect must produce the
compliance architecture review document within 5 business days.

**Candidate brief.** The Architect must: structure the compliance architecture review across all five
regulatory anchors; map the corridor's existing design to the new regulator's requirements; identify
any gaps; and propose remediation actions for each gap.

**Model defence path.**

1. Structure the review as a five-section document, one section per regulatory anchor.
2. For each anchor, list the specific requirements and map the corridor's design to each requirement.
3. Identify gaps: if the corridor lacks a specific control required by the new regulator, note the gap
   and propose the remediation ADR.
4. Produce the evidence-extract procedure: the review must explain how the regulator can access
   seven-year evidence records on demand, including the procedure for producing a certified extract.
5. LICK-sign the review document and submit it to the ADR registry anchored to `KoreChain`.

**Evidentiary recording.** Compliance architecture review document (LICK-signed ADR); gap analysis;
remediation ADR references; all anchored to `KoreChain` within 90 seconds; retained 7 years.

**Panel questions.**

1. What is the minimum content of a sovereign-standard compliance architecture review document?
2. How does the Architect certify that the review is complete and accurate, given the Bond of Honour?
3. What is the escalation path if the review reveals a gap that cannot be remediated within the
   review period?

**Rubric (15 marks).**

| Criterion | Marks |
|---|---:|
| Five-anchor structure complete | 3 |
| Correct mapping of corridor design to each anchor | 4 |
| Gap identification and remediation proposals | 4 |
| Evidence-extract procedure specified | 2 |
| Bond of Honour attestation in review document | 2 |

---

## 4. Self-Study Cases

*The following ten cases are provided for independent study. No mark scheme is provided; candidates
should use the active case rubric structure as a guide for self-assessment.*

### C-11 -- The Long Epoch

A corridor is configured with a 6-hour epoch duration instead of the canonical 1 hour. Analyse the
implications for: pre-distribution window timing; `ConsensusReplay` cost; `CheckpointManifest` interval;
and the practical impact on validator maintenance windows.

### C-12 -- The Shared Operational Key

Post-incident forensics reveals that two validators in a N=10 corridor shared an operational key
(i.e., the same key was loaded in both validator nodes' HSMs). Analyse the `DoubleSignGuard` implications,
the slash eligibility for both validators, and the `GenesisPipeline` failure that permitted this
configuration.

### C-13 -- The Insufficient DriftScore Threshold

The `DriftScore` alert threshold is configured to alert at 98.0% uptime rather than 99.95%. As a
result, Tier 1 `ValidatorUptimeSLO` breaches have gone undetected for two epochs before each
quarterly review. Analyse the observability gap, the compliance exposure, and the corrective
configuration change.

### C-14 -- The Missing EpochRetroAttestation

A `ConsensusReplay` attempt for epoch 195 fails because the `EpochRetroAttestation` collection for
epoch 195 is missing from the evidence store. The epoch was 18 months ago. Analyse the evidence
retention failure, the legal and regulatory exposure, and the path for partial replay using available
checkpoint data.

### C-15 -- The Expired KoreID Certificate

A validator's KoreID persona certificate expired and was not renewed before the expiry timestamp.
The validator continued to process blocks for 4 hours before the expiry was detected. Analyse the
LICK-signature validity of the blocks signed during the 4-hour window, the `GenesisPipeline`
de-registration and re-registration procedure, and the slash eligibility of the validator.

### C-16 -- The Adverse Gossip Event

`AttestationGossip` metrics reveal that one validator node (node 6) is receiving attestations from
only 2 of the 9 other validators, compared to the expected 4+ (fanout=4 design). The reduced fanout
means node 6 may not see all attestations before the signing deadline. Analyse the `SafetyLivenessPair`
risk, the monitoring response, and the network topology investigation procedure.

### C-17 -- The Unauthorised Slash

A Tier 1 slash event was recorded in the `SlashingLedger` for validator node 4 citing uptime breach.
Node 4's own monitoring shows 99.97% uptime for the epoch in question, which is above the 99.95% SLO.
Analyse the dispute procedure, the evidence verification steps, and the ADR that must be produced if
the slash is found to be erroneous.

### C-18 -- The Cross-Corridor Key Reuse

An Architect discovers that the same epoch key was distributed to validators in two separate corridors.
Epoch keys are corridor-scoped and must not be reused across corridors. Analyse the cryptographic
risk, the `BFTQuorum` implications, and the remediation procedure for both corridors.

### C-19 -- The Emergency Evidence Extract

A regulatory body issues an emergency evidence request under MAS Notice PSN02, requiring all
`ValidatorDossier` records and associated `SlashingLedger` entries for a named legal entity for the
preceding 36 months. The request must be fulfilled within 72 hours. Describe the extraction procedure,
the certification process, and the LICK-signature verification path for the extracted records.

### C-20 -- The Quorum Reconstitution Under Audit

While the sovereign emergency quorum reconstitution procedure is underway (following a 4-of-10
validator loss), an external auditor arrives to conduct a SOC 2 Type II availability review. Analyse
how the Architect manages the audit alongside the active reconstitution, what evidence is made
available to the auditor, and what the correct response is if the auditor requests access to
in-progress reconstitution records.

---

## 5. Self-Study Case Guidance

Candidates studying the self-study cases (C-11 through C-20) are advised to apply the following
structure to each case, mirroring the active case format:

**Analysis structure for self-study.**
1. *Regulatory context:* identify which of the five regulatory anchors is primarily engaged.
2. *Failure mode:* identify the failure mode category from the Failure-Mode Matrix in the handbook.
3. *Diagnosis steps:* list the diagnostic actions in sequence, citing the subsystem queried at each step.
4. *Model defence path:* draft a model defence using only the fifteen track concepts and the five
   regulatory anchors. Do not introduce concepts not in the sovereign doctrine.
5. *Evidentiary recording:* list every evidence artefact produced, state the anchor obligation, and
   confirm the seven-year retention applies.
6. *Panel questions:* draft three panel questions at Bloom level 5-6 for each case, with model answers.

---

## 6. Bond of Honour Application in Case Sessions

Every case scenario session is a Bond session. The following obligations apply from the moment the
case is distributed to the moment the candidate's written defence is collected.

1. The candidate produces their written defence as a sovereign Architect making real commitments.
   The Bond prohibits incomplete designs, invented evidence references, and false regulatory claims.
2. Any regulatory citation must be precisely correct: the anchor name, the specific section or
   principle number, and the relevant requirement. A vague citation ("regulations require...") is a
   Bond infraction.
3. If the candidate does not know the correct answer to a panel question, they must state this clearly.
   A fabricated answer is a MAJOR Bond infraction. An honest statement of uncertainty is not a
   Bond infraction and does not reduce the candidate's mark.
4. The panel facilitator may ask the candidate to expand on any part of their written defence. If
   the candidate's verbal answer contradicts their written defence, the faculty notes the discrepancy.
   A material contradiction is a Minor Bond infraction.
5. The written defence must be legible and complete before the panel discussion commences. Any section
   left blank at the start of discussion receives zero marks for that criterion.

---

## 7. Evidence Record Guidance for Case Scenarios

Each active case specifies the evidence artefacts that must be produced. The following table provides
the canonical evidence record template for case scenario submissions.

| Field | Required content |
|---|---|
| `korechain_vali_id` | UUIDv4 identifier of the subject validator |
| `corridor_ref` | Full corridor reference string |
| `persona_ref` | Full persona reference string |
| `state_code` | Numeric state code at the time of the event |
| `evidence_ref` | LICK-signed evidence reference (format: `ev:lick:sha256:<hash>`) |
| `anchor_tx_id` | KoreChain transaction ID (populated within 90-second SLO) |
| `anchor_pending` | `true` until anchored; `false` once anchored |
| `recorded_at` | ISO 8601 timestamp of the record creation |

A case scenario submission that omits any of these fields from its evidence record specification is
assessed as incomplete on the evidentiary recording criterion.

---

## 8. Cross-Reference to Mock Examination

The following active cases map directly to mock examination questions:

| Case | Mock exam question | Shared topic |
|---|---|---|
| C-01 | A-01, B-01, C-01 | Quorum maths; single-site-loss tolerance; ADR review |
| C-02 | A-05, A-08 | GenesisPipeline; epoch key distribution |
| C-03 | A-02, A-09, B-03, C-02 | DoubleSignGuard; BFT quorum; SlashingLedger |
| C-04 | A-15 | ValidatorDossier; MAS PSN02 |
| C-05 | A-16, B-03 | Protocol upgrade; GenesisPipeline gate |
| C-06 | A-03, A-17 | Anchor SLO; batch compaction |
| C-07 | A-20, B-03 | ValidatorUptimeSLO; DriftScore; BondSlashSchedule |
| C-08 | A-08, B-01 | ConsensusReplay; CheckpointManifest; DR test |
| C-09 | A-04, A-07 | ValidatorKeyHierarchy; root key ceremony |
| C-10 | A-14, A-15, A-19 | Regulatory anchors; ADR Bond obligation; API headers |

---

## 9. Facilitated Session Protocol

The following protocol governs all facilitated case scenario sessions. Faculty must follow this
protocol without deviation.

### Before the session

1. Faculty distributes the case scenario documents to candidates 5 minutes before the session starts.
   Candidates may read but not write during this pre-reading period.
2. Faculty announces the Bond of Honour obligation: "This is a Bond session. Your written defence is
   a Bond of Honour attestation. Any false regulatory citation is a MAJOR Bond infraction."
3. Faculty announces the time allocation: 5 minutes reading; 20 minutes individual written defence;
   15 minutes panel discussion; 10 minutes mark-scheme debrief.

### During individual written defence (20 minutes)

4. No discussion between candidates is permitted.
5. Candidates may consult the sovereign Pillars card (one side only).
6. Faculty circulates the room silently. Faculty must not provide hints or corrections.
7. At the 20-minute mark, faculty announces: "Time is up for individual written defences. Please
   turn over your paper." Faculty collects the written defences.

### During panel discussion (15 minutes)

8. Faculty uses the panel questions from the case scenario document. Questions are posed to the
   group; candidates who wish to answer raise their hand.
9. Faculty must not confirm or deny answers during the panel discussion. All corrections are reserved
   for the mark-scheme debrief.
10. Faculty notes any Bond indicators (false regulatory citations, fabricated evidence references)
    in the session log.

### During mark-scheme debrief (10 minutes)

11. Faculty distributes the model defence path (excluding the rubric) and walks through the key
    points.
12. Faculty confirms the correct regulatory anchor for each key decision.
13. Faculty addresses the most common errors observed during the individual written defence.
14. Faculty announces any Bond notations to the affected candidates privately after the session.

---

## 10. Regulatory Anchor Quick Reference for Case Scenario Facilitation

| Case | Primary anchor | Secondary anchor |
|---|---|---|
| C-01 | BIS Principles Principle 17 | Sovereign production policy |
| C-02 | MAS Notice PSN02 Section 4.3 | Sovereign epoch rotation protocol |
| C-03 | ISO/IEC 27035 Clause 7 | IOSCO Principle 7 |
| C-04 | MAS Notice PSN02 Section 4.3 | Sovereign validator suspension policy |
| C-05 | SOC 2 Type II CC7.2 | BIS Principles Principle 17 |
| C-06 | Sovereign evidence doctrine (90s/300s SLOs) | ISO/IEC 27035 Clause 9 |
| C-07 | SOC 2 Type II A1.2 | BondSlashSchedule v (current) |
| C-08 | BIS Principles Principle 17 | Sovereign DR policy (quarterly) |
| C-09 | MAS Notice PSN02 Section 4.3 | Sovereign key custody policy |
| C-10 | All five anchors (cross-regulator review) | Sovereign evidence doctrine |

---

## 11. Scenario Design Principles

The case scenarios in this module were designed according to the following principles, which are
published here to assist future scenario authors in maintaining consistency.

1. Every active case must be rooted in a failure mode from the Failure-Mode Matrix (Handbook, Â§10).
2. Every active case must engage at least one regulatory anchor. Cases C-01, C-08, and C-10 engage
   multiple anchors to reflect the cross-regulator nature of sovereign corridor governance.
3. The model defence path for every active case must be expressible entirely in terms of the fifteen
   track concepts and the five regulatory anchors. No case should require domain knowledge outside
   the sovereign doctrine as defined in the Architect Handbook.
4. The rubric for each active case must allocate marks to all four criteria: diagnosis steps,
   regulatory grounding, evidence record specification, and risk mitigation design. No criterion
   may receive more than 35% of the total marks for that case.
5. Panel questions must be at Bloom Taxonomy levels 5 (Evaluation) or 6 (Creation). Questions at
   levels 1-4 are not permitted in the panel discussion.
6. Self-study cases may be less prescriptive but must still be solvable using sovereign doctrine
   alone. A self-study case that requires external regulatory knowledge not in the Architect Handbook
   is not a valid sovereign case scenario.

These six principles are reviewed annually as part of the programme review described in the
Instructor Guide (Â§11). Scenario authors must obtain Lead Faculty approval before adding new
active cases to the rotation. Self-study cases may be added by any credential holder subject
to peer review by one other credential holder, with the result anchored to KoreChain.


Approved active cases are reviewed by the external examiner as part of the annual programme review.
