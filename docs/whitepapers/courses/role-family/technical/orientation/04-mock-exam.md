# Role Family — Technical Family — Orientation (KN-RF-TEC) — Mock Examination

## 1. Abstract

This mock examination is the sovereign institutional rehearsal of the written assessment component of the Orientation credential (`KN-RF-TEC`). It carries the same structural weight as the live sitting: four sections (A, B, C, D), 200 marks, three hours, closed-book. Candidates sit the mock under invigilated conditions in the final week; the mark contributes to formative feedback only — not to the credential result.

## 2. Sovereign Pillars

1. Engineering boundaries — what TEC may author vs. what requires GOV consent.
2. Deployment entitlements and separation from production approvals.
3. Incident authoring and evidence discipline.
4. Sovereign code-review and sign-off cadence.
5. Postmortem ownership and corrective action doctrine.
6. Continuous re-attestation with manager + sovereign auditor.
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

### A.01 — Define `RoleClaim (TEC)` and explain its role in `All core platform, DLT, and observability modules`.

*Model answer (3 marks).* `RoleClaim (TEC)`: KoreID JSON claim marking a principal as Technical family.  Within `All core platform, DLT, and observability modules` it satisfies the pillar *'Engineering boundaries — what TEC may author vs. what requires GOV con'*.  The candidate must name the subsystem, state the purpose, and explain the consequence of its absence.


### A.02 — What sovereign action results from a `ChangeEnvelope` failure in `All core platform, DLT, and observability modules`?

*Model answer (3 marks).* A `ChangeEnvelope` failure in `All core platform, DLT, and observability modules` results in fail-closed rejection at the gateway, a Sentinel `CASE_OPEN` on the persona, and a logged attempt record at `state_code=0` (REJECTED).  The operator escalates per the sovereign runbook.


### A.03 — Which regulatory anchor governs `ReviewQuorum` operations?

*Model answer (3 marks).* `ReviewQuorum` operations are governed by NIST SP 800-53 (Security and Privacy Controls).  Candidates must know what evidence this anchor requires and its minimum retention period.


### A.04 — What doctrinal pillar does `DeployEntitlement` satisfy?

*Model answer (3 marks).* `DeployEntitlement` satisfies the pillar: *'Sovereign code-review and sign-off cadence.'*.  It does this by entitlement permitting deploy to a specific sovereign corridor.  The pillar is tested in Section D.


### A.05 — Describe the evidence artefact produced by a successful `IncidentScribe` operation.

*Model answer (3 marks).* A successful `IncidentScribe` operation produces a signed record with: (1) `incidentscribe_id` (UUIDv4), (2) `corridor_ref`, (3) `state_code=1` (ACCEPTED), (4) `anchor_tx_id` populated within the SLO, (5) `recorded_at` timestamp.  Retained seven years under sovereign doctrine.


### A.06 — Define `OnCallManifest` and explain its role in `All core platform, DLT, and observability modules`.

*Model answer (3 marks).* `OnCallManifest`: Signed manifest enumerating active on-call personas.  Within `All core platform, DLT, and observability modules` it satisfies the pillar *'Continuous re-attestation with manager + sovereign auditor.'*.  The candidate must name the subsystem, state the purpose, and explain the consequence of its absence.


### A.07 — What sovereign action results from a `SandboxEnvelope` failure in `All core platform, DLT, and observability modules`?

*Model answer (3 marks).* A `SandboxEnvelope` failure in `All core platform, DLT, and observability modules` results in fail-closed rejection at the gateway, a Sentinel `CASE_OPEN` on the persona, and a logged attempt record at `state_code=0` (REJECTED).  The operator escalates per the sovereign runbook.


### A.08 — Which regulatory anchor governs `BuildProvenance` operations?

*Model answer (3 marks).* `BuildProvenance` operations are governed by NIST SP 800-53 (Security and Privacy Controls).  Candidates must know what evidence this anchor requires and its minimum retention period.


### A.09 — What doctrinal pillar does `ReattestationWindow` satisfy?

*Model answer (3 marks).* `ReattestationWindow` satisfies the pillar: *'Deployment entitlements and separation from production approvals.'*.  It does this by monthly re-attestation window for TEC principals.  The pillar is tested in Section D.


### A.10 — Describe the evidence artefact produced by a successful `CodeCustodyKey` operation.

*Model answer (3 marks).* A successful `CodeCustodyKey` operation produces a signed record with: (1) `codecustodykey_id` (UUIDv4), (2) `corridor_ref`, (3) `state_code=1` (ACCEPTED), (4) `anchor_tx_id` populated within the SLO, (5) `recorded_at` timestamp.  Retained seven years under sovereign doctrine.


### A.11 — Define `ChaosDrillLog` and explain its role in `All core platform, DLT, and observability modules`.

*Model answer (3 marks).* `ChaosDrillLog`: Ledger of chaos drills each TEC engineer has participated in.  Within `All core platform, DLT, and observability modules` it satisfies the pillar *'Sovereign code-review and sign-off cadence.'*.  The candidate must name the subsystem, state the purpose, and explain the consequence of its absence.


### A.12 — What sovereign action results from a `KnownDependencyRegistry` failure in `All core platform, DLT, and observability modules`?

*Model answer (3 marks).* A `KnownDependencyRegistry` failure in `All core platform, DLT, and observability modules` results in fail-closed rejection at the gateway, a Sentinel `CASE_OPEN` on the persona, and a logged attempt record at `state_code=0` (REJECTED).  The operator escalates per the sovereign runbook.


### A.13 — Which regulatory anchor governs `PerformanceBudgetContract` operations?

*Model answer (3 marks).* `PerformanceBudgetContract` operations are governed by NIST SP 800-53 (Security and Privacy Controls).  Candidates must know what evidence this anchor requires and its minimum retention period.


### A.14 — What doctrinal pillar does `ContributorBond` satisfy?

*Model answer (3 marks).* `ContributorBond` satisfies the pillar: *'Evidence must survive Board, regulator, and sovereign-auditor scrutiny'*.  It does this by bond of Honour extension for TEC contributors.  The pillar is tested in Section D.


### A.15 — Describe the evidence artefact produced by a successful `ArtefactAttestation` operation.

*Model answer (3 marks).* A successful `ArtefactAttestation` operation produces a signed record with: (1) `artefactattestation_id` (UUIDv4), (2) `corridor_ref`, (3) `state_code=1` (ACCEPTED), (4) `anchor_tx_id` populated within the SLO, (5) `recorded_at` timestamp.  Retained seven years under sovereign doctrine.


### A.16 — Define `RoleClaim (TEC)` and explain its role in `All core platform, DLT, and observability modules`.

*Model answer (3 marks).* `RoleClaim (TEC)`: KoreID JSON claim marking a principal as Technical family.  Within `All core platform, DLT, and observability modules` it satisfies the pillar *'Deployment entitlements and separation from production approvals.'*.  The candidate must name the subsystem, state the purpose, and explain the consequence of its absence.


### A.17 — What sovereign action results from a `ChangeEnvelope` failure in `All core platform, DLT, and observability modules`?

*Model answer (3 marks).* A `ChangeEnvelope` failure in `All core platform, DLT, and observability modules` results in fail-closed rejection at the gateway, a Sentinel `CASE_OPEN` on the persona, and a logged attempt record at `state_code=0` (REJECTED).  The operator escalates per the sovereign runbook.


### A.18 — Which regulatory anchor governs `ReviewQuorum` operations?

*Model answer (3 marks).* `ReviewQuorum` operations are governed by NIST SP 800-53 (Security and Privacy Controls).  Candidates must know what evidence this anchor requires and its minimum retention period.


### A.19 — What doctrinal pillar does `DeployEntitlement` satisfy?

*Model answer (3 marks).* `DeployEntitlement` satisfies the pillar: *'Postmortem ownership and corrective action doctrine.'*.  It does this by entitlement permitting deploy to a specific sovereign corridor.  The pillar is tested in Section D.


### A.20 — Describe the evidence artefact produced by a successful `IncidentScribe` operation.

*Model answer (3 marks).* A successful `IncidentScribe` operation produces a signed record with: (1) `incidentscribe_id` (UUIDv4), (2) `corridor_ref`, (3) `state_code=1` (ACCEPTED), (4) `anchor_tx_id` populated within the SLO, (5) `recorded_at` timestamp.  Retained seven years under sovereign doctrine.



## 5. Section B — Scenario Questions (70 marks)

Three scenarios with sub-questions. The candidate demonstrates sovereign analysis, not factual recall alone.

### B.01 — Scenario 1 (24 marks)

**Scenario.** A production operator submits a signed `DeployEntitlement` envelope to `All core platform, DLT, and observability modules`. The gateway accepts the LICK signature. `All core platform, DLT, and observability modules` processes the request. Three seconds later, `All core platform, DLT, and observability modules` emits a `IncidentScribe` event that contradicts the accepted state. Sentinel opens a `CASE_ELEVATED` on the operator persona.

**Sub-question B.01.1 (8 marks).** Identify the doctrinal conflict. Which two sovereign pillars are in tension? How does the operator resolve the conflict under the sovereign runbook?

*Model answer.* The conflict is between the pillar *'Engineering boundaries — what TEC may author vs. what requires GOV consent.'* and the pillar *'Deployment entitlements and separation from production approvals.'*. The operator halts the operation, opens an incident dossier, escalates to the Sovereign Auditor, and does not release any downstream evidence until the conflict is resolved. The resolution must be witnessed and anchored on KoreChain.

**Sub-question B.01.2 (8 marks).** What evidence artefacts must the operator produce for the Board of Examiners?

*Model answer.* The operator must produce: (1) the original `DeployEntitlement` record with its anchor transaction; (2) the `IncidentScribe` event record; (3) the Sentinel case dossier; (4) the incident resolution narrative signed by a Sovereign Auditor; (5) the KoreChain anchor of the resolution. All artefacts are retained for seven years under sovereign doctrine.

**Sub-question B.01.3 (8 marks).** Which regulatory anchors apply? What is the retention period for each artefact?

*Model answer.* The applicable anchors are: *ISO/IEC 27001 (Information security management)* and *ISO/IEC 20000-1 (Service management)*. Under *ISO/IEC 27001 (Information security management)*, all operational records are retained for the period specified by the standard (minimum seven years under Kore Nation sovereign doctrine). Under Bond of Honour, any matter that enters Bond Court adjudication is retained indefinitely until the matter is closed.


### B.02 — Scenario 2 (24 marks)

**Scenario.** A production operator submits a signed `SandboxEnvelope` envelope to `All core platform, DLT, and observability modules`. The gateway accepts the LICK signature. `All core platform, DLT, and observability modules` processes the request. Three seconds later, `All core platform, DLT, and observability modules` emits a `BuildProvenance` event that contradicts the accepted state. Sentinel opens a `CASE_ELEVATED` on the operator persona.

**Sub-question B.02.1 (8 marks).** Identify the doctrinal conflict. Which two sovereign pillars are in tension? How does the operator resolve the conflict under the sovereign runbook?

*Model answer.* The conflict is between the pillar *'Deployment entitlements and separation from production approvals.'* and the pillar *'Incident authoring and evidence discipline.'*. The operator halts the operation, opens an incident dossier, escalates to the Sovereign Auditor, and does not release any downstream evidence until the conflict is resolved. The resolution must be witnessed and anchored on KoreChain.

**Sub-question B.02.2 (8 marks).** What evidence artefacts must the operator produce for the Board of Examiners?

*Model answer.* The operator must produce: (1) the original `SandboxEnvelope` record with its anchor transaction; (2) the `BuildProvenance` event record; (3) the Sentinel case dossier; (4) the incident resolution narrative signed by a Sovereign Auditor; (5) the KoreChain anchor of the resolution. All artefacts are retained for seven years under sovereign doctrine.

**Sub-question B.02.3 (8 marks).** Which regulatory anchors apply? What is the retention period for each artefact?

*Model answer.* The applicable anchors are: *ISO/IEC 20000-1 (Service management)* and *NIST SP 800-53 (Security and Privacy Controls)*. Under *ISO/IEC 20000-1 (Service management)*, all operational records are retained for the period specified by the standard (minimum seven years under Kore Nation sovereign doctrine). Under Bond of Honour, any matter that enters Bond Court adjudication is retained indefinitely until the matter is closed.


### B.03 — Scenario 3 (24 marks)

**Scenario.** A production operator submits a signed `CodeCustodyKey` envelope to `All core platform, DLT, and observability modules`. The gateway accepts the LICK signature. `All core platform, DLT, and observability modules` processes the request. Three seconds later, `All core platform, DLT, and observability modules` emits a `ChaosDrillLog` event that contradicts the accepted state. Sentinel opens a `CASE_ELEVATED` on the operator persona.

**Sub-question B.03.1 (8 marks).** Identify the doctrinal conflict. Which two sovereign pillars are in tension? How does the operator resolve the conflict under the sovereign runbook?

*Model answer.* The conflict is between the pillar *'Incident authoring and evidence discipline.'* and the pillar *'Sovereign code-review and sign-off cadence.'*. The operator halts the operation, opens an incident dossier, escalates to the Sovereign Auditor, and does not release any downstream evidence until the conflict is resolved. The resolution must be witnessed and anchored on KoreChain.

**Sub-question B.03.2 (8 marks).** What evidence artefacts must the operator produce for the Board of Examiners?

*Model answer.* The operator must produce: (1) the original `CodeCustodyKey` record with its anchor transaction; (2) the `ChaosDrillLog` event record; (3) the Sentinel case dossier; (4) the incident resolution narrative signed by a Sovereign Auditor; (5) the KoreChain anchor of the resolution. All artefacts are retained for seven years under sovereign doctrine.

**Sub-question B.03.3 (8 marks).** Which regulatory anchors apply? What is the retention period for each artefact?

*Model answer.* The applicable anchors are: *NIST SP 800-53 (Security and Privacy Controls)* and *SOC 2 Type II — Security, Availability, Processing Integrity*. Under *NIST SP 800-53 (Security and Privacy Controls)*, all operational records are retained for the period specified by the standard (minimum seven years under Kore Nation sovereign doctrine). Under Bond of Honour, any matter that enters Bond Court adjudication is retained indefinitely until the matter is closed.



## 6. Section C — Artefact Inspection (30 marks)

Three artefacts for inspection. Each requires identification of compliance concerns and a corrective action.

### C.01 — `RoleClaim (TEC)` artefact inspection (10 marks)

**Artefact extract (synthetic, examination purposes).**

```json
{
  "roleclaim_te_id": "550e8400-e29b-41d4-a716-446655440001",
  "corridor_ref": "corridor:production:technical-or",
  "persona_ref": "persona:kn:prod:technical:operator-007",
  "state_code": 1,
  "evidence_ref": "anchor:korechain:root:2024-01-15T14:22:00Z:0x0007",
  "anchor_tx_id": null,
  "anchor_pending": true,
  "recorded_at": "2024-01-15T14:22:05.123Z"
}
```

**Question C.01.1 (4 marks).** Identify two compliance concerns with this artefact. Cite the doctrinal basis for each.

*Model answer.* (1) `anchor_tx_id` is `null` and `anchor_pending` is `true` — the record has not been anchored on KoreChain within the sovereign evidence SLO. This violates the pillar *'Engineering boundaries — what TEC may author vs. what requires GOV consent.'*. (2) The `state_code` of 1 requires verification against the canonical enum for `RoleClaim (TEC)` in `All core platform, DLT, and observability modules`. The candidate must state the SLO (90 seconds for write operations) and the anchor failure escalation procedure.

**Question C.01.2 (6 marks).** Draft the corrective action the Board of Examiners would require.

*Model answer.* The corrective action is: (1) Re-submit the `RoleClaim (TEC)` record to the anchor queue within 15 minutes of detection. (2) If the anchor fails three times, open `CASE_ELEVATED` and engage a Sovereign Auditor. (3) Submit a written narrative explaining the gap to the Board within 24 hours. (4) The corrected record with `anchor_tx_id` populated is the mandatory evidence artefact. (5) The gap record and the corrected record are both retained for seven years alongside the corrective action narrative.


### C.02 — `IncidentScribe` artefact inspection (10 marks)

**Artefact extract (synthetic, examination purposes).**

```json
{
  "incidentscri_id": "550e8400-e29b-41d4-a716-446655440002",
  "corridor_ref": "corridor:production:technical-or",
  "persona_ref": "persona:kn:prod:technical:operator-007",
  "state_code": 2,
  "evidence_ref": "anchor:korechain:root:2024-01-15T14:22:00Z:0x000e",
  "anchor_tx_id": null,
  "anchor_pending": true,
  "recorded_at": "2024-01-15T14:22:05.123Z"
}
```

**Question C.02.1 (4 marks).** Identify two compliance concerns with this artefact. Cite the doctrinal basis for each.

*Model answer.* (1) `anchor_tx_id` is `null` and `anchor_pending` is `true` — the record has not been anchored on KoreChain within the sovereign evidence SLO. This violates the pillar *'Deployment entitlements and separation from production approvals.'*. (2) The `state_code` of 2 requires verification against the canonical enum for `IncidentScribe` in `All core platform, DLT, and observability modules`. The candidate must state the SLO (90 seconds for write operations) and the anchor failure escalation procedure.

**Question C.02.2 (6 marks).** Draft the corrective action the Board of Examiners would require.

*Model answer.* The corrective action is: (1) Re-submit the `IncidentScribe` record to the anchor queue within 15 minutes of detection. (2) If the anchor fails three times, open `CASE_ELEVATED` and engage a Sovereign Auditor. (3) Submit a written narrative explaining the gap to the Board within 24 hours. (4) The corrected record with `anchor_tx_id` populated is the mandatory evidence artefact. (5) The gap record and the corrected record are both retained for seven years alongside the corrective action narrative.


### C.03 — `ReattestationWindow` artefact inspection (10 marks)

**Artefact extract (synthetic, examination purposes).**

```json
{
  "reattestatio_id": "550e8400-e29b-41d4-a716-446655440003",
  "corridor_ref": "corridor:production:technical-or",
  "persona_ref": "persona:kn:prod:technical:operator-007",
  "state_code": 3,
  "evidence_ref": "anchor:korechain:root:2024-01-15T14:22:00Z:0x0015",
  "anchor_tx_id": null,
  "anchor_pending": true,
  "recorded_at": "2024-01-15T14:22:05.123Z"
}
```

**Question C.03.1 (4 marks).** Identify two compliance concerns with this artefact. Cite the doctrinal basis for each.

*Model answer.* (1) `anchor_tx_id` is `null` and `anchor_pending` is `true` — the record has not been anchored on KoreChain within the sovereign evidence SLO. This violates the pillar *'Incident authoring and evidence discipline.'*. (2) The `state_code` of 3 requires verification against the canonical enum for `ReattestationWindow` in `All core platform, DLT, and observability modules`. The candidate must state the SLO (90 seconds for write operations) and the anchor failure escalation procedure.

**Question C.03.2 (6 marks).** Draft the corrective action the Board of Examiners would require.

*Model answer.* The corrective action is: (1) Re-submit the `ReattestationWindow` record to the anchor queue within 15 minutes of detection. (2) If the anchor fails three times, open `CASE_ELEVATED` and engage a Sovereign Auditor. (3) Submit a written narrative explaining the gap to the Board within 24 hours. (4) The corrected record with `anchor_tx_id` populated is the mandatory evidence artefact. (5) The gap record and the corrected record are both retained for seven years alongside the corrective action narrative.



## 7. Section D — Doctrinal Essay (40 marks)

### D.01 — Doctrinal essay (40 marks)

**Essay question.** Describe the doctrinal posture of the Kore Nation with respect to the Technical Family track. Your essay must:

1. State and defend each of the eight sovereign pillars for the track.
2. Explain how `RoleClaim (TEC)` and `ChangeEnvelope` interact to produce sovereign evidence.
3. Identify the regulatory anchors that apply and explain the Kore Nation's compliance posture.
4. Describe a failure scenario in `All core platform, DLT, and observability modules` and explain how the sovereign posture guards against it.
5. Explain what the Bond of Honour requires of a holder of this credential.

*Word limit.* 1,200 words (written examination) or equivalent depth in structured-answer format.

**Mark scheme.**

| Component | Marks |
|---|---:|
| Sovereign pillars — stated and defended | 10 |
| `RoleClaim (TEC)`/`ChangeEnvelope` interaction explained | 8 |
| Regulatory anchors applied correctly | 8 |
| Failure scenario analysis | 8 |
| Bond of Honour requirements | 6 |
| **Total** | **40** |

*Distinction signal.* A distinction answer cites production-faithful evidence handling, names real enum values, and makes a self-consistent argument about why the sovereign posture is necessary — not merely describing it. Pass threshold: 120 of 200. Distinction threshold: 150 of 200.


## 8. Feedback and Closing Statement

Candidates receive written feedback on the mock within five working days. Feedback addresses: conceptual gaps, evidence discipline, regulatory anchoring, and examination prose standard. Candidates who pass the mock are on track for the live sitting. Candidates who do not pass are directed to handbook re-reading and additional lab exercises before the live sitting.

*End of mock examination.*
