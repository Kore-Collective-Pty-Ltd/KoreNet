$targetPath = "C:\Code\KoreNet\KoreNet\docs\whitepapers\courses\korechain-dlt\mesh-transport\architect\02-handbook.md"
$extension = @'

---

## 11. Sandbox Configuration Guide

Candidate work within the sandbox corridor `corridor:sandbox:mesh-transport-x` prior to production examination. The sandbox environment replicates the sovereign pillars of the production corridor; evidence generated in the sandbox is anchored on the sandbox KoreChain instance and is not visible on the production chain. Sandbox evidence is not retained beyond 90 days.

### 11.1 Sandbox environment topology

The sandbox corridor provides:

- Three `KoreMesh` nodes distributed across two logical zones (`zone:sandbox:a` and `zone:sandbox:b`).
- Four `KoreChain.Validators (transport)` nodes — two per zone.
- Two `KoreBridge (mesh transport)` nodes — one per zone.
- A sandbox `CorridorSdn` controller instance replicated across both zones.
- A `NATTraversalKit` STUN/TURN relay in each zone.
- A `MeshForensicsKit` trace store with a replication factor of 2 (reduced from production's 3 for cost efficiency).
- A sandbox KoreChain anchor endpoint at `https://sandbox-chain.kore.internal/v1/anchor`.

All sandbox nodes accept only sandbox-signed certificates issued by the sandbox trust anchor hierarchy. Production certificates are rejected at the sandbox boundary. The sandbox trust anchor is rotated every 30 days; candidates are notified 7 days in advance and must execute the trust anchor rotation procedure as part of the lab exercises.

### 11.2 Connecting to the sandbox corridor

Candidates connect to the sandbox corridor using the `korecli` tool with the `--env sandbox` flag. All commands that modify state require a LICK-signed `Authorization` header. The sandbox LICK key is provisioned by the programme administrator at enrolment and is unique per candidate. Key rotation is required before each major assessment.

```bash
# Verify sandbox connectivity
korecli mesh-transport status \
  --corridor corridor:sandbox:mesh-transport-x \
  --env sandbox \
  --sign-with $SANDBOX_LICK_KEY

# Expected response
{
  "corridor": "corridor:sandbox:mesh-transport-x",
  "peergraph_node_count": 9,
  "routetable_version": 142,
  "anchor_pending_count": 0,
  "last_attestation_sweep": "2025-01-15T14:20:00Z",
  "anchor_tx_id": "sandbox-chain:tx:0x8f3c..."
}
```

### 11.3 Sandbox evidence pipeline

The sandbox evidence pipeline operates identically to the production pipeline with three differences. First, the anchor SLO window is relaxed to 120 seconds for write events (production: 90 seconds) to reduce candidate pressure during exploratory exercises. Second, the KoreChain sweep interval is 5 minutes (production: 15 minutes) to accelerate anchor confirmation during exercises. Third, the `anchor_pending=true` escalation threshold is 30 minutes (production: 48 hours).

These relaxations are noted in all sandbox evidence records in the `sandbox_mode` field. Candidates must be aware that sandbox SLO parameters differ from production parameters and must cite production parameters in examination answers.

### 11.4 Resetting sandbox state

Candidates may reset the sandbox corridor to the initial post-deployment state using the following command. This operation is irreversible; all sandbox evidence records generated before the reset are deleted from the sandbox KoreChain. The reset command requires the candidate's LICK signature and a `reset_reason` string that is recorded in the sandbox reset log.

```bash
korecli mesh-transport sandbox-reset \
  --corridor corridor:sandbox:mesh-transport-x \
  --env sandbox \
  --reset-reason "Pre-assessment clean state" \
  --sign-with $SANDBOX_LICK_KEY
```

Sandbox reset events are reported to the programme administrator and are available to faculty for grading purposes. Candidates who reset the sandbox more than five times within a 30-day period are asked to discuss their reset pattern with their Lead Faculty.

### 11.5 Sandbox performance profile

The sandbox corridor is not performance-matched to production. The sandbox KoreChain anchor endpoint has a higher median latency (approximately 30 seconds) compared to the production anchor endpoint. Candidates designing capacity models must use production performance parameters from the capacity planning worksheet (Section 15), not sandbox observations, as the basis for SLO calculations.

The sandbox gossip fanout rate is limited to 100 messages per second per source peer (production: depends on corridor design and capacity model). This limit is imposed to prevent candidates from inadvertently saturating the shared sandbox infrastructure.

---

## 12. CLI Reference for Architect Operations

The following CLI command reference covers the primary operations required for Architect-tier lab exercises and production design validation. All commands use the `korecli` tool and require a LICK-signed `Authorization` header.

### 12.1 KoreMesh operations

```bash
# Get current PeerGraph state
korecli mesh-transport koremesh peergraph \
  --corridor $CORRIDOR_REF \
  --format json \
  --sign-with $LICK_KEY_FAMILY

# Get current RouteTable
korecli mesh-transport koremesh routetable \
  --corridor $CORRIDOR_REF \
  --format json \
  --sign-with $LICK_KEY_FAMILY

# Trigger manual TransportAttestation sweep
korecli mesh-transport koremesh attest \
  --corridor $CORRIDOR_REF \
  --reason "manual-sweep-pre-assessment" \
  --sign-with $LICK_KEY_FAMILY

# Get evidence record by ID
korecli mesh-transport koremesh evidence \
  --corridor $CORRIDOR_REF \
  --id $EVIDENCE_ID \
  --sign-with $LICK_KEY_FAMILY

# Initiate peer eviction (requires Operator or Architect entitlement)
korecli mesh-transport koremesh evict-peer \
  --corridor $CORRIDOR_REF \
  --peer-id $PEER_ID \
  --reason "score-below-threshold" \
  --sign-with $LICK_KEY_FAMILY

# Verify anchor
korecli chain verify-anchor \
  --anchor-tx-id $ANCHOR_TX_ID \
  --record-hash $RECORD_CONTENT_HASH \
  --corridor $CORRIDOR_REF \
  --sign-with $LICK_KEY_FAMILY
```

### 12.2 KoreChain.Validators (transport) operations

```bash
# Get gossip statistics
korecli mesh-transport korechain-validators gossip-stats \
  --corridor $CORRIDOR_REF \
  --window 60s \
  --sign-with $LICK_KEY_FAMILY

# Manually trigger IngressThrottle level change (emergency use)
korecli mesh-transport korechain-validators ingress-throttle \
  --corridor $CORRIDOR_REF \
  --level 3 \
  --reason "DDoS-response" \
  --sign-with $LICK_KEY_FAMILY

# Query MeshForensicsKit trace for a time window
korecli mesh-transport korechain-validators forensics replay \
  --corridor $CORRIDOR_REF \
  --from "2025-01-15T14:00:00Z" \
  --to   "2025-01-15T14:30:00Z" \
  --output-dir ./forensics-output \
  --sign-with $LICK_KEY_FAMILY

# Get NATTraversalKit relay status
korecli mesh-transport korechain-validators nat-status \
  --corridor $CORRIDOR_REF \
  --sign-with $LICK_KEY_FAMILY
```

### 12.3 KoreBridge (mesh transport) operations

```bash
# Get MTLSHandshake statistics
korecli mesh-transport korebridge mtls-stats \
  --corridor $CORRIDOR_REF \
  --window 300s \
  --sign-with $LICK_KEY_FAMILY

# Get DDoSShield challenge statistics
korecli mesh-transport korebridge ddos-stats \
  --corridor $CORRIDOR_REF \
  --window 300s \
  --sign-with $LICK_KEY_FAMILY

# Get QuicMultiplexer stream allocation status
korecli mesh-transport korebridge quic-streams \
  --corridor $CORRIDOR_REF \
  --sign-with $LICK_KEY_FAMILY

# Get CorridorSdn flow table state
korecli mesh-transport korebridge sdn-flows \
  --corridor $CORRIDOR_REF \
  --format json \
  --sign-with $LICK_KEY_FAMILY

# Get MeshTelemetry snapshot
korecli mesh-transport korebridge telemetry \
  --corridor $CORRIDOR_REF \
  --metrics fanout_rate,delivery_latency_p99,anchor_latency_p99 \
  --window 60s \
  --sign-with $LICK_KEY_FAMILY
```

### 12.4 Evidence and anchor operations

```bash
# List records with anchor_pending=true
korecli mesh-transport evidence list \
  --corridor $CORRIDOR_REF \
  --filter anchor_pending=true \
  --sign-with $LICK_KEY_FAMILY

# Manually queue records for compaction anchoring
korecli mesh-transport evidence compact \
  --corridor $CORRIDOR_REF \
  --filter anchor_pending=true \
  --sign-with $LICK_KEY_FAMILY

# Get anchor pipeline latency metrics
korecli mesh-transport anchor pipeline-stats \
  --corridor $CORRIDOR_REF \
  --percentiles p50,p95,p99 \
  --sign-with $LICK_KEY_FAMILY

# Produce evidence bundle for Board or regulator
korecli mesh-transport evidence bundle \
  --corridor $CORRIDOR_REF \
  --from "2025-01-01T00:00:00Z" \
  --to   "2025-01-15T23:59:59Z" \
  --include-forensics \
  --output-path ./evidence-bundle.zip \
  --sign-with $LICK_KEY_FAMILY
```

---

## 13. Monitoring and Alerting Architecture

### 13.1 Mandatory alert definitions

The following table defines the mandatory alerts that must be configured in every production Mesh & Transport corridor. Alerts are consumed by the corridor's Sentinel instance and may trigger `CASE_OPEN` or `CASE_ELEVATED` records depending on severity.

| Alert name | Condition | Severity | Sentinel action | Pillar |
|---|---|---|---|---|
| `anchor_slo_breach_write` | `evidence.anchor_confirm_latency_p99 > 90s` | Critical | `CASE_ELEVATED` | Pillar 7 |
| `anchor_slo_warn_write` | `evidence.anchor_confirm_latency_p99 > 60s` | Warning | `CASE_OPEN` | Pillar 7 |
| `anchor_pending_count_high` | `anchor_pending_count > 100` | Warning | `CASE_OPEN` | Pillar 7 |
| `anchor_pending_stale_48h` | Any record with `anchor_pending=true` for > 48 h | Critical | `CASE_ELEVATED` | Pillar 7 |
| `gossip_amplification_detected` | Anti-amplification filter triggered at any node | High | `CASE_OPEN` | Pillar 2 |
| `peer_eviction_unanticipated` | `EvictionPolicy` triggers without prior grace period | High | `CASE_OPEN` | Pillar 3 |
| `mtls_handshake_failure_rate` | `mtls_handshake_failure_rate > 0.01` (1%) | Warning | `CASE_OPEN` | Pillar 1 |
| `ingress_throttle_active` | `IngressThrottle` level > 0 for any node | Info | Log | Pillar 6 |
| `ingress_throttle_max` | `IngressThrottle` level at maximum for > 60 s | High | `CASE_OPEN` | Pillar 6 |
| `routetable_stale` | `RouteTable` not refreshed within 2x the configured refresh interval | Warning | `CASE_OPEN` | Pillar 5 |
| `transport_attestation_missed` | `TransportAttestation` sweep not completed within interval | Critical | `CASE_ELEVATED` | Pillar 5 |
| `corridorsdn_controller_unreachable` | `CorridorSdn` controller unreachable from any KoreBridge node | Critical | `CASE_ELEVATED` | Pillar 4 |
| `peergraph_merkle_mismatch` | `PeerGraph` Merkle root inconsistent across nodes | Critical | `CASE_ELEVATED` | Pillar 1 |
| `ddosshield_challenge_spike` | DDoS challenge issuance rate > 10x baseline over 60 s | High | `CASE_OPEN` | Pillar 6 |
| `quic_connection_migration_loss` | Evidence records lost during QUIC connection migration | Critical | `CASE_ELEVATED` | Pillar 7 |

### 13.2 Metric retention policy

`MeshTelemetry` metrics are retained according to the following policy. Raw metrics are retained for 30 days at 1-minute granularity. Downsampled metrics (5-minute aggregates) are retained for 1 year. Annual summaries are retained for 7 years. This policy satisfies both the operational monitoring needs and the 7-year sovereign evidence retention requirement.

Metrics that are correlated with a `CASE_ELEVATED` investigation are frozen in their raw form for the duration of the investigation plus 90 days. Frozen metrics cannot be downsampled or deleted until the `CASE_ELEVATED` is formally closed by the Corridor Chamber.

### 13.3 Telemetry correlation with KoreChain anchors

For every `CASE_ELEVATED` investigation, `MeshTelemetry` data must be correlated with KoreChain evidence anchors. The correlation procedure is:

1. Identify the time range of interest from the `CASE_ELEVATED` record.
2. Query `MeshForensicsKit` for all traces within the time range.
3. Extract `anchor_tx_id` values from all evidence records in the time range.
4. Verify each `anchor_tx_id` against the KoreChain read endpoint.
5. Produce a correlation table mapping each telemetry event to its corresponding KoreChain anchor.
6. Include the correlation table in the evidence bundle submitted to the Corridor Chamber.

Any telemetry event that lacks a corresponding KoreChain anchor must be explicitly explained in the investigation report. The explanation must identify the reason the anchor is absent and the corrective action taken.

### 13.4 Dashboard design recommendations

The architect must specify the monitoring dashboard layout for the corridor. The following panels are mandatory in the primary operations dashboard:

- **Evidence pipeline latency panel.** Time-series graph of `evidence.sign_latency_p99`, `evidence.write_latency_p99`, `anchor.request_latency_p99`, and `anchor.confirm_latency_p99`. Alert thresholds overlaid. Time window: last 60 minutes.
- **Anchor pending count panel.** Gauge showing current `anchor_pending_count`. Alert threshold line at 100. Time window: current.
- **Peer graph health panel.** Table showing all peers with their current `PeerScoreRubric` score, last liveness signal, and `anchor_pending` status. Sorted by score ascending.
- **Gossip rate panel.** Per-peer gossip rate time-series. Rate cap line overlaid. Flags for anti-amplification filter triggers.
- **DDoS activity panel.** Time-series of DDoS challenge issuance rate and `IngressThrottle` level. Alert threshold lines overlaid.
- **QUIC stream utilisation panel.** Per-stream-class utilisation gauge. Backpressure event markers.
- **Trust boundary events panel.** Time-series of mTLS handshake success and failure rates. Certificate expiry events annotated.

---

## 14. Trust Anchor Management

### 14.1 Trust anchor hierarchy

The sovereign trust anchor hierarchy for the Mesh & Transport corridor consists of three tiers.

**Tier 1 — Root CA.** Operated by the Kore Nation sovereign authority. The root CA certificate has a validity period of 10 years. The root CA signs only intermediate CA certificates. The root CA private key is held in a hardware security module (HSM) that never leaves sovereign custody. Rotation of the root CA requires a sovereign ceremony with Board of Examiners witness.

**Tier 2 — Intermediate CAs.** One intermediate CA per corridor region or per corridor sensitivity classification. Intermediate CA certificates have a validity period of 3 years. The intermediate CA private key is held in an HSM. Intermediate CA certificates are signed by the Tier 1 root CA. Rotation of an intermediate CA requires the dual-anchor acceptance ceremony described in Section 4.3.5.

**Tier 3 — Leaf certificates.** One leaf certificate per corridor peer or per persona. Leaf certificates have a validity period of 1 year with automated renewal at 30 days before expiry. The leaf certificate private key is held in the peer's secure enclave or HSM. Leaf certificates are signed by the Tier 2 intermediate CA for the peer's corridor region.

### 14.2 Certificate lifecycle management

| Event | Trigger | Action required | Evidence record | Anchor SLO |
|---|---|---|---|---|
| Leaf certificate issuance | New peer joins corridor | CSR submitted to intermediate CA; certificate issued and installed | `mtls_cert_issued` record | 90 s |
| Leaf certificate renewal | 30 days before expiry | Automated renewal process invoked; new certificate installed; old certificate revoked | `mtls_cert_renewed` record | 90 s |
| Leaf certificate revocation | Peer eviction or compromise | Intermediate CA CRL updated; `SessionResumptionCache` invalidated for peer | `mtls_cert_revoked` record | 90 s |
| Intermediate CA rotation | Certificate approaching expiry (6 months before) | Dual-anchor acceptance ceremony; all leaf certificates re-signed under new intermediate CA | `trust_anchor_rotation` record | 90 s |
| Root CA rotation | Certificate approaching expiry (2 years before) | Sovereign ceremony with Board witness; all intermediate CAs re-signed; full corridor trust rebuild | `root_ca_rotation` record | 90 s |
| CRL publication | After any revocation event | CRL published to all `KoreBridge (mesh transport)` nodes within 60 seconds | `crl_published` record | 90 s |

### 14.3 Trust anchor rotation ceremony procedure

The trust anchor rotation ceremony is the procedure for replacing a Tier 2 intermediate CA certificate. It must be executed exactly as described; deviation from the procedure is a Bond of Honour violation.

**Step 1.** Open a maintenance window record on KoreChain, citing the intermediate CA certificate serial number, the reason for rotation, and the identity of the responsible architect. Record `anchor_tx_id`.

**Step 2.** Generate the new intermediate CA certificate signed by the Tier 1 root CA. Record the new certificate's serial number, validity period, and signing timestamp in the evidence record.

**Step 3.** Distribute the new intermediate CA certificate to all `KoreBridge (mesh transport)` nodes. Configure all nodes to accept both old and new intermediate CA certificates (dual-anchor acceptance period begins). Record the distribution completion time and confirmation from all nodes in the evidence record.

**Step 4.** Issue new leaf certificates to all corridor peers, signed under the new intermediate CA. This step may be batched; the batch must complete within 48 hours (the dual-anchor acceptance window).

**Step 5.** Revoke the old intermediate CA certificate via CRL update. Publish the CRL to all nodes. Flush the `SessionResumptionCache` for all sessions established under the old intermediate CA.

**Step 6.** Verify that no corridor traffic is using certificates signed by the old intermediate CA. Run a `TransportAttestation` sweep and confirm that the sweep attestation record shows 0 peers with certificates under the old intermediate CA.

**Step 7.** Close the maintenance window record on KoreChain. Record the `anchor_tx_id` of the closure record. The evidence bundle for the rotation ceremony comprises all records from Steps 1-7.

### 14.4 Certificate revocation response procedure

When a leaf certificate is compromised, the response must be immediate:

```bash
# Step 1: Revoke the certificate
korecli mesh-transport korebridge revoke-cert \
  --corridor $CORRIDOR_REF \
  --cert-serial $COMPROMISED_CERT_SERIAL \
  --reason "key-compromise" \
  --sign-with $LICK_KEY_FAMILY

# Step 2: Publish updated CRL
korecli mesh-transport korebridge publish-crl \
  --corridor $CORRIDOR_REF \
  --sign-with $LICK_KEY_FAMILY

# Step 3: Invalidate session cache for affected peer
korecli mesh-transport koremesh invalidate-sessions \
  --corridor $CORRIDOR_REF \
  --peer-id $COMPROMISED_PEER_ID \
  --sign-with $LICK_KEY_FAMILY

# Step 4: Verify peer cannot reconnect
korecli mesh-transport korebridge mtls-stats \
  --corridor $CORRIDOR_REF \
  --filter peer-id=$COMPROMISED_PEER_ID \
  --window 60s \
  --sign-with $LICK_KEY_FAMILY
```

The complete sequence from revocation command to verified peer exclusion must complete within 90 seconds. The evidence records for all four steps must be anchored within 90 seconds each.

---

## 15. Capacity Planning Worksheet

### 15.1 Production performance parameters

The following table provides the production performance parameters that must be used as the basis for capacity planning calculations. These values are derived from the production KoreMesh and KoreBridge performance baselines. Sandbox values must not be used.

| Parameter | Production baseline | Notes |
|---|---|---|
| Peer join event throughput | 50 events/s burst, 5 events/s sustained | At corridor launch or major rebalancing |
| `PeerGraph` write latency P99 | 20 ms | Within a single zone |
| `GossipProtocol` propagation P99 (intra-zone) | 5 ms | Full mesh within zone |
| `GossipProtocol` propagation P99 (cross-zone) | 25 ms | Via zone relay node |
| mTLS handshake latency P99 | 8 ms | Hardware TLS offload enabled |
| mTLS handshake rate P99 | 200 handshakes/s per KoreBridge node | During peer-join burst |
| QUIC connection establishment P99 | 4 ms (1-RTT) | No prior session |
| QUIC connection establishment P99 | 2 ms (0-RTT) | With `SessionResumptionCache` hit |
| KoreChain anchor confirmation P50 | 18 s | Production chain under normal load |
| KoreChain anchor confirmation P99 | 62 s | Production chain under peak load |
| `TransportAttestation` sweep duration P99 | 45 s | 96 nodes |
| `MeshForensicsKit` trace ingestion rate | 500 MB/h sustained | All corridors active |
| `DDoSShield` challenge processing rate | 10,000 challenges/s per KoreBridge node | During DDoS event |

### 15.2 Capacity model template

The capacity model must address the following questions:

1. What is the maximum peer count for this corridor design?
2. What is the P99 `GossipProtocol` propagation time across the full peer set?
3. What is the P99 `TransportAttestation` sweep duration for the maximum peer count?
4. What is the P99 anchor pipeline latency at peak event rate?
5. Is the P99 anchor pipeline latency within the 80-second operational budget (10-second margin before SLO breach)?
6. What is the `DDoSShield` capacity required to handle the P99 challenge rate plus a 3x DDoS multiplier?
7. What is the `MeshForensicsKit` storage required for a 7-year retention window at the P99 trace ingestion rate?
8. What is the `SessionResumptionCache` capacity required at the maximum peer count and session refresh rate?

### 15.3 KoreMesh node sizing formula

```
Required KoreMesh nodes per zone = ceil(
  (max_peer_count * peer_record_size_bytes) /
  (node_memory_bytes * target_utilisation_factor)
)

Where:
  peer_record_size_bytes  = 4,096  (average including evidence fields)
  node_memory_bytes       = 32 GB  (minimum production node)
  target_utilisation_factor = 0.6  (60% memory utilisation target)
```

For a corridor with 96 peers: `ceil((96 * 4096) / (32 * 1024^3 * 0.6))` = 1 node minimum. However, the minimum for zone-level resilience is 3 nodes per zone (quorum requirement), so 3 is the floor regardless of the formula result.

### 15.4 Evidence pipeline latency budget

| Stage | Budget (s) | Notes |
|---|---:|---|
| LICK signing | 2 | RSA-4096 signing overhead |
| Evidence record write | 5 | Including replication confirmation |
| Anchor batch wait | 15 | 15-second batch cadence (ADR-MT-002) |
| Anchor request to KoreChain | 10 | Network transit |
| KoreChain confirmation P99 | 62 | From production baseline |
| `anchor_tx_id` population | 3 | Database update |
| **Total P99 budget** | **97** | **Exceeds SLO by 7 s** |

Note: The total P99 budget of 97 seconds slightly exceeds the 90-second SLO at production peak. The architect must ensure that the anchor pipeline is not on the P99 path by designing for: a KoreChain node within 50 ms round-trip of the corridor; hardware TLS offload to reduce signing overhead to < 1 s; and evidence record write confirmation with local acknowledgement only (not cross-zone). With these optimisations, the P99 budget reduces to approximately 80 seconds, within the operational alert threshold.

---

## 16. Incident Response for Transport Failures

### 16.1 Incident severity classification

| Severity | Condition | Response time | Evidence obligation |
|---|---|---|---|
| P1 — Corridor outage | All corridor ingress unavailable | 15 minutes to first response | `CASE_ELEVATED` opened immediately |
| P2 — Partial degradation | >10% of peers unreachable; SLO at risk | 30 minutes to first response | `CASE_OPEN` opened within 30 min |
| P3 — SLO warning | P99 anchor latency > 60 s; no breach yet | 2 hours to first response | Alert acknowledged; monitoring escalated |
| P4 — Evidence anomaly | Any `anchor_pending=true` record > 4 hours | 4 hours to first response | `CASE_OPEN` with compaction task |
| P5 — Operational | Non-SLO-affecting anomaly | Next business day | Log entry; no Sentinel case |

### 16.2 First-response procedure for P1 corridor outage

```bash
# Step 1: Assess current state
korecli mesh-transport status \
  --corridor $CORRIDOR_REF \
  --format full \
  --sign-with $LICK_KEY_FAMILY

# Step 2: Check CorridorSdn controller
korecli mesh-transport korebridge sdn-flows \
  --corridor $CORRIDOR_REF \
  --format json \
  --sign-with $LICK_KEY_FAMILY

# Step 3: Check KoreBridge node health
korecli mesh-transport korebridge health \
  --corridor $CORRIDOR_REF \
  --all-nodes \
  --sign-with $LICK_KEY_FAMILY

# Step 4: If CorridorSdn unreachable, invoke fail-closed verification
korecli mesh-transport korebridge sdn-fail-state \
  --corridor $CORRIDOR_REF \
  --sign-with $LICK_KEY_FAMILY

# Step 5: If zone failure confirmed, trigger zone failover
korecli mesh-transport koremesh zone-failover \
  --corridor $CORRIDOR_REF \
  --failed-zone $FAILED_ZONE \
  --target-zone $STANDBY_ZONE \
  --sign-with $LICK_KEY_FAMILY
```

The architect is responsible for ensuring that first-response runbooks are up to date and aligned with the current corridor design. Out-of-date runbooks that cause an extended corridor outage are a Bond of Honour violation.

### 16.3 Evidence obligation during incident response

During a P1 or P2 incident, the responsible architect must ensure that all incident response actions are themselves LICK-signed and anchored. An incident response that produces unanchored actions is an evidence gap regardless of whether the response was operationally effective.

The incident evidence bundle must include: the initial assessment record; all commands executed during the response with their LICK-signed records; the `anchor_tx_id` for each record; a timeline narrative; the root cause finding; and the corrective action plan. The bundle must be submitted to the Corridor Chamber within 24 hours of incident closure.

### 16.4 Post-incident review obligations

After every P1 or P2 incident, the `KN-X-DLT-MT` holder responsible for the corridor design must produce a post-incident review that addresses:

1. Whether the incident was within the scope of the DR design (Section 5.7).
2. Whether the incident evidence is complete and anchored.
3. Whether the root cause reveals a design gap not covered by an ADR.
4. Whether the capacity model requires revision.
5. What corrective actions have been taken or are planned.
6. Whether any Bond of Honour obligations were affected.

The post-incident review is submitted to the Corridor Chamber and is retained as a design record for the lifetime of the corridor.

---

## 17. Glossary of Doctrinal Terms

| Term | Definition |
|---|---|
| Anchor | A KoreChain transaction record that provides cryptographic proof that a specific sovereign event occurred at a specific time. |
| `anchor_pending` | A boolean flag set to `true` for evidence records whose `anchor_tx_id` has not yet been populated; cleared when the KoreChain anchor is confirmed. |
| `anchor_tx_id` | The KoreChain transaction identifier assigned when an evidence record is anchored. |
| Attestation sweep | A periodic operation that sweeps all corridor peers and produces a signed, anchored summary of corridor health and the current peer set. |
| Bond of Honour | The sovereign ethical contract binding all Kore Nation credential holders; at the Architect tier it extends to design integrity. |
| Corridor | A named, sovereign-operated communication channel between Kore Nation participants; the unit of trust boundary and evidence scope. |
| `CorridorSdn` | The software-defined networking overlay that maps logical corridor identifiers to physical transport paths. |
| DDoS | Distributed Denial of Service; an attack that floods the corridor ingress with traffic to exhaust resources. |
| `DDoSShield` | The rate-limiting ingress protection component that uses hash-based challenges to filter DDoS traffic. |
| Evidence gap | A period during which corridor events occurred but no corresponding anchored evidence records exist; a sovereign evidence failure. |
| Evidence SLO | The service-level objective requiring evidence records to carry an `anchor_tx_id` within 90 seconds (write) or 300 seconds (batch compaction). |
| `EvictionPolicy` | The deterministic policy governing the removal of misbehaving peers from the corridor peer graph. |
| `GossipProtocol` | The rate-limited, TTL-bounded libp2p/pubsub gossip mechanism that distributes corridor state updates. |
| `IngressThrottle` | The KorePulse-signal-driven throttle applied to sovereign ingress to limit traffic during anomalous periods. |
| KoreChain | The sovereign distributed ledger that anchors evidence records for the Kore Nation. |
| KorePulse | The sovereign monitoring and signalling service that emits operational signals consumed by `IngressThrottle` and other components. |
| LICK | The sovereign signing scheme using HMAC-SHA256 (message authentication) and RSA-4096 (key operations). |
| `MeshForensicsKit` | The forensic toolkit that stores gossip traces and supports replay for investigating past corridor states. |
| `MeshTelemetry` | The telemetry surface collecting metrics on gossip fanout, delivery latency, and routing health. |
| `MTLSHandshake` | The mutual-TLS handshake component enforcing sovereign trust anchors on all corridor connections. |
| `NATTraversalKit` | The STUN/TURN-style toolkit enabling edge peers behind NAT devices to join the corridor. |
| `PeerGraph` | The live directed graph of corridor peers with associated scores, liveness signals, and routing annotations. |
| `PeerScoreRubric` | The normalised scoring rubric composing latency, drop, and honesty dimensions for each corridor peer. |
| `QuicMultiplexer` | The QUIC-based multiplexer that maps validator duties to independent QUIC streams. |
| `RouteTable` | The dynamic routing table derived from `PeerGraph` that selects the active path for each corridor destination. |
| `SessionResumptionCache` | The TLS session resumption cache that reduces handshake cost for known peers. |
| Sovereign Auditor | An authorised representative of the Kore Nation who may inspect corridor evidence on behalf of the Board or a regulator. |
| `TransportAttestation` | The periodic attestation of transport health and peer set, including the `PeerGraph` Merkle root. |
| Trust anchor | A certificate authority certificate that is unconditionally trusted to sign corridor participant certificates. |
| Zone-sharded mesh | A mesh topology where peers are partitioned by availability zone with inter-zone relay nodes handling cross-zone gossip. |

---

*End of KoreChain-DLT Mesh & Transport Architect Handbook (`KN-CM-DLT-MT-X-001`) — Extended.*
'@

Add-Content -Path $targetPath -Value $extension -Encoding UTF8
$lines = (Get-Content $targetPath).Count
Write-Host "02-handbook.md extended to: $lines lines"
