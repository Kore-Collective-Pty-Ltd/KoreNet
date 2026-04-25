# KoreChain-DLT — Mesh & Transport — Sovereign Auditor (KN-SA-DLT-MT) — Mock Examination

## 1. Abstract

This mock examination is the sovereign institutional rehearsal of the written assessment component of the Sovereign Auditor credential (`KN-SA-DLT-MT`). It carries the same structural weight as the live sitting: four sections (A, B, C, D), 200 marks, three hours, closed-book. Candidates sit the mock under invigilated conditions in the final week; the mark contributes to formative feedback only — not to the credential result.

## 2. Sovereign Pillars

1. Libp2p / gRPC hybrid transport with mTLS.
2. Gossip discipline — rate, TTL, anti-amplification.
3. Peer scoring and eviction doctrine.
4. NAT traversal and sovereign edge ingress.
5. Transport observability and sovereign routing metrics.
6. DDoS posture and throttled ingress via KorePulse signals.
7. Evidence must survive Board, regulator, and sovereign-auditor scrutiny.

## 3. Examination Instructions

### 3.1 Sitting rules

- Closed-book.  No electronic devices except the Academy-issued workstation in review mode.
- Individual sitting under invigilator supervision.
- Candidate identifies themselves with KoreID persona certificate.
- Handwritten or typed answers on Academy-issued materials only.
- The sitting is under Bond of Honour; any infraction is escalated immediately.

### 3.2 Mark allocation

| Section | Weight | Marks |
|---|---:|---:|
| A — Short-answer | 30% | 60 |
| B — Scenario | 35% | 70 |
| C — Artefact inspection | 15% | 30 |
| D — Doctrinal essay | 20% | 40 |
| **Total** | **100%** | **200** |

### 3.3 Thresholds

- Pass: 150 of 200 (75%).
- Distinction: 180 of 200 (90%).
- Section B gate: 35 of 70 (50%) minimum regardless of aggregate.

### 3.4 Time guidance

- Section A: 50 minutes.
- Section B: 70 minutes.
- Section C: 30 minutes.
- Section D: 30 minutes.

## 4. Section A — Short-Answer Questions (60 marks)

Twenty questions; each carries 3 marks. Answers are 3–6 sentences; model answers cite subsystems, enums, or regulatory anchors.

### A.01 — Define `PeerGraph` and explain its role in `KoreMesh`.

*Model answer (3 marks).* `PeerGraph`: Live graph of peers with scores and liveness signals.  Within `KoreMesh` it satisfies the pillar *'Libp2p / gRPC hybrid transport with mTLS.'*.  The candidate must name the subsystem, state the purpose, and explain the consequence of its absence.


### A.02 — What sovereign action results from a `GossipProtocol` failure in `KoreChain.Validators (transport)`?

*Model answer (3 marks).* A `GossipProtocol` failure in `KoreChain.Validators (transport)` results in fail-closed rejection at the gateway, a Sentinel `CASE_OPEN` on the persona, and a logged attempt record at `state_code=0` (REJECTED).  The operator escalates per the sovereign runbook.


### A.03 — Which regulatory anchor governs `MTLSHandshake` operations?

*Model answer (3 marks).* `MTLSHandshake` operations are governed by RFC 9000 (QUIC) — transport-layer multiplexing.  Candidates must know what evidence this anchor requires and its minimum retention period.


### A.04 — What doctrinal pillar does `PeerScoreRubric` satisfy?

*Model answer (3 marks).* `PeerScoreRubric` satisfies the pillar: *'NAT traversal and sovereign edge ingress.'*.  It does this by normalised rubric composing latency, drop, and honesty.  The pillar is tested in Section D.


### A.05 — Describe the evidence artefact produced by a successful `EvictionPolicy` operation.

*Model answer (3 marks).* A successful `EvictionPolicy` operation produces a signed record with: (1) `evictionpolicy_id` (UUIDv4), (2) `corridor_ref`, (3) `state_code=1` (ACCEPTED), (4) `anchor_tx_id` populated within the SLO, (5) `recorded_at` timestamp.  Retained seven years under sovereign doctrine.


### A.06 — Define `MeshTelemetry` and explain its role in `KoreBridge (mesh transport)`.

*Model answer (3 marks).* `MeshTelemetry`: Telemetry on fanout, latency, and delivery guarantees.  Within `KoreBridge (mesh transport)` it satisfies the pillar *'DDoS posture and throttled ingress via KorePulse signals.'*.  The candidate must name the subsystem, state the purpose, and explain the consequence of its absence.


### A.07 — What sovereign action results from a `RouteTable` failure in `KoreMesh`?

*Model answer (3 marks).* A `RouteTable` failure in `KoreMesh` results in fail-closed rejection at the gateway, a Sentinel `CASE_OPEN` on the persona, and a logged attempt record at `state_code=0` (REJECTED).  The operator escalates per the sovereign runbook.


### A.08 — Which regulatory anchor governs `IngressThrottle` operations?

*Model answer (3 marks).* `IngressThrottle` operations are governed by RFC 9000 (QUIC) — transport-layer multiplexing.  Candidates must know what evidence this anchor requires and its minimum retention period.


### A.09 — What doctrinal pillar does `DDoSShield` satisfy?

*Model answer (3 marks).* `DDoSShield` satisfies the pillar: *'Gossip discipline — rate, TTL, anti-amplification.'*.  It does this by rate-limiting ingress protection with cryptographic hashing.  The pillar is tested in Section D.


### A.10 — Describe the evidence artefact produced by a successful `TransportAttestation` operation.

*Model answer (3 marks).* A successful `TransportAttestation` operation produces a signed record with: (1) `transportattestation_id` (UUIDv4), (2) `corridor_ref`, (3) `state_code=1` (ACCEPTED), (4) `anchor_tx_id` populated within the SLO, (5) `recorded_at` timestamp.  Retained seven years under sovereign doctrine.


### A.11 — Define `NATTraversalKit` and explain its role in `KoreChain.Validators (transport)`.

*Model answer (3 marks).* `NATTraversalKit`: STUN/TURN-style kit for sovereign edge ingress.  Within `KoreChain.Validators (transport)` it satisfies the pillar *'NAT traversal and sovereign edge ingress.'*.  The candidate must name the subsystem, state the purpose, and explain the consequence of its absence.


### A.12 — What sovereign action results from a `QuicMultiplexer` failure in `KoreBridge (mesh transport)`?

*Model answer (3 marks).* A `QuicMultiplexer` failure in `KoreBridge (mesh transport)` results in fail-closed rejection at the gateway, a Sentinel `CASE_OPEN` on the persona, and a logged attempt record at `state_code=0` (REJECTED).  The operator escalates per the sovereign runbook.


### A.13 — Which regulatory anchor governs `SessionResumptionCache` operations?

*Model answer (3 marks).* `SessionResumptionCache` operations are governed by RFC 9000 (QUIC) — transport-layer multiplexing.  Candidates must know what evidence this anchor requires and its minimum retention period.


### A.14 — What doctrinal pillar does `MeshForensicsKit` satisfy?

*Model answer (3 marks).* `MeshForensicsKit` satisfies the pillar: *'Evidence must survive Board, regulator, and sovereign-auditor scrutiny'*.  It does this by forensic toolkit reconstructing mesh state from traces.  The pillar is tested in Section D.


### A.15 — Describe the evidence artefact produced by a successful `CorridorSdn` operation.

*Model answer (3 marks).* A successful `CorridorSdn` operation produces a signed record with: (1) `corridorsdn_id` (UUIDv4), (2) `corridor_ref`, (3) `state_code=1` (ACCEPTED), (4) `anchor_tx_id` populated within the SLO, (5) `recorded_at` timestamp.  Retained seven years under sovereign doctrine.


### A.16 — Define `PeerGraph` and explain its role in `KoreMesh`.

*Model answer (3 marks).* `PeerGraph`: Live graph of peers with scores and liveness signals.  Within `KoreMesh` it satisfies the pillar *'Gossip discipline — rate, TTL, anti-amplification.'*.  The candidate must name the subsystem, state the purpose, and explain the consequence of its absence.


### A.17 — What sovereign action results from a `GossipProtocol` failure in `KoreChain.Validators (transport)`?

*Model answer (3 marks).* A `GossipProtocol` failure in `KoreChain.Validators (transport)` results in fail-closed rejection at the gateway, a Sentinel `CASE_OPEN` on the persona, and a logged attempt record at `state_code=0` (REJECTED).  The operator escalates per the sovereign runbook.


### A.18 — Which regulatory anchor governs `MTLSHandshake` operations?

*Model answer (3 marks).* `MTLSHandshake` operations are governed by RFC 9000 (QUIC) — transport-layer multiplexing.  Candidates must know what evidence this anchor requires and its minimum retention period.


### A.19 — What doctrinal pillar does `PeerScoreRubric` satisfy?

*Model answer (3 marks).* `PeerScoreRubric` satisfies the pillar: *'Transport observability and sovereign routing metrics.'*.  It does this by normalised rubric composing latency, drop, and honesty.  The pillar is tested in Section D.


### A.20 — Describe the evidence artefact produced by a successful `EvictionPolicy` operation.

*Model answer (3 marks).* A successful `EvictionPolicy` operation produces a signed record with: (1) `evictionpolicy_id` (UUIDv4), (2) `corridor_ref`, (3) `state_code=1` (ACCEPTED), (4) `anchor_tx_id` populated within the SLO, (5) `recorded_at` timestamp.  Retained seven years under sovereign doctrine.



## 5. Section B — Scenario Questions (70 marks)

Three scenarios with sub-questions. The candidate demonstrates sovereign analysis, not factual recall alone.

### B.01 — Scenario 1 (24 marks)

**Scenario.** A production operator submits a signed `PeerScoreRubric` envelope to `KoreMesh`. The gateway accepts the LICK signature. `KoreMesh` processes the request. Three seconds later, `KoreChain.Validators (transport)` emits a `EvictionPolicy` event that contradicts the accepted state. Sentinel opens a `CASE_ELEVATED` on the operator persona.

**Sub-question B.01.1 (8 marks).** Identify the doctrinal conflict. Which two sovereign pillars are in tension? How does the operator resolve the conflict under the sovereign runbook?

*Model answer.* The conflict is between the pillar *'Libp2p / gRPC hybrid transport with mTLS.'* and the pillar *'Gossip discipline — rate, TTL, anti-amplification.'*. The operator halts the operation, opens an incident dossier, escalates to the Sovereign Auditor, and does not release any downstream evidence until the conflict is resolved. The resolution must be witnessed and anchored on KoreChain.

**Sub-question B.01.2 (8 marks).** What evidence artefacts must the operator produce for the Board of Examiners?

*Model answer.* The operator must produce: (1) the original `PeerScoreRubric` record with its anchor transaction; (2) the `EvictionPolicy` event record; (3) the Sentinel case dossier; (4) the incident resolution narrative signed by a Sovereign Auditor; (5) the KoreChain anchor of the resolution. All artefacts are retained for seven years under sovereign doctrine.

**Sub-question B.01.3 (8 marks).** Which regulatory anchors apply? What is the retention period for each artefact?

*Model answer.* The applicable anchors are: *RFC 5246 / RFC 8446 (TLS 1.2 / 1.3)* and *NIST SP 800-77 Rev 1 (IPsec VPNs)*. Under *RFC 5246 / RFC 8446 (TLS 1.2 / 1.3)*, all operational records are retained for the period specified by the standard (minimum seven years under Kore Nation sovereign doctrine). Under Bond of Honour, any matter that enters Bond Court adjudication is retained indefinitely until the matter is closed.


### B.02 — Scenario 2 (24 marks)

**Scenario.** A production operator submits a signed `RouteTable` envelope to `KoreChain.Validators (transport)`. The gateway accepts the LICK signature. `KoreChain.Validators (transport)` processes the request. Three seconds later, `KoreBridge (mesh transport)` emits a `IngressThrottle` event that contradicts the accepted state. Sentinel opens a `CASE_ELEVATED` on the operator persona.

**Sub-question B.02.1 (8 marks).** Identify the doctrinal conflict. Which two sovereign pillars are in tension? How does the operator resolve the conflict under the sovereign runbook?

*Model answer.* The conflict is between the pillar *'Gossip discipline — rate, TTL, anti-amplification.'* and the pillar *'Peer scoring and eviction doctrine.'*. The operator halts the operation, opens an incident dossier, escalates to the Sovereign Auditor, and does not release any downstream evidence until the conflict is resolved. The resolution must be witnessed and anchored on KoreChain.

**Sub-question B.02.2 (8 marks).** What evidence artefacts must the operator produce for the Board of Examiners?

*Model answer.* The operator must produce: (1) the original `RouteTable` record with its anchor transaction; (2) the `IngressThrottle` event record; (3) the Sentinel case dossier; (4) the incident resolution narrative signed by a Sovereign Auditor; (5) the KoreChain anchor of the resolution. All artefacts are retained for seven years under sovereign doctrine.

**Sub-question B.02.3 (8 marks).** Which regulatory anchors apply? What is the retention period for each artefact?

*Model answer.* The applicable anchors are: *NIST SP 800-77 Rev 1 (IPsec VPNs)* and *RFC 9000 (QUIC) — transport-layer multiplexing*. Under *NIST SP 800-77 Rev 1 (IPsec VPNs)*, all operational records are retained for the period specified by the standard (minimum seven years under Kore Nation sovereign doctrine). Under Bond of Honour, any matter that enters Bond Court adjudication is retained indefinitely until the matter is closed.


### B.03 — Scenario 3 (24 marks)

**Scenario.** A production operator submits a signed `TransportAttestation` envelope to `KoreBridge (mesh transport)`. The gateway accepts the LICK signature. `KoreBridge (mesh transport)` processes the request. Three seconds later, `KoreMesh` emits a `NATTraversalKit` event that contradicts the accepted state. Sentinel opens a `CASE_ELEVATED` on the operator persona.

**Sub-question B.03.1 (8 marks).** Identify the doctrinal conflict. Which two sovereign pillars are in tension? How does the operator resolve the conflict under the sovereign runbook?

*Model answer.* The conflict is between the pillar *'Peer scoring and eviction doctrine.'* and the pillar *'NAT traversal and sovereign edge ingress.'*. The operator halts the operation, opens an incident dossier, escalates to the Sovereign Auditor, and does not release any downstream evidence until the conflict is resolved. The resolution must be witnessed and anchored on KoreChain.

**Sub-question B.03.2 (8 marks).** What evidence artefacts must the operator produce for the Board of Examiners?

*Model answer.* The operator must produce: (1) the original `TransportAttestation` record with its anchor transaction; (2) the `NATTraversalKit` event record; (3) the Sentinel case dossier; (4) the incident resolution narrative signed by a Sovereign Auditor; (5) the KoreChain anchor of the resolution. All artefacts are retained for seven years under sovereign doctrine.

**Sub-question B.03.3 (8 marks).** Which regulatory anchors apply? What is the retention period for each artefact?

*Model answer.* The applicable anchors are: *RFC 9000 (QUIC) — transport-layer multiplexing* and *ENISA guidelines on secure communications*. Under *RFC 9000 (QUIC) — transport-layer multiplexing*, all operational records are retained for the period specified by the standard (minimum seven years under Kore Nation sovereign doctrine). Under Bond of Honour, any matter that enters Bond Court adjudication is retained indefinitely until the matter is closed.



## 6. Section C — Artefact Inspection (30 marks)

Three artefacts for inspection. Each requires identification of compliance concerns and a corrective action.

### C.01 — `PeerGraph` artefact inspection (10 marks)

**Artefact extract (synthetic, examination purposes).**

```json
{
  "peergraph_id": "550e8400-e29b-41d4-a716-446655440001",
  "corridor_ref": "corridor:production:mesh-transport-sa",
  "persona_ref": "persona:kn:prod:mesh-transport:operator-007",
  "state_code": 1,
  "evidence_ref": "anchor:korechain:root:2024-01-15T14:22:00Z:0x0007",
  "anchor_tx_id": null,
  "anchor_pending": true,
  "recorded_at": "2024-01-15T14:22:05.123Z"
}
```

**Question C.01.1 (4 marks).** Identify two compliance concerns with this artefact. Cite the doctrinal basis for each.

*Model answer.* (1) `anchor_tx_id` is `null` and `anchor_pending` is `true` — the record has not been anchored on KoreChain within the sovereign evidence SLO. This violates the pillar *'Libp2p / gRPC hybrid transport with mTLS.'*. (2) The `state_code` of 1 requires verification against the canonical enum for `PeerGraph` in `KoreMesh`. The candidate must state the SLO (90 seconds for write operations) and the anchor failure escalation procedure.

**Question C.01.2 (6 marks).** Draft the corrective action the Board of Examiners would require.

*Model answer.* The corrective action is: (1) Re-submit the `PeerGraph` record to the anchor queue within 15 minutes of detection. (2) If the anchor fails three times, open `CASE_ELEVATED` and engage a Sovereign Auditor. (3) Submit a written narrative explaining the gap to the Board within 24 hours. (4) The corrected record with `anchor_tx_id` populated is the mandatory evidence artefact. (5) The gap record and the corrected record are both retained for seven years alongside the corrective action narrative.


### C.02 — `EvictionPolicy` artefact inspection (10 marks)

**Artefact extract (synthetic, examination purposes).**

```json
{
  "evictionpoli_id": "550e8400-e29b-41d4-a716-446655440002",
  "corridor_ref": "corridor:production:mesh-transport-sa",
  "persona_ref": "persona:kn:prod:mesh-transport:operator-007",
  "state_code": 2,
  "evidence_ref": "anchor:korechain:root:2024-01-15T14:22:00Z:0x000e",
  "anchor_tx_id": null,
  "anchor_pending": true,
  "recorded_at": "2024-01-15T14:22:05.123Z"
}
```

**Question C.02.1 (4 marks).** Identify two compliance concerns with this artefact. Cite the doctrinal basis for each.

*Model answer.* (1) `anchor_tx_id` is `null` and `anchor_pending` is `true` — the record has not been anchored on KoreChain within the sovereign evidence SLO. This violates the pillar *'Gossip discipline — rate, TTL, anti-amplification.'*. (2) The `state_code` of 2 requires verification against the canonical enum for `EvictionPolicy` in `KoreChain.Validators (transport)`. The candidate must state the SLO (90 seconds for write operations) and the anchor failure escalation procedure.

**Question C.02.2 (6 marks).** Draft the corrective action the Board of Examiners would require.

*Model answer.* The corrective action is: (1) Re-submit the `EvictionPolicy` record to the anchor queue within 15 minutes of detection. (2) If the anchor fails three times, open `CASE_ELEVATED` and engage a Sovereign Auditor. (3) Submit a written narrative explaining the gap to the Board within 24 hours. (4) The corrected record with `anchor_tx_id` populated is the mandatory evidence artefact. (5) The gap record and the corrected record are both retained for seven years alongside the corrective action narrative.


### C.03 — `DDoSShield` artefact inspection (10 marks)

**Artefact extract (synthetic, examination purposes).**

```json
{
  "ddosshield_id": "550e8400-e29b-41d4-a716-446655440003",
  "corridor_ref": "corridor:production:mesh-transport-sa",
  "persona_ref": "persona:kn:prod:mesh-transport:operator-007",
  "state_code": 3,
  "evidence_ref": "anchor:korechain:root:2024-01-15T14:22:00Z:0x0015",
  "anchor_tx_id": null,
  "anchor_pending": true,
  "recorded_at": "2024-01-15T14:22:05.123Z"
}
```

**Question C.03.1 (4 marks).** Identify two compliance concerns with this artefact. Cite the doctrinal basis for each.

*Model answer.* (1) `anchor_tx_id` is `null` and `anchor_pending` is `true` — the record has not been anchored on KoreChain within the sovereign evidence SLO. This violates the pillar *'Peer scoring and eviction doctrine.'*. (2) The `state_code` of 3 requires verification against the canonical enum for `DDoSShield` in `KoreBridge (mesh transport)`. The candidate must state the SLO (90 seconds for write operations) and the anchor failure escalation procedure.

**Question C.03.2 (6 marks).** Draft the corrective action the Board of Examiners would require.

*Model answer.* The corrective action is: (1) Re-submit the `DDoSShield` record to the anchor queue within 15 minutes of detection. (2) If the anchor fails three times, open `CASE_ELEVATED` and engage a Sovereign Auditor. (3) Submit a written narrative explaining the gap to the Board within 24 hours. (4) The corrected record with `anchor_tx_id` populated is the mandatory evidence artefact. (5) The gap record and the corrected record are both retained for seven years alongside the corrective action narrative.



## 7. Section D — Doctrinal Essay (40 marks)

### D.01 — Doctrinal essay (40 marks)

**Essay question.** Describe the doctrinal posture of the Kore Nation with respect to the Mesh & Transport track. Your essay must:

1. State and defend each of the eight sovereign pillars for the track.
2. Explain how `PeerGraph` and `GossipProtocol` interact to produce sovereign evidence.
3. Identify the regulatory anchors that apply and explain the Kore Nation's compliance posture.
4. Describe a failure scenario in `KoreMesh` and explain how the sovereign posture guards against it.
5. Explain what the Bond of Honour requires of a holder of this credential.

*Word limit.* 1,200 words (written examination) or equivalent depth in structured-answer format.

**Mark scheme.**

| Component | Marks |
|---|---:|
| Sovereign pillars — stated and defended | 10 |
| `PeerGraph`/`GossipProtocol` interaction explained | 8 |
| Regulatory anchors applied correctly | 8 |
| Failure scenario analysis | 8 |
| Bond of Honour requirements | 6 |
| **Total** | **40** |

*Distinction signal.* A distinction answer cites production-faithful evidence handling, names real enum values, and makes a self-consistent argument about why the sovereign posture is necessary — not merely describing it. Pass threshold: 150 of 200. Distinction threshold: 180 of 200.


## 8. Feedback and Closing Statement

Candidates receive written feedback on the mock within five working days. Feedback addresses: conceptual gaps, evidence discipline, regulatory anchoring, and examination prose standard. Candidates who pass the mock are on track for the live sitting. Candidates who do not pass are directed to handbook re-reading and additional lab exercises before the live sitting.

*End of mock examination.*
