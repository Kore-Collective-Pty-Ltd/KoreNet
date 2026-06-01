# KoreChain-DLT — Bridge & Atomic Swap — Architect (KN-X-DLT-BAS) — Lab Runbook

## Abstract

This runbook governs all assessed laboratory exercises for the Bridge & Atomic Swap Architect track, credential `KN-X-DLT-BAS`, reference `KN-CM-DLT-BAS-X-001`. It defines the sovereign laboratory environment topology, the pre-flight checklist mandatory before each assessed session, the exercise specifications for L-01 through L-13, and the submission rubric applied by examiners. All exercises produce evidence artefacts that are evaluated against the doctrinal standards established in the KN-X-DLT-BAS Handbook.

The Bond of Honour is continuous and absolute. Candidates who produce fabricated evidence artefacts, manipulate environment state to simulate exercise completion, or collaborate impermissibly during individual exercises are subject to immediate credential suspension pending a Bond Court hearing.

---

## Sovereign Pillars

1. Sovereign evidence is produced by the system under test, not by the candidate. Candidates configure, trigger, and verify; they do not construct evidence records manually.
2. All exercise evidence is anchored on the KoreChain sandbox before submission. Unanchored evidence is not accepted.
3. Every exercise specifies a minimum evidence artefact set. Partial evidence packages result in partial marks per the rubric in Section 4.
4. The BridgeCustodyKey in the sandbox environment uses the test-grade SSS parameters (3-of-5 threshold; test HSMs). Candidates must not attempt to derive or inspect actual share material.
5. SwapTelemetry is always running. Candidates must verify the telemetry consumer is active before any exercise produces events.

---

## 1. Corridor Topology — KN-X-DLT-BAS Lab Environment

### 1.1 Sandbox architecture

The KN-X-DLT-BAS laboratory environment provides:

| Component | Instance | Purpose |
|---|---|---|
| KoreBridge | `korbridge-lab-01` | Primary bridge adapter host; processes originating and destination adapter operations |
| KoreVault | `korevault-lab-01` | Sovereign key and proposal custodian |
| KoreChain (sandbox) | `korechain-sb-01` | Anchor target; evidence compaction; BridgeAttestation |
| KoreNation (corridor plane) | `korenation-lab-01` | FATF Rec 16 gateway; CorridorWhitelist enforcement |
| Mock EVM chain | `mock-evm-01` | Simulates an account-based external spoke (Ethereum-compatible) |
| Mock UTXO chain | `mock-utxo-01` | Simulates a UTXO-based external spoke |
| SwapTelemetry consumer | `telemetry-lab-01` | Observability; alert generation; Sentinel feed |
| WitnessCommittee emulator | `wc-emulator-01` | Provides 5-key emulated WitnessCommittee for quorum exercises |

### 1.2 Corridor pairs active in the sandbox

| Corridor ref | Originating | Destination | Asset class | Finality depth |
|---|---|---|---|---|
| `EVM:KN:TOKEN` | `mock-evm-01` | `korechain-sb-01` | ERC-20 compatible token | 12 blocks |
| `KN:EVM:TOKEN` | `korechain-sb-01` | `mock-evm-01` | Sovereign token | 12 blocks |
| `UTXO:KN:BASE` | `mock-utxo-01` | `korechain-sb-01` | Base asset | 6 blocks |
| `KN:UTXO:BASE` | `korechain-sb-01` | `mock-utxo-01` | Sovereign base | 6 blocks |

### 1.3 Access

```bash
# Set environment variables before all lab sessions
export KN_LAB_BRIDGE_HOST=korbridge-lab-01.lab.korenet.internal
export KN_LAB_VAULT_HOST=korevault-lab-01.lab.korenet.internal
export KN_LAB_CHAIN_HOST=korechain-sb-01.lab.korenet.internal
export KN_LAB_NATION_HOST=korenation-lab-01.lab.korenet.internal
export KN_LAB_TELEMETRY_HOST=telemetry-lab-01.lab.korenet.internal
export KN_LAB_WC_HOST=wc-emulator-01.lab.korenet.internal
export KN_CANDIDATE_ID=<your-koreid>
```

---

## 2. Pre-Flight Checklist

All 15 items must be confirmed before any assessed exercise. Candidates record the confirmation status in the session header of their exercise submission.

1. KN_CANDIDATE_ID is set and matches the candidate's active `KN-X-DLT-BAS` enrolment.
2. `korbridge-lab-01` health check returns `200 OK`: `curl -sf http://$KN_LAB_BRIDGE_HOST/health`
3. `korevault-lab-01` health check returns `200 OK`: `curl -sf http://$KN_LAB_VAULT_HOST/health`
4. `korechain-sb-01` health check returns `200 OK`: `curl -sf http://$KN_LAB_CHAIN_HOST/health`
5. `korenation-lab-01` health check returns `200 OK`: `curl -sf http://$KN_LAB_NATION_HOST/health`
6. `telemetry-lab-01` health check returns `200 OK`: `curl -sf http://$KN_LAB_TELEMETRY_HOST/health`
7. `wc-emulator-01` health check returns `200 OK`: `curl -sf http://$KN_LAB_WC_HOST/health`
8. `mock-evm-01` is producing blocks (last block within 60 seconds): verified via `korecli chain-status --chain mock-evm-01`
9. `mock-utxo-01` is producing blocks (last block within 60 seconds): verified via `korecli chain-status --chain mock-utxo-01`
10. CorridorWhitelist contains all four active corridor pairs (Section 1.2) with status `active`: `korecli corridor list --env lab`
11. BridgeAttestation has a record in the last 20 minutes: `korecli attestation last --env lab`
12. SwapTelemetry is receiving heartbeat events from all four corridors: `korecli telemetry status --env lab`
13. The WitnessCommittee emulator has all five virtual members in `available` state: `korecli wc status --env lab`
14. No open `CASE_ELEVATED` alerts are active in the lab environment: `korecli sentinel list --env lab --level ELEVATED`
15. Candidate LICK signing key is loaded and accessible: `korecli lick test --key $KN_CANDIDATE_ID`

If any item returns a failure, the candidate must notify the Lab Supervisor before proceeding. Exercises submitted with a pre-flight failure on record are subject to evidence validity review.

---

## 3. Laboratory Exercises

### L-01 — HTLC Construction and Submission

**Objective.** Construct a valid SHA-256 HTLC for corridor `EVM:KN:TOKEN` and submit it to the KoreBridge adapter for `mock-evm-01`. Verify the HTLC is recorded in the BridgeInventory and anchored on KoreChain.

**Duration.** 25 minutes.

**Instructions.**
1. Generate a random 32-byte pre-image and compute its SHA-256 hash:
```bash
korecli htlc gen-preimage --out ./L01-preimage.bin
korecli htlc hash --in ./L01-preimage.bin --algorithm sha256 --out ./L01-hash.hex
```
2. Construct the HTLC parameters:
```bash
korecli htlc construct \
  --corridor EVM:KN:TOKEN \
  --amount 100 \
  --hash-file ./L01-hash.hex \
  --claim-window 3600 \
  --candidate-id $KN_CANDIDATE_ID \
  --out ./L01-htlc-params.json
```
3. Submit the HTLC to KoreBridge:
```bash
korecli bridge submit-htlc \
  --params ./L01-htlc-params.json \
  --env lab \
  --out ./L01-submission-result.json
```
4. Verify the HTLC appears in BridgeInventory:
```bash
korecli inventory get \
  --htlc-id $(jq -r .htlc_id ./L01-submission-result.json) \
  --env lab \
  --out ./L01-inventory-record.json
```
5. Retrieve the KoreChain anchor record:
```bash
korecli chain anchor-get \
  --tx-id $(jq -r .anchor_tx_id ./L01-inventory-record.json) \
  --env lab \
  --out ./L01-anchor-record.json
```

**Evidence artefacts required.**
- `L01-htlc-params.json` — constructed HTLC parameters
- `L01-submission-result.json` — KoreBridge submission result with `htlc_id`
- `L01-inventory-record.json` — BridgeInventory record
- `L01-anchor-record.json` — KoreChain anchor record

**Marking criteria.** Full marks (10) require: correct SHA-256 hash in the HTLC; `htlc_id` traceable through all four artefacts; anchor record `status = confirmed`; claim window within ADR-BAS-005 bounds.

---

### L-02 — SwapProposal Submission and State Verification

**Objective.** Submit a complete SwapProposal for the `EVM:KN:TOKEN` corridor, including a FATF Rec 16 Travel Rule payload, and verify the proposal is in `PENDING` state in KoreVault.

**Duration.** 20 minutes.

**Instructions.**
1. Construct the SwapProposal with Travel Rule payload:
```bash
korecli swap construct-proposal \
  --corridor EVM:KN:TOKEN \
  --amount 100 \
  --htlc-id <htlc_id from L-01> \
  --originator-vasp-id "VASPLABORIGINXX" \
  --beneficiary-vasp-id "VASPLABBENEFIXX" \
  --claim-window 3600 \
  --candidate-id $KN_CANDIDATE_ID \
  --out ./L02-proposal.json
```
2. Submit to KoreVault:
```bash
korecli vault submit-proposal \
  --proposal ./L02-proposal.json \
  --env lab \
  --out ./L02-vault-receipt.json
```
3. Retrieve the KoreVault state record:
```bash
korecli vault get-state \
  --swap-id $(jq -r .swap_id ./L02-vault-receipt.json) \
  --env lab \
  --out ./L02-state-record.json
```
4. Verify the KoreNation FATF status check record:
```bash
korecli nation fatf-check-record \
  --swap-id $(jq -r .swap_id ./L02-vault-receipt.json) \
  --env lab \
  --out ./L02-fatf-record.json
```

**Evidence artefacts required.**
- `L02-proposal.json` — SwapProposal with Travel Rule payload
- `L02-vault-receipt.json` — KoreVault receipt with `swap_id`
- `L02-state-record.json` — KoreVault state record showing `PENDING`
- `L02-fatf-record.json` — KoreNation FATF Rec 16 check record

**Marking criteria.** Full marks (10) require: Travel Rule payload fields present and non-empty; state is exactly `PENDING`; FATF check record status `passed`; all four artefacts reference the same `swap_id`.

---

### L-03 — Funding Confirmation and TIMELOCKED Transition

**Objective.** Simulate funding confirmation on `mock-evm-01` for the HTLC from L-01 and verify the SwapState transitions to `TIMELOCKED` in KoreVault.

**Duration.** 20 minutes.

**Instructions.**
1. Trigger the mock funding event on `mock-evm-01`:
```bash
korecli mock-chain fund-htlc \
  --chain mock-evm-01 \
  --htlc-id <htlc_id from L-01> \
  --amount 100 \
  --env lab \
  --out ./L03-mock-funding-event.json
```
2. Wait for finality (12 block confirmations on `mock-evm-01`):
```bash
korecli bridge wait-finality \
  --htlc-id <htlc_id from L-01> \
  --chain mock-evm-01 \
  --env lab \
  --out ./L03-finality-record.json
```
3. Verify the SwapState has transitioned to `TIMELOCKED`:
```bash
korecli vault get-state \
  --swap-id <swap_id from L-02> \
  --env lab \
  --out ./L03-timelocked-state.json
```
4. Retrieve the KoreBridge anchor record for the state transition:
```bash
korecli bridge get-transition-anchor \
  --swap-id <swap_id from L-02> \
  --from-state PENDING \
  --to-state TIMELOCKED \
  --env lab \
  --out ./L03-transition-anchor.json
```

**Evidence artefacts required.**
- `L03-mock-funding-event.json` — mock chain funding event
- `L03-finality-record.json` — finality confirmation record (12 blocks)
- `L03-timelocked-state.json` — KoreVault state record showing `TIMELOCKED`
- `L03-transition-anchor.json` — KoreChain anchor for the PENDING → TIMELOCKED transition

**Marking criteria.** Full marks (10) require: finality record shows exactly 12 confirmations; state is exactly `TIMELOCKED`; transition anchor `status = confirmed`; all artefacts reference the same `swap_id` and `htlc_id`.

---

### L-04 — Pre-image Claim and COMPLETED Transition

**Objective.** Submit the pre-image from L-01 to claim the HTLC and verify the SwapState transitions to `COMPLETED`.

**Duration.** 20 minutes.

**Instructions.**
1. Submit the pre-image to KoreBridge:
```bash
korecli bridge submit-claim \
  --htlc-id <htlc_id from L-01> \
  --preimage-file ./L01-preimage.bin \
  --env lab \
  --out ./L04-claim-result.json
```
2. Retrieve WitnessCommittee attestation:
```bash
korecli wc get-attestation \
  --swap-id <swap_id from L-02> \
  --operation claim \
  --env lab \
  --out ./L04-wc-attestation.json
```
3. Verify the SwapState has transitioned to `COMPLETED`:
```bash
korecli vault get-state \
  --swap-id <swap_id from L-02> \
  --env lab \
  --out ./L04-completed-state.json
```
4. Retrieve the BridgeInventory update record:
```bash
korecli inventory get-update \
  --swap-id <swap_id from L-02> \
  --event-type claim \
  --env lab \
  --out ./L04-inventory-update.json
```

**Evidence artefacts required.**
- `L04-claim-result.json` — claim submission result
- `L04-wc-attestation.json` — WitnessCommittee claim attestation (3-of-5 quorum)
- `L04-completed-state.json` — KoreVault state record showing `COMPLETED`
- `L04-inventory-update.json` — BridgeInventory update for the claim

**Marking criteria.** Full marks (10) require: pre-image hash matches the HTLC hash from L-01; WitnessCommittee attestation shows 3-of-5 quorum; state is exactly `COMPLETED`; BridgeInventory balance reflects the settled amount.

---

### L-05 — HTLC Expiry and REFUNDED Transition

**Objective.** Construct a new HTLC with a short ClaimProofWindow, allow it to expire without claiming, and verify the SwapRefundPath executes automatically and the SwapState transitions to `REFUNDED`.

**Duration.** 25 minutes.

**Instructions.**
1. Construct and submit a new HTLC with ClaimProofWindow of 1,800 seconds (minimum):
```bash
korecli htlc gen-preimage --out ./L05-preimage.bin
korecli htlc hash --in ./L05-preimage.bin --algorithm sha256 --out ./L05-hash.hex
korecli htlc construct \
  --corridor EVM:KN:TOKEN \
  --amount 50 \
  --hash-file ./L05-hash.hex \
  --claim-window 1800 \
  --candidate-id $KN_CANDIDATE_ID \
  --out ./L05-htlc-params.json
korecli bridge submit-htlc --params ./L05-htlc-params.json --env lab --out ./L05-submission.json
```
2. Create a SwapProposal and fund on mock chain:
```bash
korecli swap construct-proposal \
  --corridor EVM:KN:TOKEN --amount 50 \
  --htlc-id $(jq -r .htlc_id ./L05-submission.json) \
  --originator-vasp-id VASPLABORIGINXX --beneficiary-vasp-id VASPLABBENEFIXX \
  --claim-window 1800 --candidate-id $KN_CANDIDATE_ID \
  --out ./L05-proposal.json
korecli vault submit-proposal --proposal ./L05-proposal.json --env lab --out ./L05-vault-receipt.json
korecli mock-chain fund-htlc --chain mock-evm-01 --htlc-id $(jq -r .htlc_id ./L05-submission.json) --amount 50 --env lab --out ./L05-funding.json
korecli bridge wait-finality --htlc-id $(jq -r .htlc_id ./L05-submission.json) --chain mock-evm-01 --env lab --out ./L05-finality.json
```
3. Accelerate the lab clock to simulate expiry (lab environment only):
```bash
korecli lab advance-clock --swap-id $(jq -r .swap_id ./L05-vault-receipt.json) --to-expiry --env lab
```
4. Wait for SwapRefundPath auto-execution and retrieve records:
```bash
korecli bridge wait-refund --swap-id $(jq -r .swap_id ./L05-vault-receipt.json) --env lab --out ./L05-refund-record.json
korecli vault get-state --swap-id $(jq -r .swap_id ./L05-vault-receipt.json) --env lab --out ./L05-refunded-state.json
```

**Evidence artefacts required.**
- `L05-htlc-params.json`, `L05-submission.json` — HTLC construction and submission
- `L05-finality.json` — funding finality record
- `L05-refund-record.json` — SwapRefundPath execution record
- `L05-refunded-state.json` — KoreVault state record showing `REFUNDED`

**Marking criteria.** Full marks (10) require: refund execution record shows idempotency token (ReentrancyGuard); state is exactly `REFUNDED`; refund amount matches funded amount; anchor record `status = confirmed`.

---

### L-06 — BridgeAttestation Verification

**Objective.** Retrieve a BridgeAttestation record produced after a completed swap and verify it shows zero drift against the KoreChain anchor.

**Duration.** 15 minutes.

**Instructions.**
1. Retrieve the most recent BridgeAttestation record for the lab environment:
```bash
korecli attestation last --env lab --out ./L06-attestation.json
```
2. Verify the attestation against the KoreChain anchor:
```bash
korecli attestation verify \
  --attestation ./L06-attestation.json \
  --chain-host $KN_LAB_CHAIN_HOST \
  --env lab \
  --out ./L06-verification.json
```
3. Confirm the drift percentage:
```bash
jq '{drift_pct: .drift_percentage, result: .verification_result}' ./L06-verification.json
```

**Evidence artefacts required.**
- `L06-attestation.json` — BridgeAttestation record
- `L06-verification.json` — verification result

**Marking criteria.** Full marks (8) require: attestation is within the last 15 minutes of the submission timestamp; drift percentage is 0.00%; verification result is `clean`; anchor_tx_id in attestation is resolvable on KoreChain.

---

### L-07 — SovereignIntervention Invocation

**Objective.** Invoke a SovereignIntervention on a TIMELOCKED swap using a BridgeIncidentDossier and 4-of-5 WitnessCommittee quorum, and verify the Priority Anchor SLO.

**Duration.** 30 minutes.

**Instructions.**
1. Place a new swap in TIMELOCKED state (follow L-01 through L-03 for a new HTLC).
2. Open a BridgeIncidentDossier:
```bash
korecli incident open \
  --swap-id <new_swap_id> \
  --classification security_breach \
  --description "Lab exercise L-07: simulated pre-image custody concern" \
  --env lab \
  --out ./L07-dossier.json
```
3. Request 4-of-5 WitnessCommittee quorum for SovereignIntervention:
```bash
korecli wc request-quorum \
  --dossier-id $(jq -r .dossier_id ./L07-dossier.json) \
  --quorum-type sovereign_intervention \
  --env lab \
  --out ./L07-quorum-request.json
korecli wc emulate-quorum \
  --request-id $(jq -r .request_id ./L07-quorum-request.json) \
  --members 4 \
  --env lab \
  --out ./L07-quorum-result.json
```
4. Invoke SovereignIntervention:
```bash
korecli bridge sovereign-intervene \
  --swap-id <new_swap_id> \
  --dossier-id $(jq -r .dossier_id ./L07-dossier.json) \
  --quorum-id $(jq -r .quorum_id ./L07-quorum-result.json) \
  --env lab \
  --out ./L07-intervention-result.json
```
5. Retrieve the Priority Anchor record and verify the SLO:
```bash
korecli chain anchor-get \
  --tx-id $(jq -r .priority_anchor_tx_id ./L07-intervention-result.json) \
  --env lab \
  --out ./L07-priority-anchor.json
jq '{anchor_latency_s: .latency_s, slo_met: (.latency_s <= 30)}' ./L07-priority-anchor.json
```

**Evidence artefacts required.**
- `L07-dossier.json` — BridgeIncidentDossier
- `L07-quorum-result.json` — WitnessCommittee 4-of-5 quorum attestation
- `L07-intervention-result.json` — SovereignIntervention execution result
- `L07-priority-anchor.json` — Priority Anchor record with latency

**Marking criteria.** Full marks (12) require: dossier has all mandatory fields; quorum shows exactly 4 member signatures; final SwapState is `REFUNDED`; anchor latency_s ≤ 30 (SLO met).

---

### L-08 — PartialFillBuffer Exercise

**Objective.** Submit a SwapProposal with an amount below the corridor's minimum on-chain settlement threshold to exercise the PartialFillBuffer and verify the buffer record is created.

**Duration.** 20 minutes.

**Instructions.**
1. Query the minimum on-chain settlement threshold for the `EVM:KN:TOKEN` corridor:
```bash
korecli corridor get --corridor-ref EVM:KN:TOKEN --env lab | jq .min_onchain_settlement
```
2. Submit a SwapProposal for an amount below the threshold:
```bash
korecli swap construct-proposal \
  --corridor EVM:KN:TOKEN \
  --amount <value below threshold> \
  --originator-vasp-id VASPLABORIGINXX \
  --beneficiary-vasp-id VASPLABBENEFIXX \
  --claim-window 3600 \
  --candidate-id $KN_CANDIDATE_ID \
  --out ./L08-partial-proposal.json
korecli vault submit-proposal --proposal ./L08-partial-proposal.json --env lab --out ./L08-partial-receipt.json
```
3. Retrieve the PartialFillBuffer record:
```bash
korecli bridge partial-fill-get \
  --swap-id $(jq -r .swap_id ./L08-partial-receipt.json) \
  --env lab \
  --out ./L08-buffer-record.json
```
4. Query the corridor buffer fill percentage:
```bash
korecli bridge partial-fill-status --corridor EVM:KN:TOKEN --env lab --out ./L08-buffer-status.json
```

**Evidence artefacts required.**
- `L08-partial-proposal.json` — SwapProposal below minimum threshold
- `L08-partial-receipt.json` — vault receipt
- `L08-buffer-record.json` — PartialFillBuffer record
- `L08-buffer-status.json` — corridor buffer fill percentage

**Marking criteria.** Full marks (8) require: proposal amount is demonstrably below the minimum threshold; buffer record shows `buffered = true`; buffer fill percentage is within the non-alert range (< 80%); all artefacts reference the same `swap_id`.

---

### L-09 — BridgeAuditBundle Assembly

**Objective.** Assemble a complete BridgeAuditBundle for a COMPLETED swap (from L-01 through L-04) and verify the LICK signature and all anchor references.

**Duration.** 20 minutes.

**Instructions.**
1. Assemble the bundle:
```bash
korecli bridge-atomic-swap bundle \
  --swap-id <swap_id from L-02> \
  --corridor EVM:KN:TOKEN \
  --include-attestations \
  --include-telemetry \
  --env lab \
  --out ./L09-audit-bundle.zip
```
2. LICK-sign the bundle:
```bash
korecli lick sign \
  --key $KN_CANDIDATE_ID \
  --in ./L09-audit-bundle.zip \
  --out ./L09-signed-bundle.zip
```
3. Verify all anchor references in the bundle:
```bash
korecli bundle verify \
  --bundle ./L09-signed-bundle.zip \
  --chain-host $KN_LAB_CHAIN_HOST \
  --env lab \
  --out ./L09-verification-report.json
```

**Evidence artefacts required.**
- `L09-signed-bundle.zip` — LICK-signed BridgeAuditBundle
- `L09-verification-report.json` — verification report

**Marking criteria.** Full marks (10) require: bundle contains all required components (KoreBridge records, KoreVault records, KoreChain anchors, WitnessCommittee attestations, BridgeAttestation records, SwapTelemetry extract); LICK signature valid; all anchor references resolve; verification report result is `passed`.

---

### L-10 — CorridorWhitelist Validation Exercise

**Objective.** Attempt to submit a SwapProposal for a non-whitelisted corridor and verify the KoreNation gateway rejects the proposal with the correct `reason` code.

**Duration.** 15 minutes.

**Instructions.**
1. Construct a SwapProposal for a corridor not in the whitelist:
```bash
korecli swap construct-proposal \
  --corridor FAKE:KN:TOKEN \
  --amount 100 \
  --originator-vasp-id VASPLABORIGINXX \
  --beneficiary-vasp-id VASPLABBENEFIXX \
  --claim-window 3600 \
  --candidate-id $KN_CANDIDATE_ID \
  --out ./L10-invalid-proposal.json
```
2. Attempt submission:
```bash
korecli vault submit-proposal \
  --proposal ./L10-invalid-proposal.json \
  --env lab \
  --out ./L10-rejection-record.json || true
```
3. Verify the rejection reason code:
```bash
jq '{status: .status, reason: .reason, gateway: .rejected_by}' ./L10-rejection-record.json
```

**Evidence artefacts required.**
- `L10-invalid-proposal.json` — proposal with invalid corridor
- `L10-rejection-record.json` — rejection record with reason code

**Marking criteria.** Full marks (8) require: rejection status is `rejected`; reason code is `CORRIDOR_NOT_WHITELISTED`; rejected_by is `korenation-lab-01`; no partial acceptance has occurred; Sentinel CASE_OPEN record exists for the rejection attempt.

---

### L-11 — SwapTelemetry Latency Measurement

**Objective.** Execute a swap end-to-end (L-01 through L-04 pattern) and extract the SwapTelemetry operation records to measure the write operation latency against the 90-second SLO.

**Duration.** 25 minutes.

**Instructions.**
1. Execute a complete swap cycle (abbreviated):
```bash
korecli lab run-swap-cycle \
  --corridor EVM:KN:TOKEN \
  --amount 75 \
  --candidate-id $KN_CANDIDATE_ID \
  --env lab \
  --out ./L11-cycle-ids.json
```
2. Retrieve SwapTelemetry operation records:
```bash
korecli telemetry operations \
  --swap-id $(jq -r .swap_id ./L11-cycle-ids.json) \
  --env lab \
  --out ./L11-telemetry-ops.json
```
3. Extract latency measurements:
```bash
jq '[.operations[] | {op: .operation_type, latency_s: .anchor_latency_s, slo_met: (.anchor_latency_s <= 90)}]' ./L11-telemetry-ops.json > ./L11-latency-report.json
```

**Evidence artefacts required.**
- `L11-cycle-ids.json` — swap cycle identifiers
- `L11-telemetry-ops.json` — SwapTelemetry operation records
- `L11-latency-report.json` — latency analysis

**Marking criteria.** Full marks (10) require: all standard operations show `slo_met = true`; the latency report covers at least three operation types (submit, fund, claim); telemetry records are anchored on KoreChain.

---

### L-12 — FeeRouter Distribution Verification

**Objective.** Complete a swap and verify the FeeRouter fee distribution records in the BridgeInventory.

**Duration.** 15 minutes.

**Instructions.**
1. Use the COMPLETED swap from L-01 through L-04 (or run a new cycle).
2. Retrieve the FeeRouter distribution record:
```bash
korecli fee-router get \
  --swap-id <swap_id> \
  --env lab \
  --out ./L12-fee-record.json
```
3. Verify the split totals:
```bash
jq '{total_fee: .total_fee_amount, distributions: [.distributions[] | {recipient: .recipient_type, amount: .amount}], split_sum: ([.distributions[].amount] | add)}' ./L12-fee-record.json > ./L12-fee-summary.json
```

**Evidence artefacts required.**
- `L12-fee-record.json` — FeeRouter distribution record
- `L12-fee-summary.json` — split verification

**Marking criteria.** Full marks (8) require: split_sum equals total_fee_amount; all three distribution categories are present (operator, WitnessCommittee reserve, compliance reserve); fee record is anchored on KoreChain as part of the BridgeAttestation.

---

### L-13 — BridgeIncidentDossier Opening and Anchoring

**Objective.** Open a BridgeIncidentDossier for a simulated operational failure, populate all mandatory fields, anchor it on KoreChain, and verify the anchor within 24 hours simulation.

**Duration.** 20 minutes.

**Instructions.**
1. Open the dossier:
```bash
korecli incident open \
  --swap-id <any completed or timelocked swap_id> \
  --classification operational_failure \
  --description "Simulated attestation gap in lab exercise L-13" \
  --affected-corridors EVM:KN:TOKEN \
  --root-cause "BridgeAttestation monitor restarted during compaction window" \
  --remediation "Restart attestation monitor; verify gap coverage; update monitoring configuration" \
  --candidate-id $KN_CANDIDATE_ID \
  --env lab \
  --out ./L13-dossier.json
```
2. Anchor the dossier on KoreChain:
```bash
korecli incident anchor \
  --dossier-id $(jq -r .dossier_id ./L13-dossier.json) \
  --env lab \
  --out ./L13-anchor-record.json
```
3. Verify anchor status:
```bash
jq '{anchor_tx_id: .anchor_tx_id, status: .status, latency_s: .latency_s}' ./L13-anchor-record.json
```

**Evidence artefacts required.**
- `L13-dossier.json` — BridgeIncidentDossier with all mandatory fields populated
- `L13-anchor-record.json` — KoreChain anchor record

**Marking criteria.** Full marks (10) require: all mandatory dossier fields are non-empty; classification is a valid enum value; anchor status is `confirmed`; latency_s is within 24-hour simulation window; dossier references a real swap_id from the lab session.

---

## 4. Submission Rubric

### 4.1 Submission procedure

On completion of all exercises (or at the session time limit, whichever is earlier):
```bash
korecli lab submit \
  --candidate-id $KN_CANDIDATE_ID \
  --session-dir ./ \
  --preflight-record ./preflight-checklist.json \
  --env lab \
  --lick-sign \
  --out ./submission-receipt.json
```

The submission receipt is the candidate's evidence of timely submission. Submissions after the session clock expires receive zero marks for incomplete exercises.

### 4.2 Mark allocation

| Exercise | Marks | Pass threshold |
|---|---:|---:|
| L-01 — HTLC Construction | 10 | 7 |
| L-02 — SwapProposal Submission | 10 | 7 |
| L-03 — Funding and TIMELOCKED | 10 | 7 |
| L-04 — Claim and COMPLETED | 10 | 7 |
| L-05 — Expiry and REFUNDED | 10 | 7 |
| L-06 — BridgeAttestation | 8 | 6 |
| L-07 — SovereignIntervention | 12 | 8 |
| L-08 — PartialFillBuffer | 8 | 5 |
| L-09 — BridgeAuditBundle | 10 | 7 |
| L-10 — CorridorWhitelist | 8 | 5 |
| L-11 — Telemetry Latency | 10 | 7 |
| L-12 — FeeRouter | 8 | 5 |
| L-13 — IncidentDossier | 10 | 7 |
| **Total** | **124** | **80** |

Aggregate pass mark: 80 out of 124 (64.5%). Candidates failing fewer than four individual exercises may request a targeted re-sit on the failed exercises only, subject to Board of Examiners approval.

### 4.3 Evidence completeness deductions

Evidence completeness is assessed before marking criteria are applied. Deductions:

| Deficiency | Deduction |
|---|---|
| Missing required artefact | −3 marks per artefact |
| Artefact not LICK-signed | −2 marks per artefact |
| Anchor reference not resolvable on KoreChain | −3 marks per anchor |
| Pre-flight checklist item missing from submission | −1 mark per item |
| Submission after session clock expires | 0 marks for unsubmitted exercises |

### 4.4 Bond of Honour considerations

Examiners flag the following conditions for Bond of Honour review:
1. Evidence artefacts containing fabricated timestamp sequences.
2. Multiple candidates submitting identical HTLC pre-images or swap identifiers.
3. SwapTelemetry records inconsistent with the timing of submitted artefacts.
4. LICK signatures that do not verify against the candidate's registered KoreID.

Bond of Honour reviews are conducted by the Lead Faculty. Confirmed violations result in immediate credential suspension pending Bond Court hearing.

---

*Document class: KN-X-DLT-BAS Lab Runbook | Classification: Candidate and Faculty Facing | Credential pack: KN-CM-DLT-BAS-X-001 | Maintained by: Board of Examiners, KoreNet Academy*

## 5. Session Time Budget

The following time budget applies to all assessed `KN-X-DLT-BAS` laboratory sessions. Candidates must pace against this schedule. The Lab Supervisor announces elapsed time at the 90-minute mark.

| Exercise block | Exercises | Budget |
|---|---|---|
| Pre-flight | Checklist items 1–15 | 15 minutes |
| Core block A — Swap lifecycle | L-01, L-02, L-03, L-04, L-05 | 110 minutes |
| Core block B — Verification | L-06, L-09, L-10, L-11, L-12 | 75 minutes |
| Advanced block — Governance | L-07, L-08, L-13 | 70 minutes |
| Evidence bundle preparation | All exercises | 20 minutes |
| Submission | `korecli lab submit` | 10 minutes |
| **Total** | | **300 minutes (5 hours)** |

Candidates who complete Core blocks A and B ahead of schedule are encouraged to proceed to the Advanced block. The Advanced block exercises (L-07, L-08, L-13) are independently marked and a candidate may pass the assessed session without completing them, provided the aggregate mark from Core blocks meets the 80-mark threshold.

## 6. Re-sit Policy

A candidate who fails the assessed lab session may apply for a re-sit. Re-sit applications must be submitted to the Academy Registrar within 14 days of receiving the failing assessment result. Re-sit sessions are scheduled at the next available lab cohort date.

A candidate who fails more than four individual exercises is required to complete the full re-sit session. A candidate who fails four or fewer exercises may petition for a targeted re-sit covering only the failed exercises; the Board of Examiners reviews and approves targeted re-sit petitions within 10 business days.

A candidate may not sit the `KN-X-DLT-BAS` oral viva (04-mock-exam.md component 3) until the lab session is passed.

## 7. Examiner Notes

### 7.1 Before the session

1. Verify all sandbox components are at correct baseline state: `korecli lab reset --env lab --confirm`
2. Confirm the WitnessCommittee emulator is loaded with fresh test keys: `korecli wc emulator-reset --env lab`
3. Distribute candidate LICK test keys (one per candidate) via the Academy secure channel.
4. Confirm the lab clock accelerator is calibrated (used in L-05): `korecli lab clock-status --env lab`

### 7.2 During the session

1. Monitor the Sentinel dashboard for any CASE_ELEVATED alerts that may indicate sandbox instability.
2. If `mock-evm-01` or `mock-utxo-01` stops producing blocks, pause the session clock and notify the Lab Infrastructure team immediately.
3. Candidates may request a pre-flight check re-run if their environment becomes unstable during the session; the Lab Supervisor records the reason and the re-run result.

### 7.3 After the session

1. Run the post-session submission integrity check: `korecli lab submission-check --session-date <date> --env lab`
2. Flag any LICK signature mismatches to the Bond of Honour Officer before beginning marking.
3. Reset sandbox for the next session: `korecli lab reset --env lab --confirm`

---
*Document class: KN-X-DLT-BAS Lab Runbook | Classification: Candidate and Faculty Facing | Credential pack: KN-CM-DLT-BAS-X-001 | Maintained by: Board of Examiners, KoreNet Academy*

## 8. Frequently Asked Questions

**Q: May I use the pre-image from L-01 in subsequent exercises?**
Yes. The same pre-image may be reused across exercises within the same session. Candidates must track which HTLC each pre-image is associated with.

**Q: What happens if the mock-evm-01 chain resets during L-03?**
Notify the Lab Supervisor immediately. The block height resets. All finality records produced before the reset are invalid. The Lab Supervisor will add compensatory time equal to the elapsed exercise time.

**Q: Is the lab clock accelerator used automatically?**
No. The accelerator is invoked explicitly in L-05 only. For all other exercises, real lab time applies. Do not invoke korecli lab advance-clock outside of L-05 without Lab Supervisor approval.

**Q: What if the WitnessCommittee emulator does not return 4-of-5 quorum in L-07?**
Check emulator status: korecli wc emulator-status --env lab. If fewer than 5 members are available, notify the Lab Supervisor. A partial quorum result (3-of-5) will not satisfy L-07's marking criteria for SovereignIntervention.

**Q: May I submit artefacts after the session clock expires?**
No. Late submissions receive zero marks for all exercises not included in the on-time submission. Evidence artefacts not included in the korecli lab submit package are not accepted post-session.

---
*End of document — KN-X-DLT-BAS Lab Runbook*

## 9. Amendment Record

Amendments to this runbook are governed by the same procedure as the KN-X-DLT-BAS Handbook (Section 25). Exercise specifications and marking criteria changes require Board of Examiners ratification. Environment configuration and pre-flight checklist changes may be approved by the Lead Faculty with Board notification. All ratified amendments are anchored on KoreChain within 24 hours of ratification.

All amendments are numbered sequentially as LAB-BAS-AMD-NNN and referenced in the amendment record table appended to the foot of this document.
