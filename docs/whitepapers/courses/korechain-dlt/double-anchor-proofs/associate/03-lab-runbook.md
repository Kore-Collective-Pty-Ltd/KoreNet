# KoreChain-DLT — Double Anchor & Proofs — Associate
## 03 · Laboratory Runbook

**Credential reference:** `KN-CM-DLT-DAP-A-001`
**Classification:** Internal — Restricted to enrolled candidates and credentialled faculty
**Version:** 1.0

---

## Abstract

This runbook is the authoritative practical guide for the laboratory component of the `KN-A-DLT-DAP` Associate credential. It defines thirteen exercises spanning corridor onboarding, `DoubleAnchorReceipt` production, `AnchorCompactor` operations, proof generation and verification, retention-policy management, revocation workflows, `ChainWitness` monitoring, `HashChainLedger` integrity checks, `AuditBundleEnvelope` assembly, and three advanced sovereign scenarios. The laboratory session is assessed at 30% of the total credential score. Candidates must complete at minimum exercises L-01 through L-08 to pass. Exercises L-09 through L-10 constitute the distinction band. Exercises L-11 through L-13 are advanced and contribute to the High Distinction band.

---

## 1. Sovereign Pillars (Laboratory Edition)

The following six pillars govern every action taken in the laboratory session. Departure from any pillar during a live exercise is a Bond of Honour breach and results in immediate deduction.

1. **Atomic double anchor.** Every write produces both a database record and a chain anchor as a single atomic receipt. No exercise may leave a write without an anchor confirmation.
2. **Merkle root construction and witness retention.** Every batch compaction must produce a verifiable `MerkleRoot` and a corresponding `WitnessLedger` entry.
3. **Proof production and verification.** Every inclusion or exclusion proof produced during the session must pass `ForensicReplayKit` verification before the candidate marks the exercise complete.
4. **Proof retention, rotation, and revocation.** Any retention policy written must comply with the 7-year floor. Any revocation must include a Sovereign Auditor countersignature.
5. **Survival of evidence.** Evidence bundles must be complete before the session ends. Incomplete bundles are not credited.
6. **Audit-chain integrity.** No exercise may produce a `REPLAY_FAILED` result that is not reported and investigated before the session closes.

---

## 2. Corridor Topology

All laboratory exercises execute against the `korenet-lab` corridor. The corridor provides the following endpoints, which must be confirmed in the pre-flight checklist before any exercise begins.

| Endpoint | URI pattern | Purpose |
|---|---|---|
| KoreChain API | `https://korechain.korenet-lab.internal/api/v1` | DoubleAnchorReceipt writes and anchor queries |
| Validators API | `https://validators.korenet-lab.internal/api/v1` | ChainWitness and ForensicReplayKit |
| Fabric.Data API | `https://data.korenet-lab.internal/api/v1` | Proof production and retention policy |
| ProofPortal | `https://proofportal.korenet-lab.internal` | Evidence review and AuditBundleEnvelope export |
| Sentinel Dashboard | `https://sentinel.korenet-lab.internal` | SLO monitoring and CASE_ tracking |
| WitnessLedger | `https://witness.korenet-lab.internal/api/v1` | MerkleRoot and ChainWitness queries |

---

## 3. Pre-Flight Checklist

Complete all 15 items before beginning Exercise L-01. Record the result of each item in your Evidence Journal. A failing pre-flight requires a call to the corridor coordinator before proceeding.

1. Confirm the `korenet-lab` corridor status is `ACTIVE` on the Sentinel Dashboard.
2. Confirm your operator LICK token has been issued for this session and is correctly scoped to `korenet-lab`.
3. Confirm the LICK token's cryptographic method is SHA-256 or stronger (`lick_method` field in the token header).
4. Confirm NTP synchronisation is within ±1 second of UTC on the laboratory workstation.
5. Confirm `kubectl` is configured for the `korenet-lab` cluster and `kubectl get nodes` returns all nodes `Ready`.
6. Confirm the KoreChain API endpoint is reachable: `curl -s https://korechain.korenet-lab.internal/api/v1/health` must return `{"status":"ok"}`.
7. Confirm the Validators API endpoint is reachable using the same health check pattern.
8. Confirm the Fabric.Data API endpoint is reachable using the same health check pattern.
9. Confirm the ProofPortal is reachable and your session token allows login.
10. Confirm the Sentinel Dashboard shows no active `CASE_OPEN` or `CASE_ELEVATED` items on the `korenet-lab` corridor before your session begins.
11. Confirm the `AnchorCompactor` is not mid-run: `GET /api/v1/compactor/status` must return `{"state":"idle"}`.
12. Confirm the `ChainWitness` pool shows at least 4 of 5 witnesses online: `GET /api/v1/witnesses/status`.
13. Confirm your Evidence Journal is open and timestamped with the session start time in UTC.
14. Confirm your lab workstation has access to the `ForensicReplayKit` CLI tool: `forensic-replay --version` must return a version string.
15. Confirm your assessment submission folder is created and accessible: `~/lab-session-{date}/` with write permissions confirmed.

---

## 4. Laboratory Exercises

### L-01: Corridor Onboarding and LICK Verification

**Learning Outcomes:** LO-DAP-A-01, LO-DAP-A-02

**Time budget:** 10 minutes

**Objective.** Verify that the corridor is correctly onboarded, that the LICK token is valid, and that the operator's identity is correctly registered in the `WitnessLedger`.

**Procedure.**

Step 1. Retrieve the corridor manifest.

```bash
curl -s -H "Authorization: Bearer $LICK_TOKEN" \
  https://korechain.korenet-lab.internal/api/v1/corridor/manifest | jq .
```

Record `corridor_id`, `lick_floor`, and `lick_ceiling` in your Evidence Journal. Confirm `lick_floor` is `hmac-sha256` and `lick_ceiling` is `rsa-4096-hsm`.

Step 2. Verify the operator identity in the `WitnessLedger`.

```bash
curl -s -H "Authorization: Bearer $LICK_TOKEN" \
  https://witness.korenet-lab.internal/api/v1/operators/me | jq .
```

Confirm `operator_id`, `corridor_scope`, and `registered_at` are present. Record all three values.

Step 3. Inspect the LICK token header for cryptographic method.

```bash
echo $LICK_TOKEN | cut -d. -f1 | base64 -d | jq .
```

Confirm `lick_method` is `hmac-sha256` or stronger.

**Evidence required.** Screenshot or captured JSON of corridor manifest, operator identity record, and LICK header. All three must be present in your Evidence Journal.

**Marking.** Pass: all three evidence items present and `lick_floor` confirmed. Fail: any item missing or `lick_floor` below `hmac-sha256`.

---

### L-02: Write a DoubleAnchorReceipt and Verify the SLO

**Learning Outcomes:** LO-DAP-A-03, LO-DAP-A-04

**Time budget:** 15 minutes

**Objective.** Write a `DoubleAnchorReceipt` for a test record and confirm that the anchor confirmation arrives within the 90-second SLO.

**Procedure.**

Step 1. Generate a test payload UUID.

```bash
export PAYLOAD_UUID=$(python3 -c "import uuid; print(uuid.uuid4())")
echo $PAYLOAD_UUID
```

Step 2. Submit the write request and record the submission timestamp.

```bash
export WRITE_START=$(date -u +"%Y-%m-%dT%H:%M:%S.%3NZ")
curl -s -X POST -H "Authorization: Bearer $LICK_TOKEN" \
  -H "Content-Type: application/json" \
  -d "{\"payload_uuid\":\"$PAYLOAD_UUID\",\"payload_type\":\"lab-test\",\"payload_hash\":\"$(echo -n $PAYLOAD_UUID | sha256sum | cut -d' ' -f1)\"}" \
  https://korechain.korenet-lab.internal/api/v1/receipts | jq . > receipt.json
cat receipt.json
```

Record `receipt_id`, `state_code`, and `anchor_pending` from the response.

Step 3. Poll for anchor confirmation, checking every 10 seconds until either `anchor_pending` is `false` or 90 seconds have elapsed.

```bash
for i in $(seq 1 9); do
  sleep 10
  curl -s -H "Authorization: Bearer $LICK_TOKEN" \
    https://korechain.korenet-lab.internal/api/v1/receipts/$(jq -r .receipt_id receipt.json) \
    | jq '{receipt_id,state_code,anchor_pending,anchor_tx_id}'
done
```

Step 4. Record the anchor confirmation timestamp and compute elapsed seconds.

```bash
export ANCHOR_CONFIRMED=$(date -u +"%Y-%m-%dT%H:%M:%S.%3NZ")
echo "SLO elapsed: approx $(($(date -d "$ANCHOR_CONFIRMED" +%s) - $(date -d "$WRITE_START" +%s))) seconds"
```

**Evidence required.** Initial receipt JSON (with `anchor_pending: true`), final receipt JSON (with `anchor_pending: false` and `anchor_tx_id` populated), and computed elapsed seconds. Elapsed seconds must be ≤90.

**Marking.** Pass: anchor confirmed within 90 seconds and all evidence present. Partial: anchor confirmed after 90 seconds but within 180 seconds — note SLO breach in Evidence Journal and demonstrate CASE_OPEN report. Fail: anchor not confirmed within 180 seconds and no CASE_OPEN raised.

---

### L-03: AnchorCompactor Batch and MerkleRoot Verification

**Learning Outcomes:** LO-DAP-A-05, LO-DAP-A-06

**Time budget:** 20 minutes

**Objective.** Trigger an `AnchorCompactor` batch, retrieve the resulting `MerkleRoot`, and verify the root is recorded in the `WitnessLedger`.

**Procedure.**

Step 1. Write three additional test receipts using the procedure from L-02. Record all three `receipt_id` values.

Step 2. Trigger a compaction run.

```bash
curl -s -X POST -H "Authorization: Bearer $LICK_TOKEN" \
  https://korechain.korenet-lab.internal/api/v1/compactor/trigger | jq .
```

Record `compaction_id` and `triggered_at`.

Step 3. Poll for compaction completion (SLO: 300 seconds).

```bash
curl -s -H "Authorization: Bearer $LICK_TOKEN" \
  https://korechain.korenet-lab.internal/api/v1/compactor/$COMPACTION_ID \
  | jq '{compaction_id,state,merkle_root,completed_at}'
```

Step 4. Retrieve the `MerkleRoot` record from the `WitnessLedger`.

```bash
curl -s -H "Authorization: Bearer $LICK_TOKEN" \
  "https://witness.korenet-lab.internal/api/v1/roots?compaction_id=$COMPACTION_ID" | jq .
```

Confirm that the `merkle_root` from the compaction record matches the `root_hash` in the WitnessLedger entry. Confirm `witness_signatures` contains at least three entries (3-of-5 quorum).

**Evidence required.** Three receipt IDs, compaction trigger response, compaction completion record, WitnessLedger root record with witness signatures. Merkle root must match in both records.

**Marking.** Pass: root matches in both records and quorum ≥3. Fail: root mismatch or quorum <3.

---

### L-04: InclusionProof Generation and ForensicReplayKit Verification

**Learning Outcomes:** LO-DAP-A-07, LO-DAP-A-08

**Time budget:** 20 minutes

**Objective.** Request an `InclusionProof` for one of the receipts written in L-03 and verify it using the `ForensicReplayKit`.

**Procedure.**

Step 1. Request an inclusion proof for the first receipt from L-03.

```bash
export TARGET_RECEIPT_ID=<receipt_id_from_L03_step1>
curl -s -X POST -H "Authorization: Bearer $LICK_TOKEN" \
  -H "Content-Type: application/json" \
  -d "{\"receipt_id\":\"$TARGET_RECEIPT_ID\",\"proof_type\":\"inclusion\"}" \
  https://data.korenet-lab.internal/api/v1/proofs | jq . > inclusion_proof.json
cat inclusion_proof.json
```

Record `proof_id`, `proof_type`, `merkle_path`, and `root_hash`.

Step 2. Export the proof to a file for replay verification.

```bash
cp inclusion_proof.json ~/lab-session-$(date +%Y%m%d)/inclusion_proof_L04.json
```

Step 3. Run the `ForensicReplayKit` against the proof.

```bash
forensic-replay verify \
  --proof-file ~/lab-session-$(date +%Y%m%d)/inclusion_proof_L04.json \
  --witness-endpoint https://witness.korenet-lab.internal/api/v1 \
  --token $LICK_TOKEN
```

Confirm the output contains `result: REPLAY_VERIFIED`. Record the full output.

Step 4. Inspect the `ForensicReplayKit` verification record in the WitnessLedger.

```bash
forensic-replay get-record \
  --proof-id $(jq -r .proof_id inclusion_proof.json) \
  --witness-endpoint https://witness.korenet-lab.internal/api/v1 \
  --token $LICK_TOKEN | jq .
```

**Evidence required.** Inclusion proof JSON, `forensic-replay verify` output showing `REPLAY_VERIFIED`, and WitnessLedger verification record.

**Marking.** Pass: `REPLAY_VERIFIED` confirmed and all evidence present. Fail: `REPLAY_FAILED` or no verification record.

---

### L-05: ExclusionProof Generation and Contradiction Prevention

**Learning Outcomes:** LO-DAP-A-09

**Time budget:** 15 minutes

**Objective.** Request an `ExclusionProof` for a `receipt_id` that is not present in the compaction batch from L-03 and verify that the exclusion proof cannot be contradicted by requesting an inclusion proof for the same ID.

**Procedure.**

Step 1. Generate a new UUID that was not written in L-02 or L-03. This UUID must not appear in any batch.

```bash
export ABSENT_UUID=$(python3 -c "import uuid; print(uuid.uuid4())")
echo "Absent UUID: $ABSENT_UUID"
```

Step 2. Request an exclusion proof for the absent UUID against the compaction from L-03.

```bash
curl -s -X POST -H "Authorization: Bearer $LICK_TOKEN" \
  -H "Content-Type: application/json" \
  -d "{\"payload_uuid\":\"$ABSENT_UUID\",\"compaction_id\":\"$COMPACTION_ID\",\"proof_type\":\"exclusion\"}" \
  https://data.korenet-lab.internal/api/v1/proofs | jq . > exclusion_proof.json
cat exclusion_proof.json
```

Record `proof_id`, `boundary_lower`, and `boundary_upper`.

Step 3. Verify the exclusion proof using `ForensicReplayKit`.

```bash
forensic-replay verify \
  --proof-file exclusion_proof.json \
  --witness-endpoint https://witness.korenet-lab.internal/api/v1 \
  --token $LICK_TOKEN
```

Step 4. Attempt to request an inclusion proof for the same absent UUID against the same compaction. The API must return HTTP 404 or an error response indicating the UUID is not present.

```bash
curl -v -X POST -H "Authorization: Bearer $LICK_TOKEN" \
  -H "Content-Type: application/json" \
  -d "{\"payload_uuid\":\"$ABSENT_UUID\",\"compaction_id\":\"$COMPACTION_ID\",\"proof_type\":\"inclusion\"}" \
  https://data.korenet-lab.internal/api/v1/proofs
```

Record the HTTP response code. Confirm it is 404 or equivalent error.

**Evidence required.** Exclusion proof JSON, `REPLAY_VERIFIED` confirmation, inclusion attempt response showing the attempt was rejected.

**Marking.** Pass: exclusion verified and inclusion attempt rejected. Fail: either proof fails verification or inclusion was issued for the absent UUID (contradiction).

---

### L-06: ProofRetentionPolicy Write and Renewal

**Learning Outcomes:** LO-DAP-A-10

**Time budget:** 15 minutes

**Objective.** Write a `ProofRetentionPolicy` for the compaction batch from L-03 and confirm the policy record meets the 7-year retention floor.

**Procedure.**

Step 1. Write the retention policy.

```bash
export POLICY_START=$(date -u +"%Y-%m-%dT%H:%M:%SZ")
export POLICY_EXPIRY=$(date -u -d "+7 years" +"%Y-%m-%dT%H:%M:%SZ" 2>/dev/null || \
  python3 -c "from datetime import datetime, timedelta; print((datetime.utcnow() + timedelta(days=2557)).strftime('%Y-%m-%dT%H:%M:%SZ'))")
curl -s -X POST -H "Authorization: Bearer $LICK_TOKEN" \
  -H "Content-Type: application/json" \
  -d "{\"compaction_id\":\"$COMPACTION_ID\",\"retention_start\":\"$POLICY_START\",\"retention_expiry\":\"$POLICY_EXPIRY\",\"policy_note\":\"Lab exercise L-06\"}" \
  https://data.korenet-lab.internal/api/v1/retention-policies | jq . > retention_policy.json
cat retention_policy.json
```

Record `policy_id`, `retention_start`, and `retention_expiry`.

Step 2. Confirm the retention window is at least 7 years.

```bash
python3 -c "
from datetime import datetime
start = datetime.fromisoformat('$(jq -r .retention_start retention_policy.json)'.replace('Z',''))
expiry = datetime.fromisoformat('$(jq -r .retention_expiry retention_policy.json)'.replace('Z',''))
years = (expiry - start).days / 365.25
print(f'Retention window: {years:.2f} years')
assert years >= 7.0, 'FAIL: below 7-year floor'
print('PASS: meets 7-year retention floor')
"
```

Step 3. Record the `policy_id` and save the retention policy JSON to your evidence folder.

```bash
cp retention_policy.json ~/lab-session-$(date +%Y%m%d)/retention_policy_L06.json
```

**Evidence required.** Retention policy JSON and Python confirmation output showing `PASS: meets 7-year retention floor`.

**Marking.** Pass: policy written and window ≥7 years. Fail: policy window below 7 years or policy not written.

---

### L-07: ProofRevocation Workflow with SA Countersignature

**Learning Outcomes:** LO-DAP-A-11

**Time budget:** 20 minutes

**Objective.** Initiate a `ProofRevocation` for the inclusion proof from L-04, obtain a Sovereign Auditor countersignature, and confirm the revocation record is complete.

**Procedure.**

Step 1. Request revocation initiation.

```bash
curl -s -X POST -H "Authorization: Bearer $LICK_TOKEN" \
  -H "Content-Type: application/json" \
  -d "{\"proof_id\":\"$(jq -r .proof_id inclusion_proof.json)\",\"revocation_reason\":\"lab-exercise\",\"initiated_by\":\"operator\"}" \
  https://data.korenet-lab.internal/api/v1/revocations | jq . > revocation_init.json
cat revocation_init.json
```

Record `revocation_id` and `state`. Confirm `state` is `PENDING_SA_COUNTERSIG`.

Step 2. The laboratory Sovereign Auditor (invigilator) will apply a test countersignature. Request it by presenting your `revocation_id` to the invigilator and recording their `sa_sig` in your evidence journal.

Step 3. Submit the countersignature to complete the revocation.

```bash
curl -s -X PATCH -H "Authorization: Bearer $LICK_TOKEN" \
  -H "Content-Type: application/json" \
  -d "{\"sa_sig\":\"$SA_SIG\"}" \
  "https://data.korenet-lab.internal/api/v1/revocations/$REVOCATION_ID/countersign" | jq .
```

Step 4. Confirm the revocation record state has changed to `REVOKED`.

```bash
curl -s -H "Authorization: Bearer $LICK_TOKEN" \
  "https://data.korenet-lab.internal/api/v1/revocations/$REVOCATION_ID" \
  | jq '{revocation_id,state,sa_countersig_at}'
```

Step 5. Confirm that a `ForensicReplayKit` verification of the now-revoked proof returns `PROOF_REVOKED` and not `REPLAY_VERIFIED`.

```bash
forensic-replay verify \
  --proof-file ~/lab-session-$(date +%Y%m%d)/inclusion_proof_L04.json \
  --witness-endpoint https://witness.korenet-lab.internal/api/v1 \
  --token $LICK_TOKEN
```

**Evidence required.** Revocation initiation JSON, invigilator SA signature record, countersign response, final revocation state JSON, and `forensic-replay` output confirming `PROOF_REVOKED`.

**Marking.** Pass: all five evidence items present and final state `REVOKED`. Fail: no SA countersig or final state not `REVOKED`.

---

### L-08: ChainWitness Quorum Monitoring

**Learning Outcomes:** LO-DAP-A-12

**Time budget:** 10 minutes

**Objective.** Query the `ChainWitness` pool, confirm the quorum is ≥3 of 5, and record the current quorum state in your Evidence Journal.

**Procedure.**

Step 1. Query the witness pool status.

```bash
curl -s -H "Authorization: Bearer $LICK_TOKEN" \
  https://witness.korenet-lab.internal/api/v1/witnesses/status | jq . > witnesses.json
cat witnesses.json
```

Record total witnesses, online witnesses, and current quorum state.

Step 2. Confirm quorum ≥3.

```bash
python3 -c "
import json
with open('witnesses.json') as f:
    d = json.load(f)
online = d['online_count']
total = d['total_count']
quorum = d['quorum_met']
print(f'Online: {online}/{total}. Quorum met: {quorum}')
assert quorum and online >= 3, 'FAIL: quorum not met'
print('PASS: quorum ≥3')
"
```

Step 3. Record the `last_attestation_at` timestamp from the pool status and confirm it is within the last 15 minutes (one KoreChain cadence period).

**Evidence required.** Witness pool JSON and Python confirmation output.

**Marking.** Pass: quorum ≥3 and attestation within 15 minutes. Fail: quorum <3 or no recent attestation.

---

### L-09: HashChainLedger Chain Integrity Check

**Learning Outcomes:** LO-DAP-A-13

**Time budget:** 15 minutes

**Objective.** Query the `HashChainLedger` for the corridor, verify the chain is unbroken from the session start to the current block, and record the latest `chain_tip`.

**Procedure.**

Step 1. Query the current chain tip.

```bash
curl -s -H "Authorization: Bearer $LICK_TOKEN" \
  https://korechain.korenet-lab.internal/api/v1/hashchain/tip | jq . > chain_tip.json
cat chain_tip.json
```

Record `block_height`, `chain_tip_hash`, and `previous_hash`.

Step 2. Retrieve the chain block corresponding to the `WRITE_START` timestamp from L-02.

```bash
curl -s -H "Authorization: Bearer $LICK_TOKEN" \
  "https://korechain.korenet-lab.internal/api/v1/hashchain/blocks?from_time=$WRITE_START&limit=5" \
  | jq . > chain_blocks.json
cat chain_blocks.json
```

Step 3. Run the `ForensicReplayKit` chain integrity check from the session-start block to the current tip.

```bash
forensic-replay chain-check \
  --from-block $(jq -r '.[0].block_height' chain_blocks.json) \
  --to-block $(jq -r .block_height chain_tip.json) \
  --chain-endpoint https://korechain.korenet-lab.internal/api/v1 \
  --token $LICK_TOKEN
```

Confirm the output contains `result: CHAIN_VERIFIED` and `breaks_found: 0`.

**Evidence required.** Chain tip JSON, chain blocks JSON, and `forensic-replay chain-check` output confirming `CHAIN_VERIFIED` with zero breaks.

**Marking.** Pass: `CHAIN_VERIFIED` with zero breaks. Fail: any break found or verification not run.

---

### L-10: AuditBundleEnvelope Assembly and Transmission Checklist

**Learning Outcomes:** LO-DAP-A-14, LO-DAP-A-15

**Time budget:** 15 minutes

**Objective.** Assemble an `AuditBundleEnvelope` from the evidence produced in L-02 through L-09 and confirm the bundle passes the ProofPortal transmission checklist.

**Procedure.**

Step 1. Collect all required artefacts from your evidence folder.

```bash
ls -la ~/lab-session-$(date +%Y%m%d)/
```

Confirm the following files are present:

- `receipt.json` (from L-02)
- `inclusion_proof_L04.json` (from L-04)
- `exclusion_proof.json` (from L-05)
- `retention_policy_L06.json` (from L-06)
- `revocation_init.json` and final revocation state (from L-07)
- `witnesses.json` (from L-08)
- `chain_tip.json` (from L-09)

Step 2. Assemble the bundle via the ProofPortal API.

```bash
curl -s -X POST -H "Authorization: Bearer $LICK_TOKEN" \
  -H "Content-Type: application/json" \
  -d "{\"bundle_artefacts\":[
    {\"type\":\"receipt\",\"ref\":\"$(jq -r .receipt_id receipt.json)\"},
    {\"type\":\"inclusion_proof\",\"ref\":\"$(jq -r .proof_id inclusion_proof.json)\"},
    {\"type\":\"exclusion_proof\",\"ref\":\"$(jq -r .proof_id exclusion_proof.json)\"},
    {\"type\":\"retention_policy\",\"ref\":\"$(jq -r .policy_id retention_policy.json)\"},
    {\"type\":\"revocation\",\"ref\":\"$REVOCATION_ID\"},
    {\"type\":\"witness_attestation\",\"ref\":\"$(jq -r .attestation_id witnesses.json)\"},
    {\"type\":\"chain_tip\",\"ref\":\"$(jq -r .block_height chain_tip.json)\"}
  ]}" \
  https://proofportal.korenet-lab.internal/api/v1/bundles | jq . > audit_bundle.json
cat audit_bundle.json
```

Step 3. Run the ProofPortal transmission checklist on the bundle.

```bash
curl -s -H "Authorization: Bearer $LICK_TOKEN" \
  "https://proofportal.korenet-lab.internal/api/v1/bundles/$(jq -r .bundle_id audit_bundle.json)/checklist" \
  | jq .
```

Confirm all checklist items return `passed: true`.

**Evidence required.** Bundle assembly JSON, checklist output with all items `passed: true`.

**Marking.** Pass: bundle assembled and all checklist items passed. Partial: bundle assembled but one checklist item failed — document the failure and the remediation plan. Fail: bundle not assembled.

---

## 5. Advanced Exercises (L-11 to L-13)

Advanced exercises contribute to the High Distinction band. A candidate who completes L-01 through L-10 and fails to attempt L-11 through L-13 may still receive Distinction but not High Distinction.

---

### L-11 (Advanced): DisputeResolutionPack Assembly

**Learning Outcomes:** LO-DAP-A-14, LO-DAP-A-15

**Time budget:** 20 minutes

**Objective.** Simulate a counterparty dispute against the receipt from L-02 and assemble a complete `DisputeResolutionPack` demonstrating that the receipt is sovereign evidence.

**Procedure.**

Step 1. Open a dispute ticket against the receipt.

```bash
curl -s -X POST -H "Authorization: Bearer $LICK_TOKEN" \
  -H "Content-Type: application/json" \
  -d "{\"receipt_id\":\"$(jq -r .receipt_id receipt.json)\",\"dispute_reason\":\"counterparty-denial\",\"raised_by\":\"lab-operator\"}" \
  https://data.korenet-lab.internal/api/v1/disputes | jq . > dispute.json
cat dispute.json
```

Step 2. Retrieve the `DisputeResolutionPack` template for the dispute.

```bash
curl -s -H "Authorization: Bearer $LICK_TOKEN" \
  "https://data.korenet-lab.internal/api/v1/disputes/$(jq -r .dispute_id dispute.json)/pack-template" \
  | jq .
```

Step 3. Supply the four required artefacts to the pack (receipt, inclusion proof, WitnessLedger attestation, ProofPortal bundle). Submit the completed pack.

```bash
curl -s -X PATCH -H "Authorization: Bearer $LICK_TOKEN" \
  -H "Content-Type: application/json" \
  -d "{\"receipt_ref\":\"$(jq -r .receipt_id receipt.json)\",\"inclusion_proof_ref\":\"$(jq -r .proof_id inclusion_proof.json)\",\"witness_attestation_ref\":\"$(jq -r .attestation_id witnesses.json)\",\"audit_bundle_ref\":\"$(jq -r .bundle_id audit_bundle.json)\"}" \
  "https://data.korenet-lab.internal/api/v1/disputes/$(jq -r .dispute_id dispute.json)/pack" | jq .
```

Step 4. Confirm the pack status transitions to `PACK_COMPLETE`.

**Evidence required.** Dispute JSON, pack template, pack submission response, and final state JSON showing `PACK_COMPLETE`.

---

### L-12 (Advanced): ForensicReplayKit for REPLAY_FAILED Scenario

**Learning Outcomes:** LO-DAP-A-08, LO-DAP-A-13

**Time budget:** 20 minutes

**Objective.** Deliberately introduce a tampered proof file and confirm the `ForensicReplayKit` detects the corruption, returning `REPLAY_FAILED`.

**Procedure.**

Step 1. Copy the inclusion proof from L-04 to a tampered variant.

```bash
cp ~/lab-session-$(date +%Y%m%d)/inclusion_proof_L04.json tampered_proof.json
```

Step 2. Modify one byte of the `merkle_path` in the tampered file using a text editor or `sed`.

```bash
python3 -c "
import json
with open('tampered_proof.json') as f:
    d = json.load(f)
# Corrupt the first element of the merkle path
d['merkle_path'][0] = 'CORRUPTED0000000000000000000000000000000000000000000000000000000000'
with open('tampered_proof.json', 'w') as f:
    json.dump(d, f, indent=2)
print('Tampered.')
"
```

Step 3. Run `ForensicReplayKit` against the tampered proof.

```bash
forensic-replay verify \
  --proof-file tampered_proof.json \
  --witness-endpoint https://witness.korenet-lab.internal/api/v1 \
  --token $LICK_TOKEN
```

Confirm the output contains `result: REPLAY_FAILED`. Record the full output including the `failure_reason` field.

Step 4. Record your Bond of Honour response: what sovereign action must be taken when `REPLAY_FAILED` is returned on an operational proof (not a tampered lab file)?

**Evidence required.** Original proof JSON, tampered proof JSON (with change documented), `forensic-replay` output showing `REPLAY_FAILED`, and Bond of Honour response statement.

---

### L-13 (Advanced): Full Compliance Gap Response Drill

**Learning Outcomes:** LO-DAP-A-15

**Time budget:** 20 minutes

**Objective.** Simulate a compliance gap discovery — specifically a `ProofRetentionPolicy` whose expiry is past — and execute the full sovereign compliance gap response procedure.

**Procedure.**

Step 1. Write a test retention policy with an artificially short expiry (24 hours from now — this simulates a policy that was never renewed and is now approaching the danger zone).

```bash
export SHORT_EXPIRY=$(python3 -c "from datetime import datetime, timedelta; print((datetime.utcnow() + timedelta(hours=24)).strftime('%Y-%m-%dT%H:%M:%SZ'))")
curl -s -X POST -H "Authorization: Bearer $LICK_TOKEN" \
  -H "Content-Type: application/json" \
  -d "{\"compaction_id\":\"$COMPACTION_ID\",\"retention_start\":\"$(date -u +%Y-%m-%dT%H:%M:%SZ)\",\"retention_expiry\":\"$SHORT_EXPIRY\",\"policy_note\":\"L-13 gap drill\"}" \
  https://data.korenet-lab.internal/api/v1/retention-policies | jq . > short_policy.json
```

Step 2. Query the compliance gap scanner.

```bash
curl -s -H "Authorization: Bearer $LICK_TOKEN" \
  "https://data.korenet-lab.internal/api/v1/compliance/gaps?corridor_id=korenet-lab&policy_scope=retention" \
  | jq .
```

The scanner must detect the short-expiry policy as a compliance gap.

Step 3. Execute the gap response: renew the policy.

```bash
curl -s -X PATCH -H "Authorization: Bearer $LICK_TOKEN" \
  -H "Content-Type: application/json" \
  -d "{\"new_retention_expiry\":\"$POLICY_EXPIRY\"}" \
  "https://data.korenet-lab.internal/api/v1/retention-policies/$(jq -r .policy_id short_policy.json)/renew" \
  | jq .
```

Step 4. Re-run the compliance gap scanner and confirm the gap is closed.

```bash
curl -s -H "Authorization: Bearer $LICK_TOKEN" \
  "https://data.korenet-lab.internal/api/v1/compliance/gaps?corridor_id=korenet-lab&policy_scope=retention" \
  | jq .
```

Confirm no gaps are returned for the renewed policy.

**Evidence required.** Short-policy JSON, initial gap scanner output showing the gap, renewal response, and final gap scanner output showing the gap is closed.

---

## 6. Assessment Rubric

The following rubric is used by the invigilator to mark each exercise. Total available marks: 100.

| Exercise | Pass mark | Partial mark | Fail | Max marks |
|---|---|---|---|---|
| L-01 | All 3 evidence items present, LICK floor confirmed | — | Any item missing | 5 |
| L-02 | Anchor confirmed ≤90s, all evidence | 90–180s with CASE_OPEN raised | No anchor or no CASE_OPEN | 10 |
| L-03 | Root matches both records, quorum ≥3 | Root matches, quorum <3 (note raised) | Root mismatch | 10 |
| L-04 | REPLAY_VERIFIED, all evidence | REPLAY_VERIFIED, partial evidence | REPLAY_FAILED | 10 |
| L-05 | Exclusion verified, inclusion rejected | Exclusion verified, inclusion not attempted | Contradiction or no verification | 10 |
| L-06 | Policy written, ≥7 years confirmed | Policy written, window not confirmed | No policy | 8 |
| L-07 | REVOKED state, all 5 evidence items | REVOKED state, <5 evidence items | No SA countersig or not REVOKED | 10 |
| L-08 | Quorum ≥3, attestation ≤15 min | Quorum ≥3, attestation >15 min (noted) | Quorum <3 | 7 |
| L-09 | CHAIN_VERIFIED, zero breaks | — | Any break or not run | 10 |
| L-10 | Bundle assembled, all checklist passed | Bundle assembled, 1 item failed + remediation | Bundle not assembled | 10 |
| L-11 | PACK_COMPLETE, all artefacts | PACK_COMPLETE, partial artefacts | Not PACK_COMPLETE | 5 |
| L-12 | REPLAY_FAILED confirmed, BoH response | REPLAY_FAILED confirmed, no BoH response | Not run | 3 |
| L-13 | Gap detected and closed | Gap detected, renewal not confirmed | Scanner not run | 2 |

---

## 7. Laboratory Invariants

The following invariants are absolute. Any laboratory session that violates an invariant is voided and the candidate is required to re-sit.

1. No exercise may produce an unresolved `REPLAY_FAILED` result at session end.
2. No revocation may be marked complete without a Sovereign Auditor countersignature.
3. No evidence bundle may be submitted with a missing `WitnessLedger` attestation.
4. No retention policy may be submitted with a window below 7 years.
5. No `CASE_OPEN` raised during the session may be left without a status update in the Evidence Journal.
6. The LICK token must not be shared with any other candidate; sharing is a Bond of Honour breach and results in immediate disqualification.
7. The Evidence Journal timestamp must be in UTC throughout. Local timestamps are invalid evidence.

---

## 8. Incident Doctrine

If any of the following events occur during the laboratory session, the candidate must follow the doctrine below immediately.

| Incident | Required action |
|---|---|
| SLO breach detected (anchor >90s) | Open `CASE_OPEN` in Sentinel; record in Evidence Journal; do not use the record |
| `REPLAY_FAILED` on an operational proof | Report to invigilator immediately; do not submit any evidence referencing the failed proof |
| `ChainWitness` quorum drops below 3 | Report to invigilator; suspend all compaction operations; do not begin any new compaction |
| `AnchorCompactor` returns error mid-run | Record compaction ID; report to invigilator; do not attempt restart without invigilator clearance |
| Evidence Journal becomes inaccessible | Notify invigilator; request session clock pause; do not continue without journal |
| Corridor status changes from `ACTIVE` | Stop all operations; notify invigilator; wait for corridor restoration |

---

## 9. Session Time Budget

| Phase | Exercises | Budget |
|---|---|---|
| Pre-flight | Checklist items 1–15 | 15 minutes |
| Core block A — Write and anchor | L-01, L-02, L-03 | 45 minutes |
| Core block B — Proofs | L-04, L-05 | 35 minutes |
| Core block C — Lifecycle | L-06, L-07, L-08 | 45 minutes |
| Core block D — Integrity and bundle | L-09, L-10 | 30 minutes |
| Advanced block | L-11, L-12, L-13 | 60 minutes |
| Evidence bundle preparation | All exercises | 20 minutes |
| Submission | Copy to evidence folder | 10 minutes |
| **Total** | | **260 minutes** |

The advanced block is optional for pass but required for High Distinction. Candidates who complete the core blocks with time remaining should proceed to the advanced block.

---

_End of KoreChain-DLT — Double Anchor & Proofs — Associate Laboratory Runbook_

---

*This runbook is issued under the authority of the Kore Nation Board of Examiners. Credential reference: KN-CM-DLT-DAP-A-001. Track: KoreChain-DLT Double Anchor & Proofs. Tier: Associate. Artefact: 03 of 06.*
