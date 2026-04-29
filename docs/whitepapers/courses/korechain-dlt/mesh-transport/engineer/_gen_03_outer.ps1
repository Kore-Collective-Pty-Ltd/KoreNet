$p = "C:\Code\KoreNet\KoreNet\docs\whitepapers\courses\korechain-dlt\mesh-transport\engineer\_gen_03.ps1"
$c = @'
$p2 = "C:\Code\KoreNet\KoreNet\docs\whitepapers\courses\korechain-dlt\mesh-transport\engineer\03-lab-runbook.md"
$content = @'
# KoreChain-DLT — Mesh & Transport — Engineer (KN-E-DLT-MT) — Lab Runbook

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

**Duration.** 25 minutes.

**Marks.** 20 marks (see rubric §12.1).

**Instructions.**

Step 1: Confirm the target namespace exists and the service account has the required RBAC.

```bash
kubectl get namespace korenet-sandbox
kubectl get serviceaccount koremesh-sa --namespace korenet-sandbox
kubectl get rolebinding koremesh-peergraph-rb --namespace korenet-sandbox -o yaml
```

Step 2: Apply the deployment manifest.

```bash
kubectl apply -f manifests/korenet/koremesh-peergraph-deployment.yaml \
  --namespace korenet-sandbox

kubectl rollout status deployment/koremesh-peergraph \
  --namespace korenet-sandbox --timeout=300s
```

Step 3: Verify the pod is running and confirm the container image matches the approved image digest.

```bash
kubectl get pods -l app=koremesh-peergraph --namespace korenet-sandbox
kubectl get deployment koremesh-peergraph --namespace korenet-sandbox \
  -o jsonpath='{.spec.template.spec.containers[0].image}'
```

Step 4: Confirm the service registers in the PeerGraph (wait up to 30 s for peer discovery).

```bash
korecli mesh-transport status \
  --module koremesh --component peergraph \
  --corridor $CORRIDOR_REF --persona $ENGINEER_PERSONA
```

Step 5: Confirm the first anchor record is created and the `anchor_tx_id` is returned within 90 s.

```bash
korecli mesh-transport anchor verify \
  --module koremesh --component peergraph \
  --corridor $CORRIDOR_REF --slo-seconds 90
```

Step 6: Run the post-deploy attestation and export the signed artefact.

```bash
korecli mesh-transport attest \
  --corridor $CORRIDOR_REF \
  --module koremesh --component peergraph \
  --persona $ENGINEER_PERSONA --lick-key $LICK_KEY_HANDLE \
  --session-corr $SESSION_CORR \
  --out ./lab-output/L01-attestation.json
```

**Acceptance criteria.** `rollout status` reports `successfully rolled out`; `anchor verify` reports
`SLO met`; attestation file is present and contains a valid `anchor_tx_id`. All three criteria must be
met for full marks.


### L-02: Configure Gossip Rate Parameters

**Objective.** Configure the `GossipProtocol` rate parameters in the sandbox and demonstrate that the
updated configuration takes effect, including that the anti-amplification limiter rejects test messages
exceeding the per-peer rate.

**Duration.** 20 minutes.

**Marks.** 15 marks (see rubric §12.2).

**Instructions.**

Step 1: Inspect the current gossip configuration.

```bash
kubectl get configmap gossip-config --namespace korenet-sandbox -o yaml \
  | tee ./lab-output/L02-gossip-config-before.yaml
```

Step 2: Update the `rate_limit_per_peer` to 300 msgs/s (from the sovereign default of 500) for this
exercise and apply the updated ConfigMap.

```bash
kubectl create configmap gossip-config \
  --from-literal=GOSSIP_RATE_LIMIT_PER_PEER=300 \
  --from-literal=GOSSIP_RATE_LIMIT_GLOBAL=10000 \
  --from-literal=GOSSIP_FACTOR=3 \
  --from-literal=MESSAGE_TTL_SECONDS=120 \
  --namespace korenet-sandbox \
  --dry-run=client -o yaml | kubectl apply -f -
```

Step 3: Restart the `korechain-validators-transport` deployment to pick up the new config.

```bash
kubectl rollout restart deployment/korechain-validators-transport \
  --namespace korenet-sandbox
kubectl rollout status deployment/korechain-validators-transport \
  --namespace korenet-sandbox --timeout=300s
```

Step 4: Send a burst of 400 test messages per second from the gossip test harness and observe that
messages 301–400 are rejected at the rate limiter.

```bash
korecli validators-transport gossip test-burst \
  --corridor $CORRIDOR_REF --rate 400 --duration 10 \
  --persona $ENGINEER_PERSONA \
  --out ./lab-output/L02-burst-result.json
```

Step 5: Confirm the burst result shows exactly 300 msgs/s accepted and 100 msgs/s rejected.

```bash
jq '.accepted_per_second, .rejected_per_second' ./lab-output/L02-burst-result.json
```

Step 6: Restore the sovereign default rate (500 msgs/s) and confirm the restoration is anchored.

```bash
kubectl create configmap gossip-config \
  --from-literal=GOSSIP_RATE_LIMIT_PER_PEER=500 \
  --namespace korenet-sandbox \
  --dry-run=client -o yaml | kubectl apply -f -

kubectl rollout restart deployment/korechain-validators-transport \
  --namespace korenet-sandbox

korecli mesh-transport anchor verify \
  --module korechain-validators-transport --corridor $CORRIDOR_REF --slo-seconds 90
```

**Acceptance criteria.** Burst result file shows `accepted_per_second=300` and `rejected_per_second=100`
(± 5%); sovereign default is restored and anchored within SLO.


### L-03: Implement and Sign a Transport Attestation

**Objective.** Run the `TransportAttestation` service manually, sign the attestation record with your LICK
key, submit it for anchoring, and verify the anchor is confirmed within the write SLO.

**Duration.** 20 minutes.

**Marks.** 15 marks (see rubric §12.3).

**Instructions.**

Step 1: Check the attestation service readiness.

```bash
korecli mesh-transport attest status \
  --corridor $CORRIDOR_REF
```

Step 2: Trigger a manual attestation run.

```bash
korecli mesh-transport attest run \
  --corridor $CORRIDOR_REF \
  --persona $ENGINEER_PERSONA \
  --lick-key $LICK_KEY_HANDLE \
  --session-corr $SESSION_CORR \
  --out ./lab-output/L03-attestation-raw.json
```

Step 3: Inspect the attestation record and confirm all required fields are present.

```bash
jq '{attestation_id, corridor_ref, peer_count, min_peer_score, avg_peer_score,
     anchor_slo_breach_count, attested_at}' \
  ./lab-output/L03-attestation-raw.json
```

Step 4: Submit the attestation for anchoring and poll until confirmed.

```bash
korecli mesh-transport anchor submit \
  --attestation-file ./lab-output/L03-attestation-raw.json \
  --persona $ENGINEER_PERSONA \
  --lick-key $LICK_KEY_HANDLE \
  --slo-seconds 90 \
  --out ./lab-output/L03-anchored-attestation.json
```

Step 5: Verify the `anchor_tx_id` field is populated in the output.

```bash
jq '.anchor_tx_id' ./lab-output/L03-anchored-attestation.json
```

**Acceptance criteria.** Anchored attestation file is present; `anchor_tx_id` is a non-empty string;
anchor was confirmed within 90 seconds (SLO met).


### L-04: Triage and Re-Inject a Dead-Letter Queue Message

**Objective.** Inspect the sandbox DLQ, identify a message with a correctable routing failure, export
the message record, re-inject it with the corrected route, and confirm the re-injection is anchored.

**Duration.** 25 minutes.

**Marks.** 20 marks (see rubric §12.4).

**Instructions.**

Step 1: Seed the DLQ with a test message (the examiner inserts three test messages before the exercise).
Confirm the DLQ has at least three messages.

```bash
korecli mesh-transport dlq list \
  --corridor $CORRIDOR_REF \
  --out ./lab-output/L04-dlq-list.json

jq '.messages | length' ./lab-output/L04-dlq-list.json
```

Step 2: Identify the test message with `failure_reason="routing_table_stale"`.

```bash
jq '.messages[] | select(.failure_reason == "routing_table_stale")' \
  ./lab-output/L04-dlq-list.json
```

Step 3: Export the full message record with `anchor_tx_id` intact.

```bash
export DLQ_MSG_ID=$(jq -r '.messages[] | select(.failure_reason == "routing_table_stale") | .message_id' \
  ./lab-output/L04-dlq-list.json)

korecli mesh-transport dlq export \
  --corridor $CORRIDOR_REF \
  --message-id $DLQ_MSG_ID \
  --out ./lab-output/L04-dlq-export-$DLQ_MSG_ID.json
```

Step 4: Force a RouteTable refresh to resolve the stale routing issue.

```bash
korecli mesh-transport route-table refresh \
  --corridor $CORRIDOR_REF \
  --persona $ENGINEER_PERSONA \
  --lick-key $LICK_KEY_HANDLE
```

Step 5: Re-inject the message with a Sentinel case reference.

```bash
korecli sentinel open \
  --corridor $CORRIDOR_REF \
  --category DLQ_REINJECT \
  --persona $ENGINEER_PERSONA \
  --out ./lab-output/L04-sentinel-case.json

export SENTINEL_CASE_ID=$(jq -r '.case_id' ./lab-output/L04-sentinel-case.json)

korecli mesh-transport dlq reinject \
  --corridor $CORRIDOR_REF \
  --message-id $DLQ_MSG_ID \
  --persona $ENGINEER_PERSONA \
  --lick-key $LICK_KEY_HANDLE \
  --reason "RouteTable refreshed; stale route corrected; ref: $SENTINEL_CASE_ID" \
  --out ./lab-output/L04-reinject-result.json
```

Step 6: Confirm the re-injected message is anchored and close the Sentinel case.

```bash
korecli mesh-transport anchor verify \
  --correlation $(jq -r '.correlation_ref' ./lab-output/L04-reinject-result.json) \
  --slo-seconds 90

korecli sentinel close \
  --case-id $SENTINEL_CASE_ID \
  --resolution "Re-injection successful; anchor confirmed." \
  --persona $ENGINEER_PERSONA
```

**Acceptance criteria.** Export file is present with `anchor_tx_id`; re-injection result shows
`status=SUCCESS`; Sentinel case is opened and closed; re-injection record is anchored within SLO.


### L-05: Trigger and Resolve a Circuit-Breaker OPEN Event

**Objective.** Use the failure injection harness to force a peer into the circuit-breaker OPEN state,
observe the Sentinel case is automatically opened, resolve the underlying issue, and confirm the
circuit breaker returns to CLOSED with the Sentinel case closed.

**Duration.** 25 minutes.

**Marks.** 20 marks (see rubric §12.5).

**Instructions.**

Step 1: Identify the test peer configured for failure injection.

```bash
korecli mesh-transport circuit-breaker list \
  --corridor $CORRIDOR_REF \
  --out ./lab-output/L05-cb-status-before.json
```

Step 2: Inject 5 consecutive transport failures for the test peer.

```bash
korecli validators-transport failure-inject \
  --corridor $CORRIDOR_REF \
  --peer-handle test-peer-inject-01 \
  --failure-count 5 \
  --failure-type CONNECTION_REFUSED

sleep 5

korecli mesh-transport circuit-breaker status \
  --corridor $CORRIDOR_REF \
  --peer-handle test-peer-inject-01 \
  --out ./lab-output/L05-cb-open-state.json
```

Step 3: Confirm the circuit breaker is OPEN and a Sentinel case has been automatically opened.

```bash
jq '.state' ./lab-output/L05-cb-open-state.json
korecli sentinel cases \
  --corridor $CORRIDOR_REF \
  --category CIRCUIT_BREAKER_OPEN \
  --status open
```

Step 4: Resolve the injected failure (restore the test peer connectivity).

```bash
korecli validators-transport failure-inject \
  --corridor $CORRIDOR_REF \
  --peer-handle test-peer-inject-01 \
  --restore

sleep 35
```

Step 5: Send a probe request to allow the circuit breaker to transition to HALF_OPEN and then CLOSED.

```bash
korecli mesh-transport circuit-breaker probe \
  --corridor $CORRIDOR_REF \
  --peer-handle test-peer-inject-01 \
  --count 3

korecli mesh-transport circuit-breaker status \
  --corridor $CORRIDOR_REF \
  --peer-handle test-peer-inject-01 \
  --out ./lab-output/L05-cb-closed-state.json
```

Step 6: Confirm the circuit breaker is CLOSED and close the Sentinel case with a resolution record.

```bash
jq '.state' ./lab-output/L05-cb-closed-state.json

export CB_CASE_ID=$(korecli sentinel cases \
  --corridor $CORRIDOR_REF --category CIRCUIT_BREAKER_OPEN --status closed \
  | jq -r '.[0].case_id')

korecli sentinel close \
  --case-id $CB_CASE_ID \
  --resolution "Failure injection resolved; circuit breaker returned to CLOSED after probe." \
  --persona $ENGINEER_PERSONA
```

**Acceptance criteria.** `L05-cb-open-state.json` shows `state=OPEN`; `L05-cb-closed-state.json`
shows `state=CLOSED`; Sentinel case is opened and closed with resolution record.


### L-06: Validate Span Coverage Across Two Mesh Hops

**Objective.** Send a test message through a two-hop mesh path and confirm that both hops produce
child spans linked to the root correlation ID. Identify any untraced hop and resolve it.

**Duration.** 25 minutes.

**Marks.** 15 marks (see rubric §12.6).

**Instructions.**

Step 1: Generate a root correlation ID for this exercise.

```bash
export L06_CORR=$(korecli corr new --corridor $CORRIDOR_REF)
echo "L06 correlation: $L06_CORR"
```

Step 2: Send a test message through the two-hop test path and capture the trace ID.

```bash
korecli mesh-transport test-message send \
  --corridor $CORRIDOR_REF \
  --hops 2 \
  --correlation $L06_CORR \
  --persona $ENGINEER_PERSONA \
  --out ./lab-output/L06-send-result.json
```

Step 3: Query the distributed trace in Jaeger for the root correlation ID.

```bash
kubectl port-forward svc/jaeger-query 16686:16686 --namespace korenet-obs &

curl -s "http://localhost:16686/api/traces?service=mesh-transport-router&tags=%7B%22kore.correlation_id%22%3A%22$L06_CORR%22%7D" \
  -o ./lab-output/L06-trace-result.json

kill %1
```

Step 4: Confirm two child spans exist for the root correlation ID and extract hop attributes.

```bash
jq '.data[0].spans | length' ./lab-output/L06-trace-result.json
jq '.data[0].spans[] | {operationName, "kore.hop_index": .tags[] | select(.key == "kore.hop_index") | .value}' \
  ./lab-output/L06-trace-result.json
```

Step 5: Run the MeshForensicsKit span coverage check and confirm zero untraced hops.

```bash
korecli forensics span-coverage-check \
  --corridor $CORRIDOR_REF \
  --correlation $L06_CORR \
  --expected-hops 2 \
  --out ./lab-output/L06-coverage-report.json
```

**Acceptance criteria.** Two child spans present; `span-coverage-check` reports `untraced_hops=0`;
both spans carry required attributes (`kore.correlation_id`, `kore.hop_index`, `kore.peer_src`,
`kore.peer_dst`).


### L-07: Execute a Leaf TLS Certificate Rotation

**Objective.** Rotate the leaf TLS certificate for the sandbox transport node, verify the new certificate
chain, reload the trust store, run handshake tests against three known peers, and confirm the rotation
record is anchored.

**Duration.** 25 minutes.

**Marks.** 15 marks (see rubric §12.7).

**Instructions.**

Step 1: Inspect the current leaf certificate and record its serial number and expiry.

```bash
korecli korebridge mtls inspect-cert \
  --node-id sandbox-node-01 \
  --corridor $CORRIDOR_REF \
  --out ./lab-output/L07-cert-before.json

jq '{serial, expiry, issuer}' ./lab-output/L07-cert-before.json
```

Step 2: Generate a new CSR.

```bash
korecli korebridge mtls new-csr \
  --node-id sandbox-node-01 \
  --corridor $CORRIDOR_REF \
  --out ./lab-output/L07-node-01.csr
```

Step 3: Submit the CSR and retrieve the signed certificate.

```bash
korecli korebridge mtls sign-csr \
  --csr ./lab-output/L07-node-01.csr \
  --persona $ENGINEER_PERSONA \
  --lick-key $LICK_KEY_HANDLE \
  --out ./lab-output/L07-node-01-cert.pem
```

Step 4: Verify the certificate chain.

```bash
korecli korebridge mtls verify-chain \
  --cert ./lab-output/L07-node-01-cert.pem \
  --root ./certs/kore-root-ca.pem
```

Step 5: Install the new certificate and reload the trust store.

```bash
korecli korebridge mtls install-cert \
  --node-id sandbox-node-01 \
  --cert ./lab-output/L07-node-01-cert.pem \
  --corridor $CORRIDOR_REF \
  --persona $ENGINEER_PERSONA \
  --lick-key $LICK_KEY_HANDLE

kubectl exec -n korenet-sandbox deploy/korebridge-mesh-transport -- \
  korebridged reload-trust-store
```

Step 6: Run handshake tests against three known peers.

```bash
korecli korebridge mtls handshake-test \
  --node-id sandbox-node-01 \
  --peer-handles "sandbox-peer-01,sandbox-peer-02,sandbox-peer-03" \
  --corridor $CORRIDOR_REF \
  --out ./lab-output/L07-handshake-test.json

jq '.results[] | {peer, handshake_status, duration_ms}' ./lab-output/L07-handshake-test.json
```

Step 7: Confirm the rotation record is anchored within SLO.

```bash
korecli mesh-transport anchor verify \
  --module korebridge --component mtls \
  --corridor $CORRIDOR_REF --slo-seconds 90
```

**Acceptance criteria.** Certificate chain verification passes; all three handshake tests show
`handshake_status=SUCCESS`; rotation record anchored within SLO; new certificate serial differs
from the original.


### L-08: Profile Transport Latency and Identify SLO Risk

**Objective.** Use the `MeshTelemetry` histogram metric and `pprof` CPU profiler to measure P99
latency against the 200 ms SLO threshold. Identify the component contributing most latency and
produce a written recommendation.

**Duration.** 20 minutes.

**Marks.** 15 marks (see rubric §12.8).

**Instructions.**

Step 1: Query the P99 latency histogram for the past 15 minutes.

```bash
korecli mesh-transport profile latency \
  --corridor $CORRIDOR_REF \
  --percentile 99 \
  --window 900 \
  --slo-ms 200 \
  --out ./lab-output/L08-latency-profile.json

jq '{p99_ms, slo_threshold_ms, slo_status, top_components}' ./lab-output/L08-latency-profile.json
```

Step 2: Collect a 30-second CPU profile from the `koremesh-peergraph` pod.

```bash
POD_NAME=$(kubectl get pods -n korenet-sandbox \
  -l app=koremesh-peergraph -o jsonpath='{.items[0].metadata.name}')

kubectl exec -n korenet-sandbox $POD_NAME -- \
  curl -s http://localhost:6060/debug/pprof/profile?seconds=30 \
  -o /tmp/cpu-L08.pprof

kubectl cp korenet-sandbox/$POD_NAME:/tmp/cpu-L08.pprof \
  ./lab-output/L08-cpu.pprof
```

Step 3: Convert the pprof to a text report.

```bash
go tool pprof -text ./lab-output/L08-cpu.pprof \
  > ./lab-output/L08-pprof-text.txt 2>&1 | head -30
```

Step 4: Write a latency recommendation document citing:
- P99 latency value.
- Component contributing the most CPU time.
- One code-level or configuration change to reduce latency.
- Whether an SLO breach record is required (yes if P99 > 200 ms).

```bash
cat > ./lab-output/L08-recommendation.txt << 'EOF'
L-08 Latency Recommendation
Candidate: $ENGINEER_PERSONA
Session correlation: $L06_CORR
--- fill in findings below ---
EOF
```

**Acceptance criteria.** Latency profile JSON present; pprof text report present;
recommendation document references P99 value and names the highest-CPU component.


### L-09: Run the Integration Test Suite Against the Sandbox Corridor

**Objective.** Execute the full integration test suite for the mesh transport layer against the sandbox
corridor, capture the test result, confirm all 100% of tests pass, and produce a signed evidence record.

**Duration.** 20 minutes.

**Marks.** 10 marks (see rubric §12.9).

**Instructions.**

Step 1: Run the integration test suite.

```bash
korecli mesh-transport test-suite run \
  --corridor $CORRIDOR_REF \
  --suite integration \
  --persona $ENGINEER_PERSONA \
  --session-corr $SESSION_CORR \
  --out ./lab-output/L09-integration-results.json
```

Step 2: Confirm pass rate.

```bash
jq '{total_tests, passed, failed, pass_rate_pct}' ./lab-output/L09-integration-results.json
```

Step 3: If any test fails, investigate the failure, resolve the issue, and re-run the failed test in
isolation before re-running the full suite.

```bash
FAILED_TEST=$(jq -r '.tests[] | select(.status == "FAIL") | .test_id' \
  ./lab-output/L09-integration-results.json | head -1)

korecli mesh-transport test-suite run-single \
  --corridor $CORRIDOR_REF --test-id $FAILED_TEST \
  --persona $ENGINEER_PERSONA \
  --out ./lab-output/L09-rerun-$FAILED_TEST.json
```

Step 4: Sign and anchor the final test result.

```bash
korecli mesh-transport lab sign-artefact \
  --input ./lab-output/L09-integration-results.json \
  --persona $ENGINEER_PERSONA \
  --lick-key $LICK_KEY_HANDLE \
  --out ./lab-output/L09-signed-results.json

korecli mesh-transport anchor submit \
  --artefact-file ./lab-output/L09-signed-results.json \
  --slo-seconds 90
```

**Acceptance criteria.** `pass_rate_pct=100`; signed results file present; `anchor_tx_id` populated.


### L-10: Execute the Full Deployment Automation Pipeline

**Objective.** Execute the sovereign deployment automation pipeline for a patch release of the
`koremesh-peergraph` service: pre-deployment attestation, rolling update, post-deployment attestation,
SLO validation, and automatic rollback scenario.

**Duration.** 30 minutes.

**Marks.** 20 marks (see rubric §12.10).

**Instructions.**

Step 1: Note the current image digest of the deployment.

```bash
kubectl get deployment koremesh-peergraph \
  --namespace korenet-sandbox \
  -o jsonpath='{.spec.template.spec.containers[0].image}'
```

Step 2: Run the pre-deployment attestation.

```bash
NEW_IMAGE=korecr.azurecr.io/korenet/koremesh-peergraph:lab-L10-$(date +%Y%m%d)

korecli mesh-transport pre-deploy-check \
  --corridor $CORRIDOR_REF \
  --target-image $NEW_IMAGE \
  --persona $ENGINEER_PERSONA \
  --out ./lab-output/L10-precheck.json
```

Step 3: Apply the rolling update.

```bash
kubectl set image deployment/koremesh-peergraph \
  koremesh-peergraph=$NEW_IMAGE \
  --namespace korenet-sandbox

kubectl rollout status deployment/koremesh-peergraph \
  --namespace korenet-sandbox --timeout=300s
```

Step 4: Run the post-deployment attestation.

```bash
korecli mesh-transport attest \
  --corridor $CORRIDOR_REF \
  --module koremesh --component peergraph \
  --persona $ENGINEER_PERSONA \
  --lick-key $LICK_KEY_HANDLE \
  --session-corr $SESSION_CORR \
  --out ./lab-output/L10-post-attestation.json
```

Step 5: Run the SLO validation. If it passes, record the result. If it fails (examiner injects a
deliberate latency spike), execute the rollback procedure.

```bash
korecli mesh-transport profile latency \
  --corridor $CORRIDOR_REF \
  --percentile 99 --window 300 --slo-ms 200 \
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
kubectl get deployment koremesh-peergraph \
  --namespace korenet-sandbox \
  -o jsonpath='{.spec.template.spec.containers[0].image}'

korecli mesh-transport anchor verify \
  --module koremesh --component peergraph \
  --corridor $CORRIDOR_REF --slo-seconds 90
```

**Acceptance criteria.** Pre-check passes; rollout completes; post-attestation present with
`anchor_tx_id`; SLO check result recorded; if rollback was triggered, rollback record is present.


## 4. Advanced Exercises

### AX-01: Reconstruct Mesh State from Forensic Records

**Objective.** Use the `MeshForensicsKit` to reconstruct the full mesh state at a specified timestamp
during the lab session, produce an anchor-gap report, and re-queue any gaps.

**Duration.** 20 minutes.

**Marks.** 15 marks.

**Instructions.**

Step 1: Record the timestamp 30 minutes before session start as the reconstruction target.

```bash
export RECON_TS=$(date -u -d '30 minutes ago' +%Y-%m-%dT%H:%M:%SZ 2>/dev/null || \
  python3 -c "from datetime import datetime, timedelta; print((datetime.utcnow()-timedelta(minutes=30)).strftime('%Y-%m-%dT%H:%M:%SZ'))")
echo "Reconstruction target: $RECON_TS"
```

Step 2: Run the forensic reconstruction.

```bash
korecli forensics reconstruct \
  --corridor $CORRIDOR_REF \
  --at $RECON_TS \
  --out ./lab-output/AX01-mesh-state.json
```

Step 3: Run the anchor-gap report for the same window.

```bash
korecli forensics anchor-gap-report \
  --corridor $CORRIDOR_REF \
  --out ./lab-output/AX01-anchor-gaps.json

jq '{total_gaps, oldest_gap_age_minutes}' ./lab-output/AX01-anchor-gaps.json
```

Step 4: If gaps are present, re-queue them.

```bash
korecli forensics requeue-anchors \
  --input ./lab-output/AX01-anchor-gaps.json \
  --persona $ENGINEER_PERSONA \
  --lick-key $LICK_KEY_HANDLE \
  --dry-run false \
  --out ./lab-output/AX01-requeue-result.json
```

**Acceptance criteria.** Reconstruction JSON present; anchor-gap report present; if gaps existed,
requeue result shows `requeued_count > 0`.


### AX-02: Implement a Custom Peer Eviction and Quarantine Scenario

**Objective.** Force a test peer into the EVICTED state through the quorum eviction mechanism, confirm
quarantine is applied, and demonstrate the cleared state after the quarantine TTL.

**Duration.** 25 minutes.

**Marks.** 15 marks.

**Instructions.**

Step 1: Deplete the score of the target test peer below the eviction threshold by injecting drop-rate
and latency events.

```bash
korecli validators-transport peer-score inject \
  --corridor $CORRIDOR_REF \
  --peer-handle test-peer-evict-01 \
  --drop-rate 0.90 --latency-ms 3000 --honesty-rate 0.10

korecli mesh-transport status \
  --module koremesh --component peerscoring \
  --peer-handle test-peer-evict-01 \
  --corridor $CORRIDOR_REF
```

Step 2: Trigger the eviction vote and confirm quorum.

```bash
korecli validators-transport eviction vote \
  --corridor $CORRIDOR_REF \
  --peer-handle test-peer-evict-01 \
  --persona $ENGINEER_PERSONA \
  --lick-key $LICK_KEY_HANDLE \
  --out ./lab-output/AX02-eviction-vote.json
```

Step 3: Confirm the peer state is EVICTED and QUARANTINED.

```bash
korecli validators-transport eviction status \
  --corridor $CORRIDOR_REF \
  --peer-handle test-peer-evict-01 \
  --out ./lab-output/AX02-eviction-status.json

jq '{state, quarantine_expires_at}' ./lab-output/AX02-eviction-status.json
```

Step 4: Confirm the `SessionResumptionCache` entry has been invalidated.

```bash
korecli mesh-transport session-cache inspect \
  --corridor $CORRIDOR_REF \
  --peer-handle test-peer-evict-01
```

Step 5: Anchor the eviction record and confirm SLO.

```bash
korecli mesh-transport anchor verify \
  --module korechain-validators-transport --component eviction \
  --corridor $CORRIDOR_REF --slo-seconds 90
```

**Acceptance criteria.** Eviction status shows `state=QUARANTINED`; session cache confirms
invalidation; eviction record anchored within SLO.


### AX-03: Produce a Sovereign Evidence Bundle for a Board Inspection

**Objective.** Compile a complete sovereign evidence bundle for the lab session, containing all signed
and anchored artefacts from L-01 through L-10, an anchor-gap-free report, and a signed cover attestation.

**Duration.** 20 minutes.

**Marks.** 10 marks.

**Instructions.**

Step 1: Collect all lab output artefact paths.

```bash
ls ./lab-output/*.json ./lab-output/*.pem ./lab-output/*.txt 2>/dev/null \
  > ./lab-output/AX03-artefact-list.txt

wc -l ./lab-output/AX03-artefact-list.txt
```

Step 2: Run the anchor-gap report to confirm zero gaps across the session.

```bash
korecli forensics anchor-gap-report \
  --corridor $CORRIDOR_REF \
  --out ./lab-output/AX03-final-gap-report.json

jq '.total_gaps' ./lab-output/AX03-final-gap-report.json
```

Step 3: Compile the evidence bundle.

```bash
korecli mesh-transport lab bundle \
  --artefact-list ./lab-output/AX03-artefact-list.txt \
  --session-corr $SESSION_CORR \
  --persona $ENGINEER_PERSONA \
  --lick-key $LICK_KEY_HANDLE \
  --out ./lab-output/AX03-evidence-bundle.zip
```

Step 4: Sign the cover attestation for the bundle.

```bash
korecli mesh-transport attest \
  --corridor $CORRIDOR_REF \
  --persona $ENGINEER_PERSONA \
  --lick-key $LICK_KEY_HANDLE \
  --session-corr $SESSION_CORR \
  --note "Final lab session evidence bundle cover attestation" \
  --out ./lab-output/AX03-cover-attestation.json

korecli mesh-transport anchor submit \
  --attestation-file ./lab-output/AX03-cover-attestation.json \
  --slo-seconds 90
```

**Acceptance criteria.** Bundle ZIP present; `total_gaps=0` in final gap report; cover attestation
present with `anchor_tx_id`; artefact list references at least 15 files.


## 5. Post-Session Wrap-Up

After completing the exercises and before leaving the session, the candidate must:

1. Run the final anchor-gap report and confirm zero gaps.
2. Confirm all Sentinel cases opened during the session are either closed or handed off with a note.
3. Export the full DLQ and confirm it contains no messages with `state_code=0` (QUEUED without triage).
4. Confirm the KorePulse signal has returned to GREEN.
5. Submit the session-close record:
   ```bash
   korecli mesh-transport lab session-close \
     --session-corr $SESSION_CORR \
     --corridor $CORRIDOR_REF \
     --persona $ENGINEER_PERSONA \
     --lick-key $LICK_KEY_HANDLE \
     --out ./lab-output/session-close.json
   ```
6. Upload all artefacts in `./lab-output/` to the sovereign evidence store:
   ```bash
   korecli mesh-transport lab upload-artefacts \
     --dir ./lab-output \
     --session-corr $SESSION_CORR \
     --persona $ENGINEER_PERSONA
   ```


## 12. Rubric

### 12.1 L-01: Deploy a KoreMesh PeerGraph Transport Node (20 marks)

| Criterion | Marks |
|---|---|
| `rollout status` reports `successfully rolled out` | 5 |
| Image digest matches approved manifest | 3 |
| PeerGraph registers at least 2 peers within 30 s | 4 |
| `anchor verify` reports SLO met (≤ 90 s) | 5 |
| Attestation file present with valid `anchor_tx_id` | 3 |

### 12.2 L-02: Configure Gossip Rate Parameters (15 marks)

| Criterion | Marks |
|---|---|
| ConfigMap applied correctly; rollout completes | 3 |
| Burst result shows `accepted_per_second=300 ± 5%` | 5 |
| Burst result shows `rejected_per_second=100 ± 5%` | 4 |
| Sovereign default restored and anchored within SLO | 3 |

### 12.3 L-03: Implement and Sign a Transport Attestation (15 marks)

| Criterion | Marks |
|---|---|
| Attestation record contains all required fields | 4 |
| LICK signature is valid | 3 |
| `anchor_tx_id` is populated in anchored file | 5 |
| Anchor confirmed within 90 s | 3 |

### 12.4 L-04: Triage and Re-Inject a Dead-Letter Queue Message (20 marks)

| Criterion | Marks |
|---|---|
| DLQ message correctly identified by `failure_reason` | 3 |
| Export file contains `anchor_tx_id` | 4 |
| RouteTable refreshed before re-injection | 3 |
| Sentinel case opened with correct category | 3 |
| Re-injection result shows `status=SUCCESS` | 4 |
| Sentinel case closed with resolution record | 3 |

### 12.5 L-05: Trigger and Resolve a Circuit-Breaker OPEN Event (20 marks)

| Criterion | Marks |
|---|---|
| `L05-cb-open-state.json` shows `state=OPEN` | 5 |
| Sentinel case opened with category `CIRCUIT_BREAKER_OPEN` | 4 |
| `L05-cb-closed-state.json` shows `state=CLOSED` | 5 |
| Sentinel case closed with resolution record | 3 |
| All state transitions anchored within SLO | 3 |

### 12.6 L-06: Validate Span Coverage Across Two Mesh Hops (15 marks)

| Criterion | Marks |
|---|---|
| Two child spans present in trace result | 5 |
| Both spans carry all required attributes | 5 |
| `span-coverage-check` reports `untraced_hops=0` | 5 |

### 12.7 L-07: Execute a Leaf TLS Certificate Rotation (15 marks)

| Criterion | Marks |
|---|---|
| Certificate chain verification passes | 3 |
| All three handshake tests show `handshake_status=SUCCESS` | 5 |
| New certificate serial differs from original | 2 |
| Rotation record anchored within SLO | 5 |

### 12.8 L-08: Profile Transport Latency and Identify SLO Risk (15 marks)

| Criterion | Marks |
|---|---|
| Latency profile JSON present with P99 value | 4 |
| pprof text report present | 3 |
| Recommendation names highest-CPU component | 4 |
| Recommendation states whether SLO breach record is required | 4 |

### 12.9 L-09: Run the Integration Test Suite (10 marks)

| Criterion | Marks |
|---|---|
| Suite executed against sandbox corridor | 2 |
| `pass_rate_pct=100` (or all failures resolved and re-run) | 5 |
| Signed results anchored within SLO | 3 |

### 12.10 L-10: Execute the Full Deployment Automation Pipeline (20 marks)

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
'@
Set-Content -Path $p2 -Value $content -Encoding UTF8
Write-Host "Written: $(($content -split "`n").Count) lines to $p2"
'@
Set-Content -Path $p -Value $c -Encoding UTF8
