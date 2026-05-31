# KoreChain-DLT — Mesh & Transport — Practitioner (KN-P-DLT-MT) — Student Handbook

## 1. Abstract

This student handbook is the sovereign institutional textbook for the KoreChain-DLT Mesh & Transport Practitioner credential (`KN-P-DLT-MT`). It is authored from the production codebase and sovereign operating doctrine of the Kore Nation. The handbook carries candidates from prerequisite literacy to doctrinal and practical competence at the Practitioner tier.

The handbook covers the anchor modules — KoreMesh, KoreChain.Validators (transport), KoreBridge (mesh transport) — and the sovereign doctrine that binds them. Every concept is anchored to a named subsystem; every claim is referenced to production code or a sovereign standard. The handbook is the examiner's marking reference and the candidate's study text throughout the programme.

The Practitioner is the first tier of the credential ladder at which a holder is expected to carry independent day-to-day operational responsibility for mesh-transport infrastructure. That responsibility encompasses node health monitoring, relay orchestration confirmation, SLO surveillance, incident first-response, corridor entitlement management, and evidence completeness verification. The handbook addresses all of these domains in sufficient depth for a holder to act without supervision on routine matters and to exercise correct escalation judgement when matters exceed routine scope.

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

A Practitioner acts at the boundary between the corridor and the sovereign governance layer. Every action the Practitioner takes — whether initiating a health check, requeuing an anchor, adjusting an entitlement scope, or opening a Sentinel case — has a corresponding doctrinal obligation. This handbook maps those obligations systematically so that the Practitioner can act without ambiguity in normal operations and with correct judgement at the threshold of exceptional circumstances.

### 3.2 The Mesh & Transport track

The Mesh & Transport track covers KoreMesh peer-to-peer gossip, transport security, and sovereign routing. Its anchor modules are KoreMesh, KoreChain.Validators (transport), and KoreBridge (mesh transport). Its governing concepts include `PeerGraph`, `GossipProtocol`, `MTLSHandshake`, `PeerScoreRubric`, `EvictionPolicy`, `MeshTelemetry`, `RouteTable`, `IngressThrottle`, `DDoSShield`, `TransportAttestation`, `NATTraversalKit`, `QuicMultiplexer`, `SessionResumptionCache`, `MeshForensicsKit`, and `CorridorSdn`.

The regulatory anchors for this track are: RFC 5246 / RFC 8446 (TLS 1.2 / 1.3); NIST SP 800-77 Rev 1 (IPsec VPNs); RFC 9000 (QUIC) — transport-layer multiplexing; ENISA guidelines on secure communications; ISO/IEC 27033 (Network security). Each anchor defines obligations that the Practitioner must understand and must be able to cite during a viva, an audit, or an incident response.

The track is one of the five KoreChain-DLT tracks in the KoreChain-DLT programme. Each track has its own credential ladder; the Practitioner tier sits at the level of supervised-independent operation.

### 3.3 Failure modes guarded against

The handbook is structured in part defensively — organised around the failure modes the Kore Nation guards against in this track.

- **PeerGraph mishandling.** Live graph of peers with scores and liveness signals. Incorrect handling produces evidence gaps that survive as Board findings. A Practitioner who fails to detect a PeerGraph completeness anomaly before the end of shift creates a chain-of-custody gap that cannot be retroactively closed.
- **GossipProtocol mishandling.** Rate-limited gossip over libp2p/pubsub pattern. Un-throttled gossip triggers anti-amplification rules and produces `CASE_OPEN` Sentinel events. Incorrect handling produces evidence gaps that survive as Board findings.
- **MTLSHandshake mishandling.** Mutual-TLS handshake with sovereign trust anchors. A handshake attempted against an unratified trust anchor silently degrades corridor security posture. Incorrect handling produces evidence gaps that survive as Board findings.
- **PeerScoreRubric mishandling.** Normalised rubric composing latency, drop, and honesty. Failure to apply the rubric before eviction creates a sovereignty void in the audit trail. Incorrect handling produces evidence gaps that survive as Board findings.
- **EvictionPolicy mishandling.** Deterministic eviction of misbehaving peers. Eviction that bypasses the rubric is indistinguishable from arbitrary exclusion and constitutes a governance failure under ISO/IEC 27033. Incorrect handling produces evidence gaps that survive as Board findings.
- **MeshTelemetry mishandling.** Telemetry on fanout, latency, and delivery guarantees. Missing telemetry anchors creates a monitoring blindspot exploitable under DDoS conditions. Incorrect handling produces evidence gaps that survive as Board findings.

Each failure mode has a defending discipline; each discipline has a named subsystem; each subsystem is covered in the module deep-dives below.

### 3.4 Regulatory posture

The track is anchored to the following sovereign standards.

1. **RFC 5246 / RFC 8446 (TLS 1.2 / 1.3).** Governs all mTLS handshake procedures. Practitioner obligations: verify trust-anchor validity before every MTLSHandshake invocation; document handshake failures with `anchor_tx_id`; retain TLS session logs for the full 7-year period.
2. **NIST SP 800-77 Rev 1 (IPsec VPNs).** Governs IPsec overlay layers used by the corridor. Practitioner obligations: confirm IPsec policy is active before gossip relay runs; flag policy deviations in the incident log.
3. **RFC 9000 (QUIC) — transport-layer multiplexing.** Governs QUIC multiplexer configuration in KoreBridge. Practitioner obligations: verify multiplexer stream limits; monitor stream-saturation metrics; escalate when stream capacity breaches 80%.
4. **ENISA guidelines on secure communications.** Governs communications security posture for all sovereign corridors. Practitioner obligations: verify all peer communications use approved cipher suites; flag anomalies in the security telemetry log.
5. **ISO/IEC 27033 (Network security).** Governs network security controls across the mesh. Practitioner obligations: conduct quarterly corridor entitlement audits; ensure firewall and ingress-throttle configurations are within approved baselines; retain audit logs for 7 years.

The Practitioner tier requires familiarity with all anchors; higher tiers require the ability to defend compliance posture in writing or viva. No operation on this corridor is exempt from the regulatory framework.

## 4. Module Deep-Dives

### 4.1 KoreMesh

#### 4.1.1 Purpose and charter

`KoreMesh` is the sovereign control surface within the Mesh & Transport track responsible for maintaining the live graph of peers with scores and liveness signals. Its charter is to make `PeerGraph` and related corridor evidence attributable, reviewable, and governable within the doctrinal posture: *Libp2p / gRPC hybrid transport with mTLS.*

Every production action on `KoreMesh` is LICK-signed, timestamped, and anchored on KoreChain within the sovereign evidence SLO (90 seconds for write operations; 300 seconds for batch compactions). No operation completes without an anchor reference except under a documented sovereign compaction-lag waiver. The LICK floor is HMAC-SHA256; the sovereign ceiling is RSA-4096 signed by an HSM-bound key. KoreChain produces a new block every 15 minutes; every anchor must reference a block within that window.

Bond of Honour applies continuously. The Practitioner is personally accountable for every action they initiate on `KoreMesh`. An anchor gap that crosses the 15-minute block boundary without a waiver is a Bond-reportable event; the Practitioner must open a Sentinel case immediately and must not suppress the gap entry.

#### 4.1.2 Subsystems and named components

| Subsystem | Description | Primary API verb |
|---|---|---|
| PeerGraph | Live graph of peers with scores and liveness signals | `GET /status`, `POST /review` |
| PeerScoreRubric | Normalised rubric composing latency, drop, and honesty | `POST /review`, `GET /evidence/{id}` |
| RouteTable | Dynamic route table selecting sovereign corridor paths | `GET /status`, `POST /attest` |
| TransportAttestation | Periodic attestation of transport health and peer set | `POST /attest`, `POST /anchor` |
| SessionResumptionCache | Resumption cache reducing handshake cost | `GET /evidence/{id}`, `POST /anchor` |
| MeshForensicsKit | Forensic toolkit reconstructing mesh state from traces | `GET /evidence/{id}` |

#### 4.1.3 Canonical data model

| Field | Type | Meaning | Retention |
|---|---|---|---|
| `koremesh_id` | UUIDv4 PK | Primary identifier for the KoreMesh record | 7 years |
| `corridor_ref` | varchar(64) | Corridor or routing reference | 7 years |
| `persona_ref` | varchar(128) | Responsible persona handle (LICK-bound) | 7 years |
| `concept_code` | varchar(64) | Named concept invoked (`PeerGraph`, `RouteTable`, etc.) | 7 years |
| `state_code` | smallint | Canonical state ordinal (0=REJECTED, 1=ACCEPTED, 2=PENDING, 3=ESCALATED) | 7 years |
| `lick_signature` | text | HMAC-SHA256 or RSA-4096 envelope signature | 7 years |
| `evidence_ref` | varchar(256) | Signed artefact or witness record pointer | 7 years |
| `anchor_tx_id` | varchar(128) | KoreChain anchor transaction reference | 7 years |
| `anchor_block_height` | bigint | Block height at which the anchor was confirmed | 7 years |
| `anchor_pending` | boolean | True if anchor SLO not yet met | 7 years |
| `compaction_waiver_ref` | varchar(128) | Waiver reference if anchor SLO exceeded by authorisation | 7 years |
| `recorded_at` | timestamptz | Timestamp of capture or state change | 7 years |
| `shift_ref` | varchar(64) | Practitioner shift identifier (for daily log correlation) | 7 years |

#### 4.1.4 Sovereign API surfaces

- `GET /v1/mesh-transport/koremesh/status` — returns current health, peer count, anchor lag (p95), and open Sentinel cases.
- `GET /v1/mesh-transport/koremesh/evidence/{id}` — retrieves a signed evidence record by `koremesh_id`.
- `POST /v1/mesh-transport/koremesh/review` — submits a LICK-signed review envelope for a named concept; returns `koremesh_id` and initial `state_code`.
- `POST /v1/mesh-transport/koremesh/attest` — submits a transport attestation for the current peer set; returns attestation record with `anchor_pending` status.
- `POST /v1/mesh-transport/koremesh/anchor` — explicitly requests anchor for a pending record; used when auto-anchor has not resolved within 90 seconds.
- `GET /v1/mesh-transport/koremesh/peers` — returns the current peer list with scores, eviction status, and liveness timestamps.
- `GET /v1/mesh-transport/koremesh/slo` — returns current SLO metrics: anchor latency p50/p95/p99, breach count in rolling 24-hour window.

All endpoints require a valid LICK-signed `Authorization` header and an `X-Kore-Corridor` header matching the caller's entitlement scope. Requests lacking either header are refused with HTTP 401 and a Sentinel `CASE_OPEN` on the persona.

#### 4.1.5 Practitioner daily workflow

The Practitioner begins each shift with a structured health check of `KoreMesh`. The procedure is:

1. Call `GET /v1/mesh-transport/koremesh/status`. Confirm `health=OK`, peer count within the corridor's approved range, and anchor lag p95 below 90 seconds.
2. Call `GET /v1/mesh-transport/koremesh/peers`. Scan for any peer with `liveness=DEAD` that has not been evicted. Initiate `PeerScoreRubric` review for any such peer before end of shift.
3. Call `GET /v1/mesh-transport/koremesh/slo`. Record the breach count in the shift log. Zero breaches requires no further action. One or more breaches requires a review entry for each breach noting the affected `koremesh_id`, the lag observed, and the compaction outcome.
4. Review the Sentinel dashboard for open cases on the `KoreMesh` surface. Any `CASE_OPEN` requires action before shift end; any `CASE_ELEVATED` requires immediate escalation to the on-call engineer.
5. Verify that no records older than 15 minutes have `anchor_pending=true` without a `compaction_waiver_ref`. Any such record must be manually anchored via `POST /v1/mesh-transport/koremesh/anchor` and the action documented in the shift log.
6. If any `RouteTable` or `SessionResumptionCache` records were written in the previous shift, confirm their `anchor_tx_id` is populated. Missing anchors are requeued.
7. Sign off the shift log with the LICK family handle. The shift log entry is itself anchored as part of the Bond of Honour continuous obligation.

During the operational window, the Practitioner monitors gossip relay metrics. If the fanout ratio deviates more than 20% from the baseline recorded in the `MeshTelemetry` evidence trail, the Practitioner initiates an `IngressThrottle` review on `KoreChain.Validators (transport)` and documents the investigation in the `KoreMesh` shift log.

Corridor entitlement reviews on `KoreMesh` are conducted quarterly. The Practitioner verifies that every active persona with `entitlement:mesh-transport:*` has completed their re-attestation and that no entitlement scope exceeds the minimum required for the persona's role. Excess entitlement scopes are flagged to the Corridor Chamber for removal within five business days.

#### 4.1.6 Health indicators

The following table defines the health thresholds that govern Practitioner decision-making on `KoreMesh`.

| Indicator | Healthy | Warning | Critical | Practitioner action at Critical |
|---|---|---|---|---|
| Peer graph completeness | ≥95% of known peers live | 80–94% | <80% | Open CASE_ELEVATED; halt relay; notify on-call engineer |
| Anchor latency p95 | <90 s | 90–120 s | >120 s | Open CASE_OPEN; manual anchor requeue; escalate if pattern repeats |
| Eviction rate | <2 per hour | 2–5 per hour | >5 per hour | Investigate PeerScoreRubric; suspend eviction automation; escalate |
| LICK signature validation failure rate | 0 | 1–2 per hour | >2 per hour | Halt operations; open CASE_ELEVATED; forensic investigation |
| RouteTable staleness | <5 min since last update | 5–15 min | >15 min | Force attestation; document lag; escalate if unresolved |
| Sentinel open cases (KoreMesh) | 0 | 1–2 | ≥3 | Immediate escalation; no new operational actions until resolved |
| SessionResumptionCache hit rate | ≥90% | 70–89% | <70% | Investigate cache eviction; flag to engineer |
| KoreChain block lag | <1 block | 1–2 blocks | >2 blocks | Check KoreChain reader; escalate to chain operations team |

#### 4.1.7 Escalation triggers

The Practitioner escalates to the on-call engineer under the following conditions.

1. Three or more consecutive anchor failures within any 15-minute KoreChain window, where no compaction waiver is in place.
2. Peer graph completeness falling below 80% of the approved peer set, persisting for more than 5 minutes.
3. A `CASE_ELEVATED` opened by Sentinel on the operator's persona or on any corridor-adjacent persona.
4. A LICK signature validation failure on more than two requests in one hour — this is a potential active-adversary indicator and requires immediate forensic investigation.
5. A `RouteTable` staleness event exceeding 15 minutes without an acknowledged routing convergence event.
6. Any evidence hash mismatch detected during nightly reconciliation.

The Practitioner does not escalate for the following, which are within self-correction scope.

- A single anchor lag event where `anchor_pending` resolves within 5 minutes via auto-requeue.
- A single peer eviction where the PeerScoreRubric review is clean and the `CASE_OPEN` closes automatically.
- A `SessionResumptionCache` miss rate spike lasting less than 3 minutes that correlates with a known routine key-rotation event.

Escalation is to the on-call engineer via the Sentinel case system. The Practitioner must open a `CASE_OPEN` before escalating; escalation without a case reference is a Bond breach.

#### 4.1.8 `PeerScoreRubric` in context

`PeerScoreRubric` represents: *Normalised rubric composing latency, drop, and honesty.* Within `KoreMesh`, `PeerScoreRubric` is the governance gate before any `EvictionPolicy` execution. The rubric takes three inputs — latency score (0–100), drop score (0–100), and honesty score (0–100) — and produces a composite score using the sovereign weighting: latency 30%, drop 40%, honesty 30%. Any peer with a composite score below the corridor-configured threshold is flagged for eviction.

The Practitioner's obligation with `PeerScoreRubric` is as follows. When the automated scoring pipeline flags a peer, the Practitioner reviews the score breakdown before the eviction command is issued. The review must verify that: (1) the latency, drop, and honesty inputs were sourced from the canonical telemetry feed, not a stale cache; (2) the weighting applied matches the corridor configuration currently in force; (3) no regulatory waiver applies to the peer identity (some regulated institutions have escalation-before-eviction requirements under ENISA guidelines). If all three conditions are satisfied, the Practitioner countersigns the eviction record and it is submitted for anchoring. If any condition is not satisfied, the Practitioner opens a `CASE_OPEN` and suspends the eviction pending investigation.

At the Practitioner tier, candidates must be able to:

1. Locate a `PeerScoreRubric` record in the sovereign audit trail within three minutes of a panel request.
2. Explain which doctrinal pillar the record satisfies and which weighting formula was applied.
3. Defend the evidence provenance without reference to a colleague or external notes.
4. Identify a `PeerScoreRubric` review that was conducted on a stale cache and explain the consequent evidence gap.

#### 4.1.9 `RouteTable` as governance surface

`RouteTable` represents: *Dynamic route table selecting sovereign corridor paths.* The RouteTable is the Practitioner's primary tool for understanding which physical and virtual paths are active on the corridor at any given moment. It is updated automatically by the `KoreMesh` routing service when peer liveness signals change, and manually by the Practitioner when a corridor configuration change is authorised.

The Practitioner must verify `RouteTable` consistency whenever a peer is evicted, a new peer is admitted, or a NAT traversal event is reported by `NATTraversalKit`. Consistency is verified by comparing the `RouteTable` version recorded in the last attestation (`TransportAttestation`) with the version currently returned by `GET /v1/mesh-transport/koremesh/status`. A version mismatch is documented and the Practitioner initiates a fresh attestation cycle.

Route changes made outside the sovereign attestation cycle — for example, emergency rerouting during a DDoS event — must be documented with a special `emergency_route_ref` in the `RouteTable` record and countersigned by the on-call engineer within 30 minutes of the change. The countersignature is anchored on KoreChain and forms part of the permanent audit trail.

#### 4.1.10 `TransportAttestation` and `SessionResumptionCache`

`TransportAttestation` represents: *Periodic attestation of transport health and peer set.* The attestation cycle is governed by the corridor's configuration; the default cadence is every 60 minutes. The Practitioner is responsible for confirming that the attestation cycle is running without gap. If the observability dashboard shows no new `TransportAttestation` record in the last 70 minutes, the Practitioner investigates and, if the automated cycle has stalled, manually submits an attestation via `POST /v1/mesh-transport/koremesh/attest`.

`SessionResumptionCache` represents: *Resumption cache reducing handshake cost.* The cache stores mTLS session tickets for peers that have previously authenticated, avoiding a full handshake on reconnection. The Practitioner monitors the cache hit rate; a sustained hit rate below 70% indicates that sessions are expiring faster than peers are reconnecting, which may indicate a peer instability event. The Practitioner documents the cache miss rate in the shift log and, if the rate persists, escalates to the engineer tier for cache-tuning review.

#### 4.1.11 `MeshForensicsKit` and operational recovery

`MeshForensicsKit` represents: *Forensic toolkit reconstructing mesh state from traces.* The Practitioner uses `MeshForensicsKit` in post-incident recovery to reconstruct the state of the peer graph at a past point in time using archived telemetry traces. The reconstruction is used to verify that all anchor records for the incident window are consistent with the reconstructed state.

The Practitioner must complete a `MeshForensicsKit` reconstruction run whenever an incident closes with a `CASE_ELEVATED` resolution. The reconstruction artefact — a signed JSON export from `GET /v1/mesh-transport/koremesh/evidence/{id}` referencing the incident window — is attached to the incident dossier and anchored. Retention is 7 years. A reconstruction run that reveals previously unknown anchor gaps reopens the incident and triggers a fresh `CASE_ELEVATED` on all affected `koremesh_id` records.


### 4.2 KoreChain.Validators (transport)

#### 4.2.1 Purpose and charter

`KoreChain.Validators (transport)` is the sovereign control surface within the Mesh & Transport track responsible for rate-limited gossip over the libp2p/pubsub pattern. Its charter is to make `GossipProtocol` and related corridor evidence attributable, reviewable, and governable within the doctrinal posture: *Gossip discipline — rate, TTL, anti-amplification.*

Every production action on `KoreChain.Validators (transport)` is LICK-signed, timestamped, and anchored on KoreChain within the sovereign evidence SLO (90 seconds for write operations; 300 seconds for batch compactions). KoreChain anchors every 15 minutes; all gossip relay evidence must reference a block within that window. The LICK floor is HMAC-SHA256; the sovereign ceiling is RSA-4096 via HSM.

The Practitioner's sovereign obligation on this module is particularly sensitive to anti-amplification doctrine. Gossip that propagates beyond its TTL or exceeds the approved fanout ratio is an evidence-integrity event, not merely a performance event. Any GossipProtocol anomaly that touches more than five peers requires a full incident investigation.

#### 4.2.2 Subsystems and named components

| Subsystem | Description | Primary API verb |
|---|---|---|
| GossipProtocol | Rate-limited gossip over libp2p/pubsub pattern | `POST /attest`, `GET /evidence/{id}` |
| EvictionPolicy | Deterministic eviction of misbehaving peers | `POST /review`, `POST /anchor` |
| IngressThrottle | KorePulse-signal-driven throttle on sovereign ingress | `GET /status`, `POST /review` |
| NATTraversalKit | STUN/TURN-style kit for sovereign edge ingress | `GET /status`, `POST /attest` |
| MeshForensicsKit | Forensic toolkit reconstructing mesh state from traces | `GET /evidence/{id}` |

#### 4.2.3 Canonical data model

| Field | Type | Meaning | Retention |
|---|---|---|---|
| `korechain_vali_id` | UUIDv4 PK | Primary identifier | 7 years |
| `corridor_ref` | varchar(64) | Corridor or routing reference | 7 years |
| `persona_ref` | varchar(128) | Responsible persona handle (LICK-bound) | 7 years |
| `concept_code` | varchar(64) | Named concept invoked (`GossipProtocol`, `EvictionPolicy`, etc.) | 7 years |
| `state_code` | smallint | Canonical state ordinal (0=REJECTED, 1=ACCEPTED, 2=PENDING, 3=ESCALATED) | 7 years |
| `lick_signature` | text | HMAC-SHA256 or RSA-4096 envelope signature | 7 years |
| `gossip_fanout` | integer | Fanout count at time of record creation | 7 years |
| `gossip_ttl_ms` | integer | TTL in milliseconds applied to the gossip envelope | 7 years |
| `evidence_ref` | varchar(256) | Signed artefact or witness record pointer | 7 years |
| `anchor_tx_id` | varchar(128) | KoreChain anchor transaction reference | 7 years |
| `anchor_block_height` | bigint | Block height at which the anchor was confirmed | 7 years |
| `anchor_pending` | boolean | True if anchor SLO not yet met | 7 years |
| `korePulse_signal_ref` | varchar(128) | KorePulse signal reference used for throttle evaluation | 7 years |
| `recorded_at` | timestamptz | Timestamp of capture or state change | 7 years |

#### 4.2.4 Sovereign API surfaces

- `GET /v1/mesh-transport/korechain_validators_transport/status` — returns current health, gossip rate, TTL distribution, and throttle signal status.
- `GET /v1/mesh-transport/korechain_validators_transport/evidence/{id}` — retrieves a signed evidence record by `korechain_vali_id`.
- `POST /v1/mesh-transport/korechain_validators_transport/review` — submits a LICK-signed review for a named concept; returns `korechain_vali_id` and initial `state_code`.
- `POST /v1/mesh-transport/korechain_validators_transport/attest` — submits a gossip attestation confirming fanout and TTL compliance; returns attestation record with `anchor_pending` status.
- `POST /v1/mesh-transport/korechain_validators_transport/anchor` — explicitly requests anchor for a pending record.
- `GET /v1/mesh-transport/korechain_validators_transport/gossip-metrics` — returns gossip rate (msgs/sec), fanout distribution (p50/p95/p99), TTL violation count in rolling hour.
- `GET /v1/mesh-transport/korechain_validators_transport/eviction-queue` — returns the current eviction review queue with `PeerScoreRubric` composite scores.

All endpoints require a valid LICK-signed `Authorization` header and an `X-Kore-Corridor` header matching the caller's entitlement scope. Requests lacking either header are refused with HTTP 401 and a Sentinel `CASE_OPEN`.

#### 4.2.5 Practitioner daily workflow

The Practitioner begins each shift with a gossip discipline review on `KoreChain.Validators (transport)`. The procedure is:

1. Call `GET /v1/mesh-transport/korechain_validators_transport/status`. Confirm `health=OK`, gossip rate within approved bounds, and IngressThrottle signal active.
2. Call `GET /v1/mesh-transport/korechain_validators_transport/gossip-metrics`. Record the fanout p95 and TTL violation count in the shift log. Zero TTL violations requires no further action. One or more violations requires a review of the affected `korechain_vali_id` records.
3. Call `GET /v1/mesh-transport/korechain_validators_transport/eviction-queue`. Review any peers in the queue with a composite `PeerScoreRubric` score below the eviction threshold. For each, verify the score is current (sourced within the last 5 minutes) and countersign the eviction if the review is clean.
4. Verify that the KorePulse throttle signal is current. The signal is refreshed every 5 minutes; a signal older than 10 minutes indicates a KorePulse connectivity issue. The Practitioner documents the gap and escalates to the engineer tier.
5. Review the NATTraversalKit status for any edge ingress anomalies. If any STUN/TURN session has failed to re-establish within 3 minutes, the Practitioner opens a `CASE_OPEN` and investigates.
6. Confirm that all `GossipProtocol` records from the previous 24 hours have `anchor_tx_id` populated. Pending records older than 15 minutes are manually requeued via `POST /anchor`.
7. Run a `MeshForensicsKit` spot-check: request reconstruction of a 5-minute window from 2 hours prior and confirm consistency with the anchor trail.

During relay orchestration windows (typically aligned to the KoreChain block cadence), the Practitioner confirms that gossip relay is delivering within the approved fanout ratio before the window closes. Any relay that does not deliver within the TTL is flagged as an anti-amplification event and must not be re-relayed without investigation.

#### 4.2.6 Health indicators

| Indicator | Healthy | Warning | Critical | Practitioner action at Critical |
|---|---|---|---|---|
| Gossip rate (msgs/sec) | Within ±10% of baseline | ±10–25% | >±25% | Open CASE_OPEN; invoke IngressThrottle review; escalate |
| TTL violation rate | 0 | 1–2 per hour | >2 per hour | Halt gossip relay; open CASE_ELEVATED; forensic investigation |
| Fanout p95 | ≤corridor-configured max | 95–110% of max | >110% of max | Anti-amplification trigger; open CASE_ELEVATED immediately |
| Eviction queue depth | <5 pending | 5–10 pending | >10 pending | Prioritise eviction reviews; escalate to on-call engineer |
| KorePulse signal freshness | <5 min | 5–10 min | >10 min | Investigate connectivity; escalate; flag IngressThrottle status |
| NATTraversalKit session failures | 0 | 1–2 per hour | >2 per hour | Open CASE_OPEN; investigate edge ingress; escalate |
| Anchor lag p95 | <90 s | 90–120 s | >120 s | Manual anchor requeue; open CASE_OPEN; escalate if repeated |
| MeshForensicsKit consistency | 100% | 99% | <99% | Open CASE_ELEVATED; full forensic run; suspend anchoring |

#### 4.2.7 Escalation triggers

The Practitioner escalates to the on-call engineer when the following conditions are observed on `KoreChain.Validators (transport)`.

1. A TTL violation affecting more than two gossip messages in any 15-minute window.
2. A fanout ratio exceeding 110% of the corridor-configured maximum, which is an anti-amplification trigger under RFC 9000.
3. A KorePulse signal gap exceeding 10 minutes, causing the IngressThrottle to operate on a stale signal.
4. Any `MeshForensicsKit` reconstruction that reveals a gap in the anchor trail not previously known.
5. An eviction queue depth exceeding 10 pending reviews — this indicates a scoring-pipeline anomaly, not merely elevated misbehaviour.
6. Three or more consecutive anchor failures within any 15-minute KoreChain window.

The Practitioner does not escalate for:

- A single gossip rate deviation that normalises within 3 minutes without TTL violation.
- A single NATTraversalKit session failure that re-establishes within 3 minutes without evidence gap.
- An eviction queue depth of 5–10 where each pending review has a current `PeerScoreRubric` score and no regulatory hold applies.

#### 4.2.8 `GossipProtocol` in context

`GossipProtocol` represents: *Rate-limited gossip over libp2p/pubsub pattern.* Within `KoreChain.Validators (transport)`, `GossipProtocol` is the primary evidence surface for demonstrating that gossip relay is operating within sovereign bounds. The gossip rate is bounded at the network level by the corridor's `IngressThrottle` configuration and at the message level by the TTL field in each gossip envelope.

The Practitioner's obligation with `GossipProtocol` is to ensure that every gossip relay event produces a signed `GossipProtocol` record with a populated `anchor_tx_id`. A relay event that produces no record — for example, because the relay service was restarted mid-session — is a governance gap that must be reported via Sentinel.

The fanout field in the `GossipProtocol` record (`gossip_fanout`) must not exceed the corridor-configured maximum. If the maximum is exceeded, the excess is an anti-amplification violation, and the record is flagged with `state_code=3` (ESCALATED). The Practitioner must not close a `CASE_ELEVATED` arising from an anti-amplification violation without Sovereign Auditor countersignature.

At the Practitioner tier, candidates must be able to:

1. Locate a `GossipProtocol` record in the sovereign audit trail within three minutes of a panel request.
2. Explain which doctrinal pillar the record satisfies and which anti-amplification bounds apply.
3. Identify whether the `gossip_fanout` and `gossip_ttl_ms` values are within corridor-approved ranges.
4. Defend the evidence provenance without reference to a colleague or external notes.

#### 4.2.9 `EvictionPolicy` as governance surface

`EvictionPolicy` represents: *Deterministic eviction of misbehaving peers.* The eviction process is deterministic: a peer whose `PeerScoreRubric` composite score falls below the corridor threshold must be evicted. The word "deterministic" is doctrinal — it means the Practitioner has no discretion to defer an eviction once the rubric has been validated and countersigned. A deferral constitutes a governance failure.

The Practitioner's obligations around `EvictionPolicy` are: (1) countersign the `PeerScoreRubric` review before the eviction command is issued; (2) confirm that the eviction record is anchored within 90 seconds; (3) update the `RouteTable` within 5 minutes of eviction to remove the peer's routes; (4) file an eviction narrative in the shift log citing the `korechain_vali_id` and `koremesh_id` of the affected records.

The re-admission pathway after eviction is outside the Practitioner's scope. Re-admission requires an Engineer-tier review and a Corridor Chamber decision. The Practitioner's role at the re-admission stage is limited to confirming that the eviction anchor reference is included in the re-admission dossier.

#### 4.2.10 `IngressThrottle` and `NATTraversalKit`

`IngressThrottle` represents: *KorePulse-signal-driven throttle on sovereign ingress.* The throttle is applied at the gateway level and is driven by KorePulse signals that encode current corridor load, DDoS risk scores, and regulatory hold indicators. The Practitioner verifies the throttle signal freshness every shift and confirms that the signal-to-configuration latency is below 5 seconds. A stale signal is a corridor security risk; the Practitioner must not assume the throttle is operating correctly without verification.

`NATTraversalKit` represents: *STUN/TURN-style kit for sovereign edge ingress.* The kit manages NAT traversal for peers that cannot establish direct connections due to NAT or firewall restrictions. The Practitioner monitors the kit's session table for failed traversal attempts. A failed traversal that is not resolved within 3 minutes results in a peer being marked as unreachable in the `PeerGraph`, which may trigger a `PeerScoreRubric` review.


### 4.3 KoreBridge (mesh transport)

#### 4.3.1 Purpose and charter

`KoreBridge (mesh transport)` is the sovereign control surface within the Mesh & Transport track responsible for mutual-TLS handshake with sovereign trust anchors. Its charter is to make `MTLSHandshake` and related corridor evidence attributable, reviewable, and governable within the doctrinal posture: *Peer scoring and eviction doctrine.*

Every production action on `KoreBridge (mesh transport)` is LICK-signed, timestamped, and anchored on KoreChain within the sovereign evidence SLO (90 seconds for write operations; 300 seconds for batch compactions). KoreChain anchors every 15 minutes. The LICK floor is HMAC-SHA256; the sovereign ceiling is RSA-4096 via HSM.

`KoreBridge` is the external boundary of the Mesh & Transport corridor. It is the first component to receive inbound connections from counterparty corridors; it enforces the `MTLSHandshake` trust-anchor validation, the `DDoSShield` rate-limiting, and the `QuicMultiplexer` stream allocation before any data reaches the internal mesh. The Practitioner's stewardship of `KoreBridge` is therefore also a sovereignty posture — a misconfigured bridge is an open corridor boundary.

#### 4.3.2 Subsystems and named components

| Subsystem | Description | Primary API verb |
|---|---|---|
| MTLSHandshake | Mutual-TLS handshake with sovereign trust anchors | `POST /anchor`, `GET /status` |
| MeshTelemetry | Telemetry on fanout, latency, and delivery guarantees | `GET /evidence/{id}`, `GET /status` |
| DDoSShield | Rate-limiting ingress protection with cryptographic hashing | `GET /status`, `POST /review` |
| QuicMultiplexer | QUIC-based multiplexer for validator duties | `GET /status`, `POST /attest` |
| CorridorSdn | Software-defined networking overlay mapping corridors | `GET /evidence/{id}`, `POST /anchor` |

#### 4.3.3 Canonical data model

| Field | Type | Meaning | Retention |
|---|---|---|---|
| `korebridge_id` | UUIDv4 PK | Primary identifier | 7 years |
| `corridor_ref` | varchar(64) | Corridor or routing reference | 7 years |
| `persona_ref` | varchar(128) | Responsible persona handle (LICK-bound) | 7 years |
| `concept_code` | varchar(64) | Named concept invoked (`MTLSHandshake`, `DDoSShield`, etc.) | 7 years |
| `state_code` | smallint | Canonical state ordinal (0=REJECTED, 1=ACCEPTED, 2=PENDING, 3=ESCALATED) | 7 years |
| `lick_signature` | text | HMAC-SHA256 or RSA-4096 envelope signature | 7 years |
| `trust_anchor_ref` | varchar(256) | Reference to the sovereign trust-anchor certificate used in the handshake | 7 years |
| `tls_version` | varchar(16) | TLS version negotiated (TLS 1.2 or TLS 1.3) | 7 years |
| `cipher_suite` | varchar(128) | Cipher suite negotiated | 7 years |
| `ddos_hash_ref` | varchar(256) | Cryptographic hash used by DDoSShield for this connection | 7 years |
| `quic_stream_id` | varchar(64) | QUIC stream identifier for the validator duty | 7 years |
| `evidence_ref` | varchar(256) | Signed artefact or witness record pointer | 7 years |
| `anchor_tx_id` | varchar(128) | KoreChain anchor transaction reference | 7 years |
| `anchor_pending` | boolean | True if anchor SLO not yet met | 7 years |
| `recorded_at` | timestamptz | Timestamp of capture or state change | 7 years |

#### 4.3.4 Sovereign API surfaces

- `GET /v1/mesh-transport/korebridge_mesh_transport/status` — returns current health, active TLS sessions, DDoSShield block rate, and QUIC stream utilisation.
- `GET /v1/mesh-transport/korebridge_mesh_transport/evidence/{id}` — retrieves a signed evidence record by `korebridge_id`.
- `POST /v1/mesh-transport/korebridge_mesh_transport/review` — submits a LICK-signed review for a named concept.
- `POST /v1/mesh-transport/korebridge_mesh_transport/attest` — submits a bridge attestation confirming TLS session state and SDN configuration.
- `POST /v1/mesh-transport/korebridge_mesh_transport/anchor` — explicitly requests anchor for a pending record.
- `GET /v1/mesh-transport/korebridge_mesh_transport/tls-sessions` — returns active TLS session list with trust-anchor references, TLS versions, and cipher suites.
- `GET /v1/mesh-transport/korebridge_mesh_transport/ddos-metrics` — returns DDoSShield block rate, hash-collision rate, and KorePulse signal current value.
- `GET /v1/mesh-transport/korebridge_mesh_transport/quic-streams` — returns QUIC stream utilisation with per-stream latency and error counts.

All endpoints require a valid LICK-signed `Authorization` header and an `X-Kore-Corridor` header matching the caller's entitlement scope. Requests lacking either header are refused with HTTP 401 and a Sentinel `CASE_OPEN`.

#### 4.3.5 Practitioner daily workflow

The Practitioner begins each shift with a KoreBridge health review. The procedure is:

1. Call `GET /v1/mesh-transport/korebridge_mesh_transport/status`. Confirm `health=OK`, active TLS session count within expected range, and DDoSShield block rate within the baseline ±20% band.
2. Call `GET /v1/mesh-transport/korebridge_mesh_transport/tls-sessions`. For every active session, verify that the `trust_anchor_ref` matches a currently-valid sovereign trust anchor. Any session using an expired or unrecognised trust anchor must be terminated and the `korebridge_id` opened as a `CASE_ELEVATED`.
3. Call `GET /v1/mesh-transport/korebridge_mesh_transport/ddos-metrics`. Record the block rate and hash-collision rate in the shift log. A hash-collision rate above 0.1% indicates a potential DDoS amplification attempt; the Practitioner opens a `CASE_OPEN` and increases monitoring frequency.
4. Call `GET /v1/mesh-transport/korebridge_mesh_transport/quic-streams`. Confirm that no stream's error count exceeds the corridor-configured threshold. Streams with elevated error counts are flagged in the shift log for engineer review.
5. Review the MeshTelemetry dashboard for fanout, latency, and delivery guarantee metrics. Any delivery guarantee below 99.9% for the previous 4 hours requires a `CASE_OPEN`.
6. Confirm that all `MTLSHandshake` records from the previous 24 hours have `anchor_tx_id` populated. Pending records older than 15 minutes are manually requeued.
7. Verify the `CorridorSdn` configuration is current (last updated within 6 hours). A stale SDN configuration may direct traffic to deprecated routes.

The Practitioner also conducts quarterly trust-anchor validity checks. This involves verifying the expiry dates of all sovereign trust-anchor certificates referenced in active TLS sessions and pre-emptively escalating any certificate within 30 days of expiry to the Engineer tier for renewal.

#### 4.3.6 Health indicators

| Indicator | Healthy | Warning | Critical | Practitioner action at Critical |
|---|---|---|---|---|
| Active TLS sessions | Within baseline ±10% | ±10–25% | >±25% | Investigate; open CASE_OPEN; check trust-anchor validity |
| DDoSShield block rate | Within baseline ±20% | ±20–50% | >±50% | DDoS response protocol; open CASE_ELEVATED; isolate bridge |
| Hash-collision rate | <0.1% | 0.1–1% | >1% | Open CASE_ELEVATED; forensic investigation; notify security team |
| Trust-anchor validity | All valid | 1 expiring ≤30 days | Any expired or unrecognised | Terminate affected sessions; open CASE_ELEVATED immediately |
| QUIC stream error rate | <0.1% | 0.1–1% | >1% | Investigate stream errors; open CASE_OPEN; escalate |
| Delivery guarantee (4h rolling) | ≥99.9% | 99.0–99.9% | <99.0% | Open CASE_OPEN; investigate telemetry; escalate |
| CorridorSdn staleness | <6 hours | 6–12 hours | >12 hours | Force SDN re-attestation; document lag; escalate |
| Anchor lag p95 | <90 s | 90–120 s | >120 s | Manual anchor requeue; open CASE_OPEN; escalate if repeated |

#### 4.3.7 Escalation triggers

The Practitioner escalates to the on-call engineer when the following conditions are observed on `KoreBridge (mesh transport)`.

1. Any TLS session referencing an expired or unrecognised trust anchor — this is a sovereign boundary failure and requires immediate response.
2. A DDoSShield block rate deviation of more than 50% above baseline — this indicates an active attack scenario.
3. A hash-collision rate above 1% — this is a cryptographic anomaly requiring forensic investigation.
4. A delivery guarantee below 99.0% for a 4-hour rolling window.
5. A `CorridorSdn` configuration that is more than 12 hours stale.
6. Any `CASE_ELEVATED` opened by Sentinel on the `KoreBridge` surface.

The Practitioner does not escalate for:

- A DDoSShield block rate spike that normalises within 10 minutes and does not exceed 50% above baseline.
- A single QUIC stream error that resolves without downstream delivery impact.
- A `CorridorSdn` staleness event of 6–12 hours where no route changes are pending.

#### 4.3.8 `MTLSHandshake` in context

`MTLSHandshake` represents: *Mutual-TLS handshake with sovereign trust anchors.* The handshake is the gate that all inbound connections must pass before interacting with the internal mesh. Both the client and the server present certificates anchored to the sovereign trust hierarchy; if either certificate fails validation, the connection is rejected and a `korebridge_id` record is written with `state_code=0` (REJECTED).

The Practitioner's obligation with `MTLSHandshake` is to ensure that rejected handshakes are investigated promptly. A rejected handshake that originates from a known peer's address is particularly suspicious — it may indicate a certificate substitution attack. The Practitioner opens a `CASE_ELEVATED` immediately for any rejected handshake from a known-peer address and preserves the `korebridge_id` record together with the TLS alert code returned by the bridge.

The Practitioner also verifies quarterly that the corridor's trust-anchor bundle is current. The bundle is stored in the sovereign PKI service; the Practitioner requests the current bundle via the PKI API, compares it with the bundle loaded in `KoreBridge`, and documents the comparison outcome in the quarterly entitlement audit record.

#### 4.3.9 `DDoSShield` and `QuicMultiplexer`

`DDoSShield` represents: *Rate-limiting ingress protection with cryptographic hashing.* The shield evaluates each inbound connection against a rate-limit policy driven by KorePulse signals. Connections that exceed the rate limit are rejected with a cryptographic challenge; the challenge response is hashed and compared against a known-good hash to distinguish legitimate reconnections from amplified attacks.

`QuicMultiplexer` represents: *QUIC-based multiplexer for validator duties.* The multiplexer manages QUIC streams used by validators for their duty traffic. The Practitioner monitors stream utilisation to ensure that no individual validator is consuming a disproportionate share of stream capacity. Stream monopolisation by a single validator can degrade gossip propagation and is treated as a peer-scoring input.

#### 4.3.10 `MeshTelemetry` and `CorridorSdn`

`MeshTelemetry` represents: *Telemetry on fanout, latency, and delivery guarantees.* The Practitioner uses the telemetry feed as the primary health signal for the corridor's delivery posture. Fanout, end-to-end latency, and delivery guarantee metrics are all derived from the telemetry stream; if the telemetry feed has a gap, the Practitioner cannot make an evidence-based assessment of corridor health. A telemetry gap of more than 5 minutes must be treated as a potential evidence-integrity event.

`CorridorSdn` represents: *Software-defined networking overlay mapping corridors.* The SDN overlay provides the network-level routing that underpins the sovereign corridor's physical topology. The Practitioner verifies the SDN configuration on every shift and confirms that the overlay matches the current `RouteTable` in `KoreMesh`. A discrepancy between the SDN overlay and the `RouteTable` is a routing integrity issue that must be escalated.


## 5. Operational Procedures

### 5.1 Daily node health check

The daily node health check is a structured procedure executed at the start of every Practitioner shift. The check covers all three anchor modules and must be completed within 20 minutes of shift commencement. The outcomes are recorded in the shift log and countersigned with the LICK family handle.

**Procedure.**

```
Step 1: KoreMesh health
  GET /v1/mesh-transport/koremesh/status
  Assert: health=OK, anchor_lag_p95 < 90s, open_sentinel_cases = 0

Step 2: KoreMesh peer graph
  GET /v1/mesh-transport/koremesh/peers
  Assert: peer_completeness >= 95%, no DEAD peers without eviction record

Step 3: KoreMesh SLO
  GET /v1/mesh-transport/koremesh/slo
  Record: breach_count_24h in shift log

Step 4: KoreChain.Validators health
  GET /v1/mesh-transport/korechain_validators_transport/status
  Assert: health=OK, gossip_rate within baseline, throttle_signal_age < 5min

Step 5: KoreChain.Validators gossip metrics
  GET /v1/mesh-transport/korechain_validators_transport/gossip-metrics
  Record: fanout_p95, ttl_violation_count in shift log

Step 6: KoreBridge health
  GET /v1/mesh-transport/korebridge_mesh_transport/status
  Assert: health=OK, tls_session_count within baseline, ddos_block_rate normal

Step 7: KoreBridge TLS sessions
  GET /v1/mesh-transport/korebridge_mesh_transport/tls-sessions
  Assert: all trust_anchor_ref references are valid and non-expired

Step 8: Anchor completeness check
  For each module: verify no anchor_pending=true older than 15 minutes
  Action: requeue any identified via POST /anchor

Step 9: Sentinel review
  Review dashboard for all CASE_OPEN and CASE_ELEVATED on corridor
  Action: acknowledge; prioritise CASE_ELEVATED; document in shift log

Step 10: Shift log sign-off
  Record findings; sign with LICK handle; anchor shift log entry
```

The shift log entry must record: shift start and end times, names of all checks performed, any anomalies detected, and actions taken. The log is retained for 7 years under sovereign doctrine. A shift log with a gap — where a check was not performed and no documented reason exists — is a Bond-reportable event.

### 5.2 Relay orchestration schedule

Gossip relay runs in the Mesh & Transport corridor are aligned to the KoreChain block cadence (every 15 minutes). The Practitioner's relay orchestration responsibility is to confirm that each relay window:

1. Commences within 30 seconds of the block boundary.
2. Delivers to all live peers within the approved TTL.
3. Does not exceed the corridor-configured fanout maximum.
4. Produces a `GossipProtocol` record with `anchor_tx_id` populated before the next relay window opens.

If a relay window is missed (no relay commenced within 30 seconds of the boundary), the Practitioner investigates the relay service status and, if the service is healthy, initiates a manual relay via the gossip API. The missed window is documented in the shift log with a root-cause note.

If a relay window delivers to fewer than 90% of live peers (partial delivery), the Practitioner opens a `CASE_OPEN` and marks the affected `GossipProtocol` record with `state_code=3` (ESCALATED). A partial delivery is not re-relayed until the root cause is identified; re-relaying without investigation risks anti-amplification violation.

The relay orchestration schedule is published in the corridor manifest. Changes to the schedule require a Corridor Chamber decision and must be reflected in a new `CorridorSdn` attestation within 24 hours of the change.

### 5.3 SLO breach response ladder

The sovereign SLO for the Mesh & Transport corridor defines two primary thresholds: write operations must anchor within 90 seconds; batch compactions must anchor within 300 seconds. The Practitioner applies the following three-rung response ladder when a breach is detected.

**Rung 1 — First breach (self-correct).**

1. Log the breach: record the `koremesh_id` or `korechain_vali_id`, the observed lag, and the wall-clock time in the shift log.
2. Verify that the compaction service is running and processing its queue.
3. If the compaction service is healthy, wait 5 minutes; the auto-requeue mechanism should resolve the pending anchor.
4. If `anchor_pending=false` is confirmed within 5 minutes, close the breach record with resolution note.
5. If `anchor_pending=true` persists beyond 5 minutes, escalate to Rung 2.

**Rung 2 — Second breach within the same 60-minute window (CASE_OPEN).**

1. Open a Sentinel `CASE_OPEN` citing both breach events and the `koremesh_id` or `korechain_vali_id` references.
2. Notify the on-call engineer via the incident channel.
3. Request elevated compaction priority via the compaction service admin API.
4. Continue monitoring at 2-minute intervals.
5. Document each monitoring check in the Sentinel case.
6. If `anchor_pending=false` is confirmed within 15 minutes of case opening, update the case with resolution and close.
7. If `anchor_pending=true` persists beyond 15 minutes or a third breach occurs in the same window, escalate to Rung 3.

**Rung 3 — Third breach or persistent pattern (CASE_ELEVATED).**

1. Escalate the Sentinel case to `CASE_ELEVATED`.
2. Halt all non-critical corridor operations on the affected module.
3. Notify the Lead Faculty (if in examination context) or the Sovereign Auditor (if in production context).
4. Conduct a full anchor-lag investigation using `MeshForensicsKit` to reconstruct the anchor trail for the breach window.
5. Compile an incident dossier: all breach records, compaction service logs, `MeshForensicsKit` reconstruction output, and timeline narrative.
6. Do not resume normal operations until the incident dossier is countersigned by the on-call engineer and anchored on KoreChain.
7. Retain the incident dossier for 7 years.

The breach response ladder applies independently to each module. A breach on `KoreMesh` does not reset the rung counter for `KoreChain.Validators (transport)`. If breaches occur simultaneously across two or more modules, each module's rung counter advances independently, but the combined scenario triggers a minimum Rung 2 response across all affected modules.

### 5.4 Corridor entitlement management

The Practitioner holds the following entitlements within the Mesh & Transport corridor.

| Entitlement handle | Scope | Renewal cadence |
|---|---|---|
| `entitlement:mesh-transport:koremesh:read` | Read KoreMesh status and evidence | Annual |
| `entitlement:mesh-transport:koremesh:write` | Submit review and attest operations | Annual |
| `entitlement:mesh-transport:koremesh:anchor` | Submit manual anchor requests | Annual |
| `entitlement:mesh-transport:validators:read` | Read KoreChain.Validators status and evidence | Annual |
| `entitlement:mesh-transport:validators:write` | Submit gossip attest and eviction review | Annual |
| `entitlement:mesh-transport:bridge:read` | Read KoreBridge status and TLS session data | Annual |
| `entitlement:mesh-transport:bridge:write` | Submit bridge attestations and anchor requests | Annual |
| `entitlement:mesh-transport:sentinel:read` | Read Sentinel cases on the corridor | Annual |
| `entitlement:mesh-transport:sentinel:write` | Open, update, and close Sentinel cases | Annual |

The Practitioner's quarterly entitlement review procedure is as follows.

1. Request the current entitlement snapshot from the Academy Registrar's entitlement service.
2. For each active persona on the corridor, verify that the held entitlements are the minimum required for the persona's role.
3. Flag any entitlement scope that exceeds the minimum to the Corridor Chamber for removal.
4. Verify that all entitlements have been renewed within the annual cadence. Any entitlement within 30 days of expiry is flagged to the Registrar for renewal.
5. Document the review outcome in the quarterly audit record, sign with the LICK family handle, and anchor.
6. Submit the quarterly audit record to the Board of Examiners via the Academy Registrar.

Entitlement additions require Corridor Chamber approval and must not be self-granted. The Practitioner who self-grants an entitlement — even temporarily, even in a test environment — commits a Bond breach and must self-report to the Board of Examiners.

### 5.5 Evidence completeness verification

The evidence completeness verification procedure ensures that all corridor operations have a complete, anchored evidence trail. The procedure is conducted at three cadences: daily, weekly, and monthly.

**Daily evidence completeness check.**

Run at shift end. Query each module for records created in the previous 24 hours.

```bash
korecli mesh-transport evidence-audit \
  --corridor corridor:production:mesh-transport \
  --since 24h \
  --check anchor_pending \
  --out ./evidence/daily-completeness-$(date +%Y%m%d).json
```

Assert that the output shows zero records with `anchor_pending=true`. Any pending records are requeued and the requeue is documented in the shift log.

**Weekly evidence completeness check.**

Run at the end of each week. Query each module for records created in the previous 7 days.

```bash
korecli mesh-transport evidence-audit \
  --corridor corridor:production:mesh-transport \
  --since 7d \
  --check anchor_tx_id,evidence_ref,lick_signature \
  --out ./evidence/weekly-completeness-$(date +%Y%m%d).json
```

Assert that all records have `anchor_tx_id` populated, `evidence_ref` present, and `lick_signature` valid. Any anomaly triggers a `CASE_OPEN` and a corrective action plan within 48 hours.

**Monthly evidence completeness check.**

Run at the end of each calendar month. Query each module for the full month's records and produce a completeness report.

```bash
korecli mesh-transport evidence-audit \
  --corridor corridor:production:mesh-transport \
  --since 30d \
  --report completeness \
  --out ./evidence/monthly-completeness-$(date +%Y%m).json
```

The completeness report is submitted to the Board of Examiners and retained for 7 years. A completeness report that shows any gap — missing anchor, missing evidence reference, or expired LICK signature — must be accompanied by a corrective action plan countersigned by the Sovereign Auditor.

### 5.6 KoreChain anchor monitoring

The Practitioner monitors the KoreChain anchor trail continuously via the observability dashboard. The KoreChain block interval is 15 minutes; every operational record must reference an anchor in a block no older than 15 minutes from the record's `recorded_at` timestamp.

The Practitioner checks anchor trail health at the following specific points:

- **Every shift start:** verify the most recent block is within 15 minutes.
- **After every relay window:** verify all `GossipProtocol` records from the window are anchored.
- **After every incident closure:** run a `MeshForensicsKit` reconstruction for the incident window and verify anchor consistency.
- **After any compaction-service restart:** verify no records became orphaned during the restart.

A KoreChain read-endpoint failure (the chain reader cannot reach the canonical chain) must be escalated to the chain operations team within 5 minutes of detection. The Practitioner must not assume that `anchor_pending=true` records will resolve if the read endpoint is unreachable — they must be held and retried once the endpoint recovers.


## 6. Compliance and Regulatory Obligations

### 6.1 RFC 5246 / RFC 8446 (TLS 1.2 / 1.3)

RFC 5246 and RFC 8446 govern the transport-layer security of all mTLS handshakes on the corridor. The Practitioner's obligations under these standards are as follows.

The Practitioner must ensure that all `MTLSHandshake` operations in `KoreBridge` negotiate TLS 1.2 at minimum and TLS 1.3 where both parties support it. A session negotiating TLS 1.1 or earlier must be terminated immediately and the `korebridge_id` record flagged with `state_code=3` (ESCALATED). The regulatory obligation to terminate deprecated TLS versions is absolute; a waiver from the Corridor Chamber does not override this obligation.

All TLS session logs — including cipher suite, TLS version, trust-anchor reference, and session duration — are retained for 7 years. A TLS session log that is missing from the evidence trail is treated as a potential evidence-tampering event and triggers a `CASE_ELEVATED`.

The Practitioner must understand the distinction between TLS 1.2 and TLS 1.3 handshake patterns. TLS 1.3 eliminates the RSA key exchange and requires forward-secrecy cipher suites; a TLS 1.2 session that does not use a forward-secrecy suite is documented and flagged for upgrade in the next engineer review cycle.

### 6.2 NIST SP 800-77 Rev 1 (IPsec VPNs)

NIST SP 800-77 Rev 1 governs the IPsec overlay used on the corridor for inter-site connectivity. The Practitioner's obligations are as follows.

The Practitioner verifies at every shift start that the IPsec policy is active and that the Security Association (SA) lifetime is within the NIST-recommended bounds. An SA that has expired and has not been renewed within the grace period is a compliance gap under NIST SP 800-77. The gap is documented in the shift log and escalated to the engineer tier.

The Practitioner must not modify IPsec policy configurations directly. Policy changes require Engineer-tier authority and Corridor Chamber approval. The Practitioner's role is limited to monitoring, documenting anomalies, and escalating.

### 6.3 RFC 9000 (QUIC) — transport-layer multiplexing

RFC 9000 governs the QUIC protocol used by `QuicMultiplexer` in `KoreBridge`. The Practitioner's obligations are as follows.

The Practitioner monitors QUIC stream utilisation at every shift start and confirms that no stream's error rate exceeds the corridor-configured threshold. QUIC stream errors that are not transient (resolving within one retry) must be investigated; persistent errors may indicate a network path anomaly between the bridge and the validator.

The Practitioner must understand that QUIC's 0-RTT feature — which allows connection resumption without a full handshake — can be a security risk if the session ticket cache is stale. The Practitioner verifies the `SessionResumptionCache` hit rate and investigates any sustained miss rate below 70%, which may indicate that 0-RTT resumption is not functioning correctly.

### 6.4 ENISA guidelines on secure communications

The ENISA guidelines on secure communications provide the overarching framework for all sovereign corridor communications. The Practitioner's obligations are as follows.

The Practitioner confirms at every quarterly entitlement audit that all cipher suites in use on the corridor are included on the ENISA-approved cipher suite list. Any cipher suite not on the approved list is flagged immediately for removal from the corridor configuration. The Practitioner does not remove cipher suites directly — removal requires an Engineer-tier change — but must open a `CASE_OPEN` within 24 hours of identifying a non-approved suite.

The Practitioner must also ensure that communications-security telemetry is captured and retained. The `MeshTelemetry` feed is the primary source; gaps in the feed are treated as potential communications-security events under the ENISA guidelines.

### 6.5 ISO/IEC 27033 (Network security)

ISO/IEC 27033 governs the network security controls across the Mesh & Transport corridor. The Practitioner's obligations are as follows.

The Practitioner conducts quarterly corridor entitlement audits under ISO/IEC 27033's principle of least privilege. Every persona on the corridor must hold only the entitlements required for their role; excess entitlements are removed within five business days of identification.

The Practitioner must maintain and verify ingress firewall configurations on `KoreBridge`. Any inbound connection that does not match the approved corridor IP allowlist is blocked by the `DDoSShield` and logged. The Practitioner reviews the block log daily for patterns that may indicate reconnaissance activity and escalates patterns to the security operations team.

ISO/IEC 27033 also requires that network security controls are reviewed and recertified annually. The Practitioner contributes to the annual recertification by providing evidence from the shift logs, the evidence completeness reports, and the Sentinel case history for the review period.


## 7. Practitioner Role Obligations

The following table defines the full set of obligations carried by the `KN-P-DLT-MT` Practitioner role in day-to-day corridor management.

| Obligation | Cadence | Governing doctrine |
|---|---|---|
| Daily node health check across all three modules | Every shift start | §5.1 of this handbook |
| Relay orchestration confirmation (gossip window) | Every 15-minute block boundary | §5.2; RFC 9000 |
| SLO breach response — self-correct or escalate | Continuous monitoring | §5.3 three-rung ladder |
| Anchor completeness verification — daily | Shift end | §5.5; Bond of Honour |
| Anchor completeness verification — weekly | Week end | §5.5 |
| Anchor completeness verification — monthly | Month end | §5.5 |
| Corridor entitlement audit | Quarterly | §5.4; ISO/IEC 27033 |
| Trust-anchor certificate validity check | Quarterly | §4.3.5; RFC 5246 / RFC 8446 |
| MeshForensicsKit reconstruction post-incident | After each CASE_ELEVATED closure | §4.1.11 |
| Shift log — sign and anchor | Every shift | Bond of Honour continuous |
| Sentinel case management — CASE_OPEN | Within 1 hour of detection | §4.1.7; §4.2.7; §4.3.7 |
| Sentinel case management — CASE_ELEVATED | Immediate | §5.3 Rung 3 |
| Escalation to on-call engineer | Per escalation-trigger criteria | §4.1.7; §4.2.7; §4.3.7 |
| PeerScoreRubric review countersignature before eviction | Before every eviction | §4.1.8; §4.2.9 |
| KoreChain anchor monitoring | Continuous | §5.6 |
| IPsec policy verification | Every shift start | NIST SP 800-77 Rev 1 |
| Cipher suite compliance verification | Quarterly | ENISA guidelines |
| QUIC stream utilisation check | Every shift start | RFC 9000 |
| DDoS block-log review | Daily | ISO/IEC 27033 |
| Bond of Honour acknowledgement | Session open | Continuous standing obligation |

The Practitioner is personally accountable for all obligations listed above. A missed obligation is a potential Bond breach if discovered during a Board or regulator inspection. The Practitioner must not defer obligations beyond the stated cadence without a documented waiver countersigned by the Lead Faculty or Sovereign Auditor.


## 8. Failure-Mode-to-Procedure Matrix

The following matrix defines the Practitioner's immediate response to each failure mode that can arise in normal corridor operations. This is a procedural reference, not an exhaustive incident guide; complex failures require escalation per §4.x.7 and §5.3.

| Failure mode | Detection signal | Immediate action | Escalation threshold |
|---|---|---|---|
| PeerGraph completeness below 95% | `GET /v1/mesh-transport/koremesh/peers` shows DEAD peers without eviction records | Initiate `PeerScoreRubric` review for all DEAD peers; document in shift log | Completeness below 80%: open CASE_ELEVATED |
| Anchor lag p95 > 90 s on KoreMesh | `GET /v1/mesh-transport/koremesh/slo` shows breach | Log breach; wait 5 min for auto-requeue (Rung 1); then CASE_OPEN (Rung 2) | Third breach in 60 min: CASE_ELEVATED (Rung 3) |
| GossipProtocol TTL violation | `GET /v1/mesh-transport/korechain_validators_transport/gossip-metrics` shows ttl_violation_count > 0 | Halt further relay; investigate affected `korechain_vali_id` records; document | >2 violations per hour: open CASE_ELEVATED |
| Fanout ratio exceeds corridor max | Gossip metrics show fanout_p95 > corridor-configured max | Anti-amplification trigger; suspend relay; open CASE_ELEVATED immediately | Any single event: CASE_ELEVATED |
| MTLSHandshake failure from known peer | `korebridge_id` record with `state_code=0` and known peer address | Open CASE_ELEVATED; preserve TLS alert code; do not retry without investigation | Any occurrence: CASE_ELEVATED |
| Expired trust anchor in active TLS session | `GET /v1/mesh-transport/korebridge_mesh_transport/tls-sessions` shows expired `trust_anchor_ref` | Terminate session; open CASE_ELEVATED; notify PKI service | Any occurrence: CASE_ELEVATED |
| DDoSShield block rate spike >50% above baseline | `GET /v1/mesh-transport/korebridge_mesh_transport/ddos-metrics` | DDoS response protocol; open CASE_ELEVATED; isolate bridge from new inbound | Any occurrence triggering >50%: CASE_ELEVATED |
| KorePulse signal gap >10 min | IngressThrottle signal age metric on `korechain_validators_transport/status` | Investigate KorePulse connectivity; document; escalate to engineer tier | Any occurrence >10 min: escalate |
| Anchor evidence hash mismatch | Nightly reconciliation report or `MeshForensicsKit` run | Isolate records with `evidence_suspect=true`; open CASE_ELEVATED; retrieve canonical from KoreChain proof service | Any occurrence: CASE_ELEVATED |
| CorridorSdn configuration staleness >12 h | `korebridge_mesh_transport/status` SDN timestamp | Force re-attestation; document; escalate to engineer tier | >12 h without acknowledged reason: escalate |
| Entitlement self-grant detected | Entitlement audit or Sentinel alert | Immediately reverse the self-grant; self-report to Board of Examiners; open CASE_ELEVATED | Any occurrence: Bond breach and CASE_ELEVATED |
| SessionResumptionCache hit rate below 70% | QUIC stream metrics | Investigate cache eviction rate; document; flag to engineer tier for cache-tuning review | Sustained below 70% for 30 min: escalate |
| MeshForensicsKit reconstruction gap | Post-incident reconstruction run | Reopen incident dossier; open fresh CASE_ELEVATED; preserve reconstruction artefact | Any gap: CASE_ELEVATED; Sovereign Auditor notified |
| RouteTable version mismatch with TransportAttestation | `koremesh/status` version comparison | Initiate fresh attestation cycle; document mismatch; confirm SDN overlay consistency | Mismatch persisting >5 min: open CASE_OPEN |


## 9. Assessment Preparation

### 9.1 Written examination preparation

The written examination for `KN-P-DLT-MT` tests doctrinal knowledge across the seven sovereign pillars. The candidate should be able to explain, without reference to notes, what each of the following named components does, which pillar it satisfies, and what the Practitioner's operational obligation with respect to it is:

- `PeerGraph` — live graph of peers with scores and liveness signals
- `GossipProtocol` — rate-limited gossip over libp2p/pubsub pattern
- `MTLSHandshake` — mutual-TLS handshake with sovereign trust anchors
- `PeerScoreRubric` — normalised rubric composing latency, drop, and honesty
- `EvictionPolicy` — deterministic eviction of misbehaving peers
- `MeshTelemetry` — telemetry on fanout, latency, and delivery guarantees
- `RouteTable` — dynamic route table selecting sovereign corridor paths
- `IngressThrottle` — KorePulse-signal-driven throttle on sovereign ingress
- `DDoSShield` — rate-limiting ingress protection with cryptographic hashing
- `TransportAttestation` — periodic attestation of transport health and peer set
- `NATTraversalKit` — STUN/TURN-style kit for sovereign edge ingress
- `QuicMultiplexer` — QUIC-based multiplexer for validator duties
- `SessionResumptionCache` — resumption cache reducing handshake cost
- `MeshForensicsKit` — forensic toolkit reconstructing mesh state from traces
- `CorridorSdn` — software-defined networking overlay mapping corridors

The candidate should be able to associate each component with its canonical module:

| Component | Canonical module |
|---|---|
| `PeerGraph` | KoreMesh |
| `PeerScoreRubric` | KoreMesh |
| `RouteTable` | KoreMesh |
| `TransportAttestation` | KoreMesh |
| `SessionResumptionCache` | KoreMesh |
| `MeshForensicsKit` | KoreMesh (and KoreChain.Validators) |
| `GossipProtocol` | KoreChain.Validators (transport) |
| `EvictionPolicy` | KoreChain.Validators (transport) |
| `IngressThrottle` | KoreChain.Validators (transport) |
| `NATTraversalKit` | KoreChain.Validators (transport) |
| `MTLSHandshake` | KoreBridge (mesh transport) |
| `MeshTelemetry` | KoreBridge (mesh transport) |
| `DDoSShield` | KoreBridge (mesh transport) |
| `QuicMultiplexer` | KoreBridge (mesh transport) |
| `CorridorSdn` | KoreBridge (mesh transport) |

The regulatory anchors and the Practitioner obligation associated with each are a common written-exam topic. The candidate must be able to map: RFC 5246/8446 → MTLSHandshake; NIST SP 800-77 Rev 1 → IPsec policy; RFC 9000 → QuicMultiplexer; ENISA guidelines → cipher-suite compliance; ISO/IEC 27033 → entitlement audit and firewall review.

### 9.2 Laboratory examination preparation

The laboratory component of the assessment accounts for 40% of the total mark. Candidates will be given access to a simulated corridor environment and will be required to:

1. Execute the daily node health check across all three modules within a time limit.
2. Identify and respond to at least two injected failures drawn from the Failure-Mode-to-Procedure Matrix in §8.
3. Demonstrate correct SLO breach response (all three rungs may be invoked during the exercise).
4. Submit a complete evidence record for at least one `GossipProtocol` attestation.
5. Produce a `PeerScoreRubric` review for an injected low-scoring peer and countersign the eviction record.

The laboratory examiner assesses not only whether the candidate performs the correct action, but also whether the candidate documents it correctly. A technically correct action that is not documented in the shift log, not signed, and not anchored receives partial credit only. The sovereign evidence standard is non-negotiable in the laboratory as in production.

### 9.3 Viva preparation

The viva component accounts for 15% of the total mark. The viva panel typically begins with a scenario drawn from the `05-case-scenarios.md` artefact and asks the candidate to walk through their response. Common viva question patterns include:

- "Which module produces the evidence for this compliance obligation, and where in the API surface would you find it?"
- "Walk me through the SLO breach response ladder in the context of this scenario."
- "If you detected a TTL violation on a gossip relay that had already been delivered to 80% of peers, what would you do?"
- "Which regulatory anchor requires you to take this action, and what is the specific obligation it imposes?"
- "Show me where in the data model you would find the LICK signature for this record, and explain what HMAC-SHA256 and RSA-4096 mean in this context."

The candidate should practise citing module names, API endpoints, and regulatory anchors by memory. The viva panel will probe whether the candidate's understanding is doctrinal or merely procedural. A candidate who can only describe what to do, but cannot explain why the doctrine requires it, will score significantly below the pass threshold on the viva component.

The viva marking rubric rewards: (1) doctrinal fluency — the candidate speaks in sovereign doctrine language without hesitation; (2) evidence provenance — the candidate can trace every action to its anchor record; (3) escalation judgement — the candidate can identify, without prompting, when self-correction is appropriate and when escalation is mandatory; (4) regulatory literacy — the candidate can cite the relevant standard and the specific obligation it imposes.


## 10. Knowledge Map

The following matrix maps each Learning Outcome from the syllabus (`01-syllabus.md`) to the sections of this handbook that address it.

| LO reference | Learning outcome summary | Primary handbook section |
|---|---|---|
| LO-MT-P-01 | Articulate the seven pillars and the named components they govern | §2; §3.2 |
| LO-MT-P-02 | Describe `PeerGraph`, `GossipProtocol`, and `MTLSHandshake` and their respective modules | §4.1.1; §4.2.8; §4.3.8 |
| LO-MT-P-03 | Explain LICK signing at Practitioner tier | §3.4; §4.1.3; §4.2.3; §4.3.3 |
| LO-MT-P-04 | Apply the evidence SLO (90 s write, 300 s batch) | §5.3 |
| LO-MT-P-05 | Conduct daily health check across three modules | §5.1 |
| LO-MT-P-06 | Execute gossip relay orchestration within approved bounds | §5.2; §4.2.5 |
| LO-MT-P-07 | Apply the SLO breach response ladder | §5.3 |
| LO-MT-P-08 | Manage corridor entitlements | §5.4; §7 |
| LO-MT-P-09 | Conduct evidence completeness verification | §5.5 |
| LO-MT-P-10 | Map RFC 5246/8446, NIST SP 800-77, RFC 9000, ENISA, ISO/IEC 27033 to corridor obligations | §6.1–6.5 |
| LO-MT-P-11 | Describe `PeerScoreRubric` and the Practitioner obligation before eviction | §4.1.8; §4.2.9 |
| LO-MT-P-12 | Describe `DDoSShield` and `IngressThrottle` and their KorePulse dependency | §4.2.10; §4.3.9 |
| LO-MT-P-13 | Explain `NATTraversalKit`, `QuicMultiplexer`, and `CorridorSdn` | §4.2.10; §4.3.9; §4.3.10 |
| LO-MT-P-14 | Use `MeshForensicsKit` for post-incident reconstruction | §4.1.11 |
| LO-MT-P-15 | Apply escalation judgement criteria | §4.1.7; §4.2.7; §4.3.7; §5.3 Rung 3 |


## 11. Glossary

The following glossary defines terms as they are used in this handbook. Definitions are authoritative for the purpose of this credential and are consistent with the production codebase.

**Anchor.** A KoreChain transaction reference that binds a corridor evidence record to the sovereign ledger. An anchor confers immutability and timing-proof to the record.

**anchor_pending.** A boolean field set to `true` when an evidence record has been written but has not yet been anchored on KoreChain. A record with `anchor_pending=true` older than the SLO threshold (90 seconds for writes, 300 seconds for batches) is a breach event.

**Bond of Honour.** The standing personal obligation of every Kore Nation credential holder to act with integrity, to self-report failures, and to never suppress evidence gaps. The Bond of Honour is continuous; it cannot be paused or suspended.

**CASE_ELEVATED.** A Sentinel case designation indicating a sovereign-priority event requiring immediate action and Sovereign Auditor involvement. A CASE_ELEVATED does not close without countersignature from the Sovereign Auditor.

**CASE_OPEN.** A Sentinel case designation indicating an actionable anomaly requiring the Practitioner's response within the stated time limit. A CASE_OPEN that is not acknowledged within the time limit escalates automatically to CASE_ELEVATED.

**Corridor.** A sovereign channel connecting participants in the Kore Nation ecosystem. Each corridor has a name, an entitlement namespace, and a set of approved API surfaces. The Mesh & Transport corridor is identified by `corridor:production:mesh-transport`.

**Corridor Chamber.** The governance body responsible for approving changes to corridor configuration, entitlement scopes, and relay schedules. The Corridor Chamber acts above the Practitioner tier.

**CorridorSdn.** Software-defined networking overlay mapping corridors to physical and virtual network paths. The SDN configuration is attested periodically and must remain consistent with the `RouteTable` in `KoreMesh`.

**DDoSShield.** Rate-limiting ingress protection applied at the `KoreBridge` boundary. The shield evaluates each inbound connection against a rate-limit policy driven by KorePulse signals.

**EvictionPolicy.** Deterministic policy governing the removal of misbehaving peers from the corridor. The policy is applied only after a `PeerScoreRubric` review has been countersigned by the Practitioner.

**GossipProtocol.** Rate-limited gossip over libp2p/pubsub pattern. The gossip relay propagates messages across the peer graph within the approved TTL and fanout limits.

**IngressThrottle.** KorePulse-signal-driven throttle on sovereign ingress. The throttle enforces rate limits on inbound connections based on the current KorePulse signal.

**KoreChain.** The sovereign blockchain that serves as the immutable anchor ledger for all corridor evidence records. KoreChain produces a new block every 15 minutes.

**KoreBridge.** The anchor module responsible for mutual-TLS handshake with sovereign trust anchors. KoreBridge is the external boundary of the Mesh & Transport corridor.

**KoreChain.Validators (transport).** The anchor module responsible for rate-limited gossip, peer eviction, and ingress throttle on the Mesh & Transport corridor.

**KoreMesh.** The anchor module responsible for maintaining the live graph of peers with scores and liveness signals on the Mesh & Transport corridor.

**KorePulse.** The real-time signal service that provides current corridor load, DDoS risk, and regulatory hold signals to the IngressThrottle and DDoSShield systems.

**LICK.** The Layered Identity and Cryptographic Keyring standard governing all signing operations on the Kore Nation platform. At the Practitioner tier, the floor is HMAC-SHA256 and the ceiling is RSA-4096 via HSM.

**MeshForensicsKit.** Forensic toolkit that reconstructs the mesh state from archived telemetry traces. Used after incidents to verify the completeness of the anchor trail.

**MeshTelemetry.** Telemetry feed covering gossip fanout, end-to-end latency, and delivery guarantees on the Mesh & Transport corridor.

**MTLSHandshake.** Mutual-TLS handshake with sovereign trust anchors. Both client and server present certificates anchored to the sovereign trust hierarchy.

**NATTraversalKit.** STUN/TURN-style kit for sovereign edge ingress. Manages NAT traversal for peers that cannot establish direct connections.

**PeerGraph.** The live graph of peers with scores and liveness signals maintained by KoreMesh.

**PeerScoreRubric.** Normalised rubric composing latency score (30%), drop score (40%), and honesty score (30%) to produce a composite peer quality score.

**QuicMultiplexer.** QUIC-based multiplexer for validator duties. Manages QUIC streams used by validators for their duty traffic.

**RouteTable.** Dynamic route table selecting sovereign corridor paths. Updated automatically on peer liveness changes and manually on corridor configuration changes.

**Sentinel.** The sovereign incident and case management system. Sentinel produces CASE_OPEN and CASE_ELEVATED designations and routes them to the responsible operator tier.

**SessionResumptionCache.** Resumption cache storing mTLS session tickets to reduce handshake cost on peer reconnection.

**SLO.** Service Level Objective. The sovereign SLO for this corridor defines: write operations anchor within 90 seconds; batch compactions anchor within 300 seconds.

**TransportAttestation.** Periodic attestation of transport health and peer set. The default cadence is every 60 minutes.

**trust anchor.** A root or intermediate certificate in the sovereign PKI hierarchy whose signature is trusted without further verification. Only sovereign trust anchors are accepted in MTLSHandshake operations.


## 12. Regulatory Reference Summary

The following table provides a compact reference for the five regulatory anchors that govern the Mesh & Transport corridor, the Practitioner obligations they impose, and the module at which each obligation is enforced.

| Standard | Full name | Primary obligation | Enforcing module |
|---|---|---|---|
| RFC 5246 | The Transport Layer Security (TLS) Protocol Version 1.2 | mTLS handshake with TLS 1.2 minimum; TLS 1.1 and earlier must be terminated | KoreBridge |
| RFC 8446 | The Transport Layer Security (TLS) Protocol Version 1.3 | TLS 1.3 negotiation where supported; forward secrecy required | KoreBridge |
| NIST SP 800-77 Rev 1 | Guide to IPsec VPNs | IPsec SA validity verification every shift; no policy modifications below Engineer tier | All modules (overlay) |
| RFC 9000 | QUIC: A UDP-Based Multiplexed and Secure Transport | QUIC stream utilisation monitoring; 0-RTT resumption cache validity verification | KoreBridge (QuicMultiplexer) |
| ENISA | Guidelines on cryptographic algorithms and key management (current edition) | Cipher suite compliance verification quarterly; non-approved suites flagged within 24 h | KoreBridge; KoreMesh |
| ISO/IEC 27033 | Network security (all parts) | Quarterly entitlement audit; firewall review; annual recertification contribution | All modules |


## 13. Bond of Honour Standing Statement

The `KN-P-DLT-MT` credential is issued under the Bond of Honour of the Kore Nation Academy. The holder acknowledges:

1. Every action on the Mesh & Transport corridor is personal and attributable.
2. Evidence gaps are never suppressed; they are surfaced, documented, and anchored.
3. Escalation judgement is exercised honestly; a Practitioner who suppresses a CASE_ELEVATED commits a Bond breach.
4. Self-reporting of one's own errors is expected and honoured; concealment is not.
5. The credential does not convey immunity from audit; it conveys accountability.
6. The holder maintains competence for re-attestation as required by the syllabus cadence.

The Bond of Honour is not an examination formality. It is the operating principle of the sovereign corridor and the foundation on which Board, regulator, and sovereign-auditor scrutiny rests. The evidence trail — signed, anchored, retained for 7 years — is the materialization of the Bond of Honour in operational practice.



## 14. Operational Reference: Command Patterns

### 14.1 KoreMesh command patterns

The following command patterns form the Practitioner's operational toolkit for `KoreMesh`. They are provided here as reference; the laboratory runbook contains the full procedural context.

**Check peer graph completeness.**

```bash
korecli mesh-transport peers list \
  --corridor corridor:production:mesh-transport \
  --module koremesh \
  --filter liveness=DEAD \
  --out ./peers-dead-$(date +%Y%m%d-%H%M).json
```

Review the output for any DEAD peer without an eviction record. A DEAD peer without eviction is a governance gap.

**Run PeerScoreRubric review.**

```bash
korecli mesh-transport peer-score review \
  --corridor corridor:production:mesh-transport \
  --peer-id PEER_ID \
  --evidence-window 30m \
  --lick-sign auto \
  --out ./peer-score-review-PEER_ID-$(date +%Y%m%d-%H%M).json
```

Verify that the output JSON contains `composite_score` and that `score_currency=current` (score sourced within the last 5 minutes). Sign and anchor the output before initiating eviction.

**Submit manual anchor for a pending record.**

```bash
korecli mesh-transport anchor submit \
  --corridor corridor:production:mesh-transport \
  --module koremesh \
  --record-id KOREMESH_ID \
  --lick-sign auto
```

Wait for the response `anchor_status=confirmed` and record the `anchor_tx_id` in the shift log.

**Run TransportAttestation manually.**

```bash
korecli mesh-transport attest \
  --corridor corridor:production:mesh-transport \
  --module koremesh \
  --full-peer-set \
  --lick-sign auto \
  --out ./attestation-$(date +%Y%m%d-%H%M).json
```

Verify the output contains `peer_count`, `route_table_version`, and `anchor_pending=false` or an `anchor_tx_id`.

**Request MeshForensicsKit reconstruction.**

```bash
korecli mesh-transport forensics reconstruct \
  --corridor corridor:production:mesh-transport \
  --module koremesh \
  --window-start "2025-01-01T08:00:00Z" \
  --window-end "2025-01-01T09:00:00Z" \
  --out ./forensics-recon-$(date +%Y%m%d-%H%M).json
```

Review the reconstruction output for any gaps. Attach the output to the incident dossier and anchor.

### 14.2 KoreChain.Validators (transport) command patterns

**Check gossip metrics.**

```bash
korecli mesh-transport gossip metrics \
  --corridor corridor:production:mesh-transport \
  --module korechain_validators_transport \
  --window 1h \
  --out ./gossip-metrics-$(date +%Y%m%d-%H%M).json
```

Examine `fanout_p95`, `ttl_violation_count`, and `anti_amplification_events`. Zero violations and zero anti-amplification events is the expected baseline.

**Check eviction queue.**

```bash
korecli mesh-transport eviction queue \
  --corridor corridor:production:mesh-transport \
  --module korechain_validators_transport \
  --out ./eviction-queue-$(date +%Y%m%d-%H%M).json
```

For each peer in the queue with `composite_score` below threshold: verify score currency, countersign, and submit for eviction. For each peer with a regulatory hold flag: open a `CASE_OPEN` before proceeding.

**Check KorePulse throttle signal freshness.**

```bash
korecli mesh-transport throttle status \
  --corridor corridor:production:mesh-transport \
  --module korechain_validators_transport
```

Verify `signal_age_seconds < 300`. If `signal_age_seconds >= 600`, escalate to the engineer tier.

**Run NATTraversalKit session check.**

```bash
korecli mesh-transport nat sessions \
  --corridor corridor:production:mesh-transport \
  --module korechain_validators_transport \
  --filter status=FAILED \
  --out ./nat-failed-$(date +%Y%m%d-%H%M).json
```

Investigate any session with `status=FAILED` that has persisted for more than 3 minutes. Document in the shift log and open a `CASE_OPEN` if unresolved.

### 14.3 KoreBridge command patterns

**Check TLS session validity.**

```bash
korecli mesh-transport tls sessions \
  --corridor corridor:production:mesh-transport \
  --module korebridge_mesh_transport \
  --validate-trust-anchors \
  --out ./tls-sessions-$(date +%Y%m%d-%H%M).json
```

Review for any session with `trust_anchor_valid=false` or `trust_anchor_expiry_days < 30`. Terminate sessions with invalid anchors immediately and flag expiring anchors to the PKI service.

**Check DDoS metrics.**

```bash
korecli mesh-transport ddos metrics \
  --corridor corridor:production:mesh-transport \
  --module korebridge_mesh_transport \
  --window 1h \
  --baseline-compare \
  --out ./ddos-metrics-$(date +%Y%m%d-%H%M).json
```

Verify `block_rate_deviation_pct < 20` and `hash_collision_rate < 0.001`. Any value outside these bounds requires investigation.

**Check QUIC stream utilisation.**

```bash
korecli mesh-transport quic streams \
  --corridor corridor:production:mesh-transport \
  --module korebridge_mesh_transport \
  --out ./quic-streams-$(date +%Y%m%d-%H%M).json
```

Review `stream_utilisation_pct`. Streams above 80% utilisation are flagged for capacity review. Streams with `error_count > 0` are investigated and documented.

**Verify CorridorSdn configuration.**

```bash
korecli mesh-transport sdn status \
  --corridor corridor:production:mesh-transport \
  --module korebridge_mesh_transport \
  --compare-route-table
```

Verify `sdn_config_age_hours < 6` and `route_table_match=true`. Discrepancies trigger immediate re-attestation.


## 15. Operational Scenarios: Self-Study

The following scenarios are provided for self-study. They prepare the candidate for the viva and laboratory components. Worked answers appear in `05-case-scenarios.md`.

### Scenario 15.1

During a shift, the Practitioner calls `GET /v1/mesh-transport/koremesh/slo` and observes `breach_count_24h=3`. The three breaches all occurred between 02:00 and 03:00 during a compaction service maintenance window. Each breach resolved within 8 minutes.

**Study questions.**

1. Which rung of the SLO breach response ladder applies to each individual breach, and why?
2. Because all three breaches occurred in the same 60-minute window, what minimum response rung is required for the combined event?
3. What documentation must the Practitioner produce at shift end to satisfy sovereign evidence doctrine?
4. If the compaction service maintenance window was authorised and documented, does that eliminate the breach event, or merely contextualise it?

### Scenario 15.2

The Practitioner notices that the `PeerScoreRubric` composite score for a specific peer has been below the eviction threshold for the past 45 minutes, but no eviction review has been initiated. Investigation reveals that the scoring pipeline has a regulatory hold on this peer's entitlement namespace.

**Study questions.**

1. What is the Practitioner's immediate obligation upon discovering this situation?
2. Which regulatory anchor may have placed the hold, and what does that anchor say about escalation-before-eviction?
3. Can the Practitioner remove the regulatory hold? If not, who can, and how should the Practitioner document the situation?
4. What happens to the peer graph completeness metric while the peer is below threshold but not evicted?

### Scenario 15.3

The Practitioner observes that the DDoS block rate on `KoreBridge` has increased to 80% above the baseline. The increase coincides with a scheduled public network announcement by a counterparty corridor.

**Study questions.**

1. Which health-indicator threshold does this event trigger, and what is the mandatory immediate action?
2. The increase correlates with a known external event. Does that correlation exempt the Practitioner from the mandatory response procedure?
3. What evidence must the Practitioner produce before any `CASE_ELEVATED` can be closed?
4. If the bridge is isolated as part of the response, what must be verified before it is reconnected to the corridor?

### Scenario 15.4

A `MeshForensicsKit` post-incident reconstruction run reveals an anchor gap: 12 records from a 3-minute window have `anchor_tx_id=null` despite having been written 4 hours ago. The incident for which the reconstruction was run has already been closed.

**Study questions.**

1. What is the Practitioner's immediate obligation upon discovering the anchor gap?
2. The incident was already closed. What is the doctrinal implication of reopening it?
3. What is the maximum permissible age of a record without `anchor_tx_id`, and what does exceeding that age represent?
4. Describe the evidence record the Practitioner must produce to document the discovery and the remedial action.

### Scenario 15.5

During a quarterly entitlement audit, the Practitioner discovers that a persona holds `entitlement:mesh-transport:koremesh:write` but has not performed any `KoreMesh` write operation in the past 180 days. The persona's role description does not include KoreMesh write authority.

**Study questions.**

1. What is the Practitioner's obligation under ISO/IEC 27033 regarding this finding?
2. How many business days does the Practitioner have to flag the excess entitlement for removal?
3. The persona's account manager argues that the entitlement was granted "just in case". Is this a valid justification under sovereign doctrine?
4. Document the finding as it should appear in the quarterly audit record.


## 16. Re-attestation Requirements

The `KN-P-DLT-MT` credential requires re-attestation at the following intervals, as specified in the syllabus.

**Annual abbreviated re-attestation (month 12).**

The credential holder completes a 45-minute abbreviated assessment covering: any updated sovereign pillars, any revised named components added to the corpus since initial credentialing, and current evidence of operational practice (shift logs, evidence completeness reports, and Sentinel case history for the preceding 12 months). Failure to complete the abbreviated re-attestation within 30 days of the due date places the credential in "lapsed" status. A lapsed credential cannot be cited on a corridor deployment until reinstated.

**Full renewal assessment (month 24).**

The credential holder completes the full assessment cycle: written paper (45%), laboratory exercise (40%), and viva (15%). The full renewal is mandatory and cannot be replaced by the abbreviated re-attestation. Evidence produced in the two years since initial credentialing counts toward the laboratory and viva components.

The re-attestation cadence is sovereign doctrine; it is not negotiable and is not subject to waiver except by a formal Board of Examiners resolution citing specific institutional grounds. A waiver is recorded in the credential register and is itself anchored on KoreChain. A waiver that is not anchored does not reduce the credential holder's liability.

The Practitioner should maintain a personal evidence portfolio throughout the credential period. The portfolio comprises: monthly evidence completeness reports, quarterly entitlement audit records, Sentinel case dossiers (all CASE_ELEVATED), and shift log summaries for each operational month. This portfolio is presented at both the annual re-attestation and the month-24 full renewal.



## 17. Worked Procedure: Full Shift Walkthrough

The following section walks through a complete representative Practitioner shift for the Mesh & Transport corridor. The shift runs from 08:00 to 16:00 UTC. All commands, observations, and actions are described as they would appear in a training environment or laboratory simulation.

### 17.1 Shift open (08:00 UTC)

The Practitioner opens the shift log and records the shift start time and persona handle.

```
SHIFT LOG — 2025-01-15 — 08:00 UTC
Persona: practitioner:mesh-transport:alpha
Corridor: corridor:production:mesh-transport
Shift start: 2025-01-15T08:00:00Z
Bond of Honour acknowledged: Y
```

**Step 1 — KoreMesh health check.**

```
> korecli mesh-transport koremesh status
health: OK
peer_count: 47
peer_completeness: 98.7%
anchor_lag_p95_seconds: 43
open_sentinel_cases: 0
route_table_version: v2025.015.0043
last_attestation_age_minutes: 12
```

All indicators within healthy bounds. Record in shift log: "KoreMesh healthy at shift open. Peer completeness 98.7%, anchor lag p95 43 s."

**Step 2 — KoreMesh peers scan.**

```
> korecli mesh-transport peers list --filter liveness=DEAD
peer_id: peer:corridor:mesh:0047
  liveness: DEAD
  last_seen: 2025-01-15T05:33:00Z
  eviction_record: null
```

One DEAD peer (0047) without an eviction record. The Practitioner initiates a `PeerScoreRubric` review.

```
> korecli mesh-transport peer-score review \
    --peer-id peer:corridor:mesh:0047 \
    --evidence-window 30m \
    --lick-sign auto
composite_score: 14.2
threshold: 60.0
score_currency: current
latency_score: 18.0 (weight 30%)
drop_score: 12.0 (weight 40%)
honesty_score: 15.0 (weight 30%)
review_id: PSSR-20250115-0047-001
```

Composite score 14.2 is well below threshold 60.0. Score is current. No regulatory hold flags present. The Practitioner countersigns the review and initiates eviction.

```
> korecli mesh-transport eviction submit \
    --peer-id peer:corridor:mesh:0047 \
    --rubric-review-id PSSR-20250115-0047-001 \
    --lick-sign auto
eviction_id: EVC-20250115-0047-001
anchor_pending: true
recorded_at: 2025-01-15T08:09:14Z
```

Shift log entry: "Peer 0047 DEAD without eviction record. PeerScoreRubric review PSSR-20250115-0047-001 — composite 14.2 vs threshold 60.0. Eviction submitted EVC-20250115-0047-001, anchor pending."

**Step 3 — KoreMesh SLO check.**

```
> korecli mesh-transport koremesh slo
breach_count_24h: 1
last_breach_at: 2025-01-15T03:17:00Z
last_breach_lag_seconds: 97
last_breach_resolved_at: 2025-01-15T03:21:00Z
```

One breach last night; resolved in 4 minutes. This is Rung 1 (self-corrected). Shift log entry: "SLO breach noted: 2025-01-15T03:17Z, lag 97 s, resolved 03:21Z — Rung 1 self-corrected. No CASE_OPEN required."

**Step 4 — KoreChain.Validators health check.**

```
> korecli mesh-transport korechain_validators_transport status
health: OK
gossip_rate_msgs_per_sec: 4.3
gossip_rate_baseline: 4.1
gossip_rate_deviation_pct: 4.9
throttle_signal_age_seconds: 92
fanout_p95: 7
fanout_max_configured: 10
ttl_violation_count_1h: 0
```

All indicators healthy. Throttle signal is 92 seconds old — well within the 300-second threshold. Record in shift log.

**Step 5 — KoreBridge health check.**

```
> korecli mesh-transport korebridge_mesh_transport status
health: OK
active_tls_sessions: 44
active_tls_sessions_baseline: 43
ddos_block_rate_per_min: 0.3
ddos_block_rate_baseline: 0.4
ddos_block_rate_deviation_pct: -25.0
quic_stream_error_rate_pct: 0.02
sdn_config_age_hours: 2.4
```

All indicators healthy. DDoS block rate below baseline — no concern. Record in shift log.

**Step 6 — TLS session trust-anchor check.**

```
> korecli mesh-transport tls sessions --validate-trust-anchors
sessions_checked: 44
sessions_valid: 44
sessions_invalid: 0
sessions_expiring_within_30_days: 1
  session_id: TLS-20250115-0031
  trust_anchor_ref: ta:sovereign:bridge:ext-counterparty-alpha
  expiry_date: 2025-02-12
  days_remaining: 28
```

One trust anchor expiring in 28 days. Shift log entry: "TLS session TLS-20250115-0031 — trust anchor ta:sovereign:bridge:ext-counterparty-alpha expires 2025-02-12 (28 days). Flagged to PKI service for renewal."

**Step 7 — Anchor completeness check.**

```
> korecli mesh-transport evidence-audit \
    --corridor corridor:production:mesh-transport \
    --since 15m \
    --check anchor_pending
records_checked: 312
records_pending: 1
  record_id: EVC-20250115-0047-001
  anchor_pending: true
  age_minutes: 6
```

The eviction record submitted in Step 2 is still pending at 6 minutes. This is within the 90-second SLO breach threshold for a new anchor (6 minutes = 360 seconds; the SLO is 90 seconds for writes). This is a Rung 2 SLO breach scenario — the record is a write that has exceeded 90 seconds without anchoring. The Practitioner opens a `CASE_OPEN` and manually requeues the anchor.

```
> korecli mesh-transport anchor submit \
    --module korechain_validators_transport \
    --record-id EVC-20250115-0047-001 \
    --lick-sign auto
anchor_status: confirmed
anchor_tx_id: KCTX-20250115-09241
anchor_block_height: 482301
```

Shift log entry: "EVC-20250115-0047-001 anchor overdue (6 min). Manual anchor submitted. Confirmed KCTX-20250115-09241 at block 482301. CASE_OPEN opened for SLO breach Rung 2 — resolved."

**Step 8 — Shift log sign-off (08:17 UTC).**

```
SHIFT LOG — 2025-01-15 — Health check complete
Duration: 08:00–08:17 UTC
Findings:
  1. Peer 0047 DEAD, eviction initiated — EVC-20250115-0047-001 — anchored KCTX-20250115-09241
  2. SLO breach 03:17Z — Rung 1, self-corrected
  3. TLS trust anchor expiring 28 days — flagged to PKI
  4. Eviction anchor overdue — manual requeue — CASE_OPEN opened and resolved
All checks complete. No unresolved anomalies at 08:17 UTC.
Signed: LICK:practitioner:mesh-transport:alpha:HMAC-SHA256
Anchor pending: Y — shift log to be anchored on next block
```

This walkthrough illustrates the complete scope of a routine shift health check. In a typical shift, the health check consumes 15–20 minutes; the remainder of the shift is spent monitoring, managing Sentinel cases, and preparing documentation for end-of-day completeness verification. No shift action is too small to document; the Bond of Honour requires that the evidence trail is complete and continuous.



## 18. Key Numbers and Thresholds at a Glance

The following reference table consolidates every threshold defined in this handbook, providing a quick study reference for examination preparation.

| Parameter | Value | Source |
|---|---|---|
| Evidence retention period | 7 years | Sovereign doctrine |
| KoreChain block interval | 15 minutes | Sovereign doctrine |
| Write anchor SLO | 90 seconds | §5.3 |
| Batch compaction anchor SLO | 300 seconds | §5.3 |
| Bond of Honour | Continuous | Sovereign doctrine |
| LICK floor | HMAC-SHA256 | §4.1.1 |
| LICK ceiling | RSA-4096 (HSM) | §4.1.1 |
| Peer graph completeness — Warning | 80–94% | §4.1.6 |
| Peer graph completeness — Critical | <80% | §4.1.6 |
| Eviction rate — Warning | 2–5 per hour | §4.1.6 |
| Eviction rate — Critical | >5 per hour | §4.1.6 |
| TransportAttestation cadence (default) | 60 minutes | §4.1.10 |
| TransportAttestation investigation threshold | 70 minutes since last | §4.1.10 |
| SessionResumptionCache hit rate — Warning | 70–89% | §4.1.6 |
| SessionResumptionCache hit rate — Critical | <70% | §4.1.6 |
| GossipProtocol fanout max deviation — Warning | 95–110% of configured max | §4.2.6 |
| GossipProtocol fanout max deviation — Critical | >110% of configured max | §4.2.6 |
| KorePulse signal freshness — Warning | 5–10 min | §4.2.6 |
| KorePulse signal freshness — Critical | >10 min | §4.2.6 |
| NATTraversalKit session failure re-establishment window | 3 minutes | §4.2.5 |
| DDoSShield block rate deviation — Warning | ±20–50% | §4.3.6 |
| DDoSShield block rate deviation — Critical | >±50% | §4.3.6 |
| Hash-collision rate — Warning | 0.1–1% | §4.3.6 |
| Hash-collision rate — Critical | >1% | §4.3.6 |
| Trust anchor expiry warning horizon | 30 days | §4.3.5 |
| CorridorSdn staleness — Warning | 6–12 hours | §4.3.6 |
| CorridorSdn staleness — Critical | >12 hours | §4.3.6 |
| QUIC stream utilisation — capacity review threshold | 80% | §14.3 |
| Entitlement excess removal window | 5 business days | §5.4 |
| Entitlement renewal — annual | Every 12 months | §5.4 |
| Annual re-attestation — abbreviated assessment | Month 12 | §16 |
| Full renewal assessment | Month 24 | §16 |
| Lapsed credential re-entry window | 30 days past due date | §16 |
| SLO breach — Rung 1 wait period | 5 minutes | §5.3 |
| SLO breach — Rung 2 CASE_OPEN resolution window | 15 minutes | §5.3 |
| Relay window commencement window | 30 seconds after block boundary | §5.2 |
| Relay partial delivery — minimum threshold | 90% of live peers | §5.2 |

| Corridor entitlement audit cadence | Quarterly | §5.4 |
| Cipher suite compliance review cadence | Quarterly | §6.4 |
| Trust-anchor validity check cadence | Quarterly | §4.3.5 |
| MeshForensicsKit post-CASE_ELEVATED run | Mandatory after closure | §4.1.11 |
| Evidence completeness — daily | Shift end | §5.5 |
| Evidence completeness — weekly | Week end | §5.5 |
| Evidence completeness — monthly | Month end | §5.5 |
| IPsec SA lapse — escalation tier | Engineer | §6.2 |
| Self-granted entitlement — consequence | Bond breach, CASE_ELEVATED, Board self-report | §5.4 |


*End of handbook. Credential reference: KN-CM-DLT-MT-P-001. Version: current.*

