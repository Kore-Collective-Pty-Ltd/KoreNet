# KoreChain-DLT - Mesh & Transport - Sovereign Auditor (KN-SA-DLT-MT) - Laboratory Corridor Runbook

## 1. Abstract

This laboratory runbook is the sovereign procedural companion to the Mesh & Transport Sovereign Auditor credential. It defines the sandbox or orientation topology, the pre-flight checks, the required exercises, the invariants that bind every sitting, the incident doctrine used when the corridor goes off-nominal, and the scoring logic by which the faculty marks the practical component.

## 2. Sovereign Pillars

1. Libp2p / gRPC hybrid transport with mTLS.
2. Gossip discipline — rate, TTL, anti-amplification.
3. Peer scoring and eviction doctrine.
4. NAT traversal and sovereign edge ingress.
5. Transport observability and sovereign routing metrics.
6. DDoS posture and throttled ingress via KorePulse signals.
7. Evidence must survive Board, regulator, and sovereign-auditor scrutiny.

## 3. Corridor Topology

The issued training environment is `corridor:sandbox:mesh-transport:sovereign-auditor`. Candidates receive a KoreID training persona, a faculty-issued signing handle, a bounded evidence workspace, and access only to the modules listed in the curriculum for this track. Reset discipline follows the Academy rule: evidence survives, mutable working state does not.

## 4. Pre-Flight Checklist

1. Verify KoreMesh is reachable and its evidence surfaces are current.
2. Verify KoreChain.Validators (transport) is reachable and its evidence surfaces are current.
3. Verify KoreBridge (mesh transport) is reachable and its evidence surfaces are current.
4. Verify KoreMesh is reachable and its evidence surfaces are current.
5. Verify KoreChain.Validators (transport) is reachable and its evidence surfaces are current.
6. Verify KoreBridge (mesh transport) is reachable and its evidence surfaces are current.
7. Verify KoreMesh is reachable and its evidence surfaces are current.
8. Verify KoreChain.Validators (transport) is reachable and its evidence surfaces are current.
9. Verify KoreBridge (mesh transport) is reachable and its evidence surfaces are current.
10. Verify KoreMesh is reachable and its evidence surfaces are current.
11. Verify KoreChain.Validators (transport) is reachable and its evidence surfaces are current.
12. Verify KoreBridge (mesh transport) is reachable and its evidence surfaces are current.
13. Verify KoreMesh is reachable and its evidence surfaces are current.
14. Verify KoreChain.Validators (transport) is reachable and its evidence surfaces are current.
15. Verify KoreBridge (mesh transport) is reachable and its evidence surfaces are current.

## 5. Lab Exercises

### 5.1 L-01 - PeerGraph

Outcome mapping: `LO-MT-SA-01`.

Pre-conditions: candidate persona, corridor entitlement, and the `KoreMesh` evidence surface are active and attributable.

Objective: inspect or operate `PeerGraph` in `KoreMesh` and show why the following concept description matters in practice: Live graph of peers with scores and liveness signals..

Procedure:

1. Open the issued corridor or workshop lane for `KoreMesh`.
2. Retrieve the signed identifier or evidence reference for `PeerGraph`.
3. Compare observed state against the doctrinal pillar 'Libp2p / gRPC hybrid transport with mTLS.'.
4. Record expected state, exception posture, and countersignature requirement.
5. Seal the exercise evidence in the candidate workspace.

Expected observable state: attributable identifiers, named module state, and a sealed record that can be moderated without reconstruction.

Pass criteria: the candidate identifies the correct control or evidence consequence of `PeerGraph` and produces a complete submission bundle.

Failure branches: stale evidence, unsigned activity, wrong corridor, or doctrinal overreach trigger pause and escalation.

Evidentiary artefacts: signed extracts, countersigned notes, rubric references, and the sealed exercise bundle.

Estimated time budget: 38 minutes.
### 5.2 L-02 - GossipProtocol

Outcome mapping: `LO-MT-SA-02`.

Pre-conditions: candidate persona, corridor entitlement, and the `KoreChain.Validators (transport)` evidence surface are active and attributable.

Objective: inspect or operate `GossipProtocol` in `KoreChain.Validators (transport)` and show why the following concept description matters in practice: Rate-limited gossip over libp2p/pubsub pattern..

Procedure:

1. Open the issued corridor or workshop lane for `KoreChain.Validators (transport)`.
2. Retrieve the signed identifier or evidence reference for `GossipProtocol`.
3. Compare observed state against the doctrinal pillar 'Gossip discipline — rate, TTL, anti-amplification.'.
4. Record expected state, exception posture, and countersignature requirement.
5. Seal the exercise evidence in the candidate workspace.

Expected observable state: attributable identifiers, named module state, and a sealed record that can be moderated without reconstruction.

Pass criteria: the candidate identifies the correct control or evidence consequence of `GossipProtocol` and produces a complete submission bundle.

Failure branches: stale evidence, unsigned activity, wrong corridor, or doctrinal overreach trigger pause and escalation.

Evidentiary artefacts: signed extracts, countersigned notes, rubric references, and the sealed exercise bundle.

Estimated time budget: 41 minutes.
### 5.3 L-03 - MTLSHandshake

Outcome mapping: `LO-MT-SA-03`.

Pre-conditions: candidate persona, corridor entitlement, and the `KoreBridge (mesh transport)` evidence surface are active and attributable.

Objective: inspect or operate `MTLSHandshake` in `KoreBridge (mesh transport)` and show why the following concept description matters in practice: Mutual-TLS handshake with sovereign trust anchors..

Procedure:

1. Open the issued corridor or workshop lane for `KoreBridge (mesh transport)`.
2. Retrieve the signed identifier or evidence reference for `MTLSHandshake`.
3. Compare observed state against the doctrinal pillar 'Peer scoring and eviction doctrine.'.
4. Record expected state, exception posture, and countersignature requirement.
5. Seal the exercise evidence in the candidate workspace.

Expected observable state: attributable identifiers, named module state, and a sealed record that can be moderated without reconstruction.

Pass criteria: the candidate identifies the correct control or evidence consequence of `MTLSHandshake` and produces a complete submission bundle.

Failure branches: stale evidence, unsigned activity, wrong corridor, or doctrinal overreach trigger pause and escalation.

Evidentiary artefacts: signed extracts, countersigned notes, rubric references, and the sealed exercise bundle.

Estimated time budget: 44 minutes.
### 5.4 L-04 - PeerScoreRubric

Outcome mapping: `LO-MT-SA-04`.

Pre-conditions: candidate persona, corridor entitlement, and the `KoreMesh` evidence surface are active and attributable.

Objective: inspect or operate `PeerScoreRubric` in `KoreMesh` and show why the following concept description matters in practice: Normalised rubric composing latency, drop, and honesty..

Procedure:

1. Open the issued corridor or workshop lane for `KoreMesh`.
2. Retrieve the signed identifier or evidence reference for `PeerScoreRubric`.
3. Compare observed state against the doctrinal pillar 'NAT traversal and sovereign edge ingress.'.
4. Record expected state, exception posture, and countersignature requirement.
5. Seal the exercise evidence in the candidate workspace.

Expected observable state: attributable identifiers, named module state, and a sealed record that can be moderated without reconstruction.

Pass criteria: the candidate identifies the correct control or evidence consequence of `PeerScoreRubric` and produces a complete submission bundle.

Failure branches: stale evidence, unsigned activity, wrong corridor, or doctrinal overreach trigger pause and escalation.

Evidentiary artefacts: signed extracts, countersigned notes, rubric references, and the sealed exercise bundle.

Estimated time budget: 47 minutes.
### 5.5 L-05 - EvictionPolicy

Outcome mapping: `LO-MT-SA-05`.

Pre-conditions: candidate persona, corridor entitlement, and the `KoreChain.Validators (transport)` evidence surface are active and attributable.

Objective: inspect or operate `EvictionPolicy` in `KoreChain.Validators (transport)` and show why the following concept description matters in practice: Deterministic eviction of misbehaving peers..

Procedure:

1. Open the issued corridor or workshop lane for `KoreChain.Validators (transport)`.
2. Retrieve the signed identifier or evidence reference for `EvictionPolicy`.
3. Compare observed state against the doctrinal pillar 'Transport observability and sovereign routing metrics.'.
4. Record expected state, exception posture, and countersignature requirement.
5. Seal the exercise evidence in the candidate workspace.

Expected observable state: attributable identifiers, named module state, and a sealed record that can be moderated without reconstruction.

Pass criteria: the candidate identifies the correct control or evidence consequence of `EvictionPolicy` and produces a complete submission bundle.

Failure branches: stale evidence, unsigned activity, wrong corridor, or doctrinal overreach trigger pause and escalation.

Evidentiary artefacts: signed extracts, countersigned notes, rubric references, and the sealed exercise bundle.

Estimated time budget: 50 minutes.
### 5.6 L-06 - MeshTelemetry

Outcome mapping: `LO-MT-SA-06`.

Pre-conditions: candidate persona, corridor entitlement, and the `KoreBridge (mesh transport)` evidence surface are active and attributable.

Objective: inspect or operate `MeshTelemetry` in `KoreBridge (mesh transport)` and show why the following concept description matters in practice: Telemetry on fanout, latency, and delivery guarantees..

Procedure:

1. Open the issued corridor or workshop lane for `KoreBridge (mesh transport)`.
2. Retrieve the signed identifier or evidence reference for `MeshTelemetry`.
3. Compare observed state against the doctrinal pillar 'DDoS posture and throttled ingress via KorePulse signals.'.
4. Record expected state, exception posture, and countersignature requirement.
5. Seal the exercise evidence in the candidate workspace.

Expected observable state: attributable identifiers, named module state, and a sealed record that can be moderated without reconstruction.

Pass criteria: the candidate identifies the correct control or evidence consequence of `MeshTelemetry` and produces a complete submission bundle.

Failure branches: stale evidence, unsigned activity, wrong corridor, or doctrinal overreach trigger pause and escalation.

Evidentiary artefacts: signed extracts, countersigned notes, rubric references, and the sealed exercise bundle.

Estimated time budget: 53 minutes.
### 5.7 L-07 - RouteTable

Outcome mapping: `LO-MT-SA-07`.

Pre-conditions: candidate persona, corridor entitlement, and the `KoreMesh` evidence surface are active and attributable.

Objective: inspect or operate `RouteTable` in `KoreMesh` and show why the following concept description matters in practice: Dynamic route table selecting sovereign corridor paths..

Procedure:

1. Open the issued corridor or workshop lane for `KoreMesh`.
2. Retrieve the signed identifier or evidence reference for `RouteTable`.
3. Compare observed state against the doctrinal pillar 'Libp2p / gRPC hybrid transport with mTLS.'.
4. Record expected state, exception posture, and countersignature requirement.
5. Seal the exercise evidence in the candidate workspace.

Expected observable state: attributable identifiers, named module state, and a sealed record that can be moderated without reconstruction.

Pass criteria: the candidate identifies the correct control or evidence consequence of `RouteTable` and produces a complete submission bundle.

Failure branches: stale evidence, unsigned activity, wrong corridor, or doctrinal overreach trigger pause and escalation.

Evidentiary artefacts: signed extracts, countersigned notes, rubric references, and the sealed exercise bundle.

Estimated time budget: 56 minutes.
### 5.8 L-08 - IngressThrottle

Outcome mapping: `LO-MT-SA-08`.

Pre-conditions: candidate persona, corridor entitlement, and the `KoreChain.Validators (transport)` evidence surface are active and attributable.

Objective: inspect or operate `IngressThrottle` in `KoreChain.Validators (transport)` and show why the following concept description matters in practice: KorePulse-signal-driven throttle on sovereign ingress..

Procedure:

1. Open the issued corridor or workshop lane for `KoreChain.Validators (transport)`.
2. Retrieve the signed identifier or evidence reference for `IngressThrottle`.
3. Compare observed state against the doctrinal pillar 'Gossip discipline — rate, TTL, anti-amplification.'.
4. Record expected state, exception posture, and countersignature requirement.
5. Seal the exercise evidence in the candidate workspace.

Expected observable state: attributable identifiers, named module state, and a sealed record that can be moderated without reconstruction.

Pass criteria: the candidate identifies the correct control or evidence consequence of `IngressThrottle` and produces a complete submission bundle.

Failure branches: stale evidence, unsigned activity, wrong corridor, or doctrinal overreach trigger pause and escalation.

Evidentiary artefacts: signed extracts, countersigned notes, rubric references, and the sealed exercise bundle.

Estimated time budget: 59 minutes.
### 5.9 L-09 - DDoSShield

Outcome mapping: `LO-MT-SA-09`.

Pre-conditions: candidate persona, corridor entitlement, and the `KoreBridge (mesh transport)` evidence surface are active and attributable.

Objective: inspect or operate `DDoSShield` in `KoreBridge (mesh transport)` and show why the following concept description matters in practice: Rate-limiting ingress protection with cryptographic hashing..

Procedure:

1. Open the issued corridor or workshop lane for `KoreBridge (mesh transport)`.
2. Retrieve the signed identifier or evidence reference for `DDoSShield`.
3. Compare observed state against the doctrinal pillar 'Peer scoring and eviction doctrine.'.
4. Record expected state, exception posture, and countersignature requirement.
5. Seal the exercise evidence in the candidate workspace.

Expected observable state: attributable identifiers, named module state, and a sealed record that can be moderated without reconstruction.

Pass criteria: the candidate identifies the correct control or evidence consequence of `DDoSShield` and produces a complete submission bundle.

Failure branches: stale evidence, unsigned activity, wrong corridor, or doctrinal overreach trigger pause and escalation.

Evidentiary artefacts: signed extracts, countersigned notes, rubric references, and the sealed exercise bundle.

Estimated time budget: 62 minutes.
### 5.10 L-10 - TransportAttestation

Outcome mapping: `LO-MT-SA-10`.

Pre-conditions: candidate persona, corridor entitlement, and the `KoreMesh` evidence surface are active and attributable.

Objective: inspect or operate `TransportAttestation` in `KoreMesh` and show why the following concept description matters in practice: Periodic attestation of transport health and peer set..

Procedure:

1. Open the issued corridor or workshop lane for `KoreMesh`.
2. Retrieve the signed identifier or evidence reference for `TransportAttestation`.
3. Compare observed state against the doctrinal pillar 'NAT traversal and sovereign edge ingress.'.
4. Record expected state, exception posture, and countersignature requirement.
5. Seal the exercise evidence in the candidate workspace.

Expected observable state: attributable identifiers, named module state, and a sealed record that can be moderated without reconstruction.

Pass criteria: the candidate identifies the correct control or evidence consequence of `TransportAttestation` and produces a complete submission bundle.

Failure branches: stale evidence, unsigned activity, wrong corridor, or doctrinal overreach trigger pause and escalation.

Evidentiary artefacts: signed extracts, countersigned notes, rubric references, and the sealed exercise bundle.

Estimated time budget: 65 minutes.


## 6. Advanced Exercises

1. Advanced drill on `NATTraversalKit` under mixed evidence and escalated review posture.
2. Advanced drill on `QuicMultiplexer` under mixed evidence and escalated review posture.
3. Advanced drill on `SessionResumptionCache` under mixed evidence and escalated review posture.

## 7. Laboratory Invariants

1. Preserve attributable evidence for `PeerGraph` at every step.
2. Preserve attributable evidence for `GossipProtocol` at every step.
3. Preserve attributable evidence for `MTLSHandshake` at every step.
4. Preserve attributable evidence for `PeerScoreRubric` at every step.
5. Preserve attributable evidence for `EvictionPolicy` at every step.
6. Preserve attributable evidence for `MeshTelemetry` at every step.

## 8. Incident Doctrine

If the corridor, workshop surface, or role lane behaves unexpectedly, the candidate pauses immediately, records the last healthy identifier set, timestamps the deviation, captures the affected module, and alerts the invigilator. No candidate may improvise escalation powers or rewrite evidence after the fact.

## 9. Submission and Evaluation Rubric

| Dimension | Weight |
|---|---:|
| Corridor and entitlement discipline | 20% |
| Evidence and identifier quality | 20% |
| Doctrinal reasoning | 20% |
| Module-state interpretation | 20% |
| Submission quality | 20% |

## 10. References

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

## 11. Closing Statement

The laboratory component exists to teach candidates how to handle real subsystem evidence under institutional discipline. The candidate who completes it can work inside the track's corridor without losing attribution, doctrine, or reviewability.
