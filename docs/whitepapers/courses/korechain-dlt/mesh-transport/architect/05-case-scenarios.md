# KoreChain-DLT Mesh & Transport Architect â€” Case Scenarios

**Credential:** `KN-X-DLT-MT`
**Reference:** `KN-CM-DLT-MT-X-001`
**Document class:** Case Scenario Library

These case scenarios are used for structured analysis exercises throughout the programme. Each case presents a realistic operational or architectural situation that a `KN-X-DLT-MT` holder may encounter. Candidates are expected to produce written analyses that demonstrate sovereign architecture reasoning, evidence obligation awareness, and professional judgement.

---

## Case C-01 â€” Certificate Expiry During Peak Evidence Load

**Background.** A production corridor with 38 active `KoreBridge` nodes is processing a high-volume evidence event (a large batch of regulated transactions). The LICK signing cluster is operating at 85% capacity. At 14:32 UTC, the `corridor-leaf-cert-07` certificate expires. This certificate is held by `KoreBridge` node `mesh-node-07`, which is one of three designated anchor relay nodes.

**Observed behaviour.** `mesh-node-07` begins rejecting mTLS handshakes from all peers. The two remaining anchor relay nodes absorb the additional evidence pipeline load but both rise to 97% capacity. The `SessionResumptionCache` still contains 412 session entries that reference the expired certificate.

**Questions for analysis:**

1. Describe the immediate operational actions required in the first 15 minutes after the certificate expiry is detected.
2. Identify the evidence SLO risk posed by the remaining anchor relay nodes operating at 97% capacity.
3. Explain whether the 412 `SessionResumptionCache` entries referencing the expired certificate constitute a security failure, and what action must be taken.
4. Describe the architectural control that should have prevented this scenario.
5. Identify the Bond of Honour obligation triggered by the certificate expiry event and the disclosure timeline.

**Key considerations.** The `SessionResumptionCache` invalidation requirement is the most frequently missed element in candidate analyses. Invalid sessions must be purged immediately upon certificate expiry, not at TTL. The anchor relay node capacity risk requires a calculation using the evidence pipeline capacity formula from Section 15 of the handbook.

---

## Case C-02 â€” NAT Traversal Failure in Multi-Zone Deployment

**Background.** A corridor spanning three geographic zones uses the `NATTraversalKit` for peer connectivity across zone boundaries. Following a cloud provider network maintenance event in Zone C, 7 of the 12 Zone C nodes are reporting STUN address discovery failures. The TURN relay server for Zone C is unreachable.

**Observed behaviour.** Zone C nodes cannot establish new mTLS connections to peers in Zones A and B. Existing sessions persist (as they were established before the maintenance event) but are not being renewed. The `RouteTable` for Zone C nodes has not been updated in 18 minutes.

**Questions for analysis:**

1. Distinguish between the STUN failure and the TURN failure observed and explain which is the more operationally critical.
2. Describe the route table staleness implication for evidence pipeline integrity.
3. Propose a minimum-change architectural intervention to restore Zone C connectivity without requiring a full corridor restart.
4. Identify the evidence records that must be produced throughout the Zone C isolation period and explain the LICK signing requirements for those records.
5. At what point would the Zone C isolation constitute a sovereign evidence SLO breach, and what is the required response?

---

## Case C-03 â€” PeerScoreRubric Mass Degradation

**Background.** A 50-node corridor experiences a sudden degradation in the gossip propagation metric. Within 6 minutes, 14 peers have dropped their honesty score below 0.45, 9 peers have dropped their reliability score below 0.55, and 3 peers have both scores below threshold. The `EvictionPolicy` eviction cycle interval is 5 minutes.

**Observed behaviour.** The first eviction cycle triggers and removes 5 peers (the maximum batch size). The `PeerGraph` Merkle root changes. Gossip propagation coverage drops to 72% (corridor minimum is 80%). The remaining degraded peers continue to deteriorate.

**Questions for analysis:**

1. Calculate the number of eviction cycles required to remove all 17 degraded peers and estimate the total duration of the eviction process.
2. Explain why gossip propagation coverage falling below 80% before the eviction process is complete is architecturally significant.
3. Describe the evidence obligations that apply to each eviction event in the batch process.
4. Propose an architectural recommendation to reduce the probability of simultaneous mass degradation events. Reference the specific `GossipProtocol` and `PeerScoreRubric` parameters that would provide earlier warning.
5. Identify the ADR(s) that govern the eviction batch size limit and explain the design rationale for the limit.

---

## Case C-04 â€” Trust Anchor Rotation Under Load

**Background.** The corridor Architect initiates a scheduled trust anchor rotation for the `kore-intermediate-ca` certificate, which is 45 days from expiry. The corridor is currently processing 620 evidence events per minute. The rotation ceremony requires a dual-anchor period of 30 minutes.

**Observed behaviour.** During the dual-anchor period, the mTLS handshake processing load increases by approximately 30% due to certificate chain validation overhead. The LICK signing cluster utilisation rises from 71% to 87%. At T+22 minutes into the dual-anchor period, a non-critical gossip storm event occurs, increasing corridor message volume by 180%.

**Questions for analysis:**

1. Describe the risk to the trust anchor rotation ceremony posed by the gossip storm and identify the first decision point at which the Architect must choose between continuing the ceremony and deferring it.
2. Calculate whether the LICK signing cluster at 87% utilisation can absorb a 180% increase in gossip-related evidence events without breaching the 90-second evidence write SLO.
3. Explain the consequence of aborting the rotation ceremony after the dual-anchor period has been activated but before the old intermediate CA has been revoked.
4. Describe the minimum evidence record set that must be produced throughout the rotation ceremony, including the KoreChain anchoring requirement.
5. What is the Architect's Bond of Honour obligation if the decision is made to abort the ceremony and reschedule?

---

## Case C-05 â€” RouteTable Update Failure

**Background.** Following a `CorridorSdn` controller upgrade, the `RouteTable` update distribution mechanism fails silently. Route tables on 18 of 40 corridor nodes are not receiving updates. The failure is not detected immediately because the monitoring alert for route table staleness is configured with a 30-minute threshold.

**Observed behaviour.** After 35 minutes, the staleness alert fires. Investigation reveals that the 18 affected nodes have been routing evidence records to stale endpoints for the full 35 minutes. Some evidence records have been successfully delivered; others have been silently dropped because the destination endpoint no longer exists.

**Questions for analysis:**

1. Distinguish between the `CorridorSdn` controller being unreachable (which triggers fail-closed behaviour) and the `CorridorSdn` controller being reachable but distributing incorrect or no updates (the scenario described).
2. Quantify the potential evidence pipeline impact using the following assumptions: average evidence record size 2 KB, 620 events per minute, 18 affected nodes handling 40% of evidence traffic, 35 minutes of degraded routing.
3. Describe the procedure for recovering dropped evidence records and assess whether KoreChain reanchoring is required for any affected records.
4. Identify the monitoring configuration failure and propose a corrected alert configuration with the appropriate threshold and escalation path.
5. Describe the ADR that should be produced as a result of this incident and identify what design decision it should document.

---

## Case C-06 â€” Gossip Anti-Amplification Filter Misconfiguration

**Background.** During a routine corridor configuration update, the `GossipProtocol` anti-amplification filter parameter `max_relay_factor` is accidentally set to 0, disabling the filter entirely. The change is deployed to all 35 corridor nodes. The corridor does not have a configuration change evidence record requirement, so no LICK-signed evidence record is produced for the configuration change.

**Observed behaviour.** Within 4 minutes of the configuration deployment, message volume increases from a baseline of 180 messages/second to 2,400 messages/second. Several nodes begin reporting memory pressure. The `IngressThrottle` triggers at level 2 on three nodes.

**Questions for analysis:**

1. Explain why the absence of a LICK-signed evidence record for the configuration change constitutes a sovereign evidence failure independent of the operational impact.
2. Calculate the approximate amplification factor given the observed message volume increase.
3. Describe the emergency rollback procedure, including the evidence records that must be produced during and after rollback.
4. Identify the architectural control gap that allowed this misconfiguration to be deployed without detection and propose a preventive control.
5. Describe the Bond of Honour disclosure obligations arising from the unrecorded configuration change and the subsequent operational degradation.

---

## Case C-07 â€” KorePulse Signal Failure

**Background.** The `KorePulse` heartbeat signal for `mesh-node-22` stops being received at 11:47 UTC. No alert fires. At 14:15 UTC, a routine peer health check reveals that `mesh-node-22` has not produced a `TransportAttestation` record since 11:43 UTC â€” a gap of 152 minutes.

**Observed behaviour.** Investigation reveals that `mesh-node-22` is still connected to the corridor and processing some traffic, but its evidence pipeline is silently failing: the LICK signing worker on `mesh-node-22` is deadlocked. Evidence events are being received by the node but are not being signed or written to the evidence store. The node appears healthy to the gossip layer.

**Questions for analysis:**

1. Identify the monitoring gap that allowed a 152-minute `TransportAttestation` gap to go undetected. What alert should have fired and at what threshold?
2. Explain the sovereign evidence implications of 152 minutes of unrecorded evidence events on `mesh-node-22`.
3. Describe the recovery procedure for the deadlocked LICK signing worker, including how to assess whether any evidence records can be recovered from the signing queue.
4. Assess whether the 152-minute evidence gap constitutes an SLO breach and describe the required notification obligations.
5. Identify the `MeshForensicsKit` procedures needed to establish the full extent of the evidence gap.

---

## Case C-08 â€” Evidence Bundle Integrity Failure

**Background.** A sovereign auditor has requested a complete evidence bundle for a 72-hour audit period. The Architect produces the bundle using `MeshForensicsKit` but, during verification, the bundle integrity check fails. The error message states: `anchor_tx_id mismatch on 3 records`. Investigation reveals that three evidence records were rewritten after their initial KoreChain anchor was recorded, producing a hash mismatch.

**Observed behaviour.** The three affected records relate to a peer join event, a `TransportAttestation` update, and a route table change. The rewrites occurred 18 hours after the initial anchor. No incident record documents the rewrites.

**Questions for analysis:**

1. Explain why a hash mismatch between an evidence record and its KoreChain anchor is a sovereign evidence integrity failure even if the content of the rewritten record is substantively identical to the original.
2. Describe the procedure for investigating who made the rewrites and when, using available audit tooling.
3. Assess the Bond of Honour implications for the `KN-X-DLT-MT` holder who authorised or performed the rewrites.
4. Describe the disclosure obligation to the sovereign auditor and the Corridor Chamber arising from this finding.
5. Propose the architectural control that would prevent evidence record rewrites after KoreChain anchoring.

---

## Case C-09 â€” Auditor Evidence Demand with Partial Data Loss

**Background.** A sovereign auditor issues a formal evidence demand for a 14-day period. During that period, the corridor's trace store experienced a storage failure that destroyed 36 hours of forensic trace data. The KoreChain anchor log for the affected period is intact. The `TransportAttestation` records for the affected period are intact. The peer join/leave event log for the affected period is incomplete: records for hours 17â€“26 of the 36-hour window are missing.

**Questions for analysis:**

1. Distinguish between the data that is recoverable (via KoreChain anchors and intact records) and the data that is permanently lost (the destroyed trace data).
2. Explain whether the intact KoreChain anchor log is sufficient to satisfy the sovereign auditor's evidence demand in the absence of the trace data.
3. Describe the disclosure procedure to the sovereign auditor when the evidence demand cannot be fully satisfied.
4. Assess the sovereign evidence SLO implications of the 36-hour trace store loss, specifically addressing the relationship between the trace store failure and the evidence write SLO.
5. Propose the architectural control (including redundancy mechanism and evidence pipeline configuration) that would prevent this scenario.

---

## Case C-10 â€” CorridorSdn Controller Compromise

**Background.** At 02:14 UTC, an attacker gains access to the `CorridorSdn` controller via a compromised administrative credential. The attacker modifies flow table entries for 8 corridor nodes, rerouting evidence records for those nodes to an external endpoint controlled by the attacker. The compromise is not detected for 94 minutes.

**Observed behaviour.** During the 94-minute window, evidence records from the 8 affected nodes are delivered to both the correct evidence store (via the original flow rules that remain partially in place) and the attacker's endpoint. The `MeshTelemetry` system shows a 15% increase in outbound traffic volume from the affected nodes but the alert threshold for traffic volume anomaly is set to 30%.

**Questions for analysis:**

1. Explain the sovereign evidence integrity implications of evidence records being delivered to an external, uncontrolled endpoint.
2. Describe the incident response procedure, specifying the order of actions and the evidence records that must be produced at each step.
3. Identify the monitoring configuration failure and propose corrected alert thresholds.
4. Assess whether the LICK-signed evidence records delivered to the attacker's endpoint constitute a confidentiality breach under the Seven Sovereign Pillars.
5. Describe the disclosure obligations to the Corridor Chamber and affected corridor participants.

---

## Case C-11 â€” mTLS Handshake Failures Across Multiple Nodes

**Background.** Following a scheduled `SessionResumptionCache` flush, 14 corridor nodes begin reporting elevated mTLS handshake failure rates. The failure rate is 23% across these nodes, compared to a baseline of < 0.5%. The failures are concentrated on connections between nodes in Zone B and Zone C.

**Questions for analysis:**

1. Propose three hypotheses for the elevated mTLS handshake failure rate and describe the diagnostic command to test each hypothesis.
2. Explain the relationship between the `SessionResumptionCache` flush and the observed failures. Is the flush the likely cause?
3. Describe the evidence records that should have been produced at the time of the `SessionResumptionCache` flush and assess whether their absence constitutes an evidence obligation failure.
4. Identify the `MTLSHandshake` configuration parameter most likely to be causing failures in a specific zone pair and describe how to adjust it.
5. Calculate the evidence pipeline impact assuming 620 evidence events per minute and a 23% delivery failure rate across the 14 affected nodes.

---

## Case C-12 â€” Capacity Planning Failure

**Background.** A corridor Architect approved a capacity plan for a new corridor deployment with 30 nodes, projecting 400 evidence events per minute at peak load. Six months after deployment, the corridor is processing 790 evidence events per minute at peak. The evidence write SLO (90-second window) is being breached for 14 minutes per day during peak periods.

**Questions for analysis:**

1. Identify the specific capacity planning formula components that were underestimated (using Section 15 of the handbook as reference) and propose a revised capacity model.
2. Describe the immediate interim architectural intervention to reduce SLO breaches while a full capacity expansion is planned.
3. Assess the Bond of Honour implications for the Architect who approved the original capacity plan.
4. Describe the ADR that should be produced to document the capacity planning failure and the corrective decision.
5. Propose a monitoring configuration that would have provided earlier warning of the approaching capacity breach.

---

## Case C-13 â€” Peer Forensic Trace Replay Dispute

**Background.** A corridor participant disputes a peer eviction decision, claiming that the eviction was based on incorrect honesty score data. The `MeshForensicsKit` trace replay is invoked to reconstruct the peer's scoring history. The trace replay produces results that differ from the live scoring system's recorded eviction justification: the replay shows a composite score of 0.43 (above the 0.40 eviction threshold) at the time of eviction, whereas the eviction record cites a composite score of 0.37.

**Questions for analysis:**

1. Explain why a discrepancy between a trace replay result and the live eviction record is a sovereign evidence integrity concern.
2. Describe the investigation procedure to determine which record (trace replay or eviction record) reflects the ground truth.
3. Assess the remediation options if the trace replay is found to be correct and the eviction was erroneous.
4. Identify the Bond of Honour obligation of the `KN-X-DLT-MT` holder who executed the eviction command, given the dispute.
5. Describe the disclosure obligations to the Corridor Chamber arising from the disputed eviction.

---

---

## Part 2 — Case Facilitation Notes and Assessor Guidance

This section contains facilitation notes for each case and assessor guidance for written submissions. This content is restricted to faculty and assessors.

---

### Facilitation Notes — C-01: Certificate Expiry During Peak Evidence Load

**Learning objectives.** Candidates should demonstrate: (1) immediate operational response under time pressure; (2) understanding of the `SessionResumptionCache` invalidation requirement as a security obligation, not merely a housekeeping task; (3) ability to calculate anchor relay capacity risk; (4) knowledge of the Bond of Honour disclosure timeline for sovereign evidence events.

**Facilitation approach.** Begin by asking candidates to prioritise actions. The most common initial error is to prioritise restoring `mesh-node-07` before invalidating the `SessionResumptionCache`. Facilitators should push back on this: if the expired certificate is still being used (via cached sessions), the security integrity of the corridor is compromised until those sessions are invalidated. The operational restoration and the security invalidation must proceed in parallel, not sequentially.

**Key teaching moments.** The anchor relay nodes operating at 97% capacity is a capacity calculation exercise: if one of the two remaining nodes fails, the surviving node must absorb the entire evidence pipeline alone, which exceeds 100% capacity and causes an SLO breach. This is a single-point-of-failure scenario that candidates must identify proactively.

**Common errors.** Candidates frequently underestimate the severity of the `SessionResumptionCache` issue by treating it as a cache invalidation task rather than a security failure. Facilitators should connect this to Sovereign Pillar 4 (Integrity): sessions established using an expired certificate are sessions for which the identity assurance chain is broken.

**Expected analysis depth.** Strong candidates should identify all five elements within 30 minutes: immediate action plan, capacity risk calculation, cache invalidation as security failure, architectural control (automated certificate renewal via cert-manager or equivalent), and Bond of Honour disclosure within the mandatory timeline.

**Assessor scoring notes.** The capacity risk calculation must use realistic figures. An answer that identifies the risk but does not calculate the actual capacity percentage receives partial credit. An answer that proposes restoring the certificate without first invalidating the cache sessions receives a 10% penalty on the relevant question mark.

---

### Facilitation Notes — C-02: NAT Traversal Failure in Multi-Zone Deployment

**Learning objectives.** Candidates should demonstrate: (1) clear distinction between STUN and TURN failure modes and their respective severities; (2) understanding of the route table staleness implications for evidence pipeline integrity; (3) knowledge of the minimum evidence records required during an isolation event.

**Facilitation approach.** Zone C isolation scenarios are designed to surface candidate understanding of the corridor's resilience model. The corridor must continue operating even when a zone is isolated — this is a fundamental sovereign design requirement. Ask candidates to identify the evidence obligations that apply during the isolation: the zone is not excused from evidence production simply because it is isolated.

**Key teaching moments.** The route table staleness implication is often underanalysed. An 18-minute stale route table in Zone C means that evidence records routed to Zone C peers may be delivered to incorrect endpoints. Candidates must identify that this is not merely an operational issue — it is an evidence integrity issue that may require a reanchoring assessment.

**Common errors.** Candidates frequently propose a full corridor restart as the minimum-change intervention. This is not the minimum change — the minimum change is to restore the TURN relay server for Zone C and force route table refresh on the affected nodes. A full restart is a maximum-disruption intervention.

**Expected analysis depth.** Strong candidates should identify all five elements and specifically quantify the Zone C isolation trigger for an SLO breach using the evidence write SLO (90 seconds from event to write). If Zone C nodes cannot route evidence records at all, they breach the SLO immediately — not after 90 seconds.

---

### Facilitation Notes — C-03: PeerScoreRubric Mass Degradation

**Learning objectives.** Candidates should demonstrate: (1) eviction batching arithmetic; (2) understanding of the gossip coverage minimum and its relationship to corridor operational state; (3) evidence obligations per eviction event; (4) architectural recommendations using specific component parameters.

**Facilitation approach.** The eviction arithmetic is designed to be straightforward (17 peers, 5 per cycle = 4 cycles at 5, 5, 5, 2) but candidates often misapply the batch limit. The temporal analysis (5-minute interval per cycle = 20 minutes total) is important and frequently missed.

**Key teaching moments.** The gossip coverage dropping below 80% before all degraded peers are removed is the critical systemic risk. A corridor with 72% gossip coverage cannot guarantee that all peers receive all evidence-relevant messages. This means that evidence records may not be propagated to all corridor nodes, which is an integrity risk even if the records are produced and signed correctly.

**Common errors.** Candidates frequently cite only ADR-MT-003 for the eviction batch size limit. They should also reference the corridor configuration specification that establishes the default batch size and explains the design rationale (preventing excessive simultaneous session disruption).

**Expected analysis depth.** Strong candidates should produce a complete timeline: eviction cycle 1 (T+0 to T+5, removes 5 peers), cycle 2 (T+5 to T+10, removes 5 peers), cycle 3 (T+10 to T+15, removes 5 peers), cycle 4 (T+15 to T+20, removes 2 peers). Total duration: 20 minutes. All 17 peers removed. Evidence records required: one per eviction event = 17 evidence records, each LICK-signed and anchored.

---

### Facilitation Notes — C-04: Trust Anchor Rotation Under Load

**Learning objectives.** Candidates should demonstrate: (1) understanding of the dual-anchor period as a time-limited operation with defined decision points; (2) capacity arithmetic for LICK signing under increased load; (3) consequences of an incomplete rotation ceremony; (4) Bond of Honour obligations for deferred professional obligations.

**Facilitation approach.** The gossip storm at T+22 minutes is specifically designed to force a decision under time pressure. The dual-anchor period has a 30-minute total duration; the gossip storm occurs at T+22, leaving only 8 minutes to complete the ceremony. Ask candidates to articulate the decision: continue (8 minutes remaining, but LICK cluster is under stress) or defer (ceremony must be restarted). Both are defensible but each has specific evidence and Bond of Honour obligations.

**Key teaching moments.** The LICK signing cluster capacity calculation: at 87% utilisation processing 620 evidence events per minute, the cluster is handling approximately 539 events per minute at capacity. A 180% increase in gossip-related evidence events does not mean a 180% increase in total events — gossip events and evidence events are different categories. Candidates must be precise.

**Common errors.** Candidates frequently assume that aborting the rotation ceremony is a clean operation. It is not: once the dual-anchor period has been activated, the old intermediate CA is in a provisional revocation state. Aborting requires explicit reinstatement of the old intermediate CA's trusted status, which must be evidenced and anchored.

**Expected analysis depth.** Strong candidates should produce a decision framework: if gossip event volume increase causes LICK signing queue depth to exceed the 70% warning threshold (approximately 539 * 0.70 = 377 pending events), the decision to defer is triggered. They should also identify the specific evidence records required for both the abort decision and the ceremony restart.

---

### Facilitation Notes — C-05: RouteTable Update Failure

**Learning objectives.** Candidates should demonstrate: (1) clear distinction between controller unreachability and silent update failure; (2) quantitative evidence pipeline impact analysis; (3) monitoring configuration adequacy assessment.

**Facilitation approach.** The silent failure nature of this scenario is its most instructive element. The `CorridorSdn` controller is not unreachable — it is reachable but not delivering updates correctly. This means the fail-closed behaviour is not triggered. Candidates must identify that the monitoring gap (30-minute threshold) allowed 35 minutes of degraded routing, and that the appropriate threshold should be significantly lower.

**Key teaching moments.** The quantitative impact analysis: 18 of 40 nodes (45%) handling 40% of evidence traffic, 620 events per minute, 35 minutes. Total evidence events affected: 620 * 0.40 * 35 = 8,680 events. Not all of these were dropped — some were delivered correctly via intact routes. Candidates must use the available data to estimate the proportion dropped versus delivered, and identify that the unverifiable dropped events constitute an SLO risk.

**Common errors.** Candidates frequently propose a monitoring threshold of 15 minutes as the correction to the 30-minute threshold. The correct guidance from the handbook is that route table staleness alerts must fire within 5 minutes of the last successful update, not within 30 minutes.

**Expected analysis depth.** The ADR produced from this incident should document: the problem (silent route table update failure), the decision (reduce monitoring threshold from 30 minutes to 5 minutes and add update delivery confirmation handshake), and the consequences (increased monitoring overhead, reduced risk of silent staleness). Candidates who do not identify the monitoring threshold as the primary control gap receive partial credit only.

---

### Facilitation Notes — C-06: Gossip Anti-Amplification Filter Misconfiguration

**Learning objectives.** Candidates should demonstrate: (1) understanding of why the absence of a configuration change evidence record is independently a sovereign evidence failure; (2) amplification factor arithmetic; (3) emergency rollback procedure with evidence obligations; (4) architectural control gap analysis.

**Facilitation approach.** The key insight in this case is that the operational impact (message amplification) and the sovereign evidence failure (unrecorded configuration change) are independent failures. Even if the configuration change had been operationally benign, the absence of a LICK-signed evidence record for it would still be a sovereign evidence failure. These must be addressed separately in candidate analyses.

**Key teaching moments.** Amplification factor calculation: 2,400 / 180 = 13.3x amplification. This is consistent with a filter disabled entirely — the theoretical maximum without any per-peer limiting would be determined by the corridor topology. Candidates who identify 13.3x but do not connect it to the `max_relay_factor = 0` configuration receive partial credit.

**Common errors.** Candidates frequently describe the rollback procedure without identifying the evidence records required during rollback. The rollback is itself a configuration change that must be LICK-signed and anchored. The post-rollback state must also be attested via `TransportAttestation`.

---

### Facilitation Notes — C-07: KorePulse Signal Failure

**Learning objectives.** Candidates should demonstrate: (1) monitoring gap identification and correct threshold; (2) sovereign evidence implications of a 152-minute gap; (3) deadlocked worker recovery procedure; (4) SLO assessment and notification obligations.

**Facilitation approach.** The scenario is designed to distinguish between a node appearing healthy to the gossip layer (because it is still participating in gossip) and being unhealthy for evidence production purposes. These are separate monitoring concerns. Candidates must understand that the gossip health monitor cannot detect evidence pipeline failures — a dedicated evidence pipeline monitor is required.

**Key teaching moments.** The 152-minute `TransportAttestation` gap is well in excess of the maximum 300-second (5-minute) interval. This is not a marginal SLO breach — it is a failure by a factor of 30. The required alert should have fired at 6 minutes (the first missed attestation window plus one interval). The 152-minute gap means 30 missed attestations.

**Common errors.** Candidates frequently describe the LICK signing worker recovery as a simple restart. The correct procedure requires: (1) draining the signing queue to assess recoverable versus lost events; (2) restarting the worker; (3) processing recovered events in timestamp order; (4) producing a gap incident record that documents the unrecovarable events.

---

### Facilitation Notes — C-08: Evidence Bundle Integrity Failure

**Learning objectives.** Candidates should demonstrate: (1) understanding of why content identity does not resolve a hash mismatch; (2) audit tooling knowledge for rewrite investigation; (3) Bond of Honour implications for the rewriting individual; (4) architectural write-protection control knowledge.

**Facilitation approach.** The most provocative element for discussion is the claim that the rewritten records are "substantively identical" to the originals. Candidates must understand that under sovereign evidence law, the integrity of a record is measured by its hash, not its content. A record that has been rewritten — even to fix a trivial error — without going through the correct amendment procedure (if one exists) is a compromised record.

**Key teaching moments.** The investigation procedure must use the KoreChain anchor log as the ground truth. The anchor log contains the hash of the record at the time of anchoring. The current record's hash is compared to the anchor log. If they differ, the record has been modified. The investigation then traces the modification to a specific operator and timestamp.

**Common errors.** Candidates frequently propose a disclosure procedure that involves informing the auditor without informing the Corridor Chamber. The correct procedure requires parallel disclosure to both. The Corridor Chamber disclosure is not optional.

---

### Facilitation Notes — C-09: Auditor Evidence Demand with Partial Data Loss

**Learning objectives.** Candidates should demonstrate: (1) ability to distinguish between recoverable and irrecoverable data; (2) understanding of the KoreChain anchor log as a partial substitute; (3) sovereign auditor disclosure procedure; (4) architectural redundancy control knowledge.

**Facilitation approach.** This case is designed to surface candidate comfort with disclosure of adverse information to a sovereign auditor. Many candidates are reluctant to recommend disclosing the full extent of the data loss. Facilitators should simulate an auditor who asks follow-up questions, requiring candidates to be specific about what they know and do not know.

**Key teaching moments.** The KoreChain anchor log is not a substitute for the trace data. It proves that records existed and were anchored at a point in time, but it does not contain the records' content. An auditor who needs to examine the content of specific records cannot do so from the anchor log alone.

---

### Facilitation Notes — C-10: CorridorSdn Controller Compromise

**Learning objectives.** Candidates should demonstrate: (1) sovereign evidence integrity analysis under attack; (2) incident response sequencing with parallel evidence obligations; (3) confidentiality analysis under the Seven Sovereign Pillars; (4) disclosure obligations.

**Facilitation approach.** This case involves both a security incident and a sovereign evidence integrity event. Candidates must manage both streams simultaneously. Facilitators should ask candidates to identify the point at which the security incident response team and the sovereign evidence obligations are satisfied — these are not the same.

**Key teaching moments.** The LICK-signed evidence records delivered to the attacker's endpoint constitute a confidentiality breach under Sovereign Pillar 2 (Confidentiality). The fact that the records are signed and authentic does not mitigate the breach — the concern is that the records were delivered to an unauthorised recipient.

---

### Facilitation Notes — C-11: mTLS Handshake Failures Across Multiple Nodes

**Learning objectives.** Candidates should demonstrate: (1) diagnostic hypothesis formulation; (2) understanding of SessionResumptionCache flush interactions; (3) evidence record obligations for cache flush events; (4) zone-specific configuration diagnosis.

**Facilitation approach.** The three diagnostic hypotheses should be: (1) certificate chain configuration inconsistency between Zone B and Zone C; (2) cipher suite mismatch following a configuration change; (3) CA certificate distribution failure (some nodes not receiving the updated trust store). All three must be tested before a root cause is identified.

---

### Facilitation Notes — C-12: Capacity Planning Failure

**Learning objectives.** Candidates should demonstrate: (1) capacity planning formula application; (2) interim intervention design; (3) Bond of Honour awareness for professional practice failures; (4) ADR production for corrective decisions.

**Facilitation approach.** The Bond of Honour dimension of this case is often underweighted. The Architect who approved the original capacity plan at 400 events per minute when actual peak was 790 events per minute made a professional error. This may or may not be a Bond of Honour violation depending on what information was available at the time. Facilitators should ask candidates to distinguish between a negligent error (Bond of Honour violation) and an honest estimation error based on reasonable assumptions.

---

### Facilitation Notes — C-13: Peer Forensic Trace Replay Dispute

**Learning objectives.** Candidates should demonstrate: (1) understanding of the sovereign evidence conflict between trace replay and live eviction record; (2) investigation procedure for ground truth determination; (3) erroneous eviction remediation; (4) Bond of Honour obligations for the evicting operator.

**Facilitation approach.** This case involves a direct conflict between two pieces of evidence: the live eviction record (score 0.37) and the trace replay (score 0.43). Only one can be correct. Candidates must demonstrate a systematic approach to determining ground truth rather than defaulting to either source.

**Key teaching moments.** The KoreChain anchor log must be checked for both the eviction record and the trace data. If the eviction record is LICK-signed with a timestamp that predates the trace data, and the trace replay produces a different result, the investigation must determine whether the trace data used in the replay corresponds to the same point in time as the eviction decision.

---

## Part 3 — Assessment Scoring Reference

The following table summarises the scoring reference for all 13 cases in written assessment format. Assessors should apply these criteria consistently across cohorts.

| Case | Primary dimension | Secondary dimension | Key discriminator |
|---|---|---|---|
| C-01 | Operational response sequencing | Security obligation identification | SessionResumptionCache invalidation |
| C-02 | STUN vs TURN severity analysis | Evidence during isolation | Route table staleness as evidence risk |
| C-03 | Eviction arithmetic | Coverage risk analysis | 80% coverage threshold |
| C-04 | Capacity calculation under load | Bond of Honour for deferred ceremony | LICK capacity calculation precision |
| C-05 | Silent failure vs fail-closed distinction | Monitoring configuration | 5-minute alert threshold |
| C-06 | Evidence failure independence | Amplification arithmetic | Configuration change as evidence event |
| C-07 | Monitoring gap identification | SLO breach magnitude | 30 missed attestations |
| C-08 | Hash integrity independence from content | Disclosure to Chamber | Rewrite tracing via anchor log |
| C-09 | Recoverable vs irrecoverable analysis | Partial evidence disclosure | Anchor log limitations |
| C-10 | Parallel security and evidence streams | Confidentiality pillar application | Unauthorised delivery as breach |
| C-11 | Hypothesis formulation | Zone-specific diagnosis | Cache flush as complicating factor |
| C-12 | Capacity formula application | Bond of Honour for professional error | Negligent vs honest estimation |
| C-13 | Ground truth determination | Erroneous eviction remediation | Timestamp-aligned trace comparison |

---

---

## Part 4 — Analysis Framework Reference

This section provides a structured analysis framework that candidates should apply to each case scenario. Faculty should introduce this framework in Week 3 and reinforce it in Weeks 5 and 7.

### The Four-Layer Analysis Framework

The four-layer framework is the standard structure for all case scenario written analyses within this programme. Candidates are expected to apply it consistently across all 13 cases.

**Layer 1 — Immediate Operational Response.** Identify the actions that must be taken within the first 15 minutes of the scenario presenting. These actions typically address: stabilising the corridor operational state, preventing further evidence SLO violations, and invoking the incident response procedure. Answers that describe only long-term remediation without addressing the immediate response receive at most 30% of available marks for this layer.

**Layer 2 — Sovereign Evidence Obligation Identification.** Identify every evidence record that the scenario requires to be produced. For each record, state: the triggering event, the LICK signing requirement, the KoreChain anchoring requirement, and the evidence store destination. Answers that identify evidence obligations in general terms without specifying the triggering event and content requirements receive partial credit only.

**Layer 3 — Root Cause and Architectural Gap Analysis.** Identify the architectural control that was absent or misconfigured and that allowed the scenario to occur. This must be specific: a generic statement that "better monitoring was needed" is not sufficient. The architectural gap must be named (e.g., "the `SessionResumptionCache` monitoring threshold was set to TTL-based rather than CRL-event-based"). The proposed corrective control must also be specific.

**Layer 4 — Bond of Honour and Professional Obligations.** Identify the Bond of Honour obligations of the `KN-X-DLT-MT` holder in the scenario. This must address: disclosure obligations (to whom, within what timeline), professional practice obligations (what the holder should have done differently), and the professional consequence of non-compliance with Bond of Honour obligations.

---

### Framework Application Guide — Case C-01

The following is a complete worked application of the four-layer framework to Case C-01, provided as a reference for candidates.

**Layer 1 — Immediate Operational Response.**

Within the first 15 minutes of detecting the certificate expiry:

Action 1 (T+0 to T+2): Confirm that `corridor-leaf-cert-07` is expired by querying the certificate store. Confirm that `mesh-node-07` is rejecting mTLS handshakes. Initiate the sovereign incident record with timestamp of detection.

Action 2 (T+2 to T+5): Invalidate all `SessionResumptionCache` entries referencing `corridor-leaf-cert-07` across all corridor nodes. This is a security action and must precede operational restoration. Produce a LICK-signed evidence record documenting the invalidation.

Action 3 (T+5 to T+10): Initiate emergency certificate renewal for `mesh-node-07`. The new certificate must be issued by the `kore-intermediate-ca` and installed on `mesh-node-07`.

Action 4 (T+10 to T+15): Monitor the two remaining anchor relay nodes. If either reaches 99% capacity, activate emergency capacity scaling. Produce a capacity monitoring evidence record.

**Layer 2 — Sovereign Evidence Obligation Identification.**

Evidence records required:

Record 1: Sovereign incident initiation record. Trigger: detection of certificate expiry. Content: detection timestamp, affected node, initial impact assessment. LICK signed by the responding Architect. Anchored within 90 seconds.

Record 2: `SessionResumptionCache` invalidation record. Trigger: invalidation action. Content: number of entries invalidated, timestamp of invalidation, nodes affected. LICK signed. Anchored within 90 seconds.

Record 3: Certificate renewal record. Trigger: new certificate issued and installed. Content: old certificate serial number, new certificate serial number, installation timestamp, issuing CA. LICK signed. Anchored within 90 seconds.

Record 4: Anchor relay capacity monitoring record. Trigger: either remaining anchor relay node exceeds 90% capacity. Content: current capacity utilisation, evidence pipeline backlog depth. LICK signed. Anchored within 300 seconds.

Record 5: Incident resolution record. Trigger: `mesh-node-07` restored and operating normally. Content: restoration timestamp, capacity return to normal, cache entries restored. LICK signed. Anchored within 90 seconds.

**Layer 3 — Root Cause and Architectural Gap Analysis.**

Root cause: The certificate was not renewed before expiry. The architectural gap is the absence of automated certificate renewal. The `cert-manager` integration (or equivalent automated renewal system) was either not configured for `corridor-leaf-cert-07`, or the renewal trigger threshold was set too close to the expiry date to allow timely renewal under high-load conditions.

Corrective control: Configure automated certificate renewal to trigger 90 days before expiry. Configure a monitoring alert to fire at 60 days, 30 days, and 7 days before expiry. The renewal must be tested in a non-production corridor environment before being applied in production.

Additional gap: The `SessionResumptionCache` was not configured with a certificate revocation listener. The corrective control is to implement CRL-event-based cache invalidation that triggers automatically upon certificate expiry, without requiring manual intervention.

**Layer 4 — Bond of Honour and Professional Obligations.**

The `KN-X-DLT-MT` holder responsible for the corridor configuration has a Bond of Honour obligation to maintain the certificate lifecycle of all sovereign corridor certificates. The certificate expiry was a preventable event.

Disclosure obligation: Within 24 hours of the incident, the Architect of Record must notify the Corridor Chamber of the certificate expiry, the operational impact, and the corrective actions taken. The notification must include the incident evidence bundle.

Professional practice obligation: The holder must review all corridor certificates for expiry and ensure that automated renewal is configured for each certificate. The review must be documented and the documentation produced as a LICK-signed evidence record.

Professional consequence of non-disclosure: Failure to disclose the incident to the Corridor Chamber within 24 hours constitutes a Bond of Honour violation. The Corridor Chamber may initiate a formal review of the holder's credential status.

---

### Framework Application Guide — Case C-10

The following is a complete worked application of the four-layer framework to Case C-10.

**Layer 1 — Immediate Operational Response.**

Within the first 15 minutes of detecting the `CorridorSdn` controller compromise:

Action 1 (T+0 to T+2): Revoke the compromised administrative credential immediately. Disable all active sessions associated with that credential on the `CorridorSdn` controller.

Action 2 (T+2 to T+5): Revert the modified flow table entries to their last known-good state. Restore normal evidence routing for the 8 affected nodes. Produce an emergency evidence record documenting the flow table revert.

Action 3 (T+5 to T+10): Assess evidence records that were delivered to the attacker's endpoint during the 94-minute compromise window. Identify whether the records are recoverable (i.e., whether the attacker's endpoint returned or logged the records) or whether they must be treated as lost.

Action 4 (T+10 to T+15): Initiate the sovereign security incident response. Escalate to the Corridor Operations team and the Corridor Chamber. Initiate the evidence bundle for the full 94-minute compromise window.

**Layer 2 — Sovereign Evidence Obligation Identification.**

Evidence records required:

Record 1: Credential revocation record. Trigger: revocation of compromised credential. Content: credential identifier, revocation timestamp, issuing authority. LICK signed. Anchored within 90 seconds.

Record 2: Flow table revert record. Trigger: flow table entries restored. Content: affected flow entries, pre-attack state, revert timestamp. LICK signed. Anchored within 90 seconds.

Record 3: Evidence routing impact record. Trigger: assessment of records delivered to attacker's endpoint. Content: number of records affected, time window, evidence store pointers for affected records. LICK signed. Anchored within 300 seconds.

Record 4: Sovereign security incident record. Trigger: initiation of formal incident response. Content: incident timeline, affected systems, compromised credential details, initial impact assessment. LICK signed. Anchored within 90 seconds.

**Layer 3 — Root Cause and Architectural Gap Analysis.**

Root cause: Administrative credential compromise. The architectural gap is the absence of multi-factor authentication for `CorridorSdn` controller administrative access. A single compromised credential provided full flow table modification capability.

Additional gap: The traffic volume monitoring alert threshold (30%) was too high. A 15% outbound traffic increase from 8 nodes should have triggered a medium-severity alert at 10%. The corrective threshold is 10% anomaly for a sustained 2-minute window.

Corrective control: Implement multi-factor authentication for all `CorridorSdn` controller administrative access. Implement IP allowlist for administrative sessions. Reduce traffic volume anomaly alert threshold to 10%.

**Layer 4 — Bond of Honour and Professional Obligations.**

Disclosure obligation to Corridor Chamber: Within 2 hours of the incident detection, the Architect of Record must notify the Corridor Chamber of the confirmed compromise, the duration of the compromise window (94 minutes), and the categories of evidence records that were delivered to the attacker's endpoint. This is an expedited disclosure timeline due to the security classification of the event.

Disclosure obligation to affected corridor participants: The 8 nodes whose evidence records were affected must be informed that their records may have been delivered to an unauthorised recipient. This disclosure must occur within 24 hours of the incident detection.

Professional consequence: Failure to disclose the compromise to the Corridor Chamber within 2 hours constitutes a Bond of Honour violation. The 2-hour timeline is specific to security compromise events and is shorter than the standard 24-hour timeline for operational failures.

---

### Comparative Analysis Guide — Cases Requiring Quantitative Reasoning

The following cases require specific quantitative calculations. Candidates who approach these cases without performing the required calculations will receive at most 60% of available marks regardless of the quality of their qualitative analysis.

**C-02 — NAT Traversal Failure.** Required calculation: evidence pipeline impact during Zone C isolation. Given: 620 events per minute, zone isolation duration (quantify from scenario), proportion of affected nodes. Calculate total evidence events at risk and number that would breach the 90-second SLO.

**C-03 — PeerScoreRubric Mass Degradation.** Required calculation: eviction cycle count and total duration. Given: 17 peers below threshold, batch size 5, interval 5 minutes. Calculate: 4 cycles, 20 minutes total.

**C-04 — Trust Anchor Rotation Under Load.** Required calculation: LICK signing capacity assessment under combined load. Given: 87% utilisation at 620 events per minute, 30% mTLS overhead increase, 180% gossip volume increase. Calculate: effective signing capacity and whether SLO breach occurs.

**C-05 — RouteTable Update Failure.** Required calculation: affected evidence pipeline volume. Given: 620 events per minute, 18 nodes handling 40% of traffic, 35 minutes. Calculate: 620 × 0.40 × 35 = 8,680 evidence events at risk.

**C-06 — Anti-Amplification Misconfiguration.** Required calculation: amplification factor. Given: baseline 180 messages/second, observed 2,400 messages/second. Calculate: 2,400 / 180 = 13.3x amplification factor.

**C-11 — mTLS Handshake Failures.** Required calculation: evidence pipeline impact of 23% delivery failure rate. Given: 620 events per minute, 14 affected nodes. Calculate the proportion of total corridor evidence events affected.

**C-12 — Capacity Planning Failure.** Required calculation: revised capacity model given actual peak of 790 events per minute. Calculate: minimum signing capacity required with 20% headroom = 790 × 1.20 = 948 signatures per minute.

---

### Bond of Honour Obligations Reference

The following Bond of Honour obligation categories appear across the 13 cases. Candidates should be prepared to identify the relevant obligation category and the specific obligation text for each.

**Category 1 — Disclosure to Corridor Chamber.** Applies to: C-01, C-06, C-08, C-10, C-13. Disclosure must be made within 24 hours for operational failures and within 2 hours for security incidents. The disclosure must include: incident description, evidence records produced, corrective actions taken, and the Architect's professional assessment of the root cause.

**Category 2 — Disclosure to Affected Participants.** Applies to: C-08, C-09, C-10. Affected participants must be informed of any event that may have compromised the integrity, confidentiality, or availability of evidence records that pertain to them.

**Category 3 — Professional Practice Obligation.** Applies to all 13 cases. The holder must perform their professional duties with skill, care, and in compliance with the corridor's sovereign evidence requirements. Failures attributable to lack of care (as opposed to system failures outside the holder's control) are Bond of Honour violations.

**Category 4 — Honest Representation Obligation.** Applies to: C-07, C-08, C-09, C-13. The holder must not misrepresent the state of sovereign evidence records, the completeness of evidence bundles, or the outcome of forensic investigations. This obligation is particularly relevant when a holder is asked to certify the completeness of an evidence bundle for a sovereign auditor.

**Category 5 — Timely Response Obligation.** Applies to all cases. The holder must respond to sovereign evidence failures within the timelines specified by the corridor's incident response procedure. Failure to respond within the required timeline is itself a Bond of Honour violation independent of the underlying operational failure.

---

## Part 5 — Programme Integration Schedule

The following schedule identifies in which programme week each case scenario is introduced and the handbook section it most directly supports.

| Case | Week Introduced | Primary Handbook Section | Assessment Objective |
|------|----------------|--------------------------|----------------------|
| C-01 | Week 3 | Section 4: Certificate Lifecycle | Peer certificate expiry and `SessionResumptionCache` invalidation |
| C-02 | Week 4 | Section 6: NAT Traversal | `NATTraversalKit` failure and evidence pipeline isolation |
| C-03 | Week 5 | Section 3: PeerScoreRubric | Eviction policy application and evidence record requirements |
| C-04 | Week 6 | Section 4: Trust Anchor Rotation | Dual-anchor period management and evidence implications |
| C-05 | Week 5 | Section 5: RouteTable | Route table failure and evidence pipeline rerouting |
| C-06 | Week 4 | Section 3: GossipProtocol | Anti-amplification configuration and DDoS boundary |
| C-07 | Week 7 | Section 7: MeshForensicsKit | Evidence bundle completeness and chain of custody |
| C-08 | Week 8 | Section 8: Bond of Honour | Evidence alteration and professional obligation |
| C-09 | Week 7 | Section 7: MeshForensicsKit | Forensic gap identification and SLO retrospective |
| C-10 | Week 8 | Section 9: CorridorSdn Security | Flow table compromise and evidence routing attack |
| C-11 | Week 6 | Section 4: MTLSHandshake | Cipher suite negotiation failure and evidence delivery impact |
| C-12 | Week 9 | Section 10: Capacity Planning | Evidence pipeline capacity modelling and scaling governance |
| C-13 | Week 10 | Section 8: Bond of Honour | Corridor closure and final evidence preservation obligations |

Faculty should note that C-08 and C-13 are both Bond of Honour-focused cases and should be sequenced carefully. C-08 is introduced in the context of evidence integrity failures, whereas C-13 is introduced in the context of corridor lifecycle termination. They address different obligation categories and should not be taught as equivalent.

---

## Part 6 — Cross-Case Thematic Index

### Theme 1: Evidence Pipeline SLO Under Stress

Cases where the primary analytical challenge involves the 90-second write SLO or the 300-second compaction SLO under stress conditions: C-02, C-04, C-05, C-09, C-11, C-12.

**Common examiner observation.** Candidates who address these cases often correctly identify that the SLO is at risk but fail to quantify the at-risk evidence volume. Quantification is required for full marks. Faculty should reinforce the calculation method in Weeks 4 and 6.

### Theme 2: PeerScoreRubric and Eviction Mechanics

Cases requiring direct application of `PeerScoreRubric` weights, the non-linear honesty penalty, and `EvictionPolicy` batch mechanics: C-03, C-06, C-07.

**Common examiner observation.** Candidates frequently confuse the honesty weight (0.40) with the honesty threshold for the non-linear penalty (below 0.50). The weight is used in the composite score calculation; the threshold determines whether the non-linear penalty is applied. These are two distinct values serving two distinct purposes.

### Theme 3: Certificate and Session Security

Cases involving certificate expiry, CRL publication, `SessionResumptionCache` invalidation, or mTLS handshake failure: C-01, C-04, C-11.

**Common examiner observation.** Candidates who correctly identify the `SessionResumptionCache` invalidation requirement frequently omit the requirement that all corridor nodes must invalidate their cache entries, not merely the node on which the certificate expired. The invalidation is corridor-wide.

### Theme 4: Bond of Honour Professional Obligations

Cases where Bond of Honour obligations are the primary analytical focus: C-08, C-13. Cases where Bond of Honour obligations are a significant secondary focus: C-01, C-06, C-09, C-10.

**Common examiner observation.** In C-08 and C-13, candidates who write technically strong analyses but omit Bond of Honour obligations frequently fail the case analysis. Faculty should ensure that candidates understand that the Bond of Honour analysis is not optional for any case — it is a required structural element.

### Theme 5: Forensic Evidence Integrity

Cases where `MeshForensicsKit` and the completeness of the forensic evidence record are the primary focus: C-07, C-08, C-09, C-13.

**Common examiner observation.** Candidates often confuse the LICK signing and KoreChain anchoring operations in forensic contexts. When answering questions about whether an evidence record has been tampered with, candidates must address both the LICK signature verification and the KoreChain anchor hash comparison as separate verification steps.

---

## Part 7 — Variant Case Branches for Repeat Cohorts

The following variant branches may be substituted for the original case scenarios in repeat cohort deliveries. Variants are designed to test the same competencies as the original case but with different surface parameters that prevent candidates from relying on prior cohort notes.

### Variant C-01B — Certificate Expiry During Trust Anchor Rotation

**Variant description.** The scenario is identical to C-01 except that `corridor-leaf-cert-07` expires during an active trust anchor rotation. The dual-anchor period is in progress when the expiry is detected. `mesh-node-07` is one of the three heaviest-loaded anchor relay nodes.

**Additional complexity.** The trust anchor rotation must be completed, paused, or reversed as part of the response. The interaction between the certificate expiry and the ongoing rotation creates an ambiguous state in which `SessionResumptionCache` entries may reference certificates from both the old and new intermediate CA. Candidates must address both.

**Assessment focus.** This variant tests whether candidates can manage overlapping failure modes without introducing a third failure. The typical wrong answer is to pause the trust anchor rotation indefinitely, which introduces its own sovereign evidence implications.

### Variant C-03B — Mass Eviction with Quorum Risk

**Variant description.** The scenario is identical to C-03 except that the 17 peers below threshold include 4 of the 7 peers that currently hold anchor relay responsibilities. Evicting all 17 over the standard 4-cycle, 20-minute procedure would temporarily reduce the active anchor relay peer count below the corridor minimum of 3.

**Additional complexity.** Candidates must manage the eviction sequencing to ensure that anchor relay capacity is maintained throughout the eviction procedure. The evidence records for the evictions must be produced and anchored, but the anchor relay infrastructure being used to anchor the evidence records is itself partially composed of the peers being evicted.

**Assessment focus.** This variant tests whether candidates can identify the circular dependency between the eviction procedure and the evidence anchoring infrastructure, and propose a coherent sequencing solution.

### Variant C-10B — Flow Table Compromise via Supply Chain

**Variant description.** The scenario is identical to C-10 except that the administrative credential was not compromised directly. Instead, a rogue software update was introduced into the `CorridorSdn` controller's update pipeline. The update contains a dormant payload that has been modifying flow tables incrementally over 18 days, beginning with very small changes (2 bytes per day) that remained below the traffic anomaly detection threshold.

**Additional complexity.** The compromise window is 18 days rather than 94 minutes. Evidence records produced during the 18-day window may all be potentially compromised. The candidate must assess the scope of the evidence integrity failure, determine whether any of the 18 days' worth of records can be certified as unaffected, and propose a supply chain security remediation.

**Assessment focus.** This variant tests whether candidates understand the difference between a time-limited, targeted attack and a persistent, low-intensity compromise. Bond of Honour disclosure obligations are substantially greater: the Corridor Chamber must be notified within 2 hours of identifying the 18-day scope, and all corridor participants whose evidence records fall within the window must be individually notified.

---

## Part 8 — Assessor Guidance: Distinguishing Passing from Failing Responses

The following guidance is provided for assessors reviewing written case analysis submissions. It supplements the scoring reference table in Part 3.

### 8.1 The Operational Response Layer

Passing responses identify immediate actions with sufficient specificity that another engineer could execute them. Failing responses describe what should happen in general terms ("the system should be stabilised") without identifying what specific action should be taken, by which system or person, and in what sequence.

The distinction between Merit and Distinction responses in the operational response layer is specificity of sequence and evidence record identification. A Merit response identifies the correct actions. A Distinction response also correctly identifies which actions produce mandatory evidence records and in what order those records must be produced to satisfy the evidence pipeline SLO.

### 8.2 The Evidence Obligation Layer

The single most common reason for a failing mark on the evidence obligation layer is the omission of the LICK signing requirement for one or more evidence records. Candidates who identify the evidence record categories but do not address the LICK signing and KoreChain anchoring requirements for each record cannot receive a passing mark for this layer.

A pass-level response correctly identifies the evidence records and their LICK signing requirements. A merit-level response additionally addresses the anchoring timeline relative to the 90-second write SLO. A distinction-level response further addresses what happens to the evidence pipeline if the LICK signing cluster is under stress at the time the evidence must be produced.

### 8.3 The Bond of Honour Layer

The Bond of Honour layer is not a formality. It is a substantive assessment of whether the candidate understands the professional and governance obligations of the credential. A response that merely states "the Bond of Honour requires disclosure" without identifying: (a) to whom disclosure is made, (b) within what timeline, (c) what the content of the disclosure must include, and (d) the professional consequence of non-disclosure — receives at most a marginal pass for this layer.

The distinction between Merit and Distinction on the Bond of Honour layer is whether the candidate addresses the specific obligation category relevant to the case. Not all Bond of Honour obligations apply in every case. A Distinction response correctly identifies which specific categories apply and why.

### 8.4 Avoiding Over-Crediting Generic Responses

Assessors should be alert to responses that use correct terminology in a generic way without demonstrating that the candidate understands the specific application. For example, a response that states "`MeshForensicsKit` should be used to produce the evidence bundle" without identifying what the bundle must contain, which records are mandatory, and how the bundle is certified for sovereign auditor use does not merit more than a Pass mark for the forensic analysis component. The use of the correct subsystem name is not evidence of understanding — only the correct and specific application of that subsystem to the scenario is evidence of understanding.

---

## Part 9 — Further Reading and Reference

The following programme materials are referenced in the case scenarios and should be consulted by candidates preparing for facilitated sessions.

**02-handbook.md.** The primary technical reference for the credential programme. Sections 3 through 10 are directly tested in the case scenarios. Candidates should have a thorough command of every subsystem named in the case scenarios before attending facilitated sessions.

**03-lab-runbook.md.** The laboratory exercises in the runbook directly practise the operational skills tested in the case scenarios. In particular, the evidence pipeline SLO exercises (Lab 4 and Lab 6) prepare candidates for the quantitative analysis required in C-02, C-04, C-05, C-09, C-11, and C-12. The forensic investigation exercises (Lab 7 and Lab 9) prepare candidates for C-07, C-08, C-09, and C-13.

**04-mock-exam.md.** The mock examination tests the same competencies as the case scenario facilitated sessions but under examination conditions. Candidates who complete the mock examination under timed conditions and then compare their responses to the model answer guidance will identify gaps in their knowledge that can be addressed in the final revision sessions.

**ADR Repository.** ADR-MT-001, ADR-MT-002, and ADR-MT-003 are the most frequently referenced architectural decision records in the case scenarios. Candidates should be able to state the title, decision, and rationale of each ADR from memory.

**Bond of Honour Framework Document.** This document is not reproduced in the case scenario library but is referenced throughout. Candidates must read the Bond of Honour framework document in full before the Week 8 session. The obligation categories defined in the framework document are tested directly in C-08 and C-13.

---

## Part 10 — Scenario Difficulty Ratings and Recommended Preparation

Each case scenario is rated for cognitive complexity and technical depth on a three-point scale (Foundational, Practitioner, Expert). The ratings guide faculty in scheduling and guide candidates in allocating revision time.

| Case | Complexity | Technical Depth | Primary Challenge |
|------|-----------|-----------------|-------------------|
| C-01 | Foundational | Practitioner | Certificate lifecycle management |
| C-02 | Practitioner | Practitioner | NAT traversal failure analysis |
| C-03 | Practitioner | Expert | Eviction calculation with evidence obligations |
| C-04 | Expert | Expert | Trust anchor rotation under compound failure |
| C-05 | Practitioner | Practitioner | Route table failure and pipeline rerouting |
| C-06 | Practitioner | Expert | Anti-amplification configuration and DDoS analysis |
| C-07 | Expert | Expert | Forensic completeness under adversarial conditions |
| C-08 | Expert | Expert | Evidence alteration and Bond of Honour obligations |
| C-09 | Practitioner | Practitioner | Retrospective SLO analysis and gap identification |
| C-10 | Expert | Expert | Supply chain and flow table compromise |
| C-11 | Practitioner | Expert | Cipher suite failure and evidence delivery impact |
| C-12 | Practitioner | Expert | Capacity planning and evidence pipeline modelling |
| C-13 | Expert | Practitioner | Corridor closure and evidence preservation obligations |

**Recommended revision allocation.** Candidates should dedicate proportionally more revision time to Expert-rated cases. The three cases most frequently associated with marginal examination failure are C-04, C-07, and C-08. Candidates who achieve a thorough command of these three cases and the Bond of Honour framework have a substantially higher probability of achieving a Pass result on the formal examination.

**Time allocation in facilitated sessions.** Faculty should allow approximately 30 minutes for Foundational cases, 45 minutes for Practitioner cases, and 60 minutes for Expert cases in facilitated group sessions. Cases rated Expert in both dimensions (C-04, C-07, C-08, C-10, C-13) may require a 90-minute session if the group is not progressing confidently through the analysis layers.

**Prerequisite knowledge for each case.** Candidates should confirm they have completed the following before attempting each case in revision: for C-01, C-11: Section 4 of 02-handbook.md (certificate lifecycle); for C-03, C-06: Sections 2 and 3 of 02-handbook.md (PeerScoreRubric and GossipProtocol); for C-07, C-08, C-09: Section 7 of 02-handbook.md (MeshForensicsKit) and the Bond of Honour Framework Document; for C-04, C-10: Sections 4 and 9 of 02-handbook.md (trust anchor rotation and CorridorSdn security); for C-12: Section 10 of 02-handbook.md (capacity planning).

---

## Part 11 — Facilitation Debrief Prompts

The following debrief prompts are provided for faculty use after each facilitated case analysis session. Prompts are designed to consolidate understanding, surface misconceptions, and prepare candidates for the examination context.

**C-01 (Certificate Lifecycle Failure) — Post-session prompts:**
1. Which certificate store does `MTLSHandshake` consult first when establishing a connection, and what happens when that store contains a certificate with a validity window that has not yet begun?
2. If the `EvictionPolicy` has already evicted a peer whose certificate renewal failure you have just investigated, what is the earliest point at which the evidence of that eviction must appear in the sovereign evidence store?
3. A candidate in this session argued that the peer should have been quarantined rather than evicted. Under what precise conditions would quarantine be the correct action rather than eviction?

**C-03 (Eviction Threshold Dispute) — Post-session prompts:**
1. Walk through the composite score calculation for a peer with honesty 0.55, reliability 0.60, and availability 0.80. What is the composite score, and what is the eviction decision?
2. The scenario includes a non-linear honesty penalty. At what honesty value does the penalty begin to apply, and what is the practical effect on the composite score for a peer with honesty 0.48?
3. What is the mandatory evidence record produced at each eviction, and what is the maximum permissible latency between eviction decision and KoreChain anchoring of that record?

**C-07 (Forensic Investigation) — Post-session prompts:**
1. The `MeshForensicsKit` evidence bundle was incomplete in the scenario. What are the three minimum components that every forensic bundle must contain before it may be submitted to a sovereign auditor?
2. The scenario involves an adversarial peer that was evicted during the investigation window. How does the eviction record interact with the forensic bundle — specifically, must the eviction record be included in the bundle, and does its inclusion affect the LICK signing requirement?
3. The Bond of Honour obligation triggered in this scenario required disclosure to the Corridor Chamber within 2 hours. If the investigation reveals that the breach began before the observing node joined the corridor, does the disclosure obligation still apply, and if so to what extent?

**C-08 (Evidence Alteration) — Post-session prompts:**
1. What is the difference between evidence record corruption (an integrity failure at the storage layer) and evidence record alteration (a deliberate modification by an authorised actor)? Does the response procedure differ between these two scenarios?
2. The scenario places the acting engineer in a position where they are aware of an evidence alteration that has not yet been disclosed. At what point does inaction on their part constitute a Bond of Honour violation?
3. If the evidence alteration is discovered during a marking standardisation session rather than during live operations, what is the correct procedure — and who has the authority to suspend the examination result for the candidate whose submission triggered the discovery?

**C-12 (Capacity Planning) — Post-session prompts:**
1. The scenario requires candidates to model the evidence pipeline under a 35% increase in mesh traffic. What inputs to the evidence write SLO calculation change under this traffic increase, and which inputs remain constant?
2. At what point does the `IngressThrottle` take effect relative to the traffic increase modelled in this scenario, and what is the observable effect on `PeerGraph` connectivity metrics when throttling is active?
3. A candidate argued that the compaction SLO of 300 seconds would be breached before the evidence write SLO of 90 seconds in this scenario. Evaluate that argument: is it correct, and what would the operational consequence be if only one of those two SLOs were breached?

**C-13 (Corridor Closure) — Post-session prompts:**
1. The scenario requires the `CorridorSdn` to issue a corridor closure notice. What is the minimum set of evidence records that must exist before a closure notice is issued, and what happens to in-flight transport sessions that were established before the closure notice was issued?
2. The corridor re-admission process is not explicitly described in the case scenario. Based on the Bond of Honour framework and the `PeerScoreRubric` mechanics, what conditions must be met before a node that was excluded from a corridor at closure may seek re-admission?
3. After the session, a candidate commented that the scenario does not specify whether the `MeshTelemetry` feed was preserved during the closure. Why does this omission matter, and what is the argument for treating `MeshTelemetry` record preservation as mandatory during corridor closure?

---

## Part 12 — Scenario Refresh Schedule

The case scenario library is subject to periodic review to ensure that scenarios remain technically current, that they accurately reflect the operational parameters of the deployed KoreChain-DLT Mesh, and that the analytical challenges they present remain at the appropriate difficulty level for the credential programme.

**Annual review cycle.** The scenario library is reviewed annually at the close of each cohort cycle. The review is led by the Programme Director with input from faculty who delivered the case facilitation sessions during the cohort.

**Review criteria.** Each scenario is evaluated against the following criteria during the annual review: (a) technical accuracy relative to the current KoreChain-DLT specification; (b) whether the quantitative parameters in the scenario remain consistent with the operational parameters in 02-handbook.md; (c) whether the Bond of Honour obligations referenced in the scenario remain consistent with the current Bond of Honour framework document; (d) whether the scenario continues to provide a meaningful analytical challenge at its rated difficulty level; (e) whether there is sufficient differentiation between the scenario and other scenarios in the library at the same difficulty level.

**Scenario retirement.** A scenario that fails criteria (a), (b), or (c) must be retired from the library until it has been corrected. A retired scenario may not be used in facilitated sessions or cited in examination questions until it has been restored to the library following review. Scenarios that fail criteria (d) or (e) are flagged for revision but may continue to be used while revisions are in progress.

**New scenario submission.** Faculty may submit proposals for new case scenarios to the Programme Director. A new scenario proposal must include: the scenario background narrative; the five analysis questions; the key considerations for each question; a preliminary difficulty rating; and an identification of which handbook sections and Bond of Honour obligations are tested. New scenario proposals are reviewed by a panel of at least two faculty members before being admitted to the library.

---

## Part 13 — Candidate Preparation Summary

The following summary is provided as a standalone reference that candidates may retain. It consolidates the essential information from across this document for use in the final revision period.

**What the facilitated sessions test.** The case scenario facilitated sessions test the candidate's ability to: (a) identify the correct immediate operational response to a described failure or anomaly; (b) identify the evidence records that must be produced and the obligations that attach to their production; (c) apply the Bond of Honour framework obligations relevant to the scenario; (d) reason quantitatively about SLO compliance, composite score calculations, or capacity constraints where the scenario includes numerical data.

**What the facilitated sessions do not test.** The facilitated sessions do not test recall of isolated facts. A candidate who can accurately state every parameter in the handbook but cannot apply those parameters to a specific operational scenario will not perform well in the sessions or in the examination. The sessions are designed to reveal whether the candidate has genuine operational understanding, not encyclopaedic memory.

**How to prepare for facilitated sessions.** The most effective preparation strategy is: (a) read the relevant handbook sections identified in Part 10 for each case before the session; (b) attempt each case independently under timed conditions (30 to 60 minutes depending on difficulty rating) before attending the session; (c) compare the independent attempt against the facilitation notes and scoring reference in Parts 2 and 3 of this document; (d) identify the specific analysis layer (operational, evidence, Bond of Honour) on which the independent attempt was weakest; (e) re-read the relevant handbook sections for that layer before the next session.

**The five most important things to know before the facilitated sessions:**
1. The composite score formula: `composite = (honesty × 0.40) + (reliability × 0.35) + (availability × 0.25)`, with non-linear honesty penalty applied when honesty is below 0.50.
2. The evidence write SLO is 90 seconds from event detection to KoreChain anchoring. The compaction SLO is 300 seconds. Both are mandatory and are tested independently.
3. Every eviction produces a mandatory evidence record. Every corridor admission or re-admission event produces a mandatory evidence record. Every `TransportAttestation` produces a mandatory evidence record. All mandatory evidence records must be LICK-signed before anchoring.
4. Bond of Honour disclosure obligations are triggered by specific event categories. The obligation to disclose is not discharged by internal notification alone — the Corridor Chamber must receive formal notification within the specified window.
5. `MeshForensicsKit` produces evidence bundles. An evidence bundle is only valid for sovereign auditor submission when it is complete (all mandatory records present), LICK-signed, and anchored. A bundle that is complete but not signed is not valid. A bundle that is signed but not anchored is not valid.

**How to use the debrief prompts in Part 11.** The debrief prompts in Part 11 are designed for use in the 15 minutes immediately following a facilitated case analysis session, before the group disperses. The most effective method is for the faculty facilitator to pose each prompt in turn, invite brief responses from two or three candidates, and then provide a concise model answer. The purpose is not to re-run the analysis session but to consolidate the specific points that are most frequently missed. Faculty should allocate no more than 4 minutes per prompt and should not allow the debrief to extend beyond 20 minutes in total. If the group cannot answer a prompt confidently, that prompt should be noted and the relevant handbook section should be assigned as pre-reading before the next session.

**Tracking candidate progress across the case library.** Faculty who deliver multiple facilitated sessions across a cohort are encouraged to maintain a simple record of which cases each candidate has attempted and which analysis layers they found most difficult. This information is not formally assessed but provides valuable input to the formative feedback process and to the annual programme review. Candidates who consistently struggle with the evidence obligation layer across multiple cases should be directed to Lab 4 and Lab 6 in 03-lab-runbook.md for additional practice before the formal examination.

---

*End of 05-case-scenarios.md*
