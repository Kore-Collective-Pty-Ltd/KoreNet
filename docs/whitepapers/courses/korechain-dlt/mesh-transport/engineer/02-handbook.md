# KoreChain-DLT â€” Mesh & Transport â€” Engineer (KN-E-DLT-MT) â€” Student Handbook

## 1. Abstract

This student handbook is the sovereign institutional textbook for the KoreChain-DLT Mesh & Transport
Engineer credential (`KN-E-DLT-MT`, reference `KN-CM-DLT-MT-E-001`). It is authored from the production
codebase and sovereign operating doctrine of the Kore Nation. The handbook carries candidates from
prerequisite literacy to doctrinal and practical competence at the Engineer tier, with specific emphasis on
the implementation duties that distinguish the Engineer from the Practitioner below and the Architect above.

The Engineer tier is responsible for the construction, deployment, and continuous operation of mesh transport
protocol components in the production corridor. This handbook proceeds beyond conceptual literacy into the
engineering surfaces that candidates must command: mesh router implementation, transport attestation signing,
correlation-ID generation and tracking, dead-letter queue handling, circuit-breaker patterns for the transport
layer, integration testing of mesh topology, deployment automation for transport nodes, observability
integration via span tracing for mesh hops, and performance profiling for transport latency SLO compliance.

The handbook covers the three anchor modules â€” `KoreMesh`, `KoreChain.Validators (transport)`,
`KoreBridge (mesh transport)` â€” and the sovereign doctrine that binds them. Every concept is anchored to a
named subsystem; every implementation pattern is referenced to production code or a sovereign standard. The
handbook is the examiner's marking reference and the candidate's study text throughout the programme.

The handbook is part of the six-artefact credential pack: `01-syllabus.md`, `02-handbook.md` (this
document), `03-lab-runbook.md`, `04-mock-exam.md`, `05-case-scenarios.md`, and `06-instructor-guide.md`.
All six artefacts together form the credential pack for the `KN-E-DLT-MT` credential.

The handbook adopts sovereign institutional prose: third-person, formal present tense, British English.
Commands appear in fenced code blocks; state machines and role matrices appear as tables; doctrinal
statements appear as numbered lists. No decorative shorthand, emoji, or placeholder text appears in this
document.


## 2. Sovereign Pillars

The seven sovereign pillars of the Mesh & Transport track govern every engineering decision, every deployment
command, and every evidence artefact that an Engineer produces. A candidate who cannot cite these pillars
verbatim and map them to named subsystems has not reached Engineer tier.

1. Libp2p / gRPC hybrid transport with mTLS.
2. Gossip discipline â€” rate, TTL, anti-amplification.
3. Peer scoring and eviction doctrine.
4. NAT traversal and sovereign edge ingress.
5. Transport observability and sovereign routing metrics.
6. DDoS posture and throttled ingress via KorePulse signals.
7. Evidence must survive Board, regulator, and sovereign-auditor scrutiny.

Engineers implement systems that satisfy all seven pillars simultaneously. No pillar is optional; no
trade-off between pillars is permitted without a Board-ratified waiver with a named expiry date.


## 3. Doctrinal Context

### 3.1 Purpose of doctrinal framing in engineering work

The Kore Nation operates the Mesh & Transport corridor as a sovereign instrument. Engineering work on this
corridor is not a sequence of technical tasks; it is a fiduciary act. Every line of code the Engineer
writes, every deployment command the Engineer executes, and every artefact the Engineer signs carries the
Kore Nation's sovereign authority. This doctrinal framing is not ceremonial: it defines the evidentiary
standard to which the Engineer's work will be held when the Board of Examiners, a regulator, or a
sovereign-auditor inspects the corridor.

Candidates must understand that the Bond of Honour absolute applies not only to examination conduct but to
every production action. A routing misconfiguration that produces un-anchored evidence is a Bond matter.
A transport attestation that fails silently is a Bond matter. An observability gap that prevents a Sentinel
case from being reconstructed is a Bond matter. The Engineer is the last defensive line before a corridor
failure reaches settlement.

The sovereign posture requires that Engineers understand, doctrinally, what they do when they act on this
corridor: not merely which commands they execute, but what sovereign obligations those commands discharge.
Faculty calibrate rubric against this standard; regulators observe its fidelity to the production codebase;
the Board of Examiners marks candidates against it.

### 3.2 The Mesh & Transport track: engineering scope

The Mesh & Transport track covers KoreMesh peer-to-peer gossip, transport security, and sovereign routing.
At the Engineer tier, the scope expands from understanding these surfaces to building and operating them.

The anchor modules are:

- `KoreMesh` â€” responsible for `PeerGraph`, `PeerScoreRubric`, `RouteTable`, `TransportAttestation`, `SessionResumptionCache`.
- `KoreChain.Validators (transport)` â€” responsible for `GossipProtocol`, `EvictionPolicy`, `IngressThrottle`, `NATTraversalKit`, `MeshForensicsKit`.
- `KoreBridge (mesh transport)` â€” responsible for `MTLSHandshake`, `MeshTelemetry`, `DDoSShield`, `QuicMultiplexer`, `CorridorSdn`.

Regulatory anchors that govern every engineering implementation:

1. RFC 5246 / RFC 8446 (TLS 1.2 / 1.3)
2. NIST SP 800-77 Rev 1 (IPsec VPNs)
3. RFC 9000 (QUIC) â€” transport-layer multiplexing
4. ENISA guidelines on secure communications
5. ISO/IEC 27033 (Network security)

The engineer maps each subsystem component to at least one regulatory anchor and demonstrates compliance
via machine-verifiable artefacts. Compliance assertion without artefact is not accepted at this tier.

### 3.3 KoreChain anchoring: the 15-minute cadence

KoreChain anchoring operates on a maximum 15-minute cadence for batch compaction. Write operations must
produce an `anchor_tx_id` within 90 seconds (the sovereign write SLO). Batch compaction operations must
complete within 300 seconds (the batch SLO). Every engineer is responsible for understanding what happens
when an anchor is pending: the `anchor_pending=true` flag on a record indicates that the evidence is not
yet sovereign-grade and must not be cited in a regulator submission until the flag clears.

The following conditions trigger a compaction-lag waiver request:

- Network partition of the anchor service exceeding 3 minutes.
- KoreChain validator set below quorum (fewer than two-thirds of validators reachable).
- Documented planned maintenance window with advance Registrar approval.

A waiver does not exempt records from eventual anchoring. All records with `anchor_pending=true` after waiver
expiry must be re-queued immediately. The MeshForensicsKit provides the tooling for this re-queue operation.

### 3.4 LICK cryptographic discipline for engineers

LICK (the Kore Institutional Cryptographic Keychain) implements HMAC-SHA256 for message integrity and
RSA-4096 for asymmetric signing. Every API call made by an Engineer must include a LICK-signed
`Authorization` header. The header format is:

```
Authorization: LICK-RSA4096 keyhandle=<family-handle> sig=<base64-rsa4096-signature>
```

The signature body is the SHA-256 digest of the request body concatenated with the UTC timestamp to the
nearest second. Requests with a timestamp skew greater than 30 seconds are rejected with HTTP 401 and a
Sentinel `CASE_OPEN` on the caller's persona.

Engineers must not hard-code LICK keys. Keys are loaded at runtime from the sovereign key store:

```bash
export LICK_KEY_HANDLE=$(korecli lick resolve \
  --family lick-family:prod:mesh-transport:e:${ENGINEER_ID} \
  --corridor ${CORRIDOR_REF})

korecli lick sign \
  --key-handle $LICK_KEY_HANDLE \
  --body-file ./request-body.json \
  --out ./signed-envelope.json
```

The signed envelope is submitted to the relevant module endpoint. All signing operations are logged to
the Sentinel audit surface with `recorded_at` precision to the millisecond.

### 3.5 Correlation-ID generation and propagation

Every mesh transport operation must carry a correlation ID. The correlation ID links the gateway entry,
each internal hop, the anchor operation, and the Sentinel case (if opened) into a single traceable chain.
The sovereign correlation-ID format is:

```
kn:corr:<corridor-slug>:<unix-epoch-ms>:<6-char-random-hex>
```

Example:

```
kn:corr:mesh-transport-e:1746518400000:a3f7c2
```

The engineer generates the correlation ID at the originating service before any outbound call and propagates
it in the `X-Kore-Correlation-ID` HTTP header on every subsequent call within the operation. Span tracers
in the observability stack automatically ingest this header and associate it with the distributed trace.

The generation code pattern in Go:

```go
import (
    "crypto/rand"
    "encoding/hex"
    "fmt"
    "time"
)

func NewCorrelationID(corridorSlug string) string {
    buf := make([]byte, 3)
    if _, err := rand.Read(buf); err != nil {
        panic("entropy source unavailable: " + err.Error())
    }
    return fmt.Sprintf("kn:corr:%s:%d:%s",
        corridorSlug,
        time.Now().UnixMilli(),
        hex.EncodeToString(buf),
    )
}
```

The correlation ID must be stored in every record written to `KoreMesh`, `KoreChain.Validators (transport)`,
and `KoreBridge (mesh transport)` as the `correlation_ref` field. Records lacking a `correlation_ref` are
flagged by the MeshForensicsKit audit sweep and treated as evidence gaps.

### 3.6 Bond of Honour absolute: engineering obligations

The Bond of Honour absolute applies to all engineering acts on the corridor. Engineers must:

1. Never suppress, discard, or modify an evidence artefact after the fact without a Board-authorised correction procedure.
2. Never deploy a transport node without completing the full pre-deployment attestation checklist.
3. Never silence a circuit-breaker alarm without opening a Sentinel case with the silence rationale.
4. Never introduce a direct peer connection that bypasses the mTLS handshake surface.
5. Never run a dead-letter purge without first exporting the full DLQ contents with `anchor_tx_id` intact.
6. Report all SLO breaches within 15 minutes of detection regardless of operational pressure.
7. Maintain span coverage on all mesh hops; an untraced hop is an evidence gap and a Bond matter.

Violation of any obligation is escalated immediately to the Sovereign Auditor. No operational justification
excuses a Bond infraction; the post-incident review addresses operational root causes separately.


## 4. Module Deep-Dives

### 4.1 KoreMesh

#### 4.1.1 Purpose and charter

`KoreMesh` is the sovereign control surface within the Mesh & Transport track responsible for the live
graph of peers with scores and liveness signals. Its charter is to make `PeerGraph` and related corridor
evidence attributable, reviewable, and governable within the doctrinal posture:

> "Libp2p / gRPC hybrid transport with mTLS."

Every production action on `KoreMesh` is LICK-signed, timestamped, and anchored on KoreChain within the
sovereign evidence SLO (90 seconds for write operations; 300 seconds for batch compactions). No operation
completes without an `anchor_tx_id` except under a documented sovereign compaction-lag waiver.

#### 4.1.2 Subsystems and named components

| Component | Description | Pillar |
|---|---|---|
| `PeerGraph` | Live graph of peers with scores and liveness signals | Libp2p / gRPC hybrid transport with mTLS |
| `PeerScoreRubric` | Normalised rubric composing latency, drop, and honesty | NAT traversal and sovereign edge ingress |
| `RouteTable` | Dynamic route table selecting sovereign corridor paths | Libp2p / gRPC hybrid transport with mTLS |
| `TransportAttestation` | Periodic attestation of transport health and peer set | NAT traversal and sovereign edge ingress |
| `SessionResumptionCache` | Resumption cache reducing handshake cost | Libp2p / gRPC hybrid transport with mTLS |

#### 4.1.3 Canonical data model

| Field | Type | Meaning | Retention |
|---|---|---|---|
| `koremesh_id` | UUIDv4 PK | Primary identifier | 7 years |
| `corridor_ref` | varchar(64) | Corridor or routing reference | 7 years |
| `persona_ref` | varchar(128) | Responsible persona handle | 7 years |
| `state_code` | smallint | Canonical state ordinal | 7 years |
| `correlation_ref` | varchar(128) | Correlation ID for this operation | 7 years |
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

All endpoints require a valid LICK-signed `Authorization` header and an `X-Kore-Corridor` header matching
the caller's entitlement scope. Requests lacking either header are refused with HTTP 401 and a Sentinel
`CASE_OPEN` on the caller's persona.

#### 4.1.5 PeerGraph: engineering implementation

The `PeerGraph` service maintains the in-memory directed graph of all known peers, their current score, and
their last-seen liveness timestamp. The engineer implements this service as a concurrent-safe in-memory store
with a backing persistence layer that writes to the sovereign data model on every mutation.

**State machine for PeerGraph records:**

| state_code | Name | Description | Transitions to |
|---|---|---|---|
| 0 | REJECTED | Admission denied at gateway | terminal |
| 1 | ACCEPTED | Record written and pending anchor | 2, 9 |
| 2 | ANCHORED | KoreChain anchor confirmed | 3, 9 |
| 3 | REVIEWED | Board or auditor review completed | 4, 9 |
| 4 | CLOSED | Operation closed with full evidence chain | terminal |
| 9 | ESCALATED | Sentinel case opened; operation halted | 3, 4 |

**Implementation steps:**

1. Initialise the PeerGraph store with the corridor manifest fetched from the gateway at startup.
2. Register a gRPC stream listener on the `KoreMesh` internal port (default `50051`) for peer-score updates.
3. For each incoming update, validate the LICK signature, update the in-memory graph, and persist to the
   sovereign data store with `state_code=1`.
4. Submit the record to the KoreChain anchor service; poll until `anchor_tx_id` is returned or the 90-second
   SLO is breached.
5. If the SLO is breached, set `anchor_pending=true` and enqueue to the compaction re-try queue.
6. Emit an OpenTelemetry span with the correlation ID, peer handle, and score delta as span attributes.

**Deployment commands:**

```bash
kubectl apply -f manifests/korenet/koremesh-peergraph-deployment.yaml \
  --namespace korenet-prod

kubectl rollout status deployment/koremesh-peergraph \
  --namespace korenet-prod \
  --timeout=300s

korecli mesh-transport status \
  --module koremesh \
  --component peergraph \
  --corridor corridor:prod:mesh-transport-e \
  --persona $ENGINEER_PERSONA
```

**Post-deployment attestation:**

```bash
korecli mesh-transport attest \
  --corridor corridor:prod:mesh-transport-e \
  --module koremesh \
  --component peergraph \
  --persona $ENGINEER_PERSONA \
  --out ./attestation/koremesh-peergraph-$(date +%Y%m%dT%H%M%S).json
```

#### 4.1.6 PeerScoreRubric: engineering implementation

The `PeerScoreRubric` service computes a normalised score in the range [0.0, 1.0] for each peer using a
weighted composition of three input signals: latency (measured in milliseconds), drop rate (fraction of
messages lost), and honesty (fraction of messages that pass cryptographic verification). The engineer
implements the rubric as a deterministic scoring function with no external dependencies at scoring time.

**Scoring formula:**

```
score = w_latency * f(latency_ms) + w_drop * (1 - drop_rate) + w_honesty * honesty_rate
f(x)  = max(0, 1 - x / latency_ceiling_ms)
```

Sovereign default weights: `w_latency=0.30`, `w_drop=0.35`, `w_honesty=0.35`. Default `latency_ceiling_ms=2000`.

**Implementation pattern in Go:**

```go
type PeerScoreRubric struct {
    WeightLatency  float64
    WeightDrop     float64
    WeightHonesty  float64
    LatencyCeiling float64
}

func (r *PeerScoreRubric) Score(latencyMs, dropRate, honestyRate float64) float64 {
    latencyScore := math.Max(0, 1.0-(latencyMs/r.LatencyCeiling))
    raw := r.WeightLatency*latencyScore +
        r.WeightDrop*(1.0-dropRate) +
        r.WeightHonesty*honestyRate
    return math.Min(1.0, math.Max(0.0, raw))
}
```

**Deployment commands:**

```bash
kubectl set env deployment/koremesh-peerscoring \
  RUBRIC_WEIGHT_LATENCY=0.30 \
  RUBRIC_WEIGHT_DROP=0.35 \
  RUBRIC_WEIGHT_HONESTY=0.35 \
  RUBRIC_LATENCY_CEILING_MS=2000 \
  --namespace korenet-prod

kubectl rollout restart deployment/koremesh-peerscoring \
  --namespace korenet-prod

kubectl rollout status deployment/koremesh-peerscoring \
  --namespace korenet-prod --timeout=300s
```

#### 4.1.7 RouteTable: engineering implementation

The `RouteTable` service maintains a dynamic routing table that selects the sovereign corridor path for each
outbound message based on the current `PeerGraph` scores, corridor health signals from KorePulse, and the
corridor manifest priority list. The engineer implements the RouteTable as a read-heavy, write-rare structure
updated on peer-score change events and corridor health transitions.

**RouteTable entry structure:**

| Field | Type | Meaning |
|---|---|---|
| `route_id` | UUIDv4 | Route identifier |
| `corridor_ref` | varchar(64) | Target corridor |
| `peer_handle` | varchar(128) | Selected peer for this route |
| `score` | float | Current peer score at time of selection |
| `priority` | smallint | Route priority (lower = preferred) |
| `active` | boolean | Whether this route is currently active |
| `last_updated` | timestamptz | Timestamp of last route update |

**Implementation steps:**

1. Subscribe to `PeerGraph` score-change events on the internal event bus.
2. On each score-change event, re-evaluate all routes involving the updated peer.
3. If a higher-scoring peer is available, update the route entry and emit a `ROUTE_UPDATED` event with
   old and new peer handles as attributes.
4. Persist the updated route entry with `state_code=1` and submit for anchor.
5. Emit an OpenTelemetry span linking the score-change event to the route update.

**Deployment commands:**

```bash
korecli mesh-transport route-table publish \
  --corridor corridor:prod:mesh-transport-e \
  --manifest ./config/route-table-v$(cat VERSION).yaml \
  --persona $ENGINEER_PERSONA \
  --sign-with $LICK_KEY_HANDLE

kubectl rollout status deployment/koremesh-routetable \
  --namespace korenet-prod --timeout=300s
```

#### 4.1.8 TransportAttestation: engineering implementation

The `TransportAttestation` service generates periodic attestation records confirming the health of the
transport layer and the integrity of the peer set. Attestations run on a sovereign cadence of every 15
minutes. Each attestation record is LICK-signed, anchored to KoreChain, and retained for 7 years.

**Attestation record structure:**

| Field | Type | Meaning |
|---|---|---|
| `attestation_id` | UUIDv4 | Attestation record identifier |
| `corridor_ref` | varchar(64) | Corridor being attested |
| `peer_count` | integer | Number of peers in the current graph |
| `min_peer_score` | float | Minimum peer score at attestation time |
| `avg_peer_score` | float | Average peer score at attestation time |
| `anchor_slo_breach_count` | integer | Number of anchor SLO breaches since last attestation |
| `lick_signature` | text | RSA-4096 signature over the attestation body |
| `anchor_tx_id` | varchar(128) | KoreChain anchor reference |
| `attested_at` | timestamptz | Timestamp of attestation |

**Attestation commands:**

```bash
korecli mesh-transport attest \
  --corridor corridor:prod:mesh-transport-e \
  --module koremesh \
  --component transport-attestation \
  --persona $ENGINEER_PERSONA \
  --lick-key $LICK_KEY_HANDLE \
  --out ./attestations/transport-$(date +%Y%m%dT%H%M%S).json

korecli mesh-transport anchor verify \
  --attestation-file ./attestations/transport-latest.json \
  --slo-seconds 90
```

**Attestation scheduler implementation:**

```go
func StartAttestationScheduler(ctx context.Context, svc *AttestationService) {
    ticker := time.NewTicker(15 * time.Minute)
    defer ticker.Stop()
    for {
        select {
        case <-ticker.C:
            if err := svc.RunAttestation(ctx); err != nil {
                svc.sentinel.OpenCase("ATTESTATION_FAILURE", svc.correlationGen.New())
                svc.log.Error("attestation failed", "error", err)
            }
        case <-ctx.Done():
            return
        }
    }
}
```

#### 4.1.9 SessionResumptionCache: engineering implementation

The `SessionResumptionCache` reduces the cost of repeated mTLS handshakes between known peers by caching
the session ticket and resuming from it on reconnection. The cache is populated on every successful
`MTLSHandshake` completion and invalidated on peer eviction, peer score drop below the eviction threshold,
or corridor reset.

**Cache entry lifecycle:**

| Event | Action |
|---|---|
| MTLSHandshake success | Write session ticket to cache; set TTL = 3600 s |
| PeerScore below eviction threshold | Invalidate cache entry for peer |
| EvictionPolicy fires for peer | Invalidate and purge cache entry |
| Corridor reset | Flush entire cache; re-emit attestation |
| Cache entry TTL expiry | Silent expiry; next handshake triggers fresh ticket |

**Cache management commands:**

```bash
korecli mesh-transport session-cache inspect \
  --corridor corridor:prod:mesh-transport-e \
  --peer-handle $PEER_HANDLE

korecli mesh-transport session-cache invalidate \
  --corridor corridor:prod:mesh-transport-e \
  --peer-handle $PEER_HANDLE \
  --reason "Bond-ratified eviction; ref: $SENTINEL_CASE_ID"
```


### 4.2 KoreChain.Validators (transport)

#### 4.2.1 Purpose and charter

`KoreChain.Validators (transport)` is the sovereign control surface within the Mesh & Transport track
responsible for rate-limited gossip over the libp2p/pubsub pattern. Its charter is to make `GossipProtocol`
and related corridor evidence attributable, reviewable, and governable within the doctrinal posture:

> "Gossip discipline â€” rate, TTL, anti-amplification."

Every production action on `KoreChain.Validators (transport)` is LICK-signed, timestamped, and anchored
on KoreChain within the sovereign evidence SLO (90 seconds for write operations; 300 seconds for batch
compactions). No operation completes without an `anchor_tx_id` except under a documented waiver.

#### 4.2.2 Subsystems and named components

| Component | Description | Pillar |
|---|---|---|
| `GossipProtocol` | Rate-limited gossip over libp2p/pubsub pattern | Gossip discipline â€” rate, TTL, anti-amplification |
| `EvictionPolicy` | Deterministic eviction of misbehaving peers | Transport observability and sovereign routing metrics |
| `IngressThrottle` | KorePulse-signal-driven throttle on sovereign ingress | Gossip discipline â€” rate, TTL, anti-amplification |
| `NATTraversalKit` | STUN/TURN-style kit for sovereign edge ingress | Transport observability and sovereign routing metrics |
| `MeshForensicsKit` | Forensic toolkit reconstructing mesh state from traces | Gossip discipline â€” rate, TTL, anti-amplification |

#### 4.2.3 Canonical data model

| Field | Type | Meaning | Retention |
|---|---|---|---|
| `korechain_vali_id` | UUIDv4 PK | Primary identifier | 7 years |
| `corridor_ref` | varchar(64) | Corridor or routing reference | 7 years |
| `persona_ref` | varchar(128) | Responsible persona handle | 7 years |
| `state_code` | smallint | Canonical state ordinal | 7 years |
| `correlation_ref` | varchar(128) | Correlation ID for this operation | 7 years |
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

All endpoints require a valid LICK-signed `Authorization` header and an `X-Kore-Corridor` header matching
the caller's entitlement scope. Requests lacking either header are refused with HTTP 401.

#### 4.2.5 GossipProtocol: engineering implementation

The `GossipProtocol` service implements rate-limited gossip over the libp2p/pubsub pattern. The engineer
configures gossip parameters, implements rate-limiting logic, sets message TTLs, and ensures
anti-amplification controls are active.

**Gossip parameters (sovereign defaults):**

| Parameter | Default | Unit | Description |
|---|---|---|---|
| `gossip_factor` | 3 | peers | Number of peers to forward each message to |
| `history_length` | 5 | cycles | Number of gossip cycles to remember |
| `history_gossip` | 3 | cycles | Cycles of history included in gossip |
| `max_ihave_length` | 5000 | messages | Maximum IHAVE messages per peer per heartbeat |
| `gossip_retransmission` | 3 | count | Retransmission attempts before DLQ |
| `message_ttl` | 120 | seconds | Maximum message age before discard |
| `rate_limit_per_peer` | 500 | msgs/s | Maximum inbound message rate per peer |
| `rate_limit_global` | 10000 | msgs/s | Maximum inbound message rate global |

**Anti-amplification implementation in Go:**

```go
type GossipRateLimiter struct {
    perPeerBuckets map[string]*rate.Limiter
    globalBucket   *rate.Limiter
    mu             sync.RWMutex
}

func (g *GossipRateLimiter) Allow(peerID string) bool {
    g.mu.Lock()
    defer g.mu.Unlock()
    if _, ok := g.perPeerBuckets[peerID]; !ok {
        g.perPeerBuckets[peerID] = rate.NewLimiter(rate.Limit(500), 1000)
    }
    return g.perPeerBuckets[peerID].Allow() && g.globalBucket.Allow()
}
```

**Deployment commands:**

```bash
kubectl create configmap gossip-config \
  --from-file=./config/gossip-params.toml \
  --namespace korenet-prod \
  --dry-run=client -o yaml | kubectl apply -f -

kubectl rollout restart deployment/korechain-validators-transport \
  --namespace korenet-prod

kubectl rollout status deployment/korechain-validators-transport \
  --namespace korenet-prod --timeout=300s
```

#### 4.2.6 EvictionPolicy: engineering implementation

The `EvictionPolicy` service deterministically evicts misbehaving peers when their `PeerScoreRubric` score
falls below the configured eviction threshold. Eviction is deterministic: given the same peer score history
and the same threshold configuration, the same decision must be reached by any validator.

**Eviction state machine:**

| state_code | Name | Description | Transitions to |
|---|---|---|---|
| 0 | WATCH | Peer score below warning threshold | 1, 4 |
| 1 | PENDING | Eviction decision made; awaiting quorum | 2, 0 |
| 2 | EVICTED | Quorum reached; peer removed from graph | 3 |
| 3 | QUARANTINED | Peer in quarantine; reconnection barred for TTL | 4 |
| 4 | CLEARED | Peer cleared; may reconnect | 0 |

**Eviction thresholds (sovereign defaults):**

| Threshold | Value | Meaning |
|---|---|---|
| `warning_score` | 0.40 | Score below which peer enters WATCH |
| `eviction_score` | 0.20 | Score below which eviction is triggered |
| `quorum_fraction` | 0.67 | Fraction of validators required to confirm |
| `quarantine_ttl` | 3600 | Seconds a peer remains in QUARANTINE |

**Implementation steps:**

1. Subscribe to `PeerScoreRubric` update events from `KoreMesh`.
2. Check new score against `warning_score` and `eviction_score`.
3. If score < `eviction_score`, emit an eviction vote to the validator quorum bus.
4. Collect quorum votes; if fraction >= `quorum_fraction`, transition to EVICTED.
5. Persist the eviction record with `state_code=2`, LICK-signed, and anchor within SLO.
6. Notify `SessionResumptionCache` to invalidate the evicted peer's session ticket.
7. Emit an OpenTelemetry span linking the score-update event to the eviction record.

**Eviction commands:**

```bash
korecli validators-transport eviction queue \
  --corridor corridor:prod:mesh-transport-e

korecli validators-transport eviction force \
  --corridor corridor:prod:mesh-transport-e \
  --peer-handle $PEER_HANDLE \
  --reason "persistent drop-rate violation; ref: $SENTINEL_CASE_ID" \
  --persona $ENGINEER_PERSONA \
  --lick-key $LICK_KEY_HANDLE
```

#### 4.2.7 IngressThrottle: engineering implementation

The `IngressThrottle` service reads KorePulse signals and applies dynamic throttling to inbound message
rates on the sovereign ingress path.

**KorePulse signal levels and throttle actions:**

| Signal Level | Global Rate Reduction | Per-Peer Rate Reduction | Sentinel action |
|---|---|---|---|
| `GREEN` | None | None | None |
| `AMBER` | 30% | 20% | Log to Sentinel |
| `RED` | 60% | 50% | Open Sentinel case |
| `CRITICAL` | 90% | 80% | Notify Sovereign Auditor |

**Throttle implementation in Go:**

```go
func (t *IngressThrottle) OnPulseSignal(level string) {
    switch level {
    case "AMBER":
        t.globalBucket.SetLimit(rate.Limit(t.baseGlobalRate * 0.70))
        t.perPeerRate = t.basePerPeerRate * 0.80
    case "RED":
        t.globalBucket.SetLimit(rate.Limit(t.baseGlobalRate * 0.40))
        t.perPeerRate = t.basePerPeerRate * 0.50
        t.sentinel.OpenCase("INGRESS_THROTTLE_RED", t.correlationID)
    case "CRITICAL":
        t.globalBucket.SetLimit(rate.Limit(t.baseGlobalRate * 0.10))
        t.perPeerRate = t.basePerPeerRate * 0.20
        t.sentinel.OpenCase("INGRESS_THROTTLE_CRITICAL", t.correlationID)
        t.auditor.Notify("Emergency throttle active", t.correlationID)
    default:
        t.globalBucket.SetLimit(rate.Limit(t.baseGlobalRate))
        t.perPeerRate = t.basePerPeerRate
    }
}
```

#### 4.2.8 NATTraversalKit: engineering implementation

The `NATTraversalKit` provides the STUN/TURN-style mechanisms that allow transport nodes behind NAT to
participate in the sovereign mesh. The engineer deploys the kit as a sidecar to the transport node and
configures it with the sovereign STUN server endpoints and the corridor's TURN relay credentials.

**Deployment commands:**

```bash
kubectl patch deployment korechain-validators-transport \
  --namespace korenet-prod \
  --patch-file ./patches/nattraversalkit-sidecar.yaml

kubectl logs -l app=korechain-validators-transport \
  -c nattraversalkit --namespace korenet-prod --tail=50

korecli validators-transport nat-test \
  --corridor corridor:prod:mesh-transport-e \
  --node-id $NODE_ID
```

#### 4.2.9 MeshForensicsKit: engineering implementation

The `MeshForensicsKit` reconstructs the mesh state at any point in time from persisted trace and anchor
records. The engineer uses the MeshForensicsKit for incident investigation, anchor re-queue operations,
and Board evidence compilation.

**Core commands:**

```bash
korecli forensics reconstruct \
  --corridor corridor:prod:mesh-transport-e \
  --at "2026-04-29T14:30:00Z" \
  --out ./forensics/mesh-state-14h30.json

korecli forensics anchor-gap-report \
  --corridor corridor:prod:mesh-transport-e \
  --out ./forensics/anchor-gaps-$(date +%Y%m%d).json

korecli forensics requeue-anchors \
  --input ./forensics/anchor-gaps-$(date +%Y%m%d).json \
  --persona $ENGINEER_PERSONA \
  --lick-key $LICK_KEY_HANDLE \
  --dry-run false
```


### 4.3 KoreBridge (mesh transport)

#### 4.3.1 Purpose and charter

`KoreBridge (mesh transport)` is the sovereign control surface within the Mesh & Transport track responsible
for mutual-TLS handshake with sovereign trust anchors. Its charter is to make `MTLSHandshake` and related
corridor evidence attributable, reviewable, and governable within the doctrinal posture:

> "Peer scoring and eviction doctrine."

Every production action on `KoreBridge (mesh transport)` is LICK-signed, timestamped, and anchored on
KoreChain within the sovereign evidence SLO (90 seconds for write operations; 300 seconds for batch
compactions).

#### 4.3.2 Subsystems and named components

| Component | Description | Pillar |
|---|---|---|
| `MTLSHandshake` | Mutual-TLS handshake with sovereign trust anchors | Peer scoring and eviction doctrine |
| `MeshTelemetry` | Telemetry on fanout, latency, and delivery guarantees | DDoS posture and throttled ingress via KorePulse signals |
| `DDoSShield` | Rate-limiting ingress protection with cryptographic hashing | Peer scoring and eviction doctrine |
| `QuicMultiplexer` | QUIC-based multiplexer for validator duties | DDoS posture and throttled ingress via KorePulse signals |
| `CorridorSdn` | Software-defined networking overlay mapping corridors | Peer scoring and eviction doctrine |

#### 4.3.3 Canonical data model

| Field | Type | Meaning | Retention |
|---|---|---|---|
| `korebridge_id` | UUIDv4 PK | Primary identifier | 7 years |
| `corridor_ref` | varchar(64) | Corridor or routing reference | 7 years |
| `persona_ref` | varchar(128) | Responsible persona handle | 7 years |
| `state_code` | smallint | Canonical state ordinal | 7 years |
| `correlation_ref` | varchar(128) | Correlation ID for this operation | 7 years |
| `evidence_ref` | varchar(256) | Signed artefact or witness record pointer | 7 years |
| `anchor_tx_id` | varchar(128) | KoreChain anchor transaction reference | 7 years |
| `anchor_pending` | boolean | True if anchor SLO not yet met | 7 years |
| `recorded_at` | timestamptz | Timestamp of capture or state change | 7 years |

#### 4.3.4 Sovereign API surfaces

- `GET /v1/mesh-transport/korebridge/status`
- `GET /v1/mesh-transport/korebridge/evidence/{id}`
- `POST /v1/mesh-transport/korebridge/review`
- `POST /v1/mesh-transport/korebridge/attest`
- `POST /v1/mesh-transport/korebridge/anchor`

All endpoints require a valid LICK-signed `Authorization` header and an `X-Kore-Corridor` header matching
the caller's entitlement scope.

#### 4.3.5 MTLSHandshake: engineering implementation

The `MTLSHandshake` service manages the mutual-TLS handshake lifecycle for all inbound and outbound
transport connections. The engineer configures the sovereign trust anchor chain, implements the certificate
rotation policy, and ensures that every accepted connection is logged with a LICK-signed handshake record.

The sovereign trust anchor chain is maintained in the `KoreBridge` trust store. The root CA certificate is
issued by the Kore Nation Certificate Authority and renewed annually. Intermediate CA certificates are
rotated every 90 days. Leaf certificates are rotated every 30 days.

**Handshake record structure:**

| Field | Type | Meaning | Retention |
|---|---|---|---|
| `handshake_id` | UUIDv4 PK | Handshake record identifier | 7 years |
| `peer_handle` | varchar(128) | Connecting peer handle | 7 years |
| `cert_serial` | varchar(64) | Leaf certificate serial number | 7 years |
| `cipher_suite` | varchar(64) | Negotiated cipher suite | 7 years |
| `tls_version` | varchar(16) | Negotiated TLS version (1.2 or 1.3) | 7 years |
| `handshake_duration_ms` | integer | Handshake round-trip time in milliseconds | 7 years |
| `session_ticket_issued` | boolean | Whether a session ticket was issued | 7 years |
| `correlation_ref` | varchar(128) | Correlation ID for this connection | 7 years |
| `anchor_tx_id` | varchar(128) | KoreChain anchor reference | 7 years |
| `recorded_at` | timestamptz | Timestamp of handshake completion | 7 years |

**Certificate rotation commands:**

```bash
korecli korebridge mtls rotate-intermediate-ca \
  --corridor corridor:prod:mesh-transport-e \
  --new-cert ./certs/intermediate-ca-$(date +%Y%m%d).pem \
  --persona $ENGINEER_PERSONA \
  --lick-key $LICK_KEY_HANDLE

korecli korebridge mtls verify-chain \
  --corridor corridor:prod:mesh-transport-e

kubectl exec -n korenet-prod deploy/korebridge-mesh-transport -- \
  korebridged reload-trust-store
```

#### 4.3.6 MeshTelemetry: engineering implementation

The `MeshTelemetry` service collects and exports telemetry on gossip fanout, message delivery latency, and
delivery guarantees across the mesh. The engineer integrates this service with the sovereign observability
stack (Prometheus metrics, OpenTelemetry traces, and the Sentinel audit surface).

**Telemetry dimensions collected:**

| Metric | Type | Labels | Description |
|---|---|---|---|
| `mesh_gossip_fanout` | gauge | corridor, cycle | Average fanout per gossip cycle |
| `mesh_message_latency_ms` | histogram | corridor, peer_pair | End-to-end message delivery latency |
| `mesh_delivery_success_rate` | gauge | corridor | Fraction of messages successfully delivered |
| `mesh_dlq_depth` | gauge | corridor | Current dead-letter queue depth |
| `mesh_anchor_slo_breach_total` | counter | corridor, module | Number of anchor SLO breaches |
| `mesh_circuit_breaker_open_total` | counter | corridor, service | Number of circuit-breaker open events |

**Telemetry configuration:**

```bash
kubectl create configmap meshtelemetry-config \
  --from-literal=PROMETHEUS_PORT=9090 \
  --from-literal=OTEL_ENDPOINT=http://otel-collector.korenet-obs.svc.cluster.local:4317 \
  --from-literal=TELEMETRY_INTERVAL_SECONDS=15 \
  --from-literal=SPAN_SAMPLE_RATE=1.0 \
  --namespace korenet-prod \
  --dry-run=client -o yaml | kubectl apply -f -
```

**Required span attributes for each mesh hop:**

| Attribute | Required | Description |
|---|---|---|
| `kore.correlation_id` | yes | Root correlation ID |
| `kore.corridor_ref` | yes | Corridor reference |
| `kore.hop_index` | yes | Zero-based hop sequence number |
| `kore.peer_src` | yes | Source peer handle |
| `kore.peer_dst` | yes | Destination peer handle |
| `kore.transport` | yes | Transport type: libp2p, grpc-unary, grpc-stream |
| `kore.message_size_bytes` | yes | Message payload size in bytes |
| `kore.ttl_remaining_s` | yes | Remaining message TTL in seconds |
| `kore.lick_key_handle` | yes | LICK key handle used for this hop |
| `kore.anchor_pending` | yes | Whether the hop record is pending anchor |

#### 4.3.7 DDoSShield: engineering implementation

The `DDoSShield` service provides rate-limiting ingress protection using token-bucket rate limiting per
source IP and a cryptographic hash-based proof-of-work admission control. The proof-of-work requirement
is dynamically adjusted based on the current KorePulse signal level.

**Hash-based admission control:** Inbound connections in `RED` or `CRITICAL` pulse states must present a
valid proof-of-work nonce where `SHA-256(peer_id || timestamp_epoch_s || nonce)` starts with N leading
zero bits: `GREEN` requires 0, `AMBER` requires 8, `RED` requires 12, `CRITICAL` requires 16.

**Implementation in Go:**

```go
func (d *DDoSShield) VerifyPoW(peerID string, timestamp int64, nonce []byte, requiredBits int) bool {
    h := sha256.New()
    h.Write([]byte(peerID))
    binary.Write(h, binary.BigEndian, timestamp)
    h.Write(nonce)
    digest := h.Sum(nil)
    return countLeadingZeroBits(digest) >= requiredBits
}
```

#### 4.3.8 QuicMultiplexer: engineering implementation

The `QuicMultiplexer` service multiplexes multiple validator duty streams over a single QUIC connection,
eliminating head-of-line blocking and reducing connection establishment overhead.

**Stream allocation table:**

| Stream ID range | Purpose | Priority | Max bandwidth |
|---|---|---|---|
| 0â€“9 | Control plane (health, attestation) | Highest | 10 Mbps |
| 10â€“99 | Gossip fanout streams | High | 100 Mbps |
| 100â€“499 | Validator duty execution | Normal | 500 Mbps |
| 500â€“999 | Background compaction / forensics | Low | 50 Mbps |
| 1000+ | Telemetry and observability | Lowest | 20 Mbps |

**Deployment commands:**

```bash
kubectl apply -f manifests/korenet/korebridge-quic-multiplexer.yaml \
  --namespace korenet-prod

kubectl exec -n korenet-prod deploy/korebridge-mesh-transport -- \
  netstat -unap | grep :4433

korecli korebridge quic health \
  --corridor corridor:prod:mesh-transport-e
```

#### 4.3.9 CorridorSdn: engineering implementation

The `CorridorSdn` service implements the software-defined networking overlay that maps logical corridor
identifiers to physical network paths. The engineer configures flow rules, corridor policy, and the
failover path matrix. All changes to the SDN configuration are LICK-signed, anchored, and retained.

**Corridor policy commands:**

```bash
korecli korebridge sdn apply-flow \
  --corridor corridor:prod:mesh-transport-e \
  --flow-file ./sdn/flow-rules-v$(cat SDN_VERSION).yaml \
  --persona $ENGINEER_PERSONA \
  --lick-key $LICK_KEY_HANDLE

korecli korebridge sdn inspect \
  --corridor corridor:prod:mesh-transport-e \
  --out ./sdn/current-state-$(date +%Y%m%dT%H%M%S).json

korecli korebridge sdn test-failover \
  --corridor corridor:prod:mesh-transport-e \
  --primary-peer $PRIMARY_PEER \
  --failover-peer $FAILOVER_PEER
```


## 5. Implementation Patterns

### 5.1 Mesh Router Implementation

The mesh router is the central dispatch component that receives inbound messages, validates them, applies
routing decisions from the `RouteTable`, and forwards them to the selected peer via the appropriate
transport. The engineer implements the router as a stateless service that reads routing decisions from the
live `RouteTable` and tracks every decision with a correlated span.

**Router pipeline:**

```
InboundMessage
    â†’ LICKSignatureValidator
    â†’ CorrelationIDExtractor (or Generator if absent)
    â†’ RouteTableLookup
    â†’ CircuitBreakerCheck
    â†’ PeerScoreCheck
    â†’ TransportSelector (libp2p | gRPC-unary | gRPC-stream)
    â†’ OutboundDispatch
    â†’ SpanEmitter
    â†’ AnchorSubmitter
```

**Router implementation in Go:**

```go
type MeshRouter struct {
    routeTable     RouteTableReader
    circuitBreaker CircuitBreakerRegistry
    peerScores     PeerScoreReader
    dispatcher     TransportDispatcher
    tracer         trace.Tracer
    anchor         AnchorService
}

func (r *MeshRouter) Route(ctx context.Context, msg *InboundMessage) error {
    ctx, span := r.tracer.Start(ctx, "mesh.route",
        trace.WithAttributes(
            attribute.String("kore.correlation_id", msg.CorrelationID),
            attribute.String("kore.corridor_ref", msg.CorridorRef),
        ),
    )
    defer span.End()

    route, err := r.routeTable.Lookup(msg.CorridorRef, msg.MessageType)
    if err != nil {
        span.RecordError(err)
        return fmt.Errorf("route lookup failed: %w", err)
    }

    if !r.circuitBreaker.Allow(route.PeerHandle) {
        return r.handleCircuitBreakerOpen(ctx, msg, route)
    }

    if err := r.dispatcher.Dispatch(ctx, msg, route); err != nil {
        r.circuitBreaker.RecordFailure(route.PeerHandle)
        return r.enqueueDeadLetter(ctx, msg, err)
    }

    r.circuitBreaker.RecordSuccess(route.PeerHandle)
    return r.anchor.Submit(ctx, msg.CorrelationID, route.PeerHandle)
}
```

### 5.2 Dead-Letter Queue Handling

The dead-letter queue (DLQ) receives messages that have failed routing after exhausting all retry attempts.
The engineer implements the DLQ consumer, triage logic, and re-injection or purge procedures. No message
may be purged from the DLQ without first exporting its full record with `anchor_tx_id` intact.

**DLQ message states:**

| state_code | Name | Description | Transitions to |
|---|---|---|---|
| 0 | QUEUED | Awaiting triage | 1, 2 |
| 1 | TRIAGING | Under active investigation | 2, 3 |
| 2 | REINJECT | Approved for re-injection | 3 |
| 3 | PURGED | Exported and purged | terminal |

**DLQ commands:**

```bash
korecli mesh-transport dlq list \
  --corridor corridor:prod:mesh-transport-e \
  --out ./dlq/current-$(date +%Y%m%dT%H%M%S).json

korecli mesh-transport dlq export \
  --corridor corridor:prod:mesh-transport-e \
  --message-id $DLQ_MSG_ID \
  --out ./dlq/export-$DLQ_MSG_ID.json

korecli mesh-transport dlq reinject \
  --corridor corridor:prod:mesh-transport-e \
  --message-id $DLQ_MSG_ID \
  --persona $ENGINEER_PERSONA \
  --lick-key $LICK_KEY_HANDLE \
  --reason "Routing table corrected; ref: $SENTINEL_CASE_ID"

korecli mesh-transport dlq purge \
  --corridor corridor:prod:mesh-transport-e \
  --message-id $DLQ_MSG_ID \
  --export-ref ./dlq/export-$DLQ_MSG_ID.json \
  --persona $ENGINEER_PERSONA \
  --lick-key $LICK_KEY_HANDLE
```

### 5.3 Circuit-Breaker Patterns for the Transport Layer

The circuit-breaker pattern protects the mesh router from cascading failures when a downstream peer or
transport service is degraded. The engineer implements circuit breakers at the per-peer level and the
per-corridor level.

**Circuit-breaker state machine:**

| State | Description | Entry condition | Exit condition |
|---|---|---|---|
| CLOSED | Normal operation; requests pass through | Default | â€” |
| OPEN | Requests blocked; fast-fail response | Failure rate > threshold | After probe timeout |
| HALF_OPEN | Probe request allowed; result determines transition | After probe timeout | Success â†’ CLOSED; Failure â†’ OPEN |

**Sovereign default parameters:**

| Parameter | Default | Description |
|---|---|---|
| `failure_threshold` | 5 | Consecutive failures before OPEN |
| `failure_rate_threshold` | 0.50 | Failure rate in last 60 s before OPEN |
| `probe_timeout` | 30 | Seconds before OPEN transitions to HALF_OPEN |
| `half_open_max_calls` | 3 | Maximum probe calls in HALF_OPEN |
| `success_threshold` | 2 | Successes required in HALF_OPEN to CLOSE |

Every OPEN transition must open a Sentinel case. Every CLOSED transition after an OPEN period must close
the Sentinel case with a resolution record.

```go
func (cb *CircuitBreaker) transitionToOpen(peerHandle, correlationID string) {
    cb.state = OPEN
    cb.openedAt = time.Now()
    cb.sentinel.OpenCase("CIRCUIT_BREAKER_OPEN", correlationID,
        map[string]string{"peer_handle": peerHandle})
    cb.tracer.AddEvent("circuit_breaker.open",
        trace.WithAttributes(attribute.String("peer_handle", peerHandle)))
}
```

### 5.4 Observability Integration: Span Tracing for Mesh Hops

The engineer ensures that every mesh hop is covered by an OpenTelemetry child span linked to the root
correlation-ID span. Untraced hops are evidence gaps and are flagged by the MeshForensicsKit audit sweep.

**Observability stack configuration:**

```bash
kubectl create secret generic otel-config \
  --from-literal=OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector.korenet-obs.svc.cluster.local:4317 \
  --from-literal=OTEL_SERVICE_NAME=mesh-transport-router \
  --from-literal=OTEL_TRACES_SAMPLER=always_on \
  --namespace korenet-prod

kubectl port-forward svc/jaeger-query 16686:16686 --namespace korenet-obs
```

### 5.5 Performance Profiling for Transport Latency SLO Compliance

The transport latency SLO requires that 99th-percentile end-to-end message delivery latency remains below
200 ms within the corridor. The engineer profiles latency using the `MeshTelemetry` histogram metric and
the pprof profiler attached to the transport node.

```bash
kubectl exec -n korenet-prod deploy/koremesh-peergraph -- \
  curl -s http://localhost:6060/debug/pprof/profile?seconds=30 \
  -o /tmp/cpu-$(date +%Y%m%dT%H%M%S).pprof

kubectl cp korenet-prod/$(kubectl get pods -n korenet-prod \
  -l app=koremesh-peergraph -o jsonpath='{.items[0].metadata.name}'):/tmp/cpu-latest.pprof \
  ./profiles/cpu-latest.pprof

korecli mesh-transport profile latency \
  --corridor corridor:prod:mesh-transport-e \
  --percentile 99 \
  --window 3600 \
  --slo-ms 200
```

### 5.6 Integration Testing of Mesh Topology

Before deploying any change to the mesh topology, the engineer runs the full integration test suite against
the sandbox corridor. The test suite validates: peer graph consistency, gossip fanout correctness,
attestation anchoring within SLO, circuit-breaker behaviour under failure injection, and DLQ handling for
malformed messages.

**Integration test commands:**

```bash
korecli mesh-transport test-suite run \
  --corridor corridor:sandbox:mesh-transport-e \
  --suite integration \
  --persona $ENGINEER_PERSONA \
  --out ./test-results/integration-$(date +%Y%m%dT%H%M%S).json

korecli mesh-transport test-suite report \
  --input ./test-results/integration-latest.json \
  --threshold pass=100
```

### 5.7 Deployment Automation for Transport Nodes

The engineer automates transport node deployments using a sovereign deployment pipeline that includes:
pre-deployment attestation, rolling update with canary validation, post-deployment attestation, and
automatic rollback on SLO breach.

**Automated deployment pipeline:**

```bash
# Step 1: Pre-deployment attestation
korecli mesh-transport pre-deploy-check \
  --corridor corridor:prod:mesh-transport-e \
  --target-image $NEW_IMAGE \
  --persona $ENGINEER_PERSONA

# Step 2: Rolling update with maxUnavailable=0
kubectl set image deployment/koremesh-peergraph \
  koremesh-peergraph=$NEW_IMAGE \
  --namespace korenet-prod

kubectl rollout status deployment/koremesh-peergraph \
  --namespace korenet-prod --timeout=300s

# Step 3: Post-deployment attestation
korecli mesh-transport attest \
  --corridor corridor:prod:mesh-transport-e \
  --module koremesh \
  --persona $ENGINEER_PERSONA \
  --lick-key $LICK_KEY_HANDLE \
  --out ./attestations/post-deploy-$(date +%Y%m%dT%H%M%S).json

# Step 4: SLO validation (if fails, rollback)
korecli mesh-transport profile latency \
  --corridor corridor:prod:mesh-transport-e \
  --percentile 99 --window 300 --slo-ms 200 \
  || kubectl rollout undo deployment/koremesh-peergraph --namespace korenet-prod
```


## 6. Compliance Obligations for Engineers

### 6.1 RFC 5246 / RFC 8446 obligations

All transport connections must use TLS 1.2 (RFC 5246) at minimum; TLS 1.3 (RFC 8446) is preferred. Engineers
must not configure cipher suites absent from the sovereign approved cipher list. Certificate chains must be
verifiable to the Kore Nation root CA without intermediate downloads. Session tickets must not survive a
corridor reset.

### 6.2 RFC 9000 (QUIC) obligations

QUIC connections must use sovereign default connection parameters: `max_idle_timeout=30s`,
`max_streams_bidi=1000`, `max_streams_uni=500`. Stream prioritisation follows the allocation table in
Â§4.3.8. Zero-RTT connection resumption is disabled on all sovereign corridors.

### 6.3 NIST SP 800-77 Rev 1 obligations

IPsec-protected tunnels used in the NATTraversalKit must use AES-256-GCM. IKEv2 is mandatory; IKEv1 is
prohibited. Re-key intervals must not exceed 3600 seconds for Phase 2.

### 6.4 ENISA and ISO/IEC 27033 obligations

Engineers must conduct a threat model review before deploying any new transport node. The review documents
the attack surface, mitigating controls, and the regulatory anchor for each control. The completed review
is submitted to the Lead Faculty as a pre-deployment artefact and retained for 7 years.

### 6.5 Retention obligations

All evidence artefacts produced during engineering operations are retained for a minimum of 7 years. Working
submissions are held for 24 months; moderation bundles for 7 years; appeal or honour matters until the
relevant process is closed. The engineer is responsible for confirming retention is configured correctly
before closing any operation.


## 7. Engineer Role Obligations

| Obligation | Frequency | Evidence artefact | Retention | Escalation if breached |
|---|---|---|---|---|
| Run transport attestation | Every 15 minutes | Signed attestation record with `anchor_tx_id` | 7 years | Open Sentinel case within 15 min |
| Verify anchor SLO for all write operations | Per write | SLO verification log entry | 7 years | Open Sentinel case; re-queue anchor |
| Inspect DLQ and triage messages | Daily | DLQ triage report with disposition | 7 years | Escalate to Sovereign Auditor if DLQ depth > 100 |
| Review circuit-breaker state | Hourly | Circuit-breaker status export | 7 years | Open Sentinel case for every OPEN transition |
| Rotate leaf TLS certificates | Every 30 days | Certificate rotation record with `anchor_tx_id` | 7 years | Immediate escalation if expired cert detected |
| Update gossip rate parameters on KorePulse signal change | Per signal change | Parameter update record with `anchor_tx_id` | 7 years | Sentinel case if parameters drift from sovereign defaults |
| Run MeshForensicsKit anchor-gap report | Daily | Anchor gap report; zero gaps is acceptance criterion | 7 years | Re-queue all gaps; escalate gaps older than 48 hours |
| Submit threat model review before new node deployment | Per deployment | Threat model with countersignature | 7 years | Deployment blocked without completed review |
| Maintain full span coverage on all mesh hops | Continuous | Zero-gap coverage confirmed by MeshForensicsKit | 7 years | Sentinel case for every untraced hop |
| Record all SLO breaches | Within 15 min of detection | SLO breach record with root cause | 7 years | Escalate to Sovereign Auditor if breach unresolved > 1 hour |
| Confirm LICK key rotation on cadence | Every 90 days | Key rotation record with `anchor_tx_id` | 7 years | Immediate escalation if key expires without rotation |
| Run integration test suite before topology change | Per topology change | Integration test result with pass threshold | 7 years | Deployment blocked if any test fails |


## 8. Failure-Mode-to-Implementation-Fix Matrix

| Failure Mode | Subsystem | Pillar Violated | Immediate Triage Action | Implementation Fix |
|---|---|---|---|---|
| PeerGraph state divergence across modules | KoreMesh | Libp2p / gRPC hybrid transport with mTLS | Halt; open Sentinel case; preserve both state records | Run MeshForensicsKit reconcile; submit quorum resolution record |
| GossipProtocol fanout exceeds anti-amplification ceiling | KoreChain.Validators (transport) | Gossip discipline â€” rate, TTL, anti-amplification | Activate emergency throttle; reduce gossip_factor | Tune rate-limiter token bucket; re-deploy with corrected parameters |
| MTLSHandshake failing for valid cert chain | KoreBridge (mesh transport) | Peer scoring and eviction doctrine | Check trust store version; compare against expected hash | Reload trust store; rotate intermediate CA if corrupted |
| PeerScoreRubric returning NaN or out-of-range value | KoreMesh | NAT traversal and sovereign edge ingress | Freeze scoring; hold eviction decisions | Fix scoring function inputs; re-validate rubric formula |
| EvictionPolicy does not reach quorum | KoreChain.Validators (transport) | Transport observability and sovereign routing metrics | Log quorum shortfall; hold peer in WATCH state | Investigate validator set liveness; check network partition |
| MeshTelemetry metric gaps (missing data points) | KoreBridge (mesh transport) | DDoS posture and throttled ingress via KorePulse signals | Open Sentinel case; flag evidence gap | Restart telemetry exporter; verify OTEL collector health |
| RouteTable selecting evicted peer | KoreMesh | Libp2p / gRPC hybrid transport with mTLS | Drop message to DLQ; do not forward to evicted peer | Force RouteTable refresh; add eviction hook to invalidate routes |
| IngressThrottle not reacting to CRITICAL KorePulse signal | KoreChain.Validators (transport) | Gossip discipline â€” rate, TTL, anti-amplification | Manually apply maximum throttle; open Sentinel case | Debug KorePulse subscriber; verify signal delivery path |
| DDoSShield PoW verification rejecting legitimate peers | KoreBridge (mesh transport) | Peer scoring and eviction doctrine | Reduce required leading-zero bits for affected pulse level | Review clock drift on affected nodes; tighten NTP sync to < 100 ms |
| TransportAttestation anchor SLO breach (> 90 s) | KoreMesh | NAT traversal and sovereign edge ingress | Set `anchor_pending=true`; enqueue for compaction | Investigate KoreChain anchor service; check validator quorum |
| NATTraversalKit STUN binding failure | KoreChain.Validators (transport) | Transport observability and sovereign routing metrics | Use TURN relay fallback; open Sentinel case | Check STUN server reachability; verify UDP port is open |
| QuicMultiplexer stream exhaustion | KoreBridge (mesh transport) | DDoS posture and throttled ingress via KorePulse signals | Shed lowest-priority streams; log stream counts | Increase `max_streams_bidi`; implement stream recycling |
| SessionResumptionCache returning stale ticket for evicted peer | KoreMesh | Libp2p / gRPC hybrid transport with mTLS | Invalidate cache entry; force fresh handshake | Add eviction event hook to cache invalidation path |
| MeshForensicsKit anchor-gap report showing gaps > 48 hours | KoreChain.Validators (transport) | Gossip discipline â€” rate, TTL, anti-amplification | Escalate to Sovereign Auditor; suspend write operations | Run re-queue procedure; document waiver if network partition caused gap |
| CorridorSdn flow rule mismatch causing traffic blackhole | KoreBridge (mesh transport) | Peer scoring and eviction doctrine | Revert to last-known-good flow rule set immediately | Audit SDN change log; identify and roll back offending rule |
| Correlation ID missing from inbound message | All | Evidence must survive Board, regulator, and sovereign-auditor scrutiny | Generate new correlation ID; log the gap with `state_code=0` | Add mandatory correlation-ID validation at gateway entry |
| Circuit breaker OPEN for > 5 minutes without resolution | All | Evidence must survive Board, regulator, and sovereign-auditor scrutiny | Escalate Sentinel case to ELEVATED | Investigate peer health; consider forced eviction |
| Span coverage gap (untraced hop in mesh) | All | Evidence must survive Board, regulator, and sovereign-auditor scrutiny | Open Sentinel case; flag evidence gap | Fix tracer configuration; verify OTEL endpoint is reachable |
| `anchor_pending=true` records accumulating beyond waiver | All | Evidence must survive Board, regulator, and sovereign-auditor scrutiny | Open Sentinel case; contact Sovereign Auditor | Force compaction run; investigate KoreChain validator set liveness |
| Transport latency P99 breaching 200 ms SLO | All | Transport observability and sovereign routing metrics | Open SLO breach record within 15 minutes | Run pprof profile; identify bottleneck; tune or scale affected service |


## 9. References

1. `docs/whitepapers/korechain-certification.md`
2. `docs/whitepapers/build/courses/curriculum.py`
3. RFC 5246 (TLS 1.2)
4. RFC 8446 (TLS 1.3)
5. NIST SP 800-77 Rev 1 (IPsec VPNs)
6. RFC 9000 (QUIC â€” transport-layer multiplexing)
7. ENISA guidelines on secure communications
8. ISO/IEC 27033 (Network security)
9. KoreMesh production operating doctrine
10. KoreChain.Validators (transport) production operating doctrine
11. KoreBridge (mesh transport) production operating doctrine
12. OpenTelemetry Specification v1.x (spans, attributes, propagation)
13. Prometheus data model and exposition format
14. libp2p specification â€” GossipSub v1.1


## 10. Closing Statement

The Mesh & Transport Engineer credential establishes the sovereign implementation floor for correct
construction, deployment, and operation of the track's mesh transport protocol components. The holder is
not merely conversant with the doctrine: the holder builds systems that embody it. Every span emitted,
every dead-letter message triaged, every attestation record signed, and every circuit-breaker state managed
is an act of sovereign engineering. The Board of Examiners marks against that standard â€” not against
the candidate's intent, but against the attributable, machine-verifiable evidence of what the candidate
actually built and deployed.


## 11. Operational Run-Books for Common Engineer Tasks

### 11.1 Daily start-of-shift procedure

The following procedure must be completed at the start of every engineering shift on the corridor. The
procedure takes approximately 10 minutes. No production changes may be made until the checklist is
complete.

1. Confirm LICK key handle is valid and not within 7 days of rotation deadline:
   ```bash
   korecli lick resolve --family lick-family:prod:mesh-transport:e:${ENGINEER_ID} --corridor ${CORRIDOR_REF}
   ```
2. Run the anchor-gap report and confirm zero gaps:
   ```bash
   korecli forensics anchor-gap-report --corridor corridor:prod:mesh-transport-e --out ./daily/anchor-gaps-$(date +%Y%m%d).json
   ```
3. Inspect the DLQ depth and confirm it is below the alert threshold (100 messages):
   ```bash
   korecli mesh-transport dlq list --corridor corridor:prod:mesh-transport-e | jq '.total_count'
   ```
4. Review circuit-breaker states and confirm all peers are in CLOSED state:
   ```bash
   korecli mesh-transport circuit-breaker status --corridor corridor:prod:mesh-transport-e
   ```
5. Confirm KorePulse signal is GREEN:
   ```bash
   korecli korepulse signal --corridor corridor:prod:mesh-transport-e
   ```
6. Review Sentinel open cases assigned to the mesh-transport corridor:
   ```bash
   korecli sentinel cases --corridor corridor:prod:mesh-transport-e --status open
   ```
7. Review transport attestation schedule and confirm the last attestation is within 15 minutes:
   ```bash
   korecli mesh-transport attest status --corridor corridor:prod:mesh-transport-e
   ```
8. Check telemetry for any P99 latency values exceeding 150 ms (pre-breach warning):
   ```bash
   korecli mesh-transport profile latency --corridor corridor:prod:mesh-transport-e --percentile 99 --window 900 --warn-ms 150
   ```

If any item fails, the engineer must open a Sentinel case before proceeding. The shift-start checklist
result is itself logged as an artefact with `correlation_ref` and `anchor_tx_id`.

### 11.2 Responding to a KorePulse CRITICAL signal

When a KorePulse CRITICAL signal arrives, the engineer must execute the following response within 90
seconds of signal receipt. The response procedure is logged in real time with an auto-generated
correlation ID.

1. Confirm signal receipt and generate a correlation ID:
   ```bash
   export CORR_ID=$(korecli corr new --corridor corridor:prod:mesh-transport-e)
   echo "CRITICAL response correlation: $CORR_ID"
   ```
2. Verify the IngressThrottle has automatically applied CRITICAL reduction (90% global, 80% per-peer):
   ```bash
   korecli mesh-transport ingress-throttle status --corridor corridor:prod:mesh-transport-e
   ```
3. If automatic throttle has not applied, apply it manually:
   ```bash
   korecli mesh-transport ingress-throttle force-level --level CRITICAL --corridor corridor:prod:mesh-transport-e --persona $ENGINEER_PERSONA --lick-key $LICK_KEY_HANDLE --correlation $CORR_ID
   ```
4. Open a Sentinel case referencing the correlation ID:
   ```bash
   korecli sentinel open --corridor corridor:prod:mesh-transport-e --category INGRESS_THROTTLE_CRITICAL --correlation $CORR_ID --persona $ENGINEER_PERSONA
   ```
5. Notify the Sovereign Auditor through the sovereign escalation channel with the Sentinel case ID and correlation ID.
6. Monitor DDoSShield proof-of-work rejection rates every 5 minutes until signal returns to GREEN.
7. Do not reduce throttle until KorePulse signal returns to AMBER or GREEN.
8. When signal recovers, close the Sentinel case with a full timeline and anchor the closure record.

### 11.3 Rotating a leaf TLS certificate

The following procedure must be followed for every leaf TLS certificate rotation. Certificates must be
rotated before their expiry date. An expired certificate is a Bond matter.

1. Generate a new leaf certificate signing request using the sovereign CA toolchain:
   ```bash
   korecli korebridge mtls new-csr --node-id $NODE_ID --corridor corridor:prod:mesh-transport-e --out ./certs/node-$NODE_ID-$(date +%Y%m%d).csr
   ```
2. Submit the CSR to the Kore Nation Certificate Authority and receive the signed leaf certificate.
3. Verify the certificate chain is valid to the root CA:
   ```bash
   korecli korebridge mtls verify-chain --cert ./certs/node-$NODE_ID-$(date +%Y%m%d).pem --root ./certs/kore-root-ca.pem
   ```
4. Install the new certificate on the transport node:
   ```bash
   korecli korebridge mtls install-cert --node-id $NODE_ID --cert ./certs/node-$NODE_ID-$(date +%Y%m%d).pem --corridor corridor:prod:mesh-transport-e --persona $ENGINEER_PERSONA --lick-key $LICK_KEY_HANDLE
   ```
5. Reload the trust store on the running deployment:
   ```bash
   kubectl exec -n korenet-prod deploy/korebridge-mesh-transport -- korebridged reload-trust-store
   ```
6. Run a handshake verification test with at least three known peers:
   ```bash
   korecli korebridge mtls handshake-test --node-id $NODE_ID --peer-handles $PEER_HANDLES --corridor corridor:prod:mesh-transport-e
   ```
7. Confirm the rotation record is anchored within SLO:
   ```bash
   korecli mesh-transport anchor verify --correlation $CORR_ID --slo-seconds 90
   ```

### 11.4 Handling an anchor SLO breach

If a write operation does not receive an `anchor_tx_id` within 90 seconds, the engineer must treat the
event as an SLO breach and execute the following procedure.

1. Set `anchor_pending=true` on the affected record immediately.
2. Enqueue the record to the compaction re-try queue:
   ```bash
   korecli mesh-transport anchor requeue --record-id $RECORD_ID --corridor corridor:prod:mesh-transport-e --persona $ENGINEER_PERSONA
   ```
3. Open a Sentinel case with category `ANCHOR_SLO_BREACH` and the record ID:
   ```bash
   korecli sentinel open --corridor corridor:prod:mesh-transport-e --category ANCHOR_SLO_BREACH --record-id $RECORD_ID --persona $ENGINEER_PERSONA
   ```
4. Investigate the KoreChain anchor service health:
   ```bash
   korecli korechain status --validator-set --corridor corridor:prod:mesh-transport-e
   ```
5. If the validator set is below quorum, request a compaction-lag waiver from the Registrar with the
   Sentinel case ID and the estimated time to quorum restoration.
6. Once the anchor is confirmed, update the Sentinel case with the `anchor_tx_id` and close.
7. Record the breach, root cause, and resolution in the daily SLO breach report.


## 12. Sovereign Glossary

| Term | Definition |
|---|---|
| `anchor_pending` | Flag on a record indicating the KoreChain anchor has not yet been confirmed; record is not sovereign-grade evidence until cleared |
| `anchor_tx_id` | Unique identifier of the KoreChain transaction that confirms the evidentiary anchor of a record |
| Bond of Honour absolute | The sovereign covenant binding all engineers to non-suppression of evidence, non-interference with corridor integrity, and immediate escalation of breaches |
| `CorridorSdn` | Software-defined networking overlay mapping logical corridor identifiers to physical network paths |
| `correlation_ref` | Kore-format correlation ID linking all records within a single sovereign operation |
| `DDoSShield` | Rate-limiting ingress protection service using token buckets and cryptographic proof-of-work |
| dead-letter queue (DLQ) | Queue receiving messages that have failed routing after all retry attempts are exhausted |
| `EvictionPolicy` | Deterministic service evicting misbehaving peers when their score falls below the sovereign eviction threshold |
| `GossipProtocol` | Rate-limited pub/sub gossip service implementing libp2p/GossipSub discipline |
| `IngressThrottle` | Service applying KorePulse-driven dynamic throttling to inbound message rates |
| KoreChain | The sovereign distributed ledger that provides immutable anchoring for all evidence artefacts |
| KorePulse | The sovereign signals service publishing corridor health levels (GREEN / AMBER / RED / CRITICAL) |
| LICK | The Kore Institutional Cryptographic Keychain; provides HMAC-SHA256 integrity and RSA-4096 signing |
| `MeshForensicsKit` | Forensic toolkit that reconstructs mesh state from persisted trace and anchor records |
| `MeshTelemetry` | Service collecting and exporting gossip fanout, latency, and delivery guarantee telemetry |
| `MTLSHandshake` | Service managing the mutual-TLS handshake lifecycle for all transport connections |
| `NATTraversalKit` | STUN/TURN-style kit enabling transport nodes behind NAT to participate in the sovereign mesh |
| `PeerGraph` | In-memory directed graph of peers with scores and liveness signals, persisted to the sovereign data model |
| `PeerScoreRubric` | Normalised scoring function composing latency, drop rate, and honesty signals for each peer |
| `QuicMultiplexer` | QUIC-based multiplexer eliminating head-of-line blocking across validator duty streams |
| `RouteTable` | Dynamic routing table selecting sovereign corridor paths based on peer scores and corridor health |
| Sentinel | The sovereign audit surface; receives cases opened by engineers for breaches, SLO violations, and escalations |
| `SessionResumptionCache` | Cache of mTLS session tickets reducing repeated handshake overhead for known peers |
| Sovereign Auditor | The institutional role empowered to review all engineering evidence and escalate Bond matters |
| SLO | Service Level Obligation; write SLO: 90 s for `anchor_tx_id`; batch SLO: 300 s for compaction |
| `TransportAttestation` | Periodic signed record confirming the health of the transport layer and integrity of the peer set |
