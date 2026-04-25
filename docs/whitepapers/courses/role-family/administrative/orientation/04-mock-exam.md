# Role Family — Administrative Family — Orientation (KN-RF-ADM) — Mock Examination

## 1. Abstract

This mock examination is the sovereign institutional rehearsal of the written assessment component of the Orientation credential (`KN-RF-ADM`). It carries the same structural weight as the live sitting: four sections (A, B, C, D), 200 marks, three hours, closed-book. Candidates sit the mock under invigilated conditions in the final week; the mark contributes to formative feedback only — not to the credential result.

## 2. Sovereign Pillars

1. Records discipline and cryptographic archival.
2. Vendor onboarding with sovereign entitlement binding.
3. Treaty administration and counterparty registry.
4. Separation of duties between ADM and TEC/GOV.
5. Administrative reporting cadence and audit trail.
6. Escalation paths to Sovereign Auditor / Bond Court.
7. Evidence must survive Board, regulator, and sovereign-auditor scrutiny.

## 3. Examination Instructions

### 3.1 Sitting rules

- Closed-book.  No electronic devices except the Academy-issued workstation in review mode.
- Individual sitting under invigilator supervision.
- Candidate identifies themselves with KoreID persona certificate.
- Handwritten or typed answers on Academy-issued materials only.
- The sitting is under Bond of Honour; any infraction is escalated immediately.

### 3.2 Mark allocation

| Section | Weight | Marks |
|---|---:|---:|
| A — Short-answer | 30% | 60 |
| B — Scenario | 35% | 70 |
| C — Artefact inspection | 15% | 30 |
| D — Doctrinal essay | 20% | 40 |
| **Total** | **100%** | **200** |

### 3.3 Thresholds

- Pass: 120 of 200 (60%).
- Distinction: 150 of 200 (75%).
- Section B gate: 35 of 70 (50%) minimum regardless of aggregate.

### 3.4 Time guidance

- Section A: 50 minutes.
- Section B: 70 minutes.
- Section C: 30 minutes.
- Section D: 30 minutes.

## 4. Section A — Short-Answer Questions (60 marks)

Twenty questions; each carries 3 marks. Answers are 3–6 sentences; model answers cite subsystems, enums, or regulatory anchors.

### A.01 — Define `RoleClaim (ADM)` and explain its role in `KoreID (admin plane)`.

*Model answer (3 marks).* `RoleClaim (ADM)`: KoreID JSON claim marking a principal as Administrative family.  Within `KoreID (admin plane)` it satisfies the pillar *'Records discipline and cryptographic archival.'*.  The candidate must name the subsystem, state the purpose, and explain the consequence of its absence.


### A.02 — What sovereign action results from a `CounterpartyRegistry` failure in `KoreNation (administrative fabric)`?

*Model answer (3 marks).* A `CounterpartyRegistry` failure in `KoreNation (administrative fabric)` results in fail-closed rejection at the gateway, a Sentinel `CASE_OPEN` on the persona, and a logged attempt record at `state_code=0` (REJECTED).  The operator escalates per the sovereign runbook.


### A.03 — Which regulatory anchor governs `TreatyManifest` operations?

*Model answer (3 marks).* `TreatyManifest` operations are governed by GDPR / POPIA (data protection).  Candidates must know what evidence this anchor requires and its minimum retention period.


### A.04 — What doctrinal pillar does `VendorOnboardingDossier` satisfy?

*Model answer (3 marks).* `VendorOnboardingDossier` satisfies the pillar: *'Separation of duties between ADM and TEC/GOV.'*.  It does this by complete onboarding dossier with KYC/AML, attestations.  The pillar is tested in Section D.


### A.05 — Describe the evidence artefact produced by a successful `RecordsLedger` operation.

*Model answer (3 marks).* A successful `RecordsLedger` operation produces a signed record with: (1) `recordsledger_id` (UUIDv4), (2) `corridor_ref`, (3) `state_code=1` (ACCEPTED), (4) `anchor_tx_id` populated within the SLO, (5) `recorded_at` timestamp.  Retained seven years under sovereign doctrine.


### A.06 — Define `AdministrativeReviewQuorum` and explain its role in `KoreVault (records)`.

*Model answer (3 marks).* `AdministrativeReviewQuorum`: Quorum of ADM signatories for record actions.  Within `KoreVault (records)` it satisfies the pillar *'Escalation paths to Sovereign Auditor / Bond Court.'*.  The candidate must name the subsystem, state the purpose, and explain the consequence of its absence.


### A.07 — What sovereign action results from a `ConsentRegister` failure in `KoreID (admin plane)`?

*Model answer (3 marks).* A `ConsentRegister` failure in `KoreID (admin plane)` results in fail-closed rejection at the gateway, a Sentinel `CASE_OPEN` on the persona, and a logged attempt record at `state_code=0` (REJECTED).  The operator escalates per the sovereign runbook.


### A.08 — Which regulatory anchor governs `AdminAttestation` operations?

*Model answer (3 marks).* `AdminAttestation` operations are governed by GDPR / POPIA (data protection).  Candidates must know what evidence this anchor requires and its minimum retention period.


### A.09 — What doctrinal pillar does `RetentionSchedule` satisfy?

*Model answer (3 marks).* `RetentionSchedule` satisfies the pillar: *'Vendor onboarding with sovereign entitlement binding.'*.  It does this by records retention schedule by document class.  The pillar is tested in Section D.


### A.10 — Describe the evidence artefact produced by a successful `PrivacyImpactAssessment` operation.

*Model answer (3 marks).* A successful `PrivacyImpactAssessment` operation produces a signed record with: (1) `privacyimpactassessment_id` (UUIDv4), (2) `corridor_ref`, (3) `state_code=1` (ACCEPTED), (4) `anchor_tx_id` populated within the SLO, (5) `recorded_at` timestamp.  Retained seven years under sovereign doctrine.


### A.11 — Define `VendorRiskScoring` and explain its role in `KoreNation (administrative fabric)`.

*Model answer (3 marks).* `VendorRiskScoring`: Scoring rubric applied to every vendor.  Within `KoreNation (administrative fabric)` it satisfies the pillar *'Separation of duties between ADM and TEC/GOV.'*.  The candidate must name the subsystem, state the purpose, and explain the consequence of its absence.


### A.12 — What sovereign action results from a `AdminBreakGlass` failure in `KoreVault (records)`?

*Model answer (3 marks).* A `AdminBreakGlass` failure in `KoreVault (records)` results in fail-closed rejection at the gateway, a Sentinel `CASE_OPEN` on the persona, and a logged attempt record at `state_code=0` (REJECTED).  The operator escalates per the sovereign runbook.


### A.13 — Which regulatory anchor governs `RegulatorRegistry` operations?

*Model answer (3 marks).* `RegulatorRegistry` operations are governed by GDPR / POPIA (data protection).  Candidates must know what evidence this anchor requires and its minimum retention period.


### A.14 — What doctrinal pillar does `BondCourtDossier` satisfy?

*Model answer (3 marks).* `BondCourtDossier` satisfies the pillar: *'Evidence must survive Board, regulator, and sovereign-auditor scrutiny'*.  It does this by dossier formatted for Bond Court escalation.  The pillar is tested in Section D.


### A.15 — Describe the evidence artefact produced by a successful `AdminReattestation` operation.

*Model answer (3 marks).* A successful `AdminReattestation` operation produces a signed record with: (1) `adminreattestation_id` (UUIDv4), (2) `corridor_ref`, (3) `state_code=1` (ACCEPTED), (4) `anchor_tx_id` populated within the SLO, (5) `recorded_at` timestamp.  Retained seven years under sovereign doctrine.


### A.16 — Define `RoleClaim (ADM)` and explain its role in `KoreID (admin plane)`.

*Model answer (3 marks).* `RoleClaim (ADM)`: KoreID JSON claim marking a principal as Administrative family.  Within `KoreID (admin plane)` it satisfies the pillar *'Vendor onboarding with sovereign entitlement binding.'*.  The candidate must name the subsystem, state the purpose, and explain the consequence of its absence.


### A.17 — What sovereign action results from a `CounterpartyRegistry` failure in `KoreNation (administrative fabric)`?

*Model answer (3 marks).* A `CounterpartyRegistry` failure in `KoreNation (administrative fabric)` results in fail-closed rejection at the gateway, a Sentinel `CASE_OPEN` on the persona, and a logged attempt record at `state_code=0` (REJECTED).  The operator escalates per the sovereign runbook.


### A.18 — Which regulatory anchor governs `TreatyManifest` operations?

*Model answer (3 marks).* `TreatyManifest` operations are governed by GDPR / POPIA (data protection).  Candidates must know what evidence this anchor requires and its minimum retention period.


### A.19 — What doctrinal pillar does `VendorOnboardingDossier` satisfy?

*Model answer (3 marks).* `VendorOnboardingDossier` satisfies the pillar: *'Administrative reporting cadence and audit trail.'*.  It does this by complete onboarding dossier with KYC/AML, attestations.  The pillar is tested in Section D.


### A.20 — Describe the evidence artefact produced by a successful `RecordsLedger` operation.

*Model answer (3 marks).* A successful `RecordsLedger` operation produces a signed record with: (1) `recordsledger_id` (UUIDv4), (2) `corridor_ref`, (3) `state_code=1` (ACCEPTED), (4) `anchor_tx_id` populated within the SLO, (5) `recorded_at` timestamp.  Retained seven years under sovereign doctrine.



## 5. Section B — Scenario Questions (70 marks)

Three scenarios with sub-questions. The candidate demonstrates sovereign analysis, not factual recall alone.

### B.01 — Scenario 1 (24 marks)

**Scenario.** A production operator submits a signed `VendorOnboardingDossier` envelope to `KoreID (admin plane)`. The gateway accepts the LICK signature. `KoreID (admin plane)` processes the request. Three seconds later, `KoreNation (administrative fabric)` emits a `RecordsLedger` event that contradicts the accepted state. Sentinel opens a `CASE_ELEVATED` on the operator persona.

**Sub-question B.01.1 (8 marks).** Identify the doctrinal conflict. Which two sovereign pillars are in tension? How does the operator resolve the conflict under the sovereign runbook?

*Model answer.* The conflict is between the pillar *'Records discipline and cryptographic archival.'* and the pillar *'Vendor onboarding with sovereign entitlement binding.'*. The operator halts the operation, opens an incident dossier, escalates to the Sovereign Auditor, and does not release any downstream evidence until the conflict is resolved. The resolution must be witnessed and anchored on KoreChain.

**Sub-question B.01.2 (8 marks).** What evidence artefacts must the operator produce for the Board of Examiners?

*Model answer.* The operator must produce: (1) the original `VendorOnboardingDossier` record with its anchor transaction; (2) the `RecordsLedger` event record; (3) the Sentinel case dossier; (4) the incident resolution narrative signed by a Sovereign Auditor; (5) the KoreChain anchor of the resolution. All artefacts are retained for seven years under sovereign doctrine.

**Sub-question B.01.3 (8 marks).** Which regulatory anchors apply? What is the retention period for each artefact?

*Model answer.* The applicable anchors are: *ISO 9001 (Quality management)* and *ISO 30301 (Records management)*. Under *ISO 9001 (Quality management)*, all operational records are retained for the period specified by the standard (minimum seven years under Kore Nation sovereign doctrine). Under Bond of Honour, any matter that enters Bond Court adjudication is retained indefinitely until the matter is closed.


### B.02 — Scenario 2 (24 marks)

**Scenario.** A production operator submits a signed `ConsentRegister` envelope to `KoreNation (administrative fabric)`. The gateway accepts the LICK signature. `KoreNation (administrative fabric)` processes the request. Three seconds later, `KoreVault (records)` emits a `AdminAttestation` event that contradicts the accepted state. Sentinel opens a `CASE_ELEVATED` on the operator persona.

**Sub-question B.02.1 (8 marks).** Identify the doctrinal conflict. Which two sovereign pillars are in tension? How does the operator resolve the conflict under the sovereign runbook?

*Model answer.* The conflict is between the pillar *'Vendor onboarding with sovereign entitlement binding.'* and the pillar *'Treaty administration and counterparty registry.'*. The operator halts the operation, opens an incident dossier, escalates to the Sovereign Auditor, and does not release any downstream evidence until the conflict is resolved. The resolution must be witnessed and anchored on KoreChain.

**Sub-question B.02.2 (8 marks).** What evidence artefacts must the operator produce for the Board of Examiners?

*Model answer.* The operator must produce: (1) the original `ConsentRegister` record with its anchor transaction; (2) the `AdminAttestation` event record; (3) the Sentinel case dossier; (4) the incident resolution narrative signed by a Sovereign Auditor; (5) the KoreChain anchor of the resolution. All artefacts are retained for seven years under sovereign doctrine.

**Sub-question B.02.3 (8 marks).** Which regulatory anchors apply? What is the retention period for each artefact?

*Model answer.* The applicable anchors are: *ISO 30301 (Records management)* and *GDPR / POPIA (data protection)*. Under *ISO 30301 (Records management)*, all operational records are retained for the period specified by the standard (minimum seven years under Kore Nation sovereign doctrine). Under Bond of Honour, any matter that enters Bond Court adjudication is retained indefinitely until the matter is closed.


### B.03 — Scenario 3 (24 marks)

**Scenario.** A production operator submits a signed `PrivacyImpactAssessment` envelope to `KoreVault (records)`. The gateway accepts the LICK signature. `KoreVault (records)` processes the request. Three seconds later, `KoreID (admin plane)` emits a `VendorRiskScoring` event that contradicts the accepted state. Sentinel opens a `CASE_ELEVATED` on the operator persona.

**Sub-question B.03.1 (8 marks).** Identify the doctrinal conflict. Which two sovereign pillars are in tension? How does the operator resolve the conflict under the sovereign runbook?

*Model answer.* The conflict is between the pillar *'Treaty administration and counterparty registry.'* and the pillar *'Separation of duties between ADM and TEC/GOV.'*. The operator halts the operation, opens an incident dossier, escalates to the Sovereign Auditor, and does not release any downstream evidence until the conflict is resolved. The resolution must be witnessed and anchored on KoreChain.

**Sub-question B.03.2 (8 marks).** What evidence artefacts must the operator produce for the Board of Examiners?

*Model answer.* The operator must produce: (1) the original `PrivacyImpactAssessment` record with its anchor transaction; (2) the `VendorRiskScoring` event record; (3) the Sentinel case dossier; (4) the incident resolution narrative signed by a Sovereign Auditor; (5) the KoreChain anchor of the resolution. All artefacts are retained for seven years under sovereign doctrine.

**Sub-question B.03.3 (8 marks).** Which regulatory anchors apply? What is the retention period for each artefact?

*Model answer.* The applicable anchors are: *GDPR / POPIA (data protection)* and *ISO 27005 (Risk management)*. Under *GDPR / POPIA (data protection)*, all operational records are retained for the period specified by the standard (minimum seven years under Kore Nation sovereign doctrine). Under Bond of Honour, any matter that enters Bond Court adjudication is retained indefinitely until the matter is closed.



## 6. Section C — Artefact Inspection (30 marks)

Three artefacts for inspection. Each requires identification of compliance concerns and a corrective action.

### C.01 — `RoleClaim (ADM)` artefact inspection (10 marks)

**Artefact extract (synthetic, examination purposes).**

```json
{
  "roleclaim_ad_id": "550e8400-e29b-41d4-a716-446655440001",
  "corridor_ref": "corridor:production:administrative-or",
  "persona_ref": "persona:kn:prod:administrative:operator-007",
  "state_code": 1,
  "evidence_ref": "anchor:korechain:root:2024-01-15T14:22:00Z:0x0007",
  "anchor_tx_id": null,
  "anchor_pending": true,
  "recorded_at": "2024-01-15T14:22:05.123Z"
}
```

**Question C.01.1 (4 marks).** Identify two compliance concerns with this artefact. Cite the doctrinal basis for each.

*Model answer.* (1) `anchor_tx_id` is `null` and `anchor_pending` is `true` — the record has not been anchored on KoreChain within the sovereign evidence SLO. This violates the pillar *'Records discipline and cryptographic archival.'*. (2) The `state_code` of 1 requires verification against the canonical enum for `RoleClaim (ADM)` in `KoreID (admin plane)`. The candidate must state the SLO (90 seconds for write operations) and the anchor failure escalation procedure.

**Question C.01.2 (6 marks).** Draft the corrective action the Board of Examiners would require.

*Model answer.* The corrective action is: (1) Re-submit the `RoleClaim (ADM)` record to the anchor queue within 15 minutes of detection. (2) If the anchor fails three times, open `CASE_ELEVATED` and engage a Sovereign Auditor. (3) Submit a written narrative explaining the gap to the Board within 24 hours. (4) The corrected record with `anchor_tx_id` populated is the mandatory evidence artefact. (5) The gap record and the corrected record are both retained for seven years alongside the corrective action narrative.


### C.02 — `RecordsLedger` artefact inspection (10 marks)

**Artefact extract (synthetic, examination purposes).**

```json
{
  "recordsledge_id": "550e8400-e29b-41d4-a716-446655440002",
  "corridor_ref": "corridor:production:administrative-or",
  "persona_ref": "persona:kn:prod:administrative:operator-007",
  "state_code": 2,
  "evidence_ref": "anchor:korechain:root:2024-01-15T14:22:00Z:0x000e",
  "anchor_tx_id": null,
  "anchor_pending": true,
  "recorded_at": "2024-01-15T14:22:05.123Z"
}
```

**Question C.02.1 (4 marks).** Identify two compliance concerns with this artefact. Cite the doctrinal basis for each.

*Model answer.* (1) `anchor_tx_id` is `null` and `anchor_pending` is `true` — the record has not been anchored on KoreChain within the sovereign evidence SLO. This violates the pillar *'Vendor onboarding with sovereign entitlement binding.'*. (2) The `state_code` of 2 requires verification against the canonical enum for `RecordsLedger` in `KoreNation (administrative fabric)`. The candidate must state the SLO (90 seconds for write operations) and the anchor failure escalation procedure.

**Question C.02.2 (6 marks).** Draft the corrective action the Board of Examiners would require.

*Model answer.* The corrective action is: (1) Re-submit the `RecordsLedger` record to the anchor queue within 15 minutes of detection. (2) If the anchor fails three times, open `CASE_ELEVATED` and engage a Sovereign Auditor. (3) Submit a written narrative explaining the gap to the Board within 24 hours. (4) The corrected record with `anchor_tx_id` populated is the mandatory evidence artefact. (5) The gap record and the corrected record are both retained for seven years alongside the corrective action narrative.


### C.03 — `RetentionSchedule` artefact inspection (10 marks)

**Artefact extract (synthetic, examination purposes).**

```json
{
  "retentionsch_id": "550e8400-e29b-41d4-a716-446655440003",
  "corridor_ref": "corridor:production:administrative-or",
  "persona_ref": "persona:kn:prod:administrative:operator-007",
  "state_code": 3,
  "evidence_ref": "anchor:korechain:root:2024-01-15T14:22:00Z:0x0015",
  "anchor_tx_id": null,
  "anchor_pending": true,
  "recorded_at": "2024-01-15T14:22:05.123Z"
}
```

**Question C.03.1 (4 marks).** Identify two compliance concerns with this artefact. Cite the doctrinal basis for each.

*Model answer.* (1) `anchor_tx_id` is `null` and `anchor_pending` is `true` — the record has not been anchored on KoreChain within the sovereign evidence SLO. This violates the pillar *'Treaty administration and counterparty registry.'*. (2) The `state_code` of 3 requires verification against the canonical enum for `RetentionSchedule` in `KoreVault (records)`. The candidate must state the SLO (90 seconds for write operations) and the anchor failure escalation procedure.

**Question C.03.2 (6 marks).** Draft the corrective action the Board of Examiners would require.

*Model answer.* The corrective action is: (1) Re-submit the `RetentionSchedule` record to the anchor queue within 15 minutes of detection. (2) If the anchor fails three times, open `CASE_ELEVATED` and engage a Sovereign Auditor. (3) Submit a written narrative explaining the gap to the Board within 24 hours. (4) The corrected record with `anchor_tx_id` populated is the mandatory evidence artefact. (5) The gap record and the corrected record are both retained for seven years alongside the corrective action narrative.



## 7. Section D — Doctrinal Essay (40 marks)

### D.01 — Doctrinal essay (40 marks)

**Essay question.** Describe the doctrinal posture of the Kore Nation with respect to the Administrative Family track. Your essay must:

1. State and defend each of the eight sovereign pillars for the track.
2. Explain how `RoleClaim (ADM)` and `CounterpartyRegistry` interact to produce sovereign evidence.
3. Identify the regulatory anchors that apply and explain the Kore Nation's compliance posture.
4. Describe a failure scenario in `KoreID (admin plane)` and explain how the sovereign posture guards against it.
5. Explain what the Bond of Honour requires of a holder of this credential.

*Word limit.* 1,200 words (written examination) or equivalent depth in structured-answer format.

**Mark scheme.**

| Component | Marks |
|---|---:|
| Sovereign pillars — stated and defended | 10 |
| `RoleClaim (ADM)`/`CounterpartyRegistry` interaction explained | 8 |
| Regulatory anchors applied correctly | 8 |
| Failure scenario analysis | 8 |
| Bond of Honour requirements | 6 |
| **Total** | **40** |

*Distinction signal.* A distinction answer cites production-faithful evidence handling, names real enum values, and makes a self-consistent argument about why the sovereign posture is necessary — not merely describing it. Pass threshold: 120 of 200. Distinction threshold: 150 of 200.


## 8. Feedback and Closing Statement

Candidates receive written feedback on the mock within five working days. Feedback addresses: conceptual gaps, evidence discipline, regulatory anchoring, and examination prose standard. Candidates who pass the mock are on track for the live sitting. Candidates who do not pass are directed to handbook re-reading and additional lab exercises before the live sitting.

*End of mock examination.*
