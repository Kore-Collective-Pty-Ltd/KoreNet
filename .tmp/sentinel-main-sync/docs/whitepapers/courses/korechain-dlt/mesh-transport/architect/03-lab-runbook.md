# KoreChain-DLT Mesh & Transport Architect â€” Lab Runbook

**Credential:** `KN-X-DLT-MT`  
**Reference:** `KN-CM-DLT-MT-X-001`  
**Corridor:** `corridor:sandbox:mesh-transport-x`  
**Document class:** Lab Runbook  

---

## Overview

This runbook defines the ten standard architecture exercises and three advanced design exercises that constitute the laboratory component of the `KN-X-DLT-MT` credential programme. All exercises are executed within the sandbox corridor `corridor:sandbox:mesh-transport-x` unless otherwise stated. Every exercise produces evidence records that are anchored on the sandbox KoreChain.

Candidates must complete exercises L-01 through L-10 before attempting the advanced exercises. Exercises are assessed against the rubric defined in Section 13 of this runbook. Incomplete exercises do not attract partial marks unless the rubric explicitly permits partial credit.

All commands use the `korecli` tool. The environment variables `$CORRIDOR_REF`, `$SANDBOX_LICK_KEY`, and `$LICK_KEY_FAMILY` must be set before executing any exercise command. Values are provisioned at enrolment by the programme administrator.

---

## L-01: PeerGraph inspection and Merkle root verification

### Objective

Inspect the current `PeerGraph` state, verify the Merkle root is consistent across all nodes, and produce an anchored attestation record proving the inspection.

### Background

The `PeerGraph` is the live directed graph of all corridor peers. Its Merkle root is included in every `TransportAttestation` record and is used by the corridor to detect unauthorised peer modifications. An architect must be able to verify that the Merkle root is consistent across all `KoreMesh` nodes and that the attestation record is anchored on KoreChain.

### Procedure

**Step 1.** Get the current `PeerGraph` state from all `KoreMesh` nodes.

```bash
korecli mesh-transport koremesh peergraph \
  --corridor $CORRIDOR_REF \
  --env sandbox \
  --format json \
  --sign-with $SANDBOX_LICK_KEY \
  > l01_peergraph_node1.json
```

Run the same command for all three sandbox `KoreMesh` nodes (the `--node` flag selects a specific node; omit it for the primary node, add `--node node2` and `--node node3` for the others). Capture the output for each node.

**Step 2.** Extract the Merkle root from each node's response.

```bash
cat l01_peergraph_node1.json | jq '.peergraph.merkle_root'
cat l01_peergraph_node2.json | jq '.peergraph.merkle_root'
cat l01_peergraph_node3.json | jq '.peergraph.merkle_root'
```

All three values must be identical. If they differ, proceed to the remediation note.

**Step 3.** Trigger a manual `TransportAttestation` sweep.

```bash
korecli mesh-transport koremesh attest \
  --corridor $CORRIDOR_REF \
  --env sandbox \
  --reason "L-01-exercise" \
  --sign-with $SANDBOX_LICK_KEY
```

Capture the `evidence_id` from the response.

**Step 4.** Wait for the evidence record to be anchored (up to 120 seconds in sandbox; 90 seconds in production). Check anchor status.

```bash
korecli mesh-transport koremesh evidence \
  --corridor $CORRIDOR_REF \
  --env sandbox \
  --id $EVIDENCE_ID \
  --sign-with $SANDBOX_LICK_KEY
```

Confirm that `anchor_pending` is `false` and `anchor_tx_id` is populated.

**Step 5.** Verify the anchor on the sandbox KoreChain.

```bash
korecli chain verify-anchor \
  --anchor-tx-id $ANCHOR_TX_ID \
  --record-hash $RECORD_CONTENT_HASH \
  --corridor $CORRIDOR_REF \
  --env sandbox \
  --sign-with $SANDBOX_LICK_KEY
```

Confirm `verified: true` in the response.

### Deliverable

A written report (minimum 300 words) addressing: the current peer count; whether the Merkle root was consistent; the `evidence_id`; the `anchor_tx_id`; the time elapsed between attestation trigger and anchor confirmation; and the architectural significance of Merkle root consistency for sovereign evidence integrity.

### Remediation note

If the Merkle root is inconsistent across nodes, do not proceed. Record the inconsistency as an anomaly, open a `CASE_OPEN` via:

```bash
korecli mesh-transport sentinel case-open \
  --corridor $CORRIDOR_REF \
  --env sandbox \
  --type "peergraph_merkle_mismatch" \
  --description "L-01 exercise: Merkle root inconsistency observed" \
  --sign-with $SANDBOX_LICK_KEY
```

Then contact the lab administrator for sandbox state review. Proceed with the exercise only after the inconsistency is resolved.

---

## L-02: GossipProtocol rate and TTL inspection

### Objective

Inspect the gossip rate configuration for the sandbox corridor, verify the anti-amplification filter is active, and produce a gossip statistics evidence record.

### Background

The `GossipProtocol` rate and TTL parameters are set per corridor. An architect must be able to inspect the running configuration, verify that the anti-amplification filter is configured correctly, and explain the relationship between TTL, amplification risk, and evidence integrity.

### Procedure

**Step 1.** Retrieve the gossip statistics for the last 60 seconds.

```bash
korecli mesh-transport korechain-validators gossip-stats \
  --corridor $CORRIDOR_REF \
  --env sandbox \
  --window 60s \
  --sign-with $SANDBOX_LICK_KEY
```

Record the following fields: `messages_received`, `messages_forwarded`, `messages_filtered_by_ttl`, `messages_filtered_by_rate`, `messages_filtered_by_anti_amplification`, `max_observed_fanout`.

**Step 2.** Verify the anti-amplification filter is active.

The `anti_amplification_filter_active` field must be `true`. If it is `false`, the corridor is in a non-sovereign state. Record this as an anomaly.

**Step 3.** Inspect the gossip configuration.

```bash
korecli mesh-transport korechain-validators gossip-config \
  --corridor $CORRIDOR_REF \
  --env sandbox \
  --sign-with $SANDBOX_LICK_KEY
```

Record: `max_fanout`, `message_ttl_hops`, `rate_cap_per_source`, `anti_amplification_multiplier_threshold`.

**Step 4.** Produce a design critique. Using the values obtained, calculate the maximum propagation depth (message TTL in hops) and the maximum message volume for a single source (rate cap per source multiplied by window). Determine whether these parameters are correctly bounded to prevent gossip storms.

**Step 5.** Create a design note evidence record documenting your findings.

```bash
korecli mesh-transport evidence create \
  --corridor $CORRIDOR_REF \
  --env sandbox \
  --type "design_review" \
  --description "L-02: Gossip configuration verified. Anti-amplification active. Findings recorded." \
  --sign-with $SANDBOX_LICK_KEY
```

### Deliverable

A written report (minimum 300 words) addressing: the gossip configuration values observed; whether the anti-amplification filter is active; a calculation of the maximum propagation depth and source volume; and an architectural assessment of whether the configuration is sufficient to prevent gossip storms.

---

## L-03: PeerScoreRubric inspection and eviction threshold design

### Objective

Inspect the `PeerScoreRubric` scores for all sandbox peers, identify any peer whose score approaches the eviction threshold, and produce an ADR-style analysis of the eviction threshold parameters.

### Background

The `PeerScoreRubric` scores each peer on three dimensions: latency normalised against corridor median, message drop rate, and protocol honesty. The composite score determines whether a peer is healthy, warned, or evicted. An architect must be able to interpret peer scores and critically evaluate the eviction threshold design.

### Procedure

**Step 1.** Get the current peer list with scores.

```bash
korecli mesh-transport koremesh peergraph \
  --corridor $CORRIDOR_REF \
  --env sandbox \
  --format json \
  --sign-with $SANDBOX_LICK_KEY \
  | jq '.peergraph.peers[] | {peer_id, score, latency_norm, drop_rate, honesty_score, status}'
```

**Step 2.** Identify the peer with the lowest composite score. Record its `peer_id`, individual dimension scores, and current status.

**Step 3.** Retrieve the eviction policy configuration.

```bash
korecli mesh-transport koremesh eviction-policy \
  --corridor $CORRIDOR_REF \
  --env sandbox \
  --sign-with $SANDBOX_LICK_KEY
```

Record: `eviction_threshold`, `grace_period_seconds`, `re_admission_score_floor`, `minimum_healthy_peer_count`.

**Step 4.** Compute the grace period countdown for the lowest-scoring peer. If the peer is already in the grace period, note the time remaining.

**Step 5.** Produce an ADR fragment. Write a two-paragraph analysis covering: (a) whether the current `eviction_threshold` is correctly set given the observed peer score distribution, citing the rubric dimensions; and (b) what the consequence would be if the minimum healthy peer count constraint caused the eviction to be deferred.

### Deliverable

A written report (minimum 400 words) containing: the peer score table; the eviction policy configuration; the computation for the lowest-scoring peer; and the ADR fragment described in Step 5.

---

## L-04: mTLS handshake verification and certificate chain inspection

### Objective

Verify the mTLS configuration of the sandbox corridor, inspect the certificate chain for two peers, and identify the trust anchor in use.

### Background

Every peer-to-peer connection in the corridor is protected by mutual TLS. The `MTLSHandshake` component enforces TLS 1.3 (RFC 8446) and validates the peer certificate chain against the sovereign trust anchor. An architect must be able to verify the cipher suite, inspect the certificate chain, and confirm the trust anchor.

### Procedure

**Step 1.** Get the mTLS statistics.

```bash
korecli mesh-transport korebridge mtls-stats \
  --corridor $CORRIDOR_REF \
  --env sandbox \
  --window 300s \
  --sign-with $SANDBOX_LICK_KEY
```

Record: `tls_version`, `cipher_suite`, `handshake_success_rate`, `handshake_failure_rate`, `session_resumption_rate`, `crl_check_enabled`.

**Step 2.** Inspect the certificate chain for the primary `KoreBridge` node.

```bash
korecli mesh-transport korebridge cert-chain \
  --corridor $CORRIDOR_REF \
  --env sandbox \
  --node korebridge-primary \
  --sign-with $SANDBOX_LICK_KEY
```

Record: leaf certificate serial number, validity period, intermediate CA serial number, root CA serial number.

**Step 3.** Verify the cipher suite is `TLS_AES_256_GCM_SHA384` (the mandatory suite for sovereign corridors). If a different suite is reported, record this as an architectural deviation.

**Step 4.** Confirm that CRL checking is enabled (`crl_check_enabled: true`). Record the last CRL refresh timestamp.

**Step 5.** Inspect the `SessionResumptionCache` for the primary KoreBridge node.

```bash
korecli mesh-transport korebridge session-cache \
  --corridor $CORRIDOR_REF \
  --env sandbox \
  --node korebridge-primary \
  --sign-with $SANDBOX_LICK_KEY
```

Record: cache size, hit rate, TTL configuration.

### Deliverable

A written report (minimum 350 words) addressing: the mTLS configuration values; the certificate chain hierarchy; confirmation of cipher suite compliance; CRL status; and an architectural assessment of the session resumption configuration in the context of Pillar 1 (libp2p/gRPC hybrid with mTLS).

---

## L-05: NAT traversal and edge ingress inspection

### Objective

Verify the `NATTraversalKit` configuration for the sandbox corridor, confirm that at least one edge peer is successfully traversing NAT, and inspect the sovereign edge ingress configuration.

### Background

Sovereign corridors may include participants operating behind NAT devices. The `NATTraversalKit` provides STUN-based address discovery and TURN-based relay for peers that cannot establish direct connections. An architect must be able to verify the NAT traversal configuration and confirm that edge peers are correctly connected.

### Procedure

**Step 1.** Get the NAT traversal status.

```bash
korecli mesh-transport korechain-validators nat-status \
  --corridor $CORRIDOR_REF \
  --env sandbox \
  --sign-with $SANDBOX_LICK_KEY
```

Record: `stun_server_address`, `turn_server_address`, `nat_traversal_active_peers`, `relay_bytes_per_second`, `direct_connection_rate`.

**Step 2.** Identify any peer whose connection mode is `relay` (as opposed to `direct`). Record the peer ID and connection mode.

**Step 3.** Inspect the sovereign edge ingress configuration for the sandbox corridor.

```bash
korecli mesh-transport korebridge ingress-config \
  --corridor $CORRIDOR_REF \
  --env sandbox \
  --sign-with $SANDBOX_LICK_KEY
```

Record: `public_endpoint`, `ingress_zone`, `nat_traversal_enabled`, `ingress_throttle_level`.

**Step 4.** If the `ingress_throttle_level` is above 0, record the current `KorePulse` signal and the reason for throttling.

**Step 5.** Produce a design assessment. Write a paragraph explaining whether the combination of direct and relay connections observed in this corridor is architecturally acceptable, and what the implications are for `PeerScoreRubric` scoring of relay-connected peers.

### Deliverable

A written report (minimum 300 words) containing: the NAT traversal statistics; the peer connection mode table; the ingress configuration; and the design assessment from Step 5.

---

## L-06: TransportAttestation evidence record lifecycle

### Objective

Trace the full lifecycle of a `TransportAttestation` evidence record from creation to KoreChain anchor, measuring the time at each stage.

### Background

Every `TransportAttestation` event produces an evidence record that must be anchored within the 90-second SLO (or 120 seconds in the sandbox). The evidence record lifecycle has four stages: creation with LICK signature; write to evidence store with replication; batch or immediate anchor request to KoreChain; anchor confirmation and `anchor_tx_id` population. An architect must be able to instrument this lifecycle and identify bottlenecks.

### Procedure

**Step 1.** Record the start timestamp.

```bash
$start = Get-Date -Format "yyyy-MM-ddTHH:mm:ssZ"
Write-Host "Start: $start"
```

**Step 2.** Trigger a `TransportAttestation` sweep and capture the evidence ID and creation timestamp.

```bash
korecli mesh-transport koremesh attest \
  --corridor $CORRIDOR_REF \
  --env sandbox \
  --reason "L-06-lifecycle-exercise" \
  --sign-with $SANDBOX_LICK_KEY
```

Record `evidence_id`, `created_at`, and `lick_signed_at`.

**Step 3.** Poll the evidence record every 5 seconds until `write_confirmed_at` is populated.

```bash
korecli mesh-transport koremesh evidence \
  --corridor $CORRIDOR_REF \
  --env sandbox \
  --id $EVIDENCE_ID \
  --sign-with $SANDBOX_LICK_KEY \
  | jq '{anchor_pending, write_confirmed_at, anchor_request_at, anchor_tx_id}'
```

**Step 4.** Continue polling until `anchor_request_at` is populated, then until `anchor_tx_id` is populated.

**Step 5.** Calculate stage durations:
- Stage 1 duration: `lick_signed_at - created_at`
- Stage 2 duration: `write_confirmed_at - lick_signed_at`
- Stage 3 duration: `anchor_request_at - write_confirmed_at`
- Stage 4 duration: `anchor_confirm_at - anchor_request_at`
- Total: `anchor_confirm_at - created_at`

**Step 6.** Compare total to the sandbox SLO of 120 seconds and the production SLO of 90 seconds.

### Deliverable

A written report (minimum 400 words) containing: a stage-by-stage timing table; a comparison to SLO parameters; identification of the slowest stage; and an architectural recommendation for how the production corridor should be designed to ensure the total duration is within the 90-second SLO.

---

## L-07: DDoSShield configuration and challenge verification

### Objective

Inspect the `DDoSShield` configuration, verify the challenge mechanism is active, and produce a threat model justifying the configured challenge parameters.

### Background

The `DDoSShield` component issues hash-based challenges to incoming connections to distinguish legitimate corridor participants from flooding sources. The challenge rate, difficulty, and response window are configurable per corridor. An architect must be able to justify these parameters using a DDoS threat model.

### Procedure

**Step 1.** Get the DDoS shield statistics.

```bash
korecli mesh-transport korebridge ddos-stats \
  --corridor $CORRIDOR_REF \
  --env sandbox \
  --window 300s \
  --sign-with $SANDBOX_LICK_KEY
```

Record: `challenge_rate`, `challenge_success_rate`, `challenge_failure_rate`, `challenge_difficulty`, `challenge_response_window_ms`, `blocked_sources_count`.

**Step 2.** Inspect the `IngressThrottle` KorePulse signal.

```bash
korecli mesh-transport korebridge ingress-pulse-state \
  --corridor $CORRIDOR_REF \
  --env sandbox \
  --sign-with $SANDBOX_LICK_KEY
```

Record: `pulse_signal`, `throttle_level`, `throttle_reason`, `throttle_started_at`.

**Step 3.** Retrieve the DDoS configuration.

```bash
korecli mesh-transport korebridge ddos-config \
  --corridor $CORRIDOR_REF \
  --env sandbox \
  --sign-with $SANDBOX_LICK_KEY
```

Record: `max_connections_per_source`, `challenge_enabled`, `proof_of_work_enabled`, `proof_of_work_difficulty`, `rate_limit_per_source`.

**Step 4.** Produce a threat model. Write a structured threat model for the sandbox corridor covering: (a) the threat actor capability (state of the art DDoS tooling, approximately 10 Gbps); (b) the attack surface (public ingress endpoint); (c) the mitigation controls (challenge mechanism, rate limiting, `IngressThrottle`); and (d) the residual risk.

### Deliverable

A written report (minimum 400 words) containing: the DDoS statistics and configuration; and the structured threat model from Step 4 referencing Pillar 6 and ISO/IEC 27033.

---

## L-08: RouteTable update and failover simulation

### Objective

Simulate a zone-level routing failure, observe the `RouteTable` update, and verify that evidence records remain anchored during the failover.

### Background

The `RouteTable` is derived from the `PeerGraph` and updated when peer health or reachability changes. An architect must be able to verify that the `RouteTable` correctly reflects the post-failover topology and that no evidence records are lost during the transition.

### Procedure

**Step 1.** Capture the pre-failover `RouteTable`.

```bash
korecli mesh-transport koremesh routetable \
  --corridor $CORRIDOR_REF \
  --env sandbox \
  --format json \
  --sign-with $SANDBOX_LICK_KEY \
  > l08_routetable_prefailover.json
```

**Step 2.** Simulate a zone-A failure by marking zone-A KoreMesh nodes as unavailable in the sandbox.

```bash
korecli mesh-transport sandbox zone-simulate-failure \
  --corridor $CORRIDOR_REF \
  --env sandbox \
  --zone zone:sandbox:a \
  --duration 120s \
  --sign-with $SANDBOX_LICK_KEY
```

**Step 3.** Poll the `RouteTable` every 10 seconds for 120 seconds, capturing each version.

**Step 4.** After the simulation period, capture the post-failover `RouteTable`.

**Step 5.** Compare the pre- and post-failover `RouteTable` to confirm that: (a) zone-A routes have been removed; (b) zone-B routes are still present; and (c) the `RouteTable` version has incremented.

**Step 6.** Query the evidence records created during the 120-second simulation period and verify that none have `anchor_pending=true` beyond the SLO window.

```bash
korecli mesh-transport evidence list \
  --corridor $CORRIDOR_REF \
  --env sandbox \
  --filter anchor_pending=true \
  --sign-with $SANDBOX_LICK_KEY
```

### Deliverable

A written report (minimum 400 words) containing: the pre- and post-failover `RouteTable` comparison; the `RouteTable` version progression; the evidence record query result; and an architectural assessment of whether the corridor's DR design meets the recovery time objective.

---

## L-09: QUIC stream multiplexing inspection

### Objective

Inspect the `QuicMultiplexer` stream allocation, verify that the evidence pipeline stream is isolated from other duties, and calculate the session resumption cache efficiency.

### Background

The `QuicMultiplexer` maps different corridor duties (gossip, evidence pipeline, attestation, telemetry) to independent QUIC streams. Stream isolation prevents evidence pipeline latency from being affected by gossip bursts or telemetry spikes. An architect must be able to verify stream allocation and calculate the session resumption efficiency for a given peer set.

### Procedure

**Step 1.** Get the QUIC stream status.

```bash
korecli mesh-transport korebridge quic-streams \
  --corridor $CORRIDOR_REF \
  --env sandbox \
  --sign-with $SANDBOX_LICK_KEY
```

Record for each stream class: `stream_class`, `active_streams`, `max_streams`, `utilisation_pct`, `backpressure_events_last_60s`.

**Step 2.** Identify the stream class allocated to the evidence pipeline. Confirm it is separate from the gossip stream class.

**Step 3.** Get the `SessionResumptionCache` statistics.

```bash
korecli mesh-transport korebridge session-cache-stats \
  --corridor $CORRIDOR_REF \
  --env sandbox \
  --sign-with $SANDBOX_LICK_KEY
```

Record: `cache_size`, `cache_hit_count`, `cache_miss_count`, `hit_rate_pct`, `session_ttl_seconds`.

**Step 4.** Calculate the expected hit rate improvement from a 2x cache size increase, assuming a Poisson session arrival model.

**Step 5.** Produce a stream isolation assessment. Write a paragraph explaining why evidence pipeline stream isolation is a sovereign evidence requirement and what the risk would be if the gossip and evidence pipeline streams shared the same QUIC stream class.

### Deliverable

A written report (minimum 350 words) containing: the stream allocation table; the session resumption cache statistics; the hit rate calculation from Step 4; and the stream isolation assessment from Step 5.

---

## L-10: MeshForensicsKit replay and evidence bundle production

### Objective

Replay a 10-minute forensic trace for the sandbox corridor, identify a design-relevant event in the trace, and produce an evidence bundle suitable for Board or regulator review.

### Background

The `MeshForensicsKit` stores all gossip traces and enables replay of past corridor states. An architect must be able to use the forensic replay capability to investigate an event, correlate it with KoreChain anchors, and produce an evidence bundle.

### Procedure

**Step 1.** Identify a 10-minute window in the last hour that contains a `TransportAttestation` sweep event. (Use the gossip statistics from L-02 or run a new sweep.)

**Step 2.** Run a forensic replay for the selected window.

```bash
korecli mesh-transport korechain-validators forensics replay \
  --corridor $CORRIDOR_REF \
  --env sandbox \
  --from "2025-01-15T14:00:00Z" \
  --to   "2025-01-15T14:10:00Z" \
  --output-dir ./l10_forensics \
  --sign-with $SANDBOX_LICK_KEY
```

**Step 3.** Inspect the replay output. Identify the `TransportAttestation` sweep event and the associated evidence record.

**Step 4.** Verify the `anchor_tx_id` for the evidence record using the sandbox KoreChain.

**Step 5.** Produce an evidence bundle.

```bash
korecli mesh-transport evidence bundle \
  --corridor $CORRIDOR_REF \
  --env sandbox \
  --from "2025-01-15T14:00:00Z" \
  --to   "2025-01-15T14:10:00Z" \
  --include-forensics \
  --output-path ./l10_evidence_bundle.zip \
  --sign-with $SANDBOX_LICK_KEY
```

**Step 6.** Write the narrative that would accompany this bundle for a sovereign auditor, explaining the events in the window, the evidence records, and the KoreChain anchors.

### Deliverable

A written report (minimum 500 words) containing: a description of the events identified in the forensic replay; the `anchor_tx_id` verification result; and the sovereign auditor narrative from Step 6.

---

## Advanced Exercise A-01: Multi-zone topology design and validation

### Objective

Design a full multi-zone corridor topology for a production scenario with 150 peers across three availability zones, and validate the design against the capacity model.

### Background

This exercise tests the candidate's ability to apply the capacity planning formulas, ADR-MT-001, and ADR-MT-002 to a realistic production scenario. The candidate must produce a complete architecture design document, not merely a configuration.

### Scenario

The Kore Nation requires a new corridor for the Regional Settlement Network. The corridor must support 150 peers distributed across three availability zones in two geographic regions. The P99 `TransportAttestation` sweep duration must be within 60 seconds. The P99 anchor pipeline latency must be within 75 seconds. The corridor must survive the loss of any single zone without evidence gaps.

### Deliverable

A design document (minimum 800 words) containing: a zone allocation table; a `KoreMesh` node sizing calculation; a `KoreBridge` node sizing calculation; a gossip configuration justification; an evidence pipeline latency budget; a DR scenario table covering single-zone loss; and an identification of any design assumptions that would need to be validated in the sandbox before production deployment.

---

## Advanced Exercise A-02: Trust anchor rotation ceremony planning

### Objective

Plan and document a complete trust anchor rotation ceremony for a production corridor, including all evidence obligations and contingency procedures.

### Background

Trust anchor rotations are high-risk operations that must be conducted with complete evidence integrity. A single error can leave the corridor in a state where some peers cannot establish mTLS connections. This exercise tests the candidate's ability to design a rotation procedure that maintains evidence integrity throughout.

### Scenario

The intermediate CA certificate for `corridor:prod:regional-settlement-network` expires in 90 days. The responsible architect must plan the rotation ceremony.

### Deliverable

A ceremony plan document (minimum 700 words) containing: a pre-ceremony checklist; the full rotation procedure with LICK-signed command sequence; the dual-anchor acceptance window design; the rollback procedure; the evidence bundle composition; and an assessment of the impact on `SessionResumptionCache` during the transition.

---

## Advanced Exercise A-03: Incident response design for a gossip storm

### Objective

Design the incident response procedure for a gossip storm that causes anchor pipeline latency to breach the 90-second SLO.

### Background

A gossip storm can flood the evidence pipeline, causing anchor pipeline latency to exceed the 90-second SLO. This exercise tests the candidate's ability to design a coherent incident response that resolves the storm, restores the evidence pipeline to within SLO, and produces complete evidence records for the investigation.

### Scenario

At 14:30 UTC, `MeshTelemetry` reports that `anchor.confirm_latency_p99` has exceeded 90 seconds for the `corridor:prod:regional-settlement-network`. The gossip statistics show that `messages_forwarded` has increased 50x compared to the 30-minute baseline. The anti-amplification filter is active but has not resolved the issue.

### Deliverable

An incident response design document (minimum 600 words) containing: a diagnosis sequence; the `IngressThrottle` escalation procedure; the DDoSShield challenge configuration adjustment; the evidence pipeline recovery steps; the evidence bundle composition for the `CASE_ELEVATED` investigation; and a post-incident design review that identifies the architectural gap that allowed the storm to breach the SLO.

---

## 13. Assessment Rubric

### 13.1 Standard exercises (L-01 â€” L-10)

Each standard exercise is assessed on four dimensions.

| Dimension | Weight | Criteria |
|---|---:|---|
| Command execution accuracy | 25% | All required commands executed; correct flags used; evidence IDs captured |
| Evidence record integrity | 25% | Evidence records created; `anchor_tx_id` populated; SLO status reported |
| Technical analysis quality | 30% | Analysis is architecturally informed; cites relevant Pillars, ADRs, or regulatory anchors |
| Written deliverable | 20% | Meets minimum word count; formal third-person; no mermaid diagrams or emoji |

A score below 50% on any individual dimension triggers an automatic fail for that exercise, regardless of the overall score.

### 13.2 Advanced exercises (A-01 â€” A-03)

Advanced exercises are assessed on five dimensions.

| Dimension | Weight | Criteria |
|---|---:|---|
| Scenario coverage completeness | 20% | All scenario constraints addressed; nothing material omitted |
| Capacity and SLO justification | 25% | Quantitative justification; production parameters used; formulas shown |
| ADR alignment | 20% | ADR-MT-001, ADR-MT-002, ADR-MT-003 cited where relevant; no contradictions |
| Evidence obligation design | 20% | Evidence records, anchor requirements, LICK-signing, SLO compliance addressed |
| Bond of Honour and regulatory alignment | 15% | RFC 5246/8446, RFC 9000, NIST SP 800-77 Rev 1, ENISA guidelines cited where applicable |

### 13.3 Overall laboratory assessment outcome

| Grade | Overall score | Condition |
|---|---|---|
| Pass with Distinction | â‰¥ 85% | No individual exercise below 70% |
| Pass | 70% â€” 84% | No more than one exercise below 55% |
| Conditional Pass | 60% â€” 69% | Eligible for one resubmission of the lowest-scoring exercise |
| Fail | < 60% | Must repeat the full laboratory assessment |

Advanced exercises contribute 40% of the overall laboratory score; standard exercises contribute 60%.

### 13.4 Evidence submission requirements

All deliverables must be submitted as a single PDF per exercise, containing the written report and embedded evidence artefacts (JSON outputs, command transcripts, and the `evidence_bundle.zip` manifest). The PDF must be LICK-signed by the candidate; submissions without a valid LICK signature are rejected without assessment.

---

*End of KoreChain-DLT Mesh & Transport Architect Lab Runbook (`KN-CM-DLT-MT-X-001`).*

---

## 14. Lab Environment Troubleshooting

### 14.1 Common command failures and remediation

| Error | Probable cause | Remediation |
|---|---|---|
| `ERR_LICK_SIGNATURE_INVALID` | Sandbox LICK key has expired or is malformed | Re-provision LICK key via programme administrator |
| `ERR_CORRIDOR_NOT_FOUND` | `$CORRIDOR_REF` is set to the wrong value | Verify with `korecli mesh-transport list-corridors --env sandbox` |
| `ERR_ANCHOR_TIMEOUT` | Sandbox KoreChain is under maintenance | Wait 5 minutes and retry; escalate to lab administrator after 15 minutes |
| `ERR_NODE_UNREACHABLE` | Sandbox node is temporarily offline | Retry with `--node` flag pointing to an alternate node |
| `ERR_EVIDENCE_NOT_FOUND` | `$EVIDENCE_ID` is incorrect or record not yet persisted | Wait 10 seconds and retry; verify ID from creation response |
| `ERR_ZONE_SIM_CONFLICT` | Another candidate is simulating a zone failure | Wait for the simulation to complete (check with `korecli mesh-transport sandbox status`) |

### 14.2 Validating environment setup before beginning exercises

Before beginning any exercise, validate the environment by running the following health check sequence. All checks must pass before proceeding.

```bash
# 1. Verify corridor connectivity
korecli mesh-transport status \
  --corridor $CORRIDOR_REF \
  --env sandbox \
  --sign-with $SANDBOX_LICK_KEY

# 2. Verify LICK key validity
korecli auth verify-key \
  --key $SANDBOX_LICK_KEY \
  --env sandbox

# 3. Verify sandbox KoreChain anchor endpoint is healthy
korecli chain health \
  --env sandbox

# 4. Verify MeshForensicsKit is available
korecli mesh-transport korechain-validators forensics status \
  --corridor $CORRIDOR_REF \
  --env sandbox \
  --sign-with $SANDBOX_LICK_KEY
```

If any check fails, do not proceed with exercises. Record the failure and contact the lab administrator.

### 14.3 Evidence record hygiene

Candidates must not create evidence records with spurious content (for example, repeatedly triggering `TransportAttestation` sweeps without a legitimate exercise purpose). Each sandbox corridor has a rate limit of 20 manually triggered sweeps per candidate per day. Exceeding this limit results in the `ERR_ATTESTATION_RATE_LIMIT` error, and the corridor is locked for manual sweeps for 4 hours.

Design note evidence records (created using `korecli mesh-transport evidence create --type design_review`) do not count towards this limit but must contain a meaningful description. Records with descriptions shorter than 20 characters are rejected.

---

## 15. Faculty Notes for Exercise Facilitation

### 15.1 Recommended exercise sequencing

Exercises L-01 through L-10 are designed to build on each other. Faculty should encourage candidates to complete them in order. In particular, L-06 (evidence lifecycle) should be completed before A-01 (multi-zone design) because the timing data from L-06 informs the capacity model required for A-01. Similarly, L-04 (mTLS inspection) should be completed before A-02 (trust anchor rotation) to ensure the candidate has practical familiarity with the certificate chain.

### 15.2 Coaching during lab exercises

Faculty may coach candidates on exercise procedure but must not provide the answer to the written deliverable. In particular, faculty must not: calculate timing values or stage durations for candidates; write ADR fragments on behalf of candidates; or select the design-relevant event for L-10. If a candidate is stuck on a technical issue (for example, a command error), faculty may assist with troubleshooting but must require the candidate to document the troubleshooting process in their deliverable.

### 15.3 Evidence record verification by faculty

Faculty must verify, for each exercise submission, that the `anchor_tx_id` values cited in the deliverable are valid on the sandbox KoreChain. This verification must be performed using:

```bash
korecli chain verify-anchor \
  --anchor-tx-id $REPORTED_ANCHOR_TX_ID \
  --record-hash $REPORTED_RECORD_HASH \
  --env sandbox
```

A submission whose cited `anchor_tx_id` fails verification receives a score of 0 on the Evidence Record Integrity dimension, regardless of the quality of the written analysis.

---

*End of KoreChain-DLT Mesh & Transport Architect Lab Runbook â€” Extended (`KN-CM-DLT-MT-X-001`).*

---

## Module 8 â€” Gossip Storm Incident Response (Advanced)

### Lab L-11: Detecting and Isolating a Gossip Storm

**Objective.** Simulate and resolve a gossip storm in the sandbox corridor by identifying amplification sources, applying IngressThrottle adjustments, and producing a post-incident evidence bundle.

**Prerequisites.** Successful completion of L-07 (DDoS posture review) and L-08 (telemetry baseline). Candidate must hold the current LICK key for the sandbox corridor.

**Step 1: Establish baseline gossip statistics before the storm.**

`ash
korenet mesh gossip stats --corridor dev-corridor-01 --format json > gossip_pre_storm.json
korenet mesh peer graph snapshot --corridor dev-corridor-01 --output peer_graph_pre.json
`

Capture peer_count, anout_actual, messages_per_second, and propagation_depth_max from the JSON output. Record the baseline evidence_id for each command.

**Step 2: Trigger the simulated storm.**

`ash
korenet lab inject gossip-storm --corridor dev-corridor-01 \
  --intensity high --duration 120 --source-count 4
`

Wait 30 seconds, then poll gossip statistics every 10 seconds for 90 seconds:

`ash
for i in 1 2 3 4 5 6 7 8 9; do
  sleep 10
  korenet mesh gossip stats --corridor dev-corridor-01 --format json \
    >> gossip_storm_series.json
done
`

**Step 3: Identify amplification sources.**

`ash
korenet mesh peer list --corridor dev-corridor-01 \
  --sort amplification_rate --descending --limit 10 --format json \
  > amplification_sources.json
`

Identify peers with an mplification_rate above 3.0. These are the primary storm contributors. Record their peer_id values.

**Step 4: Apply selective IngressThrottle.**

For each identified amplification source, apply throttle level 3:

`ash
korenet mesh ingress throttle --corridor dev-corridor-01 \
  --peer-id <peer_id_1> --level 3 --reason "gossip_storm_mitigation"
`

Record the 	hrottle_action_id for each applied throttle. Confirm throttle application:

`ash
korenet mesh ingress list --corridor dev-corridor-01 --throttled-only --format json
`

**Step 5: Verify storm attenuation.**

Wait 60 seconds after throttle application, then capture post-mitigation gossip statistics:

`ash
korenet mesh gossip stats --corridor dev-corridor-01 --format json > gossip_post_mitigation.json
`

Verify that messages_per_second has returned to within 20% of the pre-storm baseline. If attenuation is insufficient, increase throttle level to 4 for the top-3 amplification sources and wait a further 60 seconds.

**Step 6: Restore normal throttle levels.**

Once the storm is confirmed resolved, restore throttle levels:

`ash
korenet mesh ingress throttle --corridor dev-corridor-01 \
  --peer-id <peer_id_1> --level 0 --reason "gossip_storm_resolved"
`

Verify restoration for all previously throttled peers.

**Step 7: Produce the post-incident evidence bundle.**

`ash
korenet forensics bundle create \
  --corridor dev-corridor-01 \
  --start-time <storm_injection_timestamp> \
  --end-time <current_timestamp> \
  --include-telemetry \
  --include-peer-events \
  --include-throttle-events \
  --output gossip_storm_bundle.tar.gz
korenet forensics bundle verify --bundle gossip_storm_bundle.tar.gz
`

Confirm the bundle verification passes and record the bundle nchor_tx_id.

**Deliverables.** Submit: gossip_pre_storm.json, gossip_storm_series.json, mplification_sources.json, gossip_post_mitigation.json, all 	hrottle_action_id values with their evidence records, gossip_storm_bundle.tar.gz, and the verified nchor_tx_id.

**Marking criteria.** Evidence records captured at each step: 20 pts. Amplification source identification methodology explained: 20 pts. Throttle application and restoration procedure completed correctly: 25 pts. Post-incident evidence bundle verified and anchor confirmed: 25 pts. Written analysis of storm mechanism and preventive recommendations: 10 pts.

---

## Module 9 â€” Trust Anchor Management and Certificate Rotation

### Lab L-12: Trust Anchor Rotation Ceremony

**Objective.** Execute the dual-anchor trust rotation ceremony in the sandbox environment and produce a signed evidence record for each ceremony step.

**Prerequisites.** Completion of L-03 (mTLS certificate inspection) and L-04 (session resumption). Valid LICK key. Access to the sandbox trust anchor management interface.

**Step 1: Inspect the current trust anchor configuration.**

`ash
korenet trust anchor list --corridor dev-corridor-01 --format json > trust_anchor_current.json
korenet trust anchor inspect --corridor dev-corridor-01 --anchor-alias kore-root-ca \
  --include-chain --format json > root_ca_chain.json
`

Record the alid_not_after timestamp for each certificate in the chain.

**Step 2: Generate the new intermediate CA certificate.**

`ash
korenet trust ceremony begin --corridor dev-corridor-01 \
  --ceremony-type intermediate-rotation --operator-id <your_id> \
  --sign-with-lick --output ceremony_begin.json
korenet trust ceremony generate-intermediate \
  --ceremony-id <ceremony_id_from_above> \
  --key-algorithm ec-p384 \
  --validity-days 730 \
  --output new_intermediate.json
`

Verify the new intermediate CA certificate details against the naming convention in Section 14 of the handbook.

**Step 3: Dual-anchor acceptance period.**

`ash
korenet trust ceremony activate-dual-anchor \
  --ceremony-id <ceremony_id> \
  --confirm \
  --sign-with-lick \
  --output dual_anchor_activated.json
`

During the dual-anchor period, both the old and new intermediate CAs are accepted. Verify this by inspecting the active trust anchors:

`ash
korenet trust anchor list --corridor dev-corridor-01 --active-only --format json
`

Confirm that two intermediate CA entries are listed.

**Step 4: Revoke the old intermediate CA and complete the ceremony.**

`ash
korenet trust ceremony complete \
  --ceremony-id <ceremony_id> \
  --revoke-old \
  --publish-crl \
  --sign-with-lick \
  --output ceremony_complete.json
`

Verify the updated CRL:

`ash
korenet trust crl inspect --corridor dev-corridor-01 --format json > crl_post_rotation.json
`

Confirm the old intermediate CA serial_number appears in the CRL.

**Deliverables.** Submit: 	rust_anchor_current.json, 
ew_intermediate.json, dual_anchor_activated.json, ceremony_complete.json, crl_post_rotation.json, and a written explanation of the security rationale for the dual-anchor acceptance period.

---

*End of 03-lab-runbook.md extensions.*
