$f = "C:\Code\KoreNet\KoreNet\docs\whitepapers\courses\korechain-dlt\mesh-transport\architect\04-mock-exam.md"
$content = @"
# KoreChain-DLT Mesh & Transport Architect — Mock Examination

**Credential:** ``KN-X-DLT-MT``
**Reference:** ``KN-CM-DLT-MT-X-001``
**Duration:** 4 hours (closed-book)
**Total marks:** 200
**Pass mark:** 120 (60%)

Candidates must answer ALL questions in Section A, ONE scenario in Section B, TWO artefacts in Section C, and the essay in Section D. Answers must be written in formal third-person British English. First-person voice will result in a style penalty of up to 5 marks per question.

---

## Section A — Knowledge and Reasoning (60 marks)

*Answer all 18 questions. Marks are shown beside each question.*

---

**Q-A-01 (4 marks).** Identify the TLS version and cipher suite that are mandatory for sovereign corridor peer connections. State the relevant RFC and explain why cipher suite selection is constrained at the sovereign level.

**Model answer guidance.** TLS 1.3 (RFC 8446); cipher suite ``TLS_AES_256_GCM_SHA384``. The constraint exists because the Corridor Chamber requires that all sovereign corridor communications use AEAD ciphers with 256-bit keys, ensuring confidentiality and integrity against adversaries capable of long-term decryption. Forward secrecy via ephemeral key exchange (ECDHE) is mandated to ensure that recorded traffic cannot be decrypted if long-term keys are later compromised. RFC 5246 (TLS 1.2) is cited as a historical reference only and is not permitted for new corridor deployments.

---

**Q-A-02 (3 marks).** A ``PeerGraph`` Merkle root changes between two consecutive snapshots taken 30 seconds apart. No new peers have joined or left the corridor during this period. Identify three causes that could produce this outcome.

**Model answer guidance.** Acceptable causes: (1) a peer's health or score record was updated, altering a leaf node; (2) a peer's ``last_seen`` timestamp was refreshed, altering a leaf node; (3) a peer's ``amplification_rate`` or other dynamic metric changed, altering a leaf node. Additional acceptable causes: route table update, evidence record compaction event that updates a peer's evidence pointer.

---

**Q-A-03 (4 marks).** The ``PeerScoreRubric`` honesty dimension uses a non-linear penalty for scores below 0.50. A peer has an honesty score of 0.40, a reliability score of 0.85, and an availability score of 0.80. The default weights are honesty: 0.40, reliability: 0.35, availability: 0.25. The non-linear penalty doubles the weight applied to the honesty deficit (1 - honesty_score) when honesty < 0.50. Calculate the composite score and state whether this peer would be evicted under ADR-MT-003.

**Model answer guidance.** Standard weighted score = (0.40 * 0.40) + (0.85 * 0.35) + (0.80 * 0.25) = 0.16 + 0.2975 + 0.20 = 0.6575. However, the non-linear penalty: honesty deficit = 1 - 0.40 = 0.60; doubled weight applied = 0.60 * 0.40 * 2 = 0.48 penalty. Penalised score = 0.6575 - (0.48 - 0.40 * 0.40) = 0.6575 - (0.48 - 0.16) = 0.6575 - 0.32 = 0.3375. ADR-MT-003 eviction threshold is 0.40; composite score of 0.3375 < 0.40, therefore eviction is triggered. Faculty note: accept any correct interpretation of the non-linear penalty formula that results in a score below 0.40.

---

**Q-A-04 (3 marks).** Define ``SessionResumptionCache`` TTL and describe the condition under which a cache entry must be invalidated before TTL expiry.

**Model answer guidance.** The ``SessionResumptionCache`` TTL is defined in the corridor configuration. Cache entries must be invalidated immediately (before TTL expiry) when the certificate associated with the session is revoked. Specifically, upon CRL publication that includes the revoked certificate's serial number, all cache entries associated with that certificate must be purged regardless of remaining TTL. Failure to invalidate revoked-certificate cache entries constitutes a sovereign security failure.

---

**Q-A-05 (3 marks).** The ``GossipProtocol`` anti-amplification filter limits the maximum messages per second a single peer may generate. Calculate the theoretical unfiltered message volume for a corridor with 12 peers and a fanout of 6 over 5 hops, and explain why the anti-amplification filter is mandatory.

**Model answer guidance.** Theoretical unfiltered volume: 6^5 = 7,776 messages per origination event. With 12 peers each capable of originating, the total potential volume is 12 * 7,776 = 93,312 messages per origination cycle. The anti-amplification filter is mandatory because without it a single malicious or malfunctioning peer can trigger a self-amplifying cascade that saturates corridor bandwidth and degrades evidence pipeline throughput, potentially causing evidence SLO violations.

---

**Q-A-06 (3 marks).** State the seven Sovereign Pillars. For each Pillar, identify the primary KoreChain-DLT component responsible for satisfying it.

**Model answer guidance.** Full credit requires all seven Pillars named and a plausible primary component for each. Accept any component assignment that is consistent with the handbook. Common omissions: Pillar 5 (Non-repudiation) and Pillar 7 (Auditability). Pillar 5 is primarily satisfied by ``TransportAttestation``; Pillar 7 by ``MeshForensicsKit`` and KoreChain anchoring.

---

**Q-A-07 (3 marks).** Describe the ``CorridorSdn`` fail-closed behaviour and justify it from a sovereign security perspective.

**Model answer guidance.** When the ``CorridorSdn`` controller is unreachable, the ``KoreBridge`` nodes enter fail-closed mode: they honour the last-known flow table and reject all new connection requests that cannot be verified against the flow table. New connections are rejected rather than allowed (fail-open) because a sovereign corridor must maintain a known and verified participant set at all times. An unverified participant entering the corridor during a controller outage would produce an evidence chain gap, violating Pillar 4 (Integrity) and Pillar 7 (Auditability).

---

**Q-A-08 (4 marks).** A corridor generates 800 evidence events per minute. The LICK signing system has a maximum throughput of 600 signatures per minute. Describe the architectural intervention required and identify the evidence SLO risk if the intervention is not applied.

**Model answer guidance.** The LICK signing capacity must be scaled to exceed the evidence event rate. Required actions: (1) add LICK signing workers to the signing cluster until throughput exceeds 800 signatures per minute; (2) implement a priority queue so that high-priority evidence events (e.g., peer join/leave, TransportAttestation) are signed before lower-priority events during transient overload; (3) implement a signing queue depth alert at 70% capacity (420 events backlog). Without intervention, the evidence pipeline will accumulate a backlog, and evidence records will not be written within the 90-second write SLO. Persistent overload will also cause anchor delays, violating the 300-second compaction SLO.

---

**Q-A-09 (3 marks).** Explain the difference between a STUN address discovery failure and a TURN relay failure in the ``NATTraversalKit``. Which failure requires immediate escalation?

**Model answer guidance.** STUN failure: the ``NATTraversalKit`` cannot determine the node's public IP address because the STUN server is unreachable or returns an incorrect mapping. TURN failure: the ``NATTraversalKit`` cannot establish a relay session because the TURN server is unreachable or authentication fails. TURN relay failure requires immediate escalation because it prevents the affected node from establishing any corridor connection through NAT, which may isolate the node from the corridor entirely. STUN failure may be tolerated if the node's IP address is known through an alternative mechanism (e.g., static configuration or DNS), but TURN failure has no fallback.

---

**Q-A-10 (3 marks).** Define ``RouteTable`` and explain the consequence of a stale route table entry for evidence pipeline throughput.

**Model answer guidance.** The ``RouteTable`` is the component responsible for maintaining current next-hop information for all active corridor peers. A stale entry (one that references a peer endpoint that is no longer valid) causes outbound evidence records routed via that entry to be delivered to the wrong endpoint or dropped. Dropped evidence records increase the backlog in the evidence pipeline and, if not recovered promptly, result in evidence SLO violations. The corridor's route consistency monitor must detect stale entries within the ``RouteTable`` refresh interval and trigger re-discovery.

---

**Q-A-11 (3 marks).** State the ``QuicMultiplexer`` stream allocation policy for evidence pipeline traffic and explain why QUIC stream isolation is preferable to TLS-over-TCP for sovereign corridor communications.

**Model answer guidance.** The ``QuicMultiplexer`` allocates dedicated streams to evidence pipeline traffic, separating it from gossip and peer management traffic. Stream isolation prevents head-of-line blocking: in TLS-over-TCP, a single lost packet stalls all multiplexed streams on the connection, whereas in QUIC, a lost packet on one stream does not affect other streams. For the evidence pipeline, which has strict write SLO requirements, stream isolation ensures that gossip amplification events or peer management storms do not delay evidence records.

---

**Q-A-12 (4 marks).** A ``MeshTelemetry`` query returns a gap in the ``evidence_write_latency_ms`` metric time series. The gap spans 8 minutes. Describe the investigation procedure and the two most likely causes.

**Model answer guidance.** Investigation procedure: (1) check telemetry ingestion health for the time period to determine whether the gap is due to metric collection failure or actual absence of evidence events; (2) query the KoreChain evidence anchor log for the same period to determine whether evidence records were anchored (if anchors are present, the gap is a telemetry collection failure; if anchors are also absent, there was an evidence pipeline outage); (3) inspect KoreMesh node logs for the affected period for evidence pipeline errors. Most likely causes: (a) telemetry collector restart or configuration change that caused a collection gap, which is an operational failure but not an evidence integrity failure; (b) evidence pipeline outage, which is both an operational failure and a potential evidence SLO violation that requires sovereign incident response.

---

**Q-A-13 (3 marks).** Define ``TransportAttestation`` and state the minimum frequency at which a ``KoreBridge`` node must produce and anchor an attestation record.

**Model answer guidance.** ``TransportAttestation`` is a signed record produced by a ``KoreBridge`` node that attests to the current state of the node's transport configuration, active peer connections, and route table hash. It is LICK-signed and anchored to KoreChain. The minimum frequency is defined in the corridor configuration, but the default minimum is every 300 seconds (5 minutes). Attestation records must also be produced upon any change to the transport configuration, active peer set, or route table hash, regardless of the time since the last scheduled attestation.

---

**Q-A-14 (3 marks).** A peer's ``eviction_count`` in the ``EvictionPolicy`` history is 3. The peer's current composite score is 0.72. Explain whether the peer may remain in the corridor and identify the condition under which it would be permanently excluded.

**Model answer guidance.** A peer with an ``eviction_count`` of 3 and a current composite score of 0.72 may remain in the corridor, as 0.72 exceeds the eviction threshold of 0.40. However, ADR-MT-003 specifies a permanent exclusion condition: if a peer's ``eviction_count`` reaches or exceeds the maximum eviction threshold (typically 5 in the default configuration), the peer is permanently excluded regardless of its current composite score. The permanent exclusion is enforced via a ``EvictionPolicy`` ban entry, which prevents the peer from rejoining even if it presents a new identity certificate, as the ban is keyed to the peer's node identity hash.

---

**Q-A-15 (4 marks).** A corridor Architect is designing a zone-sharded mesh topology for 60 nodes across three geographic zones. Describe the key architectural considerations for zone-shard boundary design and identify the evidence pipeline risk unique to sharded topologies.

**Model answer guidance.** Key considerations: (1) shard boundary must align with network latency boundaries — intra-shard peers should have sub-50ms RTT; (2) cross-shard routing must use ``CorridorSdn`` flow rules that preserve evidence record ordering across shard boundaries; (3) the shard coordinator nodes (which handle cross-shard gossip relay) must be highly available, as their failure isolates shards; (4) capacity planning must account for cross-shard evidence relay overhead, which increases the effective evidence pipeline latency. Evidence pipeline risk unique to sharded topologies: cross-shard evidence relay introduces additional latency hops that may cause the evidence write SLO to be breached for records originating in one shard and targeting a KoreChain anchor node in another shard. The Architect must size cross-shard relay bandwidth to ensure that the additional latency remains within the SLO budget.

---

**Q-A-16 (4 marks).** Define the ``ddos_challenge_spike`` alert threshold and explain the design rationale for the 10x baseline multiplier. Describe what actions a ``KN-X-DLT-MT`` holder must take within 15 minutes of this alert firing.

**Model answer guidance.** The ``ddos_challenge_spike`` alert fires when the ``DDoSShield`` challenge issuance rate exceeds 10 times the 7-day rolling baseline over a 60-second window. The 10x multiplier is the design threshold because load variation below 10x is attributable to normal traffic fluctuation (time-of-day variation, batch processing peaks), while exceeding 10x indicates a qualitative change in traffic pattern consistent with a coordinated attack. Actions within 15 minutes: (1) confirm the alert is not a false positive by inspecting source IP distribution of challenge recipients; (2) if confirmed, escalate to the Corridor Operations team and open a sovereign incident record; (3) apply ``IngressThrottle`` level 2 to the primary attack sources; (4) produce an initial evidence record documenting the alert, response actions taken, and affected peer count.

---

**Q-A-17 (3 marks).** Explain the purpose of the ``MeshForensicsKit`` and identify the two event classes that must always be present in a forensic trace bundle produced for a sovereign auditor.

**Model answer guidance.** The ``MeshForensicsKit`` provides the capability to replay and inspect corridor events in chronological order, enabling root-cause analysis of incidents and production of evidence bundles for sovereign auditors. The two event classes that must always be present in a sovereign auditor bundle are: (1) peer join and peer leave events (which establish the complete corridor membership history for the audit period); and (2) ``TransportAttestation`` records (which provide the signed history of each ``KoreBridge`` node's transport configuration for the audit period). Any bundle lacking either class of records is considered incomplete and is not accepted by a sovereign auditor.

---

**Q-A-18 (3 marks).** Describe the dual-anchor acceptance ceremony for trust anchor rotation and explain the security consequence of skipping the dual-anchor period and performing an immediate cut-over.

**Model answer guidance.** The dual-anchor acceptance period is the phase during trust anchor rotation in which both the old and new intermediate CA certificates are simultaneously accepted by all corridor nodes. The purpose is to allow all active peer sessions and in-flight certificate validations to transition to the new trust anchor without connection interruption. Skipping the dual-anchor period and performing an immediate cut-over would cause all sessions authenticated under the old intermediate CA to fail immediately upon CRL publication (which revokes the old intermediate CA). In a large corridor, this would simultaneously drop all active peer connections, causing a corridor-wide outage that constitutes both an availability failure and a potential evidence pipeline SLO breach.

---

## Section B — Scenario Design (50 marks)

*Answer ONE of the following two scenarios. Marks are shown within each scenario.*

---

### Scenario B-01 — Disaster Recovery Architecture (50 marks)

A sovereign corridor with 45 active ``KoreBridge`` nodes is deployed across two geographic zones (Zone A: 25 nodes; Zone B: 20 nodes). The corridor Architect has been instructed to design a DR architecture that satisfies the following requirements:

- Recovery Time Objective (RTO): 15 minutes from zone failure detection to corridor operational state.
- Recovery Point Objective (RPO): Zero evidence record loss.
- The corridor must remain able to produce ``TransportAttestation`` records during the recovery period.
- The DR architecture must not introduce any new single points of failure.

**B-01.1 (15 marks).** Produce an architecture design for Zone B failure that satisfies all four requirements. Your answer must identify the specific components that must be pre-positioned in the DR zone, the data synchronisation mechanism used to achieve RPO = 0, and the automated failover trigger condition.

**B-01.2 (10 marks).** Identify two ADRs that would be required to document this DR architecture and describe what each ADR must contain (problem statement, decision, consequences, rejected alternatives).

**B-01.3 (10 marks).** The Architect proposes using ``QUIC stream multiplexing`` to reduce the number of TCP connections required during failover. Explain whether this is appropriate for the DR scenario and identify any constraints that apply.

**B-01.4 (15 marks).** Write the post-incident evidence bundle specification for a Zone B failure event. Specify the event classes to be included, the minimum retention period, and the KoreChain anchoring requirement for the bundle.

---

### Scenario B-02 — Large-Scale Peer Eviction Event (50 marks)

A 60-node corridor experiences a sudden degradation in gossip propagation coverage. Telemetry data reveals that 12 peers have simultaneously fallen below the ``PeerScoreRubric`` eviction threshold. The ``EvictionPolicy`` is configured to evict up to 5 peers per eviction cycle.

**B-02.1 (15 marks).** Describe the architectural response to a simultaneous 12-peer eviction event. Address: eviction batching, corridor coverage assessment during the eviction process, and the evidence obligations that apply to each evicted peer.

**B-02.2 (10 marks).** Explain the relationship between the ``PeerGraph`` Merkle root and the eviction event. At what points during the eviction process must the Merkle root be re-validated, and why?

**B-02.3 (10 marks).** Three of the 12 evicted peers have an ``eviction_count`` of 4. They have corrected the issues that caused their score to drop and request re-admission to the corridor 24 hours later. Describe the re-admission procedure and identify any conditions that would block re-admission.

**B-02.4 (15 marks).** Produce an architectural recommendation for preventing simultaneous mass-eviction events in future. Your recommendation must reference the specific ``GossipProtocol`` parameters and ``PeerScoreRubric`` configuration changes that would provide early warning before peers fall below the eviction threshold.

---

## Section C — Technical Artefacts (40 marks)

*Answer TWO of the following three artefact tasks. Each is worth 20 marks.*

---

### Artefact C-01 — Certificate and Trust Anchor Audit (20 marks)

Using the command output provided below, produce a written audit report identifying all compliance issues and the remediation action required for each.

**Provided output:**

```
TRUST ANCHOR AUDIT REPORT — dev-corridor-01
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
```

**Required.** Produce a structured audit report with: a finding entry for each compliance issue identified, the relevant policy or RFC reference, the severity (Critical/High/Medium/Low), and the required remediation action. A finding entry that references an incorrect policy or RFC will not receive full marks.

---

### Artefact C-02 — Gossip Statistics Analysis (20 marks)

The following gossip statistics were captured during a 10-minute observation window. Produce a written analysis that: (a) identifies any anomalies, (b) proposes the diagnostic steps to determine the root cause of each anomaly, and (c) recommends the corrective configuration change required.

```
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
```

---

### Artefact C-03 — TransportAttestation Evidence Bundle Review (20 marks)

A sovereign auditor has requested evidence for a 48-hour period. The Architect has produced a ``TransportAttestation`` bundle. The auditor reports that the bundle is rejected as incomplete. The following fields are present in the bundle: ``attestation_id``, ``node_id``, ``timestamp``, ``transport_config_hash``, ``route_table_hash``, ``active_peer_count``. The following fields are absent: ``lick_signature``, ``anchor_tx_id``, ``peer_session_count``, ``evidence_store_pointer``.

Produce a written analysis that: (a) explains why the bundle is rejected, citing the specific sovereign evidence requirements for each missing field; (b) describes the procedure for producing a compliant bundle; and (c) identifies the evidence SLO implications if compliant bundles were not produced for the full 48-hour period.

---

## Section D — Design Essay (50 marks)

*Answer the following essay question. Your answer should be between 800 and 1,200 words. Formal third-person British English is required.*

---

### Essay D-01

A Kore Nation sovereign corridor has experienced a coordinated infrastructure attack that simultaneously compromised the ``CorridorSdn`` controller, degraded gossip propagation to 40% of normal throughput, and disrupted the ``LICK`` signing cluster, causing evidence pipeline throughput to drop to 30% of normal capacity.

The corridor continued to operate during the attack, but 47 minutes of evidence records were produced with invalid LICK signatures (the signing cluster produced signatures but with an incorrect key, which was identified on post-incident review). The KoreChain anchor log shows no gap — all records were anchored, but anchored with the incorrect signatures.

As the corridor Architect of Record, write a structured post-incident analysis addressing: (a) the sovereign evidence integrity implications of 47 minutes of records anchored with invalid signatures; (b) the architectural controls that should have prevented this scenario; (c) the remediation procedure for the affected evidence records, including whether KoreChain reanchoring is possible and under what conditions it would be permitted; and (d) the Bond of Honour obligations of the Architect of Record in relation to this incident, including the disclosure obligations to the Corridor Chamber.

Your essay must cite at least three of the seven Sovereign Pillars, reference ADR-MT-001 or ADR-MT-002, and identify the specific KoreChain-DLT components that failed or were circumvented during the attack.

---

*End of 04-mock-exam.md*
"@
Set-Content -Path $f -Value $content -Encoding UTF8
$lines = (Get-Content $f).Count
Write-Host "04-mock-exam.md: $lines lines"
