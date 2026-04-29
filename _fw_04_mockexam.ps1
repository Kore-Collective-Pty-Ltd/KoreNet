$targetPath = "C:\Code\KoreNet\KoreNet\docs\whitepapers\courses\korechain-dlt\mesh-transport\architect\04-mock-exam.md"
$content = @'
# KoreChain-DLT Mesh & Transport Architect — Mock Examination

**Credential:** `KN-X-DLT-MT`  
**Reference:** `KN-CM-DLT-MT-X-001`  
**Duration:** 4 hours (closed book)  
**Total marks:** 200  

---

## Instructions

This mock examination replicates the format of the assessed examination for the `KN-X-DLT-MT` credential. Answer all questions in all sections. Write in formal third-person prose. All answers must cite relevant Sovereign Pillars, ADRs, or regulatory anchors where applicable. The use of diagrams other than tables is not permitted. Answers must be legible and free of emoji or informal language.

---

## Section A: Structured Questions (60 marks)

*Each question carries 3 marks. Answer all 20 questions. Model answers follow each question.*

### Q-A-01

State the full name and reference number for the canonical TLS 1.3 specification that governs mTLS connections in the Kore Nation corridor, and identify the mandatory cipher suite.

**Model answer.** RFC 8446 defines TLS 1.3. For sovereign corridor use, the mandatory cipher suite is `TLS_AES_256_GCM_SHA384`. This requirement is mandated by Pillar 1 (libp2p/gRPC hybrid transport with mTLS) and is consistent with NIST SP 800-77 Rev 1 guidance on strong symmetric encryption.

---

### Q-A-02

Define the `anchor_pending` flag and state the maximum duration a record may carry this flag before triggering a `CASE_ELEVATED` investigation.

**Model answer.** The `anchor_pending` flag is set to `true` on an evidence record when the KoreChain anchor transaction identifier (`anchor_tx_id`) has not yet been populated. It is cleared when the anchor is confirmed. A record carrying `anchor_pending=true` for more than 48 hours triggers a `CASE_ELEVATED` investigation because it indicates a potential sovereign evidence gap. The 90-second write SLO is the operational target; 48 hours is the maximum before formal escalation.

---

### Q-A-03

Name the five dimensions of the `PeerScoreRubric` and identify which dimension is used to detect protocol manipulation.

**Model answer.** The three primary dimensions of the `PeerScoreRubric` are: latency normalised against corridor median; message drop rate; and protocol honesty score. The protocol honesty score dimension detects protocol manipulation, including message replays, forged headers, and TTL violation. (Note: Candidates who cite only three dimensions should receive 2 marks if the honesty dimension is correctly identified as detecting manipulation.)

---

### Q-A-04

Explain the purpose of the `SessionResumptionCache` in the context of Sovereign Pillar 1.

**Model answer.** The `SessionResumptionCache` stores TLS session state to enable 0-RTT connection resumption for known peers. In the context of Pillar 1 (libp2p/gRPC hybrid transport with mTLS), the cache reduces the handshake overhead for corridors with stable peer sets, lowering the mTLS handshake latency from the P99 1-RTT value (approximately 8 ms) to approximately 2 ms. Architects must ensure the cache TTL does not outlast the validity of the peer's leaf certificate; a cache hit for a revoked peer is a security defect.

---

### Q-A-05

Define the `GossipProtocol` anti-amplification filter and explain why it is mandatory under Sovereign Pillar 2.

**Model answer.** The anti-amplification filter prevents any single peer from generating more forwarded messages than a configured multiplier applied to its received message count. Under Pillar 2 (gossip discipline — rate, TTL, anti-amplification), the filter ensures that a misbehaving or compromised peer cannot flood the corridor by exploiting the gossip fanout. Without this filter, a single source could cause exponential message growth with each hop, exhausting corridor bandwidth and disrupting the evidence pipeline.

---

### Q-A-06

State the two-layer LICK scheme components and their respective cryptographic algorithms.

**Model answer.** LICK uses HMAC-SHA256 for message authentication (generating the `korenet.LICK` header for each signed request) and RSA-4096 for key operations (including key generation, rotation certificates, and the dual-key anchor mechanism). HMAC-SHA256 provides fast symmetric authentication; RSA-4096 provides the asymmetric signing strength required for sovereign key ceremonies.

---

### Q-A-07

Describe the function of `CorridorSdn` and explain its failure mode.

**Model answer.** `CorridorSdn` is the software-defined networking overlay that maps logical corridor identifiers to physical transport paths. It maintains the flow table that `KoreBridge (mesh transport)` nodes consult to determine how to route traffic between corridor participants. The failure mode is fail-closed: if the `CorridorSdn` controller becomes unreachable, `KoreBridge` nodes continue to honour the last known flow table but reject new connections whose routing cannot be verified. This prevents the corridor from being used for unverified traffic during a control-plane failure, at the cost of potentially denying legitimate new connections.

---

### Q-A-08

State the KoreChain evidence anchoring SLOs for write events and batch compaction events.

**Model answer.** The write event SLO requires an `anchor_tx_id` to be populated within 90 seconds of the evidence record being created. The batch compaction SLO requires all records included in a compaction batch to have an `anchor_tx_id` within 300 seconds of the compaction trigger. Both SLOs apply in production; the sandbox relaxes the write SLO to 120 seconds for instructional purposes.

---

### Q-A-09

Explain the role of `NATTraversalKit` in achieving the connectivity objectives of Sovereign Pillar 4.

**Model answer.** Sovereign Pillar 4 addresses NAT traversal and sovereign edge ingress. The `NATTraversalKit` provides STUN-based address discovery, enabling peers behind NAT devices to determine their public address and port, and TURN-based relay for peers that cannot establish a direct UDP path. This allows sovereign corridor participants operating behind network address translators — common in enterprise and government network environments — to join the corridor without requiring special network configuration. The `NATTraversalKit` relay infrastructure is itself a sovereign asset and must be within the corridor trust boundary.

---

### Q-A-10

What is the minimum evidence record retention period for a sovereign corridor, and which regulatory anchor establishes this requirement?

**Model answer.** The minimum retention period is 7 years. This requirement is established by Kore Nation sovereign doctrine and is consistent with financial regulatory record-keeping requirements under frameworks such as ENISA's secure communications guidelines (which address the retention of communications evidence for regulated entities). Evidence records must be retained in the original anchored form; they may not be downsampled or modified during the retention period.

---

### Q-A-11

Define the `QuicMultiplexer` stream classes used in the corridor and explain why evidence pipeline stream isolation is required.

**Model answer.** The `QuicMultiplexer` allocates separate QUIC stream classes for gossip traffic, evidence pipeline traffic, `TransportAttestation` traffic, and telemetry. Stream isolation for the evidence pipeline is required because, under QUIC's head-of-line blocking prevention, a stream-class saturation event in gossip traffic must not delay evidence pipeline writes. Evidence pipeline latency must be bounded within the 90-second anchor SLO; any shared stream class creates a dependency that could cause SLO breaches during gossip bursts.

---

### Q-A-12

State the frequency of the `TransportAttestation` sweep and the content of the attestation evidence record.

**Model answer.** The `TransportAttestation` sweep is triggered periodically at a corridor-configurable interval; the reference configuration is 15 minutes aligned with the KoreChain anchor sweep. The attestation evidence record contains: the timestamp of the sweep; the `PeerGraph` Merkle root at sweep time; the number of active peers; the number of peers in the grace period; the `RouteTable` version; and the LICK signature of the attesting `KoreMesh` node. The record is anchored on KoreChain within 90 seconds.

---

### Q-A-13

Explain what happens to `MeshTelemetry` data when a `CASE_ELEVATED` investigation is opened.

**Model answer.** When a `CASE_ELEVATED` investigation is opened, all `MeshTelemetry` metrics in the time range relevant to the investigation are frozen in their raw 1-minute granularity form. Frozen metrics cannot be downsampled, aggregated, or deleted until the `CASE_ELEVATED` is formally closed by the Corridor Chamber. After closure, frozen metrics are retained for an additional 90 days before being subject to the normal retention policy. This ensures that forensic evidence is preserved for the full duration of the investigation.

---

### Q-A-14

State the eviction grace period and describe its purpose under Sovereign Pillar 3.

**Model answer.** The eviction grace period is a corridor-configurable duration (typically 5 minutes for operational issues, adjustable by the architect) during which a peer whose `PeerScoreRubric` score has fallen below the eviction threshold receives a notification and an opportunity to remediate before being evicted. The grace period fulfils Pillar 3's requirement for a humane and auditable eviction doctrine: eviction without notice is architecturally prohibited because it may reflect a transient network condition rather than deliberate misbehaviour. The grace period trigger and expiry are evidence events that must be anchored.

---

### Q-A-15

Name the three ADRs defined in the `KN-CM-DLT-MT-X-001` reference materials and state the decision recorded in each.

**Model answer.** ADR-MT-001 records the decision to use libp2p with gRPC as the hybrid transport substrate, selected over alternatives including pure gRPC and pure QUIC, on the basis of protocol ecosystem maturity and NAT traversal support. ADR-MT-002 records the gossip TTL and batching policy: a maximum TTL of 8 hops, a rate cap per source, and a 15-second batching window for anchor requests. ADR-MT-003 records the peer eviction threshold parameters: the composite score floor, the minimum healthy peer count constraint, and the re-admission score floor.

---

### Q-A-16

Explain the `DDoSShield` proof-of-work mechanism and its relationship to `IngressThrottle`.

**Model answer.** The `DDoSShield` proof-of-work mechanism issues a computational challenge to incoming connections. Legitimate participants compute the challenge response (a hash meeting a difficulty target) and return it, proving that they are not operating automated flooding tooling at scale. The mechanism filters high-volume automated sources from reaching the corridor's sovereign components. `IngressThrottle` is a complementary mechanism driven by `KorePulse` signals: when the pulse signals anomalous ingress volume, `IngressThrottle` reduces the maximum connection rate accepted by the ingress endpoint. Together, `DDoSShield` and `IngressThrottle` implement the DDoS posture required by Sovereign Pillar 6.

---

### Q-A-17

What is the `PeerGraph` Merkle root and why is it included in the `TransportAttestation` evidence record?

**Model answer.** The `PeerGraph` Merkle root is a cryptographic hash computed over the ordered set of all peer records in the corridor, using a Merkle tree construction. Its inclusion in the `TransportAttestation` evidence record allows any party (including a sovereign auditor) to verify that the peer set at a given point in time has not been tampered with after the attestation was anchored on KoreChain. A change to any peer record — including score, liveness status, or certificate — changes the Merkle root. Consistency of the Merkle root across all `KoreMesh` nodes at sweep time confirms that all nodes share the same view of the corridor.

---

### Q-A-18

Describe the dual-anchor acceptance ceremony and explain when it is required.

**Model answer.** The dual-anchor acceptance ceremony is the procedure for transitioning the corridor from one trust anchor to a new one. During the ceremony, all corridor nodes are configured to accept certificates signed by both the old and the new trust anchor simultaneously (the dual-anchor acceptance period). This period must last at least as long as the time required to re-issue all leaf certificates under the new trust anchor (a maximum of 48 hours for a corridor with up to 1,000 peers). The ceremony is required whenever an intermediate CA certificate is rotated. Root CA rotation requires a more extensive sovereign ceremony with Board of Examiners witness.

---

### Q-A-19

What is the evidence obligation of the architect during an incident response, and what constitutes an evidence gap?

**Model answer.** During an incident response, the responsible architect must ensure that all response actions are LICK-signed and that evidence records are created for each action and anchored within the 90-second SLO. An evidence gap is any period during which corridor events occurred — including incident response actions — for which there are no corresponding anchored evidence records. An evidence gap is a Bond of Honour violation because it prevents the incident from being fully audited by the Corridor Chamber, a regulator, or a sovereign auditor. The incident evidence bundle must be submitted to the Corridor Chamber within 24 hours of incident closure.

---

### Q-A-20

State the Bond of Honour obligations that are specific to the `KN-X-DLT-MT` Architect credential holder.

**Model answer.** The Bond of Honour obligations specific to the Architect tier include: ensuring that all corridor designs contain no evidence gaps by design (not merely by operational practice); maintaining up-to-date DR runbooks aligned with the current corridor design; ensuring that capacity models are quantitatively justified and reviewed at least annually; ensuring that all ADRs reflect the actual design decisions and are not written retrospectively to justify existing configurations; and reporting any Bond of Honour violation — by self or colleague — to the Corridor Chamber without delay. The Architect holder is accountable for design integrity from initial corridor specification to decommission.

---

## Section B: Architect Scenario Questions (80 marks)

*Each scenario carries approximately 27 marks. Answer all three.*

---

### Scenario B-01: Zone-sharded mesh topology for a settlement corridor (27 marks)

The Kore Nation requires a new corridor — `corridor:prod:atlantic-settlement` — to support 200 sovereign participants across four availability zones (two in Region A, two in Region B). The corridor must achieve P99 `TransportAttestation` sweep completion within 55 seconds. The evidence pipeline P99 anchor latency must be within 85 seconds. The corridor must survive the simultaneous loss of both zones in Region A (a full-region failure) without evidence gaps.

Write a structured design response addressing the following:

(a) The topology selection: full mesh, hub-spoke, zone-sharded, or hybrid. Justify with reference to the peer count, zone distribution, and the P99 sweep requirement. (8 marks)

(b) The KoreMesh node sizing calculation using the formula from the capacity planning worksheet. State all assumptions. (5 marks)

(c) The gossip configuration — specifically the `message_ttl_hops`, `rate_cap_per_source`, and the anti-amplification multiplier threshold — justifying each parameter with reference to the peer count and ADR-MT-002. (6 marks)

(d) The DR design for a full Region A failure. Identify which components remain available in Region B and how the evidence pipeline maintains SLO compliance during the region loss. (8 marks)

**Model answer outline.** (a) Zone-sharded mesh with inter-zone relay nodes. Full mesh is unsuitable at 200 peers (O(n²) connections). Zone-sharded reduces intra-zone gossip to manageable fanout while relay nodes handle cross-zone propagation. The P99 sweep requirement of 55 seconds is achievable in a zone-sharded topology because the sweep parallelises across zones. (b) Using `ceil((200 * 4096) / (32 * 1073741824 * 0.6))` = 1 per zone floor, but zone resilience quorum requires 3 per zone minimum; 4 zones × 3 = 12 nodes minimum. (c) TTL of 6 hops (lower than reference 8 because the zone relay prevents unnecessary cross-zone propagation); rate cap per source to be sized based on maximum fanout calculation; anti-amplification multiplier threshold of 1.5x (tighter than default to protect the settlement-tier evidence pipeline). (d) Region B has two zones; `KoreBridge` nodes in Region B take over all sovereign functions; `CorridorSdn` controller must be in Region B (active) and Region A (warm standby) to survive the region loss. Evidence pipeline SLO is maintained because Region B anchor endpoint is within 50ms round-trip of the corridor's KoreChain node.

---

### Scenario B-02: Peer eviction without evidence gap (27 marks)

During a routine `TransportAttestation` sweep, the `MeshForensicsKit` replay reveals that peer `peer:corr:atlantic:node-047` has been manipulating gossip messages by stripping TTL headers. The `PeerScoreRubric` honesty score for this peer is 0.12 (threshold for eviction grace period: 0.30). The `EvictionPolicy` grace period is 5 minutes. The current peer count is 198; the `minimum_healthy_peer_count` constraint is 180.

Write a structured design response addressing the following:

(a) The eviction procedure for this peer, citing ADR-MT-003 and specifying all LICK-signed command sequences and evidence records required. (10 marks)

(b) An assessment of whether the `minimum_healthy_peer_count` constraint will prevent or delay the eviction, given the current peer count of 198. (5 marks)

(c) The post-eviction steps required to invalidate the peer's session cache entries and ensure it cannot reconnect using a cached TLS session. (7 marks)

(d) The evidence bundle composition for the eviction event, suitable for submission to the Corridor Chamber and a potential sovereign auditor review. (5 marks)

**Model answer outline.** (a) Create a `peer_eviction_notice` evidence record citing forensic replay finding; wait 5-minute grace period; if peer score does not recover, issue eviction command with LICK signature; create `peer_evicted` evidence record; anchor both within 90 seconds. (b) 198 peers → eviction of one leaves 197, which is above the 180 minimum; the constraint does not prevent eviction. (c) Invalidate `SessionResumptionCache` entries for `peer:corr:atlantic:node-047`; revoke leaf certificate via CRL update; publish CRL to all KoreBridge nodes within 60 seconds; verify peer cannot reconnect by checking mTLS statistics for peer ID after 120 seconds. (d) Bundle includes: forensic replay output; peer score history; grace period notice evidence record; eviction evidence record; CRL publication evidence record; `SessionResumptionCache` invalidation evidence record; anchor verification results for all records.

---

### Scenario B-03: Anchor pipeline SLO breach investigation (26 marks)

At 09:15 UTC on a weekday, the `anchor_slo_breach_write` alert fires for `corridor:prod:atlantic-settlement`. The `anchor.confirm_latency_p99` value is 118 seconds — 28 seconds over SLO. The `anchor_pending_count` is 847. The `MeshTelemetry` shows that the `gossip_rate` is within normal parameters; no DDoS activity is detected; and the `IngressThrottle` level is 0.

Write a structured design response addressing the following:

(a) The initial diagnosis sequence — what to check first, second, and third — explaining the reasoning for the sequence order. (8 marks)

(b) An assessment of whether this event requires a `CASE_ELEVATED` or a `CASE_OPEN`, citing the alert severity classification. (4 marks)

(c) The remediation procedure for an `anchor_pending_count` of 847, assuming the root cause is identified as the KoreChain anchor endpoint having a higher-than-normal confirmation latency. (8 marks)

(d) The evidence obligations during and after the investigation, including what must be in the incident evidence bundle. (6 marks)

**Model answer outline.** (a) First: check KoreChain anchor endpoint health and latency directly — if the chain endpoint is slow, that explains both the high P99 and the high pending count. Second: check whether the pending count has been accumulating (rising trend over time) or spiked suddenly — a sudden spike suggests a queue backup; a rising trend suggests a capacity issue. Third: check the compaction batch schedule — if the batch compaction has not fired within the expected 300-second window, compaction-eligible records are accumulating. (b) `anchor_slo_breach_write` is classified as Critical; requires `CASE_ELEVATED` immediately. (c) Manually trigger compaction to drain the pending queue; if KoreChain endpoint latency is confirmed high, escalate to KoreChain infrastructure team; monitor `anchor_pending_count` for decline; do not reset the evidence pipeline until the KoreChain endpoint is confirmed healthy. (d) All diagnosis commands must be LICK-signed with evidence records; `CASE_ELEVATED` created immediately; incident timeline produced from `MeshForensicsKit` trace; evidence bundle includes KoreChain health metrics, anchor pipeline metrics, `anchor_pending_count` history, compaction trigger record, and root cause finding.

---

## Section C: Artefact Inspection (40 marks)

*Inspect each artefact and answer the questions. Each artefact carries approximately 13 marks.*

---

### Artefact C-01: PeerGraph JSON fragment (13 marks)

```json
{
  "peergraph": {
    "version": 1402,
    "merkle_root": "e4b9f2a3c1d...redacted",
    "node_count": 43,
    "peers": [
      {
        "peer_id": "peer:atl:node-012",
        "score": 0.28,
        "latency_norm": 1.4,
        "drop_rate": 0.05,
        "honesty_score": 0.61,
        "status": "grace_period",
        "grace_period_expires_at": "2025-01-15T14:45:00Z",
        "connection_mode": "relay",
        "last_liveness": "2025-01-15T14:38:12Z",
        "cert_expires_at": "2025-02-20T00:00:00Z"
      },
      {
        "peer_id": "peer:atl:node-017",
        "score": 0.95,
        "latency_norm": 0.9,
        "drop_rate": 0.00,
        "honesty_score": 0.99,
        "status": "healthy",
        "connection_mode": "direct",
        "last_liveness": "2025-01-15T14:38:55Z",
        "cert_expires_at": "2025-01-20T00:00:00Z"
      }
    ]
  }
}
```

(a) Identify all design concerns visible in this artefact. (6 marks)

(b) For each concern identified, state the recommended architectural action and cite the relevant Pillar or ADR. (5 marks)

(c) What evidence records must be created to address the highest-priority concern? (2 marks)

**Model answer.** (a) Three concerns: (1) `peer:atl:node-012` is in the grace period and has a composite score of 0.28, below the eviction threshold; its connection mode is `relay`, which may be degrading its latency normalised score. (2) `peer:atl:node-017` has a certificate expiring in 5 days (2025-01-20); if not renewed, it will be evicted when the certificate expires. (3) The overall peer count is 43, which is low for the corridor — if the grace-period peer is evicted, it may approach the `minimum_healthy_peer_count` floor. (b) (1) Investigate `node-012` relay connection (Pillar 4); if relay is persistent, assess whether the peer should be assisted with NAT configuration or evicted per ADR-MT-003. (2) Trigger immediate certificate renewal for `node-017` (Pillar 1; trust anchor management procedure). (3) Assess whether 43 peers is the expected count; if below design capacity, investigate why (no specific Pillar but evidence obligation under Pillar 7). (c) For the certificate expiry: `mtls_cert_renewal_triggered` evidence record; `mtls_cert_renewed` evidence record after renewal completion.

---

### Artefact C-02: Gossip statistics JSON fragment (13 marks)

```json
{
  "gossip_stats": {
    "window_seconds": 60,
    "messages_received": 12400,
    "messages_forwarded": 61800,
    "messages_filtered_by_ttl": 2200,
    "messages_filtered_by_rate": 480,
    "messages_filtered_by_anti_amplification": 0,
    "max_observed_fanout": 6.2,
    "anti_amplification_filter_active": true,
    "rate_cap_per_source": 200,
    "message_ttl_hops": 8,
    "anti_amplification_multiplier_threshold": 5.0
  }
}
```

(a) Calculate the amplification ratio from this statistics fragment. Is the anti-amplification filter correctly configured given this ratio? (5 marks)

(b) Identify any anomaly in these statistics and explain its architectural significance. (5 marks)

(c) What action should the architect take, and what evidence record should be created? (3 marks)

**Model answer.** (a) Amplification ratio = messages_forwarded / messages_received = 61800 / 12400 = 4.98. The anti-amplification multiplier threshold is 5.0; the observed ratio of 4.98 is just below the threshold. The filter has not triggered (messages_filtered_by_anti_amplification = 0). The filter is correctly configured but the corridor is operating at 99.6% of the amplification threshold. (b) The max observed fanout of 6.2 is close to the configured TTL of 8 hops, suggesting that some messages are reaching near-maximum propagation depth. Combined with the near-threshold amplification ratio, this indicates the corridor is at risk of a gossip storm if any source increases its fanout. The zero anti-amplification filter triggers confirm the filter is active but not yet engaged. (c) The architect should tighten the `anti_amplification_multiplier_threshold` from 5.0 to 3.5 and reduce `rate_cap_per_source` from 200 to 150 as a precautionary measure. A `design_review` evidence record should be created documenting the observation and the configuration change, anchored within 90 seconds.

---

### Artefact C-03: Evidence pipeline latency report fragment (14 marks)

```json
{
  "evidence_pipeline": {
    "window_seconds": 300,
    "lick_sign_latency_p50": 0.8,
    "lick_sign_latency_p99": 2.1,
    "write_latency_p50": 3.2,
    "write_latency_p99": 7.8,
    "anchor_request_latency_p50": 12.4,
    "anchor_request_latency_p99": 19.6,
    "anchor_confirm_latency_p50": 22.1,
    "anchor_confirm_latency_p99": 74.3,
    "total_p99_seconds": 103.8,
    "anchor_pending_count": 14,
    "slo_breach": false
  }
}
```

(a) Identify the SLO status from this fragment. Is the pipeline within the 90-second SLO? (4 marks)

(b) The `slo_breach` field is `false`, yet the `total_p99_seconds` is 103.8 seconds. Explain this discrepancy. (4 marks)

(c) Identify the slowest stage in the pipeline and recommend an architectural action to bring the P99 total within the 80-second operational alert threshold. (6 marks)

**Model answer.** (a) The pipeline is not within the 90-second SLO. The `total_p99_seconds` of 103.8 seconds exceeds the write event SLO of 90 seconds. However, the `slo_breach` field is `false`, indicating a monitoring misconfiguration. (b) The discrepancy arises because `slo_breach` is evaluated against `anchor_confirm_latency_p99` (74.3 seconds) rather than the total pipeline P99 (103.8 seconds). The total pipeline P99 includes stages that are not monitored by the SLO breach alert in this configuration. This is an alert definition error that must be corrected; Pillar 7 (evidence must survive Board, regulator, and sovereign-auditor scrutiny) requires that the SLO breach alert accurately reflects the full pipeline duration. (c) The slowest stage is `anchor_confirm_latency_p99` at 74.3 seconds, followed by `anchor_request_latency_p99` at 19.6 seconds. The architectural action is to reduce anchor confirmation latency by placing a KoreChain node within 50 ms round-trip of the corridor and ensuring hardware TLS offload is enabled to reduce LICK signing overhead. This should bring the total P99 to approximately 80 seconds.

---

## Section D: Extended Design Essay (20 marks)

*Write a structured essay of at least 600 words.*

### Question D-01

A sovereign auditor has asked the Corridor Chamber to explain how the KoreChain-DLT Mesh & Transport architecture ensures that no evidence is fabricated after the fact. Write a structured technical explanation suitable for a sovereign auditor who is technically informed but not a corridor architect. Your explanation must address: the role of the LICK scheme; the KoreChain anchoring mechanism; the `MeshForensicsKit` trace store; the `TransportAttestation` record; and how these four elements together prevent retrospective fabrication.

**Model answer guidance.** A strong answer will explain the causal chain: LICK signs each evidence record at creation time using RSA-4096; the signed record is written to the evidence store where it is immutable (modifying a record invalidates the LICK signature); the KoreChain anchor records the content hash of the signed record on a distributed ledger that cannot be rewritten; the `MeshForensicsKit` trace store records all gossip messages at the time they traverse the corridor, providing an independent corroborating record of events that cannot be altered post-hoc; and the `TransportAttestation` record anchors the `PeerGraph` Merkle root, so any retrospective change to the peer set or peer records would produce a different Merkle root that would not match the anchored value. The combination means that fabrication requires: forging an RSA-4096 signature; rewriting a KoreChain block (computationally infeasible); and altering the `MeshForensicsKit` trace store (which is write-once and also KoreChain-anchored). A partial answer that addresses only one or two elements should receive proportional marks.

---

*End of KoreChain-DLT Mesh & Transport Architect Mock Examination (`KN-CM-DLT-MT-X-001`).*
'@

Set-Content -Path $targetPath -Value $content -Encoding UTF8
$lines = (Get-Content $targetPath).Count
Write-Host "04-mock-exam.md written: $lines lines"
