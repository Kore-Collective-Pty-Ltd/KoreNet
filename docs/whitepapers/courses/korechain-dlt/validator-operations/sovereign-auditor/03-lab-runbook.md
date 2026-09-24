# KoreChain-DLT — Validator Operations — Sovereign Auditor (KN-SA-DLT-VO) — Laboratory Runbook

## 1. Abstract

This runbook is the sovereign operating manual for the laboratory component of the KoreChain-DLT Validator Operations Sovereign Auditor credential (`KN-SA-DLT-VO`). It covers the sandbox corridor topology, the pre-flight checklist, ten numbered lab exercises (L-01 through L-10), three advanced exercises for progression preparation, laboratory invariants, incident doctrine, and the submission and evaluation rubric.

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

Candidates work on the sovereign sandbox corridor `corridor:sandbox:validator-operations-sa`. The corridor is isolated from production; its inventory is sandbox inventory; its counterparties are sovereign-controlled test agents.

### 3.2 Sandbox credentials

Each candidate receives the following at cohort opening:

- KoreID persona: `persona:kn:sandbox:validator-operations:sa:candidate-<NNN>`
- Sovereign client config: `/home/candidate/.korenet/candidate-<NNN>.toml`
- LICK key family handle: `lick-family:sandbox:validator-operations:sa:<NNN>`
- Track entitlements: `entitlement:validator-operations:sandbox:sa`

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
6. Track entitlements visible: `entitlement:validator-operations:sandbox:sa`.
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

**Outcome mapping.** LO-VO-SA-01.

**Objective.** Demonstrate sovereign handling of `GenesisPipeline` within `KoreChain.Validators`.  Produce a machine-verifiable evidence artefact showing correct invocation and state transition.

**Pre-conditions.** Pre-flight complete.

**Sovereign commands.**

```bash
korecli validator-operations review \
  --corridor corridor:sandbox:validator-operations-sa \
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

**Outcome mapping.** LO-VO-SA-02.

**Objective.** Demonstrate sovereign handling of `ValidatorKeyHierarchy` within `KoreChain`.  Produce a machine-verifiable evidence artefact showing correct invocation and state transition.

**Pre-conditions.** Pre-flight complete. Prior exercises L-01 through L-1 passed.

**Sovereign commands.**

```bash
korecli validator-operations attest \
  --corridor corridor:sandbox:validator-operations-sa \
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

**Outcome mapping.** LO-VO-SA-03.

**Objective.** Demonstrate sovereign handling of `BFTQuorum` within `KoreMesh (validator transport)`.  Produce a machine-verifiable evidence artefact showing correct invocation and state transition.

**Pre-conditions.** Pre-flight complete. Prior exercises L-01 through L-2 passed.

**Sovereign commands.**

```bash
korecli validator-operations anchor \
  --corridor corridor:sandbox:validator-operations-sa \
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
  - The candidate explains the doctrinal pillar satisfied: *'Slashing conditions and forfeiture ledger.'*.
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

**Outcome mapping.** LO-VO-SA-04.

**Objective.** Demonstrate sovereign handling of `EpochRotation` within `KoreChain.Validators`.  Produce a machine-verifiable evidence artefact showing correct invocation and state transition.

**Pre-conditions.** Pre-flight complete. Prior exercises L-01 through L-3 passed.

**Sovereign commands.**

```bash
korecli validator-operations evidence \
  --corridor corridor:sandbox:validator-operations-sa \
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

**Outcome mapping.** LO-VO-SA-05.

**Objective.** Demonstrate sovereign handling of `SlashingLedger` within `KoreChain`.  Produce a machine-verifiable evidence artefact showing correct invocation and state transition.

**Pre-conditions.** Pre-flight complete. Prior exercises L-01 through L-4 passed.

**Sovereign commands.**

```bash
korecli validator-operations status \
  --corridor corridor:sandbox:validator-operations-sa \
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

**Outcome mapping.** LO-VO-SA-06.

**Objective.** Demonstrate sovereign handling of `DoubleSignGuard` within `KoreMesh (validator transport)`.  Produce a machine-verifiable evidence artefact showing correct invocation and state transition.

**Pre-conditions.** Pre-flight complete. Prior exercises L-01 through L-5 passed.

**Sovereign commands.**

```bash
korecli validator-operations review \
  --corridor corridor:sandbox:validator-operations-sa \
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

**Outcome mapping.** LO-VO-SA-07.

**Objective.** Demonstrate sovereign handling of `SafetyLivenessPair` within `KoreChain.Validators`.  Produce a machine-verifiable evidence artefact showing correct invocation and state transition.

**Pre-conditions.** Pre-flight complete. Prior exercises L-01 through L-6 passed.

**Sovereign commands.**

```bash
korecli validator-operations attest \
  --corridor corridor:sandbox:validator-operations-sa \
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
  - The candidate explains the doctrinal pillar satisfied: *'Genesis pipeline — stage-gated validator activation.'*.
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

**Outcome mapping.** LO-VO-SA-08.

**Objective.** Demonstrate sovereign handling of `ValidatorDossier` within `KoreChain`.  Produce a machine-verifiable evidence artefact showing correct invocation and state transition.

**Pre-conditions.** Pre-flight complete. Prior exercises L-01 through L-7 passed.

**Sovereign commands.**

```bash
korecli validator-operations anchor \
  --corridor corridor:sandbox:validator-operations-sa \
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
- The candidate explains the doctrinal pillar satisfied: *'BFT quorum maths and threshold-signature operation.'*.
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

**Outcome mapping.** LO-VO-SA-09.

**Objective.** Demonstrate sovereign handling of `AttestationGossip` within `KoreMesh (validator transport)`.  Produce a machine-verifiable evidence artefact showing correct invocation and state transition.

**Pre-conditions.** Pre-flight complete. Prior exercises L-01 through L-8 passed.

**Sovereign commands.**

```bash
korecli validator-operations evidence \
  --corridor corridor:sandbox:validator-operations-sa \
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
- The candidate explains the doctrinal pillar satisfied: *'Epoch rotation and key hygiene.'*.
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

**Outcome mapping.** LO-VO-SA-10.

**Objective.** Demonstrate sovereign handling of `ConsensusReplay` within `KoreChain.Validators`.  Produce a machine-verifiable evidence artefact showing correct invocation and state transition.

**Pre-conditions.** Pre-flight complete. Prior exercises L-01 through L-9 passed.

**Sovereign commands.**

```bash
korecli validator-operations status \
  --corridor corridor:sandbox:validator-operations-sa \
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


## 11. Invigilator Checklist

The invigilator uses this checklist before and after each session to maintain the sovereign standard of the laboratory programme.

### 11.1 Pre-session checklist (to be completed before candidates are admitted)

| Item | Verified |
|---|---|
| Sandbox environment provisioned and accessible | |
| Corridor `corridor:sandbox:validator-operations-sa` is active | |
| Candidate persona tokens are valid and unexpired | |
| `korecli` version matches the syllabus-specified version | |
| Sentinel case register is clear for all candidate personas | |
| Evidence bundle directories created (`/home/candidate/evidence/`) | |
| Observability dashboard accessible from candidate workstations | |
| Bond of Honour recitation script available | |
| Session open record created in the Bond ledger | |
| Invigilator entitlement `entitlement:academy:invigilator:lab` is active | |
| Emergency escalation contact list posted in the laboratory | |
| All prior session evidence bundles archived and inaccessible to candidates | |
| Candidate attendance register confirmed | |

### 11.2 Post-session checklist (to be completed after candidates are dismissed)

| Item | Verified |
|---|---|
| All candidate evidence bundles archived at `/home/academy/evidence-archive/` | |
| Sentinel case register confirmed clear (no residual open cases) | |
| Session close record signed in the Bond ledger by invigilator | |
| Any session incidents documented in the session incident register | |
| Candidate performance notes submitted to the Academy Registrar | |
| Candidate personas de-activated for the session | |
| Observability dashboard session data preserved for audit | |
| Evidence archive anchored on KoreChain with `anchor_tx_id` confirmed | |
| Any lost-time claims from candidates received and forwarded to Board of Examiners | |
| Next session preparation tasks assigned | |

## 12. Session Journal Template

The invigilator maintains a written session journal for each laboratory session. The journal is a sovereign document retained for 7 years.

```
SESSION JOURNAL
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Session date      :
Session reference :
Corridor          : corridor:sandbox:validator-operations-sa
Invigilator       :
Candidates present: [list]

Pre-session checklist completed    : YES / NO
Any items not verified             : [details or NONE]

EXERCISES CONDUCTED
━━━━━━━━━━━━━━━━━━━
| Exercise | Candidate | Start | End | Pass/Fail | Notes |
|---|---|---|---|---|---|
|  |  |  |  |  |  |

INCIDENTS DURING SESSION
━━━━━━━━━━━━━━━━━━━━━━━━
[Details of any incidents, or NONE]

POST-SESSION CHECKLIST COMPLETED   : YES / NO
Any items not verified             : [details or NONE]

Evidence archive anchor_tx_id      :

INVIGILATOR SIGNATURE (under Bond) :
DATE                               :
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
```

## 13. Candidate Self-Certification Checklist

Before submitting an evidence bundle for evaluation, the candidate self-certifies the following:

| Item | Self-certified |
|---|---|
| All evidence artefacts are machine-verifiable (not fabricated or copied) | |
| Every `result.json` was produced by the candidate's sovereign commands | |
| Every `result.json` has an `anchor_tx_id` populated (not null) | |
| Every evidence bundle is signed with the candidate persona LICK key | |
| No prior session's evidence bundle has been included in this submission | |
| The doctrinal pillar citation in the session notes is correct and specific | |
| Failure branches explored are documented with specific error codes | |
| The session was conducted without Bond of Honour breach | |
| The submission timestamp is within the session close window | |

The candidate signs the self-certification form under Bond before submitting. A self-certification that is later found to be materially false is a Bond of Honour infraction and may result in disqualification from the credential programme.

## 14. Troubleshooting Guide

### 14.1 `LICK_SIGNATURE_MISSING` error

**Symptom.** The gateway rejects the submission with `reason=lick_signature_missing`.

**Cause.** The envelope body was not signed with the candidate persona's LICK key before submission.

**Remediation.** Re-sign the envelope using `korecli sign-envelope --persona $CANDIDATE_PERSONA --in envelope.json --out envelope-signed.json` and resubmit.

**Evidence.** Document the unsigned attempt in the evidence bundle failure log before resubmitting. The unsigned attempt record is evidence of correct failure handling.

### 14.2 `ENTITLEMENT_EXPIRED` error

**Symptom.** The gateway rejects the submission with `reason=entitlement_expired`.

**Cause.** The candidate persona's session entitlement has expired. Session entitlements have a 90-minute validity window.

**Remediation.** Contact the invigilator. The invigilator renews the entitlement via the Academy administration portal. Time lost to entitlement expiry is credited by the Board of Examiners on application.

### 14.3 `anchor_pending=true` beyond 5 minutes

**Symptom.** The `result.json` shows `anchor_pending=true` after more than 5 minutes.

**Cause.** KoreChain batch compaction has been delayed. This is a systemic condition, not a candidate error.

**Remediation.** Document the delay in the evidence bundle failure log with a timestamp. Wait for a maximum of 10 minutes; if `anchor_pending` remains true, inform the invigilator and open a session incident record. Time lost to anchor delays is credited.

### 14.4 Sentinel `CASE_OPEN` after exercise completion

**Symptom.** Sentinel shows an open case on the candidate persona after an exercise is completed.

**Cause.** A prior failure attempt triggered a Sentinel case that was not resolved during the failure branch documentation step.

**Remediation.** Identify the case via `korecli sentinel list-cases --persona $CANDIDATE_PERSONA`. Determine the case trigger and document it. The invigilator closes the case after confirming it is attributable to a documented exercise attempt. The case itself is retained in the evidence bundle as evidence of failure-branch handling.


## 15. Evidence Bundle Naming Convention

All evidence artefacts produced during laboratory sessions must follow the naming convention:

```
/home/candidate/evidence/<exercise-id>/<artefact-type>-<timestamp-yyyymmdd-hhmmss>.json
```

Where `<artefact-type>` is one of: `result`, `span`, `screenshot-description`, `failure-log`, `doctrinal-citation`.

The evidence bundle root is:

```
/home/candidate/evidence/<exercise-id>/
  result-<timestamp>.json
  span-<timestamp>.json
  failure-log-<timestamp>.json
  doctrinal-citation-<timestamp>.txt
  self-cert-<timestamp>.txt
```

All files must be present before submission. A bundle missing the `doctrinal-citation` or `failure-log` artefacts is incomplete and will be returned to the candidate without evaluation.

The `doctrinal-citation` artefact is a plain text file containing: (1) the concept name, (2) the module name, (3) the doctrinal pillar satisfied (pillar number and name), and (4) a one-sentence explanation of why this exercise satisfies that pillar.

The `failure-log` artefact documents at least one failure branch explored during the exercise, stating: the error code observed, the cause (from §14), and the remediation action taken. If no failure was observed (the submission succeeded on first attempt), the candidate documents the most likely failure mode for the exercise and the expected error code.

*End of laboratory runbook.*
