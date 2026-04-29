$targetPath = "C:\Code\KoreNet\KoreNet\docs\whitepapers\courses\korechain-dlt\mesh-transport\architect\02-handbook.md"
$content = @'
# KoreChain-DLT — Mesh & Transport — Architect (KN-X-DLT-MT) — Student Handbook

## 1. Abstract

This student handbook is the sovereign institutional textbook for the KoreChain-DLT Mesh & Transport Architect credential (`KN-X-DLT-MT`, reference `KN-CM-DLT-MT-X-001`). It is authored from the production codebase and sovereign operating doctrine of the Kore Nation. The handbook carries candidates from prerequisite literacy to doctrinal and production-shaped competence at the Architect tier, with particular emphasis on designing, evaluating, and defending mesh transport topology, attestation architecture, corridor trust boundaries, latency service-level objectives, and sovereign evidence structures for transport events.

The handbook covers the anchor modules — KoreMesh, KoreChain.Validators (transport), KoreBridge (mesh transport) — and the sovereign doctrine that binds them. Every concept is anchored to a named subsystem; every claim is referenced to production code or a sovereign standard. The handbook is the examiner's marking reference and the candidate's primary study text throughout the programme. It is also the baseline document against which faculty calibrate rubric and against which the Board of Examiners validates assessment instruments.

The Architect tier adds design accountability to operational literacy. The Architect does not merely operate named subsystems; the Architect designs the topologies that those subsystems inhabit, specifies the redundancy postures that keep them resilient, produces Architecture Decision Records that explain why each design choice was made, and is answerable to the Board of Examiners and the Corridor Chamber for every decision. This handbook reflects that obligation throughout.

The handbook is part of the six-artefact credential pack: `01-syllabus.md`, `02-handbook.md` (this document), `03-lab-runbook.md`, `04-mock-exam.md`, `05-case-scenarios.md`, and `06-instructor-guide.md`. All six artefacts together form the credential pack and are read as a unified sovereign instrument.

The handbook adopts sovereign institutional prose: third-person, formal present tense, British English. Commands appear in fenced code blocks; state machines, role matrices, and trade-off tables appear as markdown tables; doctrinal statements appear as numbered lists. No mermaid diagrams are used; architectural relationships are expressed in prose and tabular form.

---

## 2. Sovereign Pillars

The following pillars govern every module, every exercise, every design decision, and every examination question within the Mesh & Transport track. Candidates must be able to recite, explain, and apply all seven pillars without prompting.

1. Libp2p / gRPC hybrid transport with mTLS.
2. Gossip discipline — rate, TTL, anti-amplification.
3. Peer scoring and eviction doctrine.
4. NAT traversal and sovereign edge ingress.
5. Transport observability and sovereign routing metrics.
6. DDoS posture and throttled ingress via KorePulse signals.
7. Evidence must survive Board, regulator, and sovereign-auditor scrutiny.

The pillars are not guidelines. They are doctrinal obligations that bind every design produced by a holder of the `KN-X-DLT-MT` credential. Designs that violate any pillar are non-compliant by definition and must be remediated before they are ratified by the Corridor Chamber.

---

## 3. Doctrinal Context

### 3.1 Why this handbook is authored

The Kore Nation operates the Mesh & Transport corridor as a sovereign instrument — not a commercial offering, not an experiment, but a fiduciary instrument of sovereign settlement and value transfer. The sovereign posture requires that architects understand, doctrinally, what they design when they produce topology documents, routing graphs, and attestation specifications: not merely which components they include, but what sovereign obligations each design decision discharges and what obligations it leaves unfulfilled.

The handbook exists to inculcate that doctrinal understanding at the design level. The Board of Examiners marks candidates against it; faculty calibrate rubric against it; the Corridor Chamber ratifies designs against it; regulators observe its fidelity to the production codebase. No deviation from the handbook's doctrine is acceptable in examination, in design artefacts, or in production.

An architect who cannot defend a topology decision in terms of the seven sovereign pillars has not yet reached Architect-tier competence. The handbook provides the conceptual vocabulary, the named subsystems, the regulatory anchors, and the design pattern library that enable that defence.

The evidence that the architect handles every day — `PeerGraph` records, `MTLSHandshake` evidence, `EvictionPolicy` anchors — is not administrative paperwork. It is the sovereign record of the corridor's history. The architect's design decisions determine whether that record is complete, attributable, and retainable for 7 years. Every shortcut in design, every capacity assumption that proves optimistic, and every trust boundary left ambiguous creates evidence gaps that will surface at a Board or regulator inspection.

### 3.2 The Mesh & Transport track in sovereign context

The Mesh & Transport track encompasses KoreMesh peer-to-peer gossip, transport security, and sovereign routing. Its anchor modules are KoreMesh, KoreChain.Validators (transport), and KoreBridge (mesh transport). Its governing concepts include `PeerGraph`, `GossipProtocol`, `MTLSHandshake`, `PeerScoreRubric`, `EvictionPolicy`, `MeshTelemetry`, `RouteTable`, `IngressThrottle`, `DDoSShield`, `TransportAttestation`, `NATTraversalKit`, `QuicMultiplexer`, `SessionResumptionCache`, `MeshForensicsKit`, and `CorridorSdn`.

The regulatory anchors that govern this track are: RFC 5246 / RFC 8446 (TLS 1.2 / 1.3); NIST SP 800-77 Rev 1 (IPsec VPNs); RFC 9000 (QUIC) — transport-layer multiplexing; ENISA guidelines on secure communications; and ISO/IEC 27033 (Network security). The Architect tier requires familiarity with all anchors and the ability to cite which anchor governs which design decision.

Every production action on any anchor module is LICK-signed using HMAC-SHA256 for message authentication and RSA-4096 for key operations. Every signed record is timestamped and anchored on KoreChain. The sovereign evidence SLO requires that write operations are anchored within 90 seconds and that batch compaction operations are anchored within 300 seconds. KoreChain itself performs a sweep anchor every 15 minutes; any record whose `anchor_tx_id` remains null after 15 minutes triggers a compaction-lag alert and enters the `anchor_pending=true` state. Records are retained for a minimum of 7 years under sovereign doctrine.

### 3.3 The Bond of Honour and architectural accountability

The Bond of Honour is the sovereign ethical contract under which all Kore Nation credential holders operate. At the Architect tier it carries additional weight: the Bond binds the holder not merely to personal conduct but to the integrity of designs produced in their name. An architect who produces a topology that knowingly creates a single point of failure, an attestation specification that creates evidence gaps, or a capacity plan that cannot support the stated SLO has breached the Bond of Honour by producing a negligent artefact.

Accordingly, every Architecture Decision Record produced by a `KN-X-DLT-MT` holder must include an explicit Bond of Honour declaration: a statement that the design meets the sovereign pillars, that the architect is aware of the residual risks, and that those risks have been disclosed to the Corridor Chamber. An ADR without this declaration is incomplete and will not be ratified.

The Bond of Honour is absolute within the Mesh & Transport track. There are no circumstances under which a holder may set aside the Bond to deliver a faster or cheaper design. Sovereign operating posture takes precedence over commercial considerations at every tier. The Board of Examiners treats Bond of Honour breaches with the highest severity; any finding of a breach is escalated unconditionally and is recorded on the holder's credential file.

### 3.4 Sovereign evidence architecture overview

The sovereign evidence architecture for the Mesh & Transport track rests on four structural invariants that must be honoured in every design.

First, every transport event that changes corridor state must produce a signed evidence record before the state change is acknowledged to the caller. The LICK signature uses HMAC-SHA256 over the request body, with the signing key from the RSA-4096 key family. No state change is committed without a signed record.

Second, every signed evidence record must carry an `anchor_tx_id` within the evidence SLO: 90 seconds for write events and 300 seconds for batch compaction events. The 15-minute KoreChain sweep anchor is the backstop; any record still awaiting anchoring at the sweep is captured in the sweep transaction.

Third, every anchor reference must be verifiable against the KoreChain state from the time of the event to the present day. The `anchor_tx_id` is the KoreChain transaction identifier; verification consists of querying the KoreChain read endpoint and confirming that the returned transaction matches the record's content hash.

Fourth, evidence records must be retained for 7 years and must be producible to a regulator or Sovereign Auditor within the time-bound specified in the relevant regulatory anchor. The architect is responsible for designing storage topologies that preserve evidence under all failure scenarios covered by the disaster recovery design.

### 3.5 Regulatory posture

The regulatory posture of the Mesh & Transport track is established by five anchors that the architect must understand and cite in design documentation.

1. **RFC 5246 / RFC 8446 (TLS 1.2 / 1.3).** Governs the mTLS handshake design for `MTLSHandshake` and the certificate chain embedded in the `PeerGraph`. Architects must demonstrate that the TLS configuration meets the version and cipher-suite requirements of this anchor. TLS 1.3 is the minimum acceptable version for new corridor deployments. The handshake failure evidence record must identify the specific RFC clause violated when a peer presents a non-compliant certificate.

2. **NIST SP 800-77 Rev 1 (IPsec VPNs).** Governs the secure channel design for inter-node communication and the key management architecture for `SessionResumptionCache`. Where IPsec tunnels are used, the architect must specify IKEv2, AES-256-GCM, and SHA-384. Key lifetimes must not exceed 86,400 seconds without re-keying. The key management design must be documented in the topology ADR.

3. **RFC 9000 (QUIC) — transport-layer multiplexing.** Governs the design of `QuicMultiplexer` and the multiplexed transport streams used by validator duties. The architect must demonstrate that the QUIC configuration satisfies 0-RTT / 1-RTT handshake requirements and connection migration constraints. Anti-replay protections for 0-RTT evidence-write requests are mandatory.

4. **ENISA guidelines on secure communications.** Governs the overall security architecture of the corridor, including the DDoS posture implemented by `DDoSShield` and the ingress throttle policy implemented by `IngressThrottle`. Architects must demonstrate alignment with ENISA recommendations on resilience and secure communications infrastructure, specifically the requirements for traffic scrubbing, rate limiting, and source validation.

5. **ISO/IEC 27033 (Network security).** Governs the network security architecture of the corridor, including the SDN overlay design for `CorridorSdn` and the NAT traversal design for `NATTraversalKit`. Architects must demonstrate that the network segmentation and zone design satisfy the standard's requirements for zone boundaries, filtering, and intrusion detection.

---

## 4. Module Deep-Dives — Architect Perspective

### 4.1 KoreMesh

#### 4.1.1 Purpose and design charter

`KoreMesh` is the sovereign peer graph and routing control surface for the Mesh & Transport track. Its design charter is to maintain a live, accurate, and sovereignty-preserving graph of all active corridor peers with their associated scores, liveness signals, and routing annotations. The `PeerGraph` it maintains is the authoritative routing table for all corridor traffic; the `RouteTable` it exposes is derived from the `PeerGraph` and is updated whenever the peer set changes materially.

From an architect perspective, `KoreMesh` is the most structurally sensitive component in the corridor: every routing decision flows through it, every peer eviction originates from its score surfaces, and every transport attestation references its current state. A design fault in the `KoreMesh` topology — such as placing all nodes in a single availability zone without cross-zone replication — propagates as a single point of failure across the entire corridor, affecting every downstream component that depends on an accurate `PeerGraph`.

The architect must specify: the replication topology of the `PeerGraph`, the consistency model under partition, the `RouteTable` refresh cadence, the `PeerScoreRubric` weighting and threshold values, the `TransportAttestation` interval and evidence format, and the `SessionResumptionCache` invalidation triggers. Each of these decisions must be documented in an ADR and ratified by the Corridor Chamber before the module enters production.

#### 4.1.2 Topology options and design decisions

The architect must select a topology for the `KoreMesh` node cluster from three principal options:

| Topology | Description | Availability guarantee | Latency profile | Operational complexity |
|---|---|---|---|---|
| Single-region, multi-zone | Three or more `KoreMesh` nodes spread across availability zones within one region | Zone-level resilience; region failure is unrecovered | Low inter-node latency; sub-5 ms gossip propagation | Low |
| Multi-region, active-active | `KoreMesh` clusters in two or more regions, each serving live traffic, with state synchronised over sovereign inter-region links | Region-level resilience; full active-active | Higher cross-region latency; 20-80 ms depending on corridor geography | High |
| Multi-region, active-passive | Primary `KoreMesh` cluster in one region; standby cluster in a second region activated by sovereign failover ceremony | Region-level resilience; failover requires ceremony | Failover introduces SLO risk if ceremony duration exceeds 60 seconds | Medium |

The selection of topology must be documented in an ADR with explicit reference to the latency SLO (90 seconds for write anchoring) and the disaster recovery time objective required by the corridor contract. No topology selection is valid unless the architect has demonstrated analytically that the topology can meet the stated SLOs under all failure scenarios within its design scope.

For corridors requiring both high availability and low failover latency, the multi-region active-active topology is required. The architect must demonstrate in the capacity model that the cross-region replication latency — including the KoreChain anchor write from the secondary region — does not push the aggregate evidence pipeline latency above 75 seconds (leaving 15 seconds of margin before SLO breach).

#### 4.1.3 Capacity considerations

Capacity planning for `KoreMesh` must account for four load vectors. First, peer join and leave events trigger `PeerGraph` writes and route table refreshes; these are bursty at corridor launch and at corridor rebalancing. Second, gossip fanout from `GossipProtocol` drives continuous CPU and network utilisation proportional to the peer count and the message rate. Third, route table queries from downstream consumers are read-intensive; the read path must be served from a cache layer to avoid write-path contention. Fourth, `TransportAttestation` sweeps run every 10 minutes against the full peer set and produce evidence records for every peer in the sweep; the sweep duration must not exceed 5 minutes to leave adequate time before the next sweep.

A minimum capacity baseline for a production `KoreMesh` deployment is: three nodes per zone across three zones, with 8 vCPUs and 32 GB RAM per node, 1 Gbps network interface, and 500 GB NVMe storage for the evidence log. This baseline must be validated against the actual corridor load profile in the capacity model.

#### 4.1.4 Subsystems and named components

- **`PeerGraph` service surface.** Live graph of peers with scores and liveness signals. The architect designs the replication topology of this graph and the consistency model under partition.
- **`PeerScoreRubric` service surface.** Normalised rubric composing latency, drop, and honesty. The architect designs the weighting and the threshold values that trigger score-driven eviction.
- **`RouteTable` service surface.** Dynamic route table selecting sovereign corridor paths. The architect designs the route selection algorithm and the failover path priority order.
- **`TransportAttestation` service surface.** Periodic attestation of transport health and peer set. The architect specifies the attestation interval, the evidence format, and the anchoring schedule.
- **`SessionResumptionCache` service surface.** Resumption cache reducing handshake cost. The architect sizes the cache, specifies the eviction policy for stale sessions, and ensures that cache state does not create replayable evidence gaps.

#### 4.1.5 Canonical data model

| Field | Type | Meaning | Retention |
|---|---|---|---|
| `koremesh_id` | UUIDv4 PK | Primary identifier | 7 years |
| `corridor_ref` | varchar(64) | Corridor or routing reference | 7 years |
| `persona_ref` | varchar(128) | Responsible persona handle | 7 years |
| `state_code` | smallint | Canonical state ordinal | 7 years |
| `evidence_ref` | varchar(256) | Signed artefact or witness record pointer | 7 years |
| `anchor_tx_id` | varchar(128) | KoreChain anchor transaction reference | 7 years |
| `anchor_pending` | boolean | True if anchor SLO not yet met | 7 years |
| `recorded_at` | timestamptz | Timestamp of capture or state change | 7 years |
| `topology_ref` | varchar(128) | Reference to the topology document governing this record | 7 years |
| `adr_ref` | varchar(128) | Reference to the ADR that authorised the design decision | 7 years |

#### 4.1.6 Sovereign API surfaces

```
GET  /v1/mesh-transport/koremesh/status
GET  /v1/mesh-transport/koremesh/evidence/{id}
GET  /v1/mesh-transport/koremesh/peergraph
GET  /v1/mesh-transport/koremesh/routetable
POST /v1/mesh-transport/koremesh/review
POST /v1/mesh-transport/koremesh/attest
POST /v1/mesh-transport/koremesh/anchor
POST /v1/mesh-transport/koremesh/evict-peer
```

All endpoints require a valid LICK-signed `Authorization` header (HMAC-SHA256 over request body, RSA-4096 key) and an `X-Kore-Corridor` header matching the caller's entitlement scope. Requests lacking either header are refused with HTTP 401 and a Sentinel `CASE_OPEN`. All responses include an `X-Kore-Anchor-Tx` header populated once the evidence record is anchored.

#### 4.1.7 `PeerGraph` design rationale

`PeerGraph` maintains a live directed graph in which each node represents a corridor peer and each edge carries a composite score derived from the `PeerScoreRubric`. The architect must design the consistency model carefully: strong consistency guarantees that all nodes see the same graph at the cost of write latency; eventual consistency reduces write latency at the cost of transient routing divergence.

The sovereign evidence SLO of 90 seconds for write operations sets an upper bound on how long a `PeerGraph` update may take from invocation to anchor confirmation. Architects who choose strong consistency must demonstrate that the consensus latency across their chosen topology does not consume more than 60 seconds of that budget, leaving at least 30 seconds for the anchor write path.

The `PeerGraph` must also carry a cryptographic root hash — a Merkle root of all current peer records — that is included in every `TransportAttestation` evidence record. This hash is the anchor that allows a Sovereign Auditor to reconstruct the exact peer set at any point in the 7-year retention window.

#### 4.1.8 `RouteTable` design rationale

The `RouteTable` is derived from `PeerGraph` on every peer-set change and on every periodic sweep. The architect must specify the refresh interval, the stale-route TTL, and the failover path selection algorithm. A `RouteTable` with a stale-route TTL longer than the `GossipProtocol` propagation window creates routing loops; the architect must demonstrate analytically that the TTL values chosen are consistent with the gossip propagation parameters.

The `RouteTable` must carry versioning: every time the table is updated, the version number increments and a signed evidence record is produced. The version number is included in all corridor API requests so that the evidence trail can reconstruct the routing decision made for any specific request.

#### 4.1.9 `PeerScoreRubric` design rationale

The `PeerScoreRubric` composes three dimensions — latency score, drop-rate score, and honesty score — into a normalised scalar value in the range [0, 1]. The architect must specify the dimension weights, the measurement windows, the smoothing algorithm, and the eviction threshold. The weighting decision must be documented in an ADR because different weighting profiles produce different eviction behaviours under different attack patterns.

The honesty dimension is particularly sensitive. A weighting that is too low permits dishonest peers to maintain their position through good latency and drop metrics. The recommended minimum weight for the honesty dimension is 0.4 (40% of the composite score). This recommendation must be revisited in the capacity model if the corridor operates with a large proportion of edge peers whose latency is inherently higher.

#### 4.1.10 `TransportAttestation` design rationale

`TransportAttestation` runs a periodic sweep of the peer set and the transport health indicators, producing a signed attestation record that is anchored on KoreChain. The sweep interval must be set so that no interval exceeds the 15-minute KoreChain sweep anchor window; the recommended interval is 10 minutes, leaving 5 minutes for the anchor write to complete before the next KoreChain sweep.

The attestation record must include: the sweep identifier, the current `PeerGraph` Merkle root, the current `RouteTable` version, the count of peers with `anchor_pending=true`, the LICK signature of the responsible persona, and the `anchor_tx_id` of the resulting KoreChain transaction.

#### 4.1.11 `SessionResumptionCache` design rationale

The `SessionResumptionCache` stores TLS session state to reduce the cost of repeated mTLS handshakes between known peers. The architect must specify the cache capacity (in number of sessions), the session TTL, and the invalidation triggers. The most critical invalidation trigger is peer eviction: whenever a peer is evicted via `EvictionPolicy`, all sessions for that peer must be immediately invalidated and removed from the cache. Failure to invalidate creates a window during which an evicted peer may resume a session without re-authenticating.

The cache must also be invalidated when a peer's certificate is revoked or when the trust anchor for a peer's certificate is rotated. The trust anchor rotation ceremony (see Section 4.3.5) must include a step that flushes the `SessionResumptionCache` for all sessions whose trust anchor is being replaced.

---

### 4.2 KoreChain.Validators (transport)

#### 4.2.1 Purpose and design charter

`KoreChain.Validators (transport)` is the sovereign gossip and ingress control surface for the Mesh & Transport track. Its design charter is to enforce rate-limited, TTL-bounded, anti-amplification gossip across the validator network, and to apply ingress throttling in response to KorePulse signals. The `GossipProtocol` it implements is the transport mechanism for all corridor state updates; the `EvictionPolicy` it enforces is the backstop against misbehaving peers that the `PeerScoreRubric` has identified for removal.

From an architect perspective, `KoreChain.Validators (transport)` is the most operationally sensitive component in terms of attack surface: it accepts inbound gossip from all corridor peers and must distinguish legitimate traffic from amplification attacks without introducing latency that breaches the 90-second evidence SLO.

The architect must specify: the gossip topology (section 4.2.2), the rate cap parameters, the TTL bounds, the eviction trigger and grace period, the KorePulse signal bindings for `IngressThrottle`, the NAT traversal design for `NATTraversalKit`, and the trace storage architecture for `MeshForensicsKit`. Each specification must be documented in an ADR and ratified before production deployment.

#### 4.2.2 Topology options and design decisions

| Topology | Description | Availability | Attack surface | Complexity |
|---|---|---|---|---|
| Flat validator mesh | All validators connect to all others | No single point of failure | Quadratic attack surface | Low |
| Hierarchical validator tree | Two-tier tree with relay nodes at root | Root nodes are critical unless replicated | Root nodes receive amplified traffic | Medium |
| Zone-sharded mesh | Validators partitioned by zone; gossip propagates within zones and via inter-zone relays | Zone failure is isolated | Attack surface bounded by zone size | Medium-High |
| Sovereign hub-and-spoke | Small set of sovereign hub validators; spokes connect to hubs only | Hub failure is high-impact; must be multi-zone replicated | Hub nodes are high-value DDoS targets | Medium |

The zone-sharded mesh is the default recommended topology for corridors with more than 12 validators. The flat mesh is acceptable for corridors with 4-8 validators where the quadratic connection count is manageable. The hierarchical tree requires explicit Board of Examiners review because it introduces structural single points of failure.

#### 4.2.3 Capacity considerations

Capacity planning for `KoreChain.Validators (transport)` must account for gossip fanout, eviction event throughput, ingress throttle processing, and forensic kit replay throughput. The architect must size each validator node to handle the P95 gossip fanout rate multiplied by the maximum message size, plus overhead for the LICK signing of each outbound gossip message.

A minimum production baseline is: four validator nodes per zone, 4 vCPUs and 16 GB RAM per node, 500 Mbps network interface per node. For corridors with more than 64 validators, the rate-limiter must be co-designed with the `DDoSShield` capacity to avoid the rate-limiter becoming a bottleneck during a DDoS event.

#### 4.2.4 Subsystems and named components

- **`GossipProtocol` service surface.** Rate-limited gossip over libp2p/pubsub pattern. The architect designs the rate caps, TTL bounds, and anti-amplification filters.
- **`EvictionPolicy` service surface.** Deterministic eviction of misbehaving peers. The architect designs the eviction trigger threshold, the grace period, and the evidence package format.
- **`IngressThrottle` service surface.** KorePulse-signal-driven throttle on sovereign ingress. The architect designs the KorePulse signal binding, the throttle step sizes, and the recovery criteria.
- **`NATTraversalKit` service surface.** STUN/TURN-style kit for sovereign edge ingress. The architect designs the STUN/TURN relay topology and the fallback to relay paths when direct traversal fails.
- **`MeshForensicsKit` service surface.** Forensic toolkit reconstructing mesh state from traces. The architect designs the trace storage format, the replay engine, and the integration with the KoreChain audit trail.

#### 4.2.5 Canonical data model

| Field | Type | Meaning | Retention |
|---|---|---|---|
| `korechain_vali_id` | UUIDv4 PK | Primary identifier | 7 years |
| `corridor_ref` | varchar(64) | Corridor or routing reference | 7 years |
| `persona_ref` | varchar(128) | Responsible persona handle | 7 years |
| `state_code` | smallint | Canonical state ordinal | 7 years |
| `evidence_ref` | varchar(256) | Signed artefact or witness record pointer | 7 years |
| `anchor_tx_id` | varchar(128) | KoreChain anchor transaction reference | 7 years |
| `anchor_pending` | boolean | True if anchor SLO not yet met | 7 years |
| `recorded_at` | timestamptz | Timestamp of capture or state change | 7 years |
| `gossip_round` | bigint | Monotonic gossip round counter | 7 years |
| `ttl_remaining` | smallint | Remaining TTL hops at time of record | 7 years |

#### 4.2.6 Sovereign API surfaces

```
GET  /v1/mesh-transport/korechain_validators_transport/status
GET  /v1/mesh-transport/korechain_validators_transport/evidence/{id}
GET  /v1/mesh-transport/korechain_validators_transport/gossip-stats
POST /v1/mesh-transport/korechain_validators_transport/review
POST /v1/mesh-transport/korechain_validators_transport/attest
POST /v1/mesh-transport/korechain_validators_transport/anchor
POST /v1/mesh-transport/korechain_validators_transport/evict
```

All endpoints require a valid LICK-signed `Authorization` header and an `X-Kore-Corridor` header matching the caller's entitlement scope.

#### 4.2.7 `GossipProtocol` design rationale

The `GossipProtocol` implements a rate-limited pubsub gossip over libp2p. The architect must specify the maximum messages-per-second rate per source peer, the per-topic TTL in hops, and the anti-amplification filter coefficient. The anti-amplification filter ensures that a single source peer cannot cause a message to be re-broadcast more than a bounded number of times per receiving validator.

The rate cap must be set to accommodate the P99 legitimate gossip rate with headroom of at least 30%. Setting the rate cap too low produces false-positive throttling of legitimate traffic; setting it too high creates an amplification risk. The architect must document the selected rate cap, the measurement basis, and the monitoring signal that will indicate when the cap needs revision.

#### 4.2.8 `EvictionPolicy` design rationale

The `EvictionPolicy` defines the conditions under which a peer whose `PeerScoreRubric` score has fallen below the eviction threshold is removed from the `PeerGraph`. The design must specify: the score threshold for initiating eviction (recommended: composite score below 0.2), the grace period during which the peer may recover (recommended: two consecutive 10-minute `TransportAttestation` sweeps), the evidence record format for the eviction event, and the re-admission criteria.

The eviction record must be anchored on KoreChain within 90 seconds of the eviction decision. The anchor reference is the legal basis for any subsequent dispute about whether the eviction was legitimate. A `MeshForensicsKit` trace covering the two sweeps before eviction must be attached to the eviction evidence record.

#### 4.2.9 `NATTraversalKit` design rationale

The `NATTraversalKit` provides STUN/TURN-style traversal for edge peers that sit behind NAT devices. The architect must design the STUN server placement, the TURN relay capacity, and the fallback logic when direct traversal fails. The STUN/TURN servers are trust boundary points: they see source IP addresses and connection metadata. The data retention policy for STUN/TURN server logs must comply with the 7-year sovereign evidence retention requirement.

The STUN servers must be co-located with `KoreMesh` nodes to minimise the traversal latency and to ensure that traversal events are captured in the same evidence pipeline as `PeerGraph` events. The TURN relay nodes must be sized to handle the P99 simultaneous edge peer connection rate with at least 50% headroom for burst.

#### 4.2.10 `IngressThrottle` design rationale

The `IngressThrottle` binds to KorePulse signals to adjust the ingress throttle in real time. The architect must design the signal binding topology: which KorePulse signals trigger which throttle step changes, how quickly the throttle recovers after a signal clears, and how the throttle state is synchronised across all validator nodes in the cluster.

An unsynchronised throttle — where different nodes have different throttle states — creates inconsistent evidence records and must be treated as an evidence gap. The synchronisation mechanism must be implemented using the same `GossipProtocol` that distributes other corridor state updates, with a dedicated topic for throttle-state messages carrying elevated priority.

#### 4.2.11 `MeshForensicsKit` design rationale

The `MeshForensicsKit` stores gossip traces in a format that supports replay for forensic reconstruction of the mesh state at any point in the 7-year retention window. The architect must design the trace storage topology (co-located with validators or in a dedicated evidence store), the replay engine's consistency model, and the integration with the KoreChain anchor trail.

The kit is the primary evidence source for Board and regulator investigations. Its storage must be designed to survive the failure of any single node without evidence loss. A minimum replication factor of 3 across distinct storage nodes is required. The trace format must be self-describing and include a KoreChain anchor reference for each trace segment.

---

### 4.3 KoreBridge (mesh transport)

#### 4.3.1 Purpose and design charter

`KoreBridge (mesh transport)` is the sovereign trust boundary and multiplexing surface for the Mesh & Transport track. Its design charter is to enforce mutual-TLS handshake with sovereign trust anchors on all cross-corridor connections, to multiplex validator duties over QUIC streams, to provide DDoS protection at the corridor ingress boundary, and to expose a software-defined networking overlay that maps corridors to transport paths. It is the outermost defensive surface of the corridor.

From an architect perspective, `KoreBridge (mesh transport)` is the only component that every corridor participant must traverse; a design fault here affects the entire corridor population. The architect must design the trust boundary layers, the mTLS handshake evidence format, the QUIC stream allocation schema, the DDoS challenge protocol, and the SDN controller topology with the understanding that all of these decisions directly determine the sovereign posture of the corridor.

#### 4.3.2 Topology options and design decisions

| Topology | Description | Trust boundary posture | Latency impact | Resilience |
|---|---|---|---|---|
| Single KoreBridge cluster per region | One cluster handles all corridor ingress for the region | Single enforcement point per region | Lowest | Region failure removes all ingress |
| Dual KoreBridge cluster per region | Two independent clusters per region; traffic distributed by DNS or anycast | Two enforcement points; consistency required | Low | Cluster failure covered |
| Per-corridor KoreBridge instances | Each corridor has its own dedicated KoreBridge instance | Strict isolation; no cross-corridor leakage | Variable | Failure is corridor-scoped |
| SDN-managed KoreBridge overlay | Instances managed by `CorridorSdn`; routing decisions made dynamically | Dynamic trust boundary; SDN controller is critical path | Variable | SDN controller failure is critical unless replicated |

The per-corridor design is preferred for high-sensitivity corridors where cross-corridor traffic leakage would constitute a sovereign evidence breach. The dual-cluster design is preferred for corridors that prioritise availability. In all cases the `CorridorSdn` overlay controller must be replicated across at least two zones.

#### 4.3.3 Capacity considerations

KoreBridge capacity planning must account for the TLS handshake rate, QUIC stream multiplexing throughput, and DDoS filter processing rate. The mTLS handshake is CPU-intensive; the architect must size KoreBridge nodes to handle the P99 handshake rate at full peer-join burst without exceeding 70% CPU utilisation. A minimum production baseline is: two KoreBridge nodes per zone, 16 vCPUs and 64 GB RAM per node, 10 Gbps network interface, hardware TLS offload where available.

#### 4.3.4 Subsystems and named components

- **`MTLSHandshake` service surface.** Mutual-TLS handshake with sovereign trust anchors. The architect designs the certificate chain, trust anchor rotation policy, and handshake failure evidence format.
- **`MeshTelemetry` service surface.** Telemetry on fanout, latency, and delivery guarantees. The architect designs the telemetry collection topology, metric retention policy, and alert thresholds.
- **`DDoSShield` service surface.** Rate-limiting ingress protection with cryptographic hashing. The architect designs the hash-based challenge mechanism, rate limit parameters, and integration with `IngressThrottle`.
- **`QuicMultiplexer` service surface.** QUIC-based multiplexer for validator duties. The architect designs the stream allocation schema, connection migration policy, and backpressure behaviour.
- **`CorridorSdn` service surface.** Software-defined networking overlay mapping corridors. The architect designs the SDN controller topology, flow table update protocol, and fail-closed failover behaviour.

#### 4.3.5 `MTLSHandshake` design rationale

The `MTLSHandshake` enforces mutual authentication using certificates signed by sovereign trust anchors. The architect must design the trust anchor hierarchy: the root CA operated by the Kore Nation, intermediate CAs per corridor or per region, and leaf certificates per peer or per persona. The certificate chain must satisfy RFC 5246 / RFC 8446. The handshake evidence record must include the certificate fingerprint, the trust anchor chain, the negotiated cipher suite, and the LICK signature of the KoreBridge node.

Trust anchor rotation — the process of replacing a sovereign CA certificate — is one of the highest-risk operations in the corridor. The architect must design the rotation ceremony including a dual-anchor acceptance period of at least 72 hours, during which both old and new trust anchors are accepted, and the evidence package that proves the rotation completed without creating an authentication gap.

#### 4.3.6 `MeshTelemetry` design rationale

`MeshTelemetry` collects metrics on gossip fanout, message delivery latency, and delivery guarantee satisfaction. The architect must design the telemetry pipeline so that telemetry data is correlated with evidence anchors on KoreChain: every SLO breach recorded in telemetry must correspond to a logged and anchored event in the evidence trail. Telemetry data that is not correlated with the evidence trail cannot be used as a Board defence artefact and must not be cited in regulatory responses.

#### 4.3.7 `DDoSShield` design rationale

The `DDoSShield` implements a hash-based challenge protocol at the corridor ingress to reject traffic from sources that cannot complete a cryptographic challenge. The architect must specify the challenge algorithm (HMAC-SHA256 over a server-issued nonce), the challenge difficulty, and the whitelist criteria for trusted peers whose traffic bypasses the challenge. The challenge difficulty must be calibrated so that legitimate peers complete the challenge within 5 seconds while the cost of generating valid challenges at DDoS scale remains prohibitive.

The `DDoSShield` evidence record for each issued challenge must be anchored within 300 seconds (batch compaction SLO). The record must include the source address, the challenge nonce, the issue timestamp, and whether the challenge was successfully completed.

#### 4.3.8 `QuicMultiplexer` design rationale

The `QuicMultiplexer` maps validator duties to QUIC streams within a single QUIC connection, reducing per-message overhead and enabling independent flow control per duty type. The architect must design the stream allocation schema: which validator duty types use which stream priority class, how streams are preempted under backpressure, and how connection migration is handled when a validator node moves.

The migration design must ensure that in-flight evidence records are not lost during migration. The architect must specify the buffering and retransmission policy for evidence-write requests that are in-flight at the time of migration, and must document the evidence continuity guarantee in the ADR.

#### 4.3.9 `CorridorSdn` design rationale

`CorridorSdn` is the software-defined networking overlay that maps logical corridor identifiers to physical transport paths. The architect must design the SDN controller topology with the understanding that the controller is a critical path component: if the controller is unreachable, KoreBridge nodes must fail-closed (blocking all new connections) rather than fail-open (allowing unauthenticated connections). The fail-closed behaviour must be the default and must be configurable only by a sovereign operator with the appropriate entitlement.

The SDN controller must be replicated across at least two availability zones. The replication protocol must ensure that flow table updates are applied consistently across all controller replicas before they are propagated to the KoreBridge nodes. Inconsistent flow table states across KoreBridge nodes constitute an evidence gap and must be treated as a corridor incident.

---

## 5. Architecture Patterns

### 5.1 Mesh Topology Design Options

The following table presents the principal mesh topology design options for the Mesh & Transport corridor at the Architect tier, with trade-offs across the dimensions most relevant to sovereign evidence and SLO adherence.

| Pattern | Node placement | Routing graph design | Redundancy | Latency profile | SLO risk | Sovereign evidence risk |
|---|---|---|---|---|---|---|
| Full mesh | All nodes connected to all others | Complete graph | Highest | Low inter-node | Low under normal load | Low if all nodes anchor |
| Zone-sharded mesh | Nodes partitioned by zone; inter-zone relays | Partitioned graph with relay edges | Zone-level | Low intra-zone; moderate inter-zone | Low | Low if relay nodes anchor |
| Hierarchical mesh | Leaf nodes connect to relay; relay connects to core | Tree with core at root | Core is single point unless replicated | Moderate | Moderate if core is overloaded | High if core anchor fails |
| Hub-and-spoke | Spoke nodes connect to hub only | Star graph | Hub failure is total | Low spoke-to-hub; hub fan-out can bottleneck | High if hub is overloaded | High if hub anchor fails |
| Sovereign ring | Nodes connected in a directed ring with chords | Ring with chord shortcuts | Ring break isolates segments unless chords are used | Predictable hop count | Moderate | Moderate |

The zone-sharded mesh is the default recommended pattern for production corridors with 8 or more nodes. The full mesh is acceptable for small corridors (4-7 nodes) where operational simplicity outweighs quadratic scaling concern. The hierarchical and hub-and-spoke patterns require explicit Board of Examiners review because they introduce structural single points of failure that must be mitigated at the design level.

### 5.2 Routing Redundancy Design

Routing redundancy in the Mesh & Transport corridor is achieved through three mechanisms: primary-path / standby-path designation in the `RouteTable`, automatic failover triggered by `PeerScoreRubric` score degradation, and manual sovereign failover ceremony for planned maintenance windows.

**Primary-path design.** The primary path is the route with the lowest composite latency score across the current peer set. The architect specifies the selection algorithm (weighted Dijkstra over the `PeerGraph` is the sovereign standard) and the update trigger (peer score change, new peer join, peer eviction, or periodic route table refresh).

**Automatic failover design.** Automatic failover is triggered when the primary-path composite score degrades below the standby-path threshold, or when the primary-path anchor latency exceeds 70 seconds (leaving 20 seconds of headroom before SLO breach). The failover activates the standby path and records a signed evidence event anchored within the SLO. The architect must demonstrate that the standby path has been validated in the capacity model and has adequate headroom for the full corridor load.

**Sovereign failover ceremony.** Planned maintenance requires a sovereign failover ceremony. The responsible persona opens a maintenance window record on KoreChain, activates the standby path, performs the maintenance, validates the restored path using the `TransportAttestation` sweep, and closes the maintenance window record. All records are anchored within the SLO.

```bash
korecli mesh-transport routetable \
  --corridor corridor:prod:mesh-transport \
  --action failover-activate \
  --path standby-path-01 \
  --reason maintenance \
  --persona $OPERATOR_PERSONA \
  --sign-with $LICK_KEY_FAMILY
```

### 5.3 Transport Attestation Architecture

The transport attestation architecture defines what is anchored, when it is anchored, and how the anchor is verified. The following table defines the attestation event catalogue for the Mesh & Transport track.

| Event type | Triggering condition | Key evidence fields | Anchor SLO | Retention |
|---|---|---|---|---|
| Peer join | New peer accepted into `PeerGraph` | peer_id, cert_fingerprint, join_timestamp, initial_score, anchor_tx_id | 90 s | 7 years |
| Peer eviction | Peer removed via `EvictionPolicy` | peer_id, eviction_timestamp, final_score, eviction_reason, anchor_tx_id | 90 s | 7 years |
| Route table update | `RouteTable` version incremented | routetable_version, update_trigger, affected_paths, anchor_tx_id | 90 s | 7 years |
| Gossip rate limit breach | Source peer exceeds rate cap | source_peer_id, breach_timestamp, rate_observed, rate_limit, anchor_tx_id | 90 s | 7 years |
| mTLS handshake failure | Peer presents invalid certificate | peer_addr, failure_reason, cert_fingerprint_presented, anchor_tx_id | 90 s | 7 years |
| IngressThrottle activation | KorePulse signal triggers throttle | signal_id, throttle_level, activation_timestamp, anchor_tx_id | 90 s | 7 years |
| TransportAttestation sweep | Scheduled sweep every 10 min | sweep_id, peer_count, routetable_hash, peergraph_hash, anchor_tx_id | 300 s | 7 years |
| KoreChain sweep anchor | 15-minute KoreChain sweep | sweep_timestamp, records_anchored, unanchored_count, anchor_tx_id | N/A | 7 years |
| DDoS challenge issued | `DDoSShield` issues challenge | source_addr, challenge_nonce, issue_timestamp, result, anchor_tx_id | 300 s | 7 years |
| Session resumption | `SessionResumptionCache` hit | peer_id, session_id, resumption_timestamp, anchor_tx_id | 300 s | 7 years |

The architect must ensure that the evidence pipeline from event occurrence to KoreChain anchor can sustain the P99 event rate without exceeding the SLO. The evidence pipeline design must include a buffer with at least 5 minutes of event storage to absorb transient anchor latency spikes.

### 5.4 Corridor Trust Boundary Design

The corridor trust boundary defines the security perimeter within which sovereign evidence is generated and outside which all traffic is treated as untrusted. The architect must specify three boundary layers.

**Layer 1 — Network boundary.** The outermost layer, enforced by `DDoSShield` and `CorridorSdn`. Traffic entering the corridor from external networks must pass through the `DDoSShield` challenge before any session is established. The `CorridorSdn` overlay enforces network-level segmentation between corridors, ensuring that traffic from one corridor cannot traverse the boundary of another.

**Layer 2 — Transport boundary.** The middle layer, enforced by `MTLSHandshake` and `NATTraversalKit`. All corridor peers must present a valid certificate signed by a sovereign trust anchor. Peers behind NAT devices use `NATTraversalKit` to establish traversal before attempting the mTLS handshake. Certificate validation failures are anchored as evidence events at this layer.

**Layer 3 — Application boundary.** The innermost layer, enforced by LICK signing (HMAC-SHA256, RSA-4096) and the `PeerGraph` entitlement check. All API requests must carry a valid LICK-signed `Authorization` header. Requests from peers not present in the current `PeerGraph` are rejected with HTTP 401 regardless of their certificate validity.

The three-layer trust boundary means that a peer must satisfy all three layers to participate in the corridor. The architect must document in the trust boundary ADR the specific evidence record produced at each layer boundary for every successful and every failed boundary crossing.

### 5.5 Latency SLO Architecture

The latency SLO architecture addresses two distinct SLO classes: the 90-second evidence write SLO and the 300-second batch compaction SLO.

**90-second evidence write SLO.** The critical path through the evidence pipeline is: event occurrence to LICK signing to evidence record write to anchor request to KoreChain confirmation to `anchor_tx_id` populated. The sum of latencies on this path must not exceed 90 seconds at P99. The architect must instrument each stage and configure an alert when the aggregate P95 latency exceeds 60 seconds, providing 30 seconds of headroom.

**300-second batch compaction SLO.** Batch compaction jobs that re-anchor large sets of records must complete within 300 seconds. The architect must size the compaction worker pool to handle the maximum expected compaction batch at P99 without exceeding this bound.

**Routing optimisation for SLO adherence.** The `RouteTable` path selection algorithm must prefer paths with lower observed latency to the KoreChain anchor endpoint. The architect must instrument the anchor latency as a metric in `MeshTelemetry` and configure alerts for P95 anchor latency above 60 seconds.

**Failover design for SLO protection.** If the primary KoreChain anchor endpoint is unreachable, the corridor must fail over to a secondary anchor endpoint within 30 seconds. The failover must be automatic. The failover event itself must be anchored on the secondary endpoint within the SLO.

| Stage | Budget (s) | Alert threshold (s) | Metric label |
|---|---:|---:|---|
| LICK signing | 2 | 1.5 | `evidence.sign_latency_p99` |
| Evidence record write | 5 | 4 | `evidence.write_latency_p99` |
| Anchor request (to KoreChain) | 10 | 8 | `anchor.request_latency_p99` |
| KoreChain confirmation | 60 | 45 | `anchor.confirm_latency_p99` |
| `anchor_tx_id` population | 3 | 2 | `evidence.anchor_populate_p99` |
| **Total** | **80** | **60** | |

### 5.6 Sovereign Evidence Architecture for Transport Events

The sovereign evidence architecture for transport events defines four structural invariants (Section 3.4) and the operational procedures that enforce them.

**What is anchored.** Every event in the attestation catalogue (Section 5.3) is anchored. The anchor is not optional; it is the legal basis for sovereign attestation. Any event that is not anchored is, from a sovereign evidence perspective, an event that did not occur.

**When it is anchored.** Write events are anchored within 90 seconds. Batch compaction events are anchored within 300 seconds. KoreChain performs a sweep anchor every 15 minutes that captures any records not yet individually anchored.

**How the anchor is verified.** The `anchor_tx_id` in each evidence record is the KoreChain transaction identifier. Verification consists of querying the KoreChain read endpoint with the `anchor_tx_id` and confirming that the returned transaction matches the record's content hash.

```bash
korecli chain verify-anchor \
  --anchor-tx-id "${ANCHOR_TX_ID}" \
  --record-hash "${RECORD_CONTENT_HASH}" \
  --corridor "${CORRIDOR_REF}" \
  --sign-with $LICK_KEY_FAMILY
```

**Evidence gap procedure.** If any record is found with `anchor_tx_id=null` after the 15-minute sweep window, it must be re-queued for anchoring via the compaction service. Records more than 48 hours old with `anchor_tx_id=null` must be escalated to the Sovereign Auditor. The escalation opens a `CASE_ELEVATED` in Sentinel and requires a corrective action plan within 24 hours.

### 5.7 Disaster Recovery for Transport Layer

The disaster recovery design must address three failure scenarios with defined RTO, RPO, recovery procedure, and evidence artefacts.

| Failure scenario | RTO | RPO | Recovery mechanism | Evidence artefact |
|---|---|---|---|---|
| Single node failure | 60 s | 0 (in-flight records replicated) | Automatic replacement from standby pool | Node replacement record anchored within 90 s |
| Zone failure | 120 s | 0 if cross-zone replication is synchronous | Automatic failover to surviving zones | Zone failover record anchored within 90 s |
| Region failure (active-passive) | 600 s | Up to 15 min anchor lag if async replication | Sovereign failover ceremony; operator activates standby region | Ceremony record anchored on standby KoreChain within 90 s |
| Region failure (active-active) | 30 s | 0 if replication is synchronous | Automatic DNS failover to surviving region | Automatic failover record anchored within 90 s |
| KoreChain anchor endpoint failure | 30 s | 0 | Automatic failover to secondary anchor endpoint | Failover record anchored on secondary endpoint within 90 s |
| `CorridorSdn` controller failure | 10 s (fail-closed) | 0 | Automatic fail-closed; no new connections until controller restored | Fail-closed event anchored within 90 s |

The DR procedures must be tested in the sandbox corridor before production ratification. The test evidence bundle — comprising the test records, anchor confirmations, and a signed post-test declaration — must be submitted to the Corridor Chamber along with the production design.

---

## 6. Architecture Decision Records

Architecture Decision Records (ADRs) are the primary design accountability artefact for the Architect tier. Each ADR documents a significant design decision, the options considered, the option selected, the reasoning, the consequences, and a Bond of Honour declaration. Three example ADRs are provided below.

### ADR-MT-001: Selection of Libp2p/gRPC Hybrid Transport over Pure gRPC

**Status.** Accepted.

**Context.** The corridor requires a transport layer that supports peer-to-peer gossip between a variable-sized validator set (4 to 512 validators) while also supporting point-to-point service calls between sovereign services. A pure gRPC transport does not natively support the pubsub gossip pattern required by `GossipProtocol`. A pure libp2p transport lacks the strong typing and service contract enforcement of gRPC. A hybrid approach is required to satisfy both sovereign pillars 1 and 2.

**Options considered.**

| Option | Advantages | Disadvantages |
|---|---|---|
| Pure gRPC | Strong typing; mature tooling; easy mTLS | No native pubsub; gossip requires polling or simulated pubsub over gRPC streams |
| Pure libp2p | Native pubsub; peer discovery; NAT traversal | Weaker typing; less mature security tooling; mTLS requires additional configuration |
| Libp2p/gRPC hybrid | Combines strengths of both; aligns with sovereign pillar 1 | Two transport stacks to maintain; shared trust anchor management is complex |

**Decision.** The libp2p/gRPC hybrid is adopted. The gossip path (`GossipProtocol`, `PeerGraph` updates) uses libp2p/pubsub. The service call path (evidence anchoring, `RouteTable` queries, API endpoints) uses gRPC. Both paths share the same mTLS trust anchor hierarchy enforced by `MTLSHandshake` at the `KoreBridge (mesh transport)` boundary.

**Consequences.** The trust anchor hierarchy must cover both transport stacks. The `SessionResumptionCache` must cache sessions for both paths. The `MeshForensicsKit` must be able to reconstruct events from both libp2p traces and gRPC access logs.

**Bond of Honour declaration.** The architect declares that this decision meets all seven sovereign pillars, that the residual risk (two-stack maintenance complexity) has been disclosed to the Corridor Chamber, and that the decision is ratified on the record.

---

### ADR-MT-002: KoreChain Anchoring Cadence for Transport Events

**Status.** Accepted.

**Context.** Transport events in the Mesh & Transport corridor occur at high frequency (up to 10,000 events per minute under peak load). Anchoring every event individually on KoreChain would produce excessive chain load. Batch anchoring reduces chain load but increases the latency between event occurrence and anchor confirmation, creating SLO risk.

**Options considered.**

| Option | Chain load | Anchor latency | SLO risk |
|---|---|---|---|
| Per-event anchoring | Very high | Very low (< 5 s) | None |
| 15-second batch | Low | Up to 15 s | Low |
| 60-second batch | Very low | Up to 60 s | Moderate (30 s before SLO breach) |
| KoreChain sweep anchor only | Minimal | Up to 15 min | High for write events |

**Decision.** A 15-second batch cadence is adopted for write events, satisfying the 90-second SLO with a 75-second margin. The 15-minute KoreChain sweep anchor is retained as the backstop. Batch compaction events use a 300-second window.

**Consequences.** The anchor batch queue must survive node failure without losing queued events. The batch processor must be replicated across at least two nodes. The `anchor_pending=true` flag is set for all records from event write until the batch anchor confirms.

**Bond of Honour declaration.** The architect declares that this cadence meets the sovereign evidence SLO under the P99 load condition defined in the capacity plan, that the residual risk (batch queue failure) has been mitigated through replication, and that the decision is ratified on the record.

---

### ADR-MT-003: Zone-Sharded Mesh Topology for KoreMesh

**Status.** Accepted.

**Context.** The production corridor operates with 24 to 96 `KoreMesh` nodes across three availability zones. A full mesh would require up to 4,560 peer connections at 96 nodes. A zone-sharded mesh reduces peer connections significantly while preserving zone-level resilience.

**Options considered.**

| Option | Connections at 96 nodes / 3 zones | Failure isolation | Evidence risk |
|---|---|---|---|
| Full mesh | 4,560 | None | Low if all nodes anchor |
| Zone-sharded mesh | ~1,545 (1,536 intra + 9 inter) | Zone failure isolated | Low if relay nodes anchor |
| Hierarchical tree | ~352 | Core is critical path | High if core fails |

**Decision.** Zone-sharded mesh is adopted. Each zone contains 32 nodes in a full intra-zone mesh. Three inter-zone relay nodes (one per zone) handle cross-zone gossip. The relay nodes are replicated across sub-zones within each zone to eliminate the relay as a single point of failure.

**Consequences.** Gossip propagation across zones adds one relay hop, increasing P99 cross-zone gossip latency by approximately 5-20 ms. This is acceptable within the 90-second SLO. The relay node placement must be documented in the topology artefact submitted to the Corridor Chamber.

**Bond of Honour declaration.** The architect declares that this topology meets the sovereign evidence SLO, that inter-zone relay replication eliminates the structural single point of failure, that the residual risk (simultaneous failure of all relay nodes in a zone) has been disclosed, and that the decision is ratified on the record.

---

## 7. Compliance Architecture Obligations

### 7.1 RFC 5246 / RFC 8446 Obligations

The architect must ensure that all mTLS configurations specify TLS 1.3 as the minimum acceptable version, that negotiated cipher suites are restricted to those approved by RFC 8446, and that certificate validity periods comply with the sovereign trust anchor policy. Any deviation requires a documented waiver from the Corridor Chamber. The handshake failure evidence record must identify the specific RFC clause violated.

### 7.2 NIST SP 800-77 Rev 1 Obligations

Where IPsec tunnels are used for inter-node or inter-zone communication, the architect must specify IKEv2 as the key exchange protocol, AES-256-GCM as the encryption algorithm, and SHA-384 as the integrity algorithm. Key lifetimes must not exceed 86,400 seconds without re-keying. The key management design must be documented in the inter-node communication topology ADR.

### 7.3 RFC 9000 Obligations

The `QuicMultiplexer` design must satisfy RFC 9000 requirements for 0-RTT and 1-RTT handshake, connection migration, and flow control. The architect must demonstrate that the QUIC configuration does not introduce anti-replay vulnerabilities in the 0-RTT path. Evidence-write requests must not use 0-RTT if they carry unique evidence identifiers that could be replayed.

### 7.4 ENISA Obligations

The architect must demonstrate that the `DDoSShield` design aligns with ENISA recommendations on resilience: ingress rate limiting, source validation, and traffic scrubbing. The security architecture document must reference ENISA guidelines explicitly and must show how each recommendation is addressed in the design.

### 7.5 ISO/IEC 27033 Obligations

The network security architecture must demonstrate compliance with ISO/IEC 27033 requirements for network zone design, traffic filtering, and intrusion detection. The `CorridorSdn` overlay must implement flow-level traffic filtering. The architect must document the filtering rules and the change control process for rule updates. Rule changes without a change control record are a sovereign evidence breach.

---

## 8. Architect Role Obligations

| Obligation | Description | Evidence required | Consequence of failure |
|---|---|---|---|
| Topology ADR | Produce and ratify an ADR for every major topology decision | Signed ADR with Bond of Honour declaration; Corridor Chamber ratification record | Design is unratified; production deployment blocked |
| Capacity model | Produce a capacity model demonstrating SLO adherence at P99 | Capacity model document; signed by architect; reviewed by Lead Faculty | SLO breach risk unmitigated; Corridor Chamber review triggered |
| DR design | Produce a DR design covering all failure scenarios | DR design document; test evidence bundle; Corridor Chamber sign-off | Production corridor has unmitigated DR risk; Board finding |
| Compliance architecture | Produce compliance architecture documentation for all five regulatory anchors | Compliance document; cross-referenced to each anchor | Regulatory exposure; Sovereign Auditor escalation |
| Trust boundary ADR | Produce and ratify an ADR for the trust boundary design | Signed ADR; Corridor Chamber ratification record | Security posture undocumented; Board finding |
| Evidence pipeline design | Design the evidence pipeline from event to anchor | Evidence pipeline document; capacity analysis for P99 load | SLO breach risk; evidence gap risk; Board finding |
| Attestation catalogue | Produce a signed attestation catalogue listing all anchored event types | Attestation catalogue; signed by architect and Corridor Chamber | Evidence gaps at audit; Sovereign Auditor escalation |
| Bond of Honour declaration | Include Bond of Honour declaration in every ADR | Declaration text in each ADR | ADR incomplete; not accepted for ratification |
| Sandbox DR test | Execute DR procedures in sandbox and produce test evidence bundle | Test records; anchor confirmations; signed post-test declaration | Production DR design is unvalidated; deployment blocked |
| Annual design review | Review all ADRs annually for drift from production reality | Annual review record; updated ADRs where needed; Corridor Chamber acknowledgement | Credential re-attestation blocked; Board finding |

---

## 9. Failure-Mode-to-Design-Remedy Matrix

| Failure mode | Affected subsystem | Design remedy | Regulatory anchor | Evidence gap risk |
|---|---|---|---|---|
| `PeerGraph` replication lag under zone failure | `KoreMesh` | Multi-zone synchronous replication; zone-sharded mesh topology | RFC 5246 / RFC 8446 | High if anchor pipeline runs through failed zone |
| `GossipProtocol` amplification attack | `KoreChain.Validators (transport)` | Anti-amplification filter coefficient; per-source rate cap; `DDoSShield` integration | ENISA | Low if `IngressThrottle` is active |
| `MTLSHandshake` trust anchor expiry | `KoreBridge (mesh transport)` | Automated certificate rotation ceremony; dual-anchor acceptance period of 72 h | RFC 5246 / RFC 8446 | Moderate during rotation window |
| `SessionResumptionCache` stale session after eviction | `KoreMesh` | Cache invalidation on `EvictionPolicy` trigger; `anchor_tx_id` cross-check on session resume | RFC 5246 / RFC 8446 | High if evicted peer resumes session without re-auth |
| `RouteTable` stale route after peer eviction | `KoreMesh` | Route table refresh triggered by every `EvictionPolicy` event; TTL bounded to gossip propagation window | ISO/IEC 27033 | Moderate if stale route persists beyond 90 s |
| `EvictionPolicy` evidence not anchored | `KoreChain.Validators (transport)` | Synchronous anchor write on eviction decision; compaction backstop; escalation for `anchor_tx_id=null` records older than 48 h | NIST SP 800-77 | Critical — eviction without anchor is legally unrecognised |
| `QuicMultiplexer` in-flight loss on connection migration | `KoreBridge (mesh transport)` | In-flight evidence records buffered until migration confirmed; retransmit on migration failure | RFC 9000 | High if buffer is not designed to survive migration |
| `IngressThrottle` desynchronisation across validator nodes | `KoreChain.Validators (transport)` | Distributed throttle state synchronised via dedicated `GossipProtocol` topic with elevated priority | ENISA | Moderate — inconsistent throttle produces inconsistent evidence |
| `CorridorSdn` controller failure | `KoreBridge (mesh transport)` | SDN controller replicated across zones; fail-closed behaviour on controller loss | ISO/IEC 27033 | High if fail-open behaviour allows unauthenticated connections |
| `MeshForensicsKit` trace store failure | `KoreChain.Validators (transport)` | Trace store replicated with replication factor 3; anchored trace references survive store failure | NIST SP 800-77 | High if traces are the only evidence for a Board investigation |
| `NATTraversalKit` relay overload | `KoreChain.Validators (transport)` | TURN relay capacity sized to P99 edge peer join rate with 50% headroom; auto-scaling for burst | ENISA | Low if peers can retry after transient overload |
| `DDoSShield` false-positive blocking of legitimate peer | `KoreBridge (mesh transport)` | Challenge difficulty calibrated; whitelist for known trusted peers; challenge result anchored | ENISA | Moderate — blocked legitimate peer creates operational gap |
| KoreChain anchor endpoint unreachable | All | Secondary anchor endpoint with automatic failover within 30 s | All | Critical — all new events have `anchor_pending=true` until failover completes |
| `TransportAttestation` sweep missed | `KoreMesh` | Sweep scheduler with watchdog; missed sweep triggers `CASE_OPEN`; redundant scheduler in standby | RFC 5246 / RFC 8446 | High — missed sweep leaves peer set unattested for up to 15 min |
| `PeerScoreRubric` weighting drift | `KoreMesh` | Weighting parameters version-controlled; change control record required; signed ADR for any threshold change | ISO/IEC 27033 | Moderate — scoring drift produces incorrect eviction decisions |

---

## 10. Concept Dictionary

### 10.1 `PeerGraph`

**Definition.** Live graph of peers with scores and liveness signals.

**Doctrinal anchor.** `PeerGraph` satisfies pillar *Libp2p / gRPC hybrid transport with mTLS.* It resides in `KoreMesh`. At the Architect tier the candidate evaluates the sovereign meaning of this concept, designs the replication topology of the graph, specifies the consistency model under partition, and defends the evidence provenance of every peer join and eviction event recorded in the graph.

**Design implication.** The `PeerGraph` consistency model determines the evidence gap risk during network partition. An eventual-consistency model creates a window during which different nodes may see different graph states; this window must be bounded to less than the 90-second evidence SLO.

**Common misreading.** `PeerGraph` is not the same as `PeerScoreRubric`. `PeerGraph` is the live graph structure; `PeerScoreRubric` is the normalised scoring rubric that populates the edge weights of the graph.

### 10.2 `GossipProtocol`

**Definition.** Rate-limited gossip over libp2p/pubsub pattern.

**Doctrinal anchor.** `GossipProtocol` satisfies pillar *Gossip discipline — rate, TTL, anti-amplification.* It resides in `KoreChain.Validators (transport)`. At the Architect tier the candidate designs the rate cap parameters, the TTL bounds, the anti-amplification filter, and the gossip topology, and defends these choices against the sovereign pillars and regulatory anchors.

**Design implication.** The gossip rate cap and TTL interact. A short TTL with a low rate cap may cause state updates to expire before reaching all nodes. The architect must demonstrate analytically that the chosen parameters do not create either failure mode.

### 10.3 `MTLSHandshake`

**Definition.** Mutual-TLS handshake with sovereign trust anchors.

**Doctrinal anchor.** `MTLSHandshake` satisfies pillar *Peer scoring and eviction doctrine.* It resides in `KoreBridge (mesh transport)`. At the Architect tier the candidate designs the trust anchor hierarchy, specifies the certificate rotation ceremony, and produces the evidence record format for every handshake event.

**Design implication.** The trust anchor rotation ceremony is the highest-risk operation in the corridor trust boundary design. The dual-anchor acceptance period of at least 72 hours is mandatory to prevent authentication gaps during rotation.

### 10.4 `PeerScoreRubric`

**Definition.** Normalised rubric composing latency, drop, and honesty.

**Doctrinal anchor.** `PeerScoreRubric` satisfies pillar *NAT traversal and sovereign edge ingress.* It resides in `KoreMesh`. At the Architect tier the candidate designs the dimension weights, measurement windows, and eviction threshold, and produces an ADR justifying the weighting decisions.

**Design implication.** The minimum recommended weight for the honesty dimension is 0.4. Lower weights allow dishonest peers to maintain their position through good latency and drop metrics.

### 10.5 `EvictionPolicy`

**Definition.** Deterministic eviction of misbehaving peers.

**Doctrinal anchor.** `EvictionPolicy` satisfies pillar *Transport observability and sovereign routing metrics.* It resides in `KoreChain.Validators (transport)`. At the Architect tier the candidate designs the eviction trigger threshold, the grace period, and the evidence package, and demonstrates that every eviction event produces an anchor-confirmed record within 90 seconds.

### 10.6 `MeshTelemetry`

**Definition.** Telemetry on fanout, latency, and delivery guarantees.

**Doctrinal anchor.** `MeshTelemetry` satisfies pillar *DDoS posture and throttled ingress via KorePulse signals.* It resides in `KoreBridge (mesh transport)`. At the Architect tier the candidate designs the telemetry collection topology, metric retention policy, and SLO alerting thresholds. Telemetry data must be correlated with KoreChain evidence anchors to be usable as a Board defence artefact.

### 10.7 `RouteTable`

**Definition.** Dynamic route table selecting sovereign corridor paths.

**Doctrinal anchor.** `RouteTable` satisfies pillar *Libp2p / gRPC hybrid transport with mTLS.* It resides in `KoreMesh`. At the Architect tier the candidate designs the path selection algorithm, the refresh cadence, the stale-route TTL, and the failover activation logic.

### 10.8 `IngressThrottle`

**Definition.** KorePulse-signal-driven throttle on sovereign ingress.

**Doctrinal anchor.** `IngressThrottle` satisfies pillar *Gossip discipline — rate, TTL, anti-amplification.* It resides in `KoreChain.Validators (transport)`. At the Architect tier the candidate designs the KorePulse signal binding, the throttle step sizes, and the state synchronisation mechanism across all validator nodes.

### 10.9 `DDoSShield`

**Definition.** Rate-limiting ingress protection with cryptographic hashing.

**Doctrinal anchor.** `DDoSShield` satisfies pillar *Peer scoring and eviction doctrine.* It resides in `KoreBridge (mesh transport)`. At the Architect tier the candidate designs the HMAC-SHA256 hash-based challenge algorithm, the challenge difficulty, and the whitelist mechanism for trusted peers.

### 10.10 `TransportAttestation`

**Definition.** Periodic attestation of transport health and peer set.

**Doctrinal anchor.** `TransportAttestation` satisfies pillar *NAT traversal and sovereign edge ingress.* It resides in `KoreMesh`. At the Architect tier the candidate specifies the attestation interval (recommended 10 minutes), the evidence format including the `PeerGraph` Merkle root, and the integration with the KoreChain anchor schedule.

### 10.11 `NATTraversalKit`

**Definition.** STUN/TURN-style kit for sovereign edge ingress.

**Doctrinal anchor.** `NATTraversalKit` satisfies pillar *Transport observability and sovereign routing metrics.* It resides in `KoreChain.Validators (transport)`. At the Architect tier the candidate designs the STUN server placement, the TURN relay capacity, and the data retention policy for traversal logs in compliance with the 7-year retention requirement.

### 10.12 `QuicMultiplexer`

**Definition.** QUIC-based multiplexer for validator duties.

**Doctrinal anchor.** `QuicMultiplexer` satisfies pillar *DDoS posture and throttled ingress via KorePulse signals.* It resides in `KoreBridge (mesh transport)`. At the Architect tier the candidate designs the stream allocation schema, connection migration policy, in-flight evidence continuity guarantee, and anti-replay protections for 0-RTT evidence-write requests.

### 10.13 `SessionResumptionCache`

**Definition.** Resumption cache reducing handshake cost.

**Doctrinal anchor.** `SessionResumptionCache` satisfies pillar *Libp2p / gRPC hybrid transport with mTLS.* It resides in `KoreMesh`. At the Architect tier the candidate specifies the cache capacity, session TTL, and invalidation triggers — particularly the mandatory invalidation on `EvictionPolicy` trigger and on trust anchor rotation.

### 10.14 `MeshForensicsKit`

**Definition.** Forensic toolkit reconstructing mesh state from traces.

**Doctrinal anchor.** `MeshForensicsKit` satisfies pillar *Gossip discipline — rate, TTL, anti-amplification.* It resides in `KoreChain.Validators (transport)`. At the Architect tier the candidate designs the trace storage topology with replication factor 3, the replay engine, and the integration with KoreChain evidence anchors. The kit is the primary evidence source for Board and regulator investigations.

### 10.15 `CorridorSdn`

**Definition.** Software-defined networking overlay mapping corridors.

**Doctrinal anchor.** `CorridorSdn` satisfies pillar *Peer scoring and eviction doctrine.* It resides in `KoreBridge (mesh transport)`. At the Architect tier the candidate designs the SDN controller topology replicated across at least two zones, the flow table update protocol, and the fail-closed behaviour for controller failure. Fail-open behaviour is prohibited under the Bond of Honour.

---

*End of KoreChain-DLT Mesh & Transport Architect Handbook (`KN-CM-DLT-MT-X-001`).*
'@

Set-Content -Path $targetPath -Value $content -Encoding UTF8
$lines = (Get-Content $targetPath).Count
Write-Host "02-handbook.md written: $lines lines"
