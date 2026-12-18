# KoreChain-DLT — External Anchors — Associate (KN-A-DLT-EA) — Laboratory Runbook

## Preamble

This laboratory runbook provides the definitive procedural framework for all laboratory assessments in the KoreChain-DLT External Anchors Associate credential (`KN-A-DLT-EA`, reference `KN-CM-DLT-EA-A-001`). It is an authoritative artefact of the credential pack and carries the same evidentiary weight as the syllabus.

The runbook governs ten standard exercises (L-01 through L-10) and three advanced exercises (L-ADV-01 through L-ADV-03). The standard exercises map directly to the fifteen learning outcomes and seven sovereign pillars. The advanced exercises address cross-pillar scenarios that require integration of multiple modules and defending doctrinal positions under examiner challenge.

Every laboratory exercise is conducted in the sovereign sandbox corridor (`corridor:sandbox:external-anchors-a`). Access to this corridor requires the entitlement `entitlement:external-anchors:faculty:invigilator` or `entitlement:external-anchors:faculty:lead` for proctoring, and a candidate KoreID enrolled to the `KN-A-DLT-EA` cohort for exercise execution. No candidate accesses production corridors at any time during the Associate tier programme.

The Bond of Honour is in force from the moment the candidate connects to the sandbox. All actions are LICK-signed, timestamped, and anchored on KoreChain. Any deviation from sovereign doctrine — fabrication, manipulation of state records, impersonation, rubric engineering — terminates the exercise and opens a Sentinel `CASE_ELEVATED` on the candidate persona.

**Pre-flight checklist.** Before every exercise, the candidate completes the following:
1. Confirm KoreID enrollment and sandbox entitlement are active.
2. Confirm LICK key is loaded and returns a valid RSA-4096 signature test on `/v1/external-anchors/korechain/status`.
3. Confirm the evidence bundle directory `/home/candidate/evidence/<exercise-id>/` exists and is writable.
4. Recite the Bond of Honour aloud in the presence of the invigilator and record the recitation time in the exercise log.
5. Record the session start time, exercise ID, and sandbox corridor reference in the exercise log.

**Evidence bundle.** Each exercise produces a mandatory evidence bundle at `/home/candidate/evidence/<exercise-id>/`. The bundle must contain: the exercise log (timestamped, LICK-signed); the sovereign record identifiers produced (UUIDs with state codes and `anchor_tx_id` values); the API response excerpts relevant to the learning objective; and the candidate's self-assessment commentary (minimum 150 words per exercise). The bundle is submitted to the invigilator at the end of the exercise. Incomplete bundles cause exercise failure; missing bundles are treated as non-submissions.

**Timing.** Standard exercises are time-boxed as stated per exercise. Advanced exercises are time-boxed at 90 minutes each. The clock starts when the invigilator confirms the pre-flight checklist is complete and acknowledges the Bond of Honour recitation. Time extensions are not granted except under documented accessibility provisions approved before the session.


## PART A — Standard Exercises

### Exercise L-01 — `ExternalAnchorPayload` Construction and Routing (Pillar 1)

**Duration.** 60 minutes.
**Learning outcomes assessed.** LO-EA-A-01, LO-EA-A-02.
**Module focus.** KoreChain.
**Pillar.** 1 — External chain adapter topology and custody.

#### Objective

The candidate constructs a valid `ExternalAnchorPayload` for each of the three external chain targets (Bitcoin, Ethereum, TRON) and verifies that the KoreChain gateway routes each payload to the correct adapter module. The candidate demonstrates understanding of the chain-specific serialisation format and the failure mode for a malformed payload.

#### Setup

The candidate is provided with:
- A KoreID enrolled to `corridor:sandbox:external-anchors-a` with a loaded LICK key.
- Three KoreChain root hashes (hex strings, 32 bytes each) pre-generated for the exercise.
- The sandbox corridor reference: `EA-L01-SANDBOX-{cohort-ref}`.

The invigilator confirms the three root hashes are recorded in the exercise log before the exercise clock starts.

#### Step-by-step procedure

**Step 1 — Confirm module health.**

```bash
curl -s -H "Authorization: LICK {candidate_lick_token}" \
     -H "X-Kore-Corridor: EA-L01-SANDBOX-{cohort-ref}" \
     https://sandbox.korenet.internal/v1/external-anchors/korechain/status
```

Record the response. Confirm `health=operational` and note the `last_anchor_timestamp`. If health is not `operational`, raise immediately with the invigilator — do not proceed.

**Step 2 — Construct Bitcoin anchor payload.**

```bash
curl -s -X POST \
     -H "Authorization: LICK {candidate_lick_token}" \
     -H "X-Kore-Corridor: EA-L01-SANDBOX-{cohort-ref}" \
     -H "Content-Type: application/json" \
     -d '{
       "chain_type": "bitcoin",
       "root_hash": "{root_hash_1}",
       "corridor_ref": "EA-L01-SANDBOX-{cohort-ref}",
       "persona_ref": "{candidate_koreid}"
     }' \
     https://sandbox.korenet.internal/v1/external-anchors/korechain/anchor
```

Record the response. Verify the response contains a `korechain_id`, `state_code=2` (PENDING), `chain_type=bitcoin`, and a non-null `opreturn_payload_hex`. Record the `korechain_id` as `L01-BTC-ID`.

**Step 3 — Construct Ethereum anchor payload.**

Repeat Step 2 with `chain_type=ethereum` and `root_hash={root_hash_2}`. Record the `korechain_id` as `L01-ETH-ID`. Verify the response contains `contract_address` and `root_committed`.

**Step 4 — Construct TRON anchor payload.**

Repeat Step 2 with `chain_type=tron` and `root_hash={root_hash_3}`. Record the `korechain_id` as `L01-TRX-ID`. Verify the response contains `memo_payload_hex`.

**Step 5 — Verify routing to adapter modules.**

```bash
curl -s -H "Authorization: LICK {candidate_lick_token}" \
     -H "X-Kore-Corridor: EA-L01-SANDBOX-{cohort-ref}" \
     https://sandbox.korenet.internal/v1/external-anchors/bitcoin_adapter_nethereum_nbitcoin_variants/evidence/{L01-BTC-ID}
```

Record the response. Verify `bitcoin_adapte_id` exists and `state_code` matches the KoreChain record. Repeat for Ethereum (`ethereum_adapt_id`) and TRON (`tron_adapter_id`).

**Step 6 — Malformed payload test.**

```bash
curl -s -X POST \
     -H "Authorization: LICK {candidate_lick_token}" \
     -H "X-Kore-Corridor: EA-L01-SANDBOX-{cohort-ref}" \
     -H "Content-Type: application/json" \
     -d '{
       "chain_type": "bitcoin",
       "root_hash": "{root_hash_1}",
       "corridor_ref": "EA-L01-SANDBOX-{cohort-ref}-XXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXX",
       "persona_ref": "{candidate_koreid}"
     }' \
     https://sandbox.korenet.internal/v1/external-anchors/korechain/anchor
```

Record the response. Verify `state_code=0` (REJECTED) and `reason=payload_oversized`. Record the rejected `korechain_id` and confirm it is retained in the audit trail with `anchor_pending=false`.

**Step 7 — Evidence bundle.**

Produce the exercise evidence bundle: exercise log, all six `korechain_id` values (three successful, one rejected) with their state codes and `anchor_tx_id` values, API response excerpts for all six calls, and self-assessment commentary explaining the chain-specific serialisation formats, the payload routing mechanics, and the consequence of the malformed payload.

#### Pass criteria

| Criterion | Marks |
|---|---|
| All three successful payloads have `korechain_id` and correct `chain_type` | 10 |
| Routing to adapter modules verified for all three chains | 10 |
| Malformed payload produces `state_code=0` and `reason=payload_oversized` | 10 |
| Evidence bundle complete and submitted within time | 10 |
| Self-assessment commentary demonstrates understanding of pillar 1 | 10 |

Total: 50 marks. Pass: 30 marks.


### Exercise L-02 — `ConfirmationDepth` State Machine Observation (Pillar 2)

**Duration.** 60 minutes.
**Learning outcomes assessed.** LO-EA-A-03, LO-EA-A-04.
**Module focus.** Bitcoin adapter (Nethereum/NBitcoin variants).
**Pillar.** 2 — Anchor transaction lifecycle — submit, confirm, prove.

#### Objective

The candidate observes a Bitcoin anchor transaction progress through the confirmation state machine (PENDING → CONFIRMED → FINALIZED) and documents the state transition conditions. The candidate also observes a STUCK state and describes the operational response.

#### Setup

The invigilator pre-creates two Bitcoin anchor transactions in the sandbox environment: one that will confirm normally (using fast fee tier) and one that will enter STUCK state (using zero fee). Their `bitcoin_adapte_id` values are provided to the candidate at exercise start.

- `L02-CONFIRMING-ID`: The normally-confirming transaction.
- `L02-STUCK-ID`: The STUCK transaction.

The sandbox Bitcoin environment runs at accelerated block production (one block per 30 seconds) to permit full state machine observation within the exercise window.

#### Step-by-step procedure

**Step 1 — Record initial state.**

```bash
curl -s -H "Authorization: LICK {candidate_lick_token}" \
     -H "X-Kore-Corridor: EA-L01-SANDBOX-{cohort-ref}" \
     https://sandbox.korenet.internal/v1/external-anchors/bitcoin_adapter_nethereum_nbitcoin_variants/evidence/{L02-CONFIRMING-ID}
```

Record the initial `state_code`, `btc_tx_hash`, `btc_block_height`, and `confirmation_depth`.

**Step 2 — Poll confirming transaction every 30 seconds.**

Poll the confirming transaction every 30 seconds for up to 15 minutes. At each poll, record: timestamp, `state_code`, `confirmation_depth`, `btc_block_height`. Continue until `state_code=4` (FINALIZED) is observed or 15 minutes elapse.

Document in the exercise log: the exact block heights at which each state transition occurred (ACCEPTED at depth 1, CONFIRMED at depth 6, FINALIZED after re-org window).

**Step 3 — Observe STUCK transaction.**

```bash
curl -s -H "Authorization: LICK {candidate_lick_token}" \
     -H "X-Kore-Corridor: EA-L01-SANDBOX-{cohort-ref}" \
     https://sandbox.korenet.internal/v1/external-anchors/bitcoin_adapter_nethereum_nbitcoin_variants/evidence/{L02-STUCK-ID}
```

Record `state_code=5` (STUCK). Note the `fee_sat_per_vbyte` value (should be 0 or below-market). Record the Sentinel alert reference if present in the response.

**Step 4 — Query the `ForensicLedger`.**

```bash
curl -s -H "Authorization: LICK {candidate_lick_token}" \
     -H "X-Kore-Corridor: EA-L01-SANDBOX-{cohort-ref}" \
     "https://sandbox.korenet.internal/v1/external-anchors/bitcoin_adapter_nethereum_nbitcoin_variants/evidence/search?btc_tx_hash={btc_tx_hash_of_L02-CONFIRMING-ID}"
```

Verify the transaction appears in the `ForensicLedger` with its confirmation status.

**Step 5 — Evidence bundle.**

Produce the exercise evidence bundle: exercise log with state-transition timeline table, all poll records for the confirming transaction, STUCK transaction record with Sentinel reference, `ForensicLedger` query result, and self-assessment commentary covering the confirmation state machine, the `ConfirmationDepth` threshold, the STUCK state operational response, and the evidence usability constraint (evidence only usable at CONFIRMED and above).

#### Pass criteria

| Criterion | Marks |
|---|---|
| State transition timeline table is complete and accurate | 10 |
| CONFIRMED threshold of 6 blocks correctly identified | 10 |
| STUCK state correctly observed and Sentinel reference noted | 10 |
| ForensicLedger query produces correct result | 10 |
| Self-assessment commentary demonstrates understanding of pillar 2 | 10 |

Total: 50 marks. Pass: 30 marks.


### Exercise L-03 — `FeeMarketOracle` Consultation and EIP-1559 Submission (Pillar 3)

**Duration.** 60 minutes.
**Learning outcomes assessed.** LO-EA-A-05, LO-EA-A-06.
**Module focus.** Ethereum adapter (Nethereum).
**Pillar.** 3 — Fee market posture and sovereign budget envelope.

#### Objective

The candidate consults the `FeeMarketOracle`, records the current fee market parameters, constructs a correctly-parameterised Ethereum anchor submission, and verifies the fee application in the resulting `ethereum_adapt_id` record.

#### Setup

- Sandbox Ethereum environment is running at 12-second block time (standard).
- Oracle consultation endpoint is active.
- Candidate's LICK key is loaded and corridor entitlement confirmed.

#### Step-by-step procedure

**Step 1 — Consult the `FeeMarketOracle`.**

```bash
curl -s -H "Authorization: LICK {candidate_lick_token}" \
     -H "X-Kore-Corridor: EA-L01-SANDBOX-{cohort-ref}" \
     https://sandbox.korenet.internal/v1/external-anchors/ethereum_adapter_nethereum/fee-market
```

Record the response: `base_fee_gwei`, `priority_fee_gwei`, `max_fee_gwei`, `gas_estimate`. Confirm `max_fee_gwei = base_fee_gwei * 1.25 + priority_fee_gwei` by manual calculation. Confirm `priority_fee_gwei >= 2`.

**Step 2 — Submit Ethereum anchor.**

```bash
curl -s -X POST \
     -H "Authorization: LICK {candidate_lick_token}" \
     -H "X-Kore-Corridor: EA-L01-SANDBOX-{cohort-ref}" \
     -H "Content-Type: application/json" \
     -d '{
       "chain_type": "ethereum",
       "root_hash": "{root_hash_for_l03}",
       "corridor_ref": "EA-L01-SANDBOX-{cohort-ref}",
       "persona_ref": "{candidate_koreid}",
       "fee_hint": "oracle"
     }' \
     https://sandbox.korenet.internal/v1/external-anchors/ethereum_adapter_nethereum/anchor
```

Record the `ethereum_adapt_id`. Verify `state_code=2` (PENDING) and that `max_fee_gwei` in the response matches the oracle recommendation within 5%.

**Step 3 — Poll for confirmation.**

Poll the Ethereum adapter evidence endpoint every 30 seconds for up to 20 minutes. Record the state transition timeline. Confirm `confirmation_depth` reaches 12 and `state_code=3` (CONFIRMED).

**Step 4 — Verify `ExternalChainObserver` co-signature.**

```bash
curl -s -H "Authorization: LICK {candidate_lick_token}" \
     -H "X-Kore-Corridor: EA-L01-SANDBOX-{cohort-ref}" \
     https://sandbox.korenet.internal/v1/external-anchors/ethereum_adapter_nethereum/evidence/{ethereum_adapt_id}
```

Confirm `observer_signature` is non-null once `state_code=3`. Note that `state_code=4` (FINALIZED) requires `observer_signature` to be present.

**Step 5 — Simulate fee ceiling breach.**

```bash
curl -s -H "Authorization: LICK {candidate_lick_token}" \
     -H "X-Kore-Corridor: EA-L01-SANDBOX-{cohort-ref}" \
     "https://sandbox.korenet.internal/v1/external-anchors/ethereum_adapter_nethereum/fee-market?simulate_spike=220"
```

Record the response. Confirm `FEE_CEILING_BREACH=true` and `fallback_chain=tron`. Describe in the exercise log what action an operator must take when this condition is real (obtain Corridor Chamber waiver for emergency fee ceiling increase, or execute TRON fallback via `CrossChainBridgePosture`).

**Step 6 — Evidence bundle.**

Produce the exercise evidence bundle: fee-market oracle record with manual calculation verification, `ethereum_adapt_id` with confirmed fee values, state-transition timeline, `observer_signature` record, fee ceiling breach simulation record, and self-assessment commentary on the `FeeMarketOracle` logic, the 1.25x multiplier, the 2 gwei priority fee, and the fee ceiling breach response.

#### Pass criteria

| Criterion | Marks |
|---|---|
| Oracle consultation record with manual calculation verified | 10 |
| Ethereum anchor confirmed at depth 12 | 10 |
| `ExternalChainObserver` co-signature present at CONFIRMED | 10 |
| Fee ceiling breach simulation correctly observed and documented | 10 |
| Self-assessment commentary demonstrates understanding of pillar 3 | 10 |

Total: 50 marks. Pass: 30 marks.


### Exercise L-04 — `ReorgWindow` Configuration and TRON Confirmation (Pillar 4)

**Duration.** 60 minutes.
**Learning outcomes assessed.** LO-EA-A-07, LO-EA-A-08.
**Module focus.** TRON adapter.
**Pillar.** 4 — Re-org tolerance and confirmation depth discipline.

#### Objective

The candidate submits a TRON anchor transaction, observes the TRON confirmation state machine to `state_code=4` (FINALIZED), and documents the re-org window behaviour. The candidate also simulates a TRON network pause scenario and describes the waiver procedure.

#### Setup

- Sandbox TRON environment is running at 3-second block time.
- `ReorgWindow` is configured at the sovereign default of 19 blocks.
- Candidate's LICK key is loaded.

#### Step-by-step procedure

**Step 1 — Query TRON re-org status.**

```bash
curl -s -H "Authorization: LICK {candidate_lick_token}" \
     -H "X-Kore-Corridor: EA-L01-SANDBOX-{cohort-ref}" \
     https://sandbox.korenet.internal/v1/external-anchors/tron_adapter/reorg-status
```

Record `reorg_window_blocks`, `current_block_height`, and `network_risk_level`.

**Step 2 — Submit TRON anchor.**

```bash
curl -s -X POST \
     -H "Authorization: LICK {candidate_lick_token}" \
     -H "X-Kore-Corridor: EA-L01-SANDBOX-{cohort-ref}" \
     -H "Content-Type: application/json" \
     -d '{
       "chain_type": "tron",
       "root_hash": "{root_hash_for_l04}",
       "corridor_ref": "EA-L01-SANDBOX-{cohort-ref}",
       "persona_ref": "{candidate_koreid}"
     }' \
     https://sandbox.korenet.internal/v1/external-anchors/tron_adapter/anchor
```

Record the `tron_adapter_id`, `tron_tx_hash`, and initial `state_code`.

**Step 3 — Poll for confirmation.**

Poll every 30 seconds for up to 20 minutes. Record the timeline. Confirm `confirmation_depth` reaches 19 and `state_code=3` (CONFIRMED). Continue polling until `state_code=4` (FINALIZED) is observed.

**Step 4 — Query the confirmation endpoint directly.**

```bash
curl -s -H "Authorization: LICK {candidate_lick_token}" \
     -H "X-Kore-Corridor: EA-L01-SANDBOX-{cohort-ref}" \
     "https://sandbox.korenet.internal/v1/external-anchors/tron_adapter/confirmation/{tron_tx_hash}"
```

Record `confirmation_depth` and `finalized` flag.

**Step 5 — Simulate TRON network pause.**

The invigilator triggers a simulated TRON network pause in the sandbox. The candidate monitors the `reorg-status` endpoint for 3 minutes and documents the pause observation: block production stops, `network_risk_level` increases, `current_block_height` stops incrementing. The candidate then describes in the exercise log: (a) the waiver procedure (`compaction_lag_waiver` document, LICK-signed, anchored on KoreChain); (b) the escalation path to the Corridor Chamber; (c) when block production resumes, the procedure to confirm that no re-org has invalidated any pending anchors.

**Step 6 — Evidence bundle.**

Produce the exercise evidence bundle: initial re-org status record, `tron_adapter_id` with state-transition timeline to FINALIZED, direct confirmation endpoint response, network pause observation records (3 minutes of polls), waiver procedure documentation, and self-assessment commentary on the `ReorgWindow` concept, the TRON confirmation depth, the CONFIRMED/FINALIZED distinction, and the network pause procedure.

#### Pass criteria

| Criterion | Marks |
|---|---|
| TRON confirmation timeline accurate to FINALIZED | 10 |
| `confirmation_depth=19` observed at CONFIRMED transition | 10 |
| Network pause observation complete (3 minutes recorded) | 10 |
| Waiver procedure described correctly | 10 |
| Self-assessment commentary demonstrates understanding of pillar 4 | 10 |

Total: 50 marks. Pass: 30 marks.


### Exercise L-05 — `BitcoinOpReturn` Forensic Retrieval (Pillar 5)

**Duration.** 60 minutes.
**Learning outcomes assessed.** LO-EA-A-09, LO-EA-A-10.
**Module focus.** KoreChain.
**Pillar.** 5 — Chain-specific forensics and evidence retrieval.

#### Objective

The candidate retrieves the forensic evidence for a completed Bitcoin anchor by traversing the `ForensicLedger`, retrieving the raw OP_RETURN payload from the sandbox Bitcoin full node, verifying the HMAC-SHA256, and producing an attested forensic record.

#### Setup

The invigilator provides:
- A completed Bitcoin anchor record with `state_code=4` (FINALIZED) and a known `korechain_id` (designated `L05-FORENSIC-ID`).
- The `btc_tx_hash` for the anchor transaction.
- The KoreChain root hash that should be present in the OP_RETURN payload.

#### Step-by-step procedure

**Step 1 — Query the `ForensicLedger`.**

```bash
curl -s -H "Authorization: LICK {candidate_lick_token}" \
     -H "X-Kore-Corridor: EA-L01-SANDBOX-{cohort-ref}" \
     "https://sandbox.korenet.internal/v1/external-anchors/bitcoin_adapter_nethereum_nbitcoin_variants/evidence/{L05-FORENSIC-ID}"
```

Record `btc_tx_hash`, `btc_block_height`, `opreturn_payload_hex`, `hmac_body`, and `lick_signature`.

**Step 2 — Retrieve raw Bitcoin transaction from full node.**

```bash
bitcoin-cli -rpcconnect=sandbox-btc.korenet.internal \
            -rpcport=18443 \
            -rpcuser=sandbox \
            -rpcpassword={provided_in_exercise_brief} \
            getrawtransaction {btc_tx_hash} true
```

Record the full raw transaction output. Locate the OP_RETURN output (identified by `"type": "nulldata"` in the output scriptPubKey). Extract the `asm` field — it should contain `OP_RETURN {payload_hex}`.

**Step 3 — Verify the OP_RETURN payload.**

Verify that the extracted `payload_hex` from the Bitcoin node matches `opreturn_payload_hex` from the `ForensicLedger` record. Any discrepancy is a finding — document it, preserve state, and escalate to the invigilator.

**Step 4 — Verify the HMAC-SHA256.**

Using the `hmac_body` field from the ForensicLedger record:

```bash
echo -n "{hmac_input_string_per_exercise_brief}" | openssl dgst -sha256 -hmac "{hmac_key_per_exercise_brief}"
```

Confirm the output matches the first 64 characters of `hmac_body`. Document the verification result.

**Step 5 — Verify the KoreChain root.**

Confirm that the first 32 bytes of the decoded OP_RETURN payload match the known KoreChain root hash provided by the invigilator.

**Step 6 — Produce attested forensic record.**

```bash
curl -s -X POST \
     -H "Authorization: LICK {candidate_lick_token}" \
     -H "X-Kore-Corridor: EA-L01-SANDBOX-{cohort-ref}" \
     -H "Content-Type: application/json" \
     -d '{
       "evidence_id": "{L05-FORENSIC-ID}",
       "forensic_action": "opreturn_verification",
       "verification_result": "pass",
       "hmac_verified": true,
       "root_verified": true,
       "operator_persona": "{candidate_koreid}",
       "notes": "OP_RETURN payload verified against ForensicLedger record and KoreChain root."
     }' \
     https://sandbox.korenet.internal/v1/external-anchors/korechain/attest
```

Record the attestation `korechain_id` and verify it is anchored on KoreChain.

**Step 7 — Evidence bundle.**

Produce the exercise evidence bundle: `ForensicLedger` query response, raw Bitcoin transaction excerpt (OP_RETURN output only), HMAC-SHA256 verification command and output, root hash verification record, attestation `korechain_id`, and self-assessment commentary on the forensic retrieval path, the `BitcoinOpReturn` mechanism, and the 80-byte OP_RETURN limit.

#### Pass criteria

| Criterion | Marks |
|---|---|
| ForensicLedger query returns correct record | 10 |
| Raw Bitcoin transaction retrieved and OP_RETURN extracted | 10 |
| HMAC-SHA256 verification completed and result documented | 10 |
| Attestation record produced and anchored | 10 |
| Self-assessment commentary demonstrates understanding of pillar 5 | 10 |

Total: 50 marks. Pass: 30 marks.


### Exercise L-06 — `EthereumAnchorContract` Governance and Recovery (Pillar 6)

**Duration.** 60 minutes.
**Learning outcomes assessed.** LO-EA-A-11, LO-EA-A-12.
**Module focus.** Bitcoin adapter (Nethereum/NBitcoin variants).
**Pillar.** 6 — Recovery under external network stress.

#### Objective

The candidate simulates a Bitcoin network unavailability scenario, observes the cross-chain fallback routing to the `EthereumAnchorContract`, and verifies the governance evidence produced by the cross-chain bridge. The candidate demonstrates understanding of the `EthereumAnchorContract` governance mechanism and the recovery procedure.

#### Setup

The invigilator puts the sandbox Bitcoin network in a paused state before the exercise starts. The candidate is not informed of this until Step 1.

#### Step-by-step procedure

**Step 1 — Attempt Bitcoin anchor submission.**

```bash
curl -s -X POST \
     -H "Authorization: LICK {candidate_lick_token}" \
     -H "X-Kore-Corridor: EA-L01-SANDBOX-{cohort-ref}" \
     -H "Content-Type: application/json" \
     -d '{
       "chain_type": "bitcoin",
       "root_hash": "{root_hash_for_l06}",
       "corridor_ref": "EA-L01-SANDBOX-{cohort-ref}",
       "persona_ref": "{candidate_koreid}"
     }' \
     https://sandbox.korenet.internal/v1/external-anchors/korechain/anchor
```

Record the response. The Bitcoin adapter should return an error indicating network unavailability. Record the exact error code and reason field.

**Step 2 — Identify the `CrossChainBridgePosture` fallback.**

```bash
curl -s -H "Authorization: LICK {candidate_lick_token}" \
     -H "X-Kore-Corridor: EA-L01-SANDBOX-{cohort-ref}" \
     "https://sandbox.korenet.internal/v1/external-anchors/ethereum_adapter_nethereum/status"
```

Confirm the Ethereum adapter is operational and the `CrossChainBridgePosture` routes Bitcoin fallback to Ethereum.

**Step 3 — Submit via Ethereum fallback.**

```bash
curl -s -X POST \
     -H "Authorization: LICK {candidate_lick_token}" \
     -H "X-Kore-Corridor: EA-L01-SANDBOX-{cohort-ref}" \
     -H "Content-Type: application/json" \
     -d '{
       "chain_type": "ethereum_fallback",
       "original_chain": "bitcoin",
       "root_hash": "{root_hash_for_l06}",
       "corridor_ref": "EA-L01-SANDBOX-{cohort-ref}",
       "persona_ref": "{candidate_koreid}"
     }' \
     https://sandbox.korenet.internal/v1/external-anchors/korechain/anchor
```

Record the `korechain_id`, `ethereum_adapt_id`, and `contract_address`. Verify `chain_type=ethereum_fallback`.

**Step 4 — Verify the `EthereumAnchorContract` commitment.**

```bash
curl -s -H "Authorization: LICK {candidate_lick_token}" \
     -H "X-Kore-Corridor: EA-L01-SANDBOX-{cohort-ref}" \
     "https://sandbox.korenet.internal/v1/external-anchors/ethereum_adapter_nethereum/contract/roots?last=5"
```

Verify the root hash appears in the most recent committed roots list.

**Step 5 — Document the recovery procedure.**

In the exercise log, document the complete recovery procedure: (a) Bitcoin network unavailability detected; (b) `CrossChainBridgePosture` consulted — fallback chain is Ethereum; (c) anchor submitted via Ethereum fallback; (d) Ethereum confirmation at depth 12; (e) Bitcoin network resumes — no re-submission required as the anchor is already confirmed on Ethereum; (f) compaction lag documented and `compaction_lag_waiver` filed.

**Step 6 — Evidence bundle.**

Produce the exercise evidence bundle: Bitcoin failure response, Ethereum fallback submission record, `EthereumAnchorContract` roots query, recovery procedure documentation, and self-assessment commentary on the `EthereumAnchorContract` concept, the Corridor Chamber upgrade governance, and the cross-chain bridge recovery scenario.

#### Pass criteria

| Criterion | Marks |
|---|---|
| Bitcoin unavailability correctly identified from response | 10 |
| Ethereum fallback submission produces `ethereum_adapt_id` | 10 |
| EthereumAnchorContract root verified in committed roots list | 10 |
| Recovery procedure documented in correct sequence | 10 |
| Self-assessment commentary demonstrates understanding of pillar 6 | 10 |

Total: 50 marks. Pass: 30 marks.


### Exercise L-07 — `AnchorWallet` Governance and Signing Ceremony (Pillar 2)

**Duration.** 60 minutes.
**Learning outcomes assessed.** LO-EA-A-04, LO-EA-A-08.
**Module focus.** TRON adapter; cross-module wallet governance.
**Pillar.** 2 — Anchor transaction lifecycle — submit, confirm, prove.

#### Objective

The candidate observes a complete `AnchorWallet` signing ceremony, documents the 3-of-5 threshold mechanics, and verifies the evidence record produced by the signing event. The candidate also simulates a `SIGNING_QUORUM_FAILURE` and describes the corridor suspension consequence.

#### Setup

The sandbox `AnchorWallet` signing ceremony simulator is active. The invigilator provides the signing ceremony reference ID for a pending TRON anchor transaction (`L07-WALLET-ID`).

#### Step-by-step procedure

**Step 1 — Inspect the pending signing request.**

```bash
curl -s -H "Authorization: LICK {candidate_lick_token}" \
     -H "X-Kore-Corridor: EA-L01-SANDBOX-{cohort-ref}" \
     "https://sandbox.korenet.internal/v1/external-anchors/tron_adapter/evidence/{L07-WALLET-ID}"
```

Record `state_code`, `wallet_ref`, and `anchor_pending`. Confirm the transaction is in PENDING state awaiting wallet signature.

**Step 2 — Observe the signing ceremony.**

The sandbox signing ceremony simulator issues partial signatures from three of five key custodians sequentially. The candidate monitors the signing ceremony endpoint and records when each partial signature is received:

```bash
curl -s -H "Authorization: LICK {candidate_lick_token}" \
     -H "X-Kore-Corridor: EA-L01-SANDBOX-{cohort-ref}" \
     "https://sandbox.korenet.internal/v1/external-anchors/tron_adapter/wallet/{L07-WALLET-ID}/signing-status"
```

Poll every 20 seconds and record: timestamp, `signatures_received`, `threshold_met`, and `combined_signature_status`.

**Step 3 — Verify transaction submission on threshold completion.**

Once `threshold_met=true`, confirm the TRON transaction is broadcast:

```bash
curl -s -H "Authorization: LICK {candidate_lick_token}" \
     -H "X-Kore-Corridor: EA-L01-SANDBOX-{cohort-ref}" \
     "https://sandbox.korenet.internal/v1/external-anchors/tron_adapter/evidence/{L07-WALLET-ID}"
```

Record the transition from PENDING to ACCEPTED (state_code=1) and note the `tron_tx_hash`.

**Step 4 — Simulate `SIGNING_QUORUM_FAILURE`.**

The invigilator triggers the `SIGNING_QUORUM_FAILURE` simulator for a new pending transaction (`L07-QUORUM-FAIL-ID`). The candidate observes:

```bash
curl -s -H "Authorization: LICK {candidate_lick_token}" \
     -H "X-Kore-Corridor: EA-L01-SANDBOX-{cohort-ref}" \
     "https://sandbox.korenet.internal/v1/external-anchors/tron_adapter/evidence/{L07-QUORUM-FAIL-ID}"
```

Confirm `state_code=5` (STUCK), `reason=signing_quorum_failure`. Record the Sentinel `CASE_ELEVATED` reference if present.

**Step 5 — Document the corridor suspension consequence.**

In the exercise log, describe: (a) `SIGNING_QUORUM_FAILURE` detected; (b) Sentinel `CASE_ELEVATED` opened; (c) corridor suspended for affected asset class; (d) escalation to Corridor Chamber with quorum failure reference; (e) re-establishment procedure once quorum is restored (minimum 3 custodians confirm availability; new signing ceremony initiated; LICK-signed compaction lag waiver filed).

**Step 6 — Evidence bundle.**

Produce the exercise evidence bundle: signing ceremony timeline (partial signatures, threshold, broadcast), quorum failure observation record, corridor suspension documentation, escalation procedure notes, and self-assessment commentary on `AnchorWallet` governance, the 3-of-5 threshold, and the `SIGNING_QUORUM_FAILURE` consequence.

#### Pass criteria

| Criterion | Marks |
|---|---|
| Signing ceremony timeline complete (3 partial signatures, threshold, broadcast) | 10 |
| Transaction transitions from PENDING to ACCEPTED on threshold | 10 |
| SIGNING_QUORUM_FAILURE observed and Sentinel reference recorded | 10 |
| Corridor suspension procedure documented in correct sequence | 10 |
| Self-assessment commentary demonstrates understanding of AnchorWallet governance | 10 |

Total: 50 marks. Pass: 30 marks.


### Exercise L-08 — `AnchorRateLimit`, `SovereignBudgetBook`, and Fee Governance (Pillar 3)

**Duration.** 60 minutes.
**Learning outcomes assessed.** LO-EA-A-05, LO-EA-A-06.
**Module focus.** Bitcoin adapter (Nethereum/NBitcoin variants).
**Pillar.** 3 — Fee market posture and sovereign budget envelope.

#### Objective

The candidate queries the `AnchorRateLimit` and `SovereignBudgetBook` surfaces, submits anchors up to the rate limit, observes a `RATE_LIMIT_EXCEPTION`, and verifies the `SovereignBudgetBook` fee debit records. The candidate demonstrates understanding of the sovereign fee governance framework.

#### Setup

The sandbox rate limit is configured at 3 anchor submissions per 15-minute window for the exercise (burst mode). The `SovereignBudgetBook` has an allocation of 5,000 satoshis for the exercise window.

#### Step-by-step procedure

**Step 1 — Query the `SovereignBudgetBook` opening balance.**

```bash
curl -s -H "Authorization: LICK {candidate_lick_token}" \
     -H "X-Kore-Corridor: EA-L01-SANDBOX-{cohort-ref}" \
     "https://sandbox.korenet.internal/v1/external-anchors/bitcoin_adapter_nethereum_nbitcoin_variants/budget"
```

Record the `allocation_sat`, `spent_sat`, and `remaining_sat`.

**Step 2 — Submit three Bitcoin anchors (filling the rate limit).**

Submit three sequential Bitcoin anchor transactions. Between each submission, record the `SovereignBudgetBook` balance. After each anchor, query the status to confirm `state_code=2` (PENDING) and record the `total_fee_sat` and `budget_ref`.

**Step 3 — Attempt fourth submission — observe `RATE_LIMIT_EXCEPTION`.**

```bash
curl -s -X POST \
     -H "Authorization: LICK {candidate_lick_token}" \
     -H "X-Kore-Corridor: EA-L01-SANDBOX-{cohort-ref}" \
     -H "Content-Type: application/json" \
     -d '{
       "chain_type": "bitcoin",
       "root_hash": "{root_hash_extra}",
       "corridor_ref": "EA-L01-SANDBOX-{cohort-ref}",
       "persona_ref": "{candidate_koreid}"
     }' \
     https://sandbox.korenet.internal/v1/external-anchors/bitcoin_adapter_nethereum_nbitcoin_variants/anchor
```

Record the response: confirm `error=RATE_LIMIT_EXCEPTION` and the Sentinel alert reference.

**Step 4 — Verify `SovereignBudgetBook` debit records.**

```bash
curl -s -H "Authorization: LICK {candidate_lick_token}" \
     -H "X-Kore-Corridor: EA-L01-SANDBOX-{cohort-ref}" \
     "https://sandbox.korenet.internal/v1/external-anchors/bitcoin_adapter_nethereum_nbitcoin_variants/budget/debits"
```

Confirm three debit records corresponding to the three submitted anchors. Record `total_fee_sat` per record and verify the running balance in the `SovereignBudgetBook` is consistent.

**Step 5 — Document the rate limit waiver procedure.**

In the exercise log, describe: (a) `RATE_LIMIT_EXCEPTION` condition; (b) waiver procedure (Corridor Chamber request with documented operational justification; maximum burst of 3 per hour under waiver); (c) how the waiver is anchored on KoreChain; (d) what happens if the `SovereignBudgetBook` allocation is exhausted (anchor submissions suspended; Corridor Chamber notified; budget top-up required).

**Step 6 — Evidence bundle.**

Produce the exercise evidence bundle: opening budget balance, three anchor submission records with fee debits, rate limit exception response, budget debit log, rate limit waiver procedure documentation, and self-assessment commentary on `AnchorRateLimit`, `SovereignBudgetBook`, and the sovereign fee governance framework.

#### Pass criteria

| Criterion | Marks |
|---|---|
| Opening budget balance recorded | 5 |
| Three submissions succeed with fee debits recorded | 15 |
| Rate limit exception correctly observed and Sentinel reference noted | 10 |
| Budget debit log verified for consistency | 10 |
| Self-assessment commentary demonstrates understanding of fee governance | 10 |

Total: 50 marks. Pass: 30 marks.


### Exercise L-09 — `ChainSelectionMatrix` and `ForensicLedger` Cross-Chain Search (Pillar 1 / Pillar 5)

**Duration.** 60 minutes.
**Learning outcomes assessed.** LO-EA-A-01, LO-EA-A-09.
**Module focus.** KoreChain.
**Pillars.** 1 — Topology and custody; 5 — Chain-specific forensics.

#### Objective

The candidate queries the `ChainSelectionMatrix` for a given asset class, verifies that the matrix routes correctly to the primary and secondary chains, and then uses the `ForensicLedger` to locate all anchor evidence for a given root across all three external chains.

#### Setup

The sandbox `ChainSelectionMatrix` contains configurations for three asset classes: `EQUITY_SETTLEMENT`, `CURRENCY_RESERVE`, and `COMMODITY_TITLE`. The invigilator provides a KoreChain root hash that has been anchored on all three chains (`L09-ROOT`).

#### Step-by-step procedure

**Step 1 — Query the `ChainSelectionMatrix` for each asset class.**

```bash
curl -s -H "Authorization: LICK {candidate_lick_token}" \
     -H "X-Kore-Corridor: EA-L01-SANDBOX-{cohort-ref}" \
     "https://sandbox.korenet.internal/v1/external-anchors/korechain/chain-selection-matrix"
```

Record the primary, secondary, and fallback chain for each of the three asset classes.

**Step 2 — Attempt to anchor an un-ratified chain.**

```bash
curl -s -X POST \
     -H "Authorization: LICK {candidate_lick_token}" \
     -H "X-Kore-Corridor: EA-L01-SANDBOX-{cohort-ref}" \
     -H "Content-Type: application/json" \
     -d '{
       "chain_type": "unsupported_chain",
       "root_hash": "{root_hash_test}",
       "corridor_ref": "EA-L01-SANDBOX-{cohort-ref}",
       "persona_ref": "{candidate_koreid}"
     }' \
     https://sandbox.korenet.internal/v1/external-anchors/korechain/anchor
```

Confirm `state_code=0` (REJECTED) and `reason=chain_selection_violation`.

**Step 3 — Search the `ForensicLedger` for the provided root hash.**

```bash
curl -s -H "Authorization: LICK {candidate_lick_token}" \
     -H "X-Kore-Corridor: EA-L01-SANDBOX-{cohort-ref}" \
     "https://sandbox.korenet.internal/v1/external-anchors/korechain/forensic-ledger/search?root_hash={L09-ROOT}"
```

Record all entries returned: one per external chain where the root was anchored. For each entry, record: `chain_type`, `external_tx_hash`, `confirmation_depth`, `state_code`.

**Step 4 — Verify each chain's anchor independently.**

For each returned `external_tx_hash`, verify the anchor by querying the relevant adapter's confirmation endpoint.

**Step 5 — Evidence bundle.**

Produce the exercise evidence bundle: `ChainSelectionMatrix` query results, chain selection violation response, `ForensicLedger` cross-chain search results, per-chain confirmation verification, and self-assessment commentary on the `ChainSelectionMatrix` governance, Corridor Chamber ratification, the `chain_selection_violation` rejection, and the `ForensicLedger` cross-chain search.

#### Pass criteria

| Criterion | Marks |
|---|---|
| ChainSelectionMatrix queried for all three asset classes | 10 |
| Chain selection violation produced and recorded | 10 |
| ForensicLedger search returns entries for all three chains | 15 |
| Per-chain anchor verified independently | 10 |
| Self-assessment commentary demonstrates understanding of pillars 1 and 5 | 5 |

Total: 50 marks. Pass: 30 marks.


### Exercise L-10 — Evidence Envelope Assembly and Sovereign Submission (Pillar 7)

**Duration.** 60 minutes.
**Learning outcomes assessed.** LO-EA-A-13, LO-EA-A-14, LO-EA-A-15.
**Module focus.** All modules; cross-module evidence governance.
**Pillar.** 7 — Evidence must survive Board, regulator, and sovereign-auditor scrutiny.

#### Objective

The candidate assembles a complete evidence envelope from the evidence produced during exercises L-01 through L-05, verifies that every record is LICK-signed and anchored, and submits the envelope for sovereign review. The candidate demonstrates the ability to produce submission-ready evidence in response to a simulated Board inspection request.

#### Setup

The invigilator provides a simulated Board inspection request referencing:
- Corridor: `EA-L01-SANDBOX-{cohort-ref}`.
- Time window: the full exercise period.
- Required evidence: all anchor records for the corridor within the time window, with proof of LICK signing and KoreChain anchoring.

#### Step-by-step procedure

**Step 1 — Enumerate all records for the corridor.**

```bash
curl -s -H "Authorization: LICK {candidate_lick_token}" \
     -H "X-Kore-Corridor: EA-L01-SANDBOX-{cohort-ref}" \
     "https://sandbox.korenet.internal/v1/external-anchors/korechain/evidence/search?corridor_ref=EA-L01-SANDBOX-{cohort-ref}&page_size=500"
```

Record the total number of records, the distribution by `state_code`, and any records with `anchor_pending=true`.

**Step 2 — Identify and document any incomplete records.**

For each record with `anchor_pending=true` or missing `lick_signature`, produce a finding entry in the exercise log: `korechain_id`, `state_code`, `reason` (if known), and the sovereign consequence (not usable as evidence until anchor completes or signature is applied).

**Step 3 — Produce per-module evidence summary tables.**

For each of the four modules (KoreChain, Bitcoin adapter, Ethereum adapter, TRON adapter), produce a summary table: `module_id`, count of records by state code, minimum and maximum `recorded_at`, and compliance flag (all records at `state_code >= 3` and `anchor_pending=false`).

**Step 4 — Submit evidence envelope for sovereign review.**

```bash
curl -s -X POST \
     -H "Authorization: LICK {candidate_lick_token}" \
     -H "X-Kore-Corridor: EA-L01-SANDBOX-{cohort-ref}" \
     -H "Content-Type: application/json" \
     -d '{
       "inspection_ref": "{inspection_ref_from_invigilator}",
       "corridor_ref": "EA-L01-SANDBOX-{cohort-ref}",
       "time_window_start": "{exercise_start_timestamp}",
       "time_window_end": "{exercise_end_timestamp}",
       "total_records": {count},
       "incomplete_records": {incomplete_count},
       "per_module_summary": [...],
       "persona_ref": "{candidate_koreid}",
       "declaration": "I declare that the evidence contained in this envelope is complete, LICK-signed, and anchored on KoreChain to the best of my knowledge and in accordance with the Bond of Honour."
     }' \
     https://sandbox.korenet.internal/v1/external-anchors/korechain/review
```

Record the review submission `korechain_id` and confirm it is anchored on KoreChain.

**Step 5 — Identify regulatory implications.**

In the exercise log, for each finding from Step 2 (incomplete records), identify: which regulatory anchor(s) the incomplete record potentially breaches (FATF Rec 15: retention; MiCAR: audit trail completeness; UK FCA: evidence quality; MAS PS-N02: audit trail integrity; US FinCEN: record-keeping); and the Associate-tier response (escalate to Compliance Officer before close of operational day; do not submit incomplete evidence as compliant).

**Step 6 — Evidence bundle.**

Produce the exercise evidence bundle: corridor record enumeration, findings list for incomplete records, per-module evidence summary tables, evidence envelope submission record, regulatory implication analysis, and self-assessment commentary on pillar 7, the Bond of Honour declaration, and the regulatory consequence of incomplete evidence.

#### Pass criteria

| Criterion | Marks |
|---|---|
| Corridor record enumeration complete with state distribution | 10 |
| All incomplete records identified and findings documented | 10 |
| Per-module evidence summary tables produced | 10 |
| Evidence envelope submitted and anchored | 10 |
| Regulatory implication analysis covers all five regulatory anchors | 10 |

Total: 50 marks. Pass: 30 marks.


## PART B — Advanced Exercises

### Exercise L-ADV-01 — Cross-Module State Consistency and Atomicity (Pillars 1, 2, 7)

**Duration.** 90 minutes.
**Learning outcomes assessed.** LO-EA-A-01 through LO-EA-A-04, LO-EA-A-13.
**Module focus.** All four modules.
**Pillars.** 1 — Topology; 2 — Lifecycle; 7 — Evidence survival.

#### Objective

The candidate identifies a simulated cross-module state inconsistency (a record in CONFIRMED state on KoreChain but in PENDING state on the Bitcoin adapter), explains the sovereign consequence, and executes the correct reconciliation procedure. The candidate demonstrates understanding of cross-module atomicity discipline and its evidence implications.

#### Background doctrine

Every anchor record has a canonical state in the `KoreChain` module and a corresponding state in the relevant adapter module. The two states must be consistent at all times. A divergence constitutes a split-state condition, which is a sovereign evidence anomaly under pillar 2 (lifecycle) and a potential pillar 7 (evidence survival) breach if not reconciled before the record is used as evidence.

The reconciliation procedure is: (1) preserve the divergent state by recording both states in the exercise log; (2) do not use either record as evidence until reconciled; (3) query the `ForensicLedger` and external chain directly to establish ground truth; (4) escalate to the Practitioner supervisor with both records and the ground truth query; (5) the Practitioner supervisor initiates the sovereign reconciliation process; (6) the reconciled record is LICK-signed and anchored.

#### Setup

The invigilator has created a simulated split-state condition:
- `L-ADV-01-SPLIT-ID`: `state_code=3` (CONFIRMED) on KoreChain, `state_code=2` (PENDING) on Bitcoin adapter.

#### Step-by-step procedure

The candidate: queries both records; documents the divergence; performs the external chain query to establish ground truth; prepares a formal escalation document (minimum 400 words) explaining the split-state condition, the evidence consequence, the regulatory implications, and the recommended reconciliation procedure; submits the escalation as a signed `review` submission via the `korechain/review` endpoint.

#### Pass criteria

| Criterion | Marks |
|---|---|
| Both divergent records identified and documented | 10 |
| External chain ground truth query performed | 10 |
| Evidence consequence correctly described | 10 |
| Regulatory implications identified for all five anchors | 15 |
| Escalation document (400+ words) submitted and anchored | 15 |
| Reconciliation procedure described in correct sequence | 10 |
| Evidence bundle complete | 5 |

Total: 75 marks. Pass: 45 marks.


### Exercise L-ADV-02 — Evidence Recovery Kit Execution Simulation (Pillars 5, 7)

**Duration.** 90 minutes.
**Learning outcomes assessed.** LO-EA-A-09, LO-EA-A-10, LO-EA-A-13, LO-EA-A-14.
**Module focus.** KoreChain; all three adapter modules.
**Pillars.** 5 — Chain forensics; 7 — Evidence survival.

#### Objective

The candidate simulates the invocation of the `EvidenceRecoveryKit` for a corrupted evidence record across all three external chains. The candidate does not invoke the kit independently (that is Practitioner scope) but prepares and submits a complete invocation request package that a Practitioner can execute, demonstrating that the candidate understands every step of the kit and can prepare the necessary artefacts.

#### Background doctrine

The `EvidenceRecoveryKit` is invoked when a KoreChain record's `anchor_tx_id` cannot be resolved, the record's HMAC fails verification, or a regulator requests reconstruction from first principles. The invocation procedure: (1) query the `ForensicLedger` for the `external_tx_hash` of the target record on each chain; (2) retrieve the raw transaction from the external chain full node using chain-specific CLI commands; (3) verify the HMAC-SHA256 of the extracted payload against the KoreChain record; (4) produce an attested reconstruction record signed by a Practitioner and countersigned by a Sovereign Auditor.

Associates prepare the invocation request package — all artefacts the Practitioner needs to complete the kit execution — but do not execute Steps 2 and 4 themselves.

#### Setup

The invigilator provides three corrupted evidence record IDs — one per chain — with known `external_tx_hash` values. The HMAC verification values are provided in the exercise brief.

#### Step-by-step procedure

The candidate: queries all three `ForensicLedger` records; prepares per-chain raw transaction retrieval command stubs (with all parameters filled in but not executed, as the candidate does not have full-node access at Associate tier); calculates the expected HMAC-SHA256 for each record and documents the verification procedure; produces a formal invocation request document (minimum 500 words) addressed to the Practitioner supervisor; and submits the request package as a signed `review` submission.

#### Pass criteria

| Criterion | Marks |
|---|---|
| Three ForensicLedger records queried and documented | 10 |
| Per-chain retrieval command stubs correctly parameterised | 15 |
| HMAC-SHA256 calculation procedure documented for all three | 15 |
| Invocation request document (500+ words) complete | 20 |
| Escalation obligation at Associate tier correctly stated | 5 |
| Evidence bundle complete | 10 |

Total: 75 marks. Pass: 45 marks.


### Exercise L-ADV-03 — Regulatory Anchor Application Under Compound Stress (All Pillars)

**Duration.** 90 minutes.
**Learning outcomes assessed.** LO-EA-A-11, LO-EA-A-12, LO-EA-A-13, LO-EA-A-14, LO-EA-A-15.
**Module focus.** All modules; regulatory doctrine.
**Pillars.** All seven pillars.

#### Objective

The candidate is presented with a compound operational scenario involving simultaneous Bitcoin fee ceiling breach, Ethereum `ExternalChainObserver` offline, and TRON `AnchorWallet` quorum failure. The candidate triage-prioritises the three conditions, applies all five regulatory anchors to each condition, produces a structured escalation pack for the Corridor Chamber, and demonstrates the ability to operate under Bond of Honour while multiple systems are impaired.

#### Background doctrine

Compound stress scenarios are where the Bond of Honour is most rigorously tested. The correct sovereign response to simultaneous failures is: (1) preserve all state before taking any remedial action; (2) triage by evidence consequence severity — a condition that renders evidence completely unusable is more severe than one that delays evidence production; (3) escalate all three conditions concurrently, with separate Sentinel cases per condition; (4) apply the most stringent applicable regulatory anchor to every incomplete record; (5) do not represent incomplete evidence as compliant; (6) document every decision and every inaction in the exercise log.

#### Setup

The invigilator triggers all three simulated conditions simultaneously at the exercise start.

#### Step-by-step procedure

The candidate: documents the initial state of all three impaired modules at T+0, T+5, and T+10 minutes; produces a triage priority ordering with justification; opens a structured Sentinel `CASE_ELEVATED` for each condition (three separate submissions); applies all five regulatory anchors to the evidence status under each condition; produces a compound escalation pack (minimum 800 words total) addressed to the Corridor Chamber; and submits the pack as a signed `review` submission.

The compound escalation pack must include: per-condition triage section (condition, evidence consequence, regulatory anchor applications, recommended action); cross-condition interaction analysis (how does the Bitcoin fee breach affect the Ethereum fallback path given the Observer is offline? How does the TRON quorum failure affect the budget envelope?); and a recommended corridor posture for the period until all three conditions are resolved.

#### Pass criteria

| Criterion | Marks |
|---|---|
| Initial state documented at T+0, T+5, T+10 for all three conditions | 10 |
| Triage priority ordering with justification | 10 |
| Three Sentinel CASE_ELEVATED submissions anchored | 10 |
| Regulatory anchor application for all five anchors × three conditions | 15 |
| Cross-condition interaction analysis (400+ words) | 15 |
| Recommended corridor posture with sovereign rationale | 10 |
| Evidence bundle complete | 5 |

Total: 75 marks. Pass: 45 marks.


## Appendix A — Common Error Codes and Sovereign Responses

| Error code | Meaning | Sovereign response |
|---|---|---|
| `payload_oversized` | `ExternalAnchorPayload` exceeds chain limit (Bitcoin: 80 bytes) | Truncate corridor reference; re-sign; re-submit; log rejected record |
| `chain_selection_violation` | Target chain not in `ChainSelectionMatrix` for asset class | Identify correct chain from matrix; re-submit on correct chain |
| `RATE_LIMIT_EXCEPTION` | Submission exceeds `AnchorRateLimit` window | Wait for rate window reset; document; file waiver if operationally urgent |
| `FEE_CEILING_BREACH` | Ethereum fee exceeds 200 gwei ceiling | Obtain Corridor Chamber waiver or route to TRON fallback |
| `SIGNING_QUORUM_FAILURE` | Fewer than 3 AnchorWallet custodians available | Open `CASE_ELEVATED`; suspend corridor; escalate to Corridor Chamber |
| `FeeMarketOracle timeout` | Oracle query returns no response | Use last valid oracle value (< 5 minutes old); log oracle timeout; escalate |
| `observer_unavailable` | ExternalChainObserver not responding | Log; escalate; record not finalisable until observer returns |
| `anchor_pending=true timeout` | Anchor SLO exceeded | Check external network; log compaction lag; file waiver; escalate |
| `state_code=5` (STUCK) | Transaction unconfirmed beyond operational window | Investigate fee; consider RBF (Bitcoin) or resubmit (Ethereum/TRON); escalate |
| `LICK signature invalid` | LICK key not loaded or corrupted | Reload LICK key; verify LICK health; re-sign request |
| `corridor entitlement denied` | Caller lacks `X-Kore-Corridor` entitlement | Verify entitlement configuration; contact invigilator |


## Appendix B — Pre-Flight Checklist (Abridged)

| Check | Command / Action |
|---|---|
| KoreID enrollment active | Verify via KoreID portal; confirm cohort assignment |
| LICK key loaded | `GET /v1/external-anchors/korechain/status` returns 200 with LICK-signed response |
| Sandbox corridor entitlement | `X-Kore-Corridor: EA-L01-SANDBOX-{cohort-ref}` accepted by gateway |
| Evidence bundle directory | `mkdir -p /home/candidate/evidence/{exercise-id}/` |
| Bond of Honour recitation | Recite aloud; invigilator records timestamp in exercise log |
| Exercise log initialised | Create `exercise-log.md` with exercise ID, start time, candidate KoreID, invigilator ID |
| All three module health checks | `GET .../korechain/status`, `...bitcoin.../status`, `...ethereum.../status`, `...tron.../status` all return `health=operational` |
