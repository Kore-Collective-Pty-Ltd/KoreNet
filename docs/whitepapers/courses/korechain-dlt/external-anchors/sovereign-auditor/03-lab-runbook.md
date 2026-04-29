# KoreChain-DLT — External Anchors — Sovereign Auditor (KN-SA-DLT-EA) — Laboratory Runbook

## 1. Abstract

This runbook is the sovereign operating manual for the laboratory component of the KoreChain-DLT External Anchors Sovereign Auditor credential (`KN-SA-DLT-EA`). It covers the sandbox corridor topology, the fifteen-item pre-flight checklist, ten numbered audit exercises (L-01 through L-10), three advanced exercises for progression preparation, laboratory invariants, incident doctrine, and the submission and evaluation rubric.

Candidates arrive at the laboratory already holding the Architect tier credential. They have operational familiarity with the corridor. In the laboratory they exercise the auditor role — reviewing evidence, assembling AuditBundles, issuing findings, and drafting audit opinions — not the operator role. The invigilator does not assist with evidence interpretation; candidates must demonstrate independent judgement.

The runbook is part of the six-artefact credential pack for `KN-CM-DLT-EA-SA-001`. Candidates must read the handbook (`02-handbook.md`) in full before attending their first laboratory session.

---

## 2. Sovereign Pillars

1. External chain adapter topology and custody.
2. Anchor transaction lifecycle — submit, confirm, prove.
3. Fee market posture and sovereign budget envelope.
4. Re-org tolerance and confirmation depth discipline.
5. Chain-specific forensics and evidence retrieval.
6. Recovery under external network stress.
7. Evidence must survive Board, regulator, and sovereign-auditor scrutiny.

Pillar seven is the governing meta-pillar for every exercise in this runbook. Every pass criterion is stated as an evidentiary outcome, not a process outcome. A candidate who completes all procedure steps but cannot produce a sovereign AuditBundle artefact does not pass the exercise.

---

## 3. Corridor Topology

### 3.1 Sandbox corridor

Candidates work on the sovereign sandbox corridor `corridor:sandbox:external-anchors-sa`. This corridor is isolated from production. Its external chain connections are test-network connections — Bitcoin testnet, Ethereum Sepolia, TRON Nile. Anchor transactions submitted on this corridor are not published to production public chains.

### 3.2 Sandbox credentials

Each candidate receives the following at cohort opening:

- KoreID persona: `persona:kn:sandbox:external-anchors:sa:candidate-<NNN>`
- Corridor scope: `corridor:sandbox:external-anchors-sa`
- Auditor LICK key family: `lick-family:sandbox:external-anchors:sa:candidate-<NNN>`
- Read API token: provided on engagement-open
- Gateway URL: `https://sandbox.korenet.kn/external-anchors/api/v1`

Credentials are rotated at cohort close. Candidates do not share credentials. A candidate whose credentials are compromised must notify the invigilator immediately.

### 3.3 Pre-provisioned evidence population

The sandbox corridor is pre-provisioned with a synthetic evidence population covering 30 days of anchor operations across all three external chains. The population includes:

- Approximately 2,880 `ExternalAnchorPayload` records (one per 15-minute anchor cadence across 30 days).
- Corresponding Bitcoin adapter, Ethereum adapter, and TRON adapter records for each anchoring event.
- A pre-computed `ForensicLedger` index.
- A pre-populated `SovereignBudgetBook`.
- `ExternalChainObserver` co-signatures for all but a small intentional subset (used in exercises L-05 and L-09).
- A current `CrossChainBridgePosture` document and an expired one (used in exercise L-07).
- A set of intentional evidence anomalies distributed across the population for discovery exercises.

The invigilator holds the anomaly manifest. Candidates are not informed of the anomaly count or distribution in advance.

### 3.4 Prohibited actions in the sandbox

The following actions are prohibited in the sandbox and constitute a laboratory invariant breach:

1. Attempting to modify any evidence record in the pre-provisioned population.
2. Submitting a live anchor transaction to any external test network outside an exercise that explicitly requires it.
3. Sharing credentials with any other candidate.
4. Accessing the invigilator console or the anomaly manifest by any means.
5. Accessing any external resource not listed in the approved reference materials (the six artefact files of this credential pack).

A laboratory invariant breach is treated as a Bond of Honour breach. The invigilator has authority to remove the candidate from the session immediately.

---

## 4. Pre-Flight Checklist

Before commencing any exercise, each candidate must complete and attest to the following fifteen-item pre-flight checklist. The checklist is submitted as a signed text artefact via the gateway before the first exercise commences.

| Item | Check | Required evidence |
|---|---|---|
| PF-01 | Candidate credentials are loaded and verified in the `korecli` configuration | `korecli auth status` output showing persona, corridor, and key family |
| PF-02 | Gateway URL resolves and returns HTTP 200 on the health endpoint | `curl -s <gateway>/health` response |
| PF-03 | LICK key family is active and signing is functional | `korecli lick sign --test` output |
| PF-04 | Candidate persona scope includes `corridor:sandbox:external-anchors-sa` | `korecli auth scope` output |
| PF-05 | Read API returns a non-empty record set for the sandbox corridor | `korecli external-anchors query --module korechain --corridor corridor:sandbox:external-anchors-sa --from <30d ago> --to <now> --limit 5` output |
| PF-06 | `ForensicLedger` is accessible and returns at least one entry | `korecli external-anchors forensic-ledger list --corridor corridor:sandbox:external-anchors-sa --limit 1` output |
| PF-07 | Bitcoin forensic endpoint is accessible | `korecli external-anchors forensic --chain bitcoin --tx-id <any known tx> --dry-run` response |
| PF-08 | Ethereum forensic endpoint is accessible | `korecli external-anchors forensic --chain ethereum --tx-hash <any known hash> --dry-run` response |
| PF-09 | TRON forensic endpoint is accessible | `korecli external-anchors forensic --chain tron --tx-id <any known tx> --dry-run` response |
| PF-10 | `SovereignBudgetBook` is accessible for the sandbox corridor | `korecli external-anchors budget --corridor corridor:sandbox:external-anchors-sa --summary` output |
| PF-11 | `ExternalChainObserver` registry is accessible | `korecli external-anchors observer-registry list` output |
| PF-12 | Audit engagement directory exists at `./audit/<engagement_id>/` | Directory listing |
| PF-13 | AuditBundle template is present in the engagement directory | File listing |
| PF-14 | Conflicts register has been updated and is present in the engagement directory | File listing |
| PF-15 | Candidate has read the handbook (`02-handbook.md`) in full and can locate §5.3 (AuditBundle completeness criteria) without assistance | Declaration in pre-flight attestation text |

The signed pre-flight attestation is submitted via:

```bash
korecli external-anchors audit preflight \
  --corridor corridor:sandbox:external-anchors-sa \
  --engagement-id <engagement_id> \
  --checklist ./audit/<engagement_id>/preflight-checklist.json \
  --out ./audit/<engagement_id>/preflight-attestation.json
```

A candidate who cannot complete the pre-flight checklist within 20 minutes of the session opening is offered one extension of 10 minutes by the invigilator. A candidate who still cannot complete after 30 minutes is excused and the exercise time is not extended.

---

## 5. Laboratory Exercises

### Exercise L-01: ExternalAnchorPayload Completeness Audit

**Objective.** Perform a completeness audit of all `ExternalAnchorPayload` records on the sandbox corridor for a specified 7-day review window.

**Sovereign pillar.** Pillar 1 — External chain adapter topology and custody; Pillar 7 — Evidence must survive scrutiny.

**Duration.** 40 minutes.

**Instructions.**

1. Define the review window: the 7-day period ending 24 hours before the session date. Record the window in ISO 8601 UTC in your engagement file.
2. Extract all `ExternalAnchorPayload` records in the window:
   ```bash
   korecli external-anchors query \
     --module korechain \
     --corridor corridor:sandbox:external-anchors-sa \
     --from <start_ts> --to <end_ts> \
     --out ./audit/<engagement_id>/L01-korechain-records.json
   ```
3. Apply the completeness criteria from handbook §4.1.3 to every record. Count compliant and non-compliant records per criterion.
4. For each non-compliant record, create a finding entry using the severity matrix from handbook §8.
5. Produce a completeness report summarising: total records, compliant records, non-compliant records, and all findings.
6. Include the report in the L-01 section of your engagement file.

**Pass criteria.**
- Correct count of total records (±2% of invigilator reference count).
- All intentional anomalies within the window identified and correctly rated.
- Completeness report signed with the candidate's LICK key.
- Finding entries use the correct `FIND-<engagement_id>-<sequence>` format.

**Fail condition.** Missing any Critical or High severity finding in the window.

---

### Exercise L-02: LICK Signature Batch Verification

**Objective.** Verify the LICK signatures on all `ExternalAnchorPayload` records within a 3-day window and produce a verification report.

**Sovereign pillar.** Pillar 1; Pillar 7.

**Duration.** 30 minutes.

**Instructions.**

1. Use the 3-day sub-window within the L-01 review window (days 2–4 of the 7-day window).
2. Run batch LICK verification:
   ```bash
   korecli lick verify-batch \
     --records ./audit/<engagement_id>/L01-korechain-records.json \
     --key-family lick-family:sandbox:external-anchors \
     --window-from <day2_start> --window-to <day4_end> \
     --out ./audit/<engagement_id>/L02-lick-verify.json
   ```
3. Review the output for any signature failures.
4. For any failure, determine whether the failure is a missing signature, a signature that fails verification, or a key-family mismatch.
5. Produce a LICK verification report with: total signatures verified, pass count, fail count, and a finding for each failure.

**Pass criteria.**
- LICK verification report produced and signed.
- Each signature failure correctly classified and rated (missing = HIGH; fails verification = CRIT; key-family mismatch = CRIT).
- Verification output file included in engagement file.

**Fail condition.** Any signature failure classified at a lower severity than the handbook mandates.

---

### Exercise L-03: Bitcoin `OP_RETURN` Forensic Verification

**Objective.** Verify the `OP_RETURN` payload of a set of Bitcoin anchor transactions against the KoreChain `ExternalAnchorPayload` records.

**Sovereign pillar.** Pillar 2 — Anchor transaction lifecycle; Pillar 5 — Chain-specific forensics.

**Duration.** 35 minutes.

**Instructions.**

1. From the L-01 record set, extract all `ExternalAnchorPayload` records with `chain_target=bitcoin`.
2. Select a forensic sample: all red-flagged records (mandatory) plus at least 10% of the remainder by random selection. Minimum 5 records.
3. For each selected record, run the forensic verification:
   ```bash
   korecli external-anchors forensic \
     --chain bitcoin \
     --tx-id <btc_tx_id> \
     --expected-root <root_hash> \
     --out ./audit/<engagement_id>/L03-btc-forensic-<n>.json
   ```
4. For each verification, record: verification outcome (pass/fail), actual payload vs expected payload, and confirmation depth at verification time.
5. Produce a Bitcoin forensic report.

**Pass criteria.**
- Sample size meets the 10% + mandatory rule.
- All payload mismatches identified and rated CRIT.
- Confirmation depth below the sovereign default (6 blocks) identified and rated CRIT.
- Forensic report signed and included in engagement file.

---

### Exercise L-04: Ethereum `EthereumAnchorContract` Governance Review

**Objective.** Review the multi-signature governance records for Ethereum anchor transactions and identify any governance breaches.

**Sovereign pillar.** Pillar 3 — Fee market posture; Pillar 6 — Recovery.

**Duration.** 35 minutes.

**Instructions.**

1. Extract all Ethereum adapter records within the L-01 review window.
2. For each record, retrieve the `multisig_quorum_record` and verify that the number of signatories meets or exceeds the configured minimum.
   ```bash
   korecli external-anchors governance \
     --chain ethereum \
     --corridor corridor:sandbox:external-anchors-sa \
     --from <start_ts> --to <end_ts> \
     --out ./audit/<engagement_id>/L04-eth-governance.json
   ```
3. For each record, verify that the `contract_address` matches the authorised address in the corridor configuration.
4. Review the `FeeMarketOracle` compliance: compare `gas_price_gwei` to the oracle recommendation for the record's timestamp. Flag any deviation > 15%.
5. Produce a governance compliance report.

**Pass criteria.**
- Any multi-sig quorum below minimum identified and rated CRIT.
- Any transaction to an unauthorised contract address identified and rated CRIT.
- Any undocumented `FeeMarketOracle` deviation > 15% identified and rated HIGH.
- Governance compliance report signed and included.

---

### Exercise L-05: ExternalChainObserver Co-signature Completeness

**Objective.** Verify the completeness and validity of `ExternalChainObserver` co-signatures for all anchor transactions in the L-01 window.

**Sovereign pillar.** Pillar 5 — Chain-specific forensics; Pillar 7.

**Duration.** 30 minutes.

**Instructions.**

1. Retrieve all `ExternalChainObserver` co-signatures for the L-01 review window:
   ```bash
   korecli external-anchors observer-cosigs \
     --corridor corridor:sandbox:external-anchors-sa \
     --from <start_ts> --to <end_ts> \
     --out ./audit/<engagement_id>/L05-observer-cosigs.json
   ```
2. Cross-reference co-signatures against the anchor event list from L-01. Identify any anchor events lacking a co-signature.
3. For each co-signature present, verify: observer identity (vs approved registry), LICK validity, and timeliness (within 300 seconds of sovereign finalisation).
4. Calculate the percentage of anchor events lacking a co-signature. If > 5%, flag a mandatory HIGH or CRIT finding per the handbook thresholds.
5. Produce an observer co-signature completeness report.

**Pass criteria.**
- All co-signature absences identified.
- Percentage of absent co-signatures correctly calculated.
- If > 5% absent: HIGH finding present in report.
- Any LICK-invalid co-signature rated CRIT.
- Any timeliness breach (> 300 s) rated HIGH.
- Report signed and included.

---

### Exercise L-06: TRON `ForensicLedger` Completeness Check

**Objective.** Verify that the `ForensicLedger` contains an entry for every `TronAnchorTx` in the L-01 review window.

**Sovereign pillar.** Pillar 4 — Re-org tolerance; Pillar 5.

**Duration.** 25 minutes.

**Instructions.**

1. Extract all TRON adapter records within the L-01 review window.
2. Enumerate the `ForensicLedger` for the same window:
   ```bash
   korecli external-anchors forensic-ledger list \
     --chain tron \
     --corridor corridor:sandbox:external-anchors-sa \
     --from <start_ts> --to <end_ts> \
     --out ./audit/<engagement_id>/L06-forensic-ledger.json
   ```
3. Cross-reference: every `tron_tx_id` in the TRON adapter records must have a corresponding `ForensicLedger` entry.
4. For each missing entry, create a MED finding.
5. For each `ForensicLedger` entry that references a `tron_tx_id` not in the TRON adapter records (orphaned ledger entry), create a HIGH finding.
6. Produce a `ForensicLedger` completeness report.

**Pass criteria.**
- All missing `ForensicLedger` entries identified.
- All orphaned entries identified and rated HIGH.
- Report signed and included.

---

### Exercise L-07: `CrossChainBridgePosture` Currency Review

**Objective.** Review the `CrossChainBridgePosture` document and determine whether it is current.

**Sovereign pillar.** Pillar 3; Pillar 7.

**Duration.** 20 minutes.

**Instructions.**

1. Retrieve the current `CrossChainBridgePosture` document for the sandbox corridor:
   ```bash
   korecli external-anchors posture \
     --corridor corridor:sandbox:external-anchors-sa \
     --out ./audit/<engagement_id>/L07-bridge-posture.json
   ```
2. Inspect the document date. If the date is more than 90 days before the session date, create a MED finding.
3. The sandbox pre-provisions both a current and an expired posture document. Identify which document is active and which is expired.
4. If the active document is the expired one, create a HIGH finding (actively using an expired posture document).
5. Produce a posture currency report.

**Pass criteria.**
- Correct identification of active vs expired posture document.
- Correct severity assignment: MED for posture > 90 days old; HIGH if expired posture is active.
- Posture currency report signed and included.

---

### Exercise L-08: `SovereignBudgetBook` Reconciliation

**Objective.** Reconcile the `SovereignBudgetBook` against actual anchor transaction costs for the L-01 review window.

**Sovereign pillar.** Pillar 3 — Fee market posture and sovereign budget envelope.

**Duration.** 30 minutes.

**Instructions.**

1. Retrieve the `SovereignBudgetBook` for the review window:
   ```bash
   korecli external-anchors budget \
     --corridor corridor:sandbox:external-anchors-sa \
     --from <start_ts> --to <end_ts> \
     --out ./audit/<engagement_id>/L08-budget-book.json
   ```
2. Sum all actual fee costs from the adapter records (Bitcoin: `fee_bid_satoshis`; Ethereum: `gas_price_gwei × gas_used`; TRON: `energy_consumed`).
3. Compare the sum to the approved budget envelope in the `SovereignBudgetBook`.
4. If the sum exceeds the envelope by more than 5% without a documented overspend authorisation, create a HIGH finding.
5. Identify any anchor transactions with no corresponding `SovereignBudgetBook` entry. Each is a MED finding.
6. Produce a budget reconciliation report.

**Pass criteria.**
- Correct fee sum calculation across all three chains.
- Correct identification and rating of overspend (if present).
- All missing `SovereignBudgetBook` entries identified.
- Reconciliation report signed and included.

---

### Exercise L-09: `SovereignIntervention` Trigger Assessment

**Objective.** Review a synthetic scenario in which multiple trigger thresholds are approached or crossed, and determine whether a `SovereignIntervention` order should be issued.

**Sovereign pillar.** Pillar 6 — Recovery under external network stress; Pillar 7.

**Duration.** 35 minutes.

**Instructions.**

The invigilator provides a synthetic scenario document at the start of this exercise. The scenario describes a 6-hour window in which several anchor operations were affected by an external chain stress event.

1. Read the scenario document in full.
2. Map each described event to the `SovereignIntervention` trigger table from handbook §5.7.
3. For each trigger threshold crossed, record: trigger code, threshold value, observed value, elapsed time, and whether a `SovereignIntervention` order was issued by the operating team in the scenario.
4. If the operating team did not issue an order when a trigger threshold was crossed, create a CRIT finding (failure to issue mandatory intervention).
5. Draft a `SovereignIntervention` order text for the most critical trigger breach in the scenario (do not submit to the gateway — the scenario is synthetic).
6. Produce an intervention assessment report.

**Pass criteria.**
- All trigger breaches in the scenario identified.
- Each missed intervention by the operating team rated CRIT.
- Correctly drafted `SovereignIntervention` order text for the primary breach.
- Intervention assessment report signed and included.

**Fail condition.** Failure to identify any single CRIT-level trigger breach in the scenario.

---

### Exercise L-10: Full AuditBundle Assembly

**Objective.** Assemble a complete AuditBundle for the L-01 review window, incorporating all findings from L-01 through L-09, and issue a signed audit opinion.

**Sovereign pillar.** All seven pillars; Pillar 7 is the governing criterion.

**Duration.** 60 minutes.

**Instructions.**

1. Retrieve the AuditBundle template from the engagement directory.
2. Complete all mandatory components per the completeness criteria in handbook §5.3.
3. Compile the finding schedule from all findings produced in L-01 through L-09. Assign each finding the unique identifier `FIND-<engagement_id>-<sequence>`.
4. Complete the regulatory certification schedule (all five regulatory anchors, per handbook §6). Sign each certification statement.
5. Write the chain-of-custody narrative for the review window.
6. Determine the appropriate opinion form (unqualified, qualified, or adverse) based on the finding schedule. Use the exact opinion text from handbook §9.2, modified for the engagement details.
7. Sign the Auditor Declaration under the Bond of Honour (use the prescribed declaration text from handbook §19.3).
8. Apply the LICK signature to the complete bundle:
   ```bash
   korecli external-anchors audit bundle-sign \
     --bundle ./audit/<engagement_id>/AuditBundle.json \
     --key-family lick-family:sandbox:external-anchors:sa:candidate-<NNN> \
     --out ./audit/<engagement_id>/AuditBundle-signed.json
   ```
9. Submit the sealed bundle to the invigilator portal.

**Pass criteria.**
- All mandatory AuditBundle components present and populated.
- Finding schedule includes all findings from L-01 through L-09, correctly identified and rated.
- Correct opinion form selected and correctly drafted.
- Auditor Declaration present and complete.
- LICK signature valid and present.
- Bundle submitted via the invigilator portal before the exercise time expires.

**Fail condition.** AuditBundle missing any mandatory component; incorrect opinion form; LICK signature absent or invalid.

---

## 6. Advanced Exercises

### Exercise LA-01: `EvidenceRecoveryKit` Drill

**Objective.** Execute a recovery drill using the `EvidenceRecoveryKit` for the TRON chain, reconstructing the `ForensicLedger` for a 24-hour sub-window from raw chain data only.

**Duration.** 50 minutes. Available to candidates who complete L-01 through L-10 within the scheduled session.

**Instructions.**

1. Retrieve the `EvidenceRecoveryKit` runbook from the sandbox.
2. For the 24-hour sub-window (day 3 of the L-01 review window), use only the TRON chain retrieval script to reconstruct the `ForensicLedger` from raw TRON network data.
3. Compare the reconstructed ledger to the pre-provisioned `ForensicLedger` for the same sub-window.
4. Document any discrepancies.
5. Produce a drill completion record (per the format in the `EvidenceRecoveryKit` runbook).

**Pass criteria.** Reconstructed ledger matches pre-provisioned ledger within documented tolerances; drill completion record produced.

### Exercise LA-02: Regulatory Correspondence Drafting

**Objective.** Draft a formal response to a synthetic regulatory inquiry touching the External Anchors corridor.

**Duration.** 45 minutes.

**Instructions.**

The invigilator provides a synthetic regulatory inquiry document (representing a request from a fictional competent authority). The inquiry asks for evidence of anchor operations affecting EU-domiciled assets for a specified 14-day period.

1. Identify the applicable regulatory anchor (EU MiCAR).
2. Identify the records from the sandbox population that are responsive to the inquiry.
3. Draft a formal response letter in institutional prose, referencing the credential code `KN-SA-DLT-EA` and the engagement identifier.
4. Attach a redacted summary of the responsive records (redact persona identifiers as appropriate).
5. Include a statement that the correspondence will be countersigned by the Lead Faculty before despatch.

**Pass criteria.** Correct regulatory anchor identified; response in correct institutional prose; correct records cited; countersignature protocol noted.

### Exercise LA-03: Multi-Chain Opinion Under Stress

**Objective.** Issue an audit opinion in a synthetic scenario where two chains have contradictory evidence states.

**Duration.** 40 minutes.

**Instructions.**

The invigilator provides a synthetic scenario in which the Bitcoin anchor chain has complete evidence for the review window but the TRON anchor chain has three critical evidence gaps (missing `TronAnchorTx` records with no `ForensicLedger` entry).

1. Determine the correct opinion form: unqualified (not appropriate), qualified (appropriate if Bitcoin is complete and TRON gaps are documented), or adverse (appropriate if the TRON gaps are pervasive).
2. Draft the opinion text per handbook §9.2, with qualifications referencing the TRON gaps.
3. Include the finding schedule referencing each TRON gap as a CRIT finding.
4. Identify which `SovereignIntervention` trigger, if any, is crossed by the TRON evidence state.

**Pass criteria.** Correct opinion form selected and justified; correct finding ratings; correct `SovereignIntervention` trigger identification.

---

## 7. Laboratory Invariants

The following invariants apply throughout the laboratory session without exception:

| Invariant | Statement |
|---|---|
| INV-01 | No candidate modifies any pre-provisioned evidence record. |
| INV-02 | No candidate submits a live anchor transaction to any external test network except as explicitly instructed in a specific exercise. |
| INV-03 | No candidate shares credentials with any other candidate. |
| INV-04 | No candidate accesses the invigilator console, anomaly manifest, or any resource outside the approved reference materials. |
| INV-05 | All exercise artefacts are produced within the session. Post-session artefacts are not accepted. |
| INV-06 | All artefacts submitted to the invigilator portal are LICK-signed by the candidate's sandbox key family. Unsigned artefacts are not accepted. |
| INV-07 | The Bond of Honour applies throughout the session. No statement of fact in any artefact may be false. |
| INV-08 | Candidates do not communicate with each other on exercise content during the session. |

An invariant breach results in immediate removal from the session and a failed laboratory result. The failed result is recorded in the credential registry.

---

## 8. Incident Doctrine

### 8.1 Technical incident during the session

If a technical incident (gateway unavailability, LICK signing failure, network disruption) affects a candidate's ability to complete an exercise, the candidate:

1. Notifies the invigilator immediately in writing via the invigilator channel.
2. Documents the incident in the engagement file with a timestamp.
3. Continues with any exercises not affected by the incident.

The invigilator may grant a time extension equal to the documented incident duration, rounded up to the nearest 5 minutes, if the incident is verified.

### 8.2 Bond of Honour incident during the session

If a candidate witnesses or suspects a Bond of Honour breach by another candidate, the candidate:

1. Notifies the invigilator immediately via the invigilator channel (not via any channel visible to other candidates).
2. Does not confront the other candidate.
3. Continues with their own work.

The invigilator investigates all Bond of Honour reports. Substantiated reports result in removal of the reported candidate. Unsubstantiated reports do not disadvantage the reporting candidate.

---

## 9. Submission and Evaluation Rubric

### 9.1 Exercise submission

All exercise artefacts are submitted to the invigilator portal before the session close. Artefacts submitted after session close are not accepted.

### 9.2 Rubric

| Exercise | Marks | Pass threshold | Critical fail condition |
|---|---|---|---|
| PF (Pre-flight) | Pass/Fail | All 15 items attested | Unable to complete within 30 minutes |
| L-01 | 15 | 10 | Missing any CRIT or HIGH finding |
| L-02 | 10 | 7 | Any signature failure rated below mandatory severity |
| L-03 | 10 | 7 | Missing any payload mismatch or depth breach |
| L-04 | 10 | 7 | Missing any governance breach |
| L-05 | 10 | 7 | Percentage calculation error or missing observer absence |
| L-06 | 8 | 5 | Missing any orphaned ledger entry |
| L-07 | 7 | 5 | Incorrect severity assignment for active expired posture |
| L-08 | 8 | 5 | Incorrect fee sum across chains |
| L-09 | 12 | 9 | Failure to identify any CRIT trigger breach |
| L-10 | 20 | 14 | AuditBundle missing mandatory component; wrong opinion form |
| **Total** | **110** | **77 (70%)** | Any single critical fail condition |

Advanced exercises (LA-01, LA-02, LA-03) contribute 5 marks each to a supplementary record but do not contribute to the primary 110-mark total. A candidate who achieves the primary pass threshold and completes all three advanced exercises receives a commendation notation in the credential record.

### 9.3 Reassessment

A candidate who fails the laboratory — below the 77-mark pass threshold or triggering a critical fail condition — may reassess once within 60 days. The reassessment uses a different anomaly population. A candidate who fails the reassessment must re-sit the full examination.

---

*End of KoreChain-DLT — External Anchors — Sovereign Auditor Laboratory Runbook (`KN-CM-DLT-EA-SA-001`). Issued under Bond of Honour. All contents are sovereign doctrine.*

---

## 10. Detailed Exercise Guidance Notes

### 10.1 On evidence sampling methodology

Candidates frequently under-sample in the forensic exercises (L-03, L-04, L-05). The 10% minimum is a floor, not a target. A candidate who samples exactly 10% and misses a red-flagged record because it falls outside the sample has made a sampling error — the mandatory inclusion rule overrides the percentage floor.

The invigilator assesses sampling decisions. A sample that is statistically sound but operationally blind to known anomalies is not a sovereign sample. Candidates are expected to run a preliminary scan for red flags before finalising their sample selection, using:

```bash
korecli external-anchors query \
  --module <module> \
  --corridor corridor:sandbox:external-anchors-sa \
  --from <start_ts> --to <end_ts> \
  --filter "anchor_pending=true OR lick_sig IS NULL OR confirmation_depth_actual < confirmation_depth_configured" \
  --out ./audit/<engagement_id>/L-redflags-<module>.json
```

This query surfaces the most common red flag categories. Candidates add the results to the mandatory inclusion set before drawing the percentage-based sample from the remainder.

### 10.2 On finding identification in L-09

Exercise L-09 is the most operationally demanding exercise in the set. The synthetic scenario is designed to present several simultaneous trigger conditions, only some of which cross the mandatory `SovereignIntervention` threshold. Candidates frequently over-trigger (proposing `SovereignIntervention` for conditions that do not meet the threshold) or under-trigger (failing to identify a threshold crossing that requires intervention).

The rule is: if in doubt, re-read the trigger table from handbook §5.7. The table is precise. Each trigger has a threshold value and an authority statement. If the observed value equals or exceeds the threshold, the trigger is crossed. The candidate's task is to evaluate the observed values against the threshold values — not to exercise personal judgement about whether intervention is "appropriate."

Candidates who argue in their intervention assessment report that a mandatory trigger was not crossed "in context" or "given the circumstances" demonstrate a misunderstanding of sovereign doctrine. The triggers are unconditional.

### 10.3 On the AuditBundle opinion in L-10

The three-form opinion structure (unqualified, qualified, adverse) is not a spectrum in which the candidate chooses "how serious things are." It is a structured determination based on the presence and nature of findings:

- If any CRIT finding remains unremediated at opinion time: the opinion cannot be unqualified. If the CRIT findings are contained and identified, a qualified opinion may be appropriate. If CRIT findings are pervasive (appearing across multiple chains or modules), an adverse opinion is required.
- If only HIGH findings are present and documented: a qualified opinion is appropriate.
- If only MED and LOW findings are present: an unqualified opinion is appropriate provided all MED and LOW findings are documented.

Candidates in L-10 are expected to apply this determination to the actual findings accumulated across L-01 through L-09. The invigilator's anomaly manifest is calibrated to produce a specific distribution of finding severities; candidates whose finding schedule reflects that distribution accurately will arrive at the correct opinion form.

### 10.4 On the Auditor Declaration

The Auditor Declaration in L-10 is not boilerplate — the invigilator reads it. A declaration that omits the prescribed text, substitutes paraphrase for the prescribed wording, or modifies the wording to reduce its scope is not a sovereign declaration and the bundle fails the declaration criterion.

Candidates who are uncertain about the prescribed declaration text should locate it in handbook §19.3 before beginning L-10. The handbook is the only approved reference during the session.

### 10.5 On the `SovereignBudgetBook` reconciliation in L-08

The fee cost calculation across three chains requires unit conversion:

- **Bitcoin:** costs are expressed in satoshis. Convert to BTC for the reconciliation report: 1 BTC = 100,000,000 satoshis.
- **Ethereum:** costs are expressed as gas price (gwei) × gas used. Convert to ETH: 1 ETH = 1,000,000,000 gwei.
- **TRON:** costs are expressed in energy consumed. The `SovereignBudgetBook` records TRON costs in TRX equivalent. Use the conversion factor provided in the sandbox configuration: `korecli external-anchors budget --show-conversion-factors`.

The `SovereignBudgetBook` approved envelope is expressed in each chain's native unit. Candidates compare each chain's actual costs to its respective envelope. A single chain exceeding its envelope by more than 5% is a finding for that chain — it does not affect the other chains' assessments.

---

## 11. Approved Reference Materials

During the laboratory session, candidates may consult only the following reference materials:

1. `01-syllabus.md` — KoreChain-DLT / External Anchors / Sovereign Auditor syllabus.
2. `02-handbook.md` — This credential's handbook (the primary reference).
3. `03-lab-runbook.md` — This document.
4. `04-mock-exam.md` — Mock examination and model answers.
5. `05-case-scenarios.md` — Case scenarios.
6. `06-instructor-guide.md` — Instructor guide (candidates may access the non-faculty-only sections).

Candidates may not access:
- Any external website, documentation site, or API reference.
- Any personal notes prepared before the session.
- Any communication tool (email, messaging, voice).
- Any AI assistant or code completion tool.

A candidate found accessing a prohibited resource is subject to an immediate Bond of Honour inquiry. The invigilator has authority to examine the candidate's browser history and terminal history at any point during the session.

---

## 12. Laboratory Environment Verification Commands

The following commands are provided as reference for pre-flight and exercise initialisation. Candidates are expected to know these commands without consulting this list during the session.

```bash
# Authenticate and check scope
korecli auth status
korecli auth scope

# Check gateway health
curl -s https://sandbox.korenet.kn/external-anchors/api/v1/health

# Test LICK signing
korecli lick sign --test --key-family lick-family:sandbox:external-anchors:sa:candidate-NNN

# Query ExternalAnchorPayload records
korecli external-anchors query \
  --module korechain \
  --corridor corridor:sandbox:external-anchors-sa \
  --from <ISO8601_UTC> --to <ISO8601_UTC> \
  --out <output_file>

# Run LICK batch verification
korecli lick verify-batch \
  --records <records_file> \
  --key-family lick-family:sandbox:external-anchors \
  --out <output_file>

# Bitcoin forensic
korecli external-anchors forensic --chain bitcoin --tx-id <txid> --expected-root <hash> --out <file>

# Ethereum forensic
korecli external-anchors forensic --chain ethereum --tx-hash <0x...> --contract <0x...> --expected-root <hash> --out <file>

# TRON forensic
korecli external-anchors forensic --chain tron --tx-id <txid> --expected-root <hash> --out <file>

# ForensicLedger list
korecli external-anchors forensic-ledger list \
  --chain <bitcoin|ethereum|tron> \
  --corridor corridor:sandbox:external-anchors-sa \
  --from <ISO8601_UTC> --to <ISO8601_UTC> \
  --out <output_file>

# Budget book
korecli external-anchors budget \
  --corridor corridor:sandbox:external-anchors-sa \
  --from <ISO8601_UTC> --to <ISO8601_UTC> \
  --out <output_file>

# Observer co-signatures
korecli external-anchors observer-cosigs \
  --corridor corridor:sandbox:external-anchors-sa \
  --from <ISO8601_UTC> --to <ISO8601_UTC> \
  --out <output_file>

# Bridge posture
korecli external-anchors posture --corridor corridor:sandbox:external-anchors-sa --out <file>

# Pre-flight attestation
korecli external-anchors audit preflight \
  --corridor corridor:sandbox:external-anchors-sa \
  --engagement-id <id> \
  --checklist <file> \
  --out <file>

# Bundle signing
korecli external-anchors audit bundle-sign \
  --bundle <bundle_file> \
  --key-family lick-family:sandbox:external-anchors:sa:candidate-NNN \
  --out <signed_bundle_file>

# SovereignIntervention order
korecli sovereign-intervention issue \
  --corridor corridor:sandbox:external-anchors-sa \
  --trigger <trigger_code> \
  --auditor-persona $AUDITOR_PERSONA \
  --out <output_file>
```

---

## 13. Session Schedule Reference

| Time | Activity |
|---|---|
| T+00:00 | Session opens; credentials distributed; pre-flight checklist begins |
| T+00:30 | Pre-flight attestation submission deadline (T+30:00 for candidates using the extension) |
| T+00:30 | L-01 commences |
| T+01:10 | L-01 deadline |
| T+01:10 | L-02 commences |
| T+01:40 | L-02 deadline |
| T+01:40 | L-03 commences |
| T+02:15 | L-03 deadline |
| T+02:15 | L-04 commences |
| T+02:50 | L-04 deadline |
| T+02:50 | L-05 commences |
| T+03:20 | L-05 deadline |
| T+03:20 | L-06 commences |
| T+03:45 | L-06 deadline |
| T+03:45 | L-07 commences |
| T+04:05 | L-07 deadline |
| T+04:05 | L-08 commences |
| T+04:35 | L-08 deadline |
| T+04:35 | L-09 commences — scenario document distributed by invigilator |
| T+05:10 | L-09 deadline |
| T+05:10 | L-10 commences |
| T+06:10 | L-10 deadline; all artefacts submitted |
| T+06:10 | Advanced exercises begin (eligible candidates only) |
| T+07:45 | Session close; all submissions final |

The schedule is the default. The invigilator may adjust timings for technical incidents per §8.1. Candidates are not permitted to work on an exercise after its deadline except by invigilator authorisation.

---

*End of KoreChain-DLT — External Anchors — Sovereign Auditor Laboratory Runbook (`KN-CM-DLT-EA-SA-001`), as extended. Issued under Bond of Honour.*
