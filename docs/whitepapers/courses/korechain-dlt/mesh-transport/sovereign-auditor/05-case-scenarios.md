# KoreChain-DLT — Mesh & Transport — Sovereign Auditor (KN-SA-DLT-MT) — Case Defence Scenarios

## 1. Abstract

This casebook contains the sovereign case defence scenarios for the KoreChain-DLT Mesh & Transport Sovereign Auditor credential (`KN-SA-DLT-MT`). The casebook is structured as ten active cases (C-01 through C-10) used in assessed viva sessions and ten self-study cases (C-11 through C-20) for independent preparation.

Each active case presents a production-faithful scenario in the Mesh & Transport track, a candidate brief, a model defence path, targeted panel questions, and a rubric. Candidates defend their answers under oral examination conditions; the panel assesses doctrinal clarity, sovereign evidence discipline, and regulatory anchoring.

## 2. Sovereign Pillars

1. Libp2p / gRPC hybrid transport with mTLS.
2. Gossip discipline — rate, TTL, anti-amplification.
3. Peer scoring and eviction doctrine.
4. NAT traversal and sovereign edge ingress.
5. Transport observability and sovereign routing metrics.
6. DDoS posture and throttled ingress via KorePulse signals.
7. Evidence must survive Board, regulator, and sovereign-auditor scrutiny.

## 3. How to Use the Casebook

**For candidates.** Read each active case and prepare a defence path independently before reading the model. After self-preparation, compare your path with the model and identify gaps. Bring unresolved questions to faculty.

**For faculty.** Use the panel questions to probe beyond the model path. Distinction candidates cite production-faithful evidence handling, name real enum values, and make self-consistent sovereign arguments.

**For examiners.** The rubric for each active case is the marking baseline. Variation from the model defence path is acceptable if the candidate's path is doctrinally sound and cites the correct regulatory anchors.

## 4. Active Cases (C-01 — C-10)

### C-01 — `PeerGraph`: Incident Response

**Track.** Mesh & Transport | **Level.** Sovereign Auditor | **Module.** `KoreMesh` | **Concept.** `PeerGraph`

**Scenario.** A production operator invokes ``PeerGraph`` in ``KoreMesh`` during a live settlement window. Midway through the operation, ``KoreChain.Validators (transport)`` emits a contradicting state event. The operation is in a partially-settled state.

**Candidate brief.** You are the first responder. ``PeerGraph`` has entered an inconsistent state. ``KoreMesh`` shows `state_code=2` but ``KoreChain.Validators (transport)`` shows the corridor as `state_code=0`. Sentinel is escalating to `CASE_ELEVATED`.

**Regulatory context.** RFC 5246 / RFC 8446 (TLS 1.2 / 1.3). Doctrinal pillar: *'Libp2p / gRPC hybrid transport with mTLS.'*.

**Model defence path.** (1) Halt the operation and preserve current state. (2) Open an incident dossier citing both ``PeerGraph`` and ``GossipProtocol``. (3) Escalate to Sovereign Auditor with a timeline. (4) Do not release any downstream evidence until contradicting states are reconciled by quorum. (5) Produce a KoreChain-anchored resolution record.

**Panel brief — targeted questions.**

- Why does the contradiction between ``KoreMesh`` and ``KoreChain.Validators (transport)`` require a Sovereign Auditor?
- What regulatory anchor (RFC 5246 / RFC 8446 (TLS 1.2 / 1.3)) requires you to preserve state during reconciliation?
- What happens to the operation if reconciliation fails within the time-bound?

**Rubric.**

| Criterion | Marks |
|---|---:|
| Correct identification of the sovereign conflict or gap | 4 |
| Correct escalation procedure cited | 3 |
| Regulatory anchor correctly applied | 3 |
| Evidence artefacts correctly specified | 3 |
| Bond of Honour obligations addressed | 2 |
| **Total** | **15** |

---


### C-02 — `GossipProtocol`: Anchor Gap Remediation

**Track.** Mesh & Transport | **Level.** Sovereign Auditor | **Module.** `KoreChain.Validators (transport)` | **Concept.** `GossipProtocol`

**Scenario.** An audit inspection reveals that 12 ``GossipProtocol`` records in ``KoreChain.Validators (transport)`` have `anchor_tx_id=null`. They were written but never anchored to KoreChain.

**Candidate brief.** You are the operator responsible. The audit team requests an explanation and a corrective action plan within 24 hours.

**Regulatory context.** NIST SP 800-77 Rev 1 (IPsec VPNs). Doctrinal pillar: *'Gossip discipline — rate, TTL, anti-amplification.'*.

**Model defence path.** (1) Identify the anchor failure window from the compaction logs. (2) Re-queue all 12 records for anchoring via the compaction service. (3) Escalate records older than 48 hours to Sovereign Auditor. (4) Write a corrective action plan: root cause, timeline, and controls. (5) Submit the plan to the Board of Examiners via the Academy Registrar.

**Panel brief — targeted questions.**

- What is the sovereign evidence SLO for ``GossipProtocol`` anchoring?
- Which doctrinal pillar is violated by un-anchored records?
- What is the difference between a `CASE_OPEN` and a `CASE_ELEVATED` in this context?

**Rubric.**

| Criterion | Marks |
|---|---:|
| Correct identification of the sovereign conflict or gap | 4 |
| Correct escalation procedure cited | 3 |
| Regulatory anchor correctly applied | 3 |
| Evidence artefacts correctly specified | 3 |
| Bond of Honour obligations addressed | 2 |
| **Total** | **15** |

---


### C-03 — `MTLSHandshake`: Corridor Onboarding Gate

**Track.** Mesh & Transport | **Level.** Sovereign Auditor | **Module.** `KoreBridge (mesh transport)` | **Concept.** `MTLSHandshake`

**Scenario.** A new corridor is being onboarded for the Mesh & Transport track. The ``MTLSHandshake`` configuration in ``KoreBridge (mesh transport)`` has not yet been ratified by the Corridor Chamber.

**Candidate brief.** You are the operator preparing the corridor onboarding. The ``MTLSHandshake`` configuration is staged but not ratified. A counterparty is requesting a test operation.

**Regulatory context.** RFC 9000 (QUIC) — transport-layer multiplexing. Doctrinal pillar: *'Peer scoring and eviction doctrine.'*.

**Model defence path.** (1) Refuse the test operation until the ``MTLSHandshake`` configuration is ratified. (2) Escalate the ratification request to the Corridor Chamber with a complete dossier. (3) The dossier must include: ``PeerScoreRubric`` configuration review, regulatory anchor mapping (RFC 9000 (QUIC) — transport-layer multiplexing), and a dry-run report from the sandbox environment. (4) Do not allow production-equivalent operations on an un-ratified corridor.

**Panel brief — targeted questions.**

- What is the difference between a staged and a ratified ``MTLSHandshake`` configuration?
- Which sovereign body ratifies corridor configurations?
- What evidence must the ratification dossier contain?

**Rubric.**

| Criterion | Marks |
|---|---:|
| Correct identification of the sovereign conflict or gap | 4 |
| Correct escalation procedure cited | 3 |
| Regulatory anchor correctly applied | 3 |
| Evidence artefacts correctly specified | 3 |
| Bond of Honour obligations addressed | 2 |
| **Total** | **15** |

---


### C-04 — `PeerScoreRubric`: Sequence Anomaly

**Track.** Mesh & Transport | **Level.** Sovereign Auditor | **Module.** `KoreMesh` | **Concept.** `PeerScoreRubric`

**Scenario.** A ``EvictionPolicy`` event is received from ``KoreChain.Validators (transport)`` that was not preceded by the expected ``PeerScoreRubric`` event from ``KoreMesh``. The sequence is out of order.

**Candidate brief.** You are on watch when the out-of-sequence event arrives. ``KoreChain.Validators (transport)`` has accepted the ``EvictionPolicy`` event. ``KoreMesh`` has no corresponding ``PeerScoreRubric`` record.

**Regulatory context.** ENISA guidelines on secure communications. Doctrinal pillar: *'NAT traversal and sovereign edge ingress.'*.

**Model defence path.** (1) Flag the ``EvictionPolicy`` record as `sequence_anomaly=true`. (2) Open a Sentinel case with the anomaly evidence. (3) Investigate ``KoreMesh`` logs for the missing ``PeerScoreRubric`` event. (4) If found, reconcile and close the case with a resolution record. (5) If not found, escalate to Sovereign Auditor; preserve both records.

**Panel brief — targeted questions.**

- Why must ``PeerScoreRubric`` precede ``EvictionPolicy`` in the sovereign state machine?
- What regulatory obligation (ENISA guidelines on secure communications) requires you to flag the anomaly?
- What is the retention period for the anomaly evidence?

**Rubric.**

| Criterion | Marks |
|---|---:|
| Correct identification of the sovereign conflict or gap | 4 |
| Correct escalation procedure cited | 3 |
| Regulatory anchor correctly applied | 3 |
| Evidence artefacts correctly specified | 3 |
| Bond of Honour obligations addressed | 2 |
| **Total** | **15** |

---


### C-05 — `EvictionPolicy`: Re-attestation Gap

**Track.** Mesh & Transport | **Level.** Sovereign Auditor | **Module.** `KoreChain.Validators (transport)` | **Concept.** `EvictionPolicy`

**Scenario.** A Sovereign Auditor inspection reveals that the ``EvictionPolicy`` rubric in ``KoreChain.Validators (transport)`` has not been re-attested for 26 months — two months past the 24-month renewal window.

**Candidate brief.** You are the operator responsible for the overdue re-attestation. The Sovereign Auditor has flagged the gap and is requesting immediate corrective action.

**Regulatory context.** ISO/IEC 27033 (Network security). Doctrinal pillar: *'Transport observability and sovereign routing metrics.'*.

**Model defence path.** (1) Acknowledge the gap in writing to the Sovereign Auditor. (2) Initiate the full 24-month re-attestation process for ``EvictionPolicy``. (3) Compile evidence of all operations on ``KoreChain.Validators (transport)`` during the gap period. (4) Submit a gap analysis report to the Board of Examiners. (5) Do not certify new ``EvictionPolicy`` operations until re-attestation is signed off.

**Panel brief — targeted questions.**

- What are the Bond of Honour consequences of operating on an expired ``EvictionPolicy`` re-attestation?
- Which regulatory anchor (ISO/IEC 27033 (Network security)) requires regular re-attestation?
- What is the minimum evidence required for a gap analysis report?

**Rubric.**

| Criterion | Marks |
|---|---:|
| Correct identification of the sovereign conflict or gap | 4 |
| Correct escalation procedure cited | 3 |
| Regulatory anchor correctly applied | 3 |
| Evidence artefacts correctly specified | 3 |
| Bond of Honour obligations addressed | 2 |
| **Total** | **15** |

---


### C-06 — `MeshTelemetry`: Evidence Chain Corruption

**Track.** Mesh & Transport | **Level.** Sovereign Auditor | **Module.** `KoreBridge (mesh transport)` | **Concept.** `MeshTelemetry`

**Scenario.** A ``MeshTelemetry`` evidence chain in ``KoreBridge (mesh transport)`` is found to have a hash mismatch at position 7 of an 18-record chain. The KoreChain anchor is valid but the local record is corrupted.

**Candidate brief.** You are the evidence custodian. The hash mismatch was detected during nightly reconciliation. The affected records are from three days ago.

**Regulatory context.** RFC 5246 / RFC 8446 (TLS 1.2 / 1.3). Doctrinal pillar: *'DDoS posture and throttled ingress via KorePulse signals.'*.

**Model defence path.** (1) Isolate the affected records immediately; flag as `evidence_suspect=true`. (2) Open a Sentinel `CASE_ELEVATED` with the hash mismatch evidence. (3) Retrieve the canonical record from the KoreChain anchor via the proof service. (4) Replace the corrupted local record with the chain-recovered version after Sovereign Auditor sign-off. (5) Document the chain of custody for the replacement and anchor the corrective record.

**Panel brief — targeted questions.**

- How does the KoreChain anchor establish the canonical version of a corrupted record?
- What regulatory obligation (RFC 5246 / RFC 8446 (TLS 1.2 / 1.3)) applies to evidence chain integrity?
- Can an evidence chain with a known corruption gap satisfy a Board inspection?

**Rubric.**

| Criterion | Marks |
|---|---:|
| Correct identification of the sovereign conflict or gap | 4 |
| Correct escalation procedure cited | 3 |
| Regulatory anchor correctly applied | 3 |
| Evidence artefacts correctly specified | 3 |
| Bond of Honour obligations addressed | 2 |
| **Total** | **15** |

---


### C-07 — `RouteTable`: Regulatory Escalation

**Track.** Mesh & Transport | **Level.** Sovereign Auditor | **Module.** `KoreMesh` | **Concept.** `RouteTable`

**Scenario.** A regulator requests a full audit trail of all ``RouteTable`` operations on corridor `mesh-transport` for the past 18 months. The request window is 72 hours.

**Candidate brief.** You are the compliance officer responsible for responding to the regulator. The ``KoreMesh`` audit trail has 14,200 records covering the period.

**Regulatory context.** NIST SP 800-77 Rev 1 (IPsec VPNs). Doctrinal pillar: *'Evidence must survive Board, regulator, and sovereign-auditor scrutiny.'*.

**Model defence path.** (1) Confirm scope with the regulator: which ``RouteTable`` operation types and which personas. (2) Extract the canonical audit trail from ``KoreMesh`` using the evidence retrieval API. (3) Verify each record has a valid `anchor_tx_id` before including it in the response. (4) Package the response as a signed bundle with a custodian attestation. (5) Deliver within 72 hours; retain a copy for seven years.

**Panel brief — targeted questions.**

- Which API endpoint produces the canonical audit trail extract?
- What regulatory anchor (NIST SP 800-77 Rev 1 (IPsec VPNs)) governs the regulator's request?
- What happens if some records in the audit trail have `anchor_pending=true`?

**Rubric.**

| Criterion | Marks |
|---|---:|
| Correct identification of the sovereign conflict or gap | 4 |
| Correct escalation procedure cited | 3 |
| Regulatory anchor correctly applied | 3 |
| Evidence artefacts correctly specified | 3 |
| Bond of Honour obligations addressed | 2 |
| **Total** | **15** |

---


### C-08 — `IngressThrottle`: Sovereign Intervention Request

**Track.** Mesh & Transport | **Level.** Sovereign Auditor | **Module.** `KoreChain.Validators (transport)` | **Concept.** `IngressThrottle`

**Scenario.** A ``IngressThrottle`` operation in ``KoreChain.Validators (transport)`` has entered `state_code=5` (STUCK) due to a counterparty timeout. The operation cannot be automatically resolved.

**Candidate brief.** You are the operator. The stuck operation is blocking corridor settlement. A Sovereign Intervention request has been raised.

**Regulatory context.** RFC 9000 (QUIC) — transport-layer multiplexing. Doctrinal pillar: *'Libp2p / gRPC hybrid transport with mTLS.'*.

**Model defence path.** (1) Prepare the Sovereign Intervention dossier: stuck record, timeline, counterparty correspondence, and evidence of the original operation. (2) Submit the dossier to the Board of Reliability (3-of-5 quorum required). (3) Await quorum sign-off; do not act unilaterally. (4) Execute the intervention only after quorum and witness committee sign-off. (5) Anchor the intervention record on KoreChain; notify the regulator under RFC 9000 (QUIC) — transport-layer multiplexing.

**Panel brief — targeted questions.**

- What is the minimum quorum for a Sovereign Intervention on ``IngressThrottle``?
- What regulatory obligation (RFC 9000 (QUIC) — transport-layer multiplexing) applies to a sovereign intervention?
- What is the retention period for the intervention dossier?

**Rubric.**

| Criterion | Marks |
|---|---:|
| Correct identification of the sovereign conflict or gap | 4 |
| Correct escalation procedure cited | 3 |
| Regulatory anchor correctly applied | 3 |
| Evidence artefacts correctly specified | 3 |
| Bond of Honour obligations addressed | 2 |
| **Total** | **15** |

---


### C-09 — `DDoSShield`: Cross-Module Atomicity Failure

**Track.** Mesh & Transport | **Level.** Sovereign Auditor | **Module.** `KoreBridge (mesh transport)` | **Concept.** `DDoSShield`

**Scenario.** A cross-module operation requires ``DDoSShield`` in ``KoreBridge (mesh transport)`` and ``TransportAttestation`` in ``KoreMesh`` to complete atomically. ``KoreBridge (mesh transport)`` succeeds; ``KoreMesh`` rejects with `reason=validation_gap`.

**Candidate brief.** You are the operator. The composite operation is now in a split state: one leg accepted, one leg rejected.

**Regulatory context.** ENISA guidelines on secure communications. Doctrinal pillar: *'Gossip discipline — rate, TTL, anti-amplification.'*.

**Model defence path.** (1) Flag the ``DDoSShield`` record as `cross_module_anomaly=true`. (2) Open an incident dossier citing both records. (3) Do not release any downstream evidence from the accepted leg. (4) Investigate ``KoreMesh`` rejection reason and resolve the validation gap. (5) If the gap cannot be resolved within the SLO, invoke the rollback path and anchor both the attempt record and the rollback record on KoreChain.

**Panel brief — targeted questions.**

- Why is the accepted leg of a split state not usable as sovereign evidence?
- What regulatory anchor (ENISA guidelines on secure communications) requires cross-module atomicity?
- How does the rollback path differ from the Sovereign Intervention path?

**Rubric.**

| Criterion | Marks |
|---|---:|
| Correct identification of the sovereign conflict or gap | 4 |
| Correct escalation procedure cited | 3 |
| Regulatory anchor correctly applied | 3 |
| Evidence artefacts correctly specified | 3 |
| Bond of Honour obligations addressed | 2 |
| **Total** | **15** |

---


### C-10 — `TransportAttestation`: Quorum Dispute

**Track.** Mesh & Transport | **Level.** Sovereign Auditor | **Module.** `KoreMesh` | **Concept.** `TransportAttestation`

**Scenario.** The Mesh & Transport track's witness committee cannot reach quorum: two of five witnesses are offline. A ``TransportAttestation`` operation awaiting witness attestation has been pending for 45 minutes.

**Candidate brief.** You are the senior operator on duty. The ``TransportAttestation`` operation cannot complete without witness committee attestation. The corridor SLO is 60 minutes.

**Regulatory context.** ISO/IEC 27033 (Network security). Doctrinal pillar: *'Peer scoring and eviction doctrine.'*.

**Model defence path.** (1) Notify the Sovereign Auditor of the quorum gap immediately. (2) Do not force the operation through without attestation. (3) Contact the offline witnesses through the emergency contact protocol. (4) If quorum cannot be reached within the SLO, invoke the corridor suspension protocol. (5) Document the quorum gap, the notifications, and the suspension in the incident dossier; anchor on KoreChain; notify the regulator under ISO/IEC 27033 (Network security).

**Panel brief — targeted questions.**

- What is the minimum quorum size for the Mesh & Transport witness committee?
- What regulatory obligation (ISO/IEC 27033 (Network security)) applies when a quorum gap suspends operations?
- What is the difference between a corridor suspension and a Sovereign Intervention?

**Rubric.**

| Criterion | Marks |
|---|---:|
| Correct identification of the sovereign conflict or gap | 4 |
| Correct escalation procedure cited | 3 |
| Regulatory anchor correctly applied | 3 |
| Evidence artefacts correctly specified | 3 |
| Bond of Honour obligations addressed | 2 |
| **Total** | **15** |

---



## 5. Self-Study Cases (C-11 — C-20)

### C-11 — Self-Study: `NATTraversalKit` in `KoreChain.Validators (transport)`

**Scenario brief.** A `NATTraversalKit` operation in `KoreChain.Validators (transport)` enters an unexpected state.  The regulatory anchor is *RFC 5246 / RFC 8446 (TLS 1.2 / 1.3)*.  The applicable pillar is *'NAT traversal and sovereign edge ingress.'*.

**Self-study tasks.**

1. Identify what evidence the operator must produce.
2. Explain the escalation path to Sovereign Auditor.
3. Draft a corrective action plan outline.
4. State the retention period for all evidence produced.

*Model solution notes are available from faculty on request; self-study cases are not graded but may be discussed in the viva.*


### C-12 — Self-Study: `QuicMultiplexer` in `KoreBridge (mesh transport)`

**Scenario brief.** A `QuicMultiplexer` operation in `KoreBridge (mesh transport)` enters an unexpected state.  The regulatory anchor is *NIST SP 800-77 Rev 1 (IPsec VPNs)*.  The applicable pillar is *'Transport observability and sovereign routing metrics.'*.

**Self-study tasks.**

1. Identify what evidence the operator must produce.
2. Explain the escalation path to Sovereign Auditor.
3. Draft a corrective action plan outline.
4. State the retention period for all evidence produced.

*Model solution notes are available from faculty on request; self-study cases are not graded but may be discussed in the viva.*


### C-13 — Self-Study: `SessionResumptionCache` in `KoreMesh`

**Scenario brief.** A `SessionResumptionCache` operation in `KoreMesh` enters an unexpected state.  The regulatory anchor is *RFC 9000 (QUIC) — transport-layer multiplexing*.  The applicable pillar is *'DDoS posture and throttled ingress via KorePulse signals.'*.

**Self-study tasks.**

1. Identify what evidence the operator must produce.
2. Explain the escalation path to Sovereign Auditor.
3. Draft a corrective action plan outline.
4. State the retention period for all evidence produced.

*Model solution notes are available from faculty on request; self-study cases are not graded but may be discussed in the viva.*


### C-14 — Self-Study: `MeshForensicsKit` in `KoreChain.Validators (transport)`

**Scenario brief.** A `MeshForensicsKit` operation in `KoreChain.Validators (transport)` enters an unexpected state.  The regulatory anchor is *ENISA guidelines on secure communications*.  The applicable pillar is *'Evidence must survive Board, regulator, and sovereign-auditor scrutiny.'*.

**Self-study tasks.**

1. Identify what evidence the operator must produce.
2. Explain the escalation path to Sovereign Auditor.
3. Draft a corrective action plan outline.
4. State the retention period for all evidence produced.

*Model solution notes are available from faculty on request; self-study cases are not graded but may be discussed in the viva.*


### C-15 — Self-Study: `CorridorSdn` in `KoreBridge (mesh transport)`

**Scenario brief.** A `CorridorSdn` operation in `KoreBridge (mesh transport)` enters an unexpected state.  The regulatory anchor is *ISO/IEC 27033 (Network security)*.  The applicable pillar is *'Libp2p / gRPC hybrid transport with mTLS.'*.

**Self-study tasks.**

1. Identify what evidence the operator must produce.
2. Explain the escalation path to Sovereign Auditor.
3. Draft a corrective action plan outline.
4. State the retention period for all evidence produced.

*Model solution notes are available from faculty on request; self-study cases are not graded but may be discussed in the viva.*


### C-16 — Self-Study: `PeerGraph` in `KoreMesh`

**Scenario brief.** A `PeerGraph` operation in `KoreMesh` enters an unexpected state.  The regulatory anchor is *RFC 5246 / RFC 8446 (TLS 1.2 / 1.3)*.  The applicable pillar is *'Gossip discipline — rate, TTL, anti-amplification.'*.

**Self-study tasks.**

1. Identify what evidence the operator must produce.
2. Explain the escalation path to Sovereign Auditor.
3. Draft a corrective action plan outline.
4. State the retention period for all evidence produced.

*Model solution notes are available from faculty on request; self-study cases are not graded but may be discussed in the viva.*


### C-17 — Self-Study: `GossipProtocol` in `KoreChain.Validators (transport)`

**Scenario brief.** A `GossipProtocol` operation in `KoreChain.Validators (transport)` enters an unexpected state.  The regulatory anchor is *NIST SP 800-77 Rev 1 (IPsec VPNs)*.  The applicable pillar is *'Peer scoring and eviction doctrine.'*.

**Self-study tasks.**

1. Identify what evidence the operator must produce.
2. Explain the escalation path to Sovereign Auditor.
3. Draft a corrective action plan outline.
4. State the retention period for all evidence produced.

*Model solution notes are available from faculty on request; self-study cases are not graded but may be discussed in the viva.*


### C-18 — Self-Study: `MTLSHandshake` in `KoreBridge (mesh transport)`

**Scenario brief.** A `MTLSHandshake` operation in `KoreBridge (mesh transport)` enters an unexpected state.  The regulatory anchor is *RFC 9000 (QUIC) — transport-layer multiplexing*.  The applicable pillar is *'NAT traversal and sovereign edge ingress.'*.

**Self-study tasks.**

1. Identify what evidence the operator must produce.
2. Explain the escalation path to Sovereign Auditor.
3. Draft a corrective action plan outline.
4. State the retention period for all evidence produced.

*Model solution notes are available from faculty on request; self-study cases are not graded but may be discussed in the viva.*


### C-19 — Self-Study: `PeerScoreRubric` in `KoreMesh`

**Scenario brief.** A `PeerScoreRubric` operation in `KoreMesh` enters an unexpected state.  The regulatory anchor is *ENISA guidelines on secure communications*.  The applicable pillar is *'Transport observability and sovereign routing metrics.'*.

**Self-study tasks.**

1. Identify what evidence the operator must produce.
2. Explain the escalation path to Sovereign Auditor.
3. Draft a corrective action plan outline.
4. State the retention period for all evidence produced.

*Model solution notes are available from faculty on request; self-study cases are not graded but may be discussed in the viva.*


### C-20 — Self-Study: `EvictionPolicy` in `KoreChain.Validators (transport)`

**Scenario brief.** A `EvictionPolicy` operation in `KoreChain.Validators (transport)` enters an unexpected state.  The regulatory anchor is *ISO/IEC 27033 (Network security)*.  The applicable pillar is *'DDoS posture and throttled ingress via KorePulse signals.'*.

**Self-study tasks.**

1. Identify what evidence the operator must produce.
2. Explain the escalation path to Sovereign Auditor.
3. Draft a corrective action plan outline.
4. State the retention period for all evidence produced.

*Model solution notes are available from faculty on request; self-study cases are not graded but may be discussed in the viva.*



## 6. Assessment Rubric

| Criterion | Weight |
|---|---:|
| Doctrinal accuracy | 25% |
| Evidence discipline | 25% |
| Regulatory anchoring | 20% |
| Escalation procedure | 15% |
| Bond of Honour posture | 15% |

Viva sessions are 20–30 minutes per candidate.  Two panel members minimum.  Written notes are prohibited during the viva; the candidate speaks from sovereign understanding.

## 7. Closing Statement

The case scenarios in this casebook are not thought experiments — they are production-faithful representations of the situations Mesh & Transport operators encounter. The candidate who defends them well is the candidate who has internalised the sovereign doctrine of the track, not merely studied for an examination.

*End of case defence scenarios.*
