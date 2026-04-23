# KoreChain-DLT - Mesh & Transport - Sovereign Auditor (KN-SA-DLT-MT) - Student Handbook

## 1. Abstract

This handbook is the sovereign institutional textbook for the KoreChain-DLT Mesh & Transport Sovereign Auditor credential. It is authored from the live curriculum registry and the Kore Nation's operating doctrine and is intended to teach candidates how the track's named modules, concepts, and regulatory anchors fit together as a governed system rather than as isolated terms.

The handbook follows the shared course-material contract used throughout the repository: abstract and pillars, historical and doctrinal context, a module deep-dive for every anchor module, cross-module flows, regulatory interpretation, a concept catalogue, worked exemplars, pitfalls, exam preparation mapping, and a reading list. It is designed to be used alongside the other five artefacts in the same unit.

## 2. Sovereign Pillars

1. Libp2p / gRPC hybrid transport with mTLS.
2. Gossip discipline — rate, TTL, anti-amplification.
3. Peer scoring and eviction doctrine.
4. NAT traversal and sovereign edge ingress.
5. Transport observability and sovereign routing metrics.
6. DDoS posture and throttled ingress via KorePulse signals.
7. Evidence must survive Board, regulator, and sovereign-auditor scrutiny.

## 3. Historical and Doctrinal Context

### 3.1 Why the Kore Nation authored this track

The Mesh & Transport track exists because sovereign operations need a common doctrine for the modules KoreMesh, KoreChain.Validators (transport), KoreBridge (mesh transport). Without that doctrine, candidates can memorise tool names while still failing to preserve the evidence, timing, security, or governance posture that the Nation requires.

### 3.2 Sovereign posture

The sovereign posture of this track is defined by its doctrinal pillars: Libp2p / gRPC hybrid transport with mTLS. Gossip discipline — rate, TTL, anti-amplification. The Nation therefore treats every route, state, anchor, or role event in this track as part of a reviewable institutional system rather than a local convenience.

### 3.3 Failure modes guarded against

The track is designed to guard against stale evidence, unsigned action, governance drift, route ambiguity, timing ambiguity, uncontrolled recovery, and summary dashboards or summaries that claim more certainty than the underlying modules can justify.

### 4.1 KoreMesh

#### 4.1.1 Purpose and charter

`KoreMesh` is treated in this handbook as a sovereign control surface inside the Mesh & Transport track. Its charter is to make `PeerGraph` and related corridor evidence attributable, reviewable, and governable within the broader posture 'Libp2p / gRPC hybrid transport with mTLS.'.

#### 4.1.2 Subsystems and named components

1. PeerGraph service surface
2. GossipProtocol service surface
3. MTLSHandshake service surface
4. PeerScoreRubric service surface
5. EvictionPolicy service surface
6. MeshTelemetry service surface

#### 4.1.3 Data model with retention rules

| Field | Meaning | Retention |
|---|---|---|
| `koremesh_id` | Primary identifier | 7 years |
| `corridor_ref` | Corridor or routing reference | 7 years |
| `persona_ref` | Responsible persona or committee reference | 7 years |
| `state_code` | Canonical state or posture code | 7 years |
| `evidence_ref` | Pointer to signed artefact or witness record | 7 years |
| `recorded_at` | Timestamp of capture or state change | 7 years |

#### 4.1.4 Public interfaces

- `GET /v1/mesh-transport/koremesh/status`
- `GET /v1/mesh-transport/koremesh/evidence/{id}`
- `POST /v1/mesh-transport/koremesh/review`
- `POST /v1/mesh-transport/koremesh/attest`

#### 4.1.5 State machines

The module participates in the track workflow by exposing reviewable status transitions around `PeerGraph` and `PeerScoreRubric`. Faculty treat these transitions as evidence-bearing states: an item is registered, validated, active, escalated, and then either closed or archived with countersignature. The exact control names vary by deployment surface, but the doctrinal requirement is constant: state change must be attributable, reversible only through authorised lanes, and reconstructable from logs or ledger material.

#### 4.1.6 Security posture

Security posture is interpreted through the track's regulatory anchors, especially RFC 5246 / RFC 8446 (TLS 1.2 / 1.3). Threat modelling follows STRIDE: spoofed personas, tampered evidence, repudiated acts, leaked routing or custody context, degraded availability, and privilege misuse. The module is expected to emit sufficient evidence for later sovereign review.

#### 4.1.7 Operational posture

Operationally, `KoreMesh` is supervised through named runbooks, corridor dashboards, and moderation-ready evidence packs. Operators, architects, and auditors use the module to verify that `PeerScoreRubric` remains within the drift, timing, or governance boundaries declared by the track.
### 4.2 KoreChain.Validators (transport)

#### 4.2.1 Purpose and charter

`KoreChain.Validators (transport)` is treated in this handbook as a sovereign control surface inside the Mesh & Transport track. Its charter is to make `GossipProtocol` and related corridor evidence attributable, reviewable, and governable within the broader posture 'Gossip discipline — rate, TTL, anti-amplification.'.

#### 4.2.2 Subsystems and named components

1. EvictionPolicy service surface
2. MeshTelemetry service surface
3. RouteTable service surface
4. IngressThrottle service surface
5. DDoSShield service surface
6. TransportAttestation service surface

#### 4.2.3 Data model with retention rules

| Field | Meaning | Retention |
|---|---|---|
| `korechain-validators-transport_id` | Primary identifier | 7 years |
| `corridor_ref` | Corridor or routing reference | 7 years |
| `persona_ref` | Responsible persona or committee reference | 7 years |
| `state_code` | Canonical state or posture code | 7 years |
| `evidence_ref` | Pointer to signed artefact or witness record | 7 years |
| `recorded_at` | Timestamp of capture or state change | 7 years |

#### 4.2.4 Public interfaces

- `GET /v1/mesh-transport/korechain-validators-transport/status`
- `GET /v1/mesh-transport/korechain-validators-transport/evidence/{id}`
- `POST /v1/mesh-transport/korechain-validators-transport/review`
- `POST /v1/mesh-transport/korechain-validators-transport/attest`

#### 4.2.5 State machines

The module participates in the track workflow by exposing reviewable status transitions around `GossipProtocol` and `EvictionPolicy`. Faculty treat these transitions as evidence-bearing states: an item is registered, validated, active, escalated, and then either closed or archived with countersignature. The exact control names vary by deployment surface, but the doctrinal requirement is constant: state change must be attributable, reversible only through authorised lanes, and reconstructable from logs or ledger material.

#### 4.2.6 Security posture

Security posture is interpreted through the track's regulatory anchors, especially NIST SP 800-77 Rev 1 (IPsec VPNs). Threat modelling follows STRIDE: spoofed personas, tampered evidence, repudiated acts, leaked routing or custody context, degraded availability, and privilege misuse. The module is expected to emit sufficient evidence for later sovereign review.

#### 4.2.7 Operational posture

Operationally, `KoreChain.Validators (transport)` is supervised through named runbooks, corridor dashboards, and moderation-ready evidence packs. Operators, architects, and auditors use the module to verify that `EvictionPolicy` remains within the drift, timing, or governance boundaries declared by the track.
### 4.3 KoreBridge (mesh transport)

#### 4.3.1 Purpose and charter

`KoreBridge (mesh transport)` is treated in this handbook as a sovereign control surface inside the Mesh & Transport track. Its charter is to make `MTLSHandshake` and related corridor evidence attributable, reviewable, and governable within the broader posture 'Peer scoring and eviction doctrine.'.

#### 4.3.2 Subsystems and named components

1. DDoSShield service surface
2. TransportAttestation service surface
3. NATTraversalKit service surface
4. QuicMultiplexer service surface
5. SessionResumptionCache service surface
6. MeshForensicsKit service surface

#### 4.3.3 Data model with retention rules

| Field | Meaning | Retention |
|---|---|---|
| `korebridge-mesh-transport_id` | Primary identifier | 7 years |
| `corridor_ref` | Corridor or routing reference | 7 years |
| `persona_ref` | Responsible persona or committee reference | 7 years |
| `state_code` | Canonical state or posture code | 7 years |
| `evidence_ref` | Pointer to signed artefact or witness record | 7 years |
| `recorded_at` | Timestamp of capture or state change | 7 years |

#### 4.3.4 Public interfaces

- `GET /v1/mesh-transport/korebridge-mesh-transport/status`
- `GET /v1/mesh-transport/korebridge-mesh-transport/evidence/{id}`
- `POST /v1/mesh-transport/korebridge-mesh-transport/review`
- `POST /v1/mesh-transport/korebridge-mesh-transport/attest`

#### 4.3.5 State machines

The module participates in the track workflow by exposing reviewable status transitions around `MTLSHandshake` and `MeshTelemetry`. Faculty treat these transitions as evidence-bearing states: an item is registered, validated, active, escalated, and then either closed or archived with countersignature. The exact control names vary by deployment surface, but the doctrinal requirement is constant: state change must be attributable, reversible only through authorised lanes, and reconstructable from logs or ledger material.

#### 4.3.6 Security posture

Security posture is interpreted through the track's regulatory anchors, especially RFC 9000 (QUIC) — transport-layer multiplexing. Threat modelling follows STRIDE: spoofed personas, tampered evidence, repudiated acts, leaked routing or custody context, degraded availability, and privilege misuse. The module is expected to emit sufficient evidence for later sovereign review.

#### 4.3.7 Operational posture

Operationally, `KoreBridge (mesh transport)` is supervised through named runbooks, corridor dashboards, and moderation-ready evidence packs. Operators, architects, and auditors use the module to verify that `MeshTelemetry` remains within the drift, timing, or governance boundaries declared by the track.


## 5. Cross-Module Flows

### 5.1 Flow 1 - Intake to sealed evidence

| Step | Module | Action | Evidence |
|---|---|---|---|
| 1 | KoreMesh | Intake the governing event | signed request or identifier |
| 2 | KoreChain.Validators (transport) | Validate policy and scope | countersigned review note |
| 3 | KoreBridge (mesh transport) | Seal or publish the reviewed result | durable evidence envelope |

### 5.2 Flow 2 - Drift, exception, or incident

| Step | Module | Action | Evidence |
|---|---|---|---|
| 1 | KoreMesh | Detect off-nominal posture | metric, identifier, or state code |
| 2 | KoreBridge (mesh transport) | Escalate through the doctrinal lane | escalation or incident note |
| 3 | Board or reviewer lane | Close with attributable decision | signed closing record |

### 5.3 Flow 3 - Audit and re-attestation

| Step | Module | Action | Evidence |
|---|---|---|---|
| 1 | Faculty / operator lane | Gather track evidence | runbook or case bundle |
| 2 | Review lane | Compare against pillar and regulation | moderation worksheet |
| 3 | Auditor or Board lane | Ratify, reject, or renew | signed attestation |

## 6. Regulatory and Standards Anchors

1. RFC 5246 / RFC 8446 (TLS 1.2 / 1.3) matters because the Kore Nation interprets it as a sovereign obligation on mesh & transport evidence, control, and review quality.
2. NIST SP 800-77 Rev 1 (IPsec VPNs) matters because the track maps it to a specific evidence, control, or review obligation inside the named modules.
3. RFC 9000 (QUIC) — transport-layer multiplexing matters because the track maps it to a specific evidence, control, or review obligation inside the named modules.
4. ENISA guidelines on secure communications matters because the track maps it to a specific evidence, control, or review obligation inside the named modules.
5. ISO/IEC 27033 (Network security) matters because the track maps it to a specific evidence, control, or review obligation inside the named modules.

## 7. Concept Catalogue

### 7.1 `PeerGraph`

Live graph of peers with scores and liveness signals. In course doctrine, the concept is always read against the modules `KoreMesh` and the pillar 'Libp2p / gRPC hybrid transport with mTLS.'.

### 7.2 `GossipProtocol`

Rate-limited gossip over libp2p/pubsub pattern. In course doctrine, the concept is always read against the modules `KoreChain.Validators (transport)` and the pillar 'Gossip discipline — rate, TTL, anti-amplification.'.

### 7.3 `MTLSHandshake`

Mutual-TLS handshake with sovereign trust anchors. In course doctrine, the concept is always read against the modules `KoreBridge (mesh transport)` and the pillar 'Peer scoring and eviction doctrine.'.

### 7.4 `PeerScoreRubric`

Normalised rubric composing latency, drop, and honesty. In course doctrine, the concept is always read against the modules `KoreMesh` and the pillar 'NAT traversal and sovereign edge ingress.'.

### 7.5 `EvictionPolicy`

Deterministic eviction of misbehaving peers. In course doctrine, the concept is always read against the modules `KoreChain.Validators (transport)` and the pillar 'Transport observability and sovereign routing metrics.'.

### 7.6 `MeshTelemetry`

Telemetry on fanout, latency, and delivery guarantees. In course doctrine, the concept is always read against the modules `KoreBridge (mesh transport)` and the pillar 'DDoS posture and throttled ingress via KorePulse signals.'.

### 7.7 `RouteTable`

Dynamic route table selecting sovereign corridor paths. In course doctrine, the concept is always read against the modules `KoreMesh` and the pillar 'Libp2p / gRPC hybrid transport with mTLS.'.

### 7.8 `IngressThrottle`

KorePulse-signal-driven throttle on sovereign ingress. In course doctrine, the concept is always read against the modules `KoreChain.Validators (transport)` and the pillar 'Gossip discipline — rate, TTL, anti-amplification.'.

### 7.9 `DDoSShield`

Rate-limiting ingress protection with cryptographic hashing. In course doctrine, the concept is always read against the modules `KoreBridge (mesh transport)` and the pillar 'Peer scoring and eviction doctrine.'.

### 7.10 `TransportAttestation`

Periodic attestation of transport health and peer set. In course doctrine, the concept is always read against the modules `KoreMesh` and the pillar 'NAT traversal and sovereign edge ingress.'.

### 7.11 `NATTraversalKit`

STUN/TURN-style kit for sovereign edge ingress. In course doctrine, the concept is always read against the modules `KoreChain.Validators (transport)` and the pillar 'Transport observability and sovereign routing metrics.'.

### 7.12 `QuicMultiplexer`

QUIC-based multiplexer for validator duties. In course doctrine, the concept is always read against the modules `KoreBridge (mesh transport)` and the pillar 'DDoS posture and throttled ingress via KorePulse signals.'.

### 7.13 `SessionResumptionCache`

Resumption cache reducing handshake cost. In course doctrine, the concept is always read against the modules `KoreMesh` and the pillar 'Libp2p / gRPC hybrid transport with mTLS.'.

### 7.14 `MeshForensicsKit`

Forensic toolkit reconstructing mesh state from traces. In course doctrine, the concept is always read against the modules `KoreChain.Validators (transport)` and the pillar 'Gossip discipline — rate, TTL, anti-amplification.'.

### 7.15 `CorridorSdn`

Software-defined networking overlay mapping corridors. In course doctrine, the concept is always read against the modules `KoreBridge (mesh transport)` and the pillar 'Peer scoring and eviction doctrine.'.

## 8. Worked Exemplars

### 8.1 Worked Exemplar 1

Scenario: the candidate is given a live-shaped mesh & transport event involving `PeerGraph` and a governance or control question tied to `GossipProtocol`.

Actors: named operators, reviewers, and governance holders from `KoreMesh`.

Pre-conditions: corridor entitlement is valid, the relevant evidence bundle exists, and the event is still within the doctrinal time or drift boundary.

Narrative: the exemplar walks step by step through intake, verification, control decision, evidence sealing, and the final moderation or escalation outcome. Expected outputs include attributable state, audit-ready identifiers, and a clear record of who acted and why. Failure branches show what happens when evidence is stale, unsigned, or route-conflicted.

Evidentiary artefacts: signed extracts, countersigned notes, identifiers, and the final review envelope preserved for the Board of Examiners.

### 8.2 Worked Exemplar 2

Scenario: the candidate is given a live-shaped mesh & transport event involving `GossipProtocol` and a governance or control question tied to `MTLSHandshake`.

Actors: named operators, reviewers, and governance holders from `KoreChain.Validators (transport)`.

Pre-conditions: corridor entitlement is valid, the relevant evidence bundle exists, and the event is still within the doctrinal time or drift boundary.

Narrative: the exemplar walks step by step through intake, verification, control decision, evidence sealing, and the final moderation or escalation outcome. Expected outputs include attributable state, audit-ready identifiers, and a clear record of who acted and why. Failure branches show what happens when evidence is stale, unsigned, or route-conflicted.

Evidentiary artefacts: signed extracts, countersigned notes, identifiers, and the final review envelope preserved for the Board of Examiners.

### 8.3 Worked Exemplar 3

Scenario: the candidate is given a live-shaped mesh & transport event involving `MTLSHandshake` and a governance or control question tied to `PeerScoreRubric`.

Actors: named operators, reviewers, and governance holders from `KoreBridge (mesh transport)`.

Pre-conditions: corridor entitlement is valid, the relevant evidence bundle exists, and the event is still within the doctrinal time or drift boundary.

Narrative: the exemplar walks step by step through intake, verification, control decision, evidence sealing, and the final moderation or escalation outcome. Expected outputs include attributable state, audit-ready identifiers, and a clear record of who acted and why. Failure branches show what happens when evidence is stale, unsigned, or route-conflicted.

Evidentiary artefacts: signed extracts, countersigned notes, identifiers, and the final review envelope preserved for the Board of Examiners.

### 8.4 Worked Exemplar 4

Scenario: the candidate is given a live-shaped mesh & transport event involving `PeerScoreRubric` and a governance or control question tied to `EvictionPolicy`.

Actors: named operators, reviewers, and governance holders from `KoreMesh`.

Pre-conditions: corridor entitlement is valid, the relevant evidence bundle exists, and the event is still within the doctrinal time or drift boundary.

Narrative: the exemplar walks step by step through intake, verification, control decision, evidence sealing, and the final moderation or escalation outcome. Expected outputs include attributable state, audit-ready identifiers, and a clear record of who acted and why. Failure branches show what happens when evidence is stale, unsigned, or route-conflicted.

Evidentiary artefacts: signed extracts, countersigned notes, identifiers, and the final review envelope preserved for the Board of Examiners.

### 8.5 Worked Exemplar 5

Scenario: the candidate is given a live-shaped mesh & transport event involving `EvictionPolicy` and a governance or control question tied to `MeshTelemetry`.

Actors: named operators, reviewers, and governance holders from `KoreChain.Validators (transport)`.

Pre-conditions: corridor entitlement is valid, the relevant evidence bundle exists, and the event is still within the doctrinal time or drift boundary.

Narrative: the exemplar walks step by step through intake, verification, control decision, evidence sealing, and the final moderation or escalation outcome. Expected outputs include attributable state, audit-ready identifiers, and a clear record of who acted and why. Failure branches show what happens when evidence is stale, unsigned, or route-conflicted.

Evidentiary artefacts: signed extracts, countersigned notes, identifiers, and the final review envelope preserved for the Board of Examiners.

## 9. Common Pitfalls and Corrective Doctrine

1. Pitfall: treating `PeerGraph` as self-explanatory. Sovereign cost: hidden ambiguity reaches production or moderation. Corrective doctrine: force the candidate to tie the concept back to a named module, actor, and evidence surface.
2. Pitfall: mishandling `GossipProtocol`. Sovereign cost: governance, timing, or control drift. Corrective doctrine: return to the named module, doctrinal pillar, and signed evidence pack before acting.
3. Pitfall: mishandling `MTLSHandshake`. Sovereign cost: governance, timing, or control drift. Corrective doctrine: return to the named module, doctrinal pillar, and signed evidence pack before acting.
4. Pitfall: mishandling `PeerScoreRubric`. Sovereign cost: governance, timing, or control drift. Corrective doctrine: return to the named module, doctrinal pillar, and signed evidence pack before acting.
5. Pitfall: mishandling `EvictionPolicy`. Sovereign cost: governance, timing, or control drift. Corrective doctrine: return to the named module, doctrinal pillar, and signed evidence pack before acting.
6. Pitfall: mishandling `MeshTelemetry`. Sovereign cost: governance, timing, or control drift. Corrective doctrine: return to the named module, doctrinal pillar, and signed evidence pack before acting.
7. Pitfall: mishandling `RouteTable`. Sovereign cost: governance, timing, or control drift. Corrective doctrine: return to the named module, doctrinal pillar, and signed evidence pack before acting.
8. Pitfall: mishandling `IngressThrottle`. Sovereign cost: governance, timing, or control drift. Corrective doctrine: return to the named module, doctrinal pillar, and signed evidence pack before acting.
9. Pitfall: mishandling `DDoSShield`. Sovereign cost: governance, timing, or control drift. Corrective doctrine: return to the named module, doctrinal pillar, and signed evidence pack before acting.
10. Pitfall: mishandling `TransportAttestation`. Sovereign cost: governance, timing, or control drift. Corrective doctrine: return to the named module, doctrinal pillar, and signed evidence pack before acting.

## 10. Exam Preparation Map

Candidates should map the syllabus learning outcomes to three recurring tasks: naming real modules and concepts correctly, defending the doctrinal consequence of a control or evidence decision, and producing a sealed evidence bundle that a moderator or sovereign auditor can read without reconstruction.

## 11. Reading List

1. docs/whitepapers/korechain-certification.md
2. docs/whitepapers/build/courses/curriculum.py
3. RFC 5246 / RFC 8446 (TLS 1.2 / 1.3)
4. NIST SP 800-77 Rev 1 (IPsec VPNs)
5. RFC 9000 (QUIC) — transport-layer multiplexing
6. ENISA guidelines on secure communications
7. ISO/IEC 27033 (Network security)
8. KoreMesh doctrine and production operating notes
9. KoreChain.Validators (transport) doctrine and production operating notes
10. KoreBridge (mesh transport) doctrine and production operating notes
11. PeerGraph handling standard
12. GossipProtocol handling standard
13. MTLSHandshake handling standard
14. PeerScoreRubric handling standard
15. EvictionPolicy handling standard
16. MeshTelemetry handling standard
17. RouteTable handling standard
18. IngressThrottle handling standard
19. DDoSShield handling standard
20. TransportAttestation handling standard
21. NATTraversalKit handling standard
22. QuicMultiplexer handling standard
23. SessionResumptionCache handling standard
24. MeshForensicsKit handling standard
25. CorridorSdn handling standard

## 12. Closing Statement

The Mesh & Transport handbook exists to keep the credential anchored to live subsystem and governance reality. The candidate who masters it can explain what the named modules do, what the named concepts mean, and why sovereign review would accept or reject a given action or evidence pack.
