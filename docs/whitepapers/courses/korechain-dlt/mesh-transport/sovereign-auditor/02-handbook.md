# KoreChain-DLT — Mesh & Transport — Sovereign Auditor (KN-SA-DLT-MT) — Student Handbook

## 1. Abstract

This student handbook is the sovereign institutional textbook for the KoreChain-DLT Mesh and Transport Sovereign Auditor credential (`KN-SA-DLT-MT`, reference `KN-CM-DLT-MT-SA-001`). It is authored from the production codebase and sovereign operating doctrine of the Kore Nation and carries the Sovereign Auditor candidate from prerequisite literacy to doctrinal and practical competence at the highest credential tier within this track.

The handbook covers the anchor modules — KoreMesh, KoreChain.Validators (transport), KoreBridge (mesh transport) — and the sovereign doctrine that binds them. Every concept is anchored to a named subsystem; every claim is referenced to production code, a sovereign standard, or a regulatory instrument. The handbook is the examiner's marking reference, the faculty calibration text, and the candidate's study companion throughout the twenty-two week programme.

At the Sovereign Auditor tier, the candidate is not merely a practitioner: the candidate carries a doctrinal obligation to audit, to find, to report, and to stand behind findings under Board scrutiny. This handbook is therefore written from the auditor's perspective. Module deep-dives describe not only what each subsystem does but what the auditor must examine, what completeness means for transport evidence, what constitutes a red flag, and how audit findings are escalated to the Board of Examiners.

The handbook adopts sovereign institutional prose throughout: third-person, formal present tense, British English. Commands appear in fenced code blocks. State machines, role matrices, obligation tables, and severity matrices appear as Markdown tables. Doctrinal statements appear as numbered lists. No placeholders, no decorative diagrams, and no informal register are employed.

The handbook is part of the six-artefact credential pack: `01-syllabus.md`, `02-handbook.md` (this document), `03-lab-runbook.md`, `04-mock-exam.md`, `05-case-scenarios.md`, and `06-instructor-guide.md`. All six artefacts together constitute the credential pack for `KN-SA-DLT-MT`.

The sovereign evidence retention floor is seven years for all moderation bundles, audit opinions, AuditBundle archives, and Board-level findings produced under this credential. Working submissions are retained for twenty-four months. Any record touched by an appeal or a Bond of Honour inquiry is retained until the relevant process is formally closed.

---

## 2. Sovereign Pillars

1. Libp2p / gRPC hybrid transport with mTLS.
2. Gossip discipline — rate, TTL, anti-amplification.
3. Peer scoring and eviction doctrine.
4. NAT traversal and sovereign edge ingress.
5. Transport observability and sovereign routing metrics.
6. DDoS posture and throttled ingress via KorePulse signals.
7. Evidence must survive Board, regulator, and sovereign-auditor scrutiny.

These seven pillars form the doctrinal backbone of the Mesh and Transport track. Every audit procedure in this handbook maps to one or more of them. The Sovereign Auditor must be able to cite the relevant pillar for any finding, any red flag, and any remediation recommendation without hesitation and without reference to external notes.

---

## 3. Doctrinal Context

### 3.1 The Auditor's Mandate in the Mesh and Transport Track

The Sovereign Auditor exists because the Kore Nation operates the Mesh and Transport corridor as a fiduciary instrument of sovereign settlement. Unlike a practitioner who acts on the corridor, the Sovereign Auditor examines whether those actions were performed correctly, completely, and in compliance with doctrine, regulatory anchors, and the Bond of Honour. The auditor's mandate is explicitly adversarial to complacency: the auditor assumes that gaps exist until evidence demonstrates otherwise.

The Sovereign Auditor's mandate within the Mesh and Transport track covers three distinct planes of examination. The first plane is technical: did every transport event produce a correctly formed, LICK-signed evidence record? The second plane is procedural: did each record follow the correct chain-of-custody from capture to KoreChain anchor within the sovereign SLO? The third plane is doctrinal: does the aggregate evidence posture of the corridor satisfy the regulatory anchors, the sovereign pillars, and the Bond of Honour obligations applicable to the credential holder and the operating personnel?

A finding on any plane is a Board-level finding. The Sovereign Auditor does not suppress findings on grounds of operational inconvenience. Every finding is documented in a numbered, timestamped AuditBundle entry, transmitted to the Board of Examiners, and retained for seven years.

The Bond of Honour is absolute. The Sovereign Auditor who discovers a breach and fails to report it is themselves in breach. No mitigating circumstance overrides the reporting obligation.

### 3.2 The Mesh and Transport Track: Auditor's Structural View

The Mesh and Transport track — subtitle: KoreMesh peer-to-peer gossip, transport security, and sovereign routing — operates three sovereign control surfaces: KoreMesh, KoreChain.Validators (transport), and KoreBridge (mesh transport). Each surface is a distinct audit scope with its own data model, API surfaces, canonical state codes, and evidence obligations.

From an audit perspective, the track is a chain of trust: a transport event originates in KoreMesh's peer graph, propagates through KoreChain.Validators (transport) via the GossipProtocol, crosses KoreBridge (mesh transport) over an MTLSHandshake-authenticated channel, and concludes with a KoreChain anchor transaction. The auditor's job is to verify that every link in that chain is intact, attributable, and correctly timed.

The canonical evidence SLO is ninety seconds for write operations and three hundred seconds for batch compactions. Any anchor transaction recorded beyond the SLO without a documented sovereign compaction-lag waiver is an automatic audit finding. The KoreChain anchoring cadence is every fifteen minutes at minimum; the auditor confirms this cadence is maintained by reviewing the `anchor_tx_id` timestamps across all active corridors.

LICK signing uses HMAC-SHA256 for message authentication codes and RSA-4096 for asymmetric signing operations. The auditor verifies that every evidence record submitted to KoreMesh, KoreChain.Validators (transport), or KoreBridge (mesh transport) carries a valid LICK-signed `Authorization` header and that the key family handle (`lick-family:*`) is recorded in the evidence envelope.

### 3.3 Regulatory Posture and Audit Obligations

The Mesh and Transport track is anchored to five sovereign standards, each carrying specific audit obligations:

1. **RFC 5246 / RFC 8446 (TLS 1.2 / 1.3).** The auditor verifies that all mTLS connections use cipher suites compliant with RFC 8446 TLS 1.3 as the preferred version, with RFC 5246 TLS 1.2 permitted only where documented legacy interoperability requires it. Connections using deprecated cipher suites are a Severity-2 finding.

2. **NIST SP 800-77 Rev 1 (IPsec VPNs).** Where IPsec tunnels underpin sovereign corridor routing, the auditor confirms key lifetimes, rekey intervals, and algorithm selection comply with NIST SP 800-77 Rev 1 recommendations. Expired keying material without a documented renewal record is a Severity-2 finding.

3. **RFC 9000 (QUIC) — transport-layer multiplexing.** The QuicMultiplexer subsystem in KoreBridge (mesh transport) is audited against RFC 9000 conformance. The auditor confirms stream multiplexing does not allow transport events for one corridor to contaminate another corridor's evidence stream. Cross-corridor stream leakage is a Severity-1 finding.

4. **ENISA guidelines on secure communications.** The auditor reviews the corridor's communications security posture against ENISA recommendations for key management, certificate rotation cadence, and incident response procedures for compromised transport keys. Absent rotation records are a Severity-2 finding.

5. **ISO/IEC 27033 (Network security).** The auditor confirms that network segmentation, ingress controls, and the DDoSShield configuration collectively satisfy ISO/IEC 27033 Part 3 (reference networking scenarios) and Part 4 (securing communications between networks using security gateways). Misconfigured ingress is a Severity-2 finding.

### 3.4 Failure Modes the Auditor Guards Against

The handbook is structured defensively. Each module deep-dive is organised around the failure modes that the Kore Nation has identified as material risks in the Mesh and Transport track:

- **PeerGraph state divergence.** The live peer graph holds liveness and scoring signals. If the graph diverges from KoreChain's anchored state, routing decisions are made on stale data. The auditor confirms divergence windows are within the SLO.
- **GossipProtocol rate violation.** Rate-limited gossip over the libp2p/pubsub pattern must not exceed configured TTL or amplification limits. The auditor reviews gossip event logs for burst patterns that breach the anti-amplification threshold.
- **MTLSHandshake trust-anchor drift.** Sovereign trust anchors must be current. Expired or unrotated trust anchors are an immediate Severity-1 finding; the corridor must be suspended until the anchors are renewed.
- **PeerScoreRubric miscalibration.** The normalised rubric composing latency, drop, and honesty must use current, validated weights. Rubric weight changes without a Board-ratified configuration change record are a Severity-2 finding.
- **EvictionPolicy determinism failure.** Deterministic eviction of misbehaving peers requires that eviction decisions be reproducible from the evidence record. Any eviction that cannot be reconstructed from the AuditBundle is a Severity-2 finding.
- **MeshTelemetry gap.** Telemetry on fanout, latency, and delivery guarantees must be continuous. A gap in the telemetry stream is a Severity-3 finding unless a documented maintenance window covers it.
- **Unanchored transport events.** Any transport event with `anchor_pending=true` beyond the SLO without a compaction-lag waiver is a Severity-2 finding. The auditor queries the KoreChain reader and cross-references with the evidence database.
- **Broken correlation-ID chain.** Every transport event carries a `correlation_id` that must be traceable from the originating PeerGraph event through to the final KoreChain anchor. A broken chain is a Severity-1 finding.

Each failure mode has a defending discipline; each discipline has a named subsystem; each subsystem is covered in the module deep-dives below.

---

## 4. Module Deep-Dives — Auditor Perspective

### 4.1 KoreMesh — Audit Scope and Procedures

#### 4.1.1 Purpose and Audit Charter

KoreMesh is the sovereign control surface responsible for maintaining the live peer graph with scores and liveness signals. Its audit charter — from the Sovereign Auditor's perspective — is threefold: (1) confirm that every peer graph mutation is recorded with a LICK-signed evidence record; (2) confirm that every record is anchored to KoreChain within the SLO; (3) confirm that the aggregate state of the peer graph is consistent with the anchored state on KoreChain.

Every production action on KoreMesh is LICK-signed, timestamped, and anchored within the sovereign evidence SLO (ninety seconds for writes; three hundred seconds for batch compactions). No operation completes without an anchor reference except under a documented sovereign compaction-lag waiver. The auditor treats an absent waiver for an out-of-SLO anchor as a prima-facie finding.

#### 4.1.2 Subsystems Under Audit: KoreMesh

| Subsystem | Description | Audit Obligation |
|---|---|---|
| `PeerGraph` | Live graph of peers with scores and liveness signals | Verify mutation records, anchor times, and state-code transitions |
| `PeerScoreRubric` | Normalised rubric composing latency, drop, and honesty | Verify rubric weights match the Board-ratified configuration |
| `RouteTable` | Dynamic route table selecting sovereign corridor paths | Verify route selections are anchored and reproducible |
| `TransportAttestation` | Periodic attestation of transport health and peer set | Verify attestation cadence and completeness |
| `SessionResumptionCache` | Resumption cache reducing handshake cost | Verify cache entries do not circumvent the MTLSHandshake audit trail |

#### 4.1.3 Canonical Data Model — KoreMesh

| Field | Type | Meaning | Retention |
|---|---|---|---|
| `koremesh_id` | UUIDv4 PK | Primary identifier for the evidence record | 7 years |
| `corridor_ref` | varchar(64) | Corridor or routing reference | 7 years |
| `persona_ref` | varchar(128) | Responsible persona handle | 7 years |
| `state_code` | smallint | Canonical state ordinal (0=REJECTED, 1=ACCEPTED, 2=PENDING, 3=ANCHORED) | 7 years |
| `evidence_ref` | varchar(256) | Signed artefact or witness record pointer | 7 years |
| `anchor_tx_id` | varchar(128) | KoreChain anchor transaction reference | 7 years |
| `anchor_pending` | boolean | True if anchor SLO not yet met | 7 years |
| `correlation_id` | varchar(128) | Correlation identifier linking to originating transport event | 7 years |
| `lick_key_ref` | varchar(128) | LICK key family handle used to sign this record | 7 years |
| `recorded_at` | timestamptz | Timestamp of capture or state change | 7 years |

The auditor retrieves records using the sovereign API surface. The canonical audit query uses the corridor reference and a time window:

```bash
korecli mesh-transport evidence list \
  --corridor corridor:production:mesh-transport \
  --from "2026-04-01T00:00:00Z" \
  --to "2026-04-29T23:59:59Z" \
  --module koremesh \
  --out ./audit/koremesh-evidence-window.json
```

The auditor confirms that the returned set contains no gaps in `recorded_at` timestamps exceeding the SLO, that every record has a populated `anchor_tx_id`, and that every `correlation_id` traces to a complete chain.

#### 4.1.4 Audit Procedures — PeerGraph

The PeerGraph subsystem maintains the live graph of peers with their scores and liveness signals. The auditor's procedures for PeerGraph are as follows.

**Step 1: Retrieve the PeerGraph mutation log for the audit window.**

```bash
korecli mesh-transport evidence list \
  --corridor corridor:production:mesh-transport \
  --concept peergraph \
  --from $AUDIT_FROM \
  --to $AUDIT_TO \
  --out ./audit/peergraph-mutations.json
```

**Step 2: Verify anchor completeness.**

The auditor confirms that every mutation record has `anchor_pending=false` and a non-null `anchor_tx_id`. Records with `anchor_pending=true` that are older than the SLO are recorded as audit findings at Severity 2.

```bash
korecli mesh-transport evidence verify-anchors \
  --input ./audit/peergraph-mutations.json \
  --slo-seconds 300 \
  --out ./audit/peergraph-anchor-gaps.json
```

**Step 3: Verify correlation-ID chain integrity.**

The auditor traces each `correlation_id` from the PeerGraph mutation record through to the KoreChain anchor. A break in the chain — where a `correlation_id` in a downstream record does not match the `correlation_id` in the originating PeerGraph record — is a Severity-1 finding.

```bash
korecli mesh-transport audit trace-correlation \
  --input ./audit/peergraph-mutations.json \
  --chain-reader chain.production.mesh-transport.kore.net \
  --out ./audit/peergraph-correlation-trace.json
```

**Step 4: Verify LICK-signature validity.**

The auditor confirms that every record is signed by a LICK key family registered to the responsible persona. A record signed by an unregistered or expired key is a Severity-1 finding.

```bash
korecli lick verify-batch \
  --input ./audit/peergraph-mutations.json \
  --key-registry lick-registry:production:mesh-transport \
  --out ./audit/peergraph-lick-verification.json
```

**Step 5: Produce the PeerGraph audit section of the AuditBundle.**

The output files from Steps 1–4 are compiled into the `AuditBundle` under the `peergraph` section. The AuditBundle entry must record: total records reviewed; records with anchor gaps; records with correlation failures; records with LICK failures; the auditor's finding code; and the recommended remediation.

**Completeness Criteria — PeerGraph.**

- All PeerGraph mutation records for the audit window are retrieved and accounted for.
- Zero records have `anchor_pending=true` beyond the SLO without a waiver.
- Zero correlation-ID breaks exist in the chain from PeerGraph to KoreChain.
- Zero LICK-signature failures exist.
- The `recorded_at` timestamp sequence has no unexplained gaps exceeding the SLO.

**Red Flags — PeerGraph.**

- More than five percent of records in any twenty-four-hour window show `anchor_pending=true` at retrieval time. This suggests a systemic compaction failure and triggers a SovereignIntervention review.
- Any record with `state_code=0` (REJECTED) that is not accompanied by a documented rejection reason and a follow-on resolution record. This constitutes an incomplete evidence chain.
- A PeerGraph mutation record whose `persona_ref` does not correspond to an active entitlement at the time of the `recorded_at` timestamp. This is a potential Bond of Honour matter.
- Any `correlation_id` that appears in more than one originating PeerGraph record within the same audit window. Duplicate correlation identifiers indicate a software defect or a deliberate evidence manipulation; both are Severity-1 findings.
- A gap of more than fifteen minutes between successive KoreChain anchor transactions for any active corridor, without a compaction-lag waiver. This violates the sovereign anchoring cadence.

#### 4.1.5 Audit Procedures — PeerScoreRubric

The PeerScoreRubric maintains the normalised rubric that composes latency, drop rate, and honesty scores for each peer in the graph. The auditor's procedures are as follows.

**Step 1: Retrieve the current Board-ratified PeerScoreRubric configuration.**

```bash
korecli mesh-transport config get \
  --corridor corridor:production:mesh-transport \
  --concept peerscorerubrric \
  --out ./audit/peerscorerubrric-config.json
```

**Step 2: Verify that the live configuration matches the Board-ratified version.**

The auditor computes a SHA-256 hash of the live configuration and compares it to the hash recorded in the most recent Board ratification record. A mismatch is a Severity-2 finding.

**Step 3: Verify that all rubric weight changes in the audit window have corresponding Board-ratified configuration change records.**

Any change to latency weight, drop-rate weight, or honesty weight that is not accompanied by a signed Board ratification record is a Severity-2 finding.

**Step 4: Verify that eviction decisions made in the audit window are reproducible from the rubric.**

The auditor selects a sample of ten eviction events and replays them against the rubric configuration that was active at the time of each eviction. If any eviction decision cannot be reproduced, the finding is Severity-1.

**Completeness Criteria — PeerScoreRubric.**

- Live configuration hash matches the Board-ratified version.
- All weight changes have Board-ratified change records.
- All sampled eviction decisions are reproducible from the configuration.

**Red Flags — PeerScoreRubric.**

- Live configuration hash does not match the Board-ratified version.
- Any eviction decision that cannot be reproduced from the audit-time configuration.
- A configuration that assigns zero weight to the honesty component, which would disable the anti-manipulation signal.

#### 4.1.6 Audit Procedures — RouteTable

The RouteTable maintains the dynamic route table that selects sovereign corridor paths. The auditor's procedures are as follows.

**Step 1: Retrieve all RouteTable update records for the audit window.**

```bash
korecli mesh-transport evidence list \
  --corridor corridor:production:mesh-transport \
  --concept routetable \
  --from $AUDIT_FROM \
  --to $AUDIT_TO \
  --out ./audit/routetable-updates.json
```

**Step 2: Confirm that every route update carries a valid KoreChain anchor.**

Routes that were applied without anchoring may indicate an out-of-band configuration change, which is a Severity-2 finding.

**Step 3: Confirm that the correlation-ID chain links route updates to the originating PeerGraph events.**

A route update that cannot be traced to a PeerGraph event suggests that a route was installed without a legitimate peer-graph trigger, which is a Severity-1 finding.

**Completeness Criteria — RouteTable.**

- All route updates are anchored to KoreChain within the SLO.
- All route updates trace to legitimate PeerGraph events via `correlation_id`.

**Red Flags — RouteTable.**

- A route update with no originating PeerGraph correlation.
- A route update that routes traffic to a peer with a score below the configured eviction threshold.

#### 4.1.7 Audit Procedures — TransportAttestation

TransportAttestation produces periodic attestations of transport health and the current peer set. The auditor's procedures are as follows.

**Step 1: Retrieve all TransportAttestation records for the audit window.**

```bash
korecli mesh-transport evidence list \
  --corridor corridor:production:mesh-transport \
  --concept transportattestation \
  --from $AUDIT_FROM \
  --to $AUDIT_TO \
  --out ./audit/transportattestation-records.json
```

**Step 2: Confirm attestation cadence.**

TransportAttestation records should appear at the configured interval. The auditor confirms that no interval in the audit window exceeds one and a half times the configured cadence. Gaps exceeding this threshold are a Severity-3 finding; gaps exceeding twice the cadence are a Severity-2 finding.

**Step 3: Confirm the peer-set snapshot in each attestation is consistent with the PeerGraph state at the attestation timestamp.**

The auditor cross-references each attestation's peer-set snapshot with the PeerGraph mutation log. Discrepancies indicate that attestations are being generated from stale data, which is a Severity-2 finding.

**Completeness Criteria — TransportAttestation.**

- Attestation records cover the full audit window with no unexplained gaps.
- Peer-set snapshots in each attestation are consistent with the PeerGraph state at the attestation timestamp.

#### 4.1.8 Audit Procedures — SessionResumptionCache

The SessionResumptionCache reduces handshake cost by caching session tickets. The auditor's concern is that the cache does not bypass the MTLSHandshake audit trail or permit sessions from evicted or expired peers to resume without re-authentication.

**Step 1: Retrieve all session resumptions in the audit window.**

```bash
korecli mesh-transport evidence list \
  --corridor corridor:production:mesh-transport \
  --concept sessionresumptioncache \
  --from $AUDIT_FROM \
  --to $AUDIT_TO \
  --out ./audit/session-resumptions.json
```

**Step 2: Cross-reference each resumed session against the peer's current PeerScoreRubric score.**

Any session resumed for a peer whose score fell below the eviction threshold between the original handshake and the resumption is a Severity-1 finding: the cache has permitted a peer that should have been evicted to maintain a transport session.

**Step 3: Verify that session ticket lifetimes do not exceed the configured maximum.**

Tickets that outlive their configured maximum validity window indicate a misconfiguration of the SessionResumptionCache, which is a Severity-3 finding.

**Completeness Criteria — SessionResumptionCache.**

- No session resumed for a peer whose score fell below the eviction threshold.
- All session ticket lifetimes are within the configured maximum.

---

### 4.2 KoreChain.Validators (transport) — Audit Scope and Procedures

#### 4.2.1 Purpose and Audit Charter

KoreChain.Validators (transport) is the sovereign control surface responsible for the rate-limited gossip protocol over the libp2p/pubsub pattern. Its audit charter — from the Sovereign Auditor's perspective — is to confirm that gossip events are correctly rate-limited, that their anti-amplification controls are functioning, that eviction decisions are deterministic and reproducible, and that all evidence records are anchored within the SLO.

Every production action on KoreChain.Validators (transport) is LICK-signed, timestamped, and anchored on KoreChain within the sovereign evidence SLO. The auditor treats any anchor gap without a waiver as a prima-facie finding.

#### 4.2.2 Subsystems Under Audit: KoreChain.Validators (transport)

| Subsystem | Description | Audit Obligation |
|---|---|---|
| `GossipProtocol` | Rate-limited gossip over libp2p/pubsub pattern | Verify rate compliance, TTL compliance, and anti-amplification |
| `EvictionPolicy` | Deterministic eviction of misbehaving peers | Verify eviction decisions are reproducible and anchored |
| `IngressThrottle` | KorePulse-signal-driven throttle on sovereign ingress | Verify throttle events correlate with KorePulse signals |
| `NATTraversalKit` | STUN/TURN-style kit for sovereign edge ingress | Verify traversal records and trust-anchor validity |
| `MeshForensicsKit` | Forensic toolkit reconstructing mesh state from traces | Verify forensic records are available and complete |

#### 4.2.3 Canonical Data Model — KoreChain.Validators (transport)

| Field | Type | Meaning | Retention |
|---|---|---|---|
| `korechain_vali_id` | UUIDv4 PK | Primary identifier | 7 years |
| `corridor_ref` | varchar(64) | Corridor or routing reference | 7 years |
| `persona_ref` | varchar(128) | Responsible persona handle | 7 years |
| `state_code` | smallint | Canonical state ordinal | 7 years |
| `evidence_ref` | varchar(256) | Signed artefact or witness record pointer | 7 years |
| `anchor_tx_id` | varchar(128) | KoreChain anchor transaction reference | 7 years |
| `anchor_pending` | boolean | True if anchor SLO not yet met | 7 years |
| `correlation_id` | varchar(128) | Correlation identifier linking to originating transport event | 7 years |
| `gossip_rate_ref` | varchar(64) | Reference to the rate-limiting bucket active at event time | 7 years |
| `recorded_at` | timestamptz | Timestamp of capture or state change | 7 years |

#### 4.2.4 Audit Procedures — GossipProtocol

GossipProtocol implements rate-limited gossip over the libp2p/pubsub pattern. The auditor's concern is rate compliance, TTL compliance, and anti-amplification effectiveness.

**Step 1: Retrieve all GossipProtocol event records for the audit window.**

```bash
korecli mesh-transport evidence list \
  --corridor corridor:production:mesh-transport \
  --concept gossipprotocol \
  --from $AUDIT_FROM \
  --to $AUDIT_TO \
  --out ./audit/gossip-events.json
```

**Step 2: Verify rate compliance.**

The auditor confirms that no gossip bucket exceeded its configured rate limit in the audit window. The rate-limit configuration is retrieved and compared against the `gossip_rate_ref` in each event record.

```bash
korecli mesh-transport audit verify-rate-compliance \
  --events ./audit/gossip-events.json \
  --rate-config ./audit/gossip-rate-config.json \
  --out ./audit/gossip-rate-findings.json
```

Any bucket that exceeded its rate limit without a documented burst-allowance authorisation is a Severity-2 finding.

**Step 3: Verify TTL compliance.**

The auditor confirms that no gossip message was relayed after its TTL expired. A message relayed after TTL expiry indicates an anti-amplification control failure, which is a Severity-1 finding.

**Step 4: Verify that all unanchored GossipProtocol records have a compaction-lag waiver.**

```bash
korecli mesh-transport evidence verify-anchors \
  --input ./audit/gossip-events.json \
  --slo-seconds 300 \
  --out ./audit/gossip-anchor-gaps.json
```

Records with `anchor_pending=true` at query time that are older than the SLO without a waiver are a Severity-2 finding.

**Completeness Criteria — GossipProtocol.**

- Zero rate-limit violations without burst-allowance authorisations.
- Zero TTL-expired message relays.
- Zero unanchored records beyond the SLO without waivers.
- All records have valid LICK signatures from registered key families.

**Red Flags — GossipProtocol.**

- Any burst in gossip rate that correlates with a network anomaly (possible amplification attack in progress).
- A pattern of TTL violations on the same corridor in a short window (possible replay attack).
- Any GossipProtocol record with a `persona_ref` that does not have an active gossip entitlement at the `recorded_at` timestamp.

#### 4.2.5 Audit Procedures — EvictionPolicy

EvictionPolicy implements deterministic eviction of misbehaving peers. The auditor's concern is that eviction decisions are reproducible from the evidence record and that no peer has been evicted without a legitimate rubric-score basis.

**Step 1: Retrieve all EvictionPolicy records for the audit window.**

```bash
korecli mesh-transport evidence list \
  --corridor corridor:production:mesh-transport \
  --concept evictionpolicy \
  --from $AUDIT_FROM \
  --to $AUDIT_TO \
  --out ./audit/eviction-records.json
```

**Step 2: Replay eviction decisions against the PeerScoreRubric configuration active at the time of each eviction.**

For a sample of at least ten eviction events, the auditor retrieves the PeerScoreRubric configuration active at the event timestamp and confirms that the eviction decision is reproducible.

**Step 3: Verify that evicted peers were subsequently denied re-admission until the re-admission wait period expired.**

Peers evicted from the mesh must not appear in subsequent PeerGraph records with `state_code=1` (ACCEPTED) until the mandatory re-admission wait period has elapsed.

**Completeness Criteria — EvictionPolicy.**

- All sampled eviction decisions are reproducible from the PeerScoreRubric configuration active at the event timestamp.
- No evicted peer appears in ACCEPTED PeerGraph records before the re-admission wait period expires.
- All eviction records are anchored to KoreChain within the SLO.

**Red Flags — EvictionPolicy.**

- An eviction that cannot be reproduced from the rubric (possible manual intervention bypassing the deterministic policy).
- A pattern of evictions affecting only peers from a specific geographic region or autonomous system (possible targeted interference).
- Re-admission of an evicted peer without a re-admission record.

#### 4.2.6 Audit Procedures — IngressThrottle

IngressThrottle implements the KorePulse-signal-driven throttle on sovereign ingress. The auditor confirms that throttle activations correlate with legitimate KorePulse signals and that no throttle was activated or deactivated without a signed KorePulse event.

**Step 1: Retrieve all IngressThrottle activation and deactivation records for the audit window.**

```bash
korecli mesh-transport evidence list \
  --corridor corridor:production:mesh-transport \
  --concept ingressthrottle \
  --from $AUDIT_FROM \
  --to $AUDIT_TO \
  --out ./audit/ingressthrottle-events.json
```

**Step 2: Cross-reference each throttle activation against the KorePulse signal log.**

```bash
korecli pulse signal list \
  --corridor corridor:production:mesh-transport \
  --from $AUDIT_FROM \
  --to $AUDIT_TO \
  --out ./audit/korepulse-signals.json
```

Any throttle activation that does not correspond to a KorePulse signal within the correlation window is a Severity-2 finding.

**Completeness Criteria — IngressThrottle.**

- All throttle activations correlate with a KorePulse signal within the expected correlation window.
- No throttle was activated without a signed KorePulse event.
- All IngressThrottle records are anchored to KoreChain within the SLO.

#### 4.2.7 Audit Procedures — NATTraversalKit

NATTraversalKit implements the STUN/TURN-style kit for sovereign edge ingress. The auditor confirms that traversal records are complete and that trust anchors used during traversal are current.

**Step 1: Retrieve all NATTraversalKit records for the audit window.**

**Step 2: Verify trust-anchor validity at the time of each traversal.**

A traversal that used an expired or revoked trust anchor is a Severity-1 finding.

**Step 3: Verify that STUN and TURN relay usage is logged and anchored.**

Any use of a TURN relay without a corresponding evidence record is a Severity-2 finding, as it indicates that a traversal was not fully observable by the auditor.

**Completeness Criteria — NATTraversalKit.**

- All traversal records are anchored within the SLO.
- All trust anchors used were valid at the time of the traversal.
- All TURN relay uses are recorded and anchored.

#### 4.2.8 Audit Procedures — MeshForensicsKit

MeshForensicsKit is the forensic toolkit that reconstructs mesh state from traces. At the audit level, the MeshForensicsKit is the instrument by which the auditor verifies that the mesh's observed state can be independently reconstructed from the trace archive — i.e., that no evidence has been destroyed or modified.

**Step 1: Request a mesh-state reconstruction for a representative thirty-minute window in the audit period.**

```bash
korecli mesh-transport forensics reconstruct \
  --corridor corridor:production:mesh-transport \
  --window-from $FORENSICS_FROM \
  --window-to $FORENSICS_TO \
  --out ./audit/mesh-reconstruction.json
```

**Step 2: Compare the reconstructed state against the live KoreChain anchor records for the same window.**

Any discrepancy between the reconstructed state and the anchored state indicates that trace records have been modified, deleted, or never captured. This is a Severity-1 finding.

**Completeness Criteria — MeshForensicsKit.**

- Mesh-state reconstruction for any audit window is possible using the trace archive.
- Reconstructed state matches the KoreChain anchored state for the same window.

---

### 4.3 KoreBridge (mesh transport) — Audit Scope and Procedures

#### 4.3.1 Purpose and Audit Charter

KoreBridge (mesh transport) is the sovereign control surface responsible for the mutual-TLS handshake with sovereign trust anchors, and for all bridge-layer transport operations including QUIC multiplexing, DDoS shielding, mesh telemetry, and software-defined corridor overlay. Its audit charter is to confirm that all bridge-layer operations produce complete, attributable, and anchored evidence records, and that the bridge's security posture is maintained in continuous compliance with the applicable regulatory anchors.

#### 4.3.2 Subsystems Under Audit: KoreBridge (mesh transport)

| Subsystem | Description | Audit Obligation |
|---|---|---|
| `MTLSHandshake` | Mutual-TLS handshake with sovereign trust anchors | Verify handshake records, trust-anchor validity, and cipher-suite compliance |
| `MeshTelemetry` | Telemetry on fanout, latency, and delivery guarantees | Verify telemetry continuity and SLO adherence |
| `DDoSShield` | Rate-limiting ingress protection with cryptographic hashing | Verify shield activations correlate with legitimate threat events |
| `QuicMultiplexer` | QUIC-based multiplexer for validator duties | Verify stream isolation and RFC 9000 conformance |
| `CorridorSdn` | Software-defined networking overlay mapping corridors | Verify SDN rule changes are Board-ratified and anchored |

#### 4.3.3 Canonical Data Model — KoreBridge (mesh transport)

| Field | Type | Meaning | Retention |
|---|---|---|---|
| `korebridge_id` | UUIDv4 PK | Primary identifier | 7 years |
| `corridor_ref` | varchar(64) | Corridor or routing reference | 7 years |
| `persona_ref` | varchar(128) | Responsible persona handle | 7 years |
| `state_code` | smallint | Canonical state ordinal | 7 years |
| `evidence_ref` | varchar(256) | Signed artefact or witness record pointer | 7 years |
| `anchor_tx_id` | varchar(128) | KoreChain anchor transaction reference | 7 years |
| `anchor_pending` | boolean | True if anchor SLO not yet met | 7 years |
| `correlation_id` | varchar(128) | Correlation identifier | 7 years |
| `trust_anchor_ref` | varchar(256) | Reference to the trust anchor used | 7 years |
| `recorded_at` | timestamptz | Timestamp of capture or state change | 7 years |

#### 4.3.4 Sovereign API Surfaces — KoreBridge (mesh transport)

- `GET /v1/mesh-transport/korebridge/status`
- `GET /v1/mesh-transport/korebridge/evidence/{id}`
- `POST /v1/mesh-transport/korebridge/review`
- `POST /v1/mesh-transport/korebridge/attest`
- `POST /v1/mesh-transport/korebridge/anchor`

All endpoints require a valid LICK-signed `Authorization` header and an `X-Kore-Corridor` header matching the caller's entitlement scope.

#### 4.3.5 Audit Procedures — MTLSHandshake

MTLSHandshake implements mutual-TLS authentication with sovereign trust anchors. The auditor's concern is that all handshakes used current, valid trust anchors and compliant cipher suites, and that handshake records are complete and anchored.

**Step 1: Retrieve all MTLSHandshake records for the audit window.**

```bash
korecli mesh-transport evidence list \
  --corridor corridor:production:mesh-transport \
  --concept mtlshandshake \
  --from $AUDIT_FROM \
  --to $AUDIT_TO \
  --out ./audit/mtls-handshakes.json
```

**Step 2: Verify trust-anchor validity for every handshake record.**

```bash
korecli lick verify-trust-anchors \
  --input ./audit/mtls-handshakes.json \
  --trust-registry trust-registry:production:mesh-transport \
  --out ./audit/mtls-trust-anchor-verification.json
```

Any handshake using an expired or revoked trust anchor is a Severity-1 finding.

**Step 3: Verify cipher-suite compliance.**

The auditor confirms that all handshakes used cipher suites compliant with RFC 8446 TLS 1.3 (or, where legacy interoperability is documented, RFC 5246 TLS 1.2). Any handshake using a deprecated cipher suite not covered by a documented legacy-interoperability record is a Severity-2 finding.

**Step 4: Verify that all handshake records are anchored within the SLO.**

**Completeness Criteria — MTLSHandshake.**

- All handshakes used valid trust anchors.
- All cipher suites are RFC 8446 compliant (or documented legacy-interoperability RFC 5246).
- All handshake records are anchored within the SLO.
- Zero correlation-ID breaks between MTLSHandshake records and associated transport events.

**Red Flags — MTLSHandshake.**

- Any handshake completed with an expired certificate.
- A pattern of handshake failures concentrated on a specific peer (possible certificate-pinning attack or trust-anchor poisoning).
- Any handshake record missing from the audit window despite active transport sessions during that period.

#### 4.3.6 Audit Procedures — MeshTelemetry

MeshTelemetry provides continuous telemetry on fanout, latency, and delivery guarantees. The auditor confirms that the telemetry stream is unbroken and that SLOs on fanout and latency are being met.

**Step 1: Retrieve the telemetry summary for the audit window.**

```bash
korecli mesh-transport telemetry summary \
  --corridor corridor:production:mesh-transport \
  --from $AUDIT_FROM \
  --to $AUDIT_TO \
  --out ./audit/mesh-telemetry-summary.json
```

**Step 2: Identify any gaps in the telemetry stream.**

A gap exceeding five minutes without a documented maintenance window is a Severity-3 finding. A gap exceeding fifteen minutes is a Severity-2 finding.

**Step 3: Verify that fanout SLOs are being met.**

The auditor confirms that gossip fanout reached the configured minimum delivery guarantee in each measurement interval.

**Completeness Criteria — MeshTelemetry.**

- Telemetry stream is continuous for the full audit window (gaps covered by documented maintenance windows are acceptable).
- Fanout SLOs are met in at least ninety-five percent of measurement intervals.
- Latency SLOs are met in at least ninety-nine percent of measurement intervals.

#### 4.3.7 Audit Procedures — DDoSShield

DDoSShield implements rate-limiting ingress protection with cryptographic hashing. The auditor confirms that shield activations are legitimate, proportionate, and properly recorded.

**Step 1: Retrieve all DDoSShield activation records for the audit window.**

```bash
korecli mesh-transport evidence list \
  --corridor corridor:production:mesh-transport \
  --concept ddosshield \
  --from $AUDIT_FROM \
  --to $AUDIT_TO \
  --out ./audit/ddosshield-activations.json
```

**Step 2: Confirm that each activation was triggered by an observed anomaly in the IngressThrottle or KorePulse signal.**

An activation without a corroborating KorePulse signal or IngressThrottle event is a Severity-3 finding (possible false-positive activation) unless the activation log contains a manual authorisation signed by the on-call Sovereign Auditor.

**Step 3: Confirm that activations were lifted when the anomaly cleared.**

A DDoSShield that remained active beyond the anomaly clearance time without a documented extension authorisation is a Severity-3 finding.

**Completeness Criteria — DDoSShield.**

- All activations have corroborating KorePulse or IngressThrottle events.
- All activations were lifted within the anomaly clearance window or have documented extension authorisations.
- Cryptographic hash rate-limiting records are present and anchored.

#### 4.3.8 Audit Procedures — QuicMultiplexer

QuicMultiplexer implements QUIC-based multiplexing for validator duties. The auditor confirms RFC 9000 conformance, stream isolation between corridors, and absence of cross-corridor stream leakage.

**Step 1: Retrieve QuicMultiplexer stream records for the audit window.**

**Step 2: Verify stream isolation.**

The auditor confirms that no stream identifier appears in records associated with more than one corridor. Cross-corridor stream sharing is a Severity-1 finding.

**Step 3: Verify RFC 9000 conformance.**

The auditor reviews the QuicMultiplexer configuration against the RFC 9000 requirements for flow control, congestion control, and connection migration. Non-compliant configurations are a Severity-2 finding.

**Completeness Criteria — QuicMultiplexer.**

- Zero cross-corridor stream sharing.
- Configuration is RFC 9000 compliant.
- All stream records are anchored within the SLO.

#### 4.3.9 Audit Procedures — CorridorSdn

CorridorSdn implements the software-defined networking overlay that maps corridors to physical or virtual network paths. The auditor's concern is that SDN rule changes are Board-ratified and anchored, and that no rule change bypassed the sovereign governance process.

**Step 1: Retrieve all CorridorSdn rule-change records for the audit window.**

```bash
korecli mesh-transport evidence list \
  --corridor corridor:production:mesh-transport \
  --concept corridorsdn \
  --from $AUDIT_FROM \
  --to $AUDIT_TO \
  --out ./audit/corridorsdn-changes.json
```

**Step 2: Verify that each rule change has a corresponding Board ratification record.**

A rule change without a Board ratification record is a Severity-1 finding: it indicates an out-of-band network modification.

**Step 3: Confirm that rule changes are anchored to KoreChain within the SLO.**

**Completeness Criteria — CorridorSdn.**

- All rule changes have Board ratification records.
- All rule changes are anchored within the SLO.
- No rule change bypassed the sovereign governance process.

---

## 5. Audit Methodology

### 5.1 Transport Evidence Envelope

The transport evidence envelope is the complete set of signed records that the Sovereign Auditor must be able to produce, on demand, to demonstrate the audit coverage of a given corridor and time window. The envelope comprises the following components:

| Component | Source | Mandatory |
|---|---|---|
| KoreMesh mutation log | KoreMesh evidence API | Yes |
| GossipProtocol event log | KoreChain.Validators (transport) evidence API | Yes |
| MTLSHandshake log | KoreBridge (mesh transport) evidence API | Yes |
| PeerScoreRubric configuration snapshot | KoreMesh config API | Yes |
| EvictionPolicy records | KoreChain.Validators (transport) evidence API | Yes |
| MeshTelemetry summary | KoreBridge (mesh transport) telemetry API | Yes |
| RouteTable update log | KoreMesh evidence API | Yes |
| IngressThrottle records | KoreChain.Validators (transport) evidence API | Yes |
| DDoSShield activation records | KoreBridge (mesh transport) evidence API | Yes |
| TransportAttestation records | KoreMesh evidence API | Yes |
| NATTraversalKit records | KoreChain.Validators (transport) evidence API | Conditional |
| QuicMultiplexer stream records | KoreBridge (mesh transport) evidence API | Yes |
| SessionResumptionCache records | KoreMesh evidence API | Yes |
| MeshForensicsKit reconstruction | KoreChain.Validators (transport) forensics API | On-demand |
| CorridorSdn change records | KoreBridge (mesh transport) evidence API | Yes |
| KoreChain anchor transaction index | KoreChain reader API | Yes |
| KorePulse signal log | KorePulse API | Conditional |
| LICK key registry snapshot | LICK key registry API | Yes |
| Bond of Honour counter-sign records | Academy Bond ledger | Yes |

The transport evidence envelope is assembled at the opening of each audit engagement using the following command:

```bash
korecli mesh-transport audit assemble-envelope \
  --corridor corridor:production:mesh-transport \
  --from $AUDIT_FROM \
  --to $AUDIT_TO \
  --output-dir ./audit/evidence-envelope/ \
  --sign-with $AUDITOR_LICK_KEY
```

The assembled envelope directory is the root of the AuditBundle.

### 5.2 AuditBundle Completeness for Transport Events

The AuditBundle is the structured record of the audit engagement. It must contain, at minimum, the following sections to be considered complete for transport-layer events:

| Section | Required Content |
|---|---|
| `cover` | Audit engagement reference, corridor, audit window, auditor persona handle, audit date |
| `evidence_envelope` | Manifest of all evidence components retrieved, with SHA-256 hashes |
| `anchor_verification` | Summary of anchor completeness: total records, records with gaps, gap detail |
| `correlation_trace` | Summary of correlation-ID chain verification: total chains, broken chains, break detail |
| `lick_verification` | Summary of LICK-signature verification: total records, failures, failure detail |
| `rate_compliance` | GossipProtocol rate-compliance summary |
| `eviction_audit` | EvictionPolicy reproducibility sample results |
| `mtls_audit` | MTLSHandshake trust-anchor and cipher-suite verification summary |
| `telemetry_audit` | MeshTelemetry continuity and SLO compliance summary |
| `ddos_audit` | DDoSShield activation audit summary |
| `sdn_audit` | CorridorSdn rule-change audit summary |
| `findings` | Numbered list of all findings: severity, subsystem, description, recommendation |
| `board_summary` | Board-level narrative: overall opinion, critical findings, recommended actions |
| `auditor_signature` | LICK-signed attestation by the Sovereign Auditor |

The AuditBundle is incomplete if any mandatory section is absent. An incomplete AuditBundle is itself a finding against the auditor's own conduct and must be documented and resolved before the final opinion is issued.

The AuditBundle is assembled using the following command sequence:

```bash
korecli mesh-transport audit create-bundle \
  --envelope-dir ./audit/evidence-envelope/ \
  --findings ./audit/findings.json \
  --auditor-persona $AUDITOR_PERSONA \
  --sign-with $AUDITOR_LICK_KEY \
  --out ./audit/AuditBundle-$AUDIT_REF.json
```

The completed AuditBundle is submitted to the Board of Examiners via the Academy portal and retained in the sovereign evidence store for seven years.

### 5.3 Chain-of-Custody for Transport Artefacts

Chain-of-custody is the unbroken record of who handled a transport artefact, when, and in what capacity, from the moment of creation to the moment of presentation to the Board. For the Sovereign Auditor in the Mesh and Transport track, chain-of-custody applies to all evidence records retrieved during the audit engagement.

The chain-of-custody procedure is as follows:

1. All evidence is retrieved using the signed audit persona handle. The LICK-signed request is logged in the audit access record.
2. All retrieved files are immediately hashed (SHA-256) and the hashes are recorded in the AuditBundle cover section.
3. No retrieved file is modified after retrieval. If a file must be transformed for analysis (e.g., converted from JSON to CSV), the original is retained and the transformation is documented.
4. The audit working directory is on an air-gapped workstation or an encrypted volume with access controls. Access is logged.
5. The final AuditBundle is signed by the Sovereign Auditor using their LICK key before submission to the Board.
6. The Board acknowledges receipt with a counter-signed acknowledgement record, which is retained alongside the AuditBundle.

Any break in the chain-of-custody — including an unsigned retrieval, an unlogged access, or a missing hash — invalidates the affected evidence item and must be disclosed in the AuditBundle's chain-of-custody section.

### 5.4 Correlation-ID Chain Verification

Every transport event in the Mesh and Transport track carries a `correlation_id` that links it to the originating event in the peer graph and to the final KoreChain anchor. The correlation-ID chain is the primary tool for establishing that an end-to-end transport operation was correctly observed, recorded, and anchored.

The Sovereign Auditor performs correlation-ID chain verification as follows.

**Step 1: Extract all unique `correlation_id` values from the assembled evidence envelope.**

```bash
korecli mesh-transport audit extract-correlations \
  --envelope-dir ./audit/evidence-envelope/ \
  --out ./audit/correlation-ids.json
```

**Step 2: For each `correlation_id`, trace the complete event chain from origin to anchor.**

```bash
korecli mesh-transport audit trace-correlation \
  --correlation-ids ./audit/correlation-ids.json \
  --evidence-envelope ./audit/evidence-envelope/ \
  --chain-reader chain.production.mesh-transport.kore.net \
  --out ./audit/correlation-trace-results.json
```

The trace result for each `correlation_id` must show: the originating PeerGraph event; any intermediate GossipProtocol, RouteTable, or MTLSHandshake events; the IngressThrottle or DDoSShield events if applicable; the TransportAttestation event if applicable; and the final KoreChain anchor transaction.

**Step 3: Identify broken chains.**

A broken chain is one where any link in the expected sequence is missing. Broken chains are classified as follows:

| Break Type | Severity | Description |
|---|---|---|
| Originating event missing | 1 | The PeerGraph event that initiated the correlation cannot be found |
| Intermediate event missing | 2 | One or more intermediate events are absent from the chain |
| KoreChain anchor missing | 1 | The correlation has no KoreChain anchor transaction |
| Timestamp inversion | 2 | Events in the chain appear out of temporal order |
| Cross-corridor contamination | 1 | A `correlation_id` appears in records for more than one corridor |

**Step 4: Document all broken chains in the AuditBundle `correlation_trace` section.**

Each broken chain entry must state: the `correlation_id`, the break type, the affected subsystem(s), the severity, the evidence records involved, and the recommended remediation.

### 5.5 Board Reporting Format

The Sovereign Auditor presents findings to the Board of Examiners in the standardised Board Reporting Format. The format comprises the following sections:

| Section | Content | Length Guidance |
|---|---|---|
| 1. Engagement Summary | Corridor, audit window, auditor persona, evidence scope | One paragraph |
| 2. Overall Opinion | Unqualified, Qualified, Adverse, or Disclaimer | One sentence with justification paragraph |
| 3. Critical Findings | All Severity-1 findings: description, evidence reference, recommended action | Numbered list |
| 4. Material Findings | All Severity-2 findings: description, evidence reference, recommended action | Numbered list |
| 5. Minor Findings | All Severity-3 findings: description, evidence reference, recommended action | Numbered list |
| 6. Positive Observations | Areas of strong compliance deserving Board acknowledgement | Brief paragraph |
| 7. Regulatory Compliance Matrix | Status against each regulatory anchor | Table |
| 8. Remediation Timeline | Recommended deadlines for each finding | Table |
| 9. Auditor Attestation | LICK-signed statement of independence and competence | Formal statement |

**Overall Opinion definitions.**

An **Unqualified Opinion** is issued when the evidence envelope is complete, all chains are intact, no Severity-1 findings exist, and Severity-2 findings are within the acceptable threshold (fewer than three Severity-2 findings in any thirty-day window, all with clear remediation paths).

A **Qualified Opinion** is issued when minor or moderate deficiencies exist that do not rise to the level of Adverse but that limit the auditor's ability to provide an unqualified opinion. Qualified opinions must identify the specific qualification basis.

An **Adverse Opinion** is issued when the evidence envelope has material gaps, multiple Severity-1 findings exist, or when the Bond of Honour has been breached by any party involved in the audited operations.

A **Disclaimer of Opinion** is issued when the auditor has been unable to obtain sufficient evidence to form an opinion. This triggers an immediate SovereignIntervention review.

The Board Reporting Format is rendered as a structured Markdown document and submitted to the Board of Examiners via the Academy portal with an attached, signed AuditBundle reference. The document is retained for seven years.

---

## 6. Regulatory Certification Per Anchor

### 6.1 RFC 5246 / RFC 8446 (TLS 1.2 / 1.3)

**Standard.** RFC 5246 (TLS 1.2) and RFC 8446 (TLS 1.3) govern the transport-layer security protocols used by MTLSHandshake and the SessionResumptionCache.

**Audit Obligations.**

| Obligation | Evidence Required | Finding if Absent |
|---|---|---|
| All mTLS connections use TLS 1.3 as preferred version | MTLSHandshake records showing cipher suite negotiation | Severity 2 |
| TLS 1.2 connections are limited to documented legacy-interoperability cases | Documented interoperability record per connection | Severity 2 |
| No deprecated cipher suites in use | Cipher-suite audit report | Severity 2 |
| Session tickets conform to RFC 8446 session resumption requirements | SessionResumptionCache audit | Severity 3 |
| Certificate rotation records are current and within the configured validity window | Certificate rotation log | Severity 2 |

### 6.2 NIST SP 800-77 Rev 1 (IPsec VPNs)

**Standard.** NIST SP 800-77 Rev 1 governs IPsec VPN configurations where sovereign corridor routing employs IPsec tunnels as an underlay.

**Audit Obligations.**

| Obligation | Evidence Required | Finding if Absent |
|---|---|---|
| IKE phase-1 and phase-2 algorithms comply with NIST SP 800-77 Rev 1 recommendations | IPsec configuration audit | Severity 2 |
| Key lifetimes are within NIST SP 800-77 Rev 1 recommended limits | Key-lifetime audit report | Severity 2 |
| Rekeying events are logged and anchored | IPsec rekey event log | Severity 3 |

### 6.3 RFC 9000 (QUIC — Transport-Layer Multiplexing)

**Standard.** RFC 9000 governs the QUIC protocol as implemented by QuicMultiplexer.

**Audit Obligations.**

| Obligation | Evidence Required | Finding if Absent |
|---|---|---|
| Stream multiplexing does not allow cross-corridor contamination | QuicMultiplexer stream isolation audit | Severity 1 |
| Flow control and congestion control comply with RFC 9000 | QuicMultiplexer configuration audit | Severity 2 |
| Connection migration is logged and anchored | QuicMultiplexer connection-migration records | Severity 3 |

### 6.4 ENISA Guidelines on Secure Communications

**Standard.** ENISA guidelines govern key management, certificate rotation cadence, and incident response procedures for compromised transport keys.

**Audit Obligations.**

| Obligation | Evidence Required | Finding if Absent |
|---|---|---|
| Key rotation cadence meets ENISA recommendations | Key rotation log | Severity 2 |
| Compromised-key incident procedures are documented and tested | Incident response drill records | Severity 2 |
| Certificate revocation is implemented and tested | OCSP/CRL audit | Severity 2 |

### 6.5 ISO/IEC 27033 (Network Security)

**Standard.** ISO/IEC 27033 governs network segmentation, ingress controls, and security gateway configurations.

**Audit Obligations.**

| Obligation | Evidence Required | Finding if Absent |
|---|---|---|
| Corridor network segmentation complies with ISO/IEC 27033 Part 3 | Network segmentation audit | Severity 2 |
| CorridorSdn rules comply with ISO/IEC 27033 Part 4 security gateway requirements | CorridorSdn audit | Severity 2 |
| Ingress controls (IngressThrottle, DDoSShield) are correctly documented | Ingress control documentation review | Severity 3 |

---

## 7. Sovereign Auditor Role Obligations

| Obligation | Description | Consequence of Breach |
|---|---|---|
| Bond of Honour | The Sovereign Auditor is on Bond throughout all audit activities | Immediate escalation to Board of Examiners; potential credential suspension |
| Evidence independence | The auditor retrieves all evidence directly from sovereign API surfaces using signed credentials | Any evidence obtained through an intermediary without documented justification invalidates the AuditBundle |
| Finding disclosure | All findings — regardless of severity — must be recorded in the AuditBundle | Suppression of any finding is a Bond of Honour breach |
| Chain-of-custody | The auditor maintains an unbroken chain-of-custody for all retrieved evidence | A broken chain invalidates the affected evidence item |
| AuditBundle completeness | The AuditBundle must be complete before the final opinion is issued | An incomplete AuditBundle is a finding against the auditor's own conduct |
| Timely reporting | Board reports must be submitted within the agreed engagement timeline | Overdue reports require a formal extension request to the Academy Registrar |
| Credential currency | The Sovereign Auditor must maintain a current `KN-SA-DLT-MT` credential | Audit activities performed with an expired credential are invalid |
| Regulatory literacy | The auditor must be current on all five regulatory anchors | Failure to apply a relevant anchor is a Severity-2 finding against the auditor |
| SovereignIntervention disclosure | Any condition that triggers a SovereignIntervention must be reported to the Board immediately | Failure to trigger SovereignIntervention when conditions are met is a Bond of Honour breach |
| Re-attestation compliance | Annual abbreviated re-attestation and full renewal at month 24 | Lapse in re-attestation suspends audit authority |

---

## 8. Audit-Finding Severity Matrix

The following matrix defines the four severity levels used in AuditBundle findings, Board reporting, and remediation tracking:

| Severity | Code | Definition | Examples | Board Action |
|---|---|---|---|---|
| Critical | 1 | A finding that indicates an immediate material breach of sovereign doctrine, a Bond of Honour matter, or a regulatory violation that puts the corridor at risk | Broken correlation-ID chain; expired trust anchor in active use; cross-corridor stream leakage; Bond of Honour breach | Immediate Board notification; SovereignIntervention review triggered; corridor suspension under consideration |
| Material | 2 | A finding that represents a significant control weakness or a regulatory compliance gap that could lead to a Severity-1 condition if not remediated promptly | Unanchored records beyond SLO without waivers; PeerScoreRubric configuration mismatch; undocumented cipher-suite downgrade; rate-limit violation | Board notified within 24 hours; remediation plan required within 5 business days; follow-up audit scheduled |
| Minor | 3 | A finding that represents a control weakness that does not currently rise to material level but that should be remediated as part of normal operational hygiene | Telemetry gap within maintenance window not documented; SessionResumptionCache ticket lifetime at maximum boundary; attestation cadence at the high end of tolerance | Recorded in AuditBundle; remediation recommended within 30 days; no immediate Board escalation required |
| Observation | 4 | A positive or neutral observation recorded for completeness; no control weakness implied | Anchor latency consistently under 30 seconds (well within the 90-second SLO); rubric calibration consistent across twelve consecutive audit windows | Recorded in AuditBundle for historical reference; shared with Board as positive assurance |

All Severity-1 and Severity-2 findings require a signed remediation confirmation from the responsible persona before the AuditBundle is considered closed. Severity-3 findings may be closed by the auditor on the basis of a written management acceptance or a documented remediation action. Severity-4 observations require no action.

---

## 9. SovereignIntervention Triggers for Transport Failures

The Sovereign Auditor has the authority and the obligation to recommend SovereignIntervention when any of the following conditions are observed:

| Trigger Condition | Threshold | Immediate Action |
|---|---|---|
| Anchor gap across all active corridors | More than 15 minutes without a KoreChain anchor | Notify Board; suspend non-essential corridor operations |
| Multiple broken correlation-ID chains | Three or more Severity-1 correlation breaks in any 24-hour window | Notify Board; request MeshForensicsKit reconstruction |
| Bond of Honour breach confirmed | Any confirmed breach by any party | Notify Board immediately; initiate Bond inquiry |
| Trust-anchor compromise suspected | Any handshake using a potentially compromised trust anchor | Notify Board; suspend affected corridors pending trust-anchor renewal |
| Evidence tampering suspected | MeshForensicsKit reconstruction diverges from anchored state | Notify Board; preserve all evidence; do not proceed with audit until Board directs |
| Regulatory notification obligation triggered | Any GDPR, financial services, or sovereign reporting obligation met | Notify Board; engage the designated regulatory contact within the required notification window |

---

## 10. Re-Attestation and Credential Maintenance

The Sovereign Auditor credential `KN-SA-DLT-MT` requires annual abbreviated re-attestation and a full renewal at month twenty-four. Re-attestation requires the following:

1. Current role history demonstrating continued use of the Mesh and Transport corridor in an audit, governance, or oversight capacity.
2. Recent evidence samples — at minimum, one complete AuditBundle produced within the preceding twelve months.
3. No unresolved Bond of Honour breach or open Honour inquiry.
4. Confirmation from the Academy Registrar that the candidate's LICK key family handle is current and registered.
5. A written attestation that the holder can interpret the track's named subsystem and evidence surfaces without doctrinal drift.

The abbreviated annual re-attestation does not require a full written examination. The full renewal at month twenty-four requires a full written paper, a laboratory assessment, and a viva before the Board of Examiners.

---

## 11. References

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


---

## 12. Audit Engagement Lifecycle

### 12.1 Engagement Opening

Every audit engagement under the `KN-SA-DLT-MT` credential begins with a formal opening procedure that establishes the audit scope, records the auditor's independence, and initiates the Bond of Honour register for the engagement.

The engagement opening procedure is as follows:

1. The Sovereign Auditor submits an Engagement Opening Declaration to the Academy Registrar, signed with their LICK key. The declaration states the corridor, the audit window, the regulatory anchors to be assessed, and the names of any assisting personnel.
2. The Academy Registrar confirms that the Sovereign Auditor's credential is current, that the LICK key is registered and active, and that no conflict of interest exists between the auditor and the personnel responsible for the corridor operations under review.
3. The auditor receives a unique Engagement Reference (`ENG-REF-*`) that is used in all AuditBundle entries, Board communications, and retention records for the engagement.
4. The Bond of Honour register for the engagement is opened. All persons — the auditor, any assistants, and any auditee contacts who participate in evidence retrieval — are recorded in the register.
5. The auditor records the Engagement Reference in the AuditBundle cover section and begins the evidence envelope assembly.

### 12.2 Evidence Collection Phase

The evidence collection phase spans the period from the close of the audit window to the submission of the AuditBundle to the Board. During this phase, the auditor retrieves all components of the transport evidence envelope (see Section 5.1), verifies anchor completeness, traces correlation-ID chains, verifies LICK signatures, and performs the module-specific audit procedures described in Sections 4.1 through 4.3.

All evidence retrieval operations are logged in the engagement access record. The access record is itself a mandatory component of the AuditBundle and is retained for seven years.

### 12.3 Findings Drafting and Review

Each finding is drafted as a structured entry in the `findings.json` file of the AuditBundle. The structure of a finding entry is:

| Field | Type | Description |
|---|---|---|
| `finding_id` | varchar(16) | Sequential identifier within the engagement, e.g., `F-001` |
| `severity` | smallint | 1 (Critical), 2 (Material), 3 (Minor), 4 (Observation) |
| `subsystem` | varchar(64) | The sovereign subsystem where the finding was identified |
| `concept` | varchar(64) | The specific concept within the subsystem, if applicable |
| `regulatory_anchor` | varchar(128) | The regulatory anchor most relevant to the finding, if applicable |
| `description` | text | A clear, factual description of the finding without attribution of intent |
| `evidence_refs` | array of varchar | References to the specific evidence records supporting the finding |
| `recommendation` | text | The auditor's recommended remediation action |
| `finding_date` | date | The date the finding was identified |
| `status` | varchar(32) | `OPEN`, `ACCEPTED`, `REMEDIATED`, `CLOSED` |

Findings are not shared with the auditee until the complete set has been reviewed by the Sovereign Auditor and included in the draft AuditBundle. The auditor does not negotiate findings: if the evidence supports a finding, the finding is recorded regardless of the auditee's preferences.

### 12.4 Board Submission and Engagement Closure

The completed, signed AuditBundle is submitted to the Board of Examiners via the Academy portal. The Board has five business days to acknowledge receipt. Following acknowledgement, the auditee has ten business days to submit a management response to each finding. The management response is appended to the AuditBundle as a non-audited annex.

The engagement is formally closed when:

1. All Severity-1 findings have either been remediated with a signed remediation confirmation from the responsible persona, or have been escalated to a SovereignIntervention review.
2. All Severity-2 findings have remediation plans accepted by the Board.
3. The Board has issued a formal Engagement Closure Notice, signed by the Lead Examiner.
4. The closed AuditBundle, including the management response annex and the Engagement Closure Notice, has been archived in the sovereign evidence store.

---

## 13. Worked Example: Producing a Board Finding for Un-anchored Transport Events

The following worked example illustrates the complete procedure for identifying, documenting, and escalating an un-anchored transport event finding.

### 13.1 Scenario

During the evidence collection phase, the auditor retrieves the GossipProtocol event log for the corridor `corridor:production:mesh-transport` and the window 2026-04-01T00:00:00Z to 2026-04-07T23:59:59Z. The anchor verification step identifies seventeen records with `anchor_pending=true` that are older than the SLO of three hundred seconds. None of the seventeen records have a compaction-lag waiver on file.

### 13.2 Evidence Commands

```bash
korecli mesh-transport evidence verify-anchors \
  --input ./audit/gossip-events.json \
  --slo-seconds 300 \
  --out ./audit/gossip-anchor-gaps.json

korecli mesh-transport evidence list-waivers \
  --corridor corridor:production:mesh-transport \
  --from "2026-04-01T00:00:00Z" \
  --to "2026-04-07T23:59:59Z" \
  --out ./audit/compaction-lag-waivers.json
```

### 13.3 Finding Documentation

The auditor creates finding `F-001` in the `findings.json` file:

```json
{
  "finding_id": "F-001",
  "severity": 2,
  "subsystem": "KoreChain.Validators (transport)",
  "concept": "GossipProtocol",
  "regulatory_anchor": "NIST SP 800-77 Rev 1 (IPsec VPNs)",
  "description": "Seventeen GossipProtocol records in the period 2026-04-01 to 2026-04-07 carry anchor_pending=true beyond the SLO of 300 seconds. No compaction-lag waiver exists for any of the affected records. The records are identified by evidence_ref values [ev-001 through ev-017] in the evidence envelope.",
  "evidence_refs": ["ev-001","ev-002","ev-003","ev-004","ev-005","ev-006","ev-007","ev-008","ev-009","ev-010","ev-011","ev-012","ev-013","ev-014","ev-015","ev-016","ev-017"],
  "recommendation": "The responsible persona must (1) re-queue all seventeen records for anchoring via the compaction service; (2) identify the root cause of the compaction failure; (3) implement preventive controls to avoid recurrence; (4) submit a corrective action plan to the Board within five business days.",
  "finding_date": "2026-04-29",
  "status": "OPEN"
}
```

### 13.4 Board Narrative

The Material Findings section of the Board Report reads as follows:

> **F-001 — Material Finding — GossipProtocol Anchor Gap (KoreChain.Validators (transport))**
>
> Seventeen GossipProtocol event records were identified in the audit window with anchor delays exceeding the sovereign SLO of three hundred seconds. No compaction-lag waivers were on file for any of the affected records. The absence of waivers indicates that the compaction service failed to process these records within the SLO, and that the operational team did not identify or document the failure. The regulatory anchor most proximate to this finding is NIST SP 800-77 Rev 1 (IPsec VPNs), which requires that all key-material and evidence records be maintained with documented integrity throughout their retention lifetime. The auditor recommends immediate re-anchoring of the affected records, a root-cause analysis, and submission of a corrective action plan to the Board within five business days. The overall audit opinion is Qualified pending the receipt and acceptance of the corrective action plan.

---

## 14. Anti-Pattern Catalogue for the Sovereign Auditor

The following anti-patterns are commonly observed in Mesh and Transport corridor audits and represent failure modes that the Sovereign Auditor must guard against both in the auditee's operations and in the auditor's own conduct.

| Anti-Pattern | Category | Description | Correct Practice |
|---|---|---|---|
| Verbal assurance accepted as evidence | Auditor conduct | The auditor accepts a verbal explanation from an operator instead of retrieving the signed evidence record | All findings must be supported by machine-verifiable artefacts from the sovereign API |
| Anchor age not checked | Evidence gap | The auditor confirms `anchor_tx_id` is non-null but does not verify that the anchor occurred within the SLO | Always run the anchor-verification command with `--slo-seconds 300` |
| Correlation trace stopped at first link | Incomplete audit | The auditor traces the correlation from PeerGraph to GossipProtocol but does not continue to the KoreChain anchor | Correlation traces must be end-to-end: from the originating PeerGraph event to the final KoreChain anchor transaction |
| Cipher-suite version not checked | RFC 8446 gap | The auditor confirms that TLS is in use but does not check whether TLS 1.3 is the negotiated version | Always extract and review cipher-suite negotiation logs from MTLSHandshake records |
| QuicMultiplexer stream isolation assumed | RFC 9000 gap | The auditor assumes stream isolation without reviewing the QuicMultiplexer stream records | Always retrieve and review the QuicMultiplexer stream records for cross-corridor stream-ID appearances |
| Finding negotiated with auditee | Bond breach risk | The auditor agrees with the auditee to reclassify a Severity-2 finding as a Severity-3 finding without documentary justification | Severity classification must be based solely on the evidence; any reclassification requires a documented technical justification reviewed by the Lead Examiner |
| AuditBundle submitted without auditor signature | Chain-of-custody failure | The AuditBundle is submitted without the LICK-signed auditor attestation section | Always sign the AuditBundle with the auditor's LICK key before submission |
| SovereignIntervention trigger not acted upon | Bond of Honour breach | The auditor identifies a condition that meets a SovereignIntervention threshold but defers reporting to avoid disrupting operations | SovereignIntervention reporting is mandatory and immediate; operational convenience is not a valid deferral ground |

---

## 15. Glossary of Key Terms

| Term | Definition |
|---|---|
| `AuditBundle` | The structured, LICK-signed record of an audit engagement, containing the evidence envelope manifest, all findings, the Board narrative, and the auditor attestation |
| `anchor_tx_id` | The KoreChain transaction reference confirming that a sovereign evidence record has been immutably anchored |
| `anchor_pending` | Boolean flag set to `true` when a record has been written but its KoreChain anchor has not yet been confirmed within the SLO |
| `correlation_id` | A unique identifier that links all events in a single transport operation from the originating PeerGraph event to the final KoreChain anchor |
| Bond of Honour | The foundational sovereign obligation that binds all Kore Nation credential holders, faculty, and auditees; breaches are escalated immediately and unconditionally to the Board of Examiners |
| `LICK` | The sovereign Lightweight Identity and Corridor Key framework, using HMAC-SHA256 for message authentication codes and RSA-4096 for asymmetric signing operations |
| SLO | Service Level Objective; in the Mesh and Transport track, the canonical evidence SLO is ninety seconds for write operations and three hundred seconds for batch compactions |
| `CASE_OPEN` | Sentinel status indicating that a persona has a new, unresolved audit or enforcement case |
| `CASE_ELEVATED` | Sentinel status indicating that an open case has been escalated to Sovereign Auditor review |
| SovereignIntervention | A formal Board-level intervention procedure triggered when specific threshold conditions are met; the auditor is obligated to recommend SovereignIntervention when the conditions in Section 9 are met |
| Compaction-lag waiver | A documented authorisation permitting a specific record or set of records to be anchored beyond the standard SLO, issued by the Corridor Chamber |
| `PeerGraph` | The live graph of peers with scores and liveness signals, maintained by KoreMesh |
| `GossipProtocol` | The rate-limited gossip implementation over the libp2p/pubsub pattern, operated by KoreChain.Validators (transport) |
| `MTLSHandshake` | The mutual-TLS handshake with sovereign trust anchors, implemented by KoreBridge (mesh transport) |
| `EvictionPolicy` | The deterministic policy for evicting misbehaving peers, operated by KoreChain.Validators (transport) |
| `MeshTelemetry` | The telemetry subsystem measuring fanout, latency, and delivery guarantees, operated by KoreBridge (mesh transport) |


---

## 16. Audit Sampling Methodology

### 16.1 Population Definition and Sampling Approach

The Sovereign Auditor in the Mesh and Transport track audits a population of transport evidence records that may number in the hundreds of thousands for a thirty-day window on a production corridor. A full-population examination is not always operationally feasible within a single engagement window; accordingly, the Academy doctrine permits risk-based sampling under the following conditions.

Risk-based sampling is permitted only for Severity-3 and Severity-4 categories. All Severity-1 and Severity-2 conditions require a full-population examination of the affected record set. The auditor may not use sampling to avoid examining a record set where a Severity-1 or Severity-2 condition is suspected.

For Severity-3 assessments, the minimum sample size is the larger of thirty records or ten percent of the population for the audit window. For Severity-4 observations, the minimum sample size is ten records or five percent of the population.

All sampling is randomised using a sovereign-grade random seed that is recorded in the AuditBundle cover section. The seed is generated as follows:

```bash
korecli audit generate-seed \
  --engagement-ref $ENGAGEMENT_REF \
  --out ./audit/sample-seed.json
```

The seed is LICK-signed and must not be modified after generation. Any sampling performed before the seed is generated is invalid.

### 16.2 Stratified Sampling for GossipProtocol Rate Compliance

For the GossipProtocol rate-compliance assessment, the auditor stratifies the population by gossip bucket and samples independently within each stratum. This ensures that low-volume buckets — which may carry higher-risk traffic — are not systematically excluded from the sample.

The stratification command is:

```bash
korecli mesh-transport audit stratify-sample \
  --input ./audit/gossip-events.json \
  --stratify-by gossip_rate_ref \
  --sample-fraction 0.10 \
  --seed ./audit/sample-seed.json \
  --out ./audit/gossip-sample.json
```

The auditor then applies the rate-compliance check to the stratified sample.

### 16.3 Anchor Completeness: Full-Population Examination

Anchor completeness is always a full-population examination. The auditor must verify every record in the audit window for anchor completeness; sampling is not permitted. The rationale is that a single un-anchored record without a waiver constitutes a Severity-2 finding, and sampling would create a risk of missing such a record.

---

## 17. Interaction with the Board of Examiners

### 17.1 Routine Reporting

The Sovereign Auditor submits a summary Audit Opinion to the Board of Examiners at the close of each engagement. The summary opinion uses the Board Reporting Format described in Section 5.5. Routine reporting is submitted via the Academy portal using a signed upload operation:

```bash
korecli academy submit-report \
  --engagement-ref $ENGAGEMENT_REF \
  --report ./audit/board-report.md \
  --audit-bundle ./audit/AuditBundle-$AUDIT_REF.json \
  --auditor-persona $AUDITOR_PERSONA \
  --sign-with $AUDITOR_LICK_KEY
```

The Academy portal returns a submission receipt with a timestamped acknowledgement. The receipt is retained in the engagement archive.

### 17.2 Urgent Escalation

Where a Severity-1 finding or a SovereignIntervention trigger condition is identified during the course of an engagement, the Sovereign Auditor does not wait for the end of the engagement to report. Urgent escalation is immediate and uses the priority escalation command:

```bash
korecli academy escalate-urgent \
  --engagement-ref $ENGAGEMENT_REF \
  --finding-id $FINDING_ID \
  --severity 1 \
  --description "$FINDING_DESCRIPTION" \
  --auditor-persona $AUDITOR_PERSONA \
  --sign-with $AUDITOR_LICK_KEY
```

The escalation triggers an immediate notification to the Board Chair and to the Lead Faculty of the `KN-SA-DLT-MT` programme. The Board has two hours to acknowledge a Severity-1 escalation; failure to acknowledge within two hours triggers an automatic escalation to the Sovereign Council.

### 17.3 Disputed Findings

Where the auditee disputes a finding, the dispute is documented in a Dispute Record appended to the AuditBundle. The dispute record must include the disputed finding identifier, the auditee's technical basis for the dispute, and any supporting evidence the auditee wishes to present. The Sovereign Auditor reviews the dispute record and either affirms the original finding, revises the finding on the basis of new evidence, or withdraws the finding if the auditee's evidence conclusively refutes it.

The Sovereign Auditor does not withdraw a finding solely on the basis of the auditee's preference. Every withdrawal must be documented with the specific technical basis.

The Board of Examiners makes the final determination on disputed findings. The Board's determination is final and is recorded in the engagement closure notice.

---

## 18. Cross-Corridor Audit Considerations

### 18.1 Multi-Corridor Engagements

Where an audit engagement covers more than one corridor — for example, a quarterly audit of all corridors in the Mesh and Transport track — the Sovereign Auditor prepares a separate evidence envelope and AuditBundle for each corridor. The engagement reference is shared across all corridor audits within the same engagement, but the AuditBundle is corridor-specific.

The aggregate Board Report for a multi-corridor engagement includes a Cross-Corridor Summary section that compares finding frequencies and severities across corridors, identifies systemic issues (i.e., findings that appear on multiple corridors and likely have a common root cause), and makes recommendations for track-level control improvements.

### 18.2 Evidence Isolation Between Corridors

The auditor must ensure that evidence retrieved for one corridor is not commingled with evidence retrieved for another corridor. Each corridor's evidence is stored in a separate subdirectory under the engagement working directory:

```
./audit/
  corridor-A/
    evidence-envelope/
    findings.json
    AuditBundle-corridor-A.json
  corridor-B/
    evidence-envelope/
    findings.json
    AuditBundle-corridor-B.json
  cross-corridor-summary.md
  board-report-aggregate.md
```

Any evidence file placed in the wrong corridor directory must be documented as a chain-of-custody anomaly and the affected AuditBundle section must note the anomaly.

---

## 19. Examination Coverage Map

The following table maps the examination surfaces to the sections of this handbook that provide the required preparation material for each Learning Outcome:

| Learning Outcome | Concept | Module | Handbook Section |
|---|---|---|---|
| LO-MT-SA-01 | `PeerGraph` | KoreMesh | §4.1.4 |
| LO-MT-SA-02 | `GossipProtocol` | KoreChain.Validators (transport) | §4.2.4 |
| LO-MT-SA-03 | `MTLSHandshake` | KoreBridge (mesh transport) | §4.3.5 |
| LO-MT-SA-04 | `PeerScoreRubric` | KoreMesh | §4.1.5 |
| LO-MT-SA-05 | `EvictionPolicy` | KoreChain.Validators (transport) | §4.2.5 |
| LO-MT-SA-06 | `MeshTelemetry` | KoreBridge (mesh transport) | §4.3.6 |
| LO-MT-SA-07 | `RouteTable` | KoreMesh | §4.1.6 |
| LO-MT-SA-08 | `IngressThrottle` | KoreChain.Validators (transport) | §4.2.6 |
| LO-MT-SA-09 | `DDoSShield` | KoreBridge (mesh transport) | §4.3.7 |
| LO-MT-SA-10 | `TransportAttestation` | KoreMesh | §4.1.7 |
| LO-MT-SA-11 | `NATTraversalKit` | KoreChain.Validators (transport) | §4.2.7 |
| LO-MT-SA-12 | `QuicMultiplexer` | KoreBridge (mesh transport) | §4.3.8 |
| LO-MT-SA-13 | `SessionResumptionCache` | KoreMesh | §4.1.8 |
| LO-MT-SA-14 | `MeshForensicsKit` | KoreChain.Validators (transport) | §4.2.8 |
| LO-MT-SA-15 | `CorridorSdn` | KoreBridge (mesh transport) | §4.3.9 |

Candidates are advised to study each handbook section listed against the learning outcome before attempting the mock examination. Examination questions in all four sections draw directly from the material in the referenced handbook sections.

---

## 20. Closing Statement

The Mesh and Transport Sovereign Auditor credential establishes the sovereign floor for correct, independent, and attributable audit of the Mesh and Transport track's real subsystems, regulatory anchors, and evidence surfaces. The holder is examined on attributable understanding, not on decorative familiarity, and is expected to preserve that standard in every audit engagement, every AuditBundle, and every Board report.

The Sovereign Auditor is the last line of sovereign assurance in the corridor. Where practitioner, engineer, and architect have all acted, the Sovereign Auditor examines whether those actions were correct, complete, and in compliance. That mandate requires not merely technical knowledge but sovereign character: the willingness to find, to document, and to stand behind findings under any pressure.

The Bond of Honour is the foundation of that character. Every holder of this credential has affirmed the Bond of Honour before the Board of Examiners and has thereby accepted, without reservation, the obligation to report what they find.


---

## Appendix A — Quick-Reference: Sovereign Evidence SLO by Operation Type

The following table provides the quick-reference SLO values for all operation types in the Mesh and Transport track. The Sovereign Auditor uses these values when configuring anchor-verification commands and when assessing whether a compaction-lag waiver was legitimately required.

| Operation Type | SLO (seconds) | SLO (minutes) | Over-SLO Condition |
|---|---:|---:|---|
| Write operation (single record) | 90 | 1.5 | Any record older than 90s with `anchor_pending=true` and no waiver |
| Batch compaction | 300 | 5 | Any batch older than 300s with `anchor_pending=true` and no waiver |
| KoreChain anchoring cadence | 900 | 15 | Any 15-minute window with no anchor transaction on any active corridor |
| MTLSHandshake record | 90 | 1.5 | Same as write operation |
| GossipProtocol event | 300 | 5 | Same as batch compaction |
| TransportAttestation record | 90 | 1.5 | Same as write operation |
| EvictionPolicy decision | 90 | 1.5 | Same as write operation |
| RouteTable update | 90 | 1.5 | Same as write operation |
| IngressThrottle activation | 90 | 1.5 | Same as write operation |
| DDoSShield activation | 90 | 1.5 | Same as write operation |
| CorridorSdn rule change | 300 | 5 | Same as batch compaction |

Compaction-lag waivers must specify the exact records covered, the reason for the lag, the expected anchor time, and the authorising officer. Waivers without all four elements are deficient and must be treated as if no waiver exists.

---

## Appendix B — LICK Key Management Quick Reference

The LICK key framework underpins all sovereign signing operations in the Mesh and Transport track. The Sovereign Auditor must be familiar with the key hierarchy, rotation obligations, and verification commands.

| Key Component | Algorithm | Rotation Frequency | Verification Command |
|---|---|---|---|
| Message authentication code | HMAC-SHA256 | Quarterly | `korecli lick verify-mac --record <record>` |
| Asymmetric signing key | RSA-4096 | Annually | `korecli lick verify-sig --record <record>` |
| Trust anchor certificate | RSA-4096 / ECDSA P-384 | Per ENISA schedule | `korecli lick verify-trust-anchor --ref <ref>` |
| Persona certificate | RSA-4096 | 24 months | `korecli lick verify-persona --persona <handle>` |

A key that is beyond its rotation date without a documented extension authorisation is a Severity-2 finding. A key that has been revoked and is still in active use is a Severity-1 finding.

All LICK key operations are logged in the LICK key registry. The auditor retrieves the key registry snapshot for the audit window as part of the evidence envelope assembly (see Section 5.1) and confirms that all keys used in evidence records were current and unrevoked at the time of their use.


---

## Appendix C — Regulatory Anchor Cross-Reference Index

The following index allows the Sovereign Auditor to quickly locate the relevant handbook section for each regulatory anchor and each subsystem combination.

| Regulatory Anchor | Subsystem | Relevant Handbook Section | Primary Finding Type |
|---|---|---|---|
| RFC 5246 / RFC 8446 | MTLSHandshake | §4.3.5, §6.1 | Cipher-suite non-compliance |
| RFC 5246 / RFC 8446 | SessionResumptionCache | §4.1.8, §6.1 | Session-ticket lifetime violation |
| NIST SP 800-77 Rev 1 | NATTraversalKit | §4.2.7, §6.2 | IPsec algorithm non-compliance |
| NIST SP 800-77 Rev 1 | GossipProtocol | §4.2.4, §6.2 | Evidence integrity under IPsec underlay |
| RFC 9000 | QuicMultiplexer | §4.3.8, §6.3 | Cross-corridor stream leakage |
| RFC 9000 | IngressThrottle | §4.2.6, §6.3 | QUIC flow-control non-compliance |
| ENISA secure communications | MTLSHandshake | §4.3.5, §6.4 | Key rotation cadence deficiency |
| ENISA secure communications | CorridorSdn | §4.3.9, §6.4 | SDN rule change without ENISA-compliant change control |
| ISO/IEC 27033 | DDoSShield | §4.3.7, §6.5 | Security gateway non-compliance |
| ISO/IEC 27033 | CorridorSdn | §4.3.9, §6.5 | Network segmentation deficiency |
| ISO/IEC 27033 | IngressThrottle | §4.2.6, §6.5 | Ingress control documentation absent |
| All anchors | PeerGraph | §4.1.4 | Anchor gap affecting all regulatory obligations |
| All anchors | TransportAttestation | §4.1.7 | Attestation gap affecting regulatory assurance |

---

End of KoreChain-DLT Mesh and Transport Sovereign Auditor Student Handbook (KN-SA-DLT-MT). Credential reference: KN-CM-DLT-MT-SA-001. All content is sovereign institutional doctrine. Retain for seven years from date of issue.



---

## Appendix D — Minimum Evidence Set for a Compliant AuditBundle

The following checklist defines the minimum set of evidence items that must be present in the AuditBundle for the engagement to be considered complete and for a final audit opinion — whether Unqualified, Qualified, or Adverse — to be issued. An AuditBundle missing any mandatory item from this list cannot be submitted to the Board of Examiners without a documented explanation of the absence.

| Item | Source | Mandatory | Notes |
|---|---|---|---|
| KoreMesh mutation log for the full audit window | KoreMesh evidence API | Yes | Must include all `PeerGraph`, `PeerScoreRubric`, `RouteTable`, `TransportAttestation`, and `SessionResumptionCache` records |
| GossipProtocol event log for the full audit window | KoreChain.Validators (transport) evidence API | Yes | Must include rate-bucket references for each event |
| MTLSHandshake log for the full audit window | KoreBridge (mesh transport) evidence API | Yes | Must include `trust_anchor_ref` for each handshake |
| EvictionPolicy records for the full audit window | KoreChain.Validators (transport) evidence API | Yes | Must be sufficient to support reproducibility testing |
| MeshTelemetry summary for the full audit window | KoreBridge (mesh transport) telemetry API | Yes | Must cover fanout, latency, and delivery-guarantee metrics |
| IngressThrottle records for the full audit window | KoreChain.Validators (transport) evidence API | Yes | Must include KorePulse signal cross-reference |
| DDoSShield activation records for the full audit window | KoreBridge (mesh transport) evidence API | Yes | Must include corroborating event references |
| QuicMultiplexer stream records | KoreBridge (mesh transport) evidence API | Yes | Must be sufficient to verify stream isolation |
| CorridorSdn rule-change records | KoreBridge (mesh transport) evidence API | Yes | Must include Board ratification references |
| KoreChain anchor transaction index | KoreChain reader API | Yes | Must cover the full audit window |
| LICK key registry snapshot | LICK key registry API | Yes | Must capture the state at the start and end of the audit window |
| Anchor-verification report | Generated by `korecli mesh-transport evidence verify-anchors` | Yes | Must cover all subsystems |
| Correlation-trace report | Generated by `korecli mesh-transport audit trace-correlation` | Yes | Must cover all unique `correlation_id` values in the envelope |
| LICK-signature-verification report | Generated by `korecli lick verify-batch` | Yes | Must cover all records in the envelope |
| AuditBundle cover section | Auditor-authored | Yes | Must include engagement reference, corridor, window, auditor persona |
| Findings list | Auditor-authored | Yes | Must include all findings at all severities |
| Board summary | Auditor-authored | Yes | Must include overall opinion and recommended actions |
| Auditor LICK signature | Auditor LICK key | Yes | Must be the final act before submission |
