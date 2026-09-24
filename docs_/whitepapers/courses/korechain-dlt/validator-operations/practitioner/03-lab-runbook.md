# KoreChain-DLT — Validator Operations — Practitioner (KN-P-DLT-VO) — Laboratory Runbook

## 1. Abstract

This runbook is the sovereign operating manual for the laboratory component of the KoreChain-DLT Validator Operations Practitioner credential (`KN-P-DLT-VO`). It covers the sandbox corridor topology, the pre-flight checklist, ten numbered lab exercises (L-01 through L-10), three advanced exercises for progression preparation, laboratory invariants, incident doctrine, and the submission and evaluation rubric.

Candidates arrive at the laboratory after completing the handbook readings for the relevant week. The runbook assumes handbook literacy; candidates who encounter conceptual gaps consult the handbook, not the runbook. The invigilator does not explain concepts covered in the handbook.

## 2. Sovereign Pillars

1. Genesis pipeline — stage-gated validator activation.
2. BFT quorum maths and threshold-signature operation.
3. Epoch rotation and key hygiene.
4. Slashing conditions and forfeiture ledger.
5. Validator observability — DriftScore, QuestLedger.
6. Disaster recovery with deterministic replay.
7. **Evidence over assertion.** No exercise passes on assertion alone; every pass criterion requires a machine-verifiable artefact.
8. **Bond of Honour.** Candidates are on Bond throughout the laboratory session.

## 3. Corridor Topology

### 3.1 Sandbox corridor

Candidates work on the sovereign sandbox corridor `corridor:sandbox:validator-operations-p`. The corridor is isolated from production; its inventory is sandbox inventory; its counterparties are sovereign-controlled test agents.

### 3.2 Sandbox credentials

Each candidate receives the following at cohort opening:

- KoreID persona: `persona:kn:sandbox:validator-operations:p:candidate-<NNN>`
- Sovereign client config: `/home/candidate/.korenet/candidate-<NNN>.toml`
- LICK key family handle: `lick-family:sandbox:validator-operations:p:<NNN>`
- Track entitlements: `entitlement:validator-operations:sandbox:p`

### 3.3 Endpoint map

| Endpoint | Host |
|---|---|
| Gateway | `gw.sandbox.validator-operations.kore.net` |
| KoreChain.Validators | internal via gateway |
| KoreChain (read) | `chain.sandbox.validator-operations.kore.net` |
| Observability | `obs.sandbox.validator-operations.kore.net` |
| Sentinel (read) | internal via gateway |

### 3.4 Reset discipline

- Sessions reset on sovereign cadence (18:00 UTC daily).
- Mid-session resets are at invigilator discretion on Bond infraction or systemic failure.
- Reset retains evidence anchors on the sandbox KoreChain.

## 4. Pre-Flight Checklist

1. Candidate handle issued and acknowledged.
2. Workstation NTP-synced; clock drift under 100 ms.
3. Sovereign client SDK installed and verified at current version.
4. LICK key family provisioned; candidate signs a known test body and verifies against `KoreChain.Validators`.
5. KoreID persona certificate valid and visible in the entitlement endpoint.
6. Track entitlements visible: `entitlement:validator-operations:sandbox:p`.
7. Corridor manifest version recorded for the session log.
8. Sandbox gateway health returns 200 on `/v1/health`.
9. Sandbox `KoreChain.Validators` health returns 200 via gateway.
10. Sandbox KoreChain reader reachable; last anchor within 15 minutes.
11. Observability dashboard loaded; candidate identifies own spans.
12. Sentinel case dashboard loaded; candidate confirms zero open cases.
13. Evidence folder created: `/home/candidate/evidence/<exercise>/`.
14. Invigilator acknowledgement recorded on Bond ledger.
15. Candidate recites Bond of Honour; invigilator counter-signs.

## 5. Lab Exercises

### 5.1 L-01 — GenesisPipeline

**Outcome mapping.** LO-VO-P-01.

**Objective.** Demonstrate sovereign handling of `GenesisPipeline` within `KoreChain.Validators`.  Produce a machine-verifiable evidence artefact showing correct invocation and state transition.

**Pre-conditions.** Pre-flight complete.

**Sovereign commands.**

```bash
korecli validator-operations review \
  --corridor corridor:sandbox:validator-operations-p \
  --concept genesispipeline \
  --persona $CANDIDATE_PERSONA \
  --out ./evidence/L-01/result.json
```

**Expected observable state.**

- Gateway accepts the LICK-signed envelope.
- `KoreChain.Validators` processes the request; state transitions to the expected ordinal.
- A `GenesisPipeline` record is written with `anchor_tx_id` populated within 90 seconds.
- Observability dashboard shows the candidate's span with correct corridor tag.
- Sentinel shows no new cases for the candidate persona.

**Pass criteria.**

- Evidence artefact `result.json` is signed and machine-verifiable.
- The candidate identifies the `GenesisPipeline` record in the audit trail within 3 minutes.
- The candidate explains the doctrinal pillar satisfied: *'Genesis pipeline — stage-gated validator activation.'*.
- Sentinel confirms zero new open cases after exercise completion.

**Failure branches.**

- Unsigned body → admission denied; `reason=lick_signature_missing`. Re-sign and re-submit.
- Expired entitlement → denied; `reason=entitlement_expired`. Contact invigilator.
- Anchor timeout → `anchor_pending=true`; compaction resolves within 5 minutes; document delay.

**Evidentiary artefacts.**

- `result.json` — full API response with `anchor_tx_id`.
- Span identifier from the observability dashboard.
- Screenshot of the `GenesisPipeline` record in the audit trail.
- Evidence bundle at `/home/candidate/evidence/L-01/`.

**Time budget.** 40 minutes.


### 5.2 L-02 — ValidatorKeyHierarchy

**Outcome mapping.** LO-VO-P-02.

**Objective.** Demonstrate sovereign handling of `ValidatorKeyHierarchy` within `KoreChain`.  Produce a machine-verifiable evidence artefact showing correct invocation and state transition.

**Pre-conditions.** Pre-flight complete. Prior exercises L-01 through L-1 passed.

**Sovereign commands.**

```bash
korecli validator-operations attest \
  --corridor corridor:sandbox:validator-operations-p \
  --concept validatorkeyhierarchy \
  --persona $CANDIDATE_PERSONA \
  --out ./evidence/L-02/result.json
```

**Expected observable state.**

- Gateway accepts the LICK-signed envelope.
- `KoreChain` processes the request; state transitions to the expected ordinal.
- A `ValidatorKeyHierarchy` record is written with `anchor_tx_id` populated within 90 seconds.
- Observability dashboard shows the candidate's span with correct corridor tag.
- Sentinel shows no new cases for the candidate persona.

**Pass criteria.**

- Evidence artefact `result.json` is signed and machine-verifiable.
- The candidate identifies the `ValidatorKeyHierarchy` record in the audit trail within 3 minutes.
- The candidate explains the doctrinal pillar satisfied: *'BFT quorum maths and threshold-signature operation.'*.
- Sentinel confirms zero new open cases after exercise completion.

**Failure branches.**

- Unsigned body → admission denied; `reason=lick_signature_missing`. Re-sign and re-submit.
- Expired entitlement → denied; `reason=entitlement_expired`. Contact invigilator.
- Anchor timeout → `anchor_pending=true`; compaction resolves within 5 minutes; document delay.

**Evidentiary artefacts.**

- `result.json` — full API response with `anchor_tx_id`.
- Span identifier from the observability dashboard.
- Screenshot of the `ValidatorKeyHierarchy` record in the audit trail.
- Evidence bundle at `/home/candidate/evidence/L-02/`.

**Time budget.** 50 minutes.


### 5.3 L-03 — BFTQuorum

**Outcome mapping.** LO-VO-P-03.

**Objective.** Demonstrate sovereign handling of `BFTQuorum` within `KoreMesh (validator transport)`.  Produce a machine-verifiable evidence artefact showing correct invocation and state transition.

**Pre-conditions.** Pre-flight complete. Prior exercises L-01 through L-2 passed.

**Sovereign commands.**

```bash
korecli validator-operations anchor \
  --corridor corridor:sandbox:validator-operations-p \
  --concept bftquorum \
  --persona $CANDIDATE_PERSONA \
  --out ./evidence/L-03/result.json
```

**Expected observable state.**

- Gateway accepts the LICK-signed envelope.
- `KoreMesh (validator transport)` processes the request; state transitions to the expected ordinal.
- A `BFTQuorum` record is written with `anchor_tx_id` populated within 90 seconds.
- Observability dashboard shows the candidate's span with correct corridor tag.
- Sentinel shows no new cases for the candidate persona.

**Pass criteria.**

- Evidence artefact `result.json` is signed and machine-verifiable.
- The candidate identifies the `BFTQuorum` record in the audit trail within 3 minutes.
- The candidate explains the doctrinal pillar satisfied: *'Epoch rotation and key hygiene.'*.
- Sentinel confirms zero new open cases after exercise completion.

**Failure branches.**

- Unsigned body → admission denied; `reason=lick_signature_missing`. Re-sign and re-submit.
- Expired entitlement → denied; `reason=entitlement_expired`. Contact invigilator.
- Anchor timeout → `anchor_pending=true`; compaction resolves within 5 minutes; document delay.

**Evidentiary artefacts.**

- `result.json` — full API response with `anchor_tx_id`.
- Span identifier from the observability dashboard.
- Screenshot of the `BFTQuorum` record in the audit trail.
- Evidence bundle at `/home/candidate/evidence/L-03/`.

**Time budget.** 30 minutes.


### 5.4 L-04 — EpochRotation

**Outcome mapping.** LO-VO-P-04.

**Objective.** Demonstrate sovereign handling of `EpochRotation` within `KoreChain.Validators`.  Produce a machine-verifiable evidence artefact showing correct invocation and state transition.

**Pre-conditions.** Pre-flight complete. Prior exercises L-01 through L-3 passed.

**Sovereign commands.**

```bash
korecli validator-operations evidence \
  --corridor corridor:sandbox:validator-operations-p \
  --concept epochrotation \
  --persona $CANDIDATE_PERSONA \
  --out ./evidence/L-04/result.json
```

**Expected observable state.**

- Gateway accepts the LICK-signed envelope.
- `KoreChain.Validators` processes the request; state transitions to the expected ordinal.
- A `EpochRotation` record is written with `anchor_tx_id` populated within 90 seconds.
- Observability dashboard shows the candidate's span with correct corridor tag.
- Sentinel shows no new cases for the candidate persona.

**Pass criteria.**

- Evidence artefact `result.json` is signed and machine-verifiable.
- The candidate identifies the `EpochRotation` record in the audit trail within 3 minutes.
- The candidate explains the doctrinal pillar satisfied: *'Slashing conditions and forfeiture ledger.'*.
- Sentinel confirms zero new open cases after exercise completion.

**Failure branches.**

- Unsigned body → admission denied; `reason=lick_signature_missing`. Re-sign and re-submit.
- Expired entitlement → denied; `reason=entitlement_expired`. Contact invigilator.
- Anchor timeout → `anchor_pending=true`; compaction resolves within 5 minutes; document delay.

**Evidentiary artefacts.**

- `result.json` — full API response with `anchor_tx_id`.
- Span identifier from the observability dashboard.
- Screenshot of the `EpochRotation` record in the audit trail.
- Evidence bundle at `/home/candidate/evidence/L-04/`.

**Time budget.** 40 minutes.


### 5.5 L-05 — SlashingLedger

**Outcome mapping.** LO-VO-P-05.

**Objective.** Demonstrate sovereign handling of `SlashingLedger` within `KoreChain`.  Produce a machine-verifiable evidence artefact showing correct invocation and state transition.

**Pre-conditions.** Pre-flight complete. Prior exercises L-01 through L-4 passed.

**Sovereign commands.**

```bash
korecli validator-operations status \
  --corridor corridor:sandbox:validator-operations-p \
  --concept slashingledger \
  --persona $CANDIDATE_PERSONA \
  --out ./evidence/L-05/result.json
```

**Expected observable state.**

- Gateway accepts the LICK-signed envelope.
- `KoreChain` processes the request; state transitions to the expected ordinal.
- A `SlashingLedger` record is written with `anchor_tx_id` populated within 90 seconds.
- Observability dashboard shows the candidate's span with correct corridor tag.
- Sentinel shows no new cases for the candidate persona.

**Pass criteria.**

- Evidence artefact `result.json` is signed and machine-verifiable.
- The candidate identifies the `SlashingLedger` record in the audit trail within 3 minutes.
- The candidate explains the doctrinal pillar satisfied: *'Validator observability — DriftScore, QuestLedger.'*.
- Sentinel confirms zero new open cases after exercise completion.

**Failure branches.**

- Unsigned body → admission denied; `reason=lick_signature_missing`. Re-sign and re-submit.
- Expired entitlement → denied; `reason=entitlement_expired`. Contact invigilator.
- Anchor timeout → `anchor_pending=true`; compaction resolves within 5 minutes; document delay.

**Evidentiary artefacts.**

- `result.json` — full API response with `anchor_tx_id`.
- Span identifier from the observability dashboard.
- Screenshot of the `SlashingLedger` record in the audit trail.
- Evidence bundle at `/home/candidate/evidence/L-05/`.

**Time budget.** 50 minutes.


### 5.6 L-06 — DoubleSignGuard

**Outcome mapping.** LO-VO-P-06.

**Objective.** Demonstrate sovereign handling of `DoubleSignGuard` within `KoreMesh (validator transport)`.  Produce a machine-verifiable evidence artefact showing correct invocation and state transition.

**Pre-conditions.** Pre-flight complete. Prior exercises L-01 through L-5 passed.

**Sovereign commands.**

```bash
korecli validator-operations review \
  --corridor corridor:sandbox:validator-operations-p \
  --concept doublesignguard \
  --persona $CANDIDATE_PERSONA \
  --out ./evidence/L-06/result.json
```

**Expected observable state.**

- Gateway accepts the LICK-signed envelope.
- `KoreMesh (validator transport)` processes the request; state transitions to the expected ordinal.
- A `DoubleSignGuard` record is written with `anchor_tx_id` populated within 90 seconds.
- Observability dashboard shows the candidate's span with correct corridor tag.
- Sentinel shows no new cases for the candidate persona.

**Pass criteria.**

- Evidence artefact `result.json` is signed and machine-verifiable.
- The candidate identifies the `DoubleSignGuard` record in the audit trail within 3 minutes.
- The candidate explains the doctrinal pillar satisfied: *'Disaster recovery with deterministic replay.'*.
- Sentinel confirms zero new open cases after exercise completion.

**Failure branches.**

- Unsigned body → admission denied; `reason=lick_signature_missing`. Re-sign and re-submit.
- Expired entitlement → denied; `reason=entitlement_expired`. Contact invigilator.
- Anchor timeout → `anchor_pending=true`; compaction resolves within 5 minutes; document delay.

**Evidentiary artefacts.**

- `result.json` — full API response with `anchor_tx_id`.
- Span identifier from the observability dashboard.
- Screenshot of the `DoubleSignGuard` record in the audit trail.
- Evidence bundle at `/home/candidate/evidence/L-06/`.

**Time budget.** 30 minutes.


### 5.7 L-07 — SafetyLivenessPair

**Outcome mapping.** LO-VO-P-07.

**Objective.** Demonstrate sovereign handling of `SafetyLivenessPair` within `KoreChain.Validators`.  Produce a machine-verifiable evidence artefact showing correct invocation and state transition.

**Pre-conditions.** Pre-flight complete. Prior exercises L-01 through L-6 passed.

**Sovereign commands.**

```bash
korecli validator-operations attest \
  --corridor corridor:sandbox:validator-operations-p \
  --concept safetylivenesspair \
  --persona $CANDIDATE_PERSONA \
  --out ./evidence/L-07/result.json
```

**Expected observable state.**

- Gateway accepts the LICK-signed envelope.
- `KoreChain.Validators` processes the request; state transitions to the expected ordinal.
- A `SafetyLivenessPair` record is written with `anchor_tx_id` populated within 90 seconds.
- Observability dashboard shows the candidate's span with correct corridor tag.
- Sentinel shows no new cases for the candidate persona.

**Pass criteria.**

- Evidence artefact `result.json` is signed and machine-verifiable.
- The candidate identifies the `SafetyLivenessPair` record in the audit trail within 3 minutes.
- The candidate explains the doctrinal pillar satisfied: *'Evidence must survive Board, regulator, and sovereign-auditor scrutiny.'*.
- Sentinel confirms zero new open cases after exercise completion.

**Failure branches.**

- Unsigned body → admission denied; `reason=lick_signature_missing`. Re-sign and re-submit.
- Expired entitlement → denied; `reason=entitlement_expired`. Contact invigilator.
- Anchor timeout → `anchor_pending=true`; compaction resolves within 5 minutes; document delay.

**Evidentiary artefacts.**

- `result.json` — full API response with `anchor_tx_id`.
- Span identifier from the observability dashboard.
- Screenshot of the `SafetyLivenessPair` record in the audit trail.
- Evidence bundle at `/home/candidate/evidence/L-07/`.

**Time budget.** 40 minutes.


### 5.8 L-08 — ValidatorDossier

**Outcome mapping.** LO-VO-P-08.

**Objective.** Demonstrate sovereign handling of `ValidatorDossier` within `KoreChain`.  Produce a machine-verifiable evidence artefact showing correct invocation and state transition.

**Pre-conditions.** Pre-flight complete. Prior exercises L-01 through L-7 passed.

**Sovereign commands.**

```bash
korecli validator-operations anchor \
  --corridor corridor:sandbox:validator-operations-p \
  --concept validatordossier \
  --persona $CANDIDATE_PERSONA \
  --out ./evidence/L-08/result.json
```

**Expected observable state.**

- Gateway accepts the LICK-signed envelope.
- `KoreChain` processes the request; state transitions to the expected ordinal.
- A `ValidatorDossier` record is written with `anchor_tx_id` populated within 90 seconds.
- Observability dashboard shows the candidate's span with correct corridor tag.
- Sentinel shows no new cases for the candidate persona.

**Pass criteria.**

- Evidence artefact `result.json` is signed and machine-verifiable.
- The candidate identifies the `ValidatorDossier` record in the audit trail within 3 minutes.
- The candidate explains the doctrinal pillar satisfied: *'Genesis pipeline — stage-gated validator activation.'*.
- Sentinel confirms zero new open cases after exercise completion.

**Failure branches.**

- Unsigned body → admission denied; `reason=lick_signature_missing`. Re-sign and re-submit.
- Expired entitlement → denied; `reason=entitlement_expired`. Contact invigilator.
- Anchor timeout → `anchor_pending=true`; compaction resolves within 5 minutes; document delay.

**Evidentiary artefacts.**

- `result.json` — full API response with `anchor_tx_id`.
- Span identifier from the observability dashboard.
- Screenshot of the `ValidatorDossier` record in the audit trail.
- Evidence bundle at `/home/candidate/evidence/L-08/`.

**Time budget.** 50 minutes.


### 5.9 L-09 — AttestationGossip

**Outcome mapping.** LO-VO-P-09.

**Objective.** Demonstrate sovereign handling of `AttestationGossip` within `KoreMesh (validator transport)`.  Produce a machine-verifiable evidence artefact showing correct invocation and state transition.

**Pre-conditions.** Pre-flight complete. Prior exercises L-01 through L-8 passed.

**Sovereign commands.**

```bash
korecli validator-operations evidence \
  --corridor corridor:sandbox:validator-operations-p \
  --concept attestationgossip \
  --persona $CANDIDATE_PERSONA \
  --out ./evidence/L-09/result.json
```

**Expected observable state.**

- Gateway accepts the LICK-signed envelope.
- `KoreMesh (validator transport)` processes the request; state transitions to the expected ordinal.
- A `AttestationGossip` record is written with `anchor_tx_id` populated within 90 seconds.
- Observability dashboard shows the candidate's span with correct corridor tag.
- Sentinel shows no new cases for the candidate persona.

**Pass criteria.**

- Evidence artefact `result.json` is signed and machine-verifiable.
- The candidate identifies the `AttestationGossip` record in the audit trail within 3 minutes.
- The candidate explains the doctrinal pillar satisfied: *'BFT quorum maths and threshold-signature operation.'*.
- Sentinel confirms zero new open cases after exercise completion.

**Failure branches.**

- Unsigned body → admission denied; `reason=lick_signature_missing`. Re-sign and re-submit.
- Expired entitlement → denied; `reason=entitlement_expired`. Contact invigilator.
- Anchor timeout → `anchor_pending=true`; compaction resolves within 5 minutes; document delay.

**Evidentiary artefacts.**

- `result.json` — full API response with `anchor_tx_id`.
- Span identifier from the observability dashboard.
- Screenshot of the `AttestationGossip` record in the audit trail.
- Evidence bundle at `/home/candidate/evidence/L-09/`.

**Time budget.** 30 minutes.


### 5.10 L-10 — ConsensusReplay

**Outcome mapping.** LO-VO-P-10.

**Objective.** Demonstrate sovereign handling of `ConsensusReplay` within `KoreChain.Validators`.  Produce a machine-verifiable evidence artefact showing correct invocation and state transition.

**Pre-conditions.** Pre-flight complete. Prior exercises L-01 through L-9 passed.

**Sovereign commands.**

```bash
korecli validator-operations status \
  --corridor corridor:sandbox:validator-operations-p \
  --concept consensusreplay \
  --persona $CANDIDATE_PERSONA \
  --out ./evidence/L-10/result.json
```

**Expected observable state.**

- Gateway accepts the LICK-signed envelope.
- `KoreChain.Validators` processes the request; state transitions to the expected ordinal.
- A `ConsensusReplay` record is written with `anchor_tx_id` populated within 90 seconds.
- Observability dashboard shows the candidate's span with correct corridor tag.
- Sentinel shows no new cases for the candidate persona.

**Pass criteria.**

- Evidence artefact `result.json` is signed and machine-verifiable.
- The candidate identifies the `ConsensusReplay` record in the audit trail within 3 minutes.
- The candidate explains the doctrinal pillar satisfied: *'Epoch rotation and key hygiene.'*.
- Sentinel confirms zero new open cases after exercise completion.

**Failure branches.**

- Unsigned body → admission denied; `reason=lick_signature_missing`. Re-sign and re-submit.
- Expired entitlement → denied; `reason=entitlement_expired`. Contact invigilator.
- Anchor timeout → `anchor_pending=true`; compaction resolves within 5 minutes; document delay.

**Evidentiary artefacts.**

- `result.json` — full API response with `anchor_tx_id`.
- Span identifier from the observability dashboard.
- Screenshot of the `ConsensusReplay` record in the audit trail.
- Evidence bundle at `/home/candidate/evidence/L-10/`.

**Time budget.** 40 minutes.



## 6. Advanced Exercises (Progression Preparation)

### 6.1 AL-01 — Advanced: CheckpointManifest

**Objective.** Explore edge-case behaviour of `CheckpointManifest` in `KoreChain`.  This exercise is unguided; the candidate works without step-by-step prompts and produces an evidence bundle meeting the next-tier standard.

**Scenario hint.** Invoke `CheckpointManifest` in a way that produces a `CASE_ELEVATED` in Sentinel, then document the recovery path without invoking `SovereignIntervention`. The candidate must demonstrate that the recovery path is sovereign, attributable, and anchored.

**Time budget.** 45 minutes.


### 6.2 AL-02 — Advanced: BondSlashSchedule

**Objective.** Explore edge-case behaviour of `BondSlashSchedule` in `KoreMesh (validator transport)`.  This exercise is unguided; the candidate works without step-by-step prompts and produces an evidence bundle meeting the next-tier standard.

**Scenario hint.** Invoke `BondSlashSchedule` in a way that produces a `CASE_ELEVATED` in Sentinel, then document the recovery path without invoking `SovereignIntervention`. The candidate must demonstrate that the recovery path is sovereign, attributable, and anchored.

**Time budget.** 45 minutes.


### 6.3 AL-03 — Advanced: FinalityCertificate

**Objective.** Explore edge-case behaviour of `FinalityCertificate` in `KoreChain.Validators`.  This exercise is unguided; the candidate works without step-by-step prompts and produces an evidence bundle meeting the next-tier standard.

**Scenario hint.** Invoke `FinalityCertificate` in a way that produces a `CASE_ELEVATED` in Sentinel, then document the recovery path without invoking `SovereignIntervention`. The candidate must demonstrate that the recovery path is sovereign, attributable, and anchored.

**Time budget.** 45 minutes.



## 7. Laboratory Invariants

The following invariants must hold at the end of every session:

1. `GenesisPipeline` records must always reach an anchored state before being accepted as sovereign evidence.
2. `ValidatorKeyHierarchy` records must always reach an anchored state before being accepted as sovereign evidence.
3. `BFTQuorum` records must always reach an anchored state before being accepted as sovereign evidence.
4. `EpochRotation` records must always reach an anchored state before being accepted as sovereign evidence.
5. `SlashingLedger` records must always reach an anchored state before being accepted as sovereign evidence.
6. `DoubleSignGuard` records must always reach an anchored state before being accepted as sovereign evidence.
7. `SafetyLivenessPair` records must always reach an anchored state before being accepted as sovereign evidence.
8. No candidate persona has an open Sentinel case from a production-equivalent operation.
9. Every exercise evidence bundle is signed, dated, and archived at session end.
10. The invigilator has countersigned the session close on the Bond ledger.

## 8. Incident Doctrine

If a systemic incident occurs during a lab session, candidates:

1. Stop the current exercise immediately; preserve the current state.
2. Inform the invigilator at once.
3. The invigilator opens a session incident record in the Bond ledger.
4. Candidates do not attempt workarounds; all actions are logged.
5. The invigilator escalates to the Academy infrastructure team.
6. Time lost to a systemic incident is credited by the Board of Examiners on application.

## 9. Submission and Evaluation Rubric

After each session, candidates archive evidence bundles and submit via the Academy Corridor for evaluation.

| Criterion | Weight |
|---|---:|
| Evidence artefact present and machine-verifiable | 30% |
| Correct state transitions documented | 25% |
| Doctrinal pillar cited correctly | 20% |
| Failure branches explored and documented | 15% |
| Bond of Honour maintained throughout | 10% |

Pass threshold per session: 60%. Candidates failing a session may re-sit with fresh evidence under invigilator supervision.

## 10. Closing Statement

The laboratory exercises in this runbook anchor the candidate's doctrinal understanding to production-faithful experience. Every exercise produces evidence; every piece of evidence is sovereign. The standard set here is the standard maintained throughout the holder's career.

*End of lab runbook.*

## 11. Session Close Procedures

Every laboratory session closes under a formal procedure. The procedure is mandatory; a session that closes without these steps is not sovereign evidence of the exercises performed.

### 11.1 Candidate session close steps

1. Complete the current exercise to a documented stopping state. If a mid-exercise failure exists, document it and the exercise stopping state in the evidence log before proceeding.
2. Execute the evidence archive command for the session:
```
korenet-cli evidence archive create \
  --corridor corridor:sandbox:validator-operations-p \
  --persona $CANDIDATE_PERSONA \
  --source ./evidence/<session_date>/ \
  --out ./evidence-archive/<session_date>-session-close.tar.lick
```
3. Submit the archive to the Academy Corridor:
```
korenet-cli evidence archive submit \
  --file ./evidence-archive/<session_date>-session-close.tar.lick \
  --corridor corridor:sandbox:validator-operations-p
```
4. Record the `anchor_tx_id` from the archive submission in the session log. If no `anchor_tx_id` is returned within 90 seconds, escalate to the invigilator before proceeding.
5. Present the session log to the invigilator for countersignature.
6. The invigilator countersigns the Bond ledger entry for the session.

### 11.2 Invigilator session close steps

1. Confirm all candidate personas have submitted evidence archives.
2. Confirm all `anchor_tx_id` references are populated in the session log (no `anchor_pending=true`).
3. Confirm no open Sentinel cases remain on candidate personas from production-equivalent operations.
4. Countersign the Bond ledger for the session.
5. Escalate any unresolved `CASE_OPEN` or `anchor_pending` record to the Academy infrastructure team.
6. Archive the invigilator session record as a sovereign evidence artefact.

### 11.3 Session close completion standard

A session is considered closed when:

- All evidence archives are submitted with `anchor_tx_id` populated.
- The invigilator has countersigned the Bond ledger.
- No `CASE_OPEN` on a candidate persona remains unresolved.
- The session log is archived with `anchor_tx_id` populated.

A session that does not meet the completion standard is reported to the Academy Registrar and the Board of Examiners.

## 12. Common Errors Reference

This section catalogues common errors encountered in each exercise and their correct resolutions. The list is not exhaustive; candidates must apply doctrinal reasoning to errors not listed here.

| Exercise | Common error | Cause | Correct resolution |
|---|---|---|---|
| L-01 | HTTP 401 on status query | LICK signature absent or `X-Kore-Corridor` header missing | Re-sign request at HMAC-SHA256 floor; include `X-Kore-Corridor` header |
| L-02 | `anchor_pending=true` after 90 seconds | KoreChain anchor queue backlog | Wait for compaction cycle; if > 300 seconds, escalate to invigilator |
| L-03 | Stage gate advance returns `REJECTED` | Stage gate precondition not met | Review stage-gate table (§14); satisfy gate condition before re-advancing |
| L-04 | Epoch key commitment fails with `HSM_SLOT_NOT_READY` | HSM slot not provisioned for session | Confirm slot allocation with invigilator; re-execute key ceremony after slot is confirmed |
| L-05 | `BFTQuorum` verify returns below-threshold | Validator count in sandbox below ⌈2N/3⌉+1 | Add sandbox validators per invigilator guidance; re-run quorum verify |
| L-06 | `SlashingLedger` entry shows `anchor_pending=true` > 5 min | Anchor queue congestion or sandbox compaction lag | Escalate to invigilator; do not resolve manually |
| L-07 | `DoubleSignGuard` detection not triggering in forced scenario | Fork simulation not activated | Confirm invigilator has activated fork scenario; re-run detection scan |
| L-08 | `EpochRetroAttestation` returns `AFTER_BOUNDARY` error | Retro-attestation submitted after epoch boundary | This is intentional for the failure-path exercise; document the error and the `BondSlashSchedule` Tier triggered |
| L-09 | `ValidatorDossier` update fails with `MAS_PSN02_FIELD_MISSING` | Required PSN02 field absent from dossier payload | Review MAS Notice PSN02 mandatory fields; include all required fields in update payload |
| L-10 | `ConsensusReplay` initiation rejected with `SOVEREIGN_INTERVENTION_REQUIRED` | Replay initiated without `SovereignIntervention` record | This is expected behaviour; request `SovereignIntervention` from invigilator before retrying |
| AL-01 | `CASE_ELEVATED` not appearing in Sentinel after quorum failure | Quorum breach below automated escalation threshold | Confirm quorum breach metric is above auto-escalation floor; initiate manual `CASE_ELEVATED` with invigilator clearance |
| AL-02 | `CheckpointManifest` missing for epoch in recovery exercise | Epoch boundary did not commit checkpoint due to quorum failure | Initiate checkpoint recovery via `SovereignIntervention`; document recovery path in evidence bundle |
| AL-03 | `FinalityCertificate` not withheld on below-threshold block | Certification guard not active in sandbox instance | Confirm invigilator has activated certification guard; re-trigger block proposal |

## 13. Advanced Exercises (continued)

### 13.1 AL-04 — Advanced: Multi-Validator Epoch Coordination

**Objective.** Coordinate an epoch rotation across three sandbox validators simultaneously, ensuring no validator misses the boundary block.

**Prerequisites.** Completion of L-04 and L-05 individually. Three sandbox validator credentials provided by invigilator.

**Scenario.** Three validators are active in the sandbox epoch. The epoch boundary is simulated at T+30 minutes from exercise start. The candidate must:

1. Execute the pre-rotation checklist for all three validators.
2. Confirm `ValidatorKeyHierarchy` epoch keys for all three are committed before T+25 minutes.
3. Confirm `BFTQuorum` for the incoming epoch includes all three validators.
4. Execute `EpochRetroAttestation` for any missed blocks across all three validators before the simulated boundary.
5. Confirm post-rotation verification (§13.3 of the handbook) passes for all three.

**Evidence required.**

- Three pre-rotation checklist completion records, each anchored.
- Three epoch-key commitment records.
- One BFTQuorum manifest for the incoming epoch including all three validators.
- `EpochRetroAttestation` records for any missed blocks.
- Three post-rotation verification notes, each anchored.

**Time budget.** 75 minutes.

**Marking guidance.** A candidate who completes all five steps with anchored evidence for all three validators scores full marks. One validator missing post-rotation verification: -15%. Two validators missing: -35%. Any manual stage gate advance or self-remediation of a `DoubleSignGuard` flag: immediate fail.

### 13.2 AL-05 — Advanced: Regulatory Scenario Defence

**Objective.** Defend a complete operational evidence record against a simulated regulator inspection.

**Prerequisites.** Completion of L-01 through L-10 and at least two of AL-01 through AL-04.

**Scenario.** The candidate is presented with an evidence bundle from a simulated three-session week. The bundle contains one deliberate flaw (a `SlashingLedger` entry with `anchor_tx_id=null` beyond 48 hours). The invigilator plays the role of the MAS Notice PSN02 compliance inspector.

**Candidate tasks.**

1. Review the evidence bundle and identify the flaw within 10 minutes of receipt.
2. Explain the flaw's regulatory consequence under MAS Notice PSN02 and ISO/IEC 27035.
3. Describe the correct escalation path that should have been followed.
4. Propose a remediation record to correct the gap (without altering the original record).
5. Confirm which `BondSlashSchedule` tier applies to the practitioner responsible for the gap.

**Evidence required.**

- Written flaw identification note (signed, dated).
- Regulatory consequence analysis note.
- Escalation path description.
- Draft remediation record (LICK-signed envelope).
- `BondSlashSchedule` tier citation.

**Time budget.** 60 minutes.

**Marking guidance.** Identification within 10 minutes: 20 marks. Correct regulatory consequence: 20 marks. Correct escalation path: 20 marks. Correct remediation record: 20 marks. Correct `BondSlashSchedule` tier: 20 marks. Total: 100 marks. Pass threshold for this exercise: 70 marks.

## 14. Evidence Bundle Structure Reference

Each evidence bundle submitted from a laboratory session must conform to the sovereign structure below. A bundle that does not conform is rejected by the Academy Corridor without credit.

### 14.1 Required bundle artefacts

| Artefact | Format | Minimum content |
|---|---|---|
| Session log | Signed JSON | Session ID, start/close timestamps, candidate persona, invigilator persona, anchor references |
| Per-exercise result file | Signed JSON (`result.json`) | Exercise ID, timestamp, all corridor responses, `anchor_tx_id` |
| Observability screenshots | PNG | DriftScore, SLO reading, DoubleSignGuard status at exercise conclusion |
| Span identifiers | Text list | All trace/span IDs generated during the session |
| Sentinel case references | Text list | All `CASE_OPEN` and `CASE_ELEVATED` identifiers generated during the session |
| Bond ledger countersignature | PDF scan | Invigilator countersignature on Bond ledger page for session |

### 14.2 Bundle LICK signing requirements

The archive envelope (`*.tar.lick`) must be signed at LICK Floor 2 (HMAC-SHA256 with persona-scoped nonce + timestamp). A bundle signed at Floor 0 is accepted for marking with a 10% penalty. A bundle with no LICK signature is rejected without credit.

### 14.3 Bundle naming convention

Bundles must be named following the pattern: `<YYYY-MM-DD>-<exercise_ids>-<candidate_persona_hash_prefix>.tar.lick`. A bundle that does not follow the naming convention is accepted with a 5% penalty on the Submission criterion.

*End of lab runbook.*
