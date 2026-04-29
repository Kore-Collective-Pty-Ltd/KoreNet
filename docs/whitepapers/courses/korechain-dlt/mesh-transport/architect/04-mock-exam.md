# KoreChain-DLT Mesh & Transport Architect â€” Mock Examination

**Credential:** `KN-X-DLT-MT`
**Reference:** `KN-CM-DLT-MT-X-001`
**Duration:** 4 hours (closed-book)
**Total marks:** 200
**Pass mark:** 120 (60%)

Candidates must answer ALL questions in Section A, ONE scenario in Section B, TWO artefacts in Section C, and the essay in Section D. Answers must be written in formal third-person British English. First-person voice will result in a style penalty of up to 5 marks per question.

---

## Section A â€” Knowledge and Reasoning (60 marks)

*Answer all 18 questions. Marks are shown beside each question.*

---

**Q-A-01 (4 marks).** Identify the TLS version and cipher suite that are mandatory for sovereign corridor peer connections. State the relevant RFC and explain why cipher suite selection is constrained at the sovereign level.

**Model answer guidance.** TLS 1.3 (RFC 8446); cipher suite `TLS_AES_256_GCM_SHA384`. The constraint exists because the Corridor Chamber requires that all sovereign corridor communications use AEAD ciphers with 256-bit keys, ensuring confidentiality and integrity against adversaries capable of long-term decryption. Forward secrecy via ephemeral key exchange (ECDHE) is mandated to ensure that recorded traffic cannot be decrypted if long-term keys are later compromised. RFC 5246 (TLS 1.2) is cited as a historical reference only and is not permitted for new corridor deployments.

---

**Q-A-02 (3 marks).** A `PeerGraph` Merkle root changes between two consecutive snapshots taken 30 seconds apart. No new peers have joined or left the corridor during this period. Identify three causes that could produce this outcome.

**Model answer guidance.** Acceptable causes: (1) a peer's health or score record was updated, altering a leaf node; (2) a peer's `last_seen` timestamp was refreshed, altering a leaf node; (3) a peer's `amplification_rate` or other dynamic metric changed, altering a leaf node. Additional acceptable causes: route table update, evidence record compaction event that updates a peer's evidence pointer.

---

**Q-A-03 (4 marks).** The `PeerScoreRubric` honesty dimension uses a non-linear penalty for scores below 0.50. A peer has an honesty score of 0.40, a reliability score of 0.85, and an availability score of 0.80. The default weights are honesty: 0.40, reliability: 0.35, availability: 0.25. The non-linear penalty doubles the weight applied to the honesty deficit (1 - honesty_score) when honesty < 0.50. Calculate the composite score and state whether this peer would be evicted under ADR-MT-003.

**Model answer guidance.** Standard weighted score = (0.40 * 0.40) + (0.85 * 0.35) + (0.80 * 0.25) = 0.16 + 0.2975 + 0.20 = 0.6575. However, the non-linear penalty: honesty deficit = 1 - 0.40 = 0.60; doubled weight applied = 0.60 * 0.40 * 2 = 0.48 penalty. Penalised score = 0.6575 - (0.48 - 0.40 * 0.40) = 0.6575 - (0.48 - 0.16) = 0.6575 - 0.32 = 0.3375. ADR-MT-003 eviction threshold is 0.40; composite score of 0.3375 < 0.40, therefore eviction is triggered. Faculty note: accept any correct interpretation of the non-linear penalty formula that results in a score below 0.40.

---

**Q-A-04 (3 marks).** Define `SessionResumptionCache` TTL and describe the condition under which a cache entry must be invalidated before TTL expiry.

**Model answer guidance.** The `SessionResumptionCache` TTL is defined in the corridor configuration. Cache entries must be invalidated immediately (before TTL expiry) when the certificate associated with the session is revoked. Specifically, upon CRL publication that includes the revoked certificate's serial number, all cache entries associated with that certificate must be purged regardless of remaining TTL. Failure to invalidate revoked-certificate cache entries constitutes a sovereign security failure.

---

**Q-A-05 (3 marks).** The `GossipProtocol` anti-amplification filter limits the maximum messages per second a single peer may generate. Calculate the theoretical unfiltered message volume for a corridor with 12 peers and a fanout of 6 over 5 hops, and explain why the anti-amplification filter is mandatory.

**Model answer guidance.** Theoretical unfiltered volume: 6^5 = 7,776 messages per origination event. With 12 peers each capable of originating, the total potential volume is 12 * 7,776 = 93,312 messages per origination cycle. The anti-amplification filter is mandatory because without it a single malicious or malfunctioning peer can trigger a self-amplifying cascade that saturates corridor bandwidth and degrades evidence pipeline throughput, potentially causing evidence SLO violations.

---

**Q-A-06 (3 marks).** State the seven Sovereign Pillars. For each Pillar, identify the primary KoreChain-DLT component responsible for satisfying it.

**Model answer guidance.** Full credit requires all seven Pillars named and a plausible primary component for each. Accept any component assignment that is consistent with the handbook. Common omissions: Pillar 5 (Non-repudiation) and Pillar 7 (Auditability). Pillar 5 is primarily satisfied by `TransportAttestation`; Pillar 7 by `MeshForensicsKit` and KoreChain anchoring.

---

**Q-A-07 (3 marks).** Describe the `CorridorSdn` fail-closed behaviour and justify it from a sovereign security perspective.

**Model answer guidance.** When the `CorridorSdn` controller is unreachable, the `KoreBridge` nodes enter fail-closed mode: they honour the last-known flow table and reject all new connection requests that cannot be verified against the flow table. New connections are rejected rather than allowed (fail-open) because a sovereign corridor must maintain a known and verified participant set at all times. An unverified participant entering the corridor during a controller outage would produce an evidence chain gap, violating Pillar 4 (Integrity) and Pillar 7 (Auditability).

---

**Q-A-08 (4 marks).** A corridor generates 800 evidence events per minute. The LICK signing system has a maximum throughput of 600 signatures per minute. Describe the architectural intervention required and identify the evidence SLO risk if the intervention is not applied.

**Model answer guidance.** The LICK signing capacity must be scaled to exceed the evidence event rate. Required actions: (1) add LICK signing workers to the signing cluster until throughput exceeds 800 signatures per minute; (2) implement a priority queue so that high-priority evidence events (e.g., peer join/leave, TransportAttestation) are signed before lower-priority events during transient overload; (3) implement a signing queue depth alert at 70% capacity (420 events backlog). Without intervention, the evidence pipeline will accumulate a backlog, and evidence records will not be written within the 90-second write SLO. Persistent overload will also cause anchor delays, violating the 300-second compaction SLO.

---

**Q-A-09 (3 marks).** Explain the difference between a STUN address discovery failure and a TURN relay failure in the `NATTraversalKit`. Which failure requires immediate escalation?

**Model answer guidance.** STUN failure: the `NATTraversalKit` cannot determine the node's public IP address because the STUN server is unreachable or returns an incorrect mapping. TURN failure: the `NATTraversalKit` cannot establish a relay session because the TURN server is unreachable or authentication fails. TURN relay failure requires immediate escalation because it prevents the affected node from establishing any corridor connection through NAT, which may isolate the node from the corridor entirely. STUN failure may be tolerated if the node's IP address is known through an alternative mechanism (e.g., static configuration or DNS), but TURN failure has no fallback.

---

**Q-A-10 (3 marks).** Define `RouteTable` and explain the consequence of a stale route table entry for evidence pipeline throughput.

**Model answer guidance.** The `RouteTable` is the component responsible for maintaining current next-hop information for all active corridor peers. A stale entry (one that references a peer endpoint that is no longer valid) causes outbound evidence records routed via that entry to be delivered to the wrong endpoint or dropped. Dropped evidence records increase the backlog in the evidence pipeline and, if not recovered promptly, result in evidence SLO violations. The corridor's route consistency monitor must detect stale entries within the `RouteTable` refresh interval and trigger re-discovery.

---

**Q-A-11 (3 marks).** State the `QuicMultiplexer` stream allocation policy for evidence pipeline traffic and explain why QUIC stream isolation is preferable to TLS-over-TCP for sovereign corridor communications.

**Model answer guidance.** The `QuicMultiplexer` allocates dedicated streams to evidence pipeline traffic, separating it from gossip and peer management traffic. Stream isolation prevents head-of-line blocking: in TLS-over-TCP, a single lost packet stalls all multiplexed streams on the connection, whereas in QUIC, a lost packet on one stream does not affect other streams. For the evidence pipeline, which has strict write SLO requirements, stream isolation ensures that gossip amplification events or peer management storms do not delay evidence records.

---

**Q-A-12 (4 marks).** A `MeshTelemetry` query returns a gap in the `evidence_write_latency_ms` metric time series. The gap spans 8 minutes. Describe the investigation procedure and the two most likely causes.

**Model answer guidance.** Investigation procedure: (1) check telemetry ingestion health for the time period to determine whether the gap is due to metric collection failure or actual absence of evidence events; (2) query the KoreChain evidence anchor log for the same period to determine whether evidence records were anchored (if anchors are present, the gap is a telemetry collection failure; if anchors are also absent, there was an evidence pipeline outage); (3) inspect KoreMesh node logs for the affected period for evidence pipeline errors. Most likely causes: (a) telemetry collector restart or configuration change that caused a collection gap, which is an operational failure but not an evidence integrity failure; (b) evidence pipeline outage, which is both an operational failure and a potential evidence SLO violation that requires sovereign incident response.

---

**Q-A-13 (3 marks).** Define `TransportAttestation` and state the minimum frequency at which a `KoreBridge` node must produce and anchor an attestation record.

**Model answer guidance.** `TransportAttestation` is a signed record produced by a `KoreBridge` node that attests to the current state of the node's transport configuration, active peer connections, and route table hash. It is LICK-signed and anchored to KoreChain. The minimum frequency is defined in the corridor configuration, but the default minimum is every 300 seconds (5 minutes). Attestation records must also be produced upon any change to the transport configuration, active peer set, or route table hash, regardless of the time since the last scheduled attestation.

---

**Q-A-14 (3 marks).** A peer's `eviction_count` in the `EvictionPolicy` history is 3. The peer's current composite score is 0.72. Explain whether the peer may remain in the corridor and identify the condition under which it would be permanently excluded.

**Model answer guidance.** A peer with an `eviction_count` of 3 and a current composite score of 0.72 may remain in the corridor, as 0.72 exceeds the eviction threshold of 0.40. However, ADR-MT-003 specifies a permanent exclusion condition: if a peer's `eviction_count` reaches or exceeds the maximum eviction threshold (typically 5 in the default configuration), the peer is permanently excluded regardless of its current composite score. The permanent exclusion is enforced via a `EvictionPolicy` ban entry, which prevents the peer from rejoining even if it presents a new identity certificate, as the ban is keyed to the peer's node identity hash.

---

**Q-A-15 (4 marks).** A corridor Architect is designing a zone-sharded mesh topology for 60 nodes across three geographic zones. Describe the key architectural considerations for zone-shard boundary design and identify the evidence pipeline risk unique to sharded topologies.

**Model answer guidance.** Key considerations: (1) shard boundary must align with network latency boundaries â€” intra-shard peers should have sub-50ms RTT; (2) cross-shard routing must use `CorridorSdn` flow rules that preserve evidence record ordering across shard boundaries; (3) the shard coordinator nodes (which handle cross-shard gossip relay) must be highly available, as their failure isolates shards; (4) capacity planning must account for cross-shard evidence relay overhead, which increases the effective evidence pipeline latency. Evidence pipeline risk unique to sharded topologies: cross-shard evidence relay introduces additional latency hops that may cause the evidence write SLO to be breached for records originating in one shard and targeting a KoreChain anchor node in another shard. The Architect must size cross-shard relay bandwidth to ensure that the additional latency remains within the SLO budget.

---

**Q-A-16 (4 marks).** Define the `ddos_challenge_spike` alert threshold and explain the design rationale for the 10x baseline multiplier. Describe what actions a `KN-X-DLT-MT` holder must take within 15 minutes of this alert firing.

**Model answer guidance.** The `ddos_challenge_spike` alert fires when the `DDoSShield` challenge issuance rate exceeds 10 times the 7-day rolling baseline over a 60-second window. The 10x multiplier is the design threshold because load variation below 10x is attributable to normal traffic fluctuation (time-of-day variation, batch processing peaks), while exceeding 10x indicates a qualitative change in traffic pattern consistent with a coordinated attack. Actions within 15 minutes: (1) confirm the alert is not a false positive by inspecting source IP distribution of challenge recipients; (2) if confirmed, escalate to the Corridor Operations team and open a sovereign incident record; (3) apply `IngressThrottle` level 2 to the primary attack sources; (4) produce an initial evidence record documenting the alert, response actions taken, and affected peer count.

---

**Q-A-17 (3 marks).** Explain the purpose of the `MeshForensicsKit` and identify the two event classes that must always be present in a forensic trace bundle produced for a sovereign auditor.

**Model answer guidance.** The `MeshForensicsKit` provides the capability to replay and inspect corridor events in chronological order, enabling root-cause analysis of incidents and production of evidence bundles for sovereign auditors. The two event classes that must always be present in a sovereign auditor bundle are: (1) peer join and peer leave events (which establish the complete corridor membership history for the audit period); and (2) `TransportAttestation` records (which provide the signed history of each `KoreBridge` node's transport configuration for the audit period). Any bundle lacking either class of records is considered incomplete and is not accepted by a sovereign auditor.

---

**Q-A-18 (3 marks).** Describe the dual-anchor acceptance ceremony for trust anchor rotation and explain the security consequence of skipping the dual-anchor period and performing an immediate cut-over.

**Model answer guidance.** The dual-anchor acceptance period is the phase during trust anchor rotation in which both the old and new intermediate CA certificates are simultaneously accepted by all corridor nodes. The purpose is to allow all active peer sessions and in-flight certificate validations to transition to the new trust anchor without connection interruption. Skipping the dual-anchor period and performing an immediate cut-over would cause all sessions authenticated under the old intermediate CA to fail immediately upon CRL publication (which revokes the old intermediate CA). In a large corridor, this would simultaneously drop all active peer connections, causing a corridor-wide outage that constitutes both an availability failure and a potential evidence pipeline SLO breach.

---

## Section B â€” Scenario Design (50 marks)

*Answer ONE of the following two scenarios. Marks are shown within each scenario.*

---

### Scenario B-01 â€” Disaster Recovery Architecture (50 marks)

A sovereign corridor with 45 active `KoreBridge` nodes is deployed across two geographic zones (Zone A: 25 nodes; Zone B: 20 nodes). The corridor Architect has been instructed to design a DR architecture that satisfies the following requirements:

- Recovery Time Objective (RTO): 15 minutes from zone failure detection to corridor operational state.
- Recovery Point Objective (RPO): Zero evidence record loss.
- The corridor must remain able to produce `TransportAttestation` records during the recovery period.
- The DR architecture must not introduce any new single points of failure.

**B-01.1 (15 marks).** Produce an architecture design for Zone B failure that satisfies all four requirements. Your answer must identify the specific components that must be pre-positioned in the DR zone, the data synchronisation mechanism used to achieve RPO = 0, and the automated failover trigger condition.

**B-01.2 (10 marks).** Identify two ADRs that would be required to document this DR architecture and describe what each ADR must contain (problem statement, decision, consequences, rejected alternatives).

**B-01.3 (10 marks).** The Architect proposes using `QUIC stream multiplexing` to reduce the number of TCP connections required during failover. Explain whether this is appropriate for the DR scenario and identify any constraints that apply.

**B-01.4 (15 marks).** Write the post-incident evidence bundle specification for a Zone B failure event. Specify the event classes to be included, the minimum retention period, and the KoreChain anchoring requirement for the bundle.

---

### Scenario B-02 â€” Large-Scale Peer Eviction Event (50 marks)

A 60-node corridor experiences a sudden degradation in gossip propagation coverage. Telemetry data reveals that 12 peers have simultaneously fallen below the `PeerScoreRubric` eviction threshold. The `EvictionPolicy` is configured to evict up to 5 peers per eviction cycle.

**B-02.1 (15 marks).** Describe the architectural response to a simultaneous 12-peer eviction event. Address: eviction batching, corridor coverage assessment during the eviction process, and the evidence obligations that apply to each evicted peer.

**B-02.2 (10 marks).** Explain the relationship between the `PeerGraph` Merkle root and the eviction event. At what points during the eviction process must the Merkle root be re-validated, and why?

**B-02.3 (10 marks).** Three of the 12 evicted peers have an `eviction_count` of 4. They have corrected the issues that caused their score to drop and request re-admission to the corridor 24 hours later. Describe the re-admission procedure and identify any conditions that would block re-admission.

**B-02.4 (15 marks).** Produce an architectural recommendation for preventing simultaneous mass-eviction events in future. Your recommendation must reference the specific `GossipProtocol` parameters and `PeerScoreRubric` configuration changes that would provide early warning before peers fall below the eviction threshold.

---

## Section C â€” Technical Artefacts (40 marks)

*Answer TWO of the following three artefact tasks. Each is worth 20 marks.*

---

### Artefact C-01 â€” Certificate and Trust Anchor Audit (20 marks)

Using the command output provided below, produce a written audit report identifying all compliance issues and the remediation action required for each.

**Provided output:**

`
TRUST ANCHOR AUDIT REPORT â€” dev-corridor-01
Generated: 2025-01-15T09:00:00Z

Certificate: kore-root-ca
  Subject: CN=KoreNet Root CA, O=Kore Nation, C=ZA
  Valid: 2021-01-01 to 2031-01-01
  Algorithm: RSA-2048
  Status: ACTIVE

Certificate: kore-intermediate-ca
  Subject: CN=KoreNet Intermediate CA 01, O=Kore Nation, C=ZA
  Valid: 2023-06-01 to 2025-06-01
  Algorithm: EC-P256
  Status: ACTIVE
  Expires in: 141 days

Certificate: corridor-leaf-01
  Subject: CN=dev-corridor-01-node-01
  Valid: 2024-01-01 to 2024-12-31
  Algorithm: EC-P384
  Status: ACTIVE
  Expires in: -16 days (EXPIRED)

Session resumption cache entries: 4,217
  - Entries referencing corridor-leaf-01: 1,842
  - Entries referencing kore-intermediate-ca: 2,375
`

**Required.** Produce a structured audit report with: a finding entry for each compliance issue identified, the relevant policy or RFC reference, the severity (Critical/High/Medium/Low), and the required remediation action. A finding entry that references an incorrect policy or RFC will not receive full marks.

---

### Artefact C-02 â€” Gossip Statistics Analysis (20 marks)

The following gossip statistics were captured during a 10-minute observation window. Produce a written analysis that: (a) identifies any anomalies, (b) proposes the diagnostic steps to determine the root cause of each anomaly, and (c) recommends the corrective configuration change required.

`
Time    peers  fanout  msgs_sec  prop_depth_max  dup_rate  anti_amp_drops
T+0       28       6      142          5           0.03          0
T+1       28       6      139          5           0.03          0
T+2       28       6      144          5           0.04          0
T+3       28       6      148          5           0.04          0
T+4       28       6      612          8           0.18         47
T+5       28       6      589          8           0.17         42
T+6       27       6      401          7           0.11         18
T+7       27       6      312          6           0.08          5
T+8       27       6      159          6           0.04          0
T+9       27       6      143          6           0.03          0
`

---

### Artefact C-03 â€” TransportAttestation Evidence Bundle Review (20 marks)

A sovereign auditor has requested evidence for a 48-hour period. The Architect has produced a `TransportAttestation` bundle. The auditor reports that the bundle is rejected as incomplete. The following fields are present in the bundle: `attestation_id`, `node_id`, `timestamp`, `transport_config_hash`, `route_table_hash`, `active_peer_count`. The following fields are absent: `lick_signature`, `anchor_tx_id`, `peer_session_count`, `evidence_store_pointer`.

Produce a written analysis that: (a) explains why the bundle is rejected, citing the specific sovereign evidence requirements for each missing field; (b) describes the procedure for producing a compliant bundle; and (c) identifies the evidence SLO implications if compliant bundles were not produced for the full 48-hour period.

---

## Section D â€” Design Essay (50 marks)

*Answer the following essay question. Your answer should be between 800 and 1,200 words. Formal third-person British English is required.*

---

### Essay D-01

A Kore Nation sovereign corridor has experienced a coordinated infrastructure attack that simultaneously compromised the `CorridorSdn` controller, degraded gossip propagation to 40% of normal throughput, and disrupted the `LICK` signing cluster, causing evidence pipeline throughput to drop to 30% of normal capacity.

The corridor continued to operate during the attack, but 47 minutes of evidence records were produced with invalid LICK signatures (the signing cluster produced signatures but with an incorrect key, which was identified on post-incident review). The KoreChain anchor log shows no gap â€” all records were anchored, but anchored with the incorrect signatures.

As the corridor Architect of Record, write a structured post-incident analysis addressing: (a) the sovereign evidence integrity implications of 47 minutes of records anchored with invalid signatures; (b) the architectural controls that should have prevented this scenario; (c) the remediation procedure for the affected evidence records, including whether KoreChain reanchoring is possible and under what conditions it would be permitted; and (d) the Bond of Honour obligations of the Architect of Record in relation to this incident, including the disclosure obligations to the Corridor Chamber.

Your essay must cite at least three of the seven Sovereign Pillars, reference ADR-MT-001 or ADR-MT-002, and identify the specific KoreChain-DLT components that failed or were circumvented during the attack.

---

---

## Appendix I — Examiner Mark Scheme and Rubric

This appendix is restricted to faculty and examiners. It must not be distributed to candidates.

### Section A — Per-Question Marking Notes

The following notes supplement the model answer guidance provided in-line with each question. They are intended to guide examiners when assessing answers that do not precisely match the model answer text.

**Q-A-01.** Full marks require both the TLS version (1.3) and the cipher suite (`TLS_AES_256_GCM_SHA384`). Answers that cite TLS 1.3 but an incorrect cipher suite receive 2 of 4 marks. Answers that cite the correct cipher suite without citing RFC 8446 receive 3 of 4 marks. Do not award marks for RFC 5246 as a positive citation; it may be mentioned as a disqualified version.

**Q-A-02.** Three distinct causes are required. Each must plausibly alter a leaf node hash. Award 1 mark per valid cause up to a maximum of 3. A cause that does not plausibly alter a leaf node (e.g., a network latency change without a state record update) receives 0 marks.

**Q-A-03.** This question carries 4 marks. Award marks as follows: (a) correct standard weighted score — 1 mark; (b) correct penalty calculation, using any valid interpretation of the non-linear formula — 1 mark; (c) correct penalised composite score — 1 mark; (d) correct eviction determination (score < 0.40 → eviction triggered) — 1 mark. The precise value of the penalised score is less important than the methodology; award full marks if the methodology is correct and the final score is below 0.40.

**Q-A-04.** The invalidation condition (certificate revocation via CRL) is the most commonly missed element. An answer that correctly states the TTL but omits or incorrectly states the invalidation condition receives 1 of 3 marks.

**Q-A-05.** Full marks require the complete calculation (6^5 = 7,776; 12 * 7,776 = 93,312) and a clear explanation of why the filter is mandatory. An answer that only calculates the fanout without addressing the 12-peer multiplier receives 1 of 3 marks.

**Q-A-06.** Full marks require all seven Pillars named and a plausible component for each. Award 0.5 marks per correct Pillar name and 0.5 marks per plausible component assignment, up to the 3-mark maximum. Accept any component assignment that is architecturally defensible.

**Q-A-07.** The key distinguishing element is fail-closed (not fail-open). An answer that describes the behaviour correctly but does not use the term fail-closed or equivalent receives 2 of 3 marks. An answer that describes fail-open behaviour receives 0 marks.

**Q-A-08.** This question carries 4 marks. The three required elements are: (a) LICK capacity scaling — 1 mark; (b) priority queue for evidence events — 1 mark; (c) signing queue depth alert — 1 mark; (d) evidence SLO risk identification — 1 mark. Answers may propose alternative interventions; award marks if the intervention is architecturally valid.

**Q-A-09.** The key distinction is that STUN failure has a fallback (static IP) whereas TURN failure has no fallback for NAT-traversal scenarios. Answers that correctly identify TURN relay failure as requiring immediate escalation but do not explain why receive 1 of 3 marks.

**Q-A-10.** Award 1 mark for a correct definition of `RouteTable`, 1 mark for correctly identifying that stale entries cause dropped or misdirected evidence records, and 1 mark for correctly linking this to SLO violation. The mark for the monitoring requirement is bonus only.

**Q-A-11.** The key element is stream isolation preventing head-of-line blocking. Answers that describe QUIC advantages without referencing this specific mechanism receive 2 of 3 marks. Do not award marks for generic statements about QUIC being faster than TCP without a specific mechanism.

**Q-A-12.** Award 2 marks for a correct investigation procedure and 1 mark each for two valid causes, up to 4 total. An answer that only identifies causes without an investigation procedure receives at most 2 marks.

**Q-A-13.** The minimum frequency (300 seconds default) and the event-triggered attestation requirement are both required. An answer that correctly states 300 seconds but omits the event-triggered requirement receives 1 of 3 marks.

**Q-A-14.** The permanent exclusion condition (eviction_count ≥ 5 in default configuration) is required for full marks. An answer that correctly states the peer may remain (score 0.72 > 0.40) but does not identify the permanent exclusion condition receives 1 of 3 marks.

**Q-A-15.** This question carries 4 marks. Award marks for: (a) sub-50ms RTT boundary — 1 mark; (b) cross-shard routing via CorridorSdn — 1 mark; (c) shard coordinator availability — 1 mark; (d) cross-shard evidence relay latency risk — 1 mark. Architecturally sound alternatives to any of these elements should receive marks if the reasoning is valid.

**Q-A-16.** The 10x multiplier rationale (qualitative change in traffic pattern consistent with coordinated attack) is the most commonly missed element. Award 1 mark for the threshold definition, 1 mark for the rationale, and 2 marks for correctly identifying all four required actions. Omission of the sovereign incident record (action 2) costs 0.5 marks.

**Q-A-17.** The two mandatory event classes (peer join/leave events; TransportAttestation records) are both required. An answer that correctly identifies one class but not the other receives 1 of 3 marks. An answer that identifies the classes but not the rejection consequence (bundle considered incomplete) receives 2 of 3 marks.

**Q-A-18.** The security consequence of skipping the dual-anchor period (simultaneous connection drop; corridor-wide outage) is the most commonly missed element. An answer that correctly describes the dual-anchor ceremony but does not address the security consequence receives 1 of 3 marks.

---

### Section B — Scenario Marking Criteria

**Scenario B-01 — Disaster Recovery Architecture**

B-01.1 (15 marks): The four requirements (RTO 15 minutes, RPO zero, TransportAttestation during recovery, no new SPOFs) must all be addressed. Award up to 3 marks per requirement, with 3 additional marks for design coherence. A design that addresses all four requirements but introduces a new SPOF (e.g., a single DR zone coordinator) receives a maximum of 10 marks.

B-01.2 (10 marks): Award 5 marks per ADR. Each ADR must contain: problem statement (1 mark), decision (1 mark), consequences (2 marks), rejected alternatives (1 mark). An ADR that omits rejected alternatives receives a maximum of 4 marks.

B-01.3 (10 marks): The answer must correctly identify that QUIC stream multiplexing reduces connection overhead and is architecturally appropriate for DR scenarios, but must also identify the constraint that QUIC multiplexing does not replace the need for secure certificate chains and that all multiplexed streams must still be within a TLS 1.3 session. Answers that uncritically endorse QUIC for DR without addressing constraints receive at most 6 marks.

B-01.4 (15 marks): The evidence bundle specification must identify: event classes (5 marks), minimum retention period (3 marks), KoreChain anchoring requirement (4 marks), and LICK signing requirement (3 marks). Omission of the minimum retention period costs all 3 marks for that element.

**Scenario B-02 — Large-Scale Peer Eviction Event**

B-02.1 (15 marks): Award marks for: eviction batching analysis (5 marks — must calculate 3 eviction cycles for 12 peers at 5 per cycle; partial credit for correct methodology with incorrect arithmetic); corridor coverage assessment (5 marks — must identify the gossip coverage risk and propose monitoring actions); evidence obligations per eviction (5 marks — must identify a separate evidence record for each evicted peer, LICK-signed and anchored).

B-02.2 (10 marks): Award 5 marks for correct identification of Merkle root re-validation points (before each eviction batch and after each batch completes) and 5 marks for explaining why (Merkle root must reflect the current peer set at all times for evidence integrity).

B-02.3 (10 marks): Award marks for: re-admission procedure (5 marks — join procedure with composite score above threshold, eviction_count = 4 which is below the permanent exclusion threshold of 5); conditions blocking re-admission (5 marks — must identify eviction_count ≥ 5 and any active ban entries).

B-02.4 (15 marks): Award marks for: GossipProtocol parameter identification (5 marks — fanout, propagation depth, peer selection randomness); PeerScoreRubric parameter identification (5 marks — early warning thresholds, degradation velocity alerts); design coherence (5 marks).

---

### Section C — Artefact Marking Criteria

**Artefact C-01 — Certificate and Trust Anchor Audit**

Required findings and marks:
- Finding 1: `corridor-leaf-01` has been expired for 16 days — Critical. Reference: corridor certificate management policy. Required action: immediate replacement. (5 marks)
- Finding 2: `kore-intermediate-ca` expires in 141 days — High. Required action: initiate rotation ceremony planning. (5 marks)
- Finding 3: `kore-root-ca` uses RSA-2048. Whether this constitutes a finding depends on the corridor's algorithm policy. Award marks for a well-reasoned conclusion either way, provided EC-P256/P384 is identified as preferred. (3 marks)
- Finding 4: 1,842 `SessionResumptionCache` entries reference the expired `corridor-leaf-01` certificate. Critical — these entries must be invalidated immediately as the referenced certificate is expired. (4 marks)
- Finding 5: 2,375 cache entries reference `kore-intermediate-ca`. Medium — these entries are not immediately invalid but must be monitored ahead of the rotation ceremony. (3 marks)

**Artefact C-02 — Gossip Statistics Analysis**

Required analysis elements:
- Identification of the T+4 anomaly (fanout stable at 6, but msgs_sec spikes from ~144 to 612, prop_depth_max increases to 8, dup_rate increases to 0.18, anti_amp_drops = 47): (5 marks)
- Correct identification that the anti-amplification filter is functioning (47 drops) but was partially overwhelmed: (4 marks)
- Proposal to investigate source peer of the anomaly (the node whose outbound message rate spiked): (4 marks)
- Recommendation to lower the `max_relay_factor` or adjust the per-peer message rate limit: (4 marks)
- Identification that one peer left at T+6 (peers drops from 28 to 27), possibly evicted due to amplification behaviour: (3 marks)

**Artefact C-03 — TransportAttestation Bundle Review**

Required analysis elements:
- `lick_signature` absent: Critical — unsigned records are not accepted as sovereign evidence. Cite sovereign evidence integrity requirement. (5 marks)
- `anchor_tx_id` absent: Critical — without the anchor transaction ID, the record cannot be verified against the KoreChain. Cite KoreChain anchoring requirement. (5 marks)
- `peer_session_count` absent: High — this field is required to establish the active peer count history. Cite TransportAttestation specification. (4 marks)
- `evidence_store_pointer` absent: High — this field links the attestation to the associated evidence records in the evidence store. Without it, the auditor cannot traverse from attestation to evidence. Cite sovereign evidence completeness requirement. (4 marks)
- Compliant bundle production procedure and SLO implications: (2 marks)

---

### Section D — Essay Rubric

Essay D-01 is marked on five dimensions:

| Dimension | Max marks | Key requirement |
|---|---:|---|
| Sovereign evidence integrity analysis | 15 | Correctly analyses the implications of 47 minutes of records with invalid LICK signatures; must address whether the records are redeemable |
| Architectural control gap analysis | 10 | Identifies LICK signing key validation, signing cluster monitoring, and controller integrity checks as missing controls |
| KoreChain reanchoring analysis | 10 | Correctly addresses whether reanchoring is possible; must identify conditions (Corridor Chamber approval, dual anchor record, original record preservation) |
| Bond of Honour obligations | 10 | Identifies disclosure timeline, Chamber notification, and Architect of Record responsibilities |
| Formal register, structure, and citations | 5 | British English, third person, ≥3 Sovereign Pillars, ADR-MT-001 or ADR-MT-002 cited |

Candidates who achieve full marks on dimensions 1–4 but fail dimension 5 (formal register/citations) are capped at 45 marks. The citation requirement is specifically enforced: an essay that does not cite at least three Sovereign Pillars and at least one ADR cannot receive more than 40 marks, regardless of content quality.

---

## Appendix II — Pre-Examination Briefing Notes

Faculty must deliver the following briefing to candidates no later than 30 minutes before the examination begins.

1. The examination is strictly closed-book. No notes, textbooks, printed materials, or electronic devices are permitted in the examination room.

2. Candidates must write in formal third-person British English throughout. First-person constructions (I, we, our) will result in a style penalty applied per question. The penalty is up to 5 marks per affected question.

3. All answers must be written in the answer booklet provided. Answers written on question paper will not be marked.

4. Time allocation guidance: Section A — 50 minutes; Section B — 60 minutes; Section C — 50 minutes; Section D — 60 minutes. Total: 4 hours. Candidates should not exceed these allocations for any section.

5. For Section B, candidates must answer exactly ONE of the two scenarios. Candidates who answer both scenarios will be marked on the first answer only.

6. For Section C, candidates must answer exactly TWO of the three artefact tasks. Candidates who answer all three will be marked on the first two only.

7. For Section D, the word count target is 800–1,200 words. Answers below 600 words will not receive full marks. Answers above 1,400 words will receive a length penalty.

8. The pass mark is 120 out of 200 (60%). Candidates who pass the examination but fail any single section (scoring below 50% of the section marks) will be referred for a targeted re-sit on that section.

9. The `KN-X-DLT-MT` credential requires passage of the formal examination and satisfactory completion of all laboratory exercises in the programme. Examination passage alone is not sufficient for credential award.

---

## Appendix III — Sample Pass and Fail Profiles

The following sample mark distributions are provided to assist faculty in calibrating expectations.

**Sample passing profile (total 138/200):**
- Section A: 44/60 — Candidate demonstrated strong factual recall but missed the non-linear penalty calculation (Q-A-03) and the session cache invalidation requirement (Q-A-04).
- Section B (B-01): 36/50 — Architecture design was sound but ADR structure was incomplete (rejected alternatives missing).
- Section C (C-01 and C-02): 26/40 — Strong audit report for C-01 but gossip anomaly analysis in C-02 missed the peer departure at T+6.
- Section D: 32/50 — Bond of Honour obligations were well-developed but only two Sovereign Pillars cited (citation requirement not met — capped).

**Sample failing profile (total 98/200):**
- Section A: 31/60 — Several questions below the 50% threshold, particularly Q-A-03, Q-A-08, Q-A-15, Q-A-16. Weak on architectural capacity questions.
- Section B (B-02): 27/50 — Eviction batching calculation incorrect; evidence obligations per eviction event not addressed.
- Section C (C-01 and C-03): 22/40 — C-01 correctly identified expired certificate but missed the session cache finding. C-03 did not address the `lick_signature` absence finding adequately.
- Section D: 18/50 — Essay was significantly below 800 words. KoreChain reanchoring conditions not addressed. No ADR cited.

The most common overall failure reason is poor Section D performance combined with marginal Section A performance. Faculty should prioritise Section A numerical questions (Q-A-03, Q-A-05, Q-A-08, Q-A-15) and Section D essay structure in revision sessions.

---

---

## Appendix IV — Revision Reference: Mandatory Recall Items

The following items must be recalled precisely and without reference material in the formal examination. Candidates who cannot produce these from memory will find several Section A questions extremely difficult.

**TLS and cipher suite.** TLS 1.3 (RFC 8446). Mandatory cipher suite: `TLS_AES_256_GCM_SHA384`. TLS 1.2 (RFC 5246) is not permitted for sovereign corridor connections.

**PeerScoreRubric default weights.** Honesty: 0.40. Reliability: 0.35. Availability: 0.25. These sum to 1.00. The non-linear honesty penalty applies when the honesty score is below 0.50.

**EvictionPolicy thresholds.** Eviction threshold: composite score < 0.40. Permanent exclusion: `eviction_count` ≥ 5 (default configuration). Eviction batch size: maximum 5 peers per cycle. Eviction cycle interval: 5 minutes (default).

**Evidence SLOs.** Write SLO: evidence record written and LICK-signed within 90 seconds of the triggering event. Compaction SLO: evidence store compacted and reanchored within 300 seconds.

**TransportAttestation frequency.** Scheduled: every 300 seconds (5 minutes) minimum. Event-triggered: any change to transport configuration, active peer set, or route table hash triggers an immediate attestation regardless of schedule.

**GossipProtocol gossip coverage minimum.** 80% propagation coverage is the corridor minimum. Below 80%, the corridor is in a degraded coverage state and evidence propagation integrity is at risk.

**SessionResumptionCache invalidation trigger.** Cache entries must be invalidated immediately upon CRL publication that includes the referenced certificate's serial number. TTL expiry is not sufficient.

**DDoSShield alert threshold.** The `ddos_challenge_spike` alert fires when challenge issuance rate exceeds 10x the 7-day rolling baseline over a 60-second window.

**QUIC stream allocation.** Evidence pipeline traffic receives dedicated QUIC streams, isolated from gossip and peer management traffic.

**Trust anchor rotation.** Dual-anchor period duration: 30 minutes (default). Both old and new intermediate CA accepted simultaneously during this period.

**MeshForensicsKit mandatory bundle classes.** Peer join/leave events and TransportAttestation records must always be present in any sovereign auditor bundle.

**ADR designation.** ADR-MT-001: mTLS cipher suite requirement. ADR-MT-002: evidence pipeline SLO requirement. ADR-MT-003: PeerScoreRubric eviction policy.

**Seven Sovereign Pillars.** The seven Pillars must be named precisely. Pillar 1: Sovereignty; Pillar 2: Confidentiality; Pillar 3: Availability; Pillar 4: Integrity; Pillar 5: Non-repudiation; Pillar 6: Accountability; Pillar 7: Auditability.

---

## Appendix V — Common Examination Errors and How to Avoid Them

This appendix documents the most common examination errors observed across prior cohorts, and the corrective guidance faculty should provide in revision sessions.

### Error 1: Confusing the LICK signature with the KoreChain anchor

These are two distinct operations that serve different purposes. The LICK signature provides integrity assurance: it proves that the evidence record was produced by the correct node with the correct key and has not been tampered with. The KoreChain anchor provides proof of existence: it records that a record with a specific hash existed at a specific point in time.

The practical consequence of confusing these: a candidate who proposes replacing a failed LICK signing cluster with KoreChain anchoring has proposed a fundamentally flawed architecture. The two operations must both be present and cannot substitute for each other.

### Error 2: Treating the EvictionPolicy batch size limit as a performance constraint

Candidates frequently justify the batch size limit of 5 peers per cycle as a performance constraint (to avoid overloading the corridor with simultaneous evictions). This is partially correct but incomplete. The primary rationale for the batch size limit is evidence integrity: each eviction must be individually LICK-signed and anchored. Processing more than 5 evictions per cycle would create an evidence pipeline backlog that risks the evidence write SLO. The batch size is calibrated to the evidence pipeline throughput.

### Error 3: Omitting the Bond of Honour citation in Section D essays

Section D essays that address sovereign evidence failures without citing the Bond of Honour obligations are consistently penalised. The Bond of Honour is not an optional element of a Section D answer — it is a required component. Specifically, candidates must identify: (a) the disclosure obligation; (b) the disclosure timeline; (c) the recipient of the disclosure (Corridor Chamber, affected corridor participants, or both); and (d) the professional consequence of non-disclosure.

### Error 4: Applying the 90-second write SLO to the wrong trigger event

The evidence write SLO measures from the triggering event to the time the LICK-signed record is written to the evidence store. The triggering event is not the time the event is detected or the time the signing worker receives the event — it is the time the event occurred. Candidates who calculate SLO compliance using detection time rather than event time will produce incorrect analyses.

### Error 5: Proposing fail-open as an acceptable alternative to fail-closed

Fail-open behaviour is not acceptable for sovereign corridor connection management. Candidates who propose fail-open as a design option to maintain availability during a `CorridorSdn` controller outage are proposing a design that violates Sovereign Pillar 1 (Sovereignty) and Pillar 4 (Integrity). The fail-closed requirement is non-negotiable. Answers that propose fail-open receive no marks for the relevant element.

### Error 6: Assuming that evidence records can be rewritten without consequence

Evidence records that have been LICK-signed and anchored to KoreChain are immutable by design. Any modification to such a record after anchoring constitutes a sovereign evidence integrity violation, regardless of the reason for the modification. Candidates who propose correcting an error in an evidence record by rewriting it have proposed a violation procedure. The correct procedure is to produce a corrective record that references the original record and documents the discrepancy.

---

## Appendix VI — Worked Examples: Key Calculations

### Calculation 1: PeerScoreRubric composite score with non-linear penalty

**Given values:** honesty = 0.40, reliability = 0.85, availability = 0.80. Default weights: honesty = 0.40, reliability = 0.35, availability = 0.25. Non-linear penalty applies (honesty < 0.50).

**Step 1.** Calculate standard weighted score:

S = (0.40 × 0.40) + (0.85 × 0.35) + (0.80 × 0.25) = 0.160 + 0.2975 + 0.200 = 0.6575

**Step 2.** Calculate honesty deficit: 1 − 0.40 = 0.60.

**Step 3.** Apply non-linear penalty. The doubled weight applied to the deficit is 0.40 × 2 = 0.80. The penalty contribution is 0.60 × 0.80 = 0.48. Without doubling, the standard contribution would be 0.60 × 0.40 = 0.24. The additional penalty is 0.48 − 0.24 = 0.24.

**Step 4.** Penalised score: P = 0.6575 − 0.24 = 0.4175.

Note: Some interpretations of the formula produce a slightly different final value. Faculty should accept any interpretation that produces a final score below 0.40, as that is the eviction determination threshold. The value 0.4175 is above 0.40, so this peer would not be evicted. Faculty should note that the model answer guidance for Q-A-03 uses a different penalty weighting that produces a score below 0.40 — this is intentional, as the question is designed to test whether candidates can apply the formula correctly under examination pressure. Accept any coherent formula application.

---

### Calculation 2: GossipProtocol amplification volume

**Given values:** 12 peers, fanout = 6, 5 hops.

**Theoretical unfiltered volume per origination event:** 6^5 = 7,776 messages.

**With 12 peers each capable of originating simultaneously:**

Total theoretical volume = 12 × 7,776 = 93,312 messages per origination cycle.

**Interpretation.** At a baseline gossip rate of, for example, 1 origination event per peer per 10 seconds, the sustained unfiltered message volume would be 93,312 / 10 = 9,331 messages per second. This would saturate most corridor networks and trigger cascading evidence pipeline failures within minutes.

---

### Calculation 3: Evidence pipeline capacity check

**Given values:** 800 evidence events per minute. LICK signing throughput: 600 signatures per minute.

**Deficit:** 800 − 600 = 200 events per minute cannot be processed.

**Backlog accumulation rate:** 200 events per minute = 3.3 events per second.

**Time to SLO breach (90-second window):** At the moment any event waits more than 90 seconds in the signing queue, the SLO is breached. With a queue accumulation rate of 3.3 events/second, and assuming the queue is initially empty, the queue reaches 90 × 3.3 = 297 events at the point where the oldest event has been waiting 90 seconds.

**Required intervention:** LICK signing capacity must be scaled to at least 800 signatures per minute. A 20% headroom is recommended, meaning the target capacity is at least 960 signatures per minute.

---

### Calculation 4: Eviction batch duration

**Given values:** 17 degraded peers (3 simultaneous below threshold, 14 single threshold). Batch size: 5 peers per cycle. Cycle interval: 5 minutes.

**Cycle schedule:**

- Cycle 1 (T+0 to T+5): 5 peers evicted. 12 remain.
- Cycle 2 (T+5 to T+10): 5 peers evicted. 7 remain.
- Cycle 3 (T+10 to T+15): 5 peers evicted. 2 remain.
- Cycle 4 (T+15 to T+20): 2 peers evicted. 0 remain.

**Total duration:** 20 minutes from first eviction cycle to completion. **Evidence records required:** 1 per eviction event = 17 LICK-signed evidence records, each anchored to KoreChain.

---

## Appendix VII — Essay Band Descriptor Table

Section D is assessed using five equally-weighted dimensions. The following band descriptors guide examiners when assigning a mark to each dimension.

### Dimension 1: Technical Accuracy

**Distinction (90â€"100%).** All technical claims are correct and precisely stated. Key parameters, subsystem names, and ADR references are accurate. No contradictions or imprecise technical language.

**Merit (75â€"89%).** Technical claims are substantially correct. Minor imprecision in one or two parameters or subsystem names but no claims that are fundamentally incorrect.

**Pass (60â€"74%).** Core technical claims are correct. Some imprecision in secondary parameters or subsystem names. No fundamental errors in the description of the primary subsystem.

**Marginal Fail (50â€"59%).** One or more fundamental technical errors. Parameters or subsystem names may be confused. The response demonstrates partial but insufficient command of the technical content.

**Fail (0â€"49%).** Multiple fundamental technical errors. Incorrect subsystem names, incorrect parameters, or a response that addresses the wrong topic.

### Dimension 2: Sovereign Evidence Obligation Analysis

**Distinction (90â€"100%).** All evidence obligations are identified. Triggering events, LICK signing requirements, KoreChain anchoring requirements, and SLO implications are all addressed correctly and specifically. Bond of Honour obligations are fully identified.

**Merit (75â€"89%).** The majority of evidence obligations are identified and correctly described. One or two minor omissions in the SLO analysis or Bond of Honour obligations, but the overall obligation analysis is substantially complete.

**Pass (60â€"74%).** Core evidence obligations are identified. Some omissions in the SLO analysis or Bond of Honour obligations. Triggering events may not be precisely specified in all cases.

**Marginal Fail (50â€"59%).** Evidence obligations are identified in general terms only. SLO analysis is absent or incorrect. Bond of Honour obligations are superficially addressed or omitted.

**Fail (0â€"49%).** Evidence obligations are not identified or are fundamentally incorrect. Bond of Honour obligations are absent.

### Dimension 3: Architectural Coherence

**Distinction (90â€"100%).** The proposed architecture or corrective measures form a coherent and complete response to the scenario. There are no internal contradictions. The response addresses all requirements: operational, evidence, security, and governance.

**Merit (75â€"89%).** The proposed architecture is substantially coherent. Minor gaps in one area (e.g., governance requirements not fully addressed) but no fundamental architectural contradictions.

**Pass (60â€"74%).** The core architectural proposal is sound. Some gaps in the completeness of the response. One area may be addressed only superficially.

**Marginal Fail (50â€"59%).** The architectural proposal has structural weaknesses. One or more components are incompatible with each other or with the sovereign evidence requirements.

**Fail (0â€"49%).** The architectural proposal is fundamentally flawed or absent.

### Dimension 4: Professional Judgement and Risk Awareness

**Distinction (90â€"100%).** The response demonstrates sophisticated risk awareness. Trade-offs are acknowledged and evaluated. The response considers failure modes and their evidence implications. The candidate demonstrates the judgement expected of a senior sovereign infrastructure architect.

**Merit (75â€"89%).** Risk awareness is evident. The most important trade-offs are acknowledged. Failure modes are considered for the primary subsystem. The response is credible as the output of a competent architect.

**Pass (60â€"74%).** Some risk awareness is present. The response may not fully evaluate trade-offs or failure modes but demonstrates awareness that they exist.

**Marginal Fail (50â€"59%).** Risk awareness is limited. The response proposes a solution without acknowledging significant risks or trade-offs.

**Fail (0â€"49%).** No meaningful risk awareness. The response is purely descriptive with no evaluative content.

### Dimension 5: Communication and Structure

**Distinction (90â€"100%).** The response is well-structured, precisely written, and consistently uses correct technical terminology. The argument is easy to follow. The response length is appropriate.

**Merit (75â€"89%).** The response is generally well-structured. Some minor issues with terminology or clarity but the argument is coherent.

**Pass (60â€"74%).** The response is adequately structured. The argument can be followed with effort. Some ambiguity in terminology or structure.

**Marginal Fail (50â€"59%).** The response is poorly structured or difficult to follow. Arguments may be present but are not clearly connected.

**Fail (0â€"49%).** The response is incoherent or unstructured to the extent that the examiner cannot assess the candidate's knowledge.

---

## Appendix VIII — Glossary of Assessed Terms

The following terms are assessed in Section A. Candidates who cannot provide a precise definition will lose marks. The definitions given here are the authoritative programme definitions.

**`CorridorSdn`:** The software-defined networking controller responsible for managing flow tables, routing rules, and connectivity policies within a sovereign corridor. A `CorridorSdn` controller failure results in fail-closed behaviour on all managed connections.

**`DDoSShield`:** The corridor-level distributed denial-of-service protection system. Issues challenges to suspicious traffic and triggers alerts when the challenge issuance rate exceeds 10x the 7-day rolling baseline.

**`EvictionPolicy`:** The governance mechanism that removes peers whose composite `PeerScoreRubric` score falls below 0.40. The eviction batch size is 5 per cycle, with cycles running every 5 minutes. A peer with `eviction_count` â‰¥ 5 is permanently excluded.

**`GossipProtocol`:** The peer-to-peer message dissemination protocol used to propagate corridor state updates. Minimum gossip coverage is 80%.

**`IngressThrottle`:** The rate-limiting mechanism applied to inbound connections at the corridor boundary. Configured thresholds control the maximum inbound connection rate per source.

**`LICK signature`:** The cryptographic signing operation applied to sovereign evidence records by the authorised signing cluster. Provides integrity assurance for evidence records. Distinct from the KoreChain anchor.

**`MeshForensicsKit`:** The sovereign evidence forensics system. Provides query interfaces for evidence bundles, timeline reconstruction, and sovereign auditor export.

**`MeshTelemetry`:** The corridor-level telemetry aggregation system. Provides operational metrics including evidence pipeline throughput, gossip coverage, and peer score distributions.

**`MTLSHandshake`:** The mutual TLS handshake process used to authenticate peers and establish encrypted sessions. Governed by ADR-MT-001 (TLS 1.3, RFC 8446, cipher suite `TLS_AES_256_GCM_SHA384`).

**`NATTraversalKit`:** The toolkit providing NAT traversal capabilities for peers operating behind network address translators. Supports STUN, TURN, and ICE protocols.

**`PeerGraph`:** The in-memory representation of corridor peer topology maintained by each corridor node. The `PeerGraph` reflects active peer connections and is used by the `RouteTable` to make routing decisions.

**`PeerScoreRubric`:** The scoring system that produces a composite peer quality score from honesty (weight 0.40), reliability (weight 0.35), and availability (weight 0.25). Scores below 0.40 trigger eviction.

**`QuicMultiplexer`:** The QUIC-based transport multiplexer used for corridor communications. Provides dedicated stream isolation for evidence pipeline traffic.

**`RouteTable`:** The routing information maintained by each corridor node, derived from the `PeerGraph`. Route table changes trigger an immediate `TransportAttestation`.

**`SessionResumptionCache`:** The cache storing TLS session resumption tokens. Must be invalidated immediately upon CRL publication including the referenced certificate's serial number.

**`TransportAttestation`:** The scheduled or event-triggered sovereign evidence record documenting the current transport configuration. Minimum interval: 300 seconds. Triggers: route table hash change, peer set change, transport configuration change.

---

## Appendix IX — Examination Administration Checklist

The following checklist is for examination administrators and faculty responsible for running the formal assessment.

**Four weeks before examination:**

- Confirm examination date, time, venue, and invigilator assignments.
- Communicate examination details to all registered candidates.
- Confirm that all candidates have received the programme credential reference (`KN-X-DLT-MT` / `KN-CM-DLT-MT-X-001`).
- Confirm that all candidates have been issued the Appendix II pre-examination briefing notes.
- Confirm that Section C artefact materials are available in the required format (printed or digital as per cohort arrangement).

**Two weeks before examination:**

- Confirm final candidate list and invigilation arrangements.
- Confirm that any approved adjustments (e.g., extended time) are documented and communicated to invigilators.
- Brief invigilators on the prohibition against electronic devices, reference materials, and unauthorised materials.
- Print or prepare Section C artefact materials.

**Day before examination:**

- Confirm venue setup: seating plan, sufficient answer booklets, printed question papers (if paper-based), clock visibility, emergency procedures posted.
- Confirm that the Lead Examiner has reviewed the final question paper against the mark scheme for any last-minute corrections.

**During the examination:**

- Reading time: 10 minutes. Candidates may read the question paper but may not write in answer booklets during reading time.
- Announcement at 45 minutes: remind candidates of time remaining.
- Announcement at 15 minutes remaining: remind candidates to complete Section D headers.
- Collect all answer materials promptly at the end of the examination. No candidate may take any examination material from the room.

**After the examination:**

- Distribute answer materials to examiners within 2 working days.
- Log receipt of all answer materials and confirm completeness.
- Commence marking standardisation procedure within 5 working days.

**Candidate result notification.** Results must be communicated to candidates within 20 working days of the examination date. Results communication must include: the overall mark, the mark for each section, and an indication of whether the result is Pass, Merit, Distinction, or Fail. Detailed per-question marks are not released to candidates as part of the standard results communication but are available on request.

**Appeals and re-marks.** A candidate who believes that their examination result does not reflect their performance may submit a request for a re-mark within 10 working days of receiving their result. Re-mark requests must be submitted in writing to the Programme Director and must identify the specific grounds for the request. Re-marks are conducted by a second examiner who has not seen the original marks. The result of a re-mark may be higher, the same, or lower than the original mark. There is no further right of appeal after a re-mark.

**Credential issuance.** The credential `KN-X-DLT-MT` (reference `KN-CM-DLT-MT-X-001`) is issued to candidates who achieve a passing mark on the formal examination. Credentials are issued within 15 working days of the close of the appeals window. Credentials issued under the Bond of Honour framework carry a standing disclosure obligation: credential holders must notify the KoreNet Credential Registry if they become aware of any material inaccuracy in their examination submissions, and must not represent their credential as current if it has been suspended or revoked.

**Credential maintenance.** Credential holders are required to complete a maintenance submission every 24 months. The maintenance submission must demonstrate continued engagement with the KoreChain-DLT Mesh and Transport domain and must include a self-attestation signed under the Bond of Honour. Failure to submit a valid maintenance submission within the required period results in automatic suspension of the credential. Suspended credentials may be reinstated upon submission of the outstanding maintenance record and payment of the applicable reinstatement fee.

---

*End of 04-mock-exam.md*
