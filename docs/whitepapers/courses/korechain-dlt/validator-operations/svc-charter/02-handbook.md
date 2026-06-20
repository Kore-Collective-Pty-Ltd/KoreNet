# KoreChain-DLT - Validator Operations - Sovereign Validator Charter (KN-SVC) - Student Handbook

## 1. Abstract

This handbook is the sovereign institutional textbook for the KoreChain-DLT Validator Operations Sovereign Validator Charter credential. It is authored from the live curriculum registry and the Kore Nation's operating doctrine and is intended to teach candidates how the track's named modules, concepts, and regulatory anchors fit together as a governed system rather than as isolated terms.

The handbook follows the shared course-material contract used throughout the repository: abstract and pillars, historical and doctrinal context, a module deep-dive for every anchor module, cross-module flows, regulatory interpretation, a concept catalogue, worked exemplars, pitfalls, exam preparation mapping, and a reading list. It is designed to be used alongside the other five artefacts in the same unit.

## 2. Sovereign Pillars

1. Genesis pipeline — stage-gated validator activation.
2. BFT quorum maths and threshold-signature operation.
3. Epoch rotation and key hygiene.
4. Slashing conditions and forfeiture ledger.
5. Validator observability — DriftScore, QuestLedger.
6. Disaster recovery with deterministic replay.
7. Evidence must survive Board, regulator, and sovereign-auditor scrutiny.

## 3. Historical and Doctrinal Context

### 3.1 Why the Kore Nation authored this track

The Validator Operations track exists because sovereign operations need a common doctrine for the modules KoreChain.Validators, KoreChain, KoreMesh (validator transport). Without that doctrine, candidates can memorise tool names while still failing to preserve the evidence, timing, security, or governance posture that the Nation requires.

### 3.2 Sovereign posture

The sovereign posture of this track is defined by its doctrinal pillars: Genesis pipeline — stage-gated validator activation. BFT quorum maths and threshold-signature operation. The Nation therefore treats every route, state, anchor, or role event in this track as part of a reviewable institutional system rather than a local convenience.

### 3.3 Failure modes guarded against

The track is designed to guard against stale evidence, unsigned action, governance drift, route ambiguity, timing ambiguity, uncontrolled recovery, and summary dashboards or summaries that claim more certainty than the underlying modules can justify.

### 4.1 KoreChain.Validators

#### 4.1.1 Purpose and charter

`KoreChain.Validators` is treated in this handbook as a sovereign control surface inside the Validator Operations track. Its charter is to make `GenesisPipeline` and related corridor evidence attributable, reviewable, and governable within the broader posture 'Genesis pipeline — stage-gated validator activation.'.

#### 4.1.2 Subsystems and named components

1. GenesisPipeline service surface
2. ValidatorKeyHierarchy service surface
3. BFTQuorum service surface
4. EpochRotation service surface
5. SlashingLedger service surface
6. DoubleSignGuard service surface

#### 4.1.3 Data model with retention rules

| Field | Meaning | Retention |
|---|---|---|
| `korechain-validators_id` | Primary identifier | 7 years |
| `corridor_ref` | Corridor or routing reference | 7 years |
| `persona_ref` | Responsible persona or committee reference | 7 years |
| `state_code` | Canonical state or posture code | 7 years |
| `evidence_ref` | Pointer to signed artefact or witness record | 7 years |
| `recorded_at` | Timestamp of capture or state change | 7 years |

#### 4.1.4 Public interfaces

- `GET /v1/validator-operations/korechain-validators/status`
- `GET /v1/validator-operations/korechain-validators/evidence/{id}`
- `POST /v1/validator-operations/korechain-validators/review`
- `POST /v1/validator-operations/korechain-validators/attest`

#### 4.1.5 State machines

The module participates in the track workflow by exposing reviewable status transitions around `GenesisPipeline` and `EpochRotation`. Faculty treat these transitions as evidence-bearing states: an item is registered, validated, active, escalated, and then either closed or archived with countersignature. The exact control names vary by deployment surface, but the doctrinal requirement is constant: state change must be attributable, reversible only through authorised lanes, and reconstructable from logs or ledger material.

#### 4.1.6 Security posture

Security posture is interpreted through the track's regulatory anchors, especially BIS Principles for Financial Market Infrastructures. Threat modelling follows STRIDE: spoofed personas, tampered evidence, repudiated acts, leaked routing or custody context, degraded availability, and privilege misuse. The module is expected to emit sufficient evidence for later sovereign review.

#### 4.1.7 Operational posture

Operationally, `KoreChain.Validators` is supervised through named runbooks, corridor dashboards, and moderation-ready evidence packs. Operators, architects, and auditors use the module to verify that `EpochRotation` remains within the drift, timing, or governance boundaries declared by the track.
### 4.2 KoreChain

#### 4.2.1 Purpose and charter

`KoreChain` is treated in this handbook as a sovereign control surface inside the Validator Operations track. Its charter is to make `ValidatorKeyHierarchy` and related corridor evidence attributable, reviewable, and governable within the broader posture 'BFT quorum maths and threshold-signature operation.'.

#### 4.2.2 Subsystems and named components

1. SlashingLedger service surface
2. DoubleSignGuard service surface
3. SafetyLivenessPair service surface
4. ValidatorDossier service surface
5. AttestationGossip service surface
6. ConsensusReplay service surface

#### 4.2.3 Data model with retention rules

| Field | Meaning | Retention |
|---|---|---|
| `korechain_id` | Primary identifier | 7 years |
| `corridor_ref` | Corridor or routing reference | 7 years |
| `persona_ref` | Responsible persona or committee reference | 7 years |
| `state_code` | Canonical state or posture code | 7 years |
| `evidence_ref` | Pointer to signed artefact or witness record | 7 years |
| `recorded_at` | Timestamp of capture or state change | 7 years |

#### 4.2.4 Public interfaces

- `GET /v1/validator-operations/korechain/status`
- `GET /v1/validator-operations/korechain/evidence/{id}`
- `POST /v1/validator-operations/korechain/review`
- `POST /v1/validator-operations/korechain/attest`

#### 4.2.5 State machines

The module participates in the track workflow by exposing reviewable status transitions around `ValidatorKeyHierarchy` and `SlashingLedger`. Faculty treat these transitions as evidence-bearing states: an item is registered, validated, active, escalated, and then either closed or archived with countersignature. The exact control names vary by deployment surface, but the doctrinal requirement is constant: state change must be attributable, reversible only through authorised lanes, and reconstructable from logs or ledger material.

#### 4.2.6 Security posture

Security posture is interpreted through the track's regulatory anchors, especially MAS Notice PSN02 (PT & DPT operators). Threat modelling follows STRIDE: spoofed personas, tampered evidence, repudiated acts, leaked routing or custody context, degraded availability, and privilege misuse. The module is expected to emit sufficient evidence for later sovereign review.

#### 4.2.7 Operational posture

Operationally, `KoreChain` is supervised through named runbooks, corridor dashboards, and moderation-ready evidence packs. Operators, architects, and auditors use the module to verify that `SlashingLedger` remains within the drift, timing, or governance boundaries declared by the track.
### 4.3 KoreMesh (validator transport)

#### 4.3.1 Purpose and charter

`KoreMesh (validator transport)` is treated in this handbook as a sovereign control surface inside the Validator Operations track. Its charter is to make `BFTQuorum` and related corridor evidence attributable, reviewable, and governable within the broader posture 'Epoch rotation and key hygiene.'.

#### 4.3.2 Subsystems and named components

1. AttestationGossip service surface
2. ConsensusReplay service surface
3. CheckpointManifest service surface
4. BondSlashSchedule service surface
5. FinalityCertificate service surface
6. ValidatorUptimeSLO service surface

#### 4.3.3 Data model with retention rules

| Field | Meaning | Retention |
|---|---|---|
| `koremesh-validator-transport_id` | Primary identifier | 7 years |
| `corridor_ref` | Corridor or routing reference | 7 years |
| `persona_ref` | Responsible persona or committee reference | 7 years |
| `state_code` | Canonical state or posture code | 7 years |
| `evidence_ref` | Pointer to signed artefact or witness record | 7 years |
| `recorded_at` | Timestamp of capture or state change | 7 years |

#### 4.3.4 Public interfaces

- `GET /v1/validator-operations/koremesh-validator-transport/status`
- `GET /v1/validator-operations/koremesh-validator-transport/evidence/{id}`
- `POST /v1/validator-operations/koremesh-validator-transport/review`
- `POST /v1/validator-operations/koremesh-validator-transport/attest`

#### 4.3.5 State machines

The module participates in the track workflow by exposing reviewable status transitions around `BFTQuorum` and `DoubleSignGuard`. Faculty treat these transitions as evidence-bearing states: an item is registered, validated, active, escalated, and then either closed or archived with countersignature. The exact control names vary by deployment surface, but the doctrinal requirement is constant: state change must be attributable, reversible only through authorised lanes, and reconstructable from logs or ledger material.

#### 4.3.6 Security posture

Security posture is interpreted through the track's regulatory anchors, especially ISO/IEC 27035 (Incident management). Threat modelling follows STRIDE: spoofed personas, tampered evidence, repudiated acts, leaked routing or custody context, degraded availability, and privilege misuse. The module is expected to emit sufficient evidence for later sovereign review.

#### 4.3.7 Operational posture

Operationally, `KoreMesh (validator transport)` is supervised through named runbooks, corridor dashboards, and moderation-ready evidence packs. Operators, architects, and auditors use the module to verify that `DoubleSignGuard` remains within the drift, timing, or governance boundaries declared by the track.


## 5. Cross-Module Flows

### 5.1 Flow 1 - Intake to sealed evidence

| Step | Module | Action | Evidence |
|---|---|---|---|
| 1 | KoreChain.Validators | Intake the governing event | signed request or identifier |
| 2 | KoreChain | Validate policy and scope | countersigned review note |
| 3 | KoreMesh (validator transport) | Seal or publish the reviewed result | durable evidence envelope |

### 5.2 Flow 2 - Drift, exception, or incident

| Step | Module | Action | Evidence |
|---|---|---|---|
| 1 | KoreChain.Validators | Detect off-nominal posture | metric, identifier, or state code |
| 2 | KoreMesh (validator transport) | Escalate through the doctrinal lane | escalation or incident note |
| 3 | Board or reviewer lane | Close with attributable decision | signed closing record |

### 5.3 Flow 3 - Audit and re-attestation

| Step | Module | Action | Evidence |
|---|---|---|---|
| 1 | Faculty / operator lane | Gather track evidence | runbook or case bundle |
| 2 | Review lane | Compare against pillar and regulation | moderation worksheet |
| 3 | Auditor or Board lane | Ratify, reject, or renew | signed attestation |

## 6. Regulatory and Standards Anchors

1. BIS Principles for Financial Market Infrastructures matters because the Kore Nation interprets it as a sovereign obligation on validator operations evidence, control, and review quality.
2. MAS Notice PSN02 (PT & DPT operators) matters because the track maps it to a specific evidence, control, or review obligation inside the named modules.
3. ISO/IEC 27035 (Incident management) matters because the track maps it to a specific evidence, control, or review obligation inside the named modules.
4. SOC 2 Type II matters because the track maps it to a specific evidence, control, or review obligation inside the named modules.
5. IOSCO Principles for the oversight of ETN/ETP markets matters because the track maps it to a specific evidence, control, or review obligation inside the named modules.

## 7. Concept Catalogue

### 7.1 `GenesisPipeline`

Validator activation pipeline with cryptographic stage gates. In course doctrine, the concept is always read against the modules `KoreChain.Validators` and the pillar 'Genesis pipeline — stage-gated validator activation.'.

### 7.2 `ValidatorKeyHierarchy`

Root/Epoch/Operational key tree with HSM custody. In course doctrine, the concept is always read against the modules `KoreChain` and the pillar 'BFT quorum maths and threshold-signature operation.'.

### 7.3 `BFTQuorum`

⌈2N/3⌉+1 threshold signature rule enforced per epoch. In course doctrine, the concept is always read against the modules `KoreMesh (validator transport)` and the pillar 'Epoch rotation and key hygiene.'.

### 7.4 `EpochRotation`

Periodic epoch boundary with validator set commitment. In course doctrine, the concept is always read against the modules `KoreChain.Validators` and the pillar 'Slashing conditions and forfeiture ledger.'.

### 7.5 `SlashingLedger`

Forfeiture record for validator misbehaviour. In course doctrine, the concept is always read against the modules `KoreChain` and the pillar 'Validator observability — DriftScore, QuestLedger.'.

### 7.6 `DoubleSignGuard`

Detector preventing double-signing across forks. In course doctrine, the concept is always read against the modules `KoreMesh (validator transport)` and the pillar 'Disaster recovery with deterministic replay.'.

### 7.7 `SafetyLivenessPair`

Invariant pair observed on every block proposal. In course doctrine, the concept is always read against the modules `KoreChain.Validators` and the pillar 'Genesis pipeline — stage-gated validator activation.'.

### 7.8 `ValidatorDossier`

Canonical dossier covering legal entity, custody, insurance. In course doctrine, the concept is always read against the modules `KoreChain` and the pillar 'BFT quorum maths and threshold-signature operation.'.

### 7.9 `AttestationGossip`

Peer gossip channel carrying attestations across mesh. In course doctrine, the concept is always read against the modules `KoreMesh (validator transport)` and the pillar 'Epoch rotation and key hygiene.'.

### 7.10 `ConsensusReplay`

Deterministic replay tool for post-incident forensics. In course doctrine, the concept is always read against the modules `KoreChain.Validators` and the pillar 'Slashing conditions and forfeiture ledger.'.

### 7.11 `CheckpointManifest`

Committed checkpoint block enforced every N epochs. In course doctrine, the concept is always read against the modules `KoreChain` and the pillar 'Validator observability — DriftScore, QuestLedger.'.

### 7.12 `BondSlashSchedule`

Economic penalty schedule tied to offence severity. In course doctrine, the concept is always read against the modules `KoreMesh (validator transport)` and the pillar 'Disaster recovery with deterministic replay.'.

### 7.13 `FinalityCertificate`

Quorum-signed finality artefact for external consumers. In course doctrine, the concept is always read against the modules `KoreChain.Validators` and the pillar 'Genesis pipeline — stage-gated validator activation.'.

### 7.14 `ValidatorUptimeSLO`

99.95 % block-signing availability SLO per epoch. In course doctrine, the concept is always read against the modules `KoreChain` and the pillar 'BFT quorum maths and threshold-signature operation.'.

### 7.15 `EpochRetroAttestation`

End-of-epoch retrospective attestation of duties performed. In course doctrine, the concept is always read against the modules `KoreMesh (validator transport)` and the pillar 'Epoch rotation and key hygiene.'.

## 8. Worked Exemplars

### 8.1 Worked Exemplar 1

Scenario: the candidate is given a live-shaped validator operations event involving `GenesisPipeline` and a governance or control question tied to `ValidatorKeyHierarchy`.

Actors: named operators, reviewers, and governance holders from `KoreChain.Validators`.

Pre-conditions: corridor entitlement is valid, the relevant evidence bundle exists, and the event is still within the doctrinal time or drift boundary.

Narrative: the exemplar walks step by step through intake, verification, control decision, evidence sealing, and the final moderation or escalation outcome. Expected outputs include attributable state, audit-ready identifiers, and a clear record of who acted and why. Failure branches show what happens when evidence is stale, unsigned, or route-conflicted.

Evidentiary artefacts: signed extracts, countersigned notes, identifiers, and the final review envelope preserved for the Board of Examiners.

### 8.2 Worked Exemplar 2

Scenario: the candidate is given a live-shaped validator operations event involving `ValidatorKeyHierarchy` and a governance or control question tied to `BFTQuorum`.

Actors: named operators, reviewers, and governance holders from `KoreChain`.

Pre-conditions: corridor entitlement is valid, the relevant evidence bundle exists, and the event is still within the doctrinal time or drift boundary.

Narrative: the exemplar walks step by step through intake, verification, control decision, evidence sealing, and the final moderation or escalation outcome. Expected outputs include attributable state, audit-ready identifiers, and a clear record of who acted and why. Failure branches show what happens when evidence is stale, unsigned, or route-conflicted.

Evidentiary artefacts: signed extracts, countersigned notes, identifiers, and the final review envelope preserved for the Board of Examiners.

### 8.3 Worked Exemplar 3

Scenario: the candidate is given a live-shaped validator operations event involving `BFTQuorum` and a governance or control question tied to `EpochRotation`.

Actors: named operators, reviewers, and governance holders from `KoreMesh (validator transport)`.

Pre-conditions: corridor entitlement is valid, the relevant evidence bundle exists, and the event is still within the doctrinal time or drift boundary.

Narrative: the exemplar walks step by step through intake, verification, control decision, evidence sealing, and the final moderation or escalation outcome. Expected outputs include attributable state, audit-ready identifiers, and a clear record of who acted and why. Failure branches show what happens when evidence is stale, unsigned, or route-conflicted.

Evidentiary artefacts: signed extracts, countersigned notes, identifiers, and the final review envelope preserved for the Board of Examiners.

### 8.4 Worked Exemplar 4

Scenario: the candidate is given a live-shaped validator operations event involving `EpochRotation` and a governance or control question tied to `SlashingLedger`.

Actors: named operators, reviewers, and governance holders from `KoreChain.Validators`.

Pre-conditions: corridor entitlement is valid, the relevant evidence bundle exists, and the event is still within the doctrinal time or drift boundary.

Narrative: the exemplar walks step by step through intake, verification, control decision, evidence sealing, and the final moderation or escalation outcome. Expected outputs include attributable state, audit-ready identifiers, and a clear record of who acted and why. Failure branches show what happens when evidence is stale, unsigned, or route-conflicted.

Evidentiary artefacts: signed extracts, countersigned notes, identifiers, and the final review envelope preserved for the Board of Examiners.

### 8.5 Worked Exemplar 5

Scenario: the candidate is given a live-shaped validator operations event involving `SlashingLedger` and a governance or control question tied to `DoubleSignGuard`.

Actors: named operators, reviewers, and governance holders from `KoreChain`.

Pre-conditions: corridor entitlement is valid, the relevant evidence bundle exists, and the event is still within the doctrinal time or drift boundary.

Narrative: the exemplar walks step by step through intake, verification, control decision, evidence sealing, and the final moderation or escalation outcome. Expected outputs include attributable state, audit-ready identifiers, and a clear record of who acted and why. Failure branches show what happens when evidence is stale, unsigned, or route-conflicted.

Evidentiary artefacts: signed extracts, countersigned notes, identifiers, and the final review envelope preserved for the Board of Examiners.

## 9. Common Pitfalls and Corrective Doctrine

1. Pitfall: treating `GenesisPipeline` as self-explanatory. Sovereign cost: hidden ambiguity reaches production or moderation. Corrective doctrine: force the candidate to tie the concept back to a named module, actor, and evidence surface.
2. Pitfall: mishandling `ValidatorKeyHierarchy`. Sovereign cost: governance, timing, or control drift. Corrective doctrine: return to the named module, doctrinal pillar, and signed evidence pack before acting.
3. Pitfall: mishandling `BFTQuorum`. Sovereign cost: governance, timing, or control drift. Corrective doctrine: return to the named module, doctrinal pillar, and signed evidence pack before acting.
4. Pitfall: mishandling `EpochRotation`. Sovereign cost: governance, timing, or control drift. Corrective doctrine: return to the named module, doctrinal pillar, and signed evidence pack before acting.
5. Pitfall: mishandling `SlashingLedger`. Sovereign cost: governance, timing, or control drift. Corrective doctrine: return to the named module, doctrinal pillar, and signed evidence pack before acting.
6. Pitfall: mishandling `DoubleSignGuard`. Sovereign cost: governance, timing, or control drift. Corrective doctrine: return to the named module, doctrinal pillar, and signed evidence pack before acting.
7. Pitfall: mishandling `SafetyLivenessPair`. Sovereign cost: governance, timing, or control drift. Corrective doctrine: return to the named module, doctrinal pillar, and signed evidence pack before acting.
8. Pitfall: mishandling `ValidatorDossier`. Sovereign cost: governance, timing, or control drift. Corrective doctrine: return to the named module, doctrinal pillar, and signed evidence pack before acting.
9. Pitfall: mishandling `AttestationGossip`. Sovereign cost: governance, timing, or control drift. Corrective doctrine: return to the named module, doctrinal pillar, and signed evidence pack before acting.
10. Pitfall: mishandling `ConsensusReplay`. Sovereign cost: governance, timing, or control drift. Corrective doctrine: return to the named module, doctrinal pillar, and signed evidence pack before acting.

## 10. Exam Preparation Map

Candidates should map the syllabus learning outcomes to three recurring tasks: naming real modules and concepts correctly, defending the doctrinal consequence of a control or evidence decision, and producing a sealed evidence bundle that a moderator or sovereign auditor can read without reconstruction.

## 11. Reading List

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
11. GenesisPipeline handling standard
12. ValidatorKeyHierarchy handling standard
13. BFTQuorum handling standard
14. EpochRotation handling standard
15. SlashingLedger handling standard
16. DoubleSignGuard handling standard
17. SafetyLivenessPair handling standard
18. ValidatorDossier handling standard
19. AttestationGossip handling standard
20. ConsensusReplay handling standard
21. CheckpointManifest handling standard
22. BondSlashSchedule handling standard
23. FinalityCertificate handling standard
24. ValidatorUptimeSLO handling standard
25. EpochRetroAttestation handling standard

## 12. Closing Statement

The Validator Operations handbook exists to keep the credential anchored to live subsystem and governance reality. The candidate who masters it can explain what the named modules do, what the named concepts mean, and why sovereign review would accept or reject a given action or evidence pack.
