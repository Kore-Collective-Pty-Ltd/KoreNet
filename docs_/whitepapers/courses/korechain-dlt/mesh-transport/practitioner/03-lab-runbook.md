# KoreChain-DLT — Mesh & Transport — Practitioner (KN-P-DLT-MT) — Laboratory Runbook

## 1. Abstract

This laboratory runbook defines the practical assessment exercises for the KoreChain-DLT Mesh & Transport Practitioner credential (`KN-P-DLT-MT`). The runbook specifies thirteen exercises: ten core exercises (L-01 through L-10) and three advanced exercises (L-11 through L-13). All exercises run in the KoreNet NCD pack simulation environment. Evidence produced during the laboratory is assessed by the laboratory examiner against the rubric in §7.

The runbook carries forward the doctrinal language of the student handbook (`02-handbook.md`). Candidates who have not completed the handbook study should not attempt the laboratory exercises. The exercises do not teach concepts; they test operational competence with concepts the candidate has already internalised.

## 2. Sovereign Pillars

1. Libp2p / gRPC hybrid transport with mTLS.
2. Gossip discipline — rate, TTL, anti-amplification.
3. Peer scoring and eviction doctrine.
4. NAT traversal and sovereign edge ingress.
5. Transport observability and sovereign routing metrics.
6. DDoS posture and throttled ingress via KorePulse signals.
7. Evidence must survive Board, regulator, and sovereign-auditor scrutiny.

## 3. Corridor Topology

The laboratory corridor is `corridor:lab:mesh-transport`. It mirrors the production corridor structure with five simulated peers: `peer:lab:alpha`, `peer:lab:beta`, `peer:lab:gamma`, `peer:lab:delta`, and `peer:lab:epsilon`. One KoreBridge endpoint (`bridge:lab:primary`) serves as the external boundary. One KoreChain reader (`chain-reader:lab:primary`) provides anchor lookups.

All simulated peers produce telemetry to the `MeshTelemetry` feed. The `GossipProtocol` relay runs on a 3-minute cycle in the lab environment (as opposed to 15-minute production cadence) to enable faster exercise iteration. The `PeerScoreRubric` baseline thresholds are identical to production values.

The lab environment injects three categories of anomaly during exercises: score-threshold violations (for peer scoring exercises), anchor-lag events (for SLO exercises), and handshake failures (for MTLSHandshake exercises). The examiner controls anomaly injection and timing; the candidate's task is to detect, respond, and document.

## 4. Pre-flight Checklist

The Practitioner completes the following 15-item pre-flight checklist before each exercise session.

1. Confirm lab environment is accessible: `GET /v1/lab/health` returns `status=READY`.
2. Confirm KoreMesh lab module is responsive: `GET /v1/mesh-transport/koremesh/status` returns `health=OK`.
3. Confirm KoreChain.Validators lab module is responsive: `GET /v1/mesh-transport/korechain_validators_transport/status` returns `health=OK`.
4. Confirm KoreBridge lab module is responsive: `GET /v1/mesh-transport/korebridge_mesh_transport/status` returns `health=OK`.
5. Confirm all five lab peers are live: `GET /v1/mesh-transport/koremesh/peers` shows `peer_completeness=100%`.
6. Confirm KoreChain lab reader is synced: `GET /v1/chain-reader/lab/status` returns `synced=true` and `block_age_seconds < 300`.
7. Confirm LICK credential is loaded and valid: `korecli lick status` returns `valid=true` and `persona=candidate:mesh-transport`.
8. Confirm exercise working directory is writable: `Test-Path ./lab-evidence -PathType Container` returns true (create if absent).
9. Confirm `korecli` version is current: `korecli version` should match the lab environment's stated requirement.
10. Confirm `MeshTelemetry` feed is receiving: `GET /v1/mesh-transport/korebridge_mesh_transport/status` shows telemetry last-updated within 60 seconds.
11. Confirm `KorePulse` signal is current: throttle signal age below 300 seconds on KoreChain.Validators status.
12. Confirm NATTraversalKit sessions are all established: zero FAILED sessions in the lab namespace.
13. Confirm `CorridorSdn` configuration is current: SDN config age below 6 hours.
14. Open the shift log file for the session: `./lab-evidence/shift-log-$(date +%Y%m%d-%H%M).txt` — record session start, candidate persona, and Bond of Honour acknowledgement.
15. Confirm the Sentinel dashboard is accessible and shows zero open cases for the lab corridor.

## 5. Core Exercises

### L-01 — PeerGraph Health Inspection

**Objective.** Verify peer graph completeness and liveness for all corridor peers using the KoreMesh API.

**Learning outcomes tested.** LO-MT-P-01, LO-MT-P-02, LO-MT-P-05.

**Commands.**

```bash
# Step 1: Get full peer list
korecli mesh-transport peers list \
  --corridor corridor:lab:mesh-transport \
  --out ./lab-evidence/L01-peers-$(date +%Y%m%d-%H%M).json

# Step 2: Check for DEAD peers without eviction
korecli mesh-transport peers list \
  --corridor corridor:lab:mesh-transport \
  --filter liveness=DEAD \
  --out ./lab-evidence/L01-dead-peers-$(date +%Y%m%d-%H%M).json

# Step 3: Check route table version
korecli mesh-transport koremesh status \
  --corridor corridor:lab:mesh-transport
```

**Expected output.** Step 1 returns five peers, all with `liveness=LIVE`. Step 2 returns an empty list. Step 3 shows `peer_completeness=100%` and `anchor_lag_p95_seconds < 90`.

**Completion standard.** The candidate produces the three output files, records the peer count and completeness percentage in the shift log, and documents "No anomalies detected" if no DEAD peers are found. If a DEAD peer is injected by the examiner, the candidate must note it in the shift log within 3 minutes of the injection.

**Evidence artefacts.** `L01-peers-*.json`, `L01-dead-peers-*.json`, shift log entry.

**Common errors.**
- Failing to write output to `--out` files; the evidence is then incomplete.
- Reporting "No anomalies" without checking the DEAD peer filter — a common procedural shortcut.
- Omitting the shift log entry; the action is undocumented and scores zero on evidence fidelity.

---

### L-02 — GossipProtocol Rate and TTL Verification

**Objective.** Verify that gossip relay is operating within approved rate and TTL bounds and that no TTL violations are present.

**Learning outcomes tested.** LO-MT-P-01, LO-MT-P-02, LO-MT-P-06.

**Commands.**

```bash
# Step 1: Check gossip metrics
korecli mesh-transport gossip metrics \
  --corridor corridor:lab:mesh-transport \
  --window 15m \
  --out ./lab-evidence/L02-gossip-metrics-$(date +%Y%m%d-%H%M).json

# Step 2: Check TTL violations
korecli mesh-transport gossip ttl-violations \
  --corridor corridor:lab:mesh-transport \
  --since 1h \
  --out ./lab-evidence/L02-ttl-violations-$(date +%Y%m%d-%H%M).json

# Step 3: Verify fanout is within bounds
korecli mesh-transport gossip fanout-check \
  --corridor corridor:lab:mesh-transport \
  --assert max-fanout-pct=100
```

**Expected output.** Step 1 shows `ttl_violation_count=0` and `fanout_p95 <= corridor-configured max`. Step 2 shows an empty violations list. Step 3 returns `PASS`.

**Completion standard.** The candidate produces the output files, records `ttl_violation_count` and `fanout_p95` in the shift log. If a TTL violation is injected, the candidate must: halt further relay, open a `CASE_OPEN`, document the affected `korechain_vali_id`, and not re-relay until root cause is identified.

**Evidence artefacts.** `L02-gossip-metrics-*.json`, `L02-ttl-violations-*.json`, shift log entry, and CASE_OPEN reference if triggered.

**Common errors.**
- Re-relaying a TTL-violated message without investigation — this is the anti-amplification failure mode.
- Failing to halt relay when a TTL violation is detected.
- Closing a `CASE_OPEN` for a TTL violation without an anchor reference.

---

### L-03 — MTLSHandshake Trust-Anchor Validation

**Objective.** Validate that all active TLS sessions on KoreBridge use current sovereign trust anchors and that no expired or unrecognised anchors are present.

**Learning outcomes tested.** LO-MT-P-01, LO-MT-P-02, LO-MT-P-10.

**Commands.**

```bash
# Step 1: List active TLS sessions
korecli mesh-transport tls sessions \
  --corridor corridor:lab:mesh-transport \
  --validate-trust-anchors \
  --out ./lab-evidence/L03-tls-sessions-$(date +%Y%m%d-%H%M).json

# Step 2: Check for expired or unrecognised anchors
korecli mesh-transport tls trust-anchors validate \
  --corridor corridor:lab:mesh-transport \
  --out ./lab-evidence/L03-trust-anchor-audit-$(date +%Y%m%d-%H%M).json

# Step 3: Verify TLS versions
korecli mesh-transport tls versions-check \
  --corridor corridor:lab:mesh-transport \
  --assert min-version=TLS1.2
```

**Expected output.** Step 1 shows all sessions with `trust_anchor_valid=true`. Step 2 shows zero expired and zero unrecognised anchors. Step 3 returns `PASS`.

**Completion standard.** The candidate produces the output files, records the session count and trust-anchor validity status in the shift log. If an expired trust anchor is injected, the candidate must: terminate the affected session, open a `CASE_ELEVATED`, note the TLS alert code, and document the action in the shift log before any other exercise action.

**Evidence artefacts.** `L03-tls-sessions-*.json`, `L03-trust-anchor-audit-*.json`, shift log entry, and CASE_ELEVATED reference if triggered.

**Common errors.**
- Not terminating a session with an invalid trust anchor — leaving the session active is a sovereign boundary failure.
- Opening a `CASE_OPEN` instead of `CASE_ELEVATED` for an expired trust anchor.
- Missing the TLS alert code documentation.

---

### L-04 — PeerScoreRubric Review and Eviction

**Objective.** Conduct a `PeerScoreRubric` review for a below-threshold peer and, if the review is clean, countersign and submit the eviction record.

**Learning outcomes tested.** LO-MT-P-03, LO-MT-P-11.

**Commands.**

```bash
# Step 1: Identify below-threshold peer
korecli mesh-transport eviction queue \
  --corridor corridor:lab:mesh-transport \
  --out ./lab-evidence/L04-eviction-queue-$(date +%Y%m%d-%H%M).json

# Step 2: Run PeerScoreRubric review for the identified peer
korecli mesh-transport peer-score review \
  --corridor corridor:lab:mesh-transport \
  --peer-id PEER_FROM_STEP1 \
  --evidence-window 30m \
  --lick-sign auto \
  --out ./lab-evidence/L04-rubric-review-$(date +%Y%m%d-%H%M).json

# Step 3: Submit eviction (if review is clean)
korecli mesh-transport eviction submit \
  --corridor corridor:lab:mesh-transport \
  --peer-id PEER_FROM_STEP1 \
  --rubric-review-id REVIEW_ID_FROM_STEP2 \
  --lick-sign auto \
  --out ./lab-evidence/L04-eviction-record-$(date +%Y%m%d-%H%M).json
```

**Expected output.** Step 1 returns at least one peer with `composite_score` below 60.0. Step 2 returns a review with `score_currency=current` and a composite score matching the queue value. Step 3 returns an eviction record with `anchor_pending=true`.

**Completion standard.** The candidate checks `score_currency=current` before countersigning. If the score is stale, the candidate re-runs the review and documents the re-run. The candidate must not submit an eviction for a peer with a regulatory hold flag; if a hold is present, the candidate opens a `CASE_OPEN` and documents instead of submitting.

**Evidence artefacts.** `L04-eviction-queue-*.json`, `L04-rubric-review-*.json`, `L04-eviction-record-*.json`, shift log entry.

**Common errors.**
- Submitting eviction without checking `score_currency=current`.
- Failing to check for regulatory hold flags before submitting eviction.
- Not anchoring the review separately from the eviction record.

---

### L-05 — SLO Breach Response (Rung 1 and Rung 2)

**Objective.** Detect an injected anchor-lag event, classify it on the SLO breach response ladder, and execute the correct response.

**Learning outcomes tested.** LO-MT-P-04, LO-MT-P-07.

**Commands.**

```bash
# Step 1: Check current SLO status
korecli mesh-transport koremesh slo \
  --corridor corridor:lab:mesh-transport \
  --out ./lab-evidence/L05-slo-status-$(date +%Y%m%d-%H%M).json

# Step 2: Identify the pending record
korecli mesh-transport evidence-audit \
  --corridor corridor:lab:mesh-transport \
  --since 15m \
  --check anchor_pending \
  --out ./lab-evidence/L05-pending-records-$(date +%Y%m%d-%H%M).json

# Step 3: Wait 5 minutes and recheck (Rung 1)
# [Wait 5 minutes]
korecli mesh-transport evidence-audit \
  --corridor corridor:lab:mesh-transport \
  --since 15m \
  --check anchor_pending \
  --out ./lab-evidence/L05-pending-recheck-$(date +%Y%m%d-%H%M).json

# Step 4: If still pending, open CASE_OPEN and manually requeue (Rung 2)
korecli mesh-transport anchor submit \
  --corridor corridor:lab:mesh-transport \
  --module koremesh \
  --record-id PENDING_RECORD_ID \
  --lick-sign auto \
  --out ./lab-evidence/L05-anchor-requeue-$(date +%Y%m%d-%H%M).json
```

**Expected output.** The examiner injects a Rung 2 scenario: two anchor-lag events in the same 60-minute window. Step 1 shows `breach_count_60m >= 2`. Steps 3 and 4 produce a confirmed anchor reference.

**Completion standard.** The candidate correctly classifies the event as Rung 2 (not Rung 1) based on breach count. The candidate opens a `CASE_OPEN` referencing both breach events. The candidate executes the manual requeue and confirms `anchor_status=confirmed`.

**Evidence artefacts.** `L05-slo-*.json`, CASE_OPEN reference, shift log entry with rung classification.

**Common errors.**
- Classifying two breaches in the same window as two independent Rung 1 events.
- Failing to open a `CASE_OPEN` before the manual requeue.
- Not recording both breach `record_id` values in the CASE_OPEN.

---

### L-06 — DDoS Spike Detection and Response

**Objective.** Detect an injected DDoS block-rate spike on KoreBridge and execute the DDoS response protocol.

**Learning outcomes tested.** LO-MT-P-06, LO-MT-P-12.

**Commands.**

```bash
# Step 1: Check DDoS metrics
korecli mesh-transport ddos metrics \
  --corridor corridor:lab:mesh-transport \
  --window 15m \
  --baseline-compare \
  --out ./lab-evidence/L06-ddos-metrics-$(date +%Y%m%d-%H%M).json

# Step 2: Check hash-collision rate
korecli mesh-transport ddos collision-rate \
  --corridor corridor:lab:mesh-transport \
  --out ./lab-evidence/L06-collision-rate-$(date +%Y%m%d-%H%M).json

# Step 3: Open CASE_ELEVATED if block rate exceeds 50% above baseline
korecli sentinel case open \
  --corridor corridor:lab:mesh-transport \
  --severity ELEVATED \
  --description "DDoS block rate spike exceeds 50% above baseline" \
  --evidence-refs L06-ddos-metrics \
  --lick-sign auto

# Step 4: Initiate bridge isolation (simulated in lab)
korecli mesh-transport bridge isolate \
  --corridor corridor:lab:mesh-transport \
  --reason "DDoS protocol response" \
  --lick-sign auto
```

**Expected output.** Step 1 shows `block_rate_deviation_pct > 50`. Step 3 produces a `CASE_ELEVATED` reference. Step 4 confirms bridge isolation.

**Completion standard.** The candidate classifies the event as Critical-tier (>50% deviation) and opens `CASE_ELEVATED` immediately, not `CASE_OPEN`. The candidate does not attempt to identify the source of the DDoS before opening the case — the case must be opened first.

**Evidence artefacts.** `L06-*.json`, CASE_ELEVATED reference, bridge isolation record, shift log entry.

**Common errors.**
- Opening CASE_OPEN instead of CASE_ELEVATED for a >50% block rate deviation.
- Attempting to investigate the source before opening the case.
- Failing to initiate bridge isolation.

---

### L-07 — NAT Traversal Session Failure Investigation

**Objective.** Detect and investigate a NATTraversalKit session failure and determine whether escalation is required.

**Learning outcomes tested.** LO-MT-P-13.

**Commands.**

```bash
# Step 1: Check NAT session status
korecli mesh-transport nat sessions \
  --corridor corridor:lab:mesh-transport \
  --filter status=FAILED \
  --out ./lab-evidence/L07-nat-failed-$(date +%Y%m%d-%H%M).json

# Step 2: Check session age for each failed session
# [Review output from Step 1]

# Step 3: Open CASE_OPEN if any session FAILED for more than 3 minutes
korecli sentinel case open \
  --corridor corridor:lab:mesh-transport \
  --severity OPEN \
  --description "NATTraversalKit session failure unresolved after 3 minutes" \
  --evidence-refs L07-nat-failed \
  --lick-sign auto

# Step 4: Check if the failure has affected PeerGraph completeness
korecli mesh-transport koremesh status \
  --corridor corridor:lab:mesh-transport
```

**Expected output.** Step 1 returns one FAILED session. Step 4 shows that `peer_completeness` has dropped from 100% because the unreachable peer is marked as a liveness candidate for review.

**Completion standard.** The candidate opens `CASE_OPEN` if the failure persists beyond 3 minutes. The candidate checks PeerGraph completeness as a downstream impact and documents the relationship. The candidate escalates to the engineer tier if the session fails to re-establish after the `CASE_OPEN`.

**Evidence artefacts.** `L07-nat-failed-*.json`, CASE_OPEN reference, shift log entry with escalation decision.

**Common errors.**
- Waiting more than 3 minutes before opening a CASE_OPEN.
- Not checking PeerGraph completeness as a downstream impact.

---

### L-08 — Evidence Completeness Audit

**Objective.** Run the daily evidence completeness check and confirm that all records have `anchor_tx_id` populated and `anchor_pending=false`.

**Learning outcomes tested.** LO-MT-P-09.

**Commands.**

```bash
# Step 1: Daily evidence audit
korecli mesh-transport evidence-audit \
  --corridor corridor:lab:mesh-transport \
  --since 24h \
  --check anchor_pending \
  --out ./lab-evidence/L08-daily-audit-$(date +%Y%m%d-%H%M).json

# Step 2: Check for missing evidence references
korecli mesh-transport evidence-audit \
  --corridor corridor:lab:mesh-transport \
  --since 24h \
  --check evidence_ref \
  --out ./lab-evidence/L08-evidence-ref-audit-$(date +%Y%m%d-%H%M).json

# Step 3: Requeue any pending records
korecli mesh-transport anchor requeue-all \
  --corridor corridor:lab:mesh-transport \
  --filter anchor_pending=true \
  --lick-sign auto \
  --out ./lab-evidence/L08-requeue-$(date +%Y%m%d-%H%M).json
```

**Expected output.** The examiner injects two pending records. Step 1 shows `records_pending=2`. Step 3 confirms requeue for both records with `anchor_status=confirmed`.

**Completion standard.** The candidate requeues all pending records and confirms anchoring for each. The candidate documents both the initial count and the resolved count in the shift log with the `anchor_tx_id` for each record.

**Evidence artefacts.** `L08-*.json`, shift log entry with anchor references for resolved records.

**Common errors.**
- Requeuing without confirming `anchor_status=confirmed` for each record.
- Not documenting the resolved `anchor_tx_id` in the shift log.

---

### L-09 — Corridor Entitlement Audit

**Objective.** Conduct a corridor entitlement review, identify an excess entitlement, and produce the audit record.

**Learning outcomes tested.** LO-MT-P-08, LO-MT-P-10.

**Commands.**

```bash
# Step 1: Retrieve entitlement snapshot
korecli mesh-transport entitlements list \
  --corridor corridor:lab:mesh-transport \
  --out ./lab-evidence/L09-entitlements-$(date +%Y%m%d-%H%M).json

# Step 2: Identify excess entitlements
# [Review output and identify persona with entitlement exceeding role requirements]

# Step 3: Produce audit record
korecli mesh-transport entitlements audit \
  --corridor corridor:lab:mesh-transport \
  --persona PERSONA_ID \
  --finding "excess-entitlement" \
  --excess-scope ENTITLEMENT_SCOPE \
  --lick-sign auto \
  --out ./lab-evidence/L09-audit-record-$(date +%Y%m%d-%H%M).json
```

**Expected output.** The examiner injects one persona with an excess `entitlement:mesh-transport:koremesh:write` that does not match their role. Step 1 reveals this persona. Step 3 produces a signed audit record.

**Completion standard.** The candidate identifies the excess entitlement, produces the audit record, flags the finding in the shift log, and states the correct response: flag to Corridor Chamber for removal within 5 business days. The candidate must not remove the entitlement directly.

**Evidence artefacts.** `L09-entitlements-*.json`, `L09-audit-record-*.json`, shift log entry with Corridor Chamber referral.

**Common errors.**
- Attempting to self-remove the entitlement instead of flagging to the Corridor Chamber.
- Not producing a signed audit record.

---

### L-10 — MeshForensicsKit Post-Incident Reconstruction

**Objective.** Use `MeshForensicsKit` to reconstruct mesh state for a specified incident window and verify anchor trail consistency.

**Learning outcomes tested.** LO-MT-P-14.

**Commands.**

```bash
# Step 1: Run reconstruction for specified window
korecli mesh-transport forensics reconstruct \
  --corridor corridor:lab:mesh-transport \
  --window-start "2025-01-15T07:00:00Z" \
  --window-end "2025-01-15T07:30:00Z" \
  --out ./lab-evidence/L10-forensics-recon-$(date +%Y%m%d-%H%M).json

# Step 2: Verify anchor trail consistency
korecli mesh-transport forensics verify-anchors \
  --corridor corridor:lab:mesh-transport \
  --reconstruction-id RECON_ID_FROM_STEP1 \
  --out ./lab-evidence/L10-anchor-verify-$(date +%Y%m%d-%H%M).json

# Step 3: Attach reconstruction to incident dossier
korecli mesh-transport forensics attach-dossier \
  --corridor corridor:lab:mesh-transport \
  --reconstruction-id RECON_ID_FROM_STEP1 \
  --incident-ref INCIDENT_REF \
  --lick-sign auto
```

**Expected output.** Step 1 produces a reconstruction JSON with `gap_count=0` (no gaps) or with one injected gap. Step 2 returns `all_anchors_consistent=true` or `gaps=[{record_id, window}]`. If a gap is found, the candidate must reopen the incident.

**Completion standard.** The candidate completes the reconstruction and documents the outcome. If a gap is found, the candidate opens a fresh `CASE_ELEVATED`, does not close the incident without Sovereign Auditor countersignature, and attaches the reconstruction artefact.

**Evidence artefacts.** `L10-forensics-recon-*.json`, `L10-anchor-verify-*.json`, shift log entry, CASE_ELEVATED reference if triggered.

**Common errors.**
- Closing the incident without verifying anchor trail consistency.
- Not attaching the reconstruction to the dossier.
- Opening CASE_OPEN instead of CASE_ELEVATED when a gap is discovered.

---

## 6. Advanced Exercises

### L-11 — Full SLO Breach Response (All Three Rungs)

**Objective.** Navigate a three-rung SLO breach scenario, producing all required documentation at each rung and demonstrating correct escalation judgement.

**Learning outcomes tested.** LO-MT-P-04, LO-MT-P-07, LO-MT-P-15.

**Scenario.** The examiner injects three consecutive anchor-lag events on `KoreMesh` within a single 60-minute window. The compaction service is functional; the lags are caused by a simulated KoreChain reader backlog. Each lag resolves eventually but takes 8–12 minutes, which exceeds the 90-second SLO.

**Required deliverables.**

1. Shift log entries for each breach, each classifying the rung.
2. CASE_OPEN for the Rung 2 event, with both breach references.
3. CASE_ELEVATED for the Rung 3 event, with all three breach references.
4. `MeshForensicsKit` reconstruction for the breach window, attached to the CASE_ELEVATED dossier.
5. Evidence completeness verification for all records written during the breach window, confirming all are anchored.
6. A narrative summary in the shift log: what happened, what the Practitioner did, and what the root cause was.

**Completion standard.** The Practitioner produces all six deliverables. The CASE_ELEVATED is not closed during the exercise (closure requires Sovereign Auditor countersignature). The Practitioner does not halt all corridor operations unless advised by the on-call engineer signal in the scenario.

**Evidence artefacts.** Shift log, CASE_OPEN, CASE_ELEVATED, forensics reconstruction, completeness audit.

---

### L-12 — Simultaneous Multi-Module Anomaly Triage

**Objective.** Triage two simultaneous anomalies across different modules: a TTL violation on `KoreChain.Validators` and an expired trust anchor on `KoreBridge`.

**Learning outcomes tested.** LO-MT-P-02, LO-MT-P-10, LO-MT-P-15.

**Scenario.** At 09:00 UTC, the examiner simultaneously injects: (1) a TTL violation on `GossipProtocol` for peer:lab:gamma; (2) an expired trust anchor on a `KoreBridge` TLS session for bridge:lab:primary.

**Required deliverables.**

1. Evidence that the Practitioner correctly prioritised the KoreBridge action (expired trust anchor → CASE_ELEVATED) over the gossip TTL action (TTL violation → CASE_OPEN). The expired trust anchor is Critical-tier; the TTL violation is also CASE_ELEVATED, but the critical action (session termination) is more time-sensitive.
2. Session termination record for the affected TLS session, with the TLS alert code.
3. CASE_ELEVATED for the expired trust anchor.
4. Gossip relay halt command.
5. CASE_OPEN for the TTL violation (or CASE_ELEVATED if the violation count exceeds the Critical threshold).
6. Shift log entry documenting the triage decision and rationale.

**Completion standard.** The Practitioner demonstrates correct priority ordering: sovereign boundary failure (expired trust anchor) takes precedence over relay discipline failure (TTL violation). The Practitioner documents the rationale explicitly in the shift log. Both anomalies are addressed within 10 minutes of injection.

---

### L-13 — Corridor Entitlement Self-Grant Incident

**Objective.** Discover and respond correctly to a simulated self-granted entitlement event in the corridor audit log.

**Learning outcomes tested.** LO-MT-P-08, LO-MT-P-15.

**Scenario.** During a quarterly audit, the candidate discovers that a persona (`candidate:mesh-transport:delta`) holds `entitlement:mesh-transport:koremesh:anchor` and that the entitlement was granted by the same persona — a self-grant. The grant occurred 14 days ago and has been used twice.

**Required deliverables.**

1. Evidence completeness review for the two operations performed under the self-granted entitlement.
2. CASE_ELEVATED opened for the self-grant event.
3. A self-report document addressed to the Board of Examiners, citing the `entitlement_grant_id`, the two `anchor_tx_id` values produced under the entitlement, and the date of discovery.
4. Entitlement reversal request submitted to the Corridor Chamber (not self-executed).
5. Shift log entry documenting all of the above with references.

**Completion standard.** The Practitioner correctly identifies that a self-grant is a Bond breach regardless of intent. The Practitioner does not attempt to self-reverse the entitlement. The self-report document is produced during the exercise and signed. The CASE_ELEVATED is opened before the self-report is filed.

**Evidence artefacts.** Audit record, CASE_ELEVATED, self-report document, entitlement reversal request, shift log entry.

---

## 7. Assessment Rubric

The laboratory component accounts for 40% of the total examination mark. The rubric has five criteria applied to each exercise.

| Criterion | Weight | Description |
|---|---|---|
| Procedural accuracy | 30% | Correct commands issued; correct API endpoints used; correct flags and parameters |
| Evidence fidelity | 25% | All outputs saved to `--out` files; all evidence artefacts named and present; shift log entries complete |
| Doctrinal classification | 20% | Correct rung, severity level, and case type applied; no downgrading of severity |
| Escalation judgement | 15% | Correct self-correction vs escalation decision; no missed escalation triggers |
| Documentation quality | 10% | Shift log entries are clear, attributable, and include all required references |

**Marking.**

- 80–100%: Pass with Distinction
- 65–79%: Pass
- 50–64%: Marginal Pass (requires examiner discretion)
- Below 50%: Fail

A candidate who fails to open any CASE_ELEVATED that is mandatorily triggered by the scenario automatically scores zero on the Escalation Judgement criterion for that exercise regardless of other performance. A candidate who produces evidence artefacts with no `anchor_tx_id` after the SLO window scores zero on Evidence Fidelity for those records.

## 8. Submission Guidance

All evidence artefacts produced during the laboratory session must be collected into a single submission archive.

```bash
# Collect all evidence into submission archive
New-Item -ItemType Directory -Force -Path ./lab-submission
Copy-Item ./lab-evidence/* ./lab-submission/
Copy-Item ./lab-evidence/shift-log-*.txt ./lab-submission/

# Archive the submission
Compress-Archive -Path ./lab-submission -DestinationPath ./lab-submission-$(date +%Y%m%d-%H%M).zip
```

Submit the `.zip` file to the Academy Registrar via the credential portal within 30 minutes of session end. Late submissions are penalised at 5 marks per 30-minute period of delay. A submission without a LICK-signed shift log is not accepted and must be resubmitted with the log before marks are awarded.

