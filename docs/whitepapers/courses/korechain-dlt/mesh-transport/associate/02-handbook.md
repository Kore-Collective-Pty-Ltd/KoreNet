# KoreChain-DLT — Mesh & Transport — Associate (KN-A-DLT-MT) — Student Handbook

## 1. Abstract

This student handbook is the sovereign institutional textbook for the KoreChain-DLT Mesh & Transport Associate credential (`KN-A-DLT-MT`, reference `KN-CM-DLT-MT-A-001`). It is authored from the production codebase and sovereign operating doctrine of the Kore Nation. The handbook carries candidates from prerequisite literacy to doctrinal and practical competence at the Associate tier.

The handbook covers the three anchor modules — `KoreMesh`, `KoreChain.Validators (transport)`, and `KoreBridge (mesh transport)` — together with all fifteen governing concepts of the track and the sovereign doctrine that binds them. Every concept is anchored to a named subsystem; every claim is referenced to production code or a sovereign standard; every evidence obligation is specified in the terms that the Board of Examiners applies during marking.

The handbook is part of the six-artefact credential pack: `01-syllabus.md`, `02-handbook.md` (this document), `03-lab-runbook.md`, `04-mock-exam.md`, `05-case-scenarios.md`, and `06-instructor-guide.md`. All six artefacts together constitute the credential pack. The handbook is the examiner's primary marking reference and the candidate's study text throughout the six-week programme.

The Associate tier prepares candidates for supervised operational work within the Mesh & Transport corridor. It certifies foundational understanding of mesh transport protocol architecture, message routing discipline, corridor topology, transport-layer attestation, failure-mode recognition, sovereign message guarantees, and awareness of regulatory anchors. Responsibilities reserved to higher tiers — ratification, independent audit, architecture authority — are noted where they arise but not examined at this level.

The handbook adopts sovereign institutional prose throughout: third-person, formal present tense, British English. Commands appear in fenced code blocks. State machines and role matrices appear as tables. Doctrinal statements appear as numbered lists. No placeholder text, no emoji, and no diagram markup appear anywhere in this document.

The LICK signing framework (HMAC-SHA256 for transport integrity; RSA-4096 for non-repudiation) underlies every operation described in this handbook. All evidence produced on the Mesh & Transport corridor is signed under LICK, timestamped, and anchored to KoreChain at a cadence not to exceed fifteen minutes. The sovereign evidence SLO is ninety seconds for write operations and three hundred seconds for batch compactions. All evidence is retained for seven years under sovereign doctrine, with moderation bundles held indefinitely for any open Bond of Honour matter.


## 2. Sovereign Pillars

1. Libp2p / gRPC hybrid transport with mTLS.
2. Gossip discipline — rate, TTL, anti-amplification.
3. Peer scoring and eviction doctrine.
4. NAT traversal and sovereign edge ingress.
5. Transport observability and sovereign routing metrics.
6. DDoS posture and throttled ingress via KorePulse signals.
7. Evidence must survive Board, regulator, and sovereign-auditor scrutiny.

These seven pillars are the doctrinal frame of the entire track. Every concept covered in this handbook serves one or more of these pillars. Every examination question is anchored to at least one. The candidate who cannot state all seven from memory cannot pass the viva.


## 3. Doctrinal Context

### 3.1 Why the Handbook is Authored

The Kore Nation operates the Mesh & Transport corridor as a sovereign instrument — not a commercial offering, not an experiment, but a fiduciary instrument of sovereign settlement. The sovereign posture requires that operators understand, doctrinally, what they do when they act on this corridor: not merely which commands they execute, but what sovereign obligations those commands discharge.

The handbook exists to inculcate that doctrinal understanding. The Board of Examiners marks candidates against it; faculty calibrate rubric against it; regulators observe its fidelity to the production codebase. No deviation from the handbook's doctrine is acceptable in examination or in production.

The handbook is not a command reference. Commands appear only as worked examples to ground concepts in operational reality. The candidate who memorises commands without understanding their doctrinal meaning cannot pass the scenario or viva components. The candidate who understands the doctrine can derive the correct command from first principles.

The Kore Nation's Bond of Honour is absolute: it applies to every sovereign action, every evidence submission, and every examination sitting. A candidate who fabricates evidence, misrepresents a state, or cites a regulatory anchor they cannot explain is in Bond breach. The Bond of Honour is not a formality; it is the sovereign moral instrument that makes the credential trustworthy.

### 3.2 The Mesh & Transport Track

The Mesh & Transport track covers: KoreMesh peer-to-peer gossip, transport security, and sovereign routing. Its anchor modules are `KoreMesh`, `KoreChain.Validators (transport)`, and `KoreBridge (mesh transport)`. Its fifteen governing concepts — `PeerGraph`, `GossipProtocol`, `MTLSHandshake`, `PeerScoreRubric`, `EvictionPolicy`, `MeshTelemetry`, `RouteTable`, `IngressThrottle`, `DDoSShield`, `TransportAttestation`, `NATTraversalKit`, `QuicMultiplexer`, `SessionResumptionCache`, `MeshForensicsKit`, and `CorridorSdn` — are each anchored to a named subsystem and a sovereign pillar.

The track's regulatory anchors are: RFC 5246 / RFC 8446 (TLS 1.2 / 1.3); NIST SP 800-77 Rev 1 (IPsec VPNs); RFC 9000 (QUIC) — transport-layer multiplexing; ENISA guidelines on secure communications; ISO/IEC 27033 (Network security). At the Associate tier, candidates must be able to name these anchors, state what they require, and identify which operations they govern.

The Mesh & Transport track is one of five KoreChain-DLT tracks. Each track has its own credential ladder: Associate, Practitioner, Engineer, Architect, and Sovereign Auditor. The Associate tier certifies foundational competence. The Practitioner tier certifies independent operational competence. Higher tiers certify architecture, ratification, and audit authority respectively.

The corridor topology for the Mesh & Transport track comprises three operational layers: the gossip layer (governed by `KoreChain.Validators (transport)` via `GossipProtocol`), the transport security layer (governed by `KoreBridge (mesh transport)` via `MTLSHandshake` and `DDoSShield`), and the routing layer (governed by `KoreMesh` via `PeerGraph` and `RouteTable`). These three layers are not independent: a failure in any one layer propagates evidence obligations to the other two.

### 3.3 Failure Modes Guarded Against

The handbook is structured in part defensively — organised around the failure modes the Kore Nation guards against in this track. Each failure mode has a defending discipline; each discipline has a named subsystem; each subsystem is covered in the module deep-dives below.

**Failure mode: PeerGraph mishandling.**
`PeerGraph` represents the live graph of peers with scores and liveness signals. If the peer graph is not correctly maintained, routing decisions become unsovereign — they may route traffic through peers that have been evicted or that have degraded scores. The defending discipline is continuous peer-graph attestation under the `TransportAttestation` surface. Incorrect handling produces evidence gaps that survive as Board findings and may constitute regulatory non-compliance under ISO/IEC 27033 (Network security).

**Failure mode: GossipProtocol mishandling.**
`GossipProtocol` represents rate-limited gossip over the libp2p/pubsub pattern. If gossip is not rate-limited, the corridor is vulnerable to amplification attacks; if gossip TTLs are not enforced, stale state propagates across the mesh. The defending discipline is gossip-rate enforcement and TTL governance under the `IngressThrottle` surface. Incorrect handling produces evidence gaps that survive as Board findings and may constitute regulatory non-compliance under NIST SP 800-77 Rev 1 (IPsec VPNs).

**Failure mode: MTLSHandshake mishandling.**
`MTLSHandshake` represents the mutual-TLS handshake with sovereign trust anchors. If the mTLS handshake is not completed correctly — if the sovereign trust anchor is not verified, or if a session is resumed without re-verifying the peer's certificate — the transport channel is unsovereign. The defending discipline is session-resumption governance under `SessionResumptionCache`. Incorrect handling produces evidence gaps that survive as Board findings and may constitute regulatory non-compliance under RFC 5246 / RFC 8446 (TLS 1.2 / 1.3).

**Failure mode: PeerScoreRubric mishandling.**
`PeerScoreRubric` represents the normalised rubric composing latency, drop rate, and honesty score. If scores are computed incorrectly or applied inconsistently, eviction decisions become arbitrary rather than deterministic, and the sovereign eviction doctrine is violated. The defending discipline is score-computation verification under the `PeerScoreRubric` surface itself, and eviction-decision audit under `EvictionPolicy`. Incorrect handling produces evidence gaps that survive as Board findings.

**Failure mode: EvictionPolicy mishandling.**
`EvictionPolicy` represents deterministic eviction of misbehaving peers. If eviction is not triggered correctly — or if evicted peers are re-admitted without a documented remediation path — the peer set becomes contaminated. The defending discipline is eviction-record governance and post-eviction audit. Incorrect handling produces evidence gaps that survive as Board findings and may constitute regulatory non-compliance under ISO/IEC 27033 (Network security).

**Failure mode: MeshTelemetry mishandling.**
`MeshTelemetry` represents telemetry on fanout, latency, and delivery guarantees. If telemetry is incomplete, the corridor's delivery guarantees cannot be verified; if fanout metrics are absent, amplification cannot be detected. The defending discipline is telemetry completeness under `MeshTelemetry` and observability governance under `KoreBridge (mesh transport)`. Incorrect handling produces evidence gaps that survive as Board findings and may constitute regulatory non-compliance under ENISA guidelines on secure communications.

**Failure mode: Anchor gap.**
An anchor gap occurs when a sovereign record has been written locally but has not been anchored on KoreChain within the ninety-second SLO (or three-hundred-second compaction SLO). An un-anchored record is not sovereign evidence. The defending discipline is anchor-queue monitoring and compaction-lag alerting. Any record with `anchor_pending=true` beyond the SLO triggers a `CASE_OPEN` on the responsible persona.

**Failure mode: LICK signature absence.**
A submission without a valid LICK signature is refused at the gateway with HTTP 401 and a Sentinel `CASE_OPEN`. The candidate must re-sign and re-submit. There is no grace period: a submission without a LICK signature is treated as an anonymous submission and is doctrinally invalid regardless of the content it carries.

### 3.4 Regulatory Posture

The track is anchored to the following sovereign standards. The Associate tier requires familiarity with all five anchors — what they require, which operations they govern, and what evidence obligations they impose. No operation on this corridor is exempt from the regulatory framework.

1. **RFC 5246 / RFC 8446 (TLS 1.2 / 1.3).** Governs transport-layer security for all mTLS handshake and session-resumption operations. Requires that all sessions use sovereign trust anchors, that certificate chains are fully validated, and that session-resumption tokens are cryptographically bound to the original handshake.

2. **NIST SP 800-77 Rev 1 (IPsec VPNs).** Governs VPN and encrypted-tunnel configurations used in the sovereign edge-ingress path. Requires that all ingress tunnels use approved cipher suites and that tunnel-establishment records are retained for the prescribed period.

3. **RFC 9000 (QUIC) — transport-layer multiplexing.** Governs QUIC-based multiplexing operations in `QuicMultiplexer`. Requires that QUIC connections use sovereign-approved key-exchange parameters and that connection-establishment records are anchored on KoreChain.

4. **ENISA guidelines on secure communications.** Governs communications-security posture across the corridor, including gossip-rate controls, telemetry completeness, and DDoS-shield configuration. Requires documented evidence of each control for regulator inspection.

5. **ISO/IEC 27033 (Network security).** Governs network-security policy for the corridor as a whole, including peer-graph integrity, routing-table governance, and NAT-traversal configuration. Requires documented re-attestation at the prescribed cadence and a complete audit trail for regulator inspection.

Retention follows the sovereign schedule: all operational records are held for seven years; moderation bundles are held for seven years; any record subject to a Bond of Honour matter is held indefinitely until the matter is closed. The seven-year floor is a sovereign minimum; regulatory anchors may impose longer periods, which take precedence.


## 4. Module Deep-Dives

### 4.1 KoreMesh

#### 4.1.1 Purpose and Charter

`KoreMesh` is the sovereign routing and peer-graph module of the Mesh & Transport track. Its charter is to maintain the live graph of peers with scores and liveness signals, to compute and enforce the peer-score rubric, to manage the dynamic route table, to issue periodic transport attestations, and to manage the session-resumption cache for handshake-cost reduction.

`KoreMesh` is the authoritative source of truth for peer topology on the corridor. Every routing decision made by `KoreBridge (mesh transport)` is informed by the route table maintained by `KoreMesh`. Every eviction decision made by `KoreChain.Validators (transport)` is informed by the peer scores computed by `KoreMesh`. The module is therefore at the centre of the corridor's operational integrity.

Every production action on `KoreMesh` is LICK-signed (HMAC-SHA256 for transport, RSA-4096 for non-repudiation), timestamped, and anchored on KoreChain within ninety seconds for write operations and three hundred seconds for batch compactions. No operation completes without an anchor reference except under a documented sovereign compaction-lag waiver.

The APO (Attestable Posture Ordinance) state cycle for `KoreMesh` operations is: VISIBLE (the record is written and visible in the local store) → DEPENDABLE (the record has passed LICK verification and schema validation) → AVAILABLE (the record is available in the corridor audit trail) → SPENDABLE (the record has a valid `anchor_tx_id` and is sovereign evidence). A record that has not reached SPENDABLE is not sovereign evidence and cannot be presented to the Board or a regulator.

#### 4.1.2 Subsystems and Named Components

| Subsystem | Concept | Role in KoreMesh |
|---|---|---|
| PeerGraph service surface | `PeerGraph` | Maintains the live directed graph of corridor peers with latency scores, drop-rate scores, and liveness heartbeat signals |
| PeerScoreRubric service surface | `PeerScoreRubric` | Computes the normalised composite peer score from latency, drop, and honesty components; feeds into eviction decisions |
| RouteTable service surface | `RouteTable` | Maintains the dynamic route table selecting sovereign corridor paths based on current peer scores and corridor topology |
| TransportAttestation service surface | `TransportAttestation` | Issues periodic attestations of transport health, peer set composition, and route-table consistency |
| SessionResumptionCache service surface | `SessionResumptionCache` | Manages the TLS session-resumption cache to reduce handshake cost while maintaining sovereign trust-anchor requirements |

#### 4.1.3 Canonical Data Model

| Field | Type | Meaning | Retention |
|---|---|---|---|
| `koremesh_id` | UUIDv4 PK | Primary identifier for this `KoreMesh` record | 7 years |
| `corridor_ref` | varchar(64) | Corridor or routing reference under which the operation was performed | 7 years |
| `persona_ref` | varchar(128) | Responsible persona handle of the operator who initiated the operation | 7 years |
| `concept_tag` | varchar(64) | Named concept this record is associated with (e.g. `peergraph`, `routetable`) | 7 years |
| `state_code` | smallint | Canonical APO state ordinal: 0=REJECTED, 1=ACCEPTED, 3=CANCELLED, 5=STUCK | 7 years |
| `evidence_ref` | varchar(256) | Signed artefact pointer or witness record reference | 7 years |
| `anchor_tx_id` | varchar(128) | KoreChain anchor transaction reference; null until anchor SLO is met | 7 years |
| `anchor_pending` | boolean | True if the anchor SLO has not yet been satisfied | 7 years |
| `lick_sig` | varchar(512) | HMAC-SHA256 signature over the record body | 7 years |
| `rsa_sig` | varchar(1024) | RSA-4096 non-repudiation signature | 7 years |
| `recorded_at` | timestamptz | Timestamp of capture or state change | 7 years |
| `ttl_expires_at` | timestamptz | TTL expiry for gossip-propagated records; null for direct writes | 7 years |

#### 4.1.4 Sovereign API Surfaces

The following API surfaces are available on `KoreMesh`. All endpoints require a valid LICK-signed `Authorization` header and an `X-Kore-Corridor` header matching the caller's entitlement scope. Requests lacking either header are refused with HTTP 401 and a Sentinel `CASE_OPEN`. All responses include an `X-Kore-Anchor-Pending` header indicating whether the response record is fully anchored.

- `GET /v1/mesh-transport/koremesh/status` — Returns the operational status of `KoreMesh` for the specified corridor, including peer count, route-table version, and last attestation timestamp.
- `GET /v1/mesh-transport/koremesh/evidence/{id}` — Returns a specific evidence record by its `koremesh_id`, including LICK signature, anchor status, and full field set.
- `GET /v1/mesh-transport/koremesh/peers` — Returns the current peer graph as a paginated list, including peer handles, composite scores, and liveness status.
- `GET /v1/mesh-transport/koremesh/routes` — Returns the current route table as a paginated list, including path scores and preferred routes per corridor segment.
- `GET /v1/mesh-transport/koremesh/attestations` — Returns the recent transport attestation records, paginated by timestamp.
- `POST /v1/mesh-transport/koremesh/review` — Submits a review operation against a named concept (e.g. `peergraph`). Body must be LICK-signed. Returns a `koremesh_id` and initial `state_code`.
- `POST /v1/mesh-transport/koremesh/attest` — Submits a transport attestation request. Body must be LICK-signed. Returns an attestation record with `anchor_tx_id` once anchored.
- `POST /v1/mesh-transport/koremesh/anchor` — Submits a record to the anchor queue explicitly. Used when the automatic anchor cadence has not fired within the SLO.

#### 4.1.5 `PeerGraph` — Deep Concept Coverage

**Definition.** `PeerGraph` is the live directed graph of corridor peers maintained by `KoreMesh`. Each node in the graph represents a peer identified by its sovereign persona handle. Each edge carries a composite score derived from the `PeerScoreRubric` and a liveness signal derived from heartbeat gossip. The graph is updated continuously as new gossip events arrive and as attestation cycles complete.

**Associate obligations.** At the Associate tier, the candidate must be able to:

1. State the definition of `PeerGraph` without reference to notes: live graph of peers with scores and liveness signals.
2. Identify the doctrinal pillar it satisfies: Libp2p / gRPC hybrid transport with mTLS.
3. Locate a `PeerGraph` record in the sovereign audit trail within three minutes of a panel request.
4. Explain what `anchor_tx_id=null` means for a `PeerGraph` record and what corrective action is required.
5. Describe the APO state a `PeerGraph` record must reach before it is sovereign evidence: SPENDABLE.

**Worked example.**

The operator queries the current peer graph state for corridor `corridor:sandbox:mesh-transport-a`:

```bash
korecli mesh-transport review \
  --corridor corridor:sandbox:mesh-transport-a \
  --concept peergraph \
  --persona persona:kn:sandbox:mesh-transport:a:candidate-001 \
  --sign-with lick-family:sandbox:mesh-transport:a:001 \
  --out ./evidence/peergraph-20260429.json
```

The system processes the request through the following state transitions:

| Step | State code | State name | Description |
|---|---:|---|---|
| 1 | 0 | INITIAL | Envelope received at gateway; LICK signature validated |
| 2 | 1 | ACCEPTED | `KoreMesh` accepts the operation and writes the local record |
| 3 | — | VISIBLE | Record visible in local store; APO state: VISIBLE |
| 4 | — | DEPENDABLE | LICK verification complete; APO state: DEPENDABLE |
| 5 | — | AVAILABLE | Record available in corridor audit trail; APO state: AVAILABLE |
| 6 | — | SPENDABLE | Anchor SLO met; `anchor_tx_id` populated; APO state: SPENDABLE |

The resulting evidence record:

```json
{
  "koremesh_id": "550e8400-e29b-41d4-a716-446655440001",
  "corridor_ref": "corridor:sandbox:mesh-transport-a",
  "persona_ref": "persona:kn:sandbox:mesh-transport:a:candidate-001",
  "concept_tag": "peergraph",
  "state_code": 1,
  "evidence_ref": "anchor:korechain:root:2026-04-29T10:00:00Z:0x0001",
  "anchor_tx_id": "0xabcdef1234567890abcdef1234567890",
  "anchor_pending": false,
  "recorded_at": "2026-04-29T10:00:05.123Z"
}
```

The candidate must verify that `anchor_pending` is `false` and that `anchor_tx_id` is populated before treating this record as sovereign evidence.

#### 4.1.6 `PeerScoreRubric` — Deep Concept Coverage

**Definition.** `PeerScoreRubric` is the normalised rubric composing latency, drop rate, and honesty score into a single composite peer score. The rubric is computed deterministically: latency score, drop-rate score, and honesty score are each normalised to the range [0, 1] and then combined using the sovereign weighting formula. The result is a score in [0, 1] where 1 is the ideal peer and 0 triggers eviction consideration.

**Associate obligations.** At the Associate tier, the candidate must be able to:

1. State the definition of `PeerScoreRubric` without reference to notes: normalised rubric composing latency, drop, and honesty.
2. Identify the doctrinal pillar it satisfies: NAT traversal and sovereign edge ingress.
3. Explain the three input components (latency, drop, honesty) and their sovereign meaning.
4. Describe what happens when a peer's composite score falls below the eviction threshold.
5. Locate a `PeerScoreRubric` record in the sovereign audit trail within three minutes of a panel request.

**Worked example.**

The operator submits a peer-score review for a specific peer:

```bash
korecli mesh-transport evidence \
  --corridor corridor:sandbox:mesh-transport-a \
  --concept peerscorerubric \
  --peer-handle persona:kn:sandbox:peer-042 \
  --persona persona:kn:sandbox:mesh-transport:a:candidate-001 \
  --sign-with lick-family:sandbox:mesh-transport:a:001 \
  --out ./evidence/peerscorerubric-20260429.json
```

The resulting evidence record contains the composite score and the three component scores, all LICK-signed and anchored. The candidate verifies that the composite score reflects the correct weighting before submitting it as evidence of a correctly applied rubric.

#### 4.1.7 `RouteTable` — Deep Concept Coverage

**Definition.** `RouteTable` is the dynamic route table selecting sovereign corridor paths maintained by `KoreMesh`. The route table is updated continuously as peer scores change, as corridor segments are provisioned or decommissioned, and as sovereign routing policy is updated. Each entry in the route table maps a corridor segment to a ranked list of peer paths, with the highest-scoring path listed first.

**Associate obligations.** At the Associate tier, the candidate must be able to:

1. State the definition of `RouteTable` without reference to notes: dynamic route table selecting sovereign corridor paths.
2. Identify the doctrinal pillar it satisfies: Libp2p / gRPC hybrid transport with mTLS.
3. Explain what causes a route-table entry to be updated.
4. Describe the consequence of a route-table entry with no valid paths.
5. Locate a `RouteTable` record in the sovereign audit trail within three minutes of a panel request.

**Worked example.**

The operator queries the route table for a specific corridor segment:

```bash
korecli mesh-transport attest \
  --corridor corridor:sandbox:mesh-transport-a \
  --concept routetable \
  --persona persona:kn:sandbox:mesh-transport:a:candidate-001 \
  --sign-with lick-family:sandbox:mesh-transport:a:001 \
  --out ./evidence/routetable-20260429.json
```

The evidence record contains the route-table snapshot with all current paths, their peer handles, and their composite scores. A route-table record with `state_code=1` and a valid `anchor_tx_id` is sovereign evidence that the routing posture was correct at the recorded timestamp.

#### 4.1.8 `TransportAttestation` — Deep Concept Coverage

**Definition.** `TransportAttestation` is the periodic attestation of transport health and peer set composition issued by `KoreMesh`. Attestations are issued on the sovereign cadence (every fifteen minutes) and on demand. Each attestation record covers: the current peer count, the minimum and maximum composite peer scores, the route-table version, the session-cache hit rate, and the last handshake timestamp.

**Associate obligations.** At the Associate tier, the candidate must be able to:

1. State the definition of `TransportAttestation` without reference to notes: periodic attestation of transport health and peer set.
2. Identify the doctrinal pillar it satisfies: NAT traversal and sovereign edge ingress.
3. Explain why attestations are issued on a fifteen-minute cadence.
4. Describe the evidence consequence of a missed attestation cadence.
5. Locate a `TransportAttestation` record in the sovereign audit trail within three minutes of a panel request.

**Worked example.**

The operator submits an on-demand transport attestation:

```bash
korecli mesh-transport attest \
  --corridor corridor:sandbox:mesh-transport-a \
  --concept transportattestation \
  --persona persona:kn:sandbox:mesh-transport:a:candidate-001 \
  --sign-with lick-family:sandbox:mesh-transport:a:001 \
  --out ./evidence/transportattestation-20260429.json
```

The resulting evidence record contains the attestation snapshot with `peer_count`, `min_score`, `max_score`, `route_table_version`, `session_cache_hit_rate`, and `last_handshake_at`. All fields are included in the LICK signature. The `anchor_tx_id` must be populated within ninety seconds for the attestation to be sovereign evidence.

#### 4.1.9 `SessionResumptionCache` — Deep Concept Coverage

**Definition.** `SessionResumptionCache` is the TLS session-resumption cache maintained by `KoreMesh` to reduce the cost of repeated mTLS handshakes. The cache stores session-resumption tokens for active peers, each bound cryptographically to the original handshake under RFC 5246 / RFC 8446 (TLS 1.2 / 1.3). Tokens have a sovereign TTL; they are invalidated on peer eviction, on certificate expiry, and on explicit revocation.

**Associate obligations.** At the Associate tier, the candidate must be able to:

1. State the definition of `SessionResumptionCache` without reference to notes: resumption cache reducing handshake cost.
2. Identify the doctrinal pillar it satisfies: Libp2p / gRPC hybrid transport with mTLS.
3. Explain the three conditions under which a resumption token is invalidated.
4. Describe the regulatory obligation that governs resumption-token binding.
5. Locate a `SessionResumptionCache` record in the sovereign audit trail within three minutes of a panel request.

**Worked example.**

The operator reviews the session-resumption cache for a specific peer:

```bash
korecli mesh-transport review \
  --corridor corridor:sandbox:mesh-transport-a \
  --concept sessionresumptioncache \
  --persona persona:kn:sandbox:mesh-transport:a:candidate-001 \
  --sign-with lick-family:sandbox:mesh-transport:a:001 \
  --out ./evidence/sessionresumption-20260429.json
```

The evidence record contains the cache entry for the specified peer, including the token-expiry timestamp, the original-handshake reference, and the current validity status. An invalidated token must be evicted from the cache and a new full handshake must be completed before the peer is considered active.


### 4.2 KoreChain.Validators (transport)

#### 4.2.1 Purpose and Charter

`KoreChain.Validators (transport)` is the sovereign gossip and eviction module of the Mesh & Transport track. Its charter is to govern rate-limited gossip over the libp2p/pubsub pattern, to execute deterministic peer eviction, to apply KorePulse-signal-driven throttling on sovereign ingress, to manage the NAT-traversal kit for sovereign edge ingress, and to provide the forensic toolkit for reconstructing mesh state from traces.

`KoreChain.Validators (transport)` is the module responsible for the operational health of the gossip layer. It receives KorePulse signals from the corridor monitoring infrastructure and applies them as throttle adjustments on the `IngressThrottle` surface. It feeds eviction decisions to `KoreMesh` and receives peer-score inputs from `KoreMesh` to inform those decisions.

Every production action on `KoreChain.Validators (transport)` is LICK-signed, timestamped, and anchored on KoreChain within the sovereign evidence SLO. No operation completes without an anchor reference except under a documented sovereign compaction-lag waiver.

The APO state cycle for `KoreChain.Validators (transport)` operations follows the same sequence as `KoreMesh`: VISIBLE → DEPENDABLE → AVAILABLE → SPENDABLE. The module does not introduce any additional APO states; all state transitions are canonical across the track.

#### 4.2.2 Subsystems and Named Components

| Subsystem | Concept | Role in KoreChain.Validators (transport) |
|---|---|---|
| GossipProtocol service surface | `GossipProtocol` | Rate-limited gossip propagation over the libp2p/pubsub pattern with TTL enforcement and anti-amplification controls |
| EvictionPolicy service surface | `EvictionPolicy` | Deterministic eviction of misbehaving peers based on composite score thresholds and honesty-violation flags |
| IngressThrottle service surface | `IngressThrottle` | KorePulse-signal-driven throttle applied to sovereign ingress to guard against DDoS and gossip amplification |
| NATTraversalKit service surface | `NATTraversalKit` | STUN/TURN-style kit for sovereign edge ingress, enabling peers behind NAT to participate in the corridor |
| MeshForensicsKit service surface | `MeshForensicsKit` | Forensic toolkit for reconstructing mesh state from traces, used during incident investigation and Board inspection |

#### 4.2.3 Canonical Data Model

| Field | Type | Meaning | Retention |
|---|---|---|---|
| `korechain_vali_id` | UUIDv4 PK | Primary identifier for this validator record | 7 years |
| `corridor_ref` | varchar(64) | Corridor or routing reference under which the operation was performed | 7 years |
| `persona_ref` | varchar(128) | Responsible persona handle of the operator who initiated the operation | 7 years |
| `concept_tag` | varchar(64) | Named concept this record is associated with (e.g. `gossipprotocol`, `evictionpolicy`) | 7 years |
| `state_code` | smallint | Canonical APO state ordinal: 0=REJECTED, 1=ACCEPTED, 3=CANCELLED, 5=STUCK | 7 years |
| `evidence_ref` | varchar(256) | Signed artefact pointer or witness record reference | 7 years |
| `anchor_tx_id` | varchar(128) | KoreChain anchor transaction reference; null until anchor SLO is met | 7 years |
| `anchor_pending` | boolean | True if the anchor SLO has not yet been satisfied | 7 years |
| `lick_sig` | varchar(512) | HMAC-SHA256 signature over the record body | 7 years |
| `rsa_sig` | varchar(1024) | RSA-4096 non-repudiation signature | 7 years |
| `recorded_at` | timestamptz | Timestamp of capture or state change | 7 years |
| `pulse_signal_ref` | varchar(128) | KorePulse signal reference if this record was triggered by a throttle signal | 7 years |

#### 4.2.4 Sovereign API Surfaces

All endpoints require a valid LICK-signed `Authorization` header and an `X-Kore-Corridor` header matching the caller's entitlement scope. Requests lacking either header are refused with HTTP 401 and a Sentinel `CASE_OPEN`.

- `GET /v1/mesh-transport/korechain_validators_transport/status` — Returns the operational status of `KoreChain.Validators (transport)`, including gossip-rate utilisation, active throttle level, and last eviction timestamp.
- `GET /v1/mesh-transport/korechain_validators_transport/evidence/{id}` — Returns a specific evidence record by its `korechain_vali_id`.
- `GET /v1/mesh-transport/korechain_validators_transport/gossip/rate` — Returns the current gossip-rate metrics, including messages-per-second and TTL distribution.
- `GET /v1/mesh-transport/korechain_validators_transport/evictions` — Returns the eviction log, paginated, including reason codes and peer-score snapshots at time of eviction.
- `GET /v1/mesh-transport/korechain_validators_transport/throttle` — Returns the current throttle state, including the active KorePulse signal reference.
- `POST /v1/mesh-transport/korechain_validators_transport/review` — Submits a review operation against a named concept. Body must be LICK-signed.
- `POST /v1/mesh-transport/korechain_validators_transport/attest` — Submits an attestation request. Body must be LICK-signed.
- `POST /v1/mesh-transport/korechain_validators_transport/anchor` — Explicit anchor submission for records approaching SLO breach.

#### 4.2.5 `GossipProtocol` — Deep Concept Coverage

**Definition.** `GossipProtocol` is the rate-limited gossip mechanism over the libp2p/pubsub pattern used by `KoreChain.Validators (transport)`. Gossip carries peer-score updates, liveness signals, and route-table change notifications across the corridor mesh. Each gossip message has a sovereign TTL after which it must not be re-propagated. The rate limit prevents any single peer from flooding the gossip channel; the anti-amplification rules prevent message loops.

**Associate obligations.** At the Associate tier, the candidate must be able to:

1. State the definition of `GossipProtocol` without reference to notes: rate-limited gossip over libp2p/pubsub pattern.
2. Identify the doctrinal pillar it satisfies: Gossip discipline — rate, TTL, anti-amplification.
3. Explain the three disciplines encoded in the pillar: rate limiting, TTL enforcement, anti-amplification.
4. Describe what happens when a message arrives with an expired TTL.
5. Locate a `GossipProtocol` record in the sovereign audit trail within three minutes of a panel request.

**Worked example.**

The operator submits a gossip-protocol attestation:

```bash
korecli mesh-transport attest \
  --corridor corridor:sandbox:mesh-transport-a \
  --concept gossipprotocol \
  --persona persona:kn:sandbox:mesh-transport:a:candidate-001 \
  --sign-with lick-family:sandbox:mesh-transport:a:001 \
  --out ./evidence/gossipprotocol-20260429.json
```

| Step | State code | State name | Description |
|---|---:|---|---|
| 1 | 0 | INITIAL | Envelope received; LICK signature validated |
| 2 | 1 | ACCEPTED | `KoreChain.Validators (transport)` accepts the attestation |
| 3 | — | SPENDABLE | Anchor SLO met; `anchor_tx_id` populated |

The evidence record must include the gossip-rate metrics snapshot, the current TTL policy reference, and the anti-amplification configuration hash. All three are required for a complete gossip-protocol evidence submission.

#### 4.2.6 `EvictionPolicy` — Deep Concept Coverage

**Definition.** `EvictionPolicy` is the deterministic eviction policy for misbehaving peers in `KoreChain.Validators (transport)`. A peer is eligible for eviction when its composite `PeerScoreRubric` score falls below the sovereign threshold, when a honesty-violation flag is raised, or when the peer fails liveness checks for a prescribed number of consecutive cycles. Eviction is deterministic: the same inputs always produce the same eviction decision. Evicted peers are removed from `KoreMesh`'s `PeerGraph` and their `SessionResumptionCache` tokens are invalidated.

**Associate obligations.** At the Associate tier, the candidate must be able to:

1. State the definition of `EvictionPolicy` without reference to notes: deterministic eviction of misbehaving peers.
2. Identify the doctrinal pillar it satisfies: Transport observability and sovereign routing metrics.
3. Explain the three triggers for eviction eligibility.
4. Describe the evidence trail that an eviction event must produce.
5. Locate an `EvictionPolicy` record in the sovereign audit trail within three minutes of a panel request.

**Worked example.**

The operator reviews an eviction-policy decision:

```bash
korecli mesh-transport status \
  --corridor corridor:sandbox:mesh-transport-a \
  --concept evictionpolicy \
  --persona persona:kn:sandbox:mesh-transport:a:candidate-001 \
  --sign-with lick-family:sandbox:mesh-transport:a:001 \
  --out ./evidence/evictionpolicy-20260429.json
```

The evidence record contains the eviction decision, the peer handle, the composite score at time of eviction, the specific trigger (score-threshold breach, honesty-violation, or liveness-failure), and the timestamp. The record must be anchored on KoreChain within ninety seconds.

#### 4.2.7 `IngressThrottle` — Deep Concept Coverage

**Definition.** `IngressThrottle` is the KorePulse-signal-driven throttle applied to sovereign ingress in `KoreChain.Validators (transport)`. KorePulse is the corridor-wide monitoring infrastructure that emits signals when ingress volume approaches or exceeds sovereign thresholds. When a KorePulse signal arrives at `IngressThrottle`, the throttle is adjusted immediately; the adjustment is LICK-signed, recorded, and anchored.

**Associate obligations.** At the Associate tier, the candidate must be able to:

1. State the definition of `IngressThrottle` without reference to notes: KorePulse-signal-driven throttle on sovereign ingress.
2. Identify the doctrinal pillar it satisfies: Gossip discipline — rate, TTL, anti-amplification.
3. Explain what a KorePulse signal is and how it triggers a throttle adjustment.
4. Describe the evidence record produced by a throttle-adjustment event.
5. Locate an `IngressThrottle` record in the sovereign audit trail within three minutes of a panel request.

**Worked example.**

The operator queries the current throttle state and produces an evidence artefact:

```bash
korecli mesh-transport anchor \
  --corridor corridor:sandbox:mesh-transport-a \
  --concept ingressthrottle \
  --persona persona:kn:sandbox:mesh-transport:a:candidate-001 \
  --sign-with lick-family:sandbox:mesh-transport:a:001 \
  --out ./evidence/ingressthrottle-20260429.json
```

The evidence record includes the current throttle level, the `pulse_signal_ref` of the triggering KorePulse signal, and the adjustment timestamp. If no KorePulse signal is active, the throttle is at its baseline level and the `pulse_signal_ref` field is null.

#### 4.2.8 `NATTraversalKit` — Deep Concept Coverage

**Definition.** `NATTraversalKit` is the STUN/TURN-style kit for sovereign edge ingress maintained by `KoreChain.Validators (transport)`. It enables peers behind NAT boundaries — corporate firewalls, carrier-grade NAT, or cloud-provider NAT gateways — to participate as full corridor peers without compromising the sovereign posture. The kit uses authenticated STUN binding requests and TURN relay allocations, both signed under LICK.

**Associate obligations.** At the Associate tier, the candidate must be able to:

1. State the definition of `NATTraversalKit` without reference to notes: STUN/TURN-style kit for sovereign edge ingress.
2. Identify the doctrinal pillar it satisfies: Transport observability and sovereign routing metrics.
3. Explain the difference between STUN (binding discovery) and TURN (relay allocation) in this context.
4. Describe the regulatory anchor that governs NAT-traversal configuration.
5. Locate a `NATTraversalKit` record in the sovereign audit trail within three minutes of a panel request.

**Worked example.**

The operator reviews the NAT-traversal configuration for a candidate peer:

```bash
korecli mesh-transport review \
  --corridor corridor:sandbox:mesh-transport-a \
  --concept nattraversalkit \
  --persona persona:kn:sandbox:mesh-transport:a:candidate-001 \
  --sign-with lick-family:sandbox:mesh-transport:a:001 \
  --out ./evidence/nattraversalkit-20260429.json
```

The evidence record includes the current STUN binding for the peer, the TURN relay allocation if active, and the certificate used for relay authentication. The regulatory anchor for this operation is ISO/IEC 27033 (Network security).

#### 4.2.9 `MeshForensicsKit` — Deep Concept Coverage

**Definition.** `MeshForensicsKit` is the forensic toolkit for reconstructing mesh state from traces. It is maintained by `KoreChain.Validators (transport)` and provides the investigative surfaces used during incident response, Board inspections, and regulator audits. The kit operates on immutable trace archives anchored on KoreChain; it does not modify the traces it reads.

**Associate obligations.** At the Associate tier, the candidate must be able to:

1. State the definition of `MeshForensicsKit` without reference to notes: forensic toolkit reconstructing mesh state from traces.
2. Identify the doctrinal pillar it satisfies: Gossip discipline — rate, TTL, anti-amplification.
3. Explain the difference between live mesh state (from `KoreMesh`) and reconstructed mesh state (from `MeshForensicsKit`).
4. Describe when `MeshForensicsKit` must be invoked rather than querying live state directly.
5. Locate a `MeshForensicsKit` record in the sovereign audit trail within three minutes of a panel request.

**Worked example.**

The operator uses the forensics kit to reconstruct mesh state at a specific past timestamp:

```bash
korecli mesh-transport evidence \
  --corridor corridor:sandbox:mesh-transport-a \
  --concept meshforensicskit \
  --at 2026-04-28T14:00:00Z \
  --persona persona:kn:sandbox:mesh-transport:a:candidate-001 \
  --sign-with lick-family:sandbox:mesh-transport:a:001 \
  --out ./evidence/meshforensicskit-20260429.json
```

The evidence record includes the reconstructed peer graph at the specified timestamp, the reconstruction confidence score (based on trace completeness), and the KoreChain anchor references for all traces used in the reconstruction.


### 4.3 KoreBridge (mesh transport)

#### 4.3.1 Purpose and Charter

`KoreBridge (mesh transport)` is the sovereign transport-security and network-overlay module of the Mesh & Transport track. Its charter is to govern the mutual-TLS handshake with sovereign trust anchors, to emit comprehensive mesh telemetry, to provide rate-limiting ingress protection with cryptographic hashing, to manage the QUIC-based multiplexer for validator duties, and to maintain the software-defined networking overlay that maps corridor segments to physical network paths.

`KoreBridge (mesh transport)` is the module responsible for the security boundary of the corridor. Every inbound connection to the corridor must pass through `KoreBridge`, presenting a valid peer certificate signed by a sovereign trust anchor. Any connection that fails the mTLS handshake is rejected at the `DDoSShield` layer with a cryptographically-hashed rejection record.

Every production action on `KoreBridge (mesh transport)` is LICK-signed, timestamped, and anchored on KoreChain within the sovereign evidence SLO. The APO state cycle follows the canonical sequence: VISIBLE → DEPENDABLE → AVAILABLE → SPENDABLE.

#### 4.3.2 Subsystems and Named Components

| Subsystem | Concept | Role in KoreBridge (mesh transport) |
|---|---|---|
| MTLSHandshake service surface | `MTLSHandshake` | Governs the mutual-TLS handshake with sovereign trust anchors for all inbound corridor connections |
| MeshTelemetry service surface | `MeshTelemetry` | Emits telemetry on fanout, latency, and delivery guarantees to the corridor observability pipeline |
| DDoSShield service surface | `DDoSShield` | Provides rate-limiting ingress protection with cryptographic hashing of rejection records |
| QuicMultiplexer service surface | `QuicMultiplexer` | Manages the QUIC-based multiplexer for validator duties, enabling concurrent streams over a single connection |
| CorridorSdn service surface | `CorridorSdn` | Maintains the software-defined networking overlay mapping corridor segments to physical network paths |

#### 4.3.3 Canonical Data Model

| Field | Type | Meaning | Retention |
|---|---|---|---|
| `korebridge_mt_id` | UUIDv4 PK | Primary identifier for this `KoreBridge` record | 7 years |
| `corridor_ref` | varchar(64) | Corridor or routing reference under which the operation was performed | 7 years |
| `persona_ref` | varchar(128) | Responsible persona handle of the operator who initiated the operation | 7 years |
| `concept_tag` | varchar(64) | Named concept this record is associated with (e.g. `mtlshandshake`, `ddosshield`) | 7 years |
| `state_code` | smallint | Canonical APO state ordinal: 0=REJECTED, 1=ACCEPTED, 3=CANCELLED, 5=STUCK | 7 years |
| `evidence_ref` | varchar(256) | Signed artefact pointer or witness record reference | 7 years |
| `anchor_tx_id` | varchar(128) | KoreChain anchor transaction reference; null until anchor SLO is met | 7 years |
| `anchor_pending` | boolean | True if the anchor SLO has not yet been satisfied | 7 years |
| `lick_sig` | varchar(512) | HMAC-SHA256 signature over the record body | 7 years |
| `rsa_sig` | varchar(1024) | RSA-4096 non-repudiation signature | 7 years |
| `recorded_at` | timestamptz | Timestamp of capture or state change | 7 years |
| `peer_cert_hash` | varchar(128) | SHA-256 hash of the peer certificate used in the handshake | 7 years |
| `rejection_hash` | varchar(128) | Cryptographic hash of a rejected connection; null for accepted connections | 7 years |

#### 4.3.4 Sovereign API Surfaces

All endpoints require a valid LICK-signed `Authorization` header and an `X-Kore-Corridor` header matching the caller's entitlement scope.

- `GET /v1/mesh-transport/korebridge_mesh_transport/status` — Returns the operational status of `KoreBridge (mesh transport)`, including active connections, handshake rate, and DDoS-shield state.
- `GET /v1/mesh-transport/korebridge_mesh_transport/evidence/{id}` — Returns a specific evidence record by its `korebridge_mt_id`.
- `GET /v1/mesh-transport/korebridge_mesh_transport/handshakes` — Returns recent handshake records, paginated, with acceptance and rejection breakdowns.
- `GET /v1/mesh-transport/korebridge_mesh_transport/telemetry` — Returns current mesh telemetry metrics, including fanout, latency percentiles, and delivery-guarantee status.
- `GET /v1/mesh-transport/korebridge_mesh_transport/sdn/routes` — Returns the current SDN overlay route map for the corridor.
- `POST /v1/mesh-transport/korebridge_mesh_transport/review` — Submits a review operation against a named concept. Body must be LICK-signed.
- `POST /v1/mesh-transport/korebridge_mesh_transport/attest` — Submits a bridge attestation request. Body must be LICK-signed.
- `POST /v1/mesh-transport/korebridge_mesh_transport/anchor` — Explicit anchor submission for records approaching SLO breach.

#### 4.3.5 `MTLSHandshake` — Deep Concept Coverage

**Definition.** `MTLSHandshake` is the mutual-TLS handshake with sovereign trust anchors used by `KoreBridge (mesh transport)`. Both the client and the server present certificates signed by a sovereign trust anchor; the handshake is complete only when both certificates are validated, the TLS session is established, and the handshake record is LICK-signed and queued for KoreChain anchoring.

**Associate obligations.** At the Associate tier, the candidate must be able to:

1. State the definition of `MTLSHandshake` without reference to notes: mutual-TLS handshake with sovereign trust anchors.
2. Identify the doctrinal pillar it satisfies: Peer scoring and eviction doctrine.
3. Explain what makes the handshake "mutual" and why that matters for the sovereign posture.
4. Describe the regulatory anchor that governs this operation: RFC 5246 / RFC 8446 (TLS 1.2 / 1.3).
5. Locate a `MTLSHandshake` record in the sovereign audit trail within three minutes of a panel request.

**Worked example.**

The operator submits an mTLS handshake attestation:

```bash
korecli mesh-transport anchor \
  --corridor corridor:sandbox:mesh-transport-a \
  --concept mtlshandshake \
  --persona persona:kn:sandbox:mesh-transport:a:candidate-001 \
  --sign-with lick-family:sandbox:mesh-transport:a:001 \
  --out ./evidence/mtlshandshake-20260429.json
```

| Step | State code | State name | Description |
|---|---:|---|---|
| 1 | 0 | INITIAL | Handshake request received; envelope signature validated |
| 2 | 1 | ACCEPTED | `KoreBridge` completes the handshake; both certificates validated |
| 3 | — | SPENDABLE | Anchor SLO met; `anchor_tx_id` and `peer_cert_hash` populated |

The evidence record includes the `peer_cert_hash`, the TLS version used, the cipher suite, and the session-resumption token reference. The `peer_cert_hash` provides the cryptographic link between the handshake record and the peer's certificate for audit purposes.

#### 4.3.6 `MeshTelemetry` — Deep Concept Coverage

**Definition.** `MeshTelemetry` is the telemetry pipeline for fanout, latency, and delivery guarantees in `KoreBridge (mesh transport)`. Every message entering the corridor produces a telemetry span; the span records the message's fanout (how many peers received it), the latency to first delivery, and the delivery-guarantee outcome (at-least-once, exactly-once, or failed). Telemetry spans are aggregated into rolling windows and available via the observability dashboard.

**Associate obligations.** At the Associate tier, the candidate must be able to:

1. State the definition of `MeshTelemetry` without reference to notes: telemetry on fanout, latency, and delivery guarantees.
2. Identify the doctrinal pillar it satisfies: DDoS posture and throttled ingress via KorePulse signals.
3. Explain the three telemetry dimensions: fanout, latency, and delivery guarantee.
4. Describe what a delivery-guarantee failure means for the sovereign evidence posture.
5. Locate a `MeshTelemetry` record in the sovereign audit trail within three minutes of a panel request.

**Worked example.**

The operator reviews telemetry for a recent corridor operation:

```bash
korecli mesh-transport review \
  --corridor corridor:sandbox:mesh-transport-a \
  --concept meshtelemetry \
  --persona persona:kn:sandbox:mesh-transport:a:candidate-001 \
  --sign-with lick-family:sandbox:mesh-transport:a:001 \
  --out ./evidence/meshtelemetry-20260429.json
```

The evidence record contains the telemetry snapshot for the most recent delivery window, including `fanout_count`, `p50_latency_ms`, `p99_latency_ms`, `delivery_guarantee`, and `span_count`. A delivery-guarantee value of `failed` is a sovereign evidence gap that must be escalated.

#### 4.3.7 `DDoSShield` — Deep Concept Coverage

**Definition.** `DDoSShield` is the rate-limiting ingress protection with cryptographic hashing in `KoreBridge (mesh transport)`. Every inbound connection attempt is evaluated against the sovereign rate limits. Connections that exceed the rate limit are rejected; the rejection record includes a cryptographic hash of the connection attempt, making it possible to identify the source without retaining the full connection payload. This hash serves as the evidence artefact for the rejection.

**Associate obligations.** At the Associate tier, the candidate must be able to:

1. State the definition of `DDoSShield` without reference to notes: rate-limiting ingress protection with cryptographic hashing.
2. Identify the doctrinal pillar it satisfies: Peer scoring and eviction doctrine.
3. Explain the role of the cryptographic hash in the rejection record.
4. Describe the escalation procedure when the DDoS shield enters a high-rejection-rate state.
5. Locate a `DDoSShield` record in the sovereign audit trail within three minutes of a panel request.

**Worked example.**

The operator reviews the DDoS-shield status and produces an evidence artefact:

```bash
korecli mesh-transport evidence \
  --corridor corridor:sandbox:mesh-transport-a \
  --concept ddosshield \
  --persona persona:kn:sandbox:mesh-transport:a:candidate-001 \
  --sign-with lick-family:sandbox:mesh-transport:a:001 \
  --out ./evidence/ddosshield-20260429.json
```

The evidence record contains the current rate-limit configuration, the rejection-rate metric for the current window, and the hash of the most recent rejected connection. A rejection-rate exceeding the sovereign threshold triggers a KorePulse signal to `IngressThrottle`.

#### 4.3.8 `QuicMultiplexer` — Deep Concept Coverage

**Definition.** `QuicMultiplexer` is the QUIC-based multiplexer for validator duties in `KoreBridge (mesh transport)`. It enables multiple concurrent logical streams over a single QUIC connection, reducing the overhead of establishing separate connections for each validator duty. Each stream is cryptographically isolated; a failure on one stream does not affect others. The multiplexer is governed by RFC 9000 (QUIC) — transport-layer multiplexing.

**Associate obligations.** At the Associate tier, the candidate must be able to:

1. State the definition of `QuicMultiplexer` without reference to notes: QUIC-based multiplexer for validator duties.
2. Identify the doctrinal pillar it satisfies: DDoS posture and throttled ingress via KorePulse signals.
3. Explain the benefit of QUIC multiplexing over multiple independent connections.
4. Describe the regulatory anchor that governs this operation: RFC 9000 (QUIC) — transport-layer multiplexing.
5. Locate a `QuicMultiplexer` record in the sovereign audit trail within three minutes of a panel request.

**Worked example.**

The operator reviews the QUIC multiplexer state:

```bash
korecli mesh-transport review \
  --corridor corridor:sandbox:mesh-transport-a \
  --concept quicmultiplexer \
  --persona persona:kn:sandbox:mesh-transport:a:candidate-001 \
  --sign-with lick-family:sandbox:mesh-transport:a:001 \
  --out ./evidence/quicmultiplexer-20260429.json
```

The evidence record includes the active stream count, the connection-establishment timestamp, the QUIC version used, and the key-exchange parameter reference. The regulatory anchor for this record is RFC 9000 (QUIC) — transport-layer multiplexing.

#### 4.3.9 `CorridorSdn` — Deep Concept Coverage

**Definition.** `CorridorSdn` is the software-defined networking overlay that maps corridor segments to physical network paths in `KoreBridge (mesh transport)`. The overlay decouples the logical corridor topology from the physical network infrastructure, enabling sovereign re-routing without reconfiguring physical devices. SDN policies are expressed as route-preference rules; each rule is LICK-signed and anchored.

**Associate obligations.** At the Associate tier, the candidate must be able to:

1. State the definition of `CorridorSdn` without reference to notes: software-defined networking overlay mapping corridors.
2. Identify the doctrinal pillar it satisfies: Peer scoring and eviction doctrine.
3. Explain what a sovereign re-routing event is and when it is triggered.
4. Describe the evidence trail that an SDN policy change must produce.
5. Locate a `CorridorSdn` record in the sovereign audit trail within three minutes of a panel request.

**Worked example.**

The operator reviews the SDN overlay state:

```bash
korecli mesh-transport attest \
  --corridor corridor:sandbox:mesh-transport-a \
  --concept corridorsdn \
  --persona persona:kn:sandbox:mesh-transport:a:candidate-001 \
  --sign-with lick-family:sandbox:mesh-transport:a:001 \
  --out ./evidence/corridorsdn-20260429.json
```

The evidence record includes the current SDN policy set, the route-preference rules active for the corridor, and the timestamp of the most recent policy change. A sovereign re-routing event produces a policy-change record that must be anchored on KoreChain within ninety seconds.


## 5. APO State Reference

The Attestable Posture Ordinance (APO) defines four canonical states for sovereign records on the Kore Nation's corridors. All modules in the Mesh & Transport track use these states. Candidates must know the states, their meanings, and the evidence consequence of each.

| APO State | Code | Meaning | Evidence status |
|---|---|---|---|
| VISIBLE | — | The record has been written to the local store and is visible via the module's API | Not sovereign evidence; unanchored |
| DEPENDABLE | — | The record has passed LICK verification and schema validation | Not sovereign evidence; unanchored |
| AVAILABLE | — | The record is available in the corridor audit trail and reachable via the evidence API | Not sovereign evidence; `anchor_pending=true` |
| SPENDABLE | — | The record has a valid `anchor_tx_id`; it is anchored on KoreChain | Sovereign evidence; presentable to Board or regulator |

A record that has not reached SPENDABLE is not sovereign evidence. The candidate must always verify APO state before presenting a record to the Board of Examiners or in response to a regulatory request. The KoreChain anchor cadence is a maximum of fifteen minutes; the write-operation SLO is ninety seconds; the compaction SLO is three hundred seconds.

The transition from AVAILABLE to SPENDABLE is the critical evidence gate. Until this gate is crossed, `anchor_pending=true` and the record cannot be cited as sovereign evidence. If the anchor SLO is missed, the operator must explicitly re-queue the record and document the compaction-lag event.


## 6. Compliance and Regulatory Framework

### 6.1 RFC 5246 / RFC 8446 (TLS 1.2 / 1.3) — Associate-Level Obligations

At the Associate tier, candidates must understand that RFC 5246 (TLS 1.2) and RFC 8446 (TLS 1.3) collectively govern all mTLS handshake and session-resumption operations on the Mesh & Transport corridor.

| Obligation | Module | Concept | Evidence required |
|---|---|---|---|
| All sessions use sovereign trust anchors | KoreBridge (mesh transport) | `MTLSHandshake` | Handshake record with `peer_cert_hash` anchored on KoreChain |
| Certificate chains fully validated at handshake | KoreBridge (mesh transport) | `MTLSHandshake` | Validation result in handshake record |
| Session-resumption tokens cryptographically bound to original handshake | KoreMesh | `SessionResumptionCache` | Cache entry with original-handshake reference |
| All TLS-layer events retained for seven years | Both modules | All TLS concepts | Anchored records with `recorded_at` timestamps |

### 6.2 NIST SP 800-77 Rev 1 (IPsec VPNs) — Associate-Level Obligations

NIST SP 800-77 Rev 1 governs VPN and encrypted-tunnel configurations used in the sovereign edge-ingress path.

| Obligation | Module | Concept | Evidence required |
|---|---|---|---|
| All ingress tunnels use approved cipher suites | KoreChain.Validators (transport) | `NATTraversalKit` | Configuration record with cipher-suite reference |
| Tunnel-establishment records retained for seven years | KoreChain.Validators (transport) | `NATTraversalKit` | Anchored establishment records |
| Gossip traffic encrypted in transit | KoreChain.Validators (transport) | `GossipProtocol` | Transport-encryption configuration reference in gossip records |

### 6.3 RFC 9000 (QUIC) — Associate-Level Obligations

RFC 9000 governs QUIC-based multiplexing operations in `QuicMultiplexer`.

| Obligation | Module | Concept | Evidence required |
|---|---|---|---|
| QUIC connections use sovereign-approved key-exchange parameters | KoreBridge (mesh transport) | `QuicMultiplexer` | Multiplexer record with key-exchange parameter reference |
| Connection-establishment records anchored on KoreChain | KoreBridge (mesh transport) | `QuicMultiplexer` | Anchored establishment records |
| QUIC stream-level isolation verified | KoreBridge (mesh transport) | `QuicMultiplexer` | Stream-isolation audit log reference |

### 6.4 ENISA Guidelines on Secure Communications — Associate-Level Obligations

ENISA guidelines govern communications-security posture across the corridor.

| Obligation | Module | Concept | Evidence required |
|---|---|---|---|
| Gossip-rate controls documented and enforced | KoreChain.Validators (transport) | `GossipProtocol`, `IngressThrottle` | Rate-limit configuration record with KorePulse reference |
| Telemetry completeness verified at prescribed cadence | KoreBridge (mesh transport) | `MeshTelemetry` | Telemetry completeness record |
| DDoS-shield configuration reviewed quarterly | KoreBridge (mesh transport) | `DDoSShield` | Quarterly review record anchored on KoreChain |

### 6.5 ISO/IEC 27033 (Network Security) — Associate-Level Obligations

ISO/IEC 27033 governs network-security policy for the corridor as a whole.

| Obligation | Module | Concept | Evidence required |
|---|---|---|---|
| Peer-graph integrity verified at prescribed cadence | KoreMesh | `PeerGraph`, `TransportAttestation` | Attestation records at fifteen-minute cadence |
| Routing-table governance documented | KoreMesh | `RouteTable` | Route-table version history anchored on KoreChain |
| NAT-traversal configuration reviewed at re-attestation | KoreChain.Validators (transport) | `NATTraversalKit` | Re-attestation record |
| Full audit trail available for regulator inspection within seventy-two hours | All modules | All concepts | Evidence retrieval SLA documented in runbook |


## 7. Associate Role Obligations

The following table defines the specific obligations of a holder of the `KN-A-DLT-MT` credential. These obligations are binding from the date of credential issue and remain binding until the credential lapses or is revoked.

| Obligation | Scope | Frequency | Evidence standard |
|---|---|---|---|
| Maintain Bond of Honour | All corridor operations | Continuous | No unresolved Bond breach on record |
| Use LICK signing on all sovereign submissions | All modules, all concepts | Per operation | `lick_sig` present and valid in all evidence records |
| Verify APO state before citing evidence | All modules, all concepts | Per evidence citation | SPENDABLE state confirmed before presentation |
| Escalate anchor gaps within the SLO | All modules, all concepts | Per SLO breach | `CASE_OPEN` raised within ninety seconds of SLO breach |
| Retain evidence for seven years | All modules, all concepts | Ongoing | Evidence store confirmed at re-attestation |
| Name the doctrinal pillar for every sovereign act | All modules, all concepts | Per viva or inspection request | Correct pillar cited within three minutes |
| Escalate Sentinel cases without delay | All modules | Per `CASE_OPEN` or `CASE_ELEVATED` | Escalation timestamp within thirty seconds of case opening |
| Complete annual abbreviated re-attestation | All modules, all concepts | Annual | Re-attestation record signed and countersigned |
| Complete full renewal at month twenty-four | All modules, all concepts | Every 24 months | Full renewal record issued by Board of Examiners |
| Not perform ratification, audit, or architecture acts without higher-tier authority | All modules | Continuous | No out-of-scope actions in the audit trail |


## 8. Complete Failure-Mode Matrix

The following matrix summarises every failure mode the Mesh & Transport track guards against, the defending discipline, the responsible module, the Sentinel escalation level, and the regulatory anchor.

| Failure mode | Defending discipline | Module | Concept | Escalation level | Regulatory anchor |
|---|---|---|---|---|---|
| Peer-graph corruption | Continuous attestation | KoreMesh | `PeerGraph`, `TransportAttestation` | CASE_ELEVATED | ISO/IEC 27033 |
| Gossip amplification | Rate limiting and TTL enforcement | KoreChain.Validators (transport) | `GossipProtocol`, `IngressThrottle` | CASE_ELEVATED | NIST SP 800-77 Rev 1 |
| mTLS handshake failure | Sovereign trust-anchor validation | KoreBridge (mesh transport) | `MTLSHandshake` | CASE_OPEN | RFC 5246 / RFC 8446 |
| Incorrect peer-score computation | Rubric re-verification | KoreMesh | `PeerScoreRubric` | CASE_OPEN | ISO/IEC 27033 |
| Incorrect eviction decision | Eviction-decision audit | KoreChain.Validators (transport) | `EvictionPolicy` | CASE_ELEVATED | ISO/IEC 27033 |
| Telemetry gap | Telemetry completeness check | KoreBridge (mesh transport) | `MeshTelemetry` | CASE_OPEN | ENISA guidelines |
| Route-table inconsistency | Route-table version governance | KoreMesh | `RouteTable` | CASE_OPEN | ISO/IEC 27033 |
| KorePulse throttle failure | Throttle-state monitoring | KoreChain.Validators (transport) | `IngressThrottle` | CASE_ELEVATED | ENISA guidelines |
| DDoS ingress saturation | Rate-limit enforcement and shield escalation | KoreBridge (mesh transport) | `DDoSShield` | CASE_ELEVATED | ENISA guidelines |
| Transport-attestation miss | Cadence monitoring | KoreMesh | `TransportAttestation` | CASE_OPEN | ISO/IEC 27033 |
| NAT-traversal configuration gap | Configuration review | KoreChain.Validators (transport) | `NATTraversalKit` | CASE_OPEN | NIST SP 800-77 Rev 1 |
| QUIC stream isolation failure | Stream-isolation audit | KoreBridge (mesh transport) | `QuicMultiplexer` | CASE_OPEN | RFC 9000 |
| Session-resumption token invalidation failure | Token eviction on peer eviction | KoreMesh | `SessionResumptionCache` | CASE_ELEVATED | RFC 5246 / RFC 8446 |
| Mesh-state trace gap | Trace-completeness verification | KoreChain.Validators (transport) | `MeshForensicsKit` | CASE_OPEN | ENISA guidelines |
| SDN overlay route-policy breach | Policy-change audit | KoreBridge (mesh transport) | `CorridorSdn` | CASE_OPEN | ISO/IEC 27033 |
| Anchor gap (write SLO) | Anchor-queue monitoring | All modules | All concepts | CASE_OPEN | All anchors |
| Anchor gap (compaction SLO) | Compaction-lag alerting | All modules | All concepts | CASE_ELEVATED | All anchors |
| LICK signature absent | Pre-submission signing verification | All modules | All concepts | CASE_OPEN | All anchors |
| Bond of Honour breach | Immediate escalation | All modules | All concepts | HONOUR_BREACH | All anchors |
| APO state misreported | State-verification before citation | All modules | All concepts | CASE_ELEVATED | All anchors |

*End of student handbook.*
