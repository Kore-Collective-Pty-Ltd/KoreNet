# KoreChain-DLT — External Anchors — Engineer (KN-E-DLT-EA) — Lab Runbook

## 0. Runbook governance

This lab runbook is the authoritative practical-examination guide for candidates enrolled in the KoreChain-DLT External Anchors Engineer programme (`KN-E-DLT-EA`). The runbook governs sandbox-only execution against corridor `corridor:sandbox:external-anchors-e` using persona handle `persona:kn:sandbox:external-anchors:e:candidate-<NNN>`.

Completion of each exercise generates a signed evidence artefact in the candidate's sandbox evidence store. That store is inspected by the examiner as part of the practical-examination assessment. Exercises not generating a complete, LICK-signed evidence artefact receive zero marks. The candidate's Bond of Honour applies to every action taken under this runbook; fabrication of evidence artefacts constitutes a Bond violation and will be reported to Bond Court.

All exercises are time-bounded. The time budget for each exercise is stated in its header. Total runbook time budget is five hours. The candidate may attempt exercises in any order but must complete the pre-flight checklist before attempting any exercise.

Artefact naming convention: all candidate-generated artefacts must follow the pattern `<NNN>-<exercise-id>-<artefact-type>.<ext>`. For example: `042-L-03-evidence-package.json`.

---

## 1. Pre-flight Checklist

Complete all fifteen items before attempting any exercise. Each item must produce a documented pass result. Items that produce a documented fail must be escalated to the lab invigilator before proceeding.

| Item | Check | Pass Criterion |
|---|---|---|
| PF-01 | Sandbox environment reachable | `curl -s https://sandbox.external-anchors.kore.net/v1/health` returns HTTP 200 |
| PF-02 | Candidate persona enrolled | `GET /v1/external-anchors/korechain/status` with candidate headers returns HTTP 200 |
| PF-03 | LICK key installed and not expired | `kore-lick status --persona $PERSONA` returns `VALID` with at least 48 hours remaining |
| PF-04 | `AnchorWallet` sandbox key quorum healthy | `GET /v1/wallet/health` returns `{ "quorum": "healthy" }` |
| PF-05 | `FeeMarketOracle` responding on all three chains | `GET /v1/fee-oracle/status` returns entries for `bitcoin`, `ethereum`, `tron` all with `"stale": false` |
| PF-06 | Mock Bitcoin chain reachable | `curl -s http://mockchain-bitcoin:18443/` returns JSON from the mock node |
| PF-07 | Mock Ethereum chain reachable | `curl -s http://mockchain-ethereum:8545/` returns JSON from the mock node |
| PF-08 | Mock TRON chain reachable | `curl -s http://mockchain-tron:16667/` returns JSON from the mock node |
| PF-09 | `ExternalChainObserver` subscribed | `GET /v1/observer/status` returns `{ "subscribed": true }` for all three chains |
| PF-10 | Monitoring stack reachable | `curl -s https://obs.sandbox.external-anchors.kore.net/health` returns HTTP 200 |
| PF-11 | Sentinel API reachable | `GET /v1/sentinel/status` returns `{ "status": "READY" }` |
| PF-12 | Schema registry version confirmed | `GET /v1/schema-registry/external-anchor-payload/current` returns `{ "version": 3 }` |
| PF-13 | Rate-limit headroom adequate | `GET /v1/anchor-rate-limit/corridor:sandbox:external-anchors-e` returns `remaining >= 200` |
| PF-14 | Evidence store writable | `POST /v1/evidence/test-write` with a test payload returns HTTP 201 |
| PF-15 | Deployment pipeline credentials valid | `az acr login --name koreregistry.azurecr.io` succeeds without error |

Record the pass timestamp for each item in the pre-flight log. The pre-flight log must be submitted as artefact `<NNN>-preflight-log.json` before the lab session closes.

---

## 2. Exercise L-01 — ExternalAnchorPayload Construction and Submission

### 2.1 Objective

Construct a correctly formed `ExternalAnchorPayload` for a KoreChain block event, sign it with LICK at the floor (HMAC-SHA256), and submit it to the KoreChain anchor endpoint. Verify that the gateway returns HTTP 201 with a valid `korechain_id`.

### 2.2 Time budget

20 minutes.

### 2.3 Background

The `ExternalAnchorPayload` is the foundational data structure for the External Anchors corridor. A correctly formed payload carries a canonical Merkle root, the issuing corridor reference, the responsible persona reference, the schema version, and a valid LICK signature. The gateway validates all fields; an incorrectly formed payload will be rejected with `state_code=0`.

### 2.4 Procedure

**Step 1.** Retrieve a KoreChain block event from the sandbox event stream.

```bash
kore-event-stream pull --corridor $CORRIDOR --limit 1 --output L01-block-event.json
cat L01-block-event.json
```

Note the `block_root` and `block_timestamp` fields. These are the input to the payload constructor.

**Step 2.** Construct the `ExternalAnchorPayload` using the block event data.

```bash
kore-anchor payload construct \
  --block-root $(jq -r '.block_root' L01-block-event.json) \
  --corridor $CORRIDOR \
  --persona $PERSONA \
  --schema-version 3 \
  --output L01-payload-unsigned.json
cat L01-payload-unsigned.json
```

Verify that the following fields are present and non-empty: `root_hash`, `corridor_ref`, `persona_ref`, `schema_version`, `recorded_at`.

**Step 3.** Sign the payload with LICK at the floor (HMAC-SHA256).

```bash
kore-lick sign \
  --input L01-payload-unsigned.json \
  --persona $PERSONA \
  --algorithm HMAC-SHA256 \
  --output L01-payload-signed.json
jq '.lick_signature' L01-payload-signed.json
```

Verify that `lick_signature` is a non-empty string.

**Step 4.** Submit the signed payload to the anchor endpoint.

```bash
curl -s -X POST https://sandbox.external-anchors.kore.net/v1/external-anchors/korechain/anchor \
  -H "Authorization: LICK $(jq -r '.lick_signature' L01-payload-signed.json)" \
  -H "X-Kore-Corridor: $CORRIDOR" \
  -H "Content-Type: application/json" \
  -d @L01-payload-signed.json \
  | tee L01-submission-response.json
jq '.korechain_id, .state_code' L01-submission-response.json
```

**Pass criterion.** The response carries HTTP 201, `state_code=1` (ACCEPTED), and a non-null `korechain_id` UUIDv4.

**Step 5.** Retrieve the evidence record by the returned `korechain_id`.

```bash
KC_ID=$(jq -r '.korechain_id' L01-submission-response.json)
curl -s https://sandbox.external-anchors.kore.net/v1/external-anchors/korechain/evidence/$KC_ID \
  | tee L01-evidence-record.json
jq '.state_code, .anchor_pending' L01-evidence-record.json
```

### 2.5 Artefacts

Submit: `L01-block-event.json`, `L01-payload-unsigned.json`, `L01-payload-signed.json`, `L01-submission-response.json`, `L01-evidence-record.json`.

### 2.6 Marking

- Payload correctly formed (all required fields present, correct types): 4 marks.
- LICK signature present and verifiable: 3 marks.
- Gateway returns HTTP 201 with `state_code=1`: 3 marks.
- Evidence record retrievable with correct `korechain_id`: 2 marks.
- All artefacts submitted and named correctly: 3 marks.
- **Total: 15 marks.**

---

## 3. Exercise L-02 — Bitcoin Adapter Anchor Cycle

### 3.1 Objective

Submit an anchor transaction to the mock Bitcoin chain via the Bitcoin adapter, poll for `ConfirmationDepth`, and retrieve the complete evidence package.

### 3.2 Time budget

25 minutes.

### 3.3 Background

The Bitcoin adapter translates an `ExternalAnchorPayload` into a Bitcoin transaction with an `OP_RETURN` output carrying the serialised payload. The adapter queries the `FeeMarketOracle` for the current fee rate and submits the transaction to the mock Bitcoin node. The `ConfirmationDepth` enforcer polls the node until the required confirmation depth is reached.

### 3.4 Procedure

**Step 1.** Trigger a Bitcoin anchor from the `ExternalAnchorPayload` produced in L-01.

```bash
curl -s -X POST https://sandbox.external-anchors.kore.net/v1/external-anchors/bitcoin-adapter/anchor \
  -H "Authorization: LICK $(kore-lick token --persona $PERSONA)" \
  -H "X-Kore-Corridor: $CORRIDOR" \
  -H "Content-Type: application/json" \
  -d @L01-payload-signed.json \
  | tee L02-btc-submit-response.json
BTC_TXID=$(jq -r '.btc_txid' L02-btc-submit-response.json)
echo "Bitcoin TXID: $BTC_TXID"
```

**Step 2.** Query the fee rate that was used for the submission.

```bash
jq '.fee_sat_vbyte, .confirmation_depth_req' L02-btc-submit-response.json
```

Verify that `fee_sat_vbyte` is greater than zero and `confirmation_depth_req` is the sovereign-configured value.

**Step 3.** Mine blocks on the mock Bitcoin chain to satisfy the confirmation depth.

```bash
# Mine the required number of blocks on the mock chain
DEPTH=$(jq -r '.confirmation_depth_req' L02-btc-submit-response.json)
curl -s -X POST http://mockchain-bitcoin:18443/mine-blocks \
  -H "Content-Type: application/json" \
  -d "{\"count\": $DEPTH}" \
  | tee L02-btc-mine-response.json
```

**Step 4.** Poll the Bitcoin adapter for confirmation status.

```bash
BTC_ID=$(jq -r '.bitcoin_adapter_id' L02-btc-submit-response.json)
for i in 1 2 3; do
  curl -s https://sandbox.external-anchors.kore.net/v1/external-anchors/bitcoin-adapter/evidence/$BTC_ID \
    | tee L02-btc-poll-$i.json
  STATE=$(jq -r '.state_code' L02-btc-poll-$i.json)
  echo "Poll $i: state_code=$STATE"
  if [ "$STATE" = "3" ]; then break; fi
  sleep 5
done
```

**Pass criterion.** The final poll returns `state_code=3` (CONFIRMED) and `confirmation_count >= confirmation_depth_req`.

**Step 5.** Retrieve the evidence package.

```bash
curl -s https://sandbox.external-anchors.kore.net/v1/external-anchors/bitcoin-adapter/evidence/$BTC_ID \
  | tee L02-btc-evidence-package.json
jq '{state_code, btc_txid, confirmation_count, confirmation_depth_req, fee_sat_vbyte}' L02-btc-evidence-package.json
```

### 3.5 Artefacts

Submit: `L02-btc-submit-response.json`, `L02-btc-mine-response.json`, `L02-btc-poll-*.json`, `L02-btc-evidence-package.json`.

### 3.6 Marking

- Anchor transaction submitted with valid fee rate: 3 marks.
- Confirmation polling implemented correctly: 4 marks.
- Final state_code=3 with correct confirmation_count: 4 marks.
- Complete evidence package retrieved and artefacts submitted: 4 marks.
- **Total: 15 marks.**

---

## 4. Exercise L-03 — Ethereum Adapter with FeeMarketOracle

### 4.1 Objective

Submit an anchor commitment to the mock `EthereumAnchorContract` using EIP-1559 fee parameters sourced from the `FeeMarketOracle`. Verify on-chain inclusion and retrieve the evidence.

### 4.2 Time budget

25 minutes.

### 4.3 Procedure

**Step 1.** Query the current EIP-1559 fee parameters from the `FeeMarketOracle`.

```bash
curl -s https://sandbox.external-anchors.kore.net/v1/fee-oracle/ethereum \
  | tee L03-eth-fee-oracle.json
jq '{base_fee_gwei, max_fee_gwei, max_priority_fee_gwei, expires_at, stale}' L03-eth-fee-oracle.json
```

Confirm that `stale` is `false` before proceeding. If `stale` is `true`, wait for the oracle to refresh (maximum 60 seconds) and re-query.

**Step 2.** Submit an anchor to the Ethereum adapter using the fee parameters.

```bash
curl -s -X POST https://sandbox.external-anchors.kore.net/v1/external-anchors/ethereum-adapter/anchor \
  -H "Authorization: LICK $(kore-lick token --persona $PERSONA)" \
  -H "X-Kore-Corridor: $CORRIDOR" \
  -H "Content-Type: application/json" \
  -d @L01-payload-signed.json \
  | tee L03-eth-submit-response.json
jq '{ethereum_adapter_id, eth_tx_hash, state_code, base_fee_gwei, max_fee_gwei}' L03-eth-submit-response.json
```

**Step 3.** Mine blocks on the mock Ethereum chain.

```bash
curl -s -X POST http://mockchain-ethereum:8545/ \
  -H "Content-Type: application/json" \
  -d '{"jsonrpc":"2.0","method":"evm_mine","params":[],"id":1}' \
  | tee L03-eth-mine-response.json
```

Repeat 6 times to accumulate confirmation depth (or use the helper):

```bash
for i in $(seq 1 6); do
  curl -s -X POST http://mockchain-ethereum:8545/ \
    -H "Content-Type: application/json" \
    -d '{"jsonrpc":"2.0","method":"evm_mine","params":[],"id":'"$i"'}' > /dev/null
done
echo "6 blocks mined"
```

**Step 4.** Verify on-chain inclusion via the mock Ethereum explorer API.

```bash
ETH_HASH=$(jq -r '.eth_tx_hash' L03-eth-submit-response.json)
curl -s "http://mockchain-ethereum:8545/" \
  -H "Content-Type: application/json" \
  -d "{\"jsonrpc\":\"2.0\",\"method\":\"eth_getTransactionReceipt\",\"params\":[\"$ETH_HASH\"],\"id\":1}" \
  | tee L03-eth-receipt.json
jq '.result.status, .result.blockNumber' L03-eth-receipt.json
```

Pass criterion: `result.status` is `"0x1"` (success).

**Step 5.** Retrieve the Ethereum adapter evidence record.

```bash
ETH_ID=$(jq -r '.ethereum_adapter_id' L03-eth-submit-response.json)
curl -s https://sandbox.external-anchors.kore.net/v1/external-anchors/ethereum-adapter/evidence/$ETH_ID \
  | tee L03-eth-evidence-package.json
jq '{state_code, eth_tx_hash, block_number, base_fee_gwei}' L03-eth-evidence-package.json
```

### 4.4 Artefacts

Submit: `L03-eth-fee-oracle.json`, `L03-eth-submit-response.json`, `L03-eth-mine-response.json`, `L03-eth-receipt.json`, `L03-eth-evidence-package.json`.

### 4.5 Marking

- Fee oracle queried and confirmed non-stale: 3 marks.
- EIP-1559 parameters correctly propagated to submission: 4 marks.
- On-chain inclusion verified via receipt: 4 marks.
- Evidence record retrieved at state_code=3: 4 marks.
- **Total: 15 marks.**

---

## 5. Exercise L-04 — TRON Adapter and ReorgWindow Monitor

### 5.1 Objective

Submit an anchor transaction to the mock TRON chain, inject a re-organisation within the `ReorgWindow`, observe the Sentinel case raised, and verify the re-anchor cycle.

### 5.2 Time budget

30 minutes.

### 5.3 Procedure

**Step 1.** Submit an anchor to the TRON adapter.

```bash
curl -s -X POST https://sandbox.external-anchors.kore.net/v1/external-anchors/tron-adapter/anchor \
  -H "Authorization: LICK $(kore-lick token --persona $PERSONA)" \
  -H "X-Kore-Corridor: $CORRIDOR" \
  -H "Content-Type: application/json" \
  -d @L01-payload-signed.json \
  | tee L04-tron-submit-response.json
TRON_ID=$(jq -r '.tron_adapter_id' L04-tron-submit-response.json)
TRON_BLOCK=$(jq -r '.tron_block_num' L04-tron-submit-response.json)
echo "TRON adapter ID: $TRON_ID, Block: $TRON_BLOCK"
```

**Step 2.** Verify initial confirmation.

```bash
# Mine 3 more blocks on mock TRON
curl -s -X POST http://mockchain-tron:16667/mine-blocks \
  -d '{"count": 3}' | tee L04-tron-mine-1.json

curl -s https://sandbox.external-anchors.kore.net/v1/external-anchors/tron-adapter/evidence/$TRON_ID \
  | tee L04-tron-post-mine.json
jq '{state_code, confirmation_count: .tron_block_num}' L04-tron-post-mine.json
```

**Step 3.** Inject a re-organisation at the anchor block.

```bash
# Inject re-org: orphan the block containing the anchor transaction
curl -s -X POST http://mockchain-tron:16667/inject-reorg \
  -H "Content-Type: application/json" \
  -d "{\"orphan_from_block\": $TRON_BLOCK, \"new_chain_length\": 2}" \
  | tee L04-tron-reorg-inject.json
echo "Re-org injected"
```

**Step 4.** Observe the Sentinel case raised by the `ReorgWindow` monitor.

```bash
sleep 10  # Allow monitor poll cycle
curl -s "https://sandbox.external-anchors.kore.net/v1/sentinel/cases?corridor=$CORRIDOR&recent=true" \
  | tee L04-sentinel-cases.json
jq '.cases[] | select(.case_type == "TRON_REORG") | {case_id, severity, opened_at}' L04-sentinel-cases.json
```

Pass criterion: at least one `TRON_REORG` case of severity `CASE_ELEVATED` is present.

**Step 5.** Confirm the adapter record is flagged as DISPUTED.

```bash
curl -s https://sandbox.external-anchors.kore.net/v1/external-anchors/tron-adapter/evidence/$TRON_ID \
  | tee L04-tron-post-reorg.json
jq '.state_code' L04-tron-post-reorg.json
# Expected: 9 (DISPUTED)
```

**Step 6.** Trigger re-anchor cycle and verify new confirmation.

```bash
curl -s -X POST "https://sandbox.external-anchors.kore.net/v1/external-anchors/tron-adapter/anchor" \
  -H "Authorization: LICK $(kore-lick token --persona $PERSONA)" \
  -H "X-Kore-Corridor: $CORRIDOR" \
  -H "Content-Type: application/json" \
  -d @L01-payload-signed.json \
  | tee L04-tron-reanchor-response.json

# Mine blocks past re-org depth
curl -s -X POST http://mockchain-tron:16667/mine-blocks -d '{"count": 10}' | tee L04-tron-mine-2.json

NEW_ID=$(jq -r '.tron_adapter_id' L04-tron-reanchor-response.json)
curl -s https://sandbox.external-anchors.kore.net/v1/external-anchors/tron-adapter/evidence/$NEW_ID \
  | tee L04-tron-reanchor-evidence.json
jq '.state_code' L04-tron-reanchor-evidence.json
# Expected: 3 (CONFIRMED)
```

### 5.4 Artefacts

Submit all `L04-*.json` files.

### 5.5 Marking

- Anchor submitted and initial confirmation reached: 3 marks.
- Re-org correctly injected: 2 marks.
- Sentinel case raised with correct severity: 4 marks.
- Adapter record correctly flagged as DISPUTED: 3 marks.
- Re-anchor cycle completes to state_code=3: 3 marks.
- **Total: 15 marks.**

---

## 6. Exercise L-05 — Circuit-Breaker Behaviour Under Connectivity Failure

### 6.1 Objective

Inject a simulated connectivity failure on the mock Ethereum chain, observe circuit-breaker OPEN state, wait for cooldown, observe HALF_OPEN probe, and verify CLOSED recovery.

### 6.2 Time budget

25 minutes.

### 6.3 Procedure

**Step 1.** Confirm the Ethereum circuit breaker is currently CLOSED.

```bash
curl -s https://sandbox.external-anchors.kore.net/v1/circuit-breaker/ethereum-adapter \
  | tee L05-cb-initial.json
jq '.state' L05-cb-initial.json
# Expected: "CLOSED"
```

**Step 2.** Inject a connectivity failure on the mock Ethereum chain.

```bash
curl -s -X POST http://mockchain-ethereum:8545/simulate-failure \
  -H "Content-Type: application/json" \
  -d '{"duration_seconds": 90, "type": "CONNECTIVITY"}' \
  | tee L05-failure-inject.json
echo "Connectivity failure injected for 90 seconds"
```

**Step 3.** Attempt to submit an anchor (expect circuit-breaker trip).

```bash
curl -s -X POST https://sandbox.external-anchors.kore.net/v1/external-anchors/ethereum-adapter/anchor \
  -H "Authorization: LICK $(kore-lick token --persona $PERSONA)" \
  -H "X-Kore-Corridor: $CORRIDOR" \
  -H "Content-Type: application/json" \
  -d @L01-payload-signed.json \
  | tee L05-submit-during-failure-1.json
jq '{state_code, error_code}' L05-submit-during-failure-1.json
# Expected: error_code = "CONNECTIVITY_FAILURE" or similar
```

After the failure threshold is reached, the circuit breaker opens.

```bash
# Submit additional requests to trip the threshold (threshold is typically 3-5 failures)
for i in 2 3 4; do
  curl -s -X POST https://sandbox.external-anchors.kore.net/v1/external-anchors/ethereum-adapter/anchor \
    -H "Authorization: LICK $(kore-lick token --persona $PERSONA)" \
    -H "X-Kore-Corridor: $CORRIDOR" \
    -H "Content-Type: application/json" \
    -d @L01-payload-signed.json > L05-submit-during-failure-$i.json
done
```

**Step 4.** Confirm the circuit breaker is now OPEN.

```bash
curl -s https://sandbox.external-anchors.kore.net/v1/circuit-breaker/ethereum-adapter \
  | tee L05-cb-open.json
jq '{state, opened_at, cooldown_until}' L05-cb-open.json
# Expected: state = "OPEN"
```

**Step 5.** Attempt submission while OPEN (expect immediate CIRCUIT_OPEN rejection).

```bash
curl -s -X POST https://sandbox.external-anchors.kore.net/v1/external-anchors/ethereum-adapter/anchor \
  -H "Authorization: LICK $(kore-lick token --persona $PERSONA)" \
  -H "X-Kore-Corridor: $CORRIDOR" \
  -H "Content-Type: application/json" \
  -d @L01-payload-signed.json \
  | tee L05-submit-while-open.json
jq '.error_code' L05-submit-while-open.json
# Expected: "CIRCUIT_OPEN"
```

**Step 6.** Wait for the failure injection to expire and the cooldown to elapse.

```bash
echo "Waiting for connectivity to restore and cooldown to elapse..."
sleep 100
```

**Step 7.** Observe HALF_OPEN probe and CLOSED recovery.

```bash
curl -s https://sandbox.external-anchors.kore.net/v1/circuit-breaker/ethereum-adapter \
  | tee L05-cb-half-open.json
jq '.state' L05-cb-half-open.json
# Expected: "HALF_OPEN" or "CLOSED" depending on timing

# Submit one anchor to trigger the probe
curl -s -X POST https://sandbox.external-anchors.kore.net/v1/external-anchors/ethereum-adapter/anchor \
  -H "Authorization: LICK $(kore-lick token --persona $PERSONA)" \
  -H "X-Kore-Corridor: $CORRIDOR" \
  -H "Content-Type: application/json" \
  -d @L01-payload-signed.json \
  | tee L05-probe-submit.json

sleep 5

curl -s https://sandbox.external-anchors.kore.net/v1/circuit-breaker/ethereum-adapter \
  | tee L05-cb-recovered.json
jq '.state' L05-cb-recovered.json
# Expected: "CLOSED"
```

### 6.4 Artefacts

Submit all `L05-*.json` files.

### 6.5 Marking

- Initial CLOSED state confirmed: 1 mark.
- Connectivity failure injected and confirmed: 2 marks.
- OPEN state reached and confirmed: 4 marks.
- CIRCUIT_OPEN rejection while OPEN: 3 marks.
- CLOSED recovery after cooldown: 5 marks.
- **Total: 15 marks.**

---

## 7. Exercise L-06 — AnchorWallet Key Quorum Verification

### 7.1 Objective

Execute the `AnchorWallet` key quorum health check, simulate a key-holder unavailability event, verify the quorum-degraded alert, and document the escalation path.

### 7.2 Time budget

20 minutes.

### 7.3 Procedure

**Step 1.** Query the wallet quorum health.

```bash
curl -s https://sandbox.external-anchors.kore.net/v1/wallet/quorum-health \
  -H "Authorization: LICK $(kore-lick token --persona $PERSONA)" \
  | tee L06-quorum-initial.json
jq '{quorum_state, key_holders_active, key_holders_required, threshold}' L06-quorum-initial.json
```

**Step 2.** Simulate a key-holder unavailability event.

```bash
curl -s -X POST https://sandbox.external-anchors.kore.net/v1/wallet/simulate-keyholder-unavailable \
  -H "Authorization: LICK $(kore-lick token --persona $PERSONA)" \
  -H "Content-Type: application/json" \
  -d '{"keyholder_index": 1, "duration_seconds": 120}' \
  | tee L06-keyholder-unavailable.json
```

**Step 3.** Verify the quorum-degraded alert.

```bash
sleep 15
curl -s https://sandbox.external-anchors.kore.net/v1/wallet/quorum-health \
  | tee L06-quorum-degraded.json
jq '{quorum_state, key_holders_active}' L06-quorum-degraded.json
# Expected: quorum_state = "DEGRADED" if threshold > active holders
```

Check Sentinel for the alert:

```bash
curl -s "https://sandbox.external-anchors.kore.net/v1/sentinel/cases?corridor=$CORRIDOR&type=WALLET_QUORUM_DEGRADED" \
  | tee L06-sentinel-wallet.json
jq '.cases[0] | {case_id, severity, opened_at}' L06-sentinel-wallet.json
```

**Step 4.** Document the escalation path.

Write a brief escalation document (`L06-escalation-path.md`) covering: the Sentinel case reference; the corrective action (key-holder re-enrolment or key rotation); the time-to-repair target; and the Bond obligation of the on-call engineer.

**Step 5.** Allow the simulation to expire and verify quorum recovery.

```bash
sleep 110
curl -s https://sandbox.external-anchors.kore.net/v1/wallet/quorum-health \
  | tee L06-quorum-recovered.json
jq '.quorum_state' L06-quorum-recovered.json
# Expected: "HEALTHY"
```

### 7.4 Artefacts

Submit: `L06-quorum-initial.json`, `L06-keyholder-unavailable.json`, `L06-quorum-degraded.json`, `L06-sentinel-wallet.json`, `L06-escalation-path.md`, `L06-quorum-recovered.json`.

### 7.5 Marking

- Quorum health queried and documented: 2 marks.
- Unavailability simulation executed: 2 marks.
- Degraded alert confirmed in Sentinel: 5 marks.
- Escalation document is sovereign-correct: 4 marks.
- Recovery confirmed: 2 marks.
- **Total: 15 marks.**

---

## 8. Exercise L-07 — AnchorRateLimit Enforcement

### 7.1 Objective

Exhaust the `AnchorRateLimit` window for the sandbox corridor, observe the 429 responses and `state_code=0` records, verify Sentinel alert, and document the recovery window.

### 8.2 Time budget

20 minutes.

### 8.3 Procedure

**Step 1.** Query current rate-limit headroom.

```bash
curl -s "https://sandbox.external-anchors.kore.net/v1/anchor-rate-limit/$CORRIDOR" \
  | tee L07-ratelimit-initial.json
jq '{remaining, window_duration_s, max_per_window, resets_at}' L07-ratelimit-initial.json
```

**Step 2.** Exhaust the window by submitting rapid-fire anchor requests.

```bash
REMAINING=$(jq '.remaining' L07-ratelimit-initial.json)
echo "Submitting $REMAINING requests to exhaust limit..."
for i in $(seq 1 $REMAINING); do
  curl -s -X POST https://sandbox.external-anchors.kore.net/v1/external-anchors/korechain/anchor \
    -H "Authorization: LICK $(kore-lick token --persona $PERSONA)" \
    -H "X-Kore-Corridor: $CORRIDOR" \
    -H "Content-Type: application/json" \
    -d @L01-payload-signed.json > /dev/null
done
echo "Rate limit exhausted"
```

**Step 3.** Submit one more request and capture the 429 response.

```bash
curl -s -o L07-ratelimit-429.json -w "%{http_code}" \
  -X POST https://sandbox.external-anchors.kore.net/v1/external-anchors/korechain/anchor \
  -H "Authorization: LICK $(kore-lick token --persona $PERSONA)" \
  -H "X-Kore-Corridor: $CORRIDOR" \
  -H "Content-Type: application/json" \
  -d @L01-payload-signed.json
cat L07-ratelimit-429.json
```

Pass criterion: HTTP 429 and `state_code=0` in the response body.

**Step 4.** Check Sentinel for the rate-limit alert.

```bash
curl -s "https://sandbox.external-anchors.kore.net/v1/sentinel/cases?corridor=$CORRIDOR&type=RATE_LIMIT_EXHAUSTED" \
  | tee L07-sentinel-ratelimit.json
jq '.cases[0] | {case_id, severity, opened_at}' L07-sentinel-ratelimit.json
```

**Step 5.** Document the recovery window (`L07-recovery-analysis.md`). Include: the reset time from the rate-limit header; the sovereign action required; and the recommended retry strategy (exponential back-off with jitter).

### 8.4 Artefacts

Submit: `L07-ratelimit-initial.json`, `L07-ratelimit-429.json`, `L07-sentinel-ratelimit.json`, `L07-recovery-analysis.md`.

### 8.5 Marking

- Rate-limit headroom queried: 2 marks.
- Rate limit exhausted and 429 captured: 5 marks.
- Sentinel alert confirmed: 4 marks.
- Recovery analysis document is sovereign-correct: 4 marks.
- **Total: 15 marks.**

---

## 9. Exercise L-08 — EvidenceRecoveryKit Walkthrough

### 9.1 Objective

Using only the `EvidenceRecoveryKit` runbook for the Bitcoin adapter and the on-chain data from L-02, reconstruct the complete anchor evidence package from raw chain data without accessing the KoreChain service.

### 9.2 Time budget

25 minutes.

### 9.3 Procedure

**Step 1.** Retrieve the Bitcoin transaction from the mock chain using only the `btc_txid` from L-02.

```bash
BTC_TXID=$(jq -r '.btc_txid' L02-btc-evidence-package.json)
curl -s "http://mockchain-bitcoin:18443/transaction/$BTC_TXID" \
  | tee L08-raw-btc-tx.json
jq '{txid, vout: [.vout[] | select(.scriptPubKey.type == "nulldata")]}' L08-raw-btc-tx.json
```

**Step 2.** Decode the OP_RETURN data from the raw transaction.

```bash
OP_RETURN_HEX=$(jq -r '.vout[] | select(.scriptPubKey.type == "nulldata") | .scriptPubKey.hex' L08-raw-btc-tx.json | sed 's/^6a4c//')
echo "OP_RETURN data (hex): $OP_RETURN_HEX"
ROOT_HASH=${OP_RETURN_HEX:0:64}
SCHEMA_VERSION=$((16#${OP_RETURN_HEX:64:2}))
echo "Root hash: $ROOT_HASH"
echo "Schema version: $SCHEMA_VERSION"
```

**Step 3.** Verify the root hash against the original KoreChain block event.

```bash
ORIGINAL_ROOT=$(jq -r '.root_hash' L01-payload-signed.json)
echo "Original root hash: $ORIGINAL_ROOT"
echo "Recovered root hash: $ROOT_HASH"
if [ "$ORIGINAL_ROOT" = "$ROOT_HASH" ]; then
  echo "ROOT HASH MATCH — evidence verified"
else
  echo "MISMATCH — evidence gap detected"
fi
```

Pass criterion: root hashes match exactly.

**Step 4.** Reconstruct the evidence package from raw chain data and write it to `L08-recovered-evidence.json`.

```bash
cat > L08-recovered-evidence.json <<EOF
{
  "btc_txid": "$BTC_TXID",
  "root_hash": "$ROOT_HASH",
  "schema_version": $SCHEMA_VERSION,
  "recovery_method": "OP_RETURN_DECODE",
  "recovery_runbook_version": "$(jq -r '.version' /opt/kore/recovery-kits/bitcoin-v3.json)",
  "recovered_at": "$(date -u +%Y-%m-%dT%H:%M:%SZ)",
  "persona_ref": "$PERSONA",
  "corridor_ref": "$CORRIDOR",
  "korechain_reference_verified": true
}
EOF
```

**Step 5.** Submit the recovered evidence package to the attestation endpoint.

```bash
curl -s -X POST https://sandbox.external-anchors.kore.net/v1/external-anchors/bitcoin-adapter/attest \
  -H "Authorization: LICK $(kore-lick token --persona $PERSONA)" \
  -H "X-Kore-Corridor: $CORRIDOR" \
  -H "Content-Type: application/json" \
  -d @L08-recovered-evidence.json \
  | tee L08-attestation-response.json
jq '{state_code, attestation_id}' L08-attestation-response.json
```

### 9.4 Artefacts

Submit: `L08-raw-btc-tx.json`, `L08-recovered-evidence.json`, `L08-attestation-response.json`.

### 9.5 Marking

- OP_RETURN data correctly decoded: 4 marks.
- Root hash verified against original: 4 marks.
- Recovered evidence package correctly structured: 4 marks.
- Attestation endpoint returns valid response: 3 marks.
- **Total: 15 marks.**

---

## 10. Exercise L-09 — Integration Test Pipeline Execution

### 10.1 Objective

Execute the full integration test suite for the Bitcoin adapter against mock external chains, identify any failing tests, and produce a compliant test evidence report.

### 10.2 Time budget

25 minutes.

### 10.3 Procedure

**Step 1.** Set up the mock chain environment.

```bash
docker-compose -f infra/testing/mock-chains.yml up -d
sleep 10
docker-compose -f infra/testing/mock-chains.yml ps
```

**Step 2.** Execute the integration test suite.

```bash
dotnet test tests/ExternalAnchors.Bitcoin.Integration \
  --logger "json;LogFileName=L09-test-results.json" \
  --settings tests/ExternalAnchors.Bitcoin.Integration/sandbox.runsettings \
  -e "MockBitcoin__NodeUrl=http://localhost:18443" \
  -e "MockBitcoin__ConfirmationDepth=6" \
  | tee L09-test-run-output.txt
```

**Step 3.** Summarise test results.

```bash
jq '{
  total: (.runs | length),
  passed: [.runs[] | select(.outcome == "Passed")] | length,
  failed: [.runs[] | select(.outcome == "Failed")] | length,
  failed_tests: [.runs[] | select(.outcome == "Failed") | .testCaseName]
}' L09-test-results.json | tee L09-test-summary.json
```

**Step 4.** For each failing test, document the failure category (`SLO_BREACH`, `CONFIRMATION_DEPTH`, `FEE_ORACLE`, `REORG_UNDETECTED`, `IDEMPOTENCY`, `CIRCUIT_BREAKER`) and the corrective action.

```bash
cat > L09-failure-analysis.md <<'EOF'
# Integration Test Failure Analysis

## Failed Tests

[List each failing test here with failure category and corrective action]

## Summary

Total: <N>
Passed: <N>
Failed: <N>

## Bond Statement

I certify that this analysis is accurate and complete under Bond of Honour.
EOF
```

**Step 5.** Tear down the mock chain environment.

```bash
docker-compose -f infra/testing/mock-chains.yml down
```

### 10.4 Artefacts

Submit: `L09-test-results.json`, `L09-test-run-output.txt`, `L09-test-summary.json`, `L09-failure-analysis.md`.

### 10.5 Marking

- Mock chain environment set up correctly: 2 marks.
- Integration test suite executed without skips: 4 marks.
- All passing tests correctly identified: 3 marks.
- Failure analysis document covers all failures with correct categories: 4 marks.
- Bond statement present and correctly worded: 2 marks.
- **Total: 15 marks.**

---

## 11. Exercise L-10 — Connector Deployment Pipeline Walkthrough

### 11.1 Objective

Execute the deployment pipeline for the Bitcoin adapter connector from the build gate through canary phase to promotion, capturing evidence at each gate.

### 11.2 Time budget

30 minutes.

### 11.3 Procedure

**Step 1.** Trigger the CI build.

```bash
az acr build \
  --registry koreregistry.azurecr.io \
  --image ea-bitcoin-connector:lab-$NNN \
  --file src/ExternalAnchors.Bitcoin.Connector/Dockerfile \
  . | tee L10-acr-build-log.txt
```

**Step 2.** Verify the build gate (zero warnings).

```bash
WARNINGS=$(grep -c "warning" L10-acr-build-log.txt || true)
echo "Build warnings: $WARNINGS"
if [ "$WARNINGS" -gt 0 ]; then
  echo "BUILD GATE FAILED: warnings present"
else
  echo "BUILD GATE PASSED"
fi
```

**Step 3.** Deploy to the sandbox cluster in canary mode.

```bash
kubectl set image deployment/ea-bitcoin-connector \
  connector=koreregistry.azurecr.io/ea-bitcoin-connector:lab-$NNN \
  --namespace external-anchors

kubectl annotate deployment/ea-bitcoin-connector \
  deployment.kubernetes.io/canary="true" \
  deployment.kubernetes.io/canary-weight="5" \
  --namespace external-anchors \
  | tee L10-canary-annotation.txt

kubectl rollout status deployment/ea-bitcoin-connector \
  --timeout=120s \
  --namespace external-anchors \
  | tee L10-canary-rollout.txt
```

**Step 4.** Wait 60 seconds and observe SLO compliance during canary.

```bash
sleep 60
curl -s "https://obs.sandbox.external-anchors.kore.net/api/query?query=ea_anchor_slo_breach_total" \
  | tee L10-canary-slo-check.json
jq '.data.result[0].value[1]' L10-canary-slo-check.json
# Expected: "0" (no SLO breaches during canary)
```

**Step 5.** Promote canary to full deployment.

```bash
kubectl annotate deployment/ea-bitcoin-connector \
  deployment.kubernetes.io/canary- \
  deployment.kubernetes.io/canary-weight- \
  --namespace external-anchors

kubectl rollout status deployment/ea-bitcoin-connector \
  --timeout=120s \
  --namespace external-anchors \
  | tee L10-promotion-rollout.txt

kubectl get deployment ea-bitcoin-connector \
  --namespace external-anchors \
  -o jsonpath='{.spec.template.spec.containers[0].image}' \
  | tee L10-final-image.txt
```

**Step 6.** Complete the post-deployment health checklist.

```bash
curl -s https://sandbox.external-anchors.kore.net/v1/circuit-breaker/bitcoin-adapter | jq '.state'
curl -s https://sandbox.external-anchors.kore.net/v1/fee-oracle/bitcoin | jq '.stale'
curl -s "https://sandbox.external-anchors.kore.net/v1/anchor-rate-limit/$CORRIDOR" | jq '.remaining'
```

### 11.4 Artefacts

Submit: `L10-acr-build-log.txt`, `L10-canary-annotation.txt`, `L10-canary-rollout.txt`, `L10-canary-slo-check.json`, `L10-promotion-rollout.txt`, `L10-final-image.txt`.

### 11.5 Marking

- Build gate executed and result documented: 3 marks.
- Canary deployment executed correctly: 4 marks.
- SLO compliance confirmed during canary: 4 marks.
- Promotion executed and post-deployment health confirmed: 4 marks.
- **Total: 15 marks.**

---

## 12. Advanced Exercise A-01 — Cross-Chain Evidence Correlation

### 12.1 Objective

Anchor the same KoreChain block root on all three external chains (Bitcoin, Ethereum, TRON), retrieve the three evidence packages, and produce a cross-chain correlation report that a sovereign auditor could use to verify the same root appears on all three chains.

### 12.2 Time budget

35 minutes.

### 12.3 Procedure

Execute L-01 (KoreChain), L-02 (Bitcoin), L-03 (Ethereum), and L-04 (TRON) for the same `L01-payload-signed.json`. Collect all evidence records. Write a correlation script that:

1. Extracts the `root_hash` from each evidence package.
2. Verifies all three root hashes are identical.
3. Extracts the chain-specific transaction references.
4. Formats the correlation report as `A01-cross-chain-correlation.json`.

The report must include: `root_hash` (single value), `bitcoin_txid`, `eth_tx_hash`, `tron_txid`, `bitcoin_confirmed_at`, `ethereum_confirmed_at`, `tron_confirmed_at`, and `all_chains_confirmed` (boolean).

### 12.4 Marking (30 marks)

- All three chains anchored with the same root hash: 10 marks.
- Root hash verification logic correct: 10 marks.
- Correlation report correctly structured and submitted: 10 marks.

---

## 13. Advanced Exercise A-02 — ForensicLedger Audit Query

### 13.1 Objective

Query the `ForensicLedger` for all anchor events on the sandbox corridor over the past 60 minutes, identify any anomalous events (re-orgs, Sentinel cases, rate-limit events), and produce an audit report in the format expected by the sovereign auditor.

### 13.2 Time budget

30 minutes.

### 13.3 Procedure

```bash
START_TIME=$(date -u -d '60 minutes ago' +%Y-%m-%dT%H:%M:%SZ)
curl -s "https://sandbox.external-anchors.kore.net/v1/forensic-ledger?corridor=$CORRIDOR&from=$START_TIME" \
  | tee A02-forensic-ledger-raw.json

# Count events by type
jq 'group_by(.event_type) | map({type: .[0].event_type, count: length})' A02-forensic-ledger-raw.json \
  | tee A02-event-summary.json

# Filter anomalous events
jq '[.[] | select(.event_type | IN("REORG","RATE_LIMIT","SENTINEL_CASE","SLO_BREACH"))]' A02-forensic-ledger-raw.json \
  | tee A02-anomalous-events.json
```

Write a narrative audit report `A02-audit-report.md` covering all anomalous events, their root causes (from the exercises executed in this lab session), and the sovereign remediation actions taken.

### 13.4 Marking (30 marks)

- ForensicLedger queried with correct parameters: 5 marks.
- Anomalous events correctly identified: 10 marks.
- Audit report is sovereign-correct and cites doctrinal references: 15 marks.

---

## 14. Advanced Exercise A-03 — ChainSelectionMatrix Governance Change

### 14.1 Objective

Propose a change to the `ChainSelectionMatrix` to add a new corridor mapping, document the governance process required, and produce a change-request artefact in the correct format.

### 14.2 Time budget

25 minutes.

### 14.3 Procedure

**Step 1.** Retrieve the current `ChainSelectionMatrix` for the sandbox corridor.

```bash
curl -s https://sandbox.external-anchors.kore.net/v1/chain-selection-matrix/$CORRIDOR \
  | tee A03-current-matrix.json
jq '.' A03-current-matrix.json
```

**Step 2.** Draft a change request (`A03-change-request.json`) that adds a secondary Ethereum anchor for high-value transactions above 50,000 KOR. The change request must include: `change_id` (UUIDv4), `corridor_ref`, `proposed_by` (persona_ref), `current_matrix_version`, `proposed_changes`, `sovereign_justification`, `regulatory_anchors` (at minimum: MiCAR article reference and FATF Rec 15), and `requires_chamber_ratification: true`.

**Step 3.** Sign the change request with LICK at the ceiling (RSA-4096).

```bash
kore-lick sign \
  --input A03-change-request.json \
  --persona $PERSONA \
  --algorithm RSA-4096 \
  --output A03-change-request-signed.json
```

**Step 4.** Submit the change request to the governance endpoint for validation (does not apply the change).

```bash
curl -s -X POST https://sandbox.external-anchors.kore.net/v1/chain-selection-matrix/propose \
  -H "Authorization: LICK $(kore-lick token --persona $PERSONA)" \
  -H "X-Kore-Corridor: $CORRIDOR" \
  -H "Content-Type: application/json" \
  -d @A03-change-request-signed.json \
  | tee A03-proposal-response.json
jq '{validation_result, missing_fields, regulatory_gaps}' A03-proposal-response.json
```

### 14.4 Marking (30 marks)

- Current matrix retrieved: 5 marks.
- Change request correctly structured with all required fields: 10 marks.
- RSA-4096 signature present and verifiable: 5 marks.
- Governance endpoint validation passes: 10 marks.

---

## 15. Lab Rubric Summary

| Exercise | Marks Available | Pass Threshold | Distinction Threshold |
|---|---|---|---|
| L-01 ExternalAnchorPayload | 15 | 9 | 13 |
| L-02 Bitcoin Adapter | 15 | 9 | 13 |
| L-03 Ethereum Adapter | 15 | 9 | 13 |
| L-04 TRON ReorgWindow | 15 | 9 | 13 |
| L-05 Circuit Breaker | 15 | 9 | 13 |
| L-06 AnchorWallet Quorum | 15 | 9 | 13 |
| L-07 AnchorRateLimit | 15 | 9 | 13 |
| L-08 EvidenceRecoveryKit | 15 | 9 | 13 |
| L-09 Integration Test Pipeline | 15 | 9 | 13 |
| L-10 Deployment Pipeline | 15 | 9 | 13 |
| A-01 Cross-Chain Correlation | 30 | 18 | 25 |
| A-02 ForensicLedger Audit | 30 | 18 | 25 |
| A-03 ChainSelectionMatrix | 30 | 18 | 25 |
| **Total (Core L-01–L-10)** | **150** | **90** | **130** |
| **Total (Advanced A-01–A-03)** | **90** | **54** | **75** |
| **Grand Total** | **240** | **144** | **205** |

Candidates must achieve at least the pass threshold on each of L-01 through L-10 individually to pass the lab component. A zero on any two or more core exercises constitutes an automatic fail regardless of aggregate score.

