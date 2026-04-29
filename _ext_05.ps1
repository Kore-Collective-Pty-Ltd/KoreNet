$f = "C:\Code\KoreNet\KoreNet\docs\whitepapers\courses\korechain-dlt\mesh-transport\architect\05-case-scenarios.md"
$content = @"
# KoreChain-DLT Mesh & Transport Architect — Case Scenarios

**Credential:** ``KN-X-DLT-MT``
**Reference:** ``KN-CM-DLT-MT-X-001``
**Document class:** Case Scenario Library

These case scenarios are used for structured analysis exercises throughout the programme. Each case presents a realistic operational or architectural situation that a ``KN-X-DLT-MT`` holder may encounter. Candidates are expected to produce written analyses that demonstrate sovereign architecture reasoning, evidence obligation awareness, and professional judgement.

---

## Case C-01 — Certificate Expiry During Peak Evidence Load

**Background.** A production corridor with 38 active ``KoreBridge`` nodes is processing a high-volume evidence event (a large batch of regulated transactions). The LICK signing cluster is operating at 85% capacity. At 14:32 UTC, the ``corridor-leaf-cert-07`` certificate expires. This certificate is held by ``KoreBridge`` node ``mesh-node-07``, which is one of three designated anchor relay nodes.

**Observed behaviour.** ``mesh-node-07`` begins rejecting mTLS handshakes from all peers. The two remaining anchor relay nodes absorb the additional evidence pipeline load but both rise to 97% capacity. The ``SessionResumptionCache`` still contains 412 session entries that reference the expired certificate.

**Questions for analysis:**

1. Describe the immediate operational actions required in the first 15 minutes after the certificate expiry is detected.
2. Identify the evidence SLO risk posed by the remaining anchor relay nodes operating at 97% capacity.
3. Explain whether the 412 ``SessionResumptionCache`` entries referencing the expired certificate constitute a security failure, and what action must be taken.
4. Describe the architectural control that should have prevented this scenario.
5. Identify the Bond of Honour obligation triggered by the certificate expiry event and the disclosure timeline.

**Key considerations.** The ``SessionResumptionCache`` invalidation requirement is the most frequently missed element in candidate analyses. Invalid sessions must be purged immediately upon certificate expiry, not at TTL. The anchor relay node capacity risk requires a calculation using the evidence pipeline capacity formula from Section 15 of the handbook.

---

## Case C-02 — NAT Traversal Failure in Multi-Zone Deployment

**Background.** A corridor spanning three geographic zones uses the ``NATTraversalKit`` for peer connectivity across zone boundaries. Following a cloud provider network maintenance event in Zone C, 7 of the 12 Zone C nodes are reporting STUN address discovery failures. The TURN relay server for Zone C is unreachable.

**Observed behaviour.** Zone C nodes cannot establish new mTLS connections to peers in Zones A and B. Existing sessions persist (as they were established before the maintenance event) but are not being renewed. The ``RouteTable`` for Zone C nodes has not been updated in 18 minutes.

**Questions for analysis:**

1. Distinguish between the STUN failure and the TURN failure observed and explain which is the more operationally critical.
2. Describe the route table staleness implication for evidence pipeline integrity.
3. Propose a minimum-change architectural intervention to restore Zone C connectivity without requiring a full corridor restart.
4. Identify the evidence records that must be produced throughout the Zone C isolation period and explain the LICK signing requirements for those records.
5. At what point would the Zone C isolation constitute a sovereign evidence SLO breach, and what is the required response?

---

## Case C-03 — PeerScoreRubric Mass Degradation

**Background.** A 50-node corridor experiences a sudden degradation in the gossip propagation metric. Within 6 minutes, 14 peers have dropped their honesty score below 0.45, 9 peers have dropped their reliability score below 0.55, and 3 peers have both scores below threshold. The ``EvictionPolicy`` eviction cycle interval is 5 minutes.

**Observed behaviour.** The first eviction cycle triggers and removes 5 peers (the maximum batch size). The ``PeerGraph`` Merkle root changes. Gossip propagation coverage drops to 72% (corridor minimum is 80%). The remaining degraded peers continue to deteriorate.

**Questions for analysis:**

1. Calculate the number of eviction cycles required to remove all 17 degraded peers and estimate the total duration of the eviction process.
2. Explain why gossip propagation coverage falling below 80% before the eviction process is complete is architecturally significant.
3. Describe the evidence obligations that apply to each eviction event in the batch process.
4. Propose an architectural recommendation to reduce the probability of simultaneous mass degradation events. Reference the specific ``GossipProtocol`` and ``PeerScoreRubric`` parameters that would provide earlier warning.
5. Identify the ADR(s) that govern the eviction batch size limit and explain the design rationale for the limit.

---

## Case C-04 — Trust Anchor Rotation Under Load

**Background.** The corridor Architect initiates a scheduled trust anchor rotation for the ``kore-intermediate-ca`` certificate, which is 45 days from expiry. The corridor is currently processing 620 evidence events per minute. The rotation ceremony requires a dual-anchor period of 30 minutes.

**Observed behaviour.** During the dual-anchor period, the mTLS handshake processing load increases by approximately 30% due to certificate chain validation overhead. The LICK signing cluster utilisation rises from 71% to 87%. At T+22 minutes into the dual-anchor period, a non-critical gossip storm event occurs, increasing corridor message volume by 180%.

**Questions for analysis:**

1. Describe the risk to the trust anchor rotation ceremony posed by the gossip storm and identify the first decision point at which the Architect must choose between continuing the ceremony and deferring it.
2. Calculate whether the LICK signing cluster at 87% utilisation can absorb a 180% increase in gossip-related evidence events without breaching the 90-second evidence write SLO.
3. Explain the consequence of aborting the rotation ceremony after the dual-anchor period has been activated but before the old intermediate CA has been revoked.
4. Describe the minimum evidence record set that must be produced throughout the rotation ceremony, including the KoreChain anchoring requirement.
5. What is the Architect's Bond of Honour obligation if the decision is made to abort the ceremony and reschedule?

---

## Case C-05 — RouteTable Update Failure

**Background.** Following a ``CorridorSdn`` controller upgrade, the ``RouteTable`` update distribution mechanism fails silently. Route tables on 18 of 40 corridor nodes are not receiving updates. The failure is not detected immediately because the monitoring alert for route table staleness is configured with a 30-minute threshold.

**Observed behaviour.** After 35 minutes, the staleness alert fires. Investigation reveals that the 18 affected nodes have been routing evidence records to stale endpoints for the full 35 minutes. Some evidence records have been successfully delivered; others have been silently dropped because the destination endpoint no longer exists.

**Questions for analysis:**

1. Distinguish between the ``CorridorSdn`` controller being unreachable (which triggers fail-closed behaviour) and the ``CorridorSdn`` controller being reachable but distributing incorrect or no updates (the scenario described).
2. Quantify the potential evidence pipeline impact using the following assumptions: average evidence record size 2 KB, 620 events per minute, 18 affected nodes handling 40% of evidence traffic, 35 minutes of degraded routing.
3. Describe the procedure for recovering dropped evidence records and assess whether KoreChain reanchoring is required for any affected records.
4. Identify the monitoring configuration failure and propose a corrected alert configuration with the appropriate threshold and escalation path.
5. Describe the ADR that should be produced as a result of this incident and identify what design decision it should document.

---

## Case C-06 — Gossip Anti-Amplification Filter Misconfiguration

**Background.** During a routine corridor configuration update, the ``GossipProtocol`` anti-amplification filter parameter ``max_relay_factor`` is accidentally set to 0, disabling the filter entirely. The change is deployed to all 35 corridor nodes. The corridor does not have a configuration change evidence record requirement, so no LICK-signed evidence record is produced for the configuration change.

**Observed behaviour.** Within 4 minutes of the configuration deployment, message volume increases from a baseline of 180 messages/second to 2,400 messages/second. Several nodes begin reporting memory pressure. The ``IngressThrottle`` triggers at level 2 on three nodes.

**Questions for analysis:**

1. Explain why the absence of a LICK-signed evidence record for the configuration change constitutes a sovereign evidence failure independent of the operational impact.
2. Calculate the approximate amplification factor given the observed message volume increase.
3. Describe the emergency rollback procedure, including the evidence records that must be produced during and after rollback.
4. Identify the architectural control gap that allowed this misconfiguration to be deployed without detection and propose a preventive control.
5. Describe the Bond of Honour disclosure obligations arising from the unrecorded configuration change and the subsequent operational degradation.

---

## Case C-07 — KorePulse Signal Failure

**Background.** The ``KorePulse`` heartbeat signal for ``mesh-node-22`` stops being received at 11:47 UTC. No alert fires. At 14:15 UTC, a routine peer health check reveals that ``mesh-node-22`` has not produced a ``TransportAttestation`` record since 11:43 UTC — a gap of 152 minutes.

**Observed behaviour.** Investigation reveals that ``mesh-node-22`` is still connected to the corridor and processing some traffic, but its evidence pipeline is silently failing: the LICK signing worker on ``mesh-node-22`` is deadlocked. Evidence events are being received by the node but are not being signed or written to the evidence store. The node appears healthy to the gossip layer.

**Questions for analysis:**

1. Identify the monitoring gap that allowed a 152-minute ``TransportAttestation`` gap to go undetected. What alert should have fired and at what threshold?
2. Explain the sovereign evidence implications of 152 minutes of unrecorded evidence events on ``mesh-node-22``.
3. Describe the recovery procedure for the deadlocked LICK signing worker, including how to assess whether any evidence records can be recovered from the signing queue.
4. Assess whether the 152-minute evidence gap constitutes an SLO breach and describe the required notification obligations.
5. Identify the ``MeshForensicsKit`` procedures needed to establish the full extent of the evidence gap.

---

## Case C-08 — Evidence Bundle Integrity Failure

**Background.** A sovereign auditor has requested a complete evidence bundle for a 72-hour audit period. The Architect produces the bundle using ``MeshForensicsKit`` but, during verification, the bundle integrity check fails. The error message states: ``anchor_tx_id mismatch on 3 records``. Investigation reveals that three evidence records were rewritten after their initial KoreChain anchor was recorded, producing a hash mismatch.

**Observed behaviour.** The three affected records relate to a peer join event, a ``TransportAttestation`` update, and a route table change. The rewrites occurred 18 hours after the initial anchor. No incident record documents the rewrites.

**Questions for analysis:**

1. Explain why a hash mismatch between an evidence record and its KoreChain anchor is a sovereign evidence integrity failure even if the content of the rewritten record is substantively identical to the original.
2. Describe the procedure for investigating who made the rewrites and when, using available audit tooling.
3. Assess the Bond of Honour implications for the ``KN-X-DLT-MT`` holder who authorised or performed the rewrites.
4. Describe the disclosure obligation to the sovereign auditor and the Corridor Chamber arising from this finding.
5. Propose the architectural control that would prevent evidence record rewrites after KoreChain anchoring.

---

## Case C-09 — Auditor Evidence Demand with Partial Data Loss

**Background.** A sovereign auditor issues a formal evidence demand for a 14-day period. During that period, the corridor's trace store experienced a storage failure that destroyed 36 hours of forensic trace data. The KoreChain anchor log for the affected period is intact. The ``TransportAttestation`` records for the affected period are intact. The peer join/leave event log for the affected period is incomplete: records for hours 17–26 of the 36-hour window are missing.

**Questions for analysis:**

1. Distinguish between the data that is recoverable (via KoreChain anchors and intact records) and the data that is permanently lost (the destroyed trace data).
2. Explain whether the intact KoreChain anchor log is sufficient to satisfy the sovereign auditor's evidence demand in the absence of the trace data.
3. Describe the disclosure procedure to the sovereign auditor when the evidence demand cannot be fully satisfied.
4. Assess the sovereign evidence SLO implications of the 36-hour trace store loss, specifically addressing the relationship between the trace store failure and the evidence write SLO.
5. Propose the architectural control (including redundancy mechanism and evidence pipeline configuration) that would prevent this scenario.

---

## Case C-10 — CorridorSdn Controller Compromise

**Background.** At 02:14 UTC, an attacker gains access to the ``CorridorSdn`` controller via a compromised administrative credential. The attacker modifies flow table entries for 8 corridor nodes, rerouting evidence records for those nodes to an external endpoint controlled by the attacker. The compromise is not detected for 94 minutes.

**Observed behaviour.** During the 94-minute window, evidence records from the 8 affected nodes are delivered to both the correct evidence store (via the original flow rules that remain partially in place) and the attacker's endpoint. The ``MeshTelemetry`` system shows a 15% increase in outbound traffic volume from the affected nodes but the alert threshold for traffic volume anomaly is set to 30%.

**Questions for analysis:**

1. Explain the sovereign evidence integrity implications of evidence records being delivered to an external, uncontrolled endpoint.
2. Describe the incident response procedure, specifying the order of actions and the evidence records that must be produced at each step.
3. Identify the monitoring configuration failure and propose corrected alert thresholds.
4. Assess whether the LICK-signed evidence records delivered to the attacker's endpoint constitute a confidentiality breach under the Seven Sovereign Pillars.
5. Describe the disclosure obligations to the Corridor Chamber and affected corridor participants.

---

## Case C-11 — mTLS Handshake Failures Across Multiple Nodes

**Background.** Following a scheduled ``SessionResumptionCache`` flush, 14 corridor nodes begin reporting elevated mTLS handshake failure rates. The failure rate is 23% across these nodes, compared to a baseline of < 0.5%. The failures are concentrated on connections between nodes in Zone B and Zone C.

**Questions for analysis:**

1. Propose three hypotheses for the elevated mTLS handshake failure rate and describe the diagnostic command to test each hypothesis.
2. Explain the relationship between the ``SessionResumptionCache`` flush and the observed failures. Is the flush the likely cause?
3. Describe the evidence records that should have been produced at the time of the ``SessionResumptionCache`` flush and assess whether their absence constitutes an evidence obligation failure.
4. Identify the ``MTLSHandshake`` configuration parameter most likely to be causing failures in a specific zone pair and describe how to adjust it.
5. Calculate the evidence pipeline impact assuming 620 evidence events per minute and a 23% delivery failure rate across the 14 affected nodes.

---

## Case C-12 — Capacity Planning Failure

**Background.** A corridor Architect approved a capacity plan for a new corridor deployment with 30 nodes, projecting 400 evidence events per minute at peak load. Six months after deployment, the corridor is processing 790 evidence events per minute at peak. The evidence write SLO (90-second window) is being breached for 14 minutes per day during peak periods.

**Questions for analysis:**

1. Identify the specific capacity planning formula components that were underestimated (using Section 15 of the handbook as reference) and propose a revised capacity model.
2. Describe the immediate interim architectural intervention to reduce SLO breaches while a full capacity expansion is planned.
3. Assess the Bond of Honour implications for the Architect who approved the original capacity plan.
4. Describe the ADR that should be produced to document the capacity planning failure and the corrective decision.
5. Propose a monitoring configuration that would have provided earlier warning of the approaching capacity breach.

---

## Case C-13 — Peer Forensic Trace Replay Dispute

**Background.** A corridor participant disputes a peer eviction decision, claiming that the eviction was based on incorrect honesty score data. The ``MeshForensicsKit`` trace replay is invoked to reconstruct the peer's scoring history. The trace replay produces results that differ from the live scoring system's recorded eviction justification: the replay shows a composite score of 0.43 (above the 0.40 eviction threshold) at the time of eviction, whereas the eviction record cites a composite score of 0.37.

**Questions for analysis:**

1. Explain why a discrepancy between a trace replay result and the live eviction record is a sovereign evidence integrity concern.
2. Describe the investigation procedure to determine which record (trace replay or eviction record) reflects the ground truth.
3. Assess the remediation options if the trace replay is found to be correct and the eviction was erroneous.
4. Identify the Bond of Honour obligation of the ``KN-X-DLT-MT`` holder who executed the eviction command, given the dispute.
5. Describe the disclosure obligations to the Corridor Chamber arising from the disputed eviction.

---

*End of 05-case-scenarios.md*
"@
Set-Content -Path $f -Value $content -Encoding UTF8
$lines = (Get-Content $f).Count
Write-Host "05-case-scenarios.md: $lines lines"
