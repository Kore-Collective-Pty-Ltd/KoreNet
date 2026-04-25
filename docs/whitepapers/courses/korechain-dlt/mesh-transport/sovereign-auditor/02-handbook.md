# KoreChain-DLT — Mesh & Transport — Sovereign Auditor (KN-SA-DLT-MT) — Student Handbook

## 1. Abstract

This student handbook is the sovereign institutional textbook for the KoreChain-DLT Mesh & Transport Sovereign Auditor credential (`KN-SA-DLT-MT`). It is authored from the production codebase and sovereign operating doctrine of the Kore Nation. The handbook carries candidates from prerequisite literacy to doctrinal and practical competence at the Sovereign Auditor tier.

The handbook covers the anchor modules — KoreMesh, KoreChain.Validators (transport), KoreBridge (mesh transport) — and the sovereign doctrine that binds them. Every concept is anchored to a named subsystem; every claim is referenced to production code or a sovereign standard. The handbook is the examiner's marking reference and the candidate's study text throughout the programme.

The handbook is part of the six-artefact credential pack: `01-syllabus.md`, `02-handbook.md` (this document), `03-lab-runbook.md`, `04-mock-exam.md`, `05-case-scenarios.md`, and `06-instructor-guide.md`. All six artefacts together form the credential pack.

The handbook adopts sovereign institutional prose: third-person, formal present tense, British English. Commands appear in fenced code blocks; state machines and role matrices appear as tables; doctrinal statements appear as numbered lists.

## 2. Sovereign Pillars

1. Libp2p / gRPC hybrid transport with mTLS.
2. Gossip discipline — rate, TTL, anti-amplification.
3. Peer scoring and eviction doctrine.
4. NAT traversal and sovereign edge ingress.
5. Transport observability and sovereign routing metrics.
6. DDoS posture and throttled ingress via KorePulse signals.
7. Evidence must survive Board, regulator, and sovereign-auditor scrutiny.

## 3. Doctrinal Context

### 3.1 Why the handbook is authored

The Kore Nation operates the Mesh & Transport corridor as a sovereign instrument — not a commercial offering, not an experiment, but a fiduciary instrument of sovereign settlement. The sovereign posture requires that operators understand, doctrinally, what they do when they act on this corridor: not merely which commands they execute, but what sovereign obligations those commands discharge.

The handbook exists to inculcate that doctrinal understanding. The Board of Examiners marks candidates against it; faculty calibrate rubric against it; regulators observe its fidelity to the production codebase. No deviation from the handbook's doctrine is acceptable in examination or in production.

### 3.2 The Mesh & Transport track

The Mesh & Transport track: *KoreMesh peer-to-peer gossip, transport security, and sovereign routing.*

Its anchor modules are KoreMesh, KoreChain.Validators (transport), KoreBridge (mesh transport). Its governing concepts include `PeerGraph`, `GossipProtocol`, `MTLSHandshake`, `PeerScoreRubric`, `EvictionPolicy`, `MeshTelemetry` and related production surfaces. Its regulatory anchors are: RFC 5246 / RFC 8446 (TLS 1.2 / 1.3); NIST SP 800-77 Rev 1 (IPsec VPNs); RFC 9000 (QUIC) — transport-layer multiplexing; ENISA guidelines on secure communications; ISO/IEC 27033 (Network security).

The track is one of the five KoreChain-DLT tracks in the KoreChain-DLT programme. Each track has its own credential ladder (`associate`, `practitioner`, `engineer`, `architect`, `sovereign-auditor`); the Sovereign Auditor tier is one step in that ladder.

### 3.3 Failure modes guarded against

The handbook is structured in part defensively — organised around the failure modes the Kore Nation guards against in this track:

- **PeerGraph mishandling.** Live graph of peers with scores and liveness signals. Incorrect handling produces evidence gaps that survive as Board findings.
- **GossipProtocol mishandling.** Rate-limited gossip over libp2p/pubsub pattern. Incorrect handling produces evidence gaps that survive as Board findings.
- **MTLSHandshake mishandling.** Mutual-TLS handshake with sovereign trust anchors. Incorrect handling produces evidence gaps that survive as Board findings.
- **PeerScoreRubric mishandling.** Normalised rubric composing latency, drop, and honesty. Incorrect handling produces evidence gaps that survive as Board findings.
- **EvictionPolicy mishandling.** Deterministic eviction of misbehaving peers. Incorrect handling produces evidence gaps that survive as Board findings.
- **MeshTelemetry mishandling.** Telemetry on fanout, latency, and delivery guarantees. Incorrect handling produces evidence gaps that survive as Board findings.

Each failure mode has a defending discipline; each discipline has a named subsystem; each subsystem is covered in the module deep-dives below.

### 3.4 Regulatory posture

The track is anchored to the following sovereign standards:

1. RFC 5246 / RFC 8446 (TLS 1.2 / 1.3)
2. NIST SP 800-77 Rev 1 (IPsec VPNs)
3. RFC 9000 (QUIC) — transport-layer multiplexing
4. ENISA guidelines on secure communications
5. ISO/IEC 27033 (Network security)

The Sovereign Auditor tier requires familiarity with all anchors; higher tiers require the ability to defend compliance posture in writing or viva. No operation on this corridor is exempt from the regulatory framework.

## 4. Module Deep-Dives

### 4.1 KoreMesh

#### 4.1.1 Purpose and charter

`KoreMesh` is the sovereign control surface within the Mesh & Transport track responsible for live graph of peers with scores and liveness signals.  Its charter is to make `PeerGraph` and related corridor evidence attributable, reviewable, and governable within the posture:

> "Libp2p / gRPC hybrid transport with mTLS."

Every production action on `KoreMesh` is LICK-signed, timestamped, and anchored on KoreChain within the sovereign evidence SLO (90 seconds for write operations; 300 seconds for batch compactions). No operation completes without an anchor reference except under a documented sovereign compaction-lag waiver.

#### 4.1.2 Subsystems and named components

- **GossipProtocol service surface.** Rate-limited gossip over libp2p/pubsub pattern.
- **MTLSHandshake service surface.** Mutual-TLS handshake with sovereign trust anchors.
- **PeerScoreRubric service surface.** Normalised rubric composing latency, drop, and honesty.
- **EvictionPolicy service surface.** Deterministic eviction of misbehaving peers.
- **MeshTelemetry service surface.** Telemetry on fanout, latency, and delivery guarantees.
- **RouteTable service surface.** Dynamic route table selecting sovereign corridor paths.

#### 4.1.3 Canonical data model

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

#### 4.1.4 Sovereign API surfaces

- `GET /v1/mesh-transport/koremesh/status`
- `GET /v1/mesh-transport/koremesh/evidence/{id}`
- `POST /v1/mesh-transport/koremesh/review`
- `POST /v1/mesh-transport/koremesh/attest`
- `POST /v1/mesh-transport/koremesh/anchor`

All endpoints require a valid LICK-signed `Authorization` header and an `X-Kore-Corridor` header matching the caller's entitlement scope. Requests lacking either header are refused with HTTP 401 and a Sentinel `CASE_OPEN`.

#### 4.1.5 `GossipProtocol` in context

`GossipProtocol` represents: *Rate-limited gossip over libp2p/pubsub pattern.*

Within `KoreMesh`, `GossipProtocol` makes the track's evidence and control surfaces reviewable during a Board or regulator inspection. At the Sovereign Auditor tier, candidates must be able to:

1. Locate a `GossipProtocol` record in the sovereign audit trail within three minutes of a panel request.
2. Explain which doctrinal pillar the record satisfies.
3. Defend the evidence provenance without reference to a colleague or external notes.

#### 4.1.6 `MTLSHandshake` as governance surface

`MTLSHandshake` represents: *Mutual-TLS handshake with sovereign trust anchors.*

At the Sovereign Auditor tier the candidate recognises `MTLSHandshake` when it appears in a viva scenario and can describe its relationship to the broader Mesh & Transport governance surface, including the naming of the relevant module, the state code, and the doctrinal pillar.


### 4.2 KoreChain.Validators (transport)

#### 4.2.1 Purpose and charter

`KoreChain.Validators (transport)` is the sovereign control surface within the Mesh & Transport track responsible for rate-limited gossip over libp2p/pubsub pattern.  Its charter is to make `GossipProtocol` and related corridor evidence attributable, reviewable, and governable within the posture:

> "Gossip discipline — rate, TTL, anti-amplification."

Every production action on `KoreChain.Validators (transport)` is LICK-signed, timestamped, and anchored on KoreChain within the sovereign evidence SLO (90 seconds for write operations; 300 seconds for batch compactions). No operation completes without an anchor reference except under a documented sovereign compaction-lag waiver.

#### 4.2.2 Subsystems and named components

- **MTLSHandshake service surface.** Mutual-TLS handshake with sovereign trust anchors.
- **PeerScoreRubric service surface.** Normalised rubric composing latency, drop, and honesty.
- **EvictionPolicy service surface.** Deterministic eviction of misbehaving peers.
- **MeshTelemetry service surface.** Telemetry on fanout, latency, and delivery guarantees.
- **RouteTable service surface.** Dynamic route table selecting sovereign corridor paths.
- **IngressThrottle service surface.** KorePulse-signal-driven throttle on sovereign ingress.

#### 4.2.3 Canonical data model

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

#### 4.2.4 Sovereign API surfaces

- `GET /v1/mesh-transport/korechain_validators_transport/status`
- `GET /v1/mesh-transport/korechain_validators_transport/evidence/{id}`
- `POST /v1/mesh-transport/korechain_validators_transport/review`
- `POST /v1/mesh-transport/korechain_validators_transport/attest`
- `POST /v1/mesh-transport/korechain_validators_transport/anchor`

All endpoints require a valid LICK-signed `Authorization` header and an `X-Kore-Corridor` header matching the caller's entitlement scope. Requests lacking either header are refused with HTTP 401 and a Sentinel `CASE_OPEN`.

#### 4.2.5 `MTLSHandshake` in context

`MTLSHandshake` represents: *Mutual-TLS handshake with sovereign trust anchors.*

Within `KoreChain.Validators (transport)`, `MTLSHandshake` makes the track's evidence and control surfaces reviewable during a Board or regulator inspection. At the Sovereign Auditor tier, candidates must be able to:

1. Locate a `MTLSHandshake` record in the sovereign audit trail within three minutes of a panel request.
2. Explain which doctrinal pillar the record satisfies.
3. Defend the evidence provenance without reference to a colleague or external notes.

#### 4.2.6 `PeerScoreRubric` as governance surface

`PeerScoreRubric` represents: *Normalised rubric composing latency, drop, and honesty.*

At the Sovereign Auditor tier the candidate recognises `PeerScoreRubric` when it appears in a viva scenario and can describe its relationship to the broader Mesh & Transport governance surface, including the naming of the relevant module, the state code, and the doctrinal pillar.


### 4.3 KoreBridge (mesh transport)

#### 4.3.1 Purpose and charter

`KoreBridge (mesh transport)` is the sovereign control surface within the Mesh & Transport track responsible for mutual-TLS handshake with sovereign trust anchors.  Its charter is to make `MTLSHandshake` and related corridor evidence attributable, reviewable, and governable within the posture:

> "Peer scoring and eviction doctrine."

Every production action on `KoreBridge (mesh transport)` is LICK-signed, timestamped, and anchored on KoreChain within the sovereign evidence SLO (90 seconds for write operations; 300 seconds for batch compactions). No operation completes without an anchor reference except under a documented sovereign compaction-lag waiver.

#### 4.3.2 Subsystems and named components

- **PeerScoreRubric service surface.** Normalised rubric composing latency, drop, and honesty.
- **EvictionPolicy service surface.** Deterministic eviction of misbehaving peers.
- **MeshTelemetry service surface.** Telemetry on fanout, latency, and delivery guarantees.
- **RouteTable service surface.** Dynamic route table selecting sovereign corridor paths.
- **IngressThrottle service surface.** KorePulse-signal-driven throttle on sovereign ingress.
- **DDoSShield service surface.** Rate-limiting ingress protection with cryptographic hashing.

#### 4.3.3 Canonical data model

| Field | Type | Meaning | Retention |
|---|---|---|---|
| `korebridge_mes_id` | UUIDv4 PK | Primary identifier | 7 years |
| `corridor_ref` | varchar(64) | Corridor or routing reference | 7 years |
| `persona_ref` | varchar(128) | Responsible persona handle | 7 years |
| `state_code` | smallint | Canonical state ordinal | 7 years |
| `evidence_ref` | varchar(256) | Signed artefact or witness record pointer | 7 years |
| `anchor_tx_id` | varchar(128) | KoreChain anchor transaction reference | 7 years |
| `anchor_pending` | boolean | True if anchor SLO not yet met | 7 years |
| `recorded_at` | timestamptz | Timestamp of capture or state change | 7 years |

#### 4.3.4 Sovereign API surfaces

- `GET /v1/mesh-transport/korebridge_mesh_transport/status`
- `GET /v1/mesh-transport/korebridge_mesh_transport/evidence/{id}`
- `POST /v1/mesh-transport/korebridge_mesh_transport/review`
- `POST /v1/mesh-transport/korebridge_mesh_transport/attest`
- `POST /v1/mesh-transport/korebridge_mesh_transport/anchor`

All endpoints require a valid LICK-signed `Authorization` header and an `X-Kore-Corridor` header matching the caller's entitlement scope. Requests lacking either header are refused with HTTP 401 and a Sentinel `CASE_OPEN`.

#### 4.3.5 `PeerScoreRubric` in context

`PeerScoreRubric` represents: *Normalised rubric composing latency, drop, and honesty.*

Within `KoreBridge (mesh transport)`, `PeerScoreRubric` makes the track's evidence and control surfaces reviewable during a Board or regulator inspection. At the Sovereign Auditor tier, candidates must be able to:

1. Locate a `PeerScoreRubric` record in the sovereign audit trail within three minutes of a panel request.
2. Explain which doctrinal pillar the record satisfies.
3. Defend the evidence provenance without reference to a colleague or external notes.

#### 4.3.6 `EvictionPolicy` as governance surface

`EvictionPolicy` represents: *Deterministic eviction of misbehaving peers.*

At the Sovereign Auditor tier the candidate recognises `EvictionPolicy` when it appears in a viva scenario and can describe its relationship to the broader Mesh & Transport governance surface, including the naming of the relevant module, the state code, and the doctrinal pillar.



## 5. Concept Dictionary

### 5.1 `PeerGraph`

**Definition.** Live graph of peers with scores and liveness signals.

**Doctrinal anchor.** `PeerGraph` satisfies the pillar *'Libp2p / gRPC hybrid transport with mTLS.'*.  At the Sovereign Auditor tier the candidate creates the sovereign meaning of this concept, locates it in `KoreMesh`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `PeerGraph` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `PeerGraph` with `GossipProtocol` because both appear in `KoreMesh`. They are distinct: `PeerGraph` is live graph of peers with scores and liveness signals while `GossipProtocol` is rate-limited gossip over libp2p/pubsub pattern..


### 5.2 `GossipProtocol`

**Definition.** Rate-limited gossip over libp2p/pubsub pattern.

**Doctrinal anchor.** `GossipProtocol` satisfies the pillar *'Gossip discipline — rate, TTL, anti-amplification.'*.  At the Sovereign Auditor tier the candidate creates the sovereign meaning of this concept, locates it in `KoreChain.Validators (transport)`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `GossipProtocol` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `GossipProtocol` with `MTLSHandshake` because both appear in `KoreChain.Validators (transport)`. They are distinct: `GossipProtocol` is rate-limited gossip over libp2p/pubsub pattern while `MTLSHandshake` is mutual-TLS handshake with sovereign trust anchors..


### 5.3 `MTLSHandshake`

**Definition.** Mutual-TLS handshake with sovereign trust anchors.

**Doctrinal anchor.** `MTLSHandshake` satisfies the pillar *'Peer scoring and eviction doctrine.'*.  At the Sovereign Auditor tier the candidate creates the sovereign meaning of this concept, locates it in `KoreBridge (mesh transport)`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `MTLSHandshake` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `MTLSHandshake` with `PeerScoreRubric` because both appear in `KoreBridge (mesh transport)`. They are distinct: `MTLSHandshake` is mutual-TLS handshake with sovereign trust anchors while `PeerScoreRubric` is normalised rubric composing latency, drop, and honesty..


### 5.4 `PeerScoreRubric`

**Definition.** Normalised rubric composing latency, drop, and honesty.

**Doctrinal anchor.** `PeerScoreRubric` satisfies the pillar *'NAT traversal and sovereign edge ingress.'*.  At the Sovereign Auditor tier the candidate creates the sovereign meaning of this concept, locates it in `KoreMesh`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `PeerScoreRubric` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `PeerScoreRubric` with `EvictionPolicy` because both appear in `KoreMesh`. They are distinct: `PeerScoreRubric` is normalised rubric composing latency, drop, and honesty while `EvictionPolicy` is deterministic eviction of misbehaving peers..


### 5.5 `EvictionPolicy`

**Definition.** Deterministic eviction of misbehaving peers.

**Doctrinal anchor.** `EvictionPolicy` satisfies the pillar *'Transport observability and sovereign routing metrics.'*.  At the Sovereign Auditor tier the candidate creates the sovereign meaning of this concept, locates it in `KoreChain.Validators (transport)`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `EvictionPolicy` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `EvictionPolicy` with `MeshTelemetry` because both appear in `KoreChain.Validators (transport)`. They are distinct: `EvictionPolicy` is deterministic eviction of misbehaving peers while `MeshTelemetry` is telemetry on fanout, latency, and delivery guarantees..


### 5.6 `MeshTelemetry`

**Definition.** Telemetry on fanout, latency, and delivery guarantees.

**Doctrinal anchor.** `MeshTelemetry` satisfies the pillar *'DDoS posture and throttled ingress via KorePulse signals.'*.  At the Sovereign Auditor tier the candidate creates the sovereign meaning of this concept, locates it in `KoreBridge (mesh transport)`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `MeshTelemetry` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `MeshTelemetry` with `RouteTable` because both appear in `KoreBridge (mesh transport)`. They are distinct: `MeshTelemetry` is telemetry on fanout, latency, and delivery guarantees while `RouteTable` is dynamic route table selecting sovereign corridor paths..


### 5.7 `RouteTable`

**Definition.** Dynamic route table selecting sovereign corridor paths.

**Doctrinal anchor.** `RouteTable` satisfies the pillar *'Evidence must survive Board, regulator, and sovereign-auditor scrutiny.'*.  At the Sovereign Auditor tier the candidate creates the sovereign meaning of this concept, locates it in `KoreMesh`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `RouteTable` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `RouteTable` with `IngressThrottle` because both appear in `KoreMesh`. They are distinct: `RouteTable` is dynamic route table selecting sovereign corridor paths while `IngressThrottle` is korePulse-signal-driven throttle on sovereign ingress..


### 5.8 `IngressThrottle`

**Definition.** KorePulse-signal-driven throttle on sovereign ingress.

**Doctrinal anchor.** `IngressThrottle` satisfies the pillar *'Libp2p / gRPC hybrid transport with mTLS.'*.  At the Sovereign Auditor tier the candidate creates the sovereign meaning of this concept, locates it in `KoreChain.Validators (transport)`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `IngressThrottle` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `IngressThrottle` with `DDoSShield` because both appear in `KoreChain.Validators (transport)`. They are distinct: `IngressThrottle` is korePulse-signal-driven throttle on sovereign ingress while `DDoSShield` is rate-limiting ingress protection with cryptographic hashing..


### 5.9 `DDoSShield`

**Definition.** Rate-limiting ingress protection with cryptographic hashing.

**Doctrinal anchor.** `DDoSShield` satisfies the pillar *'Gossip discipline — rate, TTL, anti-amplification.'*.  At the Sovereign Auditor tier the candidate creates the sovereign meaning of this concept, locates it in `KoreBridge (mesh transport)`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `DDoSShield` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `DDoSShield` with `TransportAttestation` because both appear in `KoreBridge (mesh transport)`. They are distinct: `DDoSShield` is rate-limiting ingress protection with cryptographic hashing while `TransportAttestation` is periodic attestation of transport health and peer set..


### 5.10 `TransportAttestation`

**Definition.** Periodic attestation of transport health and peer set.

**Doctrinal anchor.** `TransportAttestation` satisfies the pillar *'Peer scoring and eviction doctrine.'*.  At the Sovereign Auditor tier the candidate creates the sovereign meaning of this concept, locates it in `KoreMesh`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `TransportAttestation` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `TransportAttestation` with `NATTraversalKit` because both appear in `KoreMesh`. They are distinct: `TransportAttestation` is periodic attestation of transport health and peer set while `NATTraversalKit` is sTUN/TURN-style kit for sovereign edge ingress..


### 5.11 `NATTraversalKit`

**Definition.** STUN/TURN-style kit for sovereign edge ingress.

**Doctrinal anchor.** `NATTraversalKit` satisfies the pillar *'NAT traversal and sovereign edge ingress.'*.  At the Sovereign Auditor tier the candidate creates the sovereign meaning of this concept, locates it in `KoreChain.Validators (transport)`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `NATTraversalKit` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `NATTraversalKit` with `QuicMultiplexer` because both appear in `KoreChain.Validators (transport)`. They are distinct: `NATTraversalKit` is sTUN/TURN-style kit for sovereign edge ingress while `QuicMultiplexer` is qUIC-based multiplexer for validator duties..


### 5.12 `QuicMultiplexer`

**Definition.** QUIC-based multiplexer for validator duties.

**Doctrinal anchor.** `QuicMultiplexer` satisfies the pillar *'Transport observability and sovereign routing metrics.'*.  At the Sovereign Auditor tier the candidate creates the sovereign meaning of this concept, locates it in `KoreBridge (mesh transport)`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `QuicMultiplexer` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `QuicMultiplexer` with `SessionResumptionCache` because both appear in `KoreBridge (mesh transport)`. They are distinct: `QuicMultiplexer` is qUIC-based multiplexer for validator duties while `SessionResumptionCache` is resumption cache reducing handshake cost..



## 6. Regulatory Framework

### 6.1 RFC 5246 / RFC 8446 (TLS 1.2 / 1.3)

The Kore Nation is obligated under *RFC 5246 / RFC 8446 (TLS 1.2 / 1.3)* to maintain sovereign evidence of every operation performed within the Mesh & Transport corridor. At the Sovereign Auditor tier, candidates must know which operations require evidence under this standard, what form that evidence must take, and how long it must be retained.

The practical implication for `KoreMesh` operators is that every state transition must produce a signed record satisfying this anchor's requirements before it is considered sovereign evidence. A record with `anchor_pending=true` beyond the SLO triggers automatic escalation to `CASE_ELEVATED`.


### 6.2 NIST SP 800-77 Rev 1 (IPsec VPNs)

The Kore Nation is obligated under *NIST SP 800-77 Rev 1 (IPsec VPNs)* to maintain sovereign evidence of every operation performed within the Mesh & Transport corridor. At the Sovereign Auditor tier, candidates must know which operations require evidence under this standard, what form that evidence must take, and how long it must be retained.

The practical implication for `KoreChain.Validators (transport)` operators is that every state transition must produce a signed record satisfying this anchor's requirements before it is considered sovereign evidence. A record with `anchor_pending=true` beyond the SLO triggers automatic escalation to `CASE_ELEVATED`.


### 6.3 RFC 9000 (QUIC) — transport-layer multiplexing

The Kore Nation is obligated under *RFC 9000 (QUIC) — transport-layer multiplexing* to maintain sovereign evidence of every operation performed within the Mesh & Transport corridor. At the Sovereign Auditor tier, candidates must know which operations require evidence under this standard, what form that evidence must take, and how long it must be retained.

The practical implication for `KoreBridge (mesh transport)` operators is that every state transition must produce a signed record satisfying this anchor's requirements before it is considered sovereign evidence. A record with `anchor_pending=true` beyond the SLO triggers automatic escalation to `CASE_ELEVATED`.


### 6.4 ENISA guidelines on secure communications

The Kore Nation is obligated under *ENISA guidelines on secure communications* to maintain sovereign evidence of every operation performed within the Mesh & Transport corridor. At the Sovereign Auditor tier, candidates must know which operations require evidence under this standard, what form that evidence must take, and how long it must be retained.

The practical implication for `KoreMesh` operators is that every state transition must produce a signed record satisfying this anchor's requirements before it is considered sovereign evidence. A record with `anchor_pending=true` beyond the SLO triggers automatic escalation to `CASE_ELEVATED`.


### 6.5 ISO/IEC 27033 (Network security)

The Kore Nation is obligated under *ISO/IEC 27033 (Network security)* to maintain sovereign evidence of every operation performed within the Mesh & Transport corridor. At the Sovereign Auditor tier, candidates must know which operations require evidence under this standard, what form that evidence must take, and how long it must be retained.

The practical implication for `KoreChain.Validators (transport)` operators is that every state transition must produce a signed record satisfying this anchor's requirements before it is considered sovereign evidence. A record with `anchor_pending=true` beyond the SLO triggers automatic escalation to `CASE_ELEVATED`.



## 7. Worked Exemplars

### 7.1 Normal-path exemplar

**Scenario.** A candidate submits a signed envelope to `KoreMesh` requesting a `PeerGraph` operation within corridor `corridor:sandbox:mesh-transport-sa`.

**Observed path.**

1. Gateway validates the LICK signature; routes to `KoreMesh`.
2. `KoreMesh` validates the corridor entitlement against the persona handle.
3. The operation is accepted; a `PeerGraph` record is written with `state_code=1`.
4. A KoreChain anchor is submitted; `anchor_tx_id` is populated within 90 seconds.
5. The caller receives HTTP 201 with the record identifier and anchor reference.

**Doctrinal note.** `PeerGraph` (live graph of peers with scores and liveness signals.) produces an evidence record that survives Board, regulator, and sovereign-auditor scrutiny. If step 4 times out, the record remains at `state_code=1` with `anchor_pending=true` until the compaction job resolves it.

---

### 7.2 Failure-mode exemplar

**Scenario.** A candidate submits a `GossipProtocol` envelope to `KoreMesh` but the corridor is not whitelisted for the persona.

**Observed path.**

1. Gateway validates the LICK signature (passes).
2. `KoreMesh` validates corridor entitlement — fails; reason `corridor_not_whitelisted`.
3. HTTP 403 returned with reason body.
4. Sentinel opens `CASE_OPEN` on the persona.
5. The attempt is logged with `state_code=0` (REJECTED); no record written.

**Doctrinal note.** `GossipProtocol` (rate-limited gossip over libp2p/pubsub pattern.) must never transit on an unapproved corridor. The fail-closed posture means the operation is refused, not deferred.

---

### 7.3 Recovery exemplar

**Scenario.** A `MTLSHandshake` record has been written but the KoreChain anchor transaction timed out after 300 seconds.

**Observed path.**

1. `KoreBridge (mesh transport)` detects `anchor_pending=true` on the record during compaction.
2. The compaction job re-submits the anchor payload.
3. On success, `anchor_tx_id` is populated and `anchor_pending` cleared.
4. The compaction event is recorded in the audit log.
5. If re-submission fails three times, the record enters `anchor_failed` state; Sentinel opens `CASE_ELEVATED` for human review.

**Doctrinal note.** `MTLSHandshake` (mutual-TLS handshake with sovereign trust anchors.) must always reach an anchored state before it is considered sovereign evidence. A `anchor_failed` record is not acceptable as evidence until resolved by a Sovereign Auditor.

---

### 7.4 Cross-module interaction exemplar

**Scenario.** An operation requires `PeerGraph` in `KoreMesh` and `GossipProtocol` in `KoreBridge (mesh transport)` to complete atomically. `KoreMesh` succeeds; `KoreBridge (mesh transport)` fails.

**Observed path.**

1. `KoreMesh` writes the `PeerGraph` record with `state_code=1`.
2. `KoreBridge (mesh transport)` rejects the `GossipProtocol` operation with `reason=validation_gap`.
3. The composite operation enters `state_code=5` (STUCK).
4. A Sovereign Auditor is notified via `CASE_ELEVATED`.
5. The Auditor reviews both records, confirms the `KoreMesh` operation is valid, and manually invokes the `SovereignIntervention` recovery path to unwind the stuck state.
6. Both records are updated to `state_code=3` (CANCELLED) with the Auditor's persona reference and the intervention anchor on KoreChain.

**Doctrinal note.** Cross-module atomicity is a sovereign obligation. A partially-completed operation is never acceptable as a completed operation, even if one leg was successful.


## 8. Assessment Architecture

| Surface | Weight | Notes |
|---|---:|---|
| Written examination | 20% | Closed-book sovereign written paper |
| Laboratory corridor assessment | 30% | Corridor, case, or workshop evaluation |
| Viva / case defence | 50% | Oral defence anchored to evidence and doctrine |

- Pass threshold: **75%** aggregate.
- Distinction threshold: **90%** aggregate.
- All mandatory evidence artefacts must be submitted before marking is finalised.
- Appeals: Academy Registrar within 10 working days of result issue.

### 8.1 Mandatory evidence artefacts

The following artefacts are mandatory before marking is finalised:

1. Signed extracts demonstrating `PeerGraph` and `GossipProtocol` handling.
2. Operational notes tied to `KoreMesh` and `KoreBridge (mesh transport)`.
3. A reviewed evidence bundle showing `MTLSHandshake` and `PeerScoreRubric` in context.
4. An attributable case note or runbook reference using `EvictionPolicy` correctly.
5. Viva notes, rubric sheets, and any countersignatures required by the Board.

### 8.2 Re-attestation cadence

Holders complete abbreviated annual re-attestation and full renewal at month 24. Re-attestation requires: role history, recent evidence samples, no unresolved Honour breach, and confirmation the holder can still interpret the track's named subsystem and evidence surfaces without doctrinal drift. A holder who cannot pass re-attestation must surrender the credential and re-sit the full programme.


## 9. Closing Statement

The Mesh & Transport Sovereign Auditor credential establishes the sovereign floor for correct handling of the track's real subsystems, regulatory anchors, and evidence surfaces. The holder is examined on attributable understanding — not on decorative familiarity — and is expected to preserve that standard in every corridor act for the lifetime of the credential.

The candidate who holds this credential has demonstrated, under sovereign examination conditions, understanding of `PeerGraph`, `GossipProtocol`, `MTLSHandshake`, and the full track doctrine as described in this handbook. That understanding is the credential.

*End of handbook.*
