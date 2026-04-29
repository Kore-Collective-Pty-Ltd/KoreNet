import os

BASE = r"C:\Code\KoreNet\KoreNet\docs\whitepapers\courses\korechain-dlt\mesh-transport\engineer"

# ─────────────────────────────────────────────────────────────────────────────
# 03-lab-runbook.md
# ─────────────────────────────────────────────────────────────────────────────
lab03 = r"""# KoreChain-DLT — Mesh & Transport — Engineer (KN-E-DLT-MT) — Lab Runbook

## 1. Overview

This lab runbook defines the authoritative practical exercises for the KoreChain-DLT Mesh & Transport
Engineer credential (`KN-E-DLT-MT`, reference `KN-CM-DLT-MT-E-001`). All exercises are performed against
the sandbox corridor `corridor:sandbox:mesh-transport-e` unless explicitly stated otherwise.

Candidates must complete all ten core exercises (L-01 through L-10) and at least two of the three advanced
exercises (AX-01 through AX-03) to satisfy the practical component of the credential. All exercise outputs
are treated as sovereign evidence artefacts: LICK-signed, anchored, and retained for 7 years. The Bond of
Honour absolute applies throughout.

The sandbox corridor is isolated from the production corridor. No action in the sandbox affects production
data. However, all sovereignty obligations — LICK signing, anchor submission, Sentinel case management —
apply identically. The sandbox is calibrated to be identical to production for examination purposes.

Rubric and mark allocation are specified in Section 12.


## 2. Pre-Flight Checklist

Complete every item before beginning any exercise. Submit the completed checklist as the first artefact
of the lab session, signed with your LICK key and anchored.

1. [ ] `ENGINEER_PERSONA` environment variable set to your assigned persona handle.
2. [ ] `LICK_KEY_HANDLE` environment variable set and LICK key resolves successfully.
3. [ ] `CORRIDOR_REF=corridor:sandbox:mesh-transport-e` environment variable set.
4. [ ] Sandbox cluster reachable: `kubectl cluster-info --context=sandbox-korenet`.
5. [ ] KoreChain validator quorum confirmed: `korecli korechain status --corridor $CORRIDOR_REF`.
6. [ ] KorePulse signal is GREEN: `korecli korepulse signal --corridor $CORRIDOR_REF`.
7. [ ] No open Sentinel cases assigned to your persona before session start.
8. [ ] Attestation service is running: `korecli mesh-transport attest status --corridor $CORRIDOR_REF`.
9. [ ] MeshForensicsKit is reachable: `korecli forensics health --corridor $CORRIDOR_REF`.
10. [ ] OTEL collector is reachable: `curl -s http://otel-collector.korenet-obs.svc.cluster.local:4317/healthz`.
11. [ ] Prometheus is reachable: `curl -s http://prometheus.korenet-obs.svc.cluster.local:9090/-/ready`.
12. [ ] ACR credentials are valid: `az acr login --name korecr --subscription $SUBSCRIPTION_ID`.
13. [ ] Local `./lab-output/` directory exists and is writable.
14. [ ] Session correlation ID generated and recorded:
        `export SESSION_CORR=$(korecli corr new --corridor $CORRIDOR_REF)`.
15. [ ] Pre-flight artefact submitted:
        `korecli mesh-transport lab preflight-record --session-corr $SESSION_CORR --persona $ENGINEER_PERSONA`.

Mark: 5 marks (1 per 3 items confirmed, fractional marks awarded).


## 3. Core Exercises

### L-01: Deploy a KoreMesh PeerGraph Transport Node

**Objective.** Deploy the `koremesh-peergraph` service to the sandbox namespace and confirm it is healthy,
registers at least two peers, and its first anchor record is confirmed within the write SLO.

**Duration.** 25 minutes.  **Marks.** 20 marks (see rubric S12.1).

Step 1: Confirm namespace and service account.

```bash
kubectl get namespace korenet-sandbox
kubectl get serviceaccount koremesh-sa --namespace korenet-sandbox
```

Step 2: Apply the deployment manifest.

```bash
kubectl apply -f manifests/korenet/koremesh-peergraph-deployment.yaml \
  --namespace korenet-sandbox
kubectl rollout status deployment/koremesh-peergraph \
  --namespace korenet-sandbox --timeout=300s
```

Step 3: Verify the pod is running and the container image matches the approved digest.

```bash
kubectl get pods -l app=koremesh-peergraph --namespace korenet-sandbox
kubectl get deployment koremesh-peergraph --namespace korenet-sandbox \
  -o jsonpath='{.spec.template.spec.containers[0].image}'
```

Step 4: Confirm the service registers in the PeerGraph.

```bash
korecli mesh-transport status \
  --module koremesh --component peergraph \
  --corridor $CORRIDOR_REF --persona $ENGINEER_PERSONA
```

Step 5: Confirm the first anchor record is created within 90 s.

```bash
korecli mesh-transport anchor verify \
  --module koremesh --component peergraph \
  --corridor $CORRIDOR_REF --slo-seconds 90
```

Step 6: Run the post-deploy attestation.

```bash
korecli mesh-transport attest \
  --corridor $CORRIDOR_REF \
  --module koremesh --component peergraph \
  --persona $ENGINEER_PERSONA --lick-key $LICK_KEY_HANDLE \
  --session-corr $SESSION_CORR \
  --out ./lab-output/L01-attestation.json
```

**Acceptance criteria.** `rollout status` reports successfully rolled out; `anchor verify` reports SLO met;
attestation file is present with a valid `anchor_tx_id`.


### L-02: Configure Gossip Rate Parameters

**Objective.** Configure `GossipProtocol` rate parameters and demonstrate the anti-amplification limiter
rejects test messages exceeding the per-peer rate.

**Duration.** 20 minutes.  **Marks.** 15 marks (see rubric S12.2).

Step 1: Inspect current gossip configuration.

```bash
kubectl get configmap gossip-config --namespace korenet-sandbox -o yaml \
  | tee ./lab-output/L02-gossip-config-before.yaml
```

Step 2: Apply updated ConfigMap with `rate_limit_per_peer=300`.

```bash
kubectl create configmap gossip-config \
  --from-literal=GOSSIP_RATE_LIMIT_PER_PEER=300 \
  --from-literal=GOSSIP_RATE_LIMIT_GLOBAL=10000 \
  --from-literal=GOSSIP_FACTOR=3 \
  --from-literal=MESSAGE_TTL_SECONDS=120 \
  --namespace korenet-sandbox \
  --dry-run=client -o yaml | kubectl apply -f -
```

Step 3: Restart the deployment and wait for rollout.

```bash
kubectl rollout restart deployment/korechain-validators-transport --namespace korenet-sandbox
kubectl rollout status deployment/korechain-validators-transport --namespace korenet-sandbox --timeout=300s
```

Step 4: Send a burst of 400 msgs/s and observe that 300 are accepted and 100 are rejected.

```bash
korecli validators-transport gossip test-burst \
  --corridor $CORRIDOR_REF --rate 400 --duration 10 \
  --persona $ENGINEER_PERSONA \
  --out ./lab-output/L02-burst-result.json

jq '.accepted_per_second, .rejected_per_second' ./lab-output/L02-burst-result.json
```

Step 5: Restore sovereign default (500 msgs/s) and confirm anchor within SLO.

```bash
kubectl create configmap gossip-config \
  --from-literal=GOSSIP_RATE_LIMIT_PER_PEER=500 \
  --namespace korenet-sandbox --dry-run=client -o yaml | kubectl apply -f -
kubectl rollout restart deployment/korechain-validators-transport --namespace korenet-sandbox
korecli mesh-transport anchor verify \
  --module korechain-validators-transport --corridor $CORRIDOR_REF --slo-seconds 90
```

**Acceptance criteria.** Burst result shows `accepted_per_second=300 +/- 5%` and
`rejected_per_second=100 +/- 5%`; sovereign default restored and anchored.


### L-03: Implement and Sign a Transport Attestation

**Objective.** Run `TransportAttestation` manually, sign the record with your LICK key, submit for
anchoring, and verify confirmation within the write SLO.

**Duration.** 20 minutes.  **Marks.** 15 marks (see rubric S12.3).

Step 1: Check attestation service readiness.

```bash
korecli mesh-transport attest status --corridor $CORRIDOR_REF
```

Step 2: Trigger a manual attestation run.

```bash
korecli mesh-transport attest run \
  --corridor $CORRIDOR_REF \
  --persona $ENGINEER_PERSONA --lick-key $LICK_KEY_HANDLE \
  --session-corr $SESSION_CORR \
  --out ./lab-output/L03-attestation-raw.json
```

Step 3: Inspect the record and confirm all required fields.

```bash
jq '{attestation_id, corridor_ref, peer_count, min_peer_score, avg_peer_score,
     anchor_slo_breach_count, attested_at}' ./lab-output/L03-attestation-raw.json
```

Step 4: Submit for anchoring and confirm within 90 s.

```bash
korecli mesh-transport anchor submit \
  --attestation-file ./lab-output/L03-attestation-raw.json \
  --persona $ENGINEER_PERSONA --lick-key $LICK_KEY_HANDLE \
  --slo-seconds 90 \
  --out ./lab-output/L03-anchored-attestation.json

jq '.anchor_tx_id' ./lab-output/L03-anchored-attestation.json
```

**Acceptance criteria.** Anchored attestation file present; `anchor_tx_id` is non-empty; anchor confirmed
within 90 seconds.


### L-04: Triage and Re-Inject a Dead-Letter Queue Message

**Objective.** Inspect the sandbox DLQ, identify a correctable routing failure, export the record,
re-inject with corrected route, and confirm the re-injection is anchored.

**Duration.** 25 minutes.  **Marks.** 20 marks (see rubric S12.4).

Step 1: List the DLQ and identify the test message with `failure_reason="routing_table_stale"`.

```bash
korecli mesh-transport dlq list \
  --corridor $CORRIDOR_REF \
  --out ./lab-output/L04-dlq-list.json

jq '.messages[] | select(.failure_reason == "routing_table_stale")' \
  ./lab-output/L04-dlq-list.json
```

Step 2: Export the full message record.

```bash
export DLQ_MSG_ID=$(jq -r '.messages[] | select(.failure_reason == "routing_table_stale") | .message_id' \
  ./lab-output/L04-dlq-list.json)

korecli mesh-transport dlq export \
  --corridor $CORRIDOR_REF --message-id $DLQ_MSG_ID \
  --out ./lab-output/L04-dlq-export-$DLQ_MSG_ID.json
```

Step 3: Refresh the RouteTable to resolve the stale routing issue.

```bash
korecli mesh-transport route-table refresh \
  --corridor $CORRIDOR_REF --persona $ENGINEER_PERSONA --lick-key $LICK_KEY_HANDLE
```

Step 4: Open a Sentinel case and re-inject the message.

```bash
korecli sentinel open \
  --corridor $CORRIDOR_REF --category DLQ_REINJECT \
  --persona $ENGINEER_PERSONA \
  --out ./lab-output/L04-sentinel-case.json

export SENTINEL_CASE_ID=$(jq -r '.case_id' ./lab-output/L04-sentinel-case.json)

korecli mesh-transport dlq reinject \
  --corridor $CORRIDOR_REF --message-id $DLQ_MSG_ID \
  --persona $ENGINEER_PERSONA --lick-key $LICK_KEY_HANDLE \
  --reason "RouteTable refreshed; stale route corrected; ref: $SENTINEL_CASE_ID" \
  --out ./lab-output/L04-reinject-result.json
```

Step 5: Confirm anchor and close the Sentinel case.

```bash
korecli mesh-transport anchor verify \
  --correlation $(jq -r '.correlation_ref' ./lab-output/L04-reinject-result.json) \
  --slo-seconds 90

korecli sentinel close \
  --case-id $SENTINEL_CASE_ID \
  --resolution "Re-injection successful; anchor confirmed." \
  --persona $ENGINEER_PERSONA
```

**Acceptance criteria.** Export file present with `anchor_tx_id`; re-injection shows `status=SUCCESS`;
Sentinel case opened and closed; re-injection anchored within SLO.


### L-05: Trigger and Resolve a Circuit-Breaker OPEN Event

**Objective.** Force a peer into circuit-breaker OPEN state, observe the automatic Sentinel case, restore
the peer, and confirm CLOSED with Sentinel closed.

**Duration.** 25 minutes.  **Marks.** 20 marks (see rubric S12.5).

Step 1: Inject 5 consecutive transport failures for the test peer.

```bash
korecli validators-transport failure-inject \
  --corridor $CORRIDOR_REF \
  --peer-handle test-peer-inject-01 \
  --failure-count 5 --failure-type CONNECTION_REFUSED

sleep 5

korecli mesh-transport circuit-breaker status \
  --corridor $CORRIDOR_REF \
  --peer-handle test-peer-inject-01 \
  --out ./lab-output/L05-cb-open-state.json

jq '.state' ./lab-output/L05-cb-open-state.json
```

Step 2: Confirm Sentinel case was opened automatically.

```bash
korecli sentinel cases \
  --corridor $CORRIDOR_REF --category CIRCUIT_BREAKER_OPEN --status open
```

Step 3: Restore the peer and wait for the probe timeout.

```bash
korecli validators-transport failure-inject \
  --corridor $CORRIDOR_REF --peer-handle test-peer-inject-01 --restore

sleep 35
```

Step 4: Send probe requests and confirm CLOSED.

```bash
korecli mesh-transport circuit-breaker probe \
  --corridor $CORRIDOR_REF --peer-handle test-peer-inject-01 --count 3

korecli mesh-transport circuit-breaker status \
  --corridor $CORRIDOR_REF --peer-handle test-peer-inject-01 \
  --out ./lab-output/L05-cb-closed-state.json

jq '.state' ./lab-output/L05-cb-closed-state.json
```

Step 5: Close the Sentinel case.

```bash
export CB_CASE_ID=$(korecli sentinel cases \
  --corridor $CORRIDOR_REF --category CIRCUIT_BREAKER_OPEN --status open \
  | jq -r '.[0].case_id')

korecli sentinel close \
  --case-id $CB_CASE_ID \
  --resolution "Failure injection resolved; circuit breaker returned to CLOSED after probe." \
  --persona $ENGINEER_PERSONA
```

**Acceptance criteria.** `L05-cb-open-state.json` shows `state=OPEN`; `L05-cb-closed-state.json` shows
`state=CLOSED`; Sentinel case opened and closed.


### L-06: Validate Span Coverage Across Two Mesh Hops

**Objective.** Send a test message through a two-hop path and confirm both hops produce child spans
linked to the root correlation ID.

**Duration.** 25 minutes.  **Marks.** 15 marks (see rubric S12.6).

Step 1: Generate a root correlation ID.

```bash
export L06_CORR=$(korecli corr new --corridor $CORRIDOR_REF)
echo "L06 correlation: $L06_CORR"
```

Step 2: Send a two-hop test message.

```bash
korecli mesh-transport test-message send \
  --corridor $CORRIDOR_REF --hops 2 \
  --correlation $L06_CORR --persona $ENGINEER_PERSONA \
  --out ./lab-output/L06-send-result.json
```

Step 3: Query the distributed trace for the correlation ID and confirm two child spans.

```bash
kubectl port-forward svc/jaeger-query 16686:16686 --namespace korenet-obs &
sleep 3

curl -s "http://localhost:16686/api/traces?service=mesh-transport-router&tags=%7B%22kore.correlation_id%22%3A%22$L06_CORR%22%7D" \
  -o ./lab-output/L06-trace-result.json

kill %1

jq '.data[0].spans | length' ./lab-output/L06-trace-result.json
jq '.data[0].spans[] | .tags[] | select(.key == "kore.hop_index")' \
  ./lab-output/L06-trace-result.json
```

Step 4: Run MeshForensicsKit span coverage check.

```bash
korecli forensics span-coverage-check \
  --corridor $CORRIDOR_REF --correlation $L06_CORR --expected-hops 2 \
  --out ./lab-output/L06-coverage-report.json

jq '.untraced_hops' ./lab-output/L06-coverage-report.json
```

**Acceptance criteria.** Two child spans present; `untraced_hops=0`; all required span attributes
present (`kore.correlation_id`, `kore.hop_index`, `kore.peer_src`, `kore.peer_dst`).


### L-07: Execute a Leaf TLS Certificate Rotation

**Objective.** Rotate the leaf TLS certificate for the sandbox transport node, verify the chain,
reload the trust store, run handshake tests, and confirm the rotation record is anchored.

**Duration.** 25 minutes.  **Marks.** 15 marks (see rubric S12.7).

Step 1: Inspect the current certificate.

```bash
korecli korebridge mtls inspect-cert \
  --node-id sandbox-node-01 --corridor $CORRIDOR_REF \
  --out ./lab-output/L07-cert-before.json

jq '{serial, expiry, issuer}' ./lab-output/L07-cert-before.json
```

Step 2: Generate CSR, sign it, and verify the chain.

```bash
korecli korebridge mtls new-csr \
  --node-id sandbox-node-01 --corridor $CORRIDOR_REF \
  --out ./lab-output/L07-node-01.csr

korecli korebridge mtls sign-csr \
  --csr ./lab-output/L07-node-01.csr \
  --persona $ENGINEER_PERSONA --lick-key $LICK_KEY_HANDLE \
  --out ./lab-output/L07-node-01-cert.pem

korecli korebridge mtls verify-chain \
  --cert ./lab-output/L07-node-01-cert.pem --root ./certs/kore-root-ca.pem
```

Step 3: Install the new certificate and reload the trust store.

```bash
korecli korebridge mtls install-cert \
  --node-id sandbox-node-01 --cert ./lab-output/L07-node-01-cert.pem \
  --corridor $CORRIDOR_REF \
  --persona $ENGINEER_PERSONA --lick-key $LICK_KEY_HANDLE

kubectl exec -n korenet-sandbox deploy/korebridge-mesh-transport -- \
  korebridged reload-trust-store
```

Step 4: Run handshake tests against three known peers.

```bash
korecli korebridge mtls handshake-test \
  --node-id sandbox-node-01 \
  --peer-handles "sandbox-peer-01,sandbox-peer-02,sandbox-peer-03" \
  --corridor $CORRIDOR_REF \
  --out ./lab-output/L07-handshake-test.json

jq '.results[] | {peer, handshake_status, duration_ms}' ./lab-output/L07-handshake-test.json
```

Step 5: Confirm rotation record is anchored within SLO.

```bash
korecli mesh-transport anchor verify \
  --module korebridge --component mtls \
  --corridor $CORRIDOR_REF --slo-seconds 90
```

**Acceptance criteria.** Chain verification passes; all three handshake tests show `SUCCESS`; new
certificate serial differs from original; rotation anchored within SLO.


### L-08: Profile Transport Latency and Identify SLO Risk

**Objective.** Use `MeshTelemetry` histogram and pprof to measure P99 latency against the 200 ms SLO
and produce a written recommendation.

**Duration.** 20 minutes.  **Marks.** 15 marks (see rubric S12.8).

Step 1: Query P99 latency histogram.

```bash
korecli mesh-transport profile latency \
  --corridor $CORRIDOR_REF \
  --percentile 99 --window 900 --slo-ms 200 \
  --out ./lab-output/L08-latency-profile.json

jq '{p99_ms, slo_threshold_ms, slo_status, top_components}' \
  ./lab-output/L08-latency-profile.json
```

Step 2: Collect a 30-second CPU profile from the koremesh-peergraph pod.

```bash
POD_NAME=$(kubectl get pods -n korenet-sandbox \
  -l app=koremesh-peergraph -o jsonpath='{.items[0].metadata.name}')

kubectl exec -n korenet-sandbox $POD_NAME -- \
  curl -s "http://localhost:6060/debug/pprof/profile?seconds=30" \
  -o /tmp/cpu-L08.pprof

kubectl cp korenet-sandbox/$POD_NAME:/tmp/cpu-L08.pprof ./lab-output/L08-cpu.pprof
```

Step 3: Convert to text report.

```bash
go tool pprof -text ./lab-output/L08-cpu.pprof 2>&1 | head -40 \
  > ./lab-output/L08-pprof-text.txt
```

Step 4: Write latency recommendation document.

```
./lab-output/L08-recommendation.txt must contain:
  - P99 latency value from the profile JSON
  - Component contributing highest CPU time from pprof
  - One code-level or configuration change recommendation
  - Decision: is a Sentinel SLO breach record required?
```

**Acceptance criteria.** Latency profile JSON present; pprof text report present; recommendation
references P99 value and names the highest-CPU component.


### L-09: Run the Integration Test Suite

**Objective.** Execute the full integration test suite against the sandbox corridor, capture the result,
confirm 100% pass rate, and produce a signed evidence record.

**Duration.** 20 minutes.  **Marks.** 10 marks (see rubric S12.9).

Step 1: Run the integration test suite.

```bash
korecli mesh-transport test-suite run \
  --corridor $CORRIDOR_REF --suite integration \
  --persona $ENGINEER_PERSONA --session-corr $SESSION_CORR \
  --out ./lab-output/L09-integration-results.json

jq '{total_tests, passed, failed, pass_rate_pct}' \
  ./lab-output/L09-integration-results.json
```

Step 2: If any test fails, investigate, resolve, and re-run in isolation.

```bash
FAILED_TEST=$(jq -r '.tests[] | select(.status == "FAIL") | .test_id' \
  ./lab-output/L09-integration-results.json | head -1)

korecli mesh-transport test-suite run-single \
  --corridor $CORRIDOR_REF --test-id $FAILED_TEST \
  --persona $ENGINEER_PERSONA \
  --out ./lab-output/L09-rerun-$FAILED_TEST.json
```

Step 3: Sign and anchor the final result.

```bash
korecli mesh-transport lab sign-artefact \
  --input ./lab-output/L09-integration-results.json \
  --persona $ENGINEER_PERSONA --lick-key $LICK_KEY_HANDLE \
  --out ./lab-output/L09-signed-results.json

korecli mesh-transport anchor submit \
  --artefact-file ./lab-output/L09-signed-results.json --slo-seconds 90
```

**Acceptance criteria.** `pass_rate_pct=100`; signed results file present; `anchor_tx_id` populated.


### L-10: Execute the Full Deployment Automation Pipeline

**Objective.** Execute the sovereign deployment automation pipeline: pre-deploy check, rolling update,
post-deploy attestation, SLO validation, and automatic rollback if SLO breaches.

**Duration.** 30 minutes.  **Marks.** 20 marks (see rubric S12.10).

Step 1: Note current image digest.

```bash
kubectl get deployment koremesh-peergraph --namespace korenet-sandbox \
  -o jsonpath='{.spec.template.spec.containers[0].image}'
```

Step 2: Pre-deployment attestation check.

```bash
NEW_IMAGE=korecr.azurecr.io/korenet/koremesh-peergraph:lab-L10-$(date +%Y%m%d)

korecli mesh-transport pre-deploy-check \
  --corridor $CORRIDOR_REF --target-image $NEW_IMAGE \
  --persona $ENGINEER_PERSONA --out ./lab-output/L10-precheck.json
```

Step 3: Apply rolling update.

```bash
kubectl set image deployment/koremesh-peergraph \
  koremesh-peergraph=$NEW_IMAGE --namespace korenet-sandbox

kubectl rollout status deployment/koremesh-peergraph \
  --namespace korenet-sandbox --timeout=300s
```

Step 4: Post-deployment attestation.

```bash
korecli mesh-transport attest \
  --corridor $CORRIDOR_REF --module koremesh --component peergraph \
  --persona $ENGINEER_PERSONA --lick-key $LICK_KEY_HANDLE \
  --session-corr $SESSION_CORR \
  --out ./lab-output/L10-post-attestation.json
```

Step 5: SLO validation and conditional rollback.

```bash
korecli mesh-transport profile latency \
  --corridor $CORRIDOR_REF --percentile 99 --window 300 --slo-ms 200 \
  --out ./lab-output/L10-slo-check.json

SLO_STATUS=$(jq -r '.slo_status' ./lab-output/L10-slo-check.json)

if [ "$SLO_STATUS" = "BREACH" ]; then
  kubectl rollout undo deployment/koremesh-peergraph --namespace korenet-sandbox
  kubectl rollout status deployment/koremesh-peergraph --namespace korenet-sandbox --timeout=300s
  korecli mesh-transport lab record-rollback \
    --corridor $CORRIDOR_REF \
    --persona $ENGINEER_PERSONA --lick-key $LICK_KEY_HANDLE \
    --reason "SLO breach detected post-deploy; automatic rollback executed." \
    --out ./lab-output/L10-rollback-record.json
fi
```

Step 6: Confirm final state and anchor all artefacts.

```bash
korecli mesh-transport anchor verify \
  --module koremesh --component peergraph \
  --corridor $CORRIDOR_REF --slo-seconds 90
```

**Acceptance criteria.** Pre-check passes; rollout completes; post-attestation present with
`anchor_tx_id`; SLO check result recorded; if rollback triggered, rollback record present.


## 4. Advanced Exercises

### AX-01: Reconstruct Mesh State from Forensic Records

**Objective.** Use `MeshForensicsKit` to reconstruct the full mesh state at a specified timestamp,
produce an anchor-gap report, and re-queue any gaps.

**Duration.** 20 minutes.  **Marks.** 15 marks.

Step 1: Record the target timestamp (30 minutes before session start).

```bash
export RECON_TS=$(python3 -c "from datetime import datetime, timedelta; \
  print((datetime.utcnow()-timedelta(minutes=30)).strftime('%Y-%m-%dT%H:%M:%SZ'))")
echo "Reconstruction target: $RECON_TS"
```

Step 2: Run forensic reconstruction.

```bash
korecli forensics reconstruct \
  --corridor $CORRIDOR_REF --at $RECON_TS \
  --out ./lab-output/AX01-mesh-state.json
```

Step 3: Run anchor-gap report.

```bash
korecli forensics anchor-gap-report \
  --corridor $CORRIDOR_REF --out ./lab-output/AX01-anchor-gaps.json

jq '{total_gaps, oldest_gap_age_minutes}' ./lab-output/AX01-anchor-gaps.json
```

Step 4: Re-queue any gaps.

```bash
korecli forensics requeue-anchors \
  --input ./lab-output/AX01-anchor-gaps.json \
  --persona $ENGINEER_PERSONA --lick-key $LICK_KEY_HANDLE \
  --dry-run false --out ./lab-output/AX01-requeue-result.json
```

**Acceptance criteria.** Reconstruction JSON present; anchor-gap report present; if gaps existed,
`requeued_count > 0`.


### AX-02: Implement a Custom Peer Eviction and Quarantine Scenario

**Objective.** Force a test peer through the full eviction lifecycle: WATCH, PENDING, EVICTED,
QUARANTINED. Confirm `SessionResumptionCache` is invalidated and the eviction record is anchored.

**Duration.** 25 minutes.  **Marks.** 15 marks.

Step 1: Deplete target peer score below eviction threshold.

```bash
korecli validators-transport peer-score inject \
  --corridor $CORRIDOR_REF \
  --peer-handle test-peer-evict-01 \
  --drop-rate 0.90 --latency-ms 3000 --honesty-rate 0.10
```

Step 2: Trigger eviction vote and confirm EVICTED state.

```bash
korecli validators-transport eviction vote \
  --corridor $CORRIDOR_REF \
  --peer-handle test-peer-evict-01 \
  --persona $ENGINEER_PERSONA --lick-key $LICK_KEY_HANDLE \
  --out ./lab-output/AX02-eviction-vote.json

korecli validators-transport eviction status \
  --corridor $CORRIDOR_REF --peer-handle test-peer-evict-01 \
  --out ./lab-output/AX02-eviction-status.json

jq '{state, quarantine_expires_at}' ./lab-output/AX02-eviction-status.json
```

Step 3: Confirm `SessionResumptionCache` entry is invalidated.

```bash
korecli mesh-transport session-cache inspect \
  --corridor $CORRIDOR_REF --peer-handle test-peer-evict-01
```

Step 4: Confirm eviction record anchored within SLO.

```bash
korecli mesh-transport anchor verify \
  --module korechain-validators-transport --component eviction \
  --corridor $CORRIDOR_REF --slo-seconds 90
```

**Acceptance criteria.** Eviction status shows `state=QUARANTINED`; session cache confirms invalidation;
eviction record anchored within SLO.


### AX-03: Produce a Sovereign Evidence Bundle for a Board Inspection

**Objective.** Compile a complete sovereign evidence bundle from all L-01 through L-10 artefacts,
confirm zero anchor gaps, sign a cover attestation, and anchor the bundle.

**Duration.** 20 minutes.  **Marks.** 10 marks.

Step 1: Collect all artefact paths.

```bash
ls ./lab-output/*.json ./lab-output/*.pem ./lab-output/*.txt 2>/dev/null \
  > ./lab-output/AX03-artefact-list.txt
wc -l ./lab-output/AX03-artefact-list.txt
```

Step 2: Confirm zero anchor gaps.

```bash
korecli forensics anchor-gap-report \
  --corridor $CORRIDOR_REF --out ./lab-output/AX03-final-gap-report.json
jq '.total_gaps' ./lab-output/AX03-final-gap-report.json
```

Step 3: Compile and sign the evidence bundle.

```bash
korecli mesh-transport lab bundle \
  --artefact-list ./lab-output/AX03-artefact-list.txt \
  --session-corr $SESSION_CORR \
  --persona $ENGINEER_PERSONA --lick-key $LICK_KEY_HANDLE \
  --out ./lab-output/AX03-evidence-bundle.zip

korecli mesh-transport attest \
  --corridor $CORRIDOR_REF \
  --persona $ENGINEER_PERSONA --lick-key $LICK_KEY_HANDLE \
  --session-corr $SESSION_CORR \
  --note "Final lab session evidence bundle cover attestation" \
  --out ./lab-output/AX03-cover-attestation.json

korecli mesh-transport anchor submit \
  --attestation-file ./lab-output/AX03-cover-attestation.json --slo-seconds 90
```

**Acceptance criteria.** Bundle ZIP present; `total_gaps=0`; cover attestation present with
`anchor_tx_id`; artefact list references at least 15 files.


## 5. Post-Session Wrap-Up

After completing exercises and before leaving the session:

1. Run final anchor-gap report and confirm zero gaps.
2. Confirm all Sentinel cases are closed or formally handed off.
3. Confirm DLQ contains no messages with `state_code=0`.
4. Confirm KorePulse signal has returned to GREEN.
5. Submit the session-close record:
   ```bash
   korecli mesh-transport lab session-close \
     --session-corr $SESSION_CORR --corridor $CORRIDOR_REF \
     --persona $ENGINEER_PERSONA --lick-key $LICK_KEY_HANDLE \
     --out ./lab-output/session-close.json
   ```
6. Upload all artefacts:
   ```bash
   korecli mesh-transport lab upload-artefacts \
     --dir ./lab-output --session-corr $SESSION_CORR \
     --persona $ENGINEER_PERSONA
   ```


## 12. Rubric

### S12.1 L-01: Deploy KoreMesh PeerGraph Transport Node (20 marks)

| Criterion | Marks |
|---|---|
| `rollout status` reports successfully rolled out | 5 |
| Image digest matches approved manifest | 3 |
| PeerGraph registers at least 2 peers within 30 s | 4 |
| `anchor verify` reports SLO met (90 s) | 5 |
| Attestation file present with valid `anchor_tx_id` | 3 |

### S12.2 L-02: Configure Gossip Rate Parameters (15 marks)

| Criterion | Marks |
|---|---|
| ConfigMap applied correctly; rollout completes | 3 |
| Burst result shows `accepted_per_second=300 +/- 5%` | 5 |
| Burst result shows `rejected_per_second=100 +/- 5%` | 4 |
| Sovereign default restored and anchored within SLO | 3 |

### S12.3 L-03: Implement and Sign a Transport Attestation (15 marks)

| Criterion | Marks |
|---|---|
| Attestation record contains all required fields | 4 |
| LICK signature is valid | 3 |
| `anchor_tx_id` is populated in anchored file | 5 |
| Anchor confirmed within 90 s | 3 |

### S12.4 L-04: Triage and Re-Inject a DLQ Message (20 marks)

| Criterion | Marks |
|---|---|
| DLQ message correctly identified by `failure_reason` | 3 |
| Export file contains `anchor_tx_id` | 4 |
| RouteTable refreshed before re-injection | 3 |
| Sentinel case opened with correct category | 3 |
| Re-injection result shows `status=SUCCESS` | 4 |
| Sentinel case closed with resolution record | 3 |

### S12.5 L-05: Trigger and Resolve Circuit-Breaker OPEN (20 marks)

| Criterion | Marks |
|---|---|
| `L05-cb-open-state.json` shows `state=OPEN` | 5 |
| Sentinel case opened with category `CIRCUIT_BREAKER_OPEN` | 4 |
| `L05-cb-closed-state.json` shows `state=CLOSED` | 5 |
| Sentinel case closed with resolution record | 3 |
| All state transitions anchored within SLO | 3 |

### S12.6 L-06: Validate Span Coverage (15 marks)

| Criterion | Marks |
|---|---|
| Two child spans present in trace result | 5 |
| Both spans carry all required attributes | 5 |
| `span-coverage-check` reports `untraced_hops=0` | 5 |

### S12.7 L-07: Leaf TLS Certificate Rotation (15 marks)

| Criterion | Marks |
|---|---|
| Certificate chain verification passes | 3 |
| All three handshake tests show `SUCCESS` | 5 |
| New certificate serial differs from original | 2 |
| Rotation record anchored within SLO | 5 |

### S12.8 L-08: Profile Transport Latency (15 marks)

| Criterion | Marks |
|---|---|
| Latency profile JSON present with P99 value | 4 |
| pprof text report present | 3 |
| Recommendation names highest-CPU component | 4 |
| Recommendation states whether SLO breach record is required | 4 |

### S12.9 L-09: Run Integration Test Suite (10 marks)

| Criterion | Marks |
|---|---|
| Suite executed against sandbox corridor | 2 |
| `pass_rate_pct=100` (or all failures resolved) | 5 |
| Signed results anchored within SLO | 3 |

### S12.10 L-10: Execute Deployment Automation Pipeline (20 marks)

| Criterion | Marks |
|---|---|
| Pre-deploy check passes | 3 |
| Rollout completes successfully | 4 |
| Post-attestation present with `anchor_tx_id` | 4 |
| SLO check result recorded | 3 |
| If rollback triggered: rollback record present and correct | 3 |
| All artefacts anchored within SLO | 3 |

### Overall Session

| Criterion | Marks |
|---|---|
| Pre-flight checklist submitted as signed artefact | 5 |
| Session-close record submitted | 3 |
| Zero anchor gaps at session end | 5 |
| All open Sentinel cases closed or handed off | 2 |
"""

# ─────────────────────────────────────────────────────────────────────────────
# 04-mock-exam.md
# ─────────────────────────────────────────────────────────────────────────────
lab04 = r"""# KoreChain-DLT — Mesh & Transport — Engineer (KN-E-DLT-MT) — Mock Examination

## Instructions to Candidates

- Credential: `KN-E-DLT-MT` (reference `KN-CM-DLT-MT-E-001`).
- Total marks: 100. Pass mark: 65. Distinction: 85.
- Time allowed: 3 hours.
- Section A: 20 questions, 2 marks each. Answer ALL. Total: 40 marks.
- Section B: 3 scenario questions, 10 marks each. Answer ALL. Total: 30 marks.
- Section C: 3 artefact inspection questions, 5 marks each. Answer ALL. Total: 15 marks.
- Section D: 1 doctrinal essay, 15 marks. Answer ONE of two. Total: 15 marks.
- Answers must cite named subsystems. Vague answers will not receive full marks.
- Bond of Honour absolute applies to examination conduct.


## Section A — Multiple-Choice and Short Answer (40 marks)

**A01.** State the sovereign write SLO for a KoreChain anchor operation.

**Model answer.** 90 seconds. A write operation that does not receive an `anchor_tx_id` within 90 seconds
is treated as an SLO breach. The record must have `anchor_pending=true` set and must be re-queued for the
compaction re-try queue. A Sentinel case with category `ANCHOR_SLO_BREACH` must be opened within 15
minutes of the breach being detected.

---

**A02.** Name the three weight parameters used in the `PeerScoreRubric` and their sovereign default values.

**Model answer.** The three parameters are `w_latency` (default 0.30), `w_drop` (default 0.35), and
`w_honesty` (default 0.35). The rubric produces a normalised score in the range [0.0, 1.0] using the
formula `score = w_latency * f(latency_ms) + w_drop * (1 - drop_rate) + w_honesty * honesty_rate` where
`f(x) = max(0, 1 - x / latency_ceiling_ms)` and `latency_ceiling_ms=2000` by sovereign default.

---

**A03.** Describe the circuit-breaker state machine with all three states, their transitions, and the
sovereign default for the `failure_threshold` parameter.

**Model answer.** The three states are CLOSED (normal operation), OPEN (requests blocked; fast-fail
response), and HALF_OPEN (probe request allowed; result determines transition). CLOSED transitions to
OPEN when `failure_threshold` consecutive failures are detected (sovereign default: 5) or when the failure
rate in the last 60 seconds exceeds `failure_rate_threshold` (sovereign default: 0.50). OPEN transitions to
HALF_OPEN after `probe_timeout` seconds (sovereign default: 30). HALF_OPEN transitions to CLOSED if
`success_threshold` consecutive probe successes are received (sovereign default: 2); otherwise transitions
back to OPEN. Every OPEN transition must open a Sentinel case with category `CIRCUIT_BREAKER_OPEN`.

---

**A04.** What is the KorePulse signal level that triggers a 90% global ingress rate reduction and
mandatory Sovereign Auditor notification?

**Model answer.** The CRITICAL signal level triggers a 90% global rate reduction, an 80% per-peer rate
reduction, and mandatory notification to the Sovereign Auditor. The `IngressThrottle` service must apply
these reductions automatically. If the automatic application fails, the engineer must apply them manually
using `korecli mesh-transport ingress-throttle force-level --level CRITICAL`. A Sentinel case with
category `INGRESS_THROTTLE_CRITICAL` must be opened.

---

**A05.** State the sovereign format for a correlation ID and provide one example.

**Model answer.** The sovereign format is `kn:corr:<corridor-slug>:<unix-epoch-ms>:<6-char-random-hex>`.
Example: `kn:corr:mesh-transport-e:1746518400000:a3f7c2`. The correlation ID must be generated at the
originating service before any outbound call and propagated in the `X-Kore-Correlation-ID` HTTP header on
every subsequent call within the operation.

---

**A06.** Explain what `anchor_pending=true` means and describe the engineer's obligation when this flag is
set.

**Model answer.** `anchor_pending=true` means the KoreChain anchor for the record has not yet been
confirmed; the record is not yet sovereign-grade evidence and must not be cited in a regulator submission
until the flag clears. The engineer must enqueue the record to the compaction re-try queue using
`korecli mesh-transport anchor requeue`, open a Sentinel case with category `ANCHOR_SLO_BREACH`, and
investigate the KoreChain anchor service health. If the validator set is below quorum, a compaction-lag
waiver must be requested from the Registrar.

---

**A07.** Name the QUIC stream priority allocation for gossip fanout streams in the `QuicMultiplexer`.

**Model answer.** Gossip fanout streams are allocated stream IDs in the range 10–99 with priority High
and a maximum bandwidth of 100 Mbps. The priority order from highest to lowest is: control plane
(stream IDs 0–9, Highest priority, 10 Mbps), gossip fanout (10–99, High, 100 Mbps), validator duty
execution (100–499, Normal, 500 Mbps), background compaction and forensics (500–999, Low, 50 Mbps), and
telemetry and observability (1000+, Lowest, 20 Mbps).

---

**A08.** State the sovereign eviction threshold below which a peer is eligible for eviction and describe
the quorum requirement.

**Model answer.** The eviction threshold is `eviction_score=0.20`. A peer whose `PeerScoreRubric` score
falls below 0.20 is eligible for eviction. The eviction requires a quorum of validators with
`quorum_fraction >= 0.67` (two-thirds) to confirm the eviction vote before the peer transitions to
EVICTED state. The quarantine TTL after eviction is 3600 seconds.

---

**A09.** Which sovereign standard governs IPsec tunnels used in the `NATTraversalKit` and what cipher
and key exchange protocol are mandated?

**Model answer.** NIST SP 800-77 Rev 1 governs IPsec tunnels. AES-256-GCM is mandated as the encryption
algorithm. IKEv2 is mandatory for key exchange; IKEv1 is explicitly prohibited. Re-key intervals must
not exceed 3600 seconds for Phase 2. Tunnels not conforming to these requirements must be decommissioned
and replaced immediately.

---

**A10.** Name the OpenTelemetry span attributes that are required on every mesh hop and identify which
attribute links the hop to the root correlation ID.

**Model answer.** The required span attributes on every mesh hop are: `kore.correlation_id`,
`kore.corridor_ref`, `kore.hop_index`, `kore.peer_src`, `kore.peer_dst`, `kore.transport`,
`kore.message_size_bytes`, `kore.ttl_remaining_s`, `kore.lick_key_handle`, and `kore.anchor_pending`.
The attribute that links the hop to the root correlation ID is `kore.correlation_id`.

---

**A11.** What happens to the `SessionResumptionCache` entry for a peer when that peer is evicted?

**Model answer.** The `SessionResumptionCache` entry for the evicted peer is immediately invalidated.
This invalidation is triggered by the `EvictionPolicy` service emitting an eviction event that the cache
subscribes to. After invalidation, the next connection from that peer — if it is ever cleared from
quarantine — must complete a full mTLS handshake without session resumption.

---

**A12.** Describe the `DDoSShield` proof-of-work requirement for the RED KorePulse signal level.

**Model answer.** At the RED signal level, inbound connections must present a valid proof-of-work nonce
where `SHA-256(peer_id || timestamp_epoch_s || nonce)` has at least 12 leading zero bits. This requirement
is dynamically applied by the `DDoSShield` service when the KorePulse signal transitions to RED. The
requirement increases to 16 leading zero bits at CRITICAL and is zero at GREEN.

---

**A13.** What is the maximum message TTL in the sovereign gossip configuration and what happens to
messages that exceed it?

**Model answer.** The maximum message TTL is 120 seconds (sovereign default `message_ttl=120`). Messages
that exceed their TTL are discarded by the `GossipProtocol` service without forwarding. The discard is
logged to the Sentinel audit surface with the message ID and the `correlation_ref`. A discarded TTL-expired
message is not added to the DLQ unless it carries a `kore.ttl_override` attribute signed by an authorised
persona.

---

**A14.** Name the five components of `KoreChain.Validators (transport)` and the pillar each serves.

**Model answer.** The five components are: `GossipProtocol` (Gossip discipline — rate, TTL,
anti-amplification); `EvictionPolicy` (Transport observability and sovereign routing metrics); `IngressThrottle`
(Gossip discipline — rate, TTL, anti-amplification); `NATTraversalKit` (Transport observability and sovereign
routing metrics); `MeshForensicsKit` (Gossip discipline — rate, TTL, anti-amplification).

---

**A15.** What is the maximum permitted clock skew between a client and the LICK signature verification
service, and what happens if it is exceeded?

**Model answer.** The maximum permitted clock skew is 30 seconds. Requests with a timestamp skew greater
than 30 seconds are rejected with HTTP 401 and a Sentinel `CASE_OPEN` is automatically opened on the
caller's persona. The engineer must maintain tight NTP synchronisation (below 100 ms) on all transport
nodes to avoid spurious rejections caused by clock drift.

---

**A16.** Describe what the `RouteTable` does when a higher-scoring peer becomes available for a
corridor path.

**Model answer.** The `RouteTable` service subscribes to `PeerGraph` score-change events. When a
higher-scoring peer becomes available for a corridor path, the `RouteTable` updates the route entry with
the new peer handle, updates the `score` field and `last_updated` timestamp, and emits a `ROUTE_UPDATED`
event with old and new peer handles as attributes. The updated route entry is persisted with `state_code=1`
and submitted for KoreChain anchoring within the 90-second SLO. An OpenTelemetry span is emitted linking
the score-change event to the route update.

---

**A17.** State the KoreChain batch compaction SLO and describe two conditions that trigger a
compaction-lag waiver request.

**Model answer.** The batch compaction SLO is 300 seconds. Two conditions that trigger a compaction-lag
waiver request are: (1) a network partition of the anchor service exceeding 3 minutes, and (2) the
KoreChain validator set falling below quorum (fewer than two-thirds of validators reachable). A third
permitted condition is a documented planned maintenance window with advance Registrar approval. A waiver
does not exempt records from eventual anchoring; all `anchor_pending=true` records after waiver expiry
must be re-queued immediately.

---

**A18.** Name the four diagnostic groups in the integration test suite for mesh transport and give one
test scenario for each.

**Model answer.** The four groups are: (1) peer graph consistency — validates that `PeerGraph` records
are identical across all modules after a write operation; (2) gossip fanout correctness — validates that
each message is forwarded to exactly `gossip_factor` peers without amplification; (3) attestation anchoring
within SLO — validates that the `TransportAttestation` service produces an anchor record within 90 seconds;
(4) circuit-breaker behaviour under failure injection — validates that 5 consecutive failures transition
the circuit breaker to OPEN and that recovery after probe timeout transitions to CLOSED.

---

**A19.** What leaf TLS certificate rotation interval is mandated by sovereign doctrine and what is the
BOND consequence if a certificate expires without rotation?

**Model answer.** Leaf certificates must be rotated every 30 days. An expired certificate is explicitly
classified as a Bond matter under the Bond of Honour absolute. The engineer must open a Sentinel case
immediately upon detecting an expired certificate, decommission the affected transport node, install a
new certificate, and submit a full incident report to the Sovereign Auditor within 24 hours.

---

**A20.** Describe the `MeshForensicsKit` `anchor-gap-report` command and explain when its output must
be escalated to the Sovereign Auditor.

**Model answer.** The `anchor-gap-report` command runs a sweep of all records in the corridor's data store
to identify records with `anchor_pending=true` that have not received an `anchor_tx_id` within their SLO
window. It produces a JSON report with `total_gaps`, `oldest_gap_age_minutes`, and a list of record IDs.
The report must be escalated to the Sovereign Auditor when any gap is older than 48 hours, because a
gap of that age indicates a systemic failure in the anchoring pipeline and the affected evidence cannot
be used in a regulator submission without Board authorisation.


## Section B — Scenario Questions (30 marks)

### B-01: Cascading Circuit-Breaker Failure (10 marks)

During a production shift, the `MeshTelemetry` alerts report that three peers have transitioned to
circuit-breaker OPEN state within a 90-second window. The KorePulse signal is GREEN. No maintenance
windows are active.

The candidate is required to:

a. Identify the sovereign obligation triggered by three simultaneous OPEN transitions. (2 marks)
b. Describe the triage procedure, including the Sentinel case actions required. (4 marks)
c. Explain how the DLQ is expected to behave and what the engineer must do with DLQ messages
   accumulated during the outage. (4 marks)

**Model answer — a.** Three simultaneous circuit-breaker OPEN transitions require three Sentinel cases
to be opened (one per OPEN transition), each with category `CIRCUIT_BREAKER_OPEN` and the affected peer
handle. The engineer must not silence any of these cases without a documented rationale. The SLO breach
record for each affected peer's message queue must be opened within 15 minutes of the transition.

**Model answer — b.** The triage procedure is: (1) confirm each circuit-breaker state independently using
`korecli mesh-transport circuit-breaker status --peer-handle <handle>`; (2) open a Sentinel case per peer;
(3) check `PeerGraph` scores for each affected peer and determine if the failures are correlated to a
score drop or a network partition; (4) check `MeshForensicsKit` for anchor-gap evidence on the affected
corridor; (5) if a network partition is suspected, request a compaction-lag waiver from the Registrar;
(6) report to the Sovereign Auditor if all three peers serve the same corridor segment, as this suggests
a systemic failure.

**Model answer — c.** The DLQ will accumulate messages for the three affected peers during the outage.
The engineer must not purge DLQ messages without first exporting their full records with `anchor_tx_id`
intact. After the circuit breakers return to CLOSED, the engineer must triage each DLQ message:
inspect the `failure_reason`, determine if re-injection is safe after the underlying issue is resolved,
re-inject with a Sentinel case reference, and anchor the re-injection record within SLO. Any message
where `failure_reason` indicates data corruption must be referred to the Sovereign Auditor before
re-injection.

---

### B-02: Anchor SLO Breach During Gossip Fanout Spike (10 marks)

An anchor SLO breach alert is triggered. Investigation shows the anchor service is healthy but the
`GossipProtocol` rate limit has been set to 50,000 msgs/s (10× the sovereign default) in a recent
ConfigMap update. The KoreChain validator set is at full quorum.

The candidate is required to:

a. Identify the Bond obligation that applies to the ConfigMap change. (2 marks)
b. Describe the corrective actions, including the rollback procedure and anchor re-queue. (5 marks)
c. Explain how the engineer demonstrates to a sovereign auditor that the evidence chain is intact
   after the incident. (3 marks)

**Model answer — a.** The ConfigMap change that set the gossip rate to 50,000 msgs/s without a
Board-ratified change record is a Bond matter: the engineer must not make production configuration
changes that deviate from sovereign defaults without a documented, countersigned change record. The
engineer who made the change must open a Sentinel case immediately with category `BOND_CONFIGURATION_DRIFT`.

**Model answer — b.** The corrective actions are: (1) restore the sovereign default immediately using
`kubectl create configmap gossip-config --from-literal=GOSSIP_RATE_LIMIT_PER_PEER=500 ...` and restart
the deployment; (2) open a Sentinel case for the anchor SLO breach with category `ANCHOR_SLO_BREACH`;
(3) run `korecli forensics anchor-gap-report` to identify all records with `anchor_pending=true`;
(4) run `korecli forensics requeue-anchors` to re-queue all gaps; (5) verify all anchors are confirmed
within 90 seconds after re-queue; (6) confirm `total_gaps=0` in a follow-up gap report.

**Model answer — c.** To demonstrate evidence chain integrity, the engineer produces: (1) the ConfigMap
change history from Kubernetes with timestamps; (2) the anchor-gap report showing all gaps and their
resolution timestamps; (3) the Sentinel case record for the bond configuration drift and the SLO breach,
both with `anchor_tx_id`; (4) the re-queue result showing every re-queued record received an
`anchor_tx_id`; (5) a MeshForensicsKit reconstruction of the corridor state during the incident window,
showing that no records are permanently un-anchored. The sovereign auditor can verify each artefact
independently using the KoreChain explorer.

---

### B-03: mTLS Handshake Failure After Intermediate CA Rotation (10 marks)

Following a scheduled intermediate CA rotation, 40% of inbound mTLS handshakes are failing with
`certificate verify failed`. The sovereign root CA certificate has not changed. Existing session tickets
in the `SessionResumptionCache` are being used successfully.

The candidate is required to:

a. Identify the most likely root cause of the handshake failures. (2 marks)
b. Describe the diagnostic steps the engineer must take. (4 marks)
c. Describe the remediation steps and the evidence artefacts the engineer must produce. (4 marks)

**Model answer — a.** The most likely root cause is that the new intermediate CA certificate has not
been distributed to all transport nodes. Connections using cached session tickets succeed because they
bypass the handshake. New connections that require a full handshake fail because the remote peer's trust
store does not contain the new intermediate CA certificate.

**Model answer — b.** The diagnostic steps are: (1) compare the intermediate CA certificate hash in the
trust store of failing nodes against the expected hash using `korecli korebridge mtls verify-chain`;
(2) check the `korebridge` trust store reload log for errors using
`kubectl logs deploy/korebridge-mesh-transport -c korebridge | grep reload-trust-store`;
(3) identify which nodes have not received the updated trust store by running `korecli korebridge mtls
inspect-cert --node-id <id>` across all nodes; (4) confirm the `SessionResumptionCache` contains entries
for the successfully resuming peers.

**Model answer — c.** The remediation steps are: (1) distribute the new intermediate CA certificate to
all affected nodes using `korecli korebridge mtls install-cert`; (2) trigger a trust store reload on
each node using `kubectl exec ... -- korebridged reload-trust-store`; (3) run handshake tests against
three known peers per node using `korecli korebridge mtls handshake-test`; (4) run a post-remediation
attestation for each node; (5) confirm all attestation records are anchored within 90 seconds. Evidence
artefacts required: handshake test results per node (all showing `SUCCESS`), trust store distribution
records with LICK signatures, post-remediation attestation records with `anchor_tx_id`, and a Sentinel
case with the incident timeline and root-cause analysis.


## Section C — Artefact Inspection (15 marks)

### C-01: Transport Attestation Record Inspection (5 marks)

The following JSON record is presented for inspection:

```json
{
  "attestation_id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
  "corridor_ref": "corridor:prod:mesh-transport-e",
  "peer_count": 12,
  "min_peer_score": 0.18,
  "avg_peer_score": 0.71,
  "anchor_slo_breach_count": 0,
  "lick_signature": "AQID...",
  "anchor_tx_id": "",
  "attested_at": "2026-04-29T14:30:00Z"
}
```

Identify all non-compliances in this record and state the sovereign obligation that each violates.

**Model answer.** Two non-compliances are present.

(1) `anchor_tx_id` is an empty string. This means the attestation record is not yet anchored on
KoreChain. The `anchor_pending` flag should be set to `true` and the record should be in the compaction
re-try queue. If this record is more than 90 seconds old, an anchor SLO breach has occurred and a
Sentinel case must be opened with category `ANCHOR_SLO_BREACH`. Sovereign obligation: write SLO requires
`anchor_tx_id` within 90 seconds.

(2) `min_peer_score=0.18` is below the eviction threshold of 0.20. The `EvictionPolicy` service should
have placed the peer with this score in WATCH or PENDING eviction state. If no eviction vote has been
cast for this peer, the engineer must investigate and initiate the eviction procedure. Sovereign
obligation: `EvictionPolicy` must fire on any peer score below `eviction_score=0.20`.

---

### C-02: Sentinel Case Record Inspection (5 marks)

The following Sentinel case record is presented for inspection:

```json
{
  "case_id": "SNT-2026-04-29-00042",
  "category": "CIRCUIT_BREAKER_OPEN",
  "corridor_ref": "corridor:prod:mesh-transport-e",
  "peer_handle": "peer-transport-07",
  "correlation_ref": "",
  "opened_at": "2026-04-29T09:15:00Z",
  "closed_at": "2026-04-29T09:12:00Z",
  "status": "CLOSED",
  "anchor_tx_id": "kc:tx:a1b2c3d4e5f6"
}
```

Identify all non-compliances and state the evidence implication of each.

**Model answer.** Two non-compliances are present.

(1) `correlation_ref` is empty. Every Sentinel case must carry a correlation ID linking it to the
operation that triggered it. An empty `correlation_ref` makes it impossible to reconstruct the evidence
chain from the circuit-breaker OPEN event to the Sentinel case to the resolution record. Evidence
implication: this case cannot be cited in a regulator submission or Board investigation without a
manually reconstructed correlation chain.

(2) `closed_at` (09:12:00Z) is 3 minutes before `opened_at` (09:15:00Z). A Sentinel case cannot be
closed before it is opened. This is a data integrity violation that indicates either a system clock
error, a data mutation after the fact, or a Bond infraction. Evidence implication: the entire record
is unreliable and the Sovereign Auditor must be notified immediately. The record must be quarantined
pending investigation.

---

### C-03: Gossip Rate-Limiter Configuration Inspection (5 marks)

The following ConfigMap is presented for inspection:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: gossip-config
  namespace: korenet-prod
data:
  GOSSIP_RATE_LIMIT_PER_PEER: "500"
  GOSSIP_RATE_LIMIT_GLOBAL: "10000"
  GOSSIP_FACTOR: "6"
  MESSAGE_TTL_SECONDS: "300"
  GOSSIP_RETRANSMISSION: "3"
  MAX_IHAVE_LENGTH: "5000"
```

Identify all values that deviate from sovereign defaults, state the pillar each deviation affects, and
recommend the corrective action.

**Model answer.** Two values deviate from sovereign defaults.

(1) `GOSSIP_FACTOR=6` deviates from the sovereign default of 3. A gossip factor of 6 doubles the
fanout per gossip cycle, which violates the anti-amplification principle of the Gossip discipline pillar.
A message would be forwarded to twice as many peers as intended, increasing bandwidth consumption and
amplification attack surface. Corrective action: reduce to `GOSSIP_FACTOR=3` immediately; open a
Sentinel case for configuration drift; anchor the change record within SLO.

(2) `MESSAGE_TTL_SECONDS=300` deviates from the sovereign default of 120 seconds. A TTL of 300 seconds
allows stale messages to circulate in the mesh for 2.5 times longer than permitted, which can cause
duplicate processing and corrupted peer-state decisions. This also violates the Gossip discipline pillar.
Corrective action: restore `MESSAGE_TTL_SECONDS=120`; restart the deployment; open a Sentinel case for
configuration drift; anchor the change record within SLO.


## Section D — Doctrinal Essay (15 marks)

Answer ONE of the following two questions.

**D-01.** The Bond of Honour absolute applies to every engineering act on the sovereign corridor.
Discuss, with reference to named subsystems and sovereign standards, how the Bond applies to three
specific engineering duties that the `KN-E-DLT-MT` Engineer performs regularly. For each duty, identify
the subsystem involved, the evidence artefact the duty produces, and the consequence if the duty is
performed in a manner that violates the Bond.

**D-02.** The sovereign doctrine states that "evidence must survive Board, regulator, and sovereign-auditor
scrutiny". Analyse the design of the transport evidence chain — from correlation-ID generation through
KoreChain anchoring to MeshForensicsKit reconstruction — and evaluate whether the chain is sufficient
to satisfy this standard. Identify one potential weak point in the chain and propose a technically
specific mitigation.

**Marking guidance for D-01 (15 marks).**

| Criterion | Marks |
|---|---|
| Clear identification of three specific engineering duties | 3 |
| Named subsystem for each duty | 3 |
| Evidence artefact described for each duty | 3 |
| Bond consequence described for each duty | 3 |
| Coherence, precision, and sovereign doctrinal framing | 3 |

**Marking guidance for D-02 (15 marks).**

| Criterion | Marks |
|---|---|
| Accurate description of each chain component (correlation ID, anchoring, forensics) | 5 |
| Reasoned evaluation of chain sufficiency | 4 |
| Identification of one specific weak point with technical justification | 3 |
| Technically specific and feasible mitigation | 3 |
"""

# ─────────────────────────────────────────────────────────────────────────────
# 05-case-scenarios.md
# ─────────────────────────────────────────────────────────────────────────────
lab05 = r"""# KoreChain-DLT — Mesh & Transport — Engineer (KN-E-DLT-MT) — Case Scenarios

## 1. Purpose

This document contains 20 case scenarios for the KoreChain-DLT Mesh & Transport Engineer credential
(`KN-E-DLT-MT`, reference `KN-CM-DLT-MT-E-001`). Cases C-01 through C-10 are active examination cases
used in panel assessment and practical interviews. Cases C-11 through C-20 are self-study cases for
candidates preparing for the credential.

Each case is structured as: Scenario, Engineering Brief, Regulatory Context, Model Defence, Panel
Questions, and Rubric. The rubric awards up to 15 marks per case. The Bond of Honour absolute applies
throughout all case work.


## 2. Active Cases (C-01 to C-10)

### C-01: GossipProtocol Amplification Incident

**Scenario.** During a routine shift, `MeshTelemetry` reports a 400% spike in `mesh_gossip_fanout` over
30 minutes. The `GossipProtocol` gossip factor has been doubled to 6 by an untested configuration push.

**Engineering Brief.** The candidate is a KN-E-DLT-MT Engineer on the corridor. The incident has already
been detected. The candidate must triage the root cause, restore the sovereign default, produce a complete
evidence chain, and present their decisions to the panel.

**Regulatory Context.** RFC 9000 (QUIC — anti-amplification), sovereign Gossip discipline pillar, Bond of
Honour absolute (configuration drift is a Bond matter).

**Model Defence.** The candidate confirms the gossip factor deviation from the ConfigMap history. They
immediately restore `GOSSIP_FACTOR=3`, restart the deployment, and open a Sentinel case for
`BOND_CONFIGURATION_DRIFT`. They run the integration test suite to confirm the gossip protocol is behaving
correctly. They produce an anchor-gap report to confirm no records were lost during the amplification spike.
They document the incident timeline with correlation IDs and submit it to the Sovereign Auditor.

**Panel Questions.**

1. How did you determine that the gossip factor was the root cause and not a network event?
2. What evidence artefact proves the configuration was restored to sovereign default?
3. If the amplification had caused a cascade of anchor SLO breaches, how would your response differ?
4. What Bond obligation was triggered by the configuration drift?

**Rubric.**

| Criterion | Marks |
|---|---|
| Root cause correctly identified with supporting artefact | 4 |
| Configuration restored with anchor confirmation | 3 |
| Sentinel case opened with correct category and correlation ID | 3 |
| Integration test suite run and results anchored | 3 |
| Bond obligation correctly identified | 2 |

---

### C-02: Dead-Letter Queue Depth Exceeding Alert Threshold

**Scenario.** The `mesh_dlq_depth` metric exceeds 120 messages over 2 hours. Investigation reveals that
a routing table refresh failed silently due to a network partition that lasted 8 minutes.

**Engineering Brief.** The candidate must triage the DLQ, identify messages suitable for re-injection,
identify messages that require Sovereign Auditor approval, and produce a complete evidence chain for the
DLQ disposition.

**Regulatory Context.** Bond of Honour absolute (no DLQ purge without export); sovereign retention
(7 years); Gossip discipline pillar.

**Model Defence.** The candidate lists all 120 DLQ messages and categorises them by `failure_reason`.
Messages with `failure_reason="routing_table_stale"` are re-injectable after the route table is refreshed.
Messages with `failure_reason="signature_invalid"` require Sovereign Auditor review before any action.
The candidate exports all 120 records before any action, opens a Sentinel case for each category,
re-injects the `routing_table_stale` messages with a Sentinel case reference, and escalates the
`signature_invalid` messages.

**Panel Questions.**

1. What export procedure must be completed before any DLQ message is purged or re-injected?
2. How do you distinguish between messages that can be re-injected and those that require escalation?
3. If a re-injected message fails again, what is the correct disposition?
4. What is the retention period for the DLQ export records?

**Rubric.**

| Criterion | Marks |
|---|---|
| All 120 messages exported before any action | 4 |
| Correct categorisation of re-injectable vs. escalation messages | 3 |
| Sentinel cases opened per category with correlation IDs | 3 |
| Re-injection procedure followed with anchor confirmation | 3 |
| Escalation procedure for `signature_invalid` messages correct | 2 |

---

### C-03: mTLS Handshake Failure After Certificate Expiry

**Scenario.** At 03:17 UTC, all new inbound connections to the `KoreBridge` transport node fail with
`certificate expired`. Investigation confirms the leaf certificate for `node-prod-07` expired 4 hours
earlier without an automated rotation.

**Engineering Brief.** The candidate must restore connectivity to the affected node, complete the
certificate rotation, run handshake tests, produce evidence artefacts, and explain the Bond consequence
of the expiry.

**Regulatory Context.** RFC 8446 (TLS 1.3); sovereign 30-day leaf certificate rotation mandate; Bond
of Honour absolute (expired certificate is a Bond matter).

**Model Defence.** The candidate opens a Sentinel case immediately with category `CERT_EXPIRED_BOND_MATTER`.
They generate a new CSR for `node-prod-07`, sign it, verify the chain, install the certificate, and
reload the trust store. They run handshake tests against three known peers and confirm all succeed.
They submit a post-rotation attestation record anchored within SLO. They provide a written incident
report to the Sovereign Auditor explaining why the rotation did not occur on schedule and what controls
have been added to prevent recurrence.

**Panel Questions.**

1. What Sentinel case category applies to an expired certificate and why is this a Bond matter?
2. What is the maximum certificate rotation interval mandated by sovereign doctrine?
3. How do you confirm that all transport nodes have the correct leaf certificate after a rotation?
4. What controls would prevent a recurrence of this expiry failure?

**Rubric.**

| Criterion | Marks |
|---|---|
| Sentinel case opened with correct category (`CERT_EXPIRED_BOND_MATTER`) | 3 |
| Certificate rotation procedure completed correctly | 4 |
| Handshake tests run against three peers with all `SUCCESS` | 3 |
| Post-rotation attestation anchored within SLO | 3 |
| Incident report submitted to Sovereign Auditor | 2 |

---

### C-04: Circuit-Breaker Silenced Without Sentinel Case

**Scenario.** During a post-incident review, it is discovered that an engineer silenced a circuit-breaker
OPEN alert 3 days ago without opening a Sentinel case. The silenced peer was carrying 15% of corridor
traffic. The peer is currently in CLOSED state.

**Engineering Brief.** The candidate is asked to reconstruct the evidence chain, assess the Bond
exposure, and describe the corrective actions required.

**Regulatory Context.** Bond of Honour absolute (silencing a circuit-breaker alarm without a Sentinel
case is explicitly prohibited); sovereign evidence standard.

**Model Defence.** The candidate uses the `MeshForensicsKit` to reconstruct the corridor state at the
time of the circuit-breaker event. They identify the 3-day window during which the circuit-breaker alert
was silenced and determine whether any evidence artefacts are missing from that window. They open a
retroactive Sentinel case documenting the gap, referencing the reconstructed forensic evidence. They
submit the case to the Sovereign Auditor with a Bond declaration acknowledging the infraction.

**Panel Questions.**

1. What sovereign obligation was violated by silencing the circuit-breaker without a Sentinel case?
2. How does the `MeshForensicsKit` help you reconstruct evidence for a 3-day-old event?
3. Is it possible to produce a compliant evidence chain for a retroactive Sentinel case? Explain.
4. What is the consequence for the engineer who silenced the alert?

**Rubric.**

| Criterion | Marks |
|---|---|
| Sovereign obligation correctly identified | 3 |
| MeshForensicsKit reconstruction used correctly | 4 |
| Retroactive Sentinel case opened with correct structure | 3 |
| Bond declaration submitted to Sovereign Auditor | 3 |
| Honest assessment of evidence completeness | 2 |

---

### C-05: Transport Latency P99 SLO Breach

**Scenario.** `MeshTelemetry` reports a P99 transport latency of 380 ms against a 200 ms SLO during a
peak traffic window. The KorePulse signal is GREEN. The gossip parameters are at sovereign defaults.

**Engineering Brief.** The candidate must identify the root cause using available profiling tools,
produce an SLO breach record within 15 minutes, and propose a fix.

**Regulatory Context.** Transport observability pillar; sovereign SLO (P99 200 ms); Bond of Honour
absolute (SLO breaches must be reported within 15 minutes).

**Model Defence.** The candidate opens an SLO breach record within 15 minutes using `korecli mesh-transport
profile latency`. They collect a pprof CPU profile from the `koremesh-peergraph` pod and identify the
hot function. They inspect the `PeerScoreRubric` scoring function for expensive operations and confirm
the `RouteTable` lookup latency. They propose a fix: pre-computing the scoring function output at
score-change time rather than at route-lookup time, and caching the result. They submit the SLO breach
record with anchor confirmation.

**Panel Questions.**

1. What is the maximum time allowed between detecting an SLO breach and opening a breach record?
2. How do you use pprof to identify the highest-latency code path?
3. If the fix cannot be deployed immediately, what interim measures reduce P99 latency?
4. Under what conditions would this SLO breach require escalation to the Sovereign Auditor?

**Rubric.**

| Criterion | Marks |
|---|---|
| SLO breach record opened within 15 minutes | 4 |
| Root cause identified using pprof | 3 |
| Fix proposal is technically specific and feasible | 3 |
| Breach record anchored within SLO | 3 |
| Escalation criteria correctly stated | 2 |

---

### C-06: NATTraversalKit STUN Binding Failure

**Scenario.** Three transport nodes report `STUN binding failure` in their logs. The TURN relay is
operational. The sovereign STUN server shows no errors. The nodes are in a new data centre that was
added to the corridor two days ago.

**Engineering Brief.** The candidate must diagnose the STUN failure, restore peer connectivity using
the TURN relay fallback, and produce an evidence chain for the incident.

**Regulatory Context.** NAT traversal pillar; NIST SP 800-77 Rev 1 (IPsec for TURN relay tunnels);
Transport observability pillar.

**Model Defence.** The candidate checks the UDP firewall rules on the new data centre nodes and
determines that UDP port 3478 (STUN) is blocked by a default-deny rule. They open a Sentinel case for
`NAT_TRAVERSAL_FAILURE`. They configure the nodes to use the TURN relay fallback while the firewall
is corrected. They run `korecli validators-transport nat-test` to confirm connectivity is restored. They
submit a post-remediation attestation and an anchor-gap report confirming no records were lost during
the STUN failure window.

**Panel Questions.**

1. What diagnostic command confirms that the STUN binding failure is a firewall issue?
2. What is the TURN relay fallback procedure in the `NATTraversalKit`?
3. What regulatory standard governs the IPsec tunnel used by the TURN relay?
4. What evidence artefacts must be produced before closing the Sentinel case?

**Rubric.**

| Criterion | Marks |
|---|---|
| STUN failure root cause identified correctly | 3 |
| TURN relay fallback configured correctly | 3 |
| Sentinel case opened and anchor-gap report produced | 3 |
| Post-remediation nat-test run and results anchored | 3 |
| Regulatory standard cited correctly | 3 |

---

### C-07: Correlation-ID Missing from Production Messages

**Scenario.** The `MeshForensicsKit` audit sweep reports 34 production records with an empty
`correlation_ref` field from the past 6 hours. These records are anchor-confirmed but not linkable
to any originating operation.

**Engineering Brief.** The candidate must explain the evidence gap, determine the source of the missing
correlation IDs, and propose both an immediate remediation and a preventive control.

**Regulatory Context.** Evidence must survive Board scrutiny (seventh pillar); sovereign correlation-ID
mandate; Bond of Honour absolute (evidence gaps are a Bond matter).

**Model Defence.** The candidate identifies that the records originate from the `RouteTable` update path,
which was patched 6 hours ago without a correlation-ID injection fix. The candidate opens a Sentinel case
for `EVIDENCE_GAP_CORRELATION_REF`. They manually assign correlation IDs to the 34 records using a
Board-authorised retroactive assignment procedure, anchoring each assignment with a signed rationale.
They patch the `RouteTable` update path to inject a correlation ID before the first write, deploy the
fix, and run the integration test suite to confirm coverage.

**Panel Questions.**

1. Can retroactive correlation ID assignment ever produce sovereign-grade evidence?
2. Where in the mesh router pipeline should the correlation ID be generated?
3. What is the MeshForensicsKit audit sweep frequency and what constitutes an evidence gap?
4. What is the Board procedure for authorising retroactive record corrections?

**Rubric.**

| Criterion | Marks |
|---|---|
| Root cause of missing correlation IDs identified | 3 |
| Sentinel case opened with correct category | 3 |
| Retroactive assignment procedure described correctly | 3 |
| Code fix proposed with correct injection point | 3 |
| Preventive control specified | 3 |

---

### C-08: EvictionPolicy Quorum Not Reached

**Scenario.** A peer with a score of 0.09 (well below the eviction threshold of 0.20) remains in WATCH
state for 4 hours because the eviction quorum cannot be reached. Investigation shows two of four
validators are unreachable due to a network partition.

**Engineering Brief.** The candidate must explain the quorum requirement, describe the actions available
to the engineer under partition, and produce an evidence chain for the delayed eviction.

**Regulatory Context.** Peer scoring and eviction pillar; Transport observability pillar; Bond of Honour
absolute (enforcing the eviction doctrine without falsifying quorum).

**Model Defence.** The candidate confirms the validator set is below quorum by running `korecli korechain
status`. They open a Sentinel case for `EVICTION_QUORUM_FAILURE`. They do not attempt to force the
eviction without quorum, as this would violate the deterministic quorum requirement. They disable the
affected peer's routes in the `RouteTable` as a temporary protective measure, pending quorum restoration.
They document the partition duration and the peer's continued presence in the mesh with its score in
the evidence record. They restore eviction when quorum returns and anchor the eviction record.

**Panel Questions.**

1. Why must the engineer not force an eviction without meeting the quorum requirement?
2. What protective measure can be taken against a low-score peer while waiting for quorum?
3. What is the maximum score below which the engineer should disable the peer's routes proactively?
4. How does the Bond of Honour absolute constrain the engineer's options during a quorum failure?

**Rubric.**

| Criterion | Marks |
|---|---|
| Quorum requirement correctly explained | 3 |
| Sentinel case opened for quorum failure | 3 |
| Route disabling used as protective measure without force-eviction | 4 |
| Bond constraint correctly applied | 3 |
| Eviction completed correctly when quorum restored | 2 |

---

### C-09: Span Coverage Gap Discovered During Audit

**Scenario.** A sovereign auditor identifies that 12 mesh hops from a 72-hour window have no associated
spans in the distributed trace. The hops are confirmed by `PeerGraph` records. The `MeshTelemetry`
service was restarted during that window due to an OOM kill.

**Engineering Brief.** The candidate must assess the evidence gap, explain its implications for the
sovereign evidence standard, and describe both corrective and preventive actions.

**Regulatory Context.** Evidence must survive Board scrutiny (seventh pillar); Transport observability
pillar; Bond of Honour absolute (untraced hops are evidence gaps).

**Model Defence.** The candidate opens a Sentinel case for `EVIDENCE_GAP_SPAN_COVERAGE`. They run the
`MeshForensicsKit` reconstruction for the 72-hour window to produce the full set of `PeerGraph` records
with their timestamps. Since the spans are permanently absent (the OTEL collector was also affected by
the OOM kill window), the candidate prepares a Board submission explaining the gap: the hop records exist
in the sovereign data model with `anchor_tx_id` confirmed, but span-level trace data is unavailable. The
candidate proposes: (1) increasing `MeshTelemetry` memory limits; (2) adding a persistent span buffer
to retain spans across restarts; (3) configuring OTEL collector with local disk buffering.

**Panel Questions.**

1. Are `PeerGraph` records sufficient to establish an evidence chain without span data?
2. What is the engineering mitigation that would have prevented the span loss on OOM kill?
3. How should the Board submission for this gap be structured?
4. What standard governs the completeness of the transport evidence chain?

**Rubric.**

| Criterion | Marks |
|---|---|
| Evidence gap assessed correctly with Board-submission framing | 4 |
| Sentinel case opened with correct category | 3 |
| MeshForensicsKit reconstruction used correctly | 3 |
| Technically specific preventive actions proposed | 3 |
| Honest assessment of remaining evidence quality | 2 |

---

### C-10: SLO Breach Unreported for 3 Hours

**Scenario.** During a retrospective, it is discovered that a P99 latency breach of 350 ms persisted for
3 hours without an SLO breach record being opened. The on-shift engineer believed the spike was transient
and did not report it.

**Engineering Brief.** The candidate must assess the Bond exposure from the unreported breach, reconstruct
the evidence for the breach window, and describe the corrective and preventive actions.

**Regulatory Context.** Bond of Honour absolute (SLO breaches must be reported within 15 minutes);
Transport observability pillar; sovereign evidence standard.

**Model Defence.** The candidate confirms from `MeshTelemetry` histograms that the breach was sustained
and not transient. They open a retroactive Sentinel case for `SLO_BREACH_UNREPORTED`. They run a
`MeshForensicsKit` reconstruction for the breach window to identify whether any anchor SLO secondary
breaches occurred. They submit a Bond declaration acknowledging the 3-hour reporting delay and provide
the root-cause analysis. They propose: (1) automated SLO breach alerting that opens a Sentinel case
without engineer action; (2) mandatory shift-handoff review of latency metrics.

**Panel Questions.**

1. What is the maximum reporting window for an SLO breach under sovereign doctrine?
2. Can a transient spike exempt an engineer from the reporting obligation?
3. What is the Bond consequence of a 3-hour reporting delay?
4. What automated control would have ensured the breach was reported on time?

**Rubric.**

| Criterion | Marks |
|---|---|
| Bond exposure assessed correctly | 3 |
| Retroactive Sentinel case opened with correct category | 3 |
| MeshForensicsKit reconstruction used to confirm breach window | 3 |
| Bond declaration submitted | 3 |
| Preventive controls technically specified | 3 |


## 3. Self-Study Cases (C-11 to C-20)

### C-11: QUIC Stream Exhaustion Under Peak Load

**Self-study prompt.** A `QuicMultiplexer` node reports `stream_limit_exceeded` during a peak traffic
window. All 1000 bidirectional streams are consumed by validator duty streams. Gossip fanout streams
are being dropped. Using the stream allocation table, propose a remediation that does not violate the
priority hierarchy.

---

### C-12: Intermediate CA Compromise Scenario

**Self-study prompt.** The Kore Nation Certificate Authority reports that an intermediate CA private key
has been compromised. All leaf certificates issued by that intermediate CA must be considered untrusted.
Describe the emergency certificate rotation procedure for all affected transport nodes, the evidence
artefacts required, and the Bond obligations.

---

### C-13: KorePulse Signal Integration Test Failure

**Self-study prompt.** The integration test suite reports a failure in the `IngressThrottle` test: the
throttle does not reduce global rate by 30% when the KorePulse signal transitions to AMBER. Identify
the likely root cause, describe the diagnostic steps, and propose a fix.

---

### C-14: Anchor Re-Queue After Extended Partition

**Self-study prompt.** A 45-minute network partition caused 87 records to accumulate `anchor_pending=true`.
After the partition resolves, the anchor service is healthy. Describe the re-queue procedure using
`MeshForensicsKit`, the evidence artefacts produced, and the criteria for confirming the re-queue is
complete.

---

### C-15: Retroactive PeerScoreRubric Calibration

**Self-study prompt.** The Board of Directors has approved a change to the `PeerScoreRubric` weights:
`w_latency=0.25`, `w_drop=0.40`, `w_honesty=0.35`. Describe the deployment procedure for this change,
including the evidence artefacts required, the integration tests to run, and the rollback condition.

---

### C-16: MeshForensicsKit Producing Inconsistent State

**Self-study prompt.** Two consecutive MeshForensicsKit reconstructions of the same timestamp return
different `PeerGraph` states. Identify the possible causes, describe the diagnostic steps, and explain
the evidence implications for a pending Board review.

---

### C-17: Gossip TTL Storm After Configuration Error

**Self-study prompt.** A ConfigMap error sets `MESSAGE_TTL_SECONDS=86400` (24 hours). After 2 hours,
the mesh is flooded with 24-hour-old duplicate gossip messages. Describe the remediation procedure,
the DLQ impact, and the Bond obligations.

---

### C-18: DDoSShield PoW Incorrectly Rejecting Legitimate Peers

**Self-study prompt.** During a RED KorePulse event, 40% of legitimate peers fail the proof-of-work
admission check. Investigation reveals that the affected peers have clock drift of 45 seconds. Describe
the diagnostic steps, the immediate mitigation, and the long-term NTP hardening required.

---

### C-19: SessionResumptionCache Causing Post-Eviction Reconnection

**Self-study prompt.** A peer that was evicted and quarantined successfully reconnects to the mesh 10
minutes after eviction using a cached session ticket from the `SessionResumptionCache`. Identify the
failure in the eviction pipeline, describe the correct behaviour, and propose the code fix.

---

### C-20: Board Evidence Bundle Missing Correlation Chain

**Self-study prompt.** A Board-requested evidence bundle for a transport incident is rejected by the
Sovereign Auditor because 6 of 42 artefacts lack a `correlation_ref` linking them to the root
operation. Describe the retroactive correction procedure, the Board authorisation required, and
the preventive control to ensure all future artefacts carry a `correlation_ref`.
"""

# ─────────────────────────────────────────────────────────────────────────────
# 06-instructor-guide.md
# ─────────────────────────────────────────────────────────────────────────────
lab06 = r"""# KoreChain-DLT — Mesh & Transport — Engineer (KN-E-DLT-MT) — Instructor Guide

## 1. Faculty Entitlements

| Role | Access | Assessment Authority | Escalation Authority |
|---|---|---|---|
| Lead Faculty | Full module access; all five artefact packs; rubric calibration authority | Final mark; can override Examiner | Refers Bond matters to Sovereign Auditor |
| Examiner | Section A–D marking; lab rubric marking; case panel assessment | Provisional mark; requires Lead Faculty countersignature | Reports Bond suspicions to Lead Faculty |
| Lab Supervisor | Lab session oversight; pre-flight checklist verification | Lab marks provisional | Reports technical failures to Lead Faculty |
| External Moderator | Blind moderation of 20% sample; rubric calibration review | Advisory; recommends re-mark | Reports systemic concerns to Sovereign Auditor |
| Sovereign Auditor | Full access to all evidence artefacts; can inspect production corridor | No assessment authority | Directly to Board of Examiners |

All faculty entitlements are maintained in the Kore Nation Registrar. Entitlements that have lapsed are
not renewed without a fresh application to the Registrar. No faculty member may assess their own
candidate group or assess a candidate with whom they have a declared conflict of interest.


## 2. Ten-Week Delivery Calendar

### Week 1: Sovereign Foundations and Doctrinal Framing

**Delivery focus.** Faculty introduce the seven sovereign pillars and the doctrinal context for the
Engineer tier. The session distinguishes the Engineer's construction and deployment obligations from the
Practitioner's operational obligations. Candidates read Sections 1–3 of the handbook before the session.

**Detailed faculty notes.**
The opening session establishes the intellectual and doctrinal register for the entire credential. Faculty
must not permit candidates to treat the seven pillars as a list to memorise: each pillar must be grounded
in a named subsystem and a specific regulatory anchor. The Bond of Honour absolute must be presented as
a live operational obligation, not a ceremonial aspiration. Faculty should use the phrase "what would an
auditor see?" as a recurring framing device throughout the session to orient candidates toward evidence
thinking. The LICK cryptographic discipline section deserves particular attention in Week 1 because
candidates who do not understand the signing obligation will make systematic Bond errors in subsequent labs.
Faculty should assign the correlation-ID generation exercise from Section 3.5 as a take-home task due at
the start of Week 2.

**Candidate preparation.** Handbook Sections 1–3. Regulatory primers: RFC 5246, RFC 8446 overview.

**Assessment gate.** No formal assessment in Week 1. Faculty confirm candidate LICK key handles are
active before Week 2.

---

### Week 2: KoreMesh Deep-Dive — PeerGraph and PeerScoreRubric

**Delivery focus.** Detailed technical exploration of `PeerGraph`, `PeerScoreRubric`, and
`SessionResumptionCache`. Candidates implement the scoring function from the formula in the handbook.

**Detailed faculty notes.**
Week 2 is the first session where candidates encounter the production data model. Faculty must emphasise
that the `state_code` field is not a status label but a sovereign evidence marker: the state machine
transitions in Table 4.1.5 must be understood as irreversible evidence events. Candidates often conflate
the in-memory PeerGraph with the persisted data model; faculty should use a whiteboard walk-through to
show the separation between the live graph and the anchor-confirmed record. The `PeerScoreRubric`
implementation exercise should be done live in the session using the Go pattern in Section 4.1.6.
Faculty should inject intentional edge cases (latencyMs=0, honestyRate=0.0) and ask candidates to
reason about the scoring function's behaviour. The session should close with a discussion of why
deterministic scoring is a Bond obligation: if two validators reach different scores from the same
inputs, the eviction quorum will fail.

**Candidate preparation.** Handbook Section 4.1. Go specification review.

**Assessment gate.** Short written answer: implement and explain the `PeerScoreRubric.Score()` function.
Marked by Examiner. Maximum 10 marks.

---

### Week 3: KoreMesh Deep-Dive — RouteTable, TransportAttestation, and SessionResumptionCache

**Delivery focus.** RouteTable update mechanics, TransportAttestation 15-minute cadence, and
SessionResumptionCache lifecycle. Lab L-01 is previewed.

**Detailed faculty notes.**
The RouteTable is often the subsystem that candidates understand least well because it bridges the
peer-scoring and routing functions. Faculty must show explicitly how a score-change event propagates
to a route update and how the OpenTelemetry span links both. The `ROUTE_UPDATED` event attributes
(old and new peer handles) should be drilled: candidates must be able to reconstruct a routing decision
from the span alone, without access to the live system. The TransportAttestation cadence must be
connected to the 15-minute KoreChain batch compaction window: candidates should understand why these
two cadences are co-aligned. The `SessionResumptionCache` cache-entry lifecycle table (Table 4.1.9)
is examination material: faculty should run a rapid-fire Q&A on which events trigger invalidation.
Lab L-01 (deploy KoreMesh PeerGraph) should be previewed with a live demonstration so candidates know
what a successful deployment looks like before their assessed session.

**Candidate preparation.** Handbook Sections 4.1.7–4.1.9. Lab runbook L-01 instructions.

**Assessment gate.** None this week. Candidates confirm lab environment is provisioned.

---

### Week 4: KoreChain.Validators Deep-Dive — GossipProtocol and EvictionPolicy

**Delivery focus.** GossipProtocol parameter table, anti-amplification implementation, and EvictionPolicy
state machine. Lab L-02 and L-04 introduced.

**Detailed faculty notes.**
The GossipProtocol parameter table (Table 4.2.5) is the most numerically dense section in the entire
handbook and faculty must ensure candidates can recall the sovereign defaults for all eight parameters
from memory before the examination. The anti-amplification implementation in Go (Section 4.2.5) should
be typed live in the session: candidates must see the token-bucket pattern implemented correctly before
attempting L-02. The EvictionPolicy state machine (Table 4.2.6) has five states and candidates frequently
confuse QUARANTINED and CLEARED; faculty should use a concrete scenario (peer comes back after quarantine
TTL expires) to walk through the transition from QUARANTINED to CLEARED. The quorum fraction of 0.67
must be linked to the KoreChain validator-set quorum requirement: both use the same two-thirds threshold
and for the same reason — a simple majority is insufficient to prevent a Byzantine fault. Lab L-04 (DLQ
triage) depends on L-02 having been completed and faculty must schedule accordingly.

**Candidate preparation.** Handbook Sections 4.2.5–4.2.6. Lab runbook L-02 and L-04.

**Assessment gate.** Lab L-02 (gossip rate parameters). Marked by Lab Supervisor. Maximum 15 marks.

---

### Week 5: KoreChain.Validators Deep-Dive — IngressThrottle, NATTraversalKit, MeshForensicsKit

**Delivery focus.** KorePulse signal levels and throttle actions, NAT traversal deployment, forensic
reconstruction. Lab L-05 and AX-01 introduced.

**Detailed faculty notes.**
The IngressThrottle section contains the most operationally consequential content in the module: a
candidate who cannot respond correctly to a CRITICAL KorePulse signal within 90 seconds will cause a
sovereign evidence gap in production. Faculty must run a timed simulation in this session: candidates
have 90 seconds to execute the full CRITICAL response procedure from the handbook (Section 11.2) from
a standing start. The NATTraversalKit section should be taught with a focus on the STUN/TURN failure
scenario from Case Scenario C-06: candidates should be able to diagnose a STUN binding failure from
log output alone. The MeshForensicsKit section is the foundation for Advanced Exercise AX-01 and
should be introduced with a live reconstruction demonstration. Faculty should emphasise that the
MeshForensicsKit is not a debugging tool — it is a sovereign evidence tool whose output is itself an
anchored artefact.

**Candidate preparation.** Handbook Sections 4.2.7–4.2.9. Lab runbook L-05 and AX-01.

**Assessment gate.** Lab L-04 (DLQ triage and re-injection). Marked by Lab Supervisor. Maximum 20 marks.

---

### Week 6: KoreBridge Deep-Dive — MTLSHandshake, MeshTelemetry, DDoSShield

**Delivery focus.** mTLS handshake record structure, certificate rotation procedure, telemetry
dimensions, DDoS proof-of-work. Lab L-07 introduced.

**Detailed faculty notes.**
The MTLSHandshake section is both technically dense and Bond-critical. Faculty must present the
handshake record structure (Table 4.3.5) as a forensic document, not just a connection log: every field
exists because a Board or regulator may ask for it. The certificate rotation procedure from Section 11.3
should be walked through step by step in the session and candidates should be asked to identify which
step is most likely to be missed under time pressure (typically the trust store reload). The
`MeshTelemetry` telemetry dimensions table must be taught as a monitoring contract: any metric that
goes dark is an evidence gap. The DDoSShield proof-of-work section should include a live demonstration
of the PoW calculation (Section 4.3.7 Go code) so candidates understand that the nonce computation is
done by the connecting peer, not the shield service. Lab L-07 (certificate rotation) requires a lab
environment with a pre-staged expired certificate; faculty must confirm with the Lab Supervisor that
the environment is staged before the session.

**Candidate preparation.** Handbook Sections 4.3.5–4.3.7. Lab runbook L-07.

**Assessment gate.** Lab L-05 (circuit-breaker OPEN and resolution). Marked by Lab Supervisor.
Maximum 20 marks.

---

### Week 7: KoreBridge Deep-Dive — QuicMultiplexer and CorridorSdn; Implementation Patterns

**Delivery focus.** QUIC stream allocation, CorridorSdn flow rules, mesh router pipeline, DLQ and
circuit-breaker implementation patterns. Labs L-06, L-08, L-09 introduced.

**Detailed faculty notes.**
The QuicMultiplexer stream allocation table (Table 4.3.8) is examination material for both Section A
and Section B. Faculty must ensure candidates can recall the stream ID ranges and their priority levels.
The CorridorSdn section is the least code-heavy section in the module and candidates sometimes
underestimate it: faculty should emphasise that SDN flow rule mismatches caused more corridor outages
in the past 18 months than any other single root cause. The implementation patterns section (Section 5)
is where Engineer-tier candidates are most likely to struggle: the mesh router pipeline (Section 5.1)
involves six sequential processing stages and candidates must be able to trace a message through all
six stages citing the component responsible for each. The DLQ state machine (Table 5.2) has four states
and the circuit-breaker state machine (Table 5.3) has three: candidates who conflate them will lose
marks in Section B. Lab L-06 (span coverage) and L-08 (latency profiling) can be run in parallel by
different lab groups.

**Candidate preparation.** Handbook Sections 4.3.8, 4.3.9, and Section 5. Lab runbook L-06, L-08, L-09.

**Assessment gate.** Lab L-06 (span coverage). Marked by Lab Supervisor. Maximum 15 marks.

---

### Week 8: Mock Examination and Rubric Review

**Delivery focus.** Full mock examination under timed conditions. Rubric review with candidates
immediately after.

**Detailed faculty notes.**
Week 8 is the single most important preparatory session in the ten-week programme. Faculty must run the
mock examination under strict conditions: candidates are timed, questions are not clarified, and the
Bond of Honour absolute is applied to examination conduct. The rubric review after the mock must be
conducted publicly: faculty read each model answer aloud and explain why marks are awarded as specified.
Candidates who scored below 50 on the mock should be offered a one-on-one review session with the
Examiner before the formal examination. Faculty should pay particular attention to Section C artefact
inspection questions: these are consistently the lowest-scoring section in formal examinations and
candidates who cannot identify non-compliances in a JSON record under timed pressure will fail the
credential even if their Section A and B scores are strong. The Section D essay marking must follow
the rubric precisely: no marks for assertions without named subsystem references.

**Candidate preparation.** All handbook sections. Case scenarios C-01 to C-10.

**Assessment gate.** Mock examination result. Not formally graded but reviewed with Lead Faculty.

---

### Week 9: Case Scenario Panel Rehearsal and Advanced Exercise Review

**Delivery focus.** Live panel rehearsal for Case Scenarios C-01 through C-05. Advanced exercises
AX-01, AX-02, AX-03 reviewed. Final lab sessions.

**Detailed faculty notes.**
The panel rehearsal is the practical complement to the mock examination. Faculty should run each
candidate through at least one case scenario as a live 15-minute panel session, with an Examiner
playing the role of the panel chair and two other candidates playing panel members. The candidate
presents their model defence and answers four panel questions. Faculty should score the session live
using the rubric and debrief the candidate immediately. Common failure modes in panel sessions include:
(1) citing the correct subsystem but the wrong pillar; (2) describing the correct evidence artefact but
omitting the `anchor_tx_id`; (3) correctly identifying a Bond matter but failing to state the specific
obligation violated; and (4) proposing a technically correct fix but omitting the preventive control.
Advanced exercises AX-01 (forensic reconstruction) and AX-02 (eviction scenario) must be completed
before the formal examination. AX-03 (evidence bundle) is graded as part of the lab component and
candidates who have not completed AX-03 are not eligible for the `distinction` grade.

**Candidate preparation.** Case scenarios C-01 to C-10. Lab runbook AX-01 to AX-03.

**Assessment gate.** Labs L-07, L-08, L-09, L-10 must all be completed and submitted before Week 9
session. Incomplete lab portfolios are referred to the Lead Faculty.

---

### Week 10: Final Examination and Evidence Bundle Submission

**Delivery focus.** Formal Section A–D examination. Lab evidence bundle submission. Credential decision.

**Detailed faculty notes.**
The formal examination is administered under the same conditions as the mock examination. The Sovereign
Auditor has observer access to the examination room. Candidates must submit their complete lab evidence
bundle (AX-03 output) before the examination begins; the bundle is verified by the Lab Supervisor and
the anchor-gap report is checked for zero gaps. Any candidate whose bundle contains an unresolved anchor
gap is referred to the Lead Faculty before the examination proceeds; the gap must be resolved and
anchored within 90 seconds or the candidate is deferred to the next examination cycle. After the
examination, the Lead Faculty and Examiner mark all four sections against the sovereign rubric and
produce a provisional mark sheet. The External Moderator reviews the 20% sample blind within 5 business
days. Final marks are released by the Registrar after moderation is complete. Candidates who achieve
a pass but not a distinction should be counselled on the specific sections where marks were lost and
offered a guided re-sit pathway.

**Candidate preparation.** All handbook sections, all case scenarios, all lab exercises.

**Assessment gate.** Formal examination (100 marks). Lab portfolio (marked throughout).


## 3. Assessment Preparation Notes

### 3.1 Common candidate errors and faculty guidance

**Section A errors.** Candidates frequently conflate the eviction threshold (0.20) with the warning
threshold (0.40). Faculty must drill both values explicitly in Week 4 and test recall in the Week 8 mock.
Candidates also frequently state the batch SLO (300 s) when asked for the write SLO (90 s) and vice
versa. A mnemonic: 90 seconds for a single anchor (single operation), 300 seconds for a batch (bulk).

**Section B errors.** In scenario questions, candidates describe actions but omit the evidence artefact.
The mark scheme awards marks separately for the action and the artefact. Faculty must teach candidates
to conclude every action statement with "...and anchor the resulting record within 90 seconds".

**Section C errors.** Artefact inspection questions are failed most often when candidates identify only
one non-compliance in a record that contains two. Faculty should train candidates to systematically
check: (1) is `anchor_tx_id` present and non-empty?; (2) is `correlation_ref` present and non-empty?;
(3) are all state code transitions valid?; (4) are timestamps logically consistent?; (5) are all
sovereign default values respected?

**Section D errors.** Essay questions are failed when candidates write in general terms without citing
named subsystems. The rubric awards three marks for "named subsystem for each duty": a candidate who
writes "the transport service" instead of "the `TransportAttestation` service" will receive zero for
that criterion.

### 3.2 Rubric calibration procedure

The Lead Faculty and Examiner must calibrate the rubric at the start of each examination cycle using
three anonymised reference responses: one pass, one distinction, and one fail. The calibration session
takes 30 minutes. Both markers must independently mark the three responses and agree on scores within
±2 marks per section before the formal examination is marked. If markers are more than 2 marks apart
on any section, the Lead Faculty adjudicates using the model answers in the handbook.

### 3.3 Escalation paths

| Situation | Initial escalation | Secondary escalation |
|---|---|---|
| Suspected Bond infraction during examination | Invigilator suspends examination; notifies Lead Faculty | Lead Faculty notifies Sovereign Auditor |
| Candidate is unable to access LICK key during lab | Lab Supervisor grants a 30-minute emergency extension | If unresolved, deferred to next cycle |
| Marker disagreement > 2 marks after calibration | Lead Faculty adjudicates | Sovereign Auditor if systemic bias suspected |
| Evidence bundle anchor gap not resolved in time | Lead Faculty defers candidate | Candidate re-sits lab component next cycle |
| External Moderator recommends systemic re-mark | Lead Faculty reviews full cohort | Sovereign Auditor and Board of Examiners notified |
| Candidate appeals provisional mark | Examiner reviews with Lead Faculty within 5 days | Formal appeal to Registrar within 14 days |

### 3.4 Retention of assessment materials

All assessment materials are retained according to the sovereign retention schedule: working submissions
for 24 months, moderation bundles for 7 years, appeal or honour matters until the process is closed.
Faculty must not destroy assessment materials without written authorisation from the Registrar. Digital
artefacts (lab evidence bundles, signed attestations) are anchored to KoreChain and retained with the
same `anchor_tx_id` discipline as production evidence.
"""

files = {
    "03-lab-runbook.md": lab03,
    "04-mock-exam.md": lab04,
    "05-case-scenarios.md": lab05,
    "06-instructor-guide.md": lab06,
}

for fname, content in files.items():
    path = os.path.join(BASE, fname)
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)
    lines = content.count("\n") + 1
    print(f"Written: {lines} lines to {fname}")
