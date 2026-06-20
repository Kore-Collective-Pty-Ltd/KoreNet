# KoreChain-DLT - Validator Operations - Sovereign Validator Charter (KN-SVC) - Laboratory Corridor Runbook

## 1. Abstract

This laboratory runbook is the sovereign procedural companion to the Validator Operations Sovereign Validator Charter credential. It defines the sandbox or orientation topology, the pre-flight checks, the required exercises, the invariants that bind every sitting, the incident doctrine used when the corridor goes off-nominal, and the scoring logic by which the faculty marks the practical component.

## 2. Sovereign Pillars

1. Genesis pipeline — stage-gated validator activation.
2. BFT quorum maths and threshold-signature operation.
3. Epoch rotation and key hygiene.
4. Slashing conditions and forfeiture ledger.
5. Validator observability — DriftScore, QuestLedger.
6. Disaster recovery with deterministic replay.
7. Evidence must survive Board, regulator, and sovereign-auditor scrutiny.

## 3. Corridor Topology

The issued training environment is `corridor:sandbox:validator-operations:svc-charter`. Candidates receive a KoreID training persona, a faculty-issued signing handle, a bounded evidence workspace, and access only to the modules listed in the curriculum for this track. Reset discipline follows the Academy rule: evidence survives, mutable working state does not.

## 4. Pre-Flight Checklist

1. Verify KoreChain.Validators is reachable and its evidence surfaces are current.
2. Verify KoreChain is reachable and its evidence surfaces are current.
3. Verify KoreMesh (validator transport) is reachable and its evidence surfaces are current.
4. Verify KoreChain.Validators is reachable and its evidence surfaces are current.
5. Verify KoreChain is reachable and its evidence surfaces are current.
6. Verify KoreMesh (validator transport) is reachable and its evidence surfaces are current.
7. Verify KoreChain.Validators is reachable and its evidence surfaces are current.
8. Verify KoreChain is reachable and its evidence surfaces are current.
9. Verify KoreMesh (validator transport) is reachable and its evidence surfaces are current.
10. Verify KoreChain.Validators is reachable and its evidence surfaces are current.
11. Verify KoreChain is reachable and its evidence surfaces are current.
12. Verify KoreMesh (validator transport) is reachable and its evidence surfaces are current.
13. Verify KoreChain.Validators is reachable and its evidence surfaces are current.
14. Verify KoreChain is reachable and its evidence surfaces are current.
15. Verify KoreMesh (validator transport) is reachable and its evidence surfaces are current.

## 5. Lab Exercises

### 5.1 L-01 - GenesisPipeline

Outcome mapping: `LO-VO-SVC-01`.

Pre-conditions: candidate persona, corridor entitlement, and the `KoreChain.Validators` evidence surface are active and attributable.

Objective: inspect or operate `GenesisPipeline` in `KoreChain.Validators` and show why the following concept description matters in practice: Validator activation pipeline with cryptographic stage gates..

Procedure:

1. Open the issued corridor or workshop lane for `KoreChain.Validators`.
2. Retrieve the signed identifier or evidence reference for `GenesisPipeline`.
3. Compare observed state against the doctrinal pillar 'Genesis pipeline — stage-gated validator activation.'.
4. Record expected state, exception posture, and countersignature requirement.
5. Seal the exercise evidence in the candidate workspace.

Expected observable state: attributable identifiers, named module state, and a sealed record that can be moderated without reconstruction.

Pass criteria: the candidate identifies the correct control or evidence consequence of `GenesisPipeline` and produces a complete submission bundle.

Failure branches: stale evidence, unsigned activity, wrong corridor, or doctrinal overreach trigger pause and escalation.

Evidentiary artefacts: signed extracts, countersigned notes, rubric references, and the sealed exercise bundle.

Estimated time budget: 38 minutes.
### 5.2 L-02 - ValidatorKeyHierarchy

Outcome mapping: `LO-VO-SVC-02`.

Pre-conditions: candidate persona, corridor entitlement, and the `KoreChain` evidence surface are active and attributable.

Objective: inspect or operate `ValidatorKeyHierarchy` in `KoreChain` and show why the following concept description matters in practice: Root/Epoch/Operational key tree with HSM custody..

Procedure:

1. Open the issued corridor or workshop lane for `KoreChain`.
2. Retrieve the signed identifier or evidence reference for `ValidatorKeyHierarchy`.
3. Compare observed state against the doctrinal pillar 'BFT quorum maths and threshold-signature operation.'.
4. Record expected state, exception posture, and countersignature requirement.
5. Seal the exercise evidence in the candidate workspace.

Expected observable state: attributable identifiers, named module state, and a sealed record that can be moderated without reconstruction.

Pass criteria: the candidate identifies the correct control or evidence consequence of `ValidatorKeyHierarchy` and produces a complete submission bundle.

Failure branches: stale evidence, unsigned activity, wrong corridor, or doctrinal overreach trigger pause and escalation.

Evidentiary artefacts: signed extracts, countersigned notes, rubric references, and the sealed exercise bundle.

Estimated time budget: 41 minutes.
### 5.3 L-03 - BFTQuorum

Outcome mapping: `LO-VO-SVC-03`.

Pre-conditions: candidate persona, corridor entitlement, and the `KoreMesh (validator transport)` evidence surface are active and attributable.

Objective: inspect or operate `BFTQuorum` in `KoreMesh (validator transport)` and show why the following concept description matters in practice: ⌈2N/3⌉+1 threshold signature rule enforced per epoch..

Procedure:

1. Open the issued corridor or workshop lane for `KoreMesh (validator transport)`.
2. Retrieve the signed identifier or evidence reference for `BFTQuorum`.
3. Compare observed state against the doctrinal pillar 'Epoch rotation and key hygiene.'.
4. Record expected state, exception posture, and countersignature requirement.
5. Seal the exercise evidence in the candidate workspace.

Expected observable state: attributable identifiers, named module state, and a sealed record that can be moderated without reconstruction.

Pass criteria: the candidate identifies the correct control or evidence consequence of `BFTQuorum` and produces a complete submission bundle.

Failure branches: stale evidence, unsigned activity, wrong corridor, or doctrinal overreach trigger pause and escalation.

Evidentiary artefacts: signed extracts, countersigned notes, rubric references, and the sealed exercise bundle.

Estimated time budget: 44 minutes.
### 5.4 L-04 - EpochRotation

Outcome mapping: `LO-VO-SVC-04`.

Pre-conditions: candidate persona, corridor entitlement, and the `KoreChain.Validators` evidence surface are active and attributable.

Objective: inspect or operate `EpochRotation` in `KoreChain.Validators` and show why the following concept description matters in practice: Periodic epoch boundary with validator set commitment..

Procedure:

1. Open the issued corridor or workshop lane for `KoreChain.Validators`.
2. Retrieve the signed identifier or evidence reference for `EpochRotation`.
3. Compare observed state against the doctrinal pillar 'Slashing conditions and forfeiture ledger.'.
4. Record expected state, exception posture, and countersignature requirement.
5. Seal the exercise evidence in the candidate workspace.

Expected observable state: attributable identifiers, named module state, and a sealed record that can be moderated without reconstruction.

Pass criteria: the candidate identifies the correct control or evidence consequence of `EpochRotation` and produces a complete submission bundle.

Failure branches: stale evidence, unsigned activity, wrong corridor, or doctrinal overreach trigger pause and escalation.

Evidentiary artefacts: signed extracts, countersigned notes, rubric references, and the sealed exercise bundle.

Estimated time budget: 47 minutes.
### 5.5 L-05 - SlashingLedger

Outcome mapping: `LO-VO-SVC-05`.

Pre-conditions: candidate persona, corridor entitlement, and the `KoreChain` evidence surface are active and attributable.

Objective: inspect or operate `SlashingLedger` in `KoreChain` and show why the following concept description matters in practice: Forfeiture record for validator misbehaviour..

Procedure:

1. Open the issued corridor or workshop lane for `KoreChain`.
2. Retrieve the signed identifier or evidence reference for `SlashingLedger`.
3. Compare observed state against the doctrinal pillar 'Validator observability — DriftScore, QuestLedger.'.
4. Record expected state, exception posture, and countersignature requirement.
5. Seal the exercise evidence in the candidate workspace.

Expected observable state: attributable identifiers, named module state, and a sealed record that can be moderated without reconstruction.

Pass criteria: the candidate identifies the correct control or evidence consequence of `SlashingLedger` and produces a complete submission bundle.

Failure branches: stale evidence, unsigned activity, wrong corridor, or doctrinal overreach trigger pause and escalation.

Evidentiary artefacts: signed extracts, countersigned notes, rubric references, and the sealed exercise bundle.

Estimated time budget: 50 minutes.
### 5.6 L-06 - DoubleSignGuard

Outcome mapping: `LO-VO-SVC-06`.

Pre-conditions: candidate persona, corridor entitlement, and the `KoreMesh (validator transport)` evidence surface are active and attributable.

Objective: inspect or operate `DoubleSignGuard` in `KoreMesh (validator transport)` and show why the following concept description matters in practice: Detector preventing double-signing across forks..

Procedure:

1. Open the issued corridor or workshop lane for `KoreMesh (validator transport)`.
2. Retrieve the signed identifier or evidence reference for `DoubleSignGuard`.
3. Compare observed state against the doctrinal pillar 'Disaster recovery with deterministic replay.'.
4. Record expected state, exception posture, and countersignature requirement.
5. Seal the exercise evidence in the candidate workspace.

Expected observable state: attributable identifiers, named module state, and a sealed record that can be moderated without reconstruction.

Pass criteria: the candidate identifies the correct control or evidence consequence of `DoubleSignGuard` and produces a complete submission bundle.

Failure branches: stale evidence, unsigned activity, wrong corridor, or doctrinal overreach trigger pause and escalation.

Evidentiary artefacts: signed extracts, countersigned notes, rubric references, and the sealed exercise bundle.

Estimated time budget: 53 minutes.
### 5.7 L-07 - SafetyLivenessPair

Outcome mapping: `LO-VO-SVC-07`.

Pre-conditions: candidate persona, corridor entitlement, and the `KoreChain.Validators` evidence surface are active and attributable.

Objective: inspect or operate `SafetyLivenessPair` in `KoreChain.Validators` and show why the following concept description matters in practice: Invariant pair observed on every block proposal..

Procedure:

1. Open the issued corridor or workshop lane for `KoreChain.Validators`.
2. Retrieve the signed identifier or evidence reference for `SafetyLivenessPair`.
3. Compare observed state against the doctrinal pillar 'Genesis pipeline — stage-gated validator activation.'.
4. Record expected state, exception posture, and countersignature requirement.
5. Seal the exercise evidence in the candidate workspace.

Expected observable state: attributable identifiers, named module state, and a sealed record that can be moderated without reconstruction.

Pass criteria: the candidate identifies the correct control or evidence consequence of `SafetyLivenessPair` and produces a complete submission bundle.

Failure branches: stale evidence, unsigned activity, wrong corridor, or doctrinal overreach trigger pause and escalation.

Evidentiary artefacts: signed extracts, countersigned notes, rubric references, and the sealed exercise bundle.

Estimated time budget: 56 minutes.
### 5.8 L-08 - ValidatorDossier

Outcome mapping: `LO-VO-SVC-08`.

Pre-conditions: candidate persona, corridor entitlement, and the `KoreChain` evidence surface are active and attributable.

Objective: inspect or operate `ValidatorDossier` in `KoreChain` and show why the following concept description matters in practice: Canonical dossier covering legal entity, custody, insurance..

Procedure:

1. Open the issued corridor or workshop lane for `KoreChain`.
2. Retrieve the signed identifier or evidence reference for `ValidatorDossier`.
3. Compare observed state against the doctrinal pillar 'BFT quorum maths and threshold-signature operation.'.
4. Record expected state, exception posture, and countersignature requirement.
5. Seal the exercise evidence in the candidate workspace.

Expected observable state: attributable identifiers, named module state, and a sealed record that can be moderated without reconstruction.

Pass criteria: the candidate identifies the correct control or evidence consequence of `ValidatorDossier` and produces a complete submission bundle.

Failure branches: stale evidence, unsigned activity, wrong corridor, or doctrinal overreach trigger pause and escalation.

Evidentiary artefacts: signed extracts, countersigned notes, rubric references, and the sealed exercise bundle.

Estimated time budget: 59 minutes.
### 5.9 L-09 - AttestationGossip

Outcome mapping: `LO-VO-SVC-09`.

Pre-conditions: candidate persona, corridor entitlement, and the `KoreMesh (validator transport)` evidence surface are active and attributable.

Objective: inspect or operate `AttestationGossip` in `KoreMesh (validator transport)` and show why the following concept description matters in practice: Peer gossip channel carrying attestations across mesh..

Procedure:

1. Open the issued corridor or workshop lane for `KoreMesh (validator transport)`.
2. Retrieve the signed identifier or evidence reference for `AttestationGossip`.
3. Compare observed state against the doctrinal pillar 'Epoch rotation and key hygiene.'.
4. Record expected state, exception posture, and countersignature requirement.
5. Seal the exercise evidence in the candidate workspace.

Expected observable state: attributable identifiers, named module state, and a sealed record that can be moderated without reconstruction.

Pass criteria: the candidate identifies the correct control or evidence consequence of `AttestationGossip` and produces a complete submission bundle.

Failure branches: stale evidence, unsigned activity, wrong corridor, or doctrinal overreach trigger pause and escalation.

Evidentiary artefacts: signed extracts, countersigned notes, rubric references, and the sealed exercise bundle.

Estimated time budget: 62 minutes.
### 5.10 L-10 - ConsensusReplay

Outcome mapping: `LO-VO-SVC-10`.

Pre-conditions: candidate persona, corridor entitlement, and the `KoreChain.Validators` evidence surface are active and attributable.

Objective: inspect or operate `ConsensusReplay` in `KoreChain.Validators` and show why the following concept description matters in practice: Deterministic replay tool for post-incident forensics..

Procedure:

1. Open the issued corridor or workshop lane for `KoreChain.Validators`.
2. Retrieve the signed identifier or evidence reference for `ConsensusReplay`.
3. Compare observed state against the doctrinal pillar 'Slashing conditions and forfeiture ledger.'.
4. Record expected state, exception posture, and countersignature requirement.
5. Seal the exercise evidence in the candidate workspace.

Expected observable state: attributable identifiers, named module state, and a sealed record that can be moderated without reconstruction.

Pass criteria: the candidate identifies the correct control or evidence consequence of `ConsensusReplay` and produces a complete submission bundle.

Failure branches: stale evidence, unsigned activity, wrong corridor, or doctrinal overreach trigger pause and escalation.

Evidentiary artefacts: signed extracts, countersigned notes, rubric references, and the sealed exercise bundle.

Estimated time budget: 65 minutes.


## 6. Advanced Exercises

1. Advanced drill on `CheckpointManifest` under mixed evidence and escalated review posture.
2. Advanced drill on `BondSlashSchedule` under mixed evidence and escalated review posture.
3. Advanced drill on `FinalityCertificate` under mixed evidence and escalated review posture.

## 7. Laboratory Invariants

1. Preserve attributable evidence for `GenesisPipeline` at every step.
2. Preserve attributable evidence for `ValidatorKeyHierarchy` at every step.
3. Preserve attributable evidence for `BFTQuorum` at every step.
4. Preserve attributable evidence for `EpochRotation` at every step.
5. Preserve attributable evidence for `SlashingLedger` at every step.
6. Preserve attributable evidence for `DoubleSignGuard` at every step.

## 8. Incident Doctrine

If the corridor, workshop surface, or role lane behaves unexpectedly, the candidate pauses immediately, records the last healthy identifier set, timestamps the deviation, captures the affected module, and alerts the invigilator. No candidate may improvise escalation powers or rewrite evidence after the fact.

## 9. Submission and Evaluation Rubric

| Dimension | Weight |
|---|---:|
| Corridor and entitlement discipline | 20% |
| Evidence and identifier quality | 20% |
| Doctrinal reasoning | 20% |
| Module-state interpretation | 20% |
| Submission quality | 20% |

## 10. References

1. docs/whitepapers/korechain-certification.md
2. docs/whitepapers/build/courses/curriculum.py
3. BIS Principles for Financial Market Infrastructures
4. MAS Notice PSN02 (PT & DPT operators)
5. ISO/IEC 27035 (Incident management)
6. SOC 2 Type II
7. IOSCO Principles for the oversight of ETN/ETP markets
8. KoreChain.Validators doctrine and production operating notes
9. KoreChain doctrine and production operating notes
10. KoreMesh (validator transport) doctrine and production operating notes

## 11. Closing Statement

The laboratory component exists to teach candidates how to handle real subsystem evidence under institutional discipline. The candidate who completes it can work inside the track's corridor without losing attribution, doctrine, or reviewability.
