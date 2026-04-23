# Role Family - Governance Family - Orientation (KN-RF-GOV) - Student Handbook

## 1. Abstract

This handbook is the sovereign institutional textbook for the Role Family Governance Family Orientation credential. It is authored from the live curriculum registry and the Kore Nation's operating doctrine and is intended to teach candidates how the track's named modules, concepts, and regulatory anchors fit together as a governed system rather than as isolated terms.

The handbook follows the shared course-material contract used throughout the repository: abstract and pillars, historical and doctrinal context, a module deep-dive for every anchor module, cross-module flows, regulatory interpretation, a concept catalogue, worked exemplars, pitfalls, exam preparation mapping, and a reading list. It is designed to be used alongside the other five artefacts in the same unit.

## 2. Sovereign Pillars

1. Sovereign doctrine authoring and ratification.
2. Bond of Honour issuance, retention, and revocation.
3. Quorum maths for sovereign approvals.
4. Appeals and Bond Court procedure.
5. Treaty making with external sovereign partners.
6. Governance transparency and public ledger posture.
7. Role conduct remains attributable under Bond of Honour discipline.

## 3. Historical and Doctrinal Context

### 3.1 Why the Kore Nation authored this track

The Governance Family track exists because sovereign operations need a common doctrine for the modules KoreNation (governance fabric), KoreID (governance plane), Sentinel (enforcement lane). Without that doctrine, candidates can memorise tool names while still failing to preserve the evidence, timing, security, or governance posture that the Nation requires.

### 3.2 Sovereign posture

The sovereign posture of this track is defined by its doctrinal pillars: Sovereign doctrine authoring and ratification. Bond of Honour issuance, retention, and revocation. The Nation therefore treats every route, state, anchor, or role event in this track as part of a reviewable institutional system rather than a local convenience.

### 3.3 Failure modes guarded against

The track is designed to guard against stale evidence, unsigned action, governance drift, route ambiguity, timing ambiguity, uncontrolled recovery, and summary dashboards or summaries that claim more certainty than the underlying modules can justify.

### 4.1 KoreNation (governance fabric)

#### 4.1.1 Purpose and charter

`KoreNation (governance fabric)` is treated in this handbook as a sovereign control surface inside the Governance Family track. Its charter is to make `RoleClaim (GOV)` and related corridor evidence attributable, reviewable, and governable within the broader posture 'Sovereign doctrine authoring and ratification.'.

#### 4.1.2 Subsystems and named components

1. RoleClaim (GOV) service surface
2. DoctrineEnvelope service surface
3. SovereignQuorum service surface
4. BondOfHonour service surface
5. AppealDossier service surface
6. RatificationLedger service surface

#### 4.1.3 Data model with retention rules

| Field | Meaning | Retention |
|---|---|---|
| `korenation-governance-fabric_id` | Primary identifier | 7 years |
| `corridor_ref` | Corridor or routing reference | 7 years |
| `persona_ref` | Responsible persona or committee reference | 7 years |
| `state_code` | Canonical state or posture code | 7 years |
| `evidence_ref` | Pointer to signed artefact or witness record | 7 years |
| `recorded_at` | Timestamp of capture or state change | 7 years |

#### 4.1.4 Public interfaces

- `GET /v1/governance/korenation-governance-fabric/status`
- `GET /v1/governance/korenation-governance-fabric/evidence/{id}`
- `POST /v1/governance/korenation-governance-fabric/review`
- `POST /v1/governance/korenation-governance-fabric/attest`

#### 4.1.5 State machines

The module participates in the track workflow by exposing reviewable status transitions around `RoleClaim (GOV)` and `BondOfHonour`. Faculty treat these transitions as evidence-bearing states: an item is registered, validated, active, escalated, and then either closed or archived with countersignature. The exact control names vary by deployment surface, but the doctrinal requirement is constant: state change must be attributable, reversible only through authorised lanes, and reconstructable from logs or ledger material.

#### 4.1.6 Security posture

Security posture is interpreted through the track's regulatory anchors, especially OECD Principles of Corporate Governance. Threat modelling follows STRIDE: spoofed personas, tampered evidence, repudiated acts, leaked routing or custody context, degraded availability, and privilege misuse. The module is expected to emit sufficient evidence for later sovereign review.

#### 4.1.7 Operational posture

Operationally, `KoreNation (governance fabric)` is supervised through named runbooks, corridor dashboards, and moderation-ready evidence packs. Operators, architects, and auditors use the module to verify that `BondOfHonour` remains within the drift, timing, or governance boundaries declared by the track.
### 4.2 KoreID (governance plane)

#### 4.2.1 Purpose and charter

`KoreID (governance plane)` is treated in this handbook as a sovereign control surface inside the Governance Family track. Its charter is to make `DoctrineEnvelope` and related corridor evidence attributable, reviewable, and governable within the broader posture 'Bond of Honour issuance, retention, and revocation.'.

#### 4.2.2 Subsystems and named components

1. AppealDossier service surface
2. RatificationLedger service surface
3. TreatyInstrument service surface
4. GovernanceBallot service surface
5. RevocationDecree service surface
6. ConsentOfTheGoverned service surface

#### 4.2.3 Data model with retention rules

| Field | Meaning | Retention |
|---|---|---|
| `koreid-governance-plane_id` | Primary identifier | 7 years |
| `corridor_ref` | Corridor or routing reference | 7 years |
| `persona_ref` | Responsible persona or committee reference | 7 years |
| `state_code` | Canonical state or posture code | 7 years |
| `evidence_ref` | Pointer to signed artefact or witness record | 7 years |
| `recorded_at` | Timestamp of capture or state change | 7 years |

#### 4.2.4 Public interfaces

- `GET /v1/governance/koreid-governance-plane/status`
- `GET /v1/governance/koreid-governance-plane/evidence/{id}`
- `POST /v1/governance/koreid-governance-plane/review`
- `POST /v1/governance/koreid-governance-plane/attest`

#### 4.2.5 State machines

The module participates in the track workflow by exposing reviewable status transitions around `DoctrineEnvelope` and `AppealDossier`. Faculty treat these transitions as evidence-bearing states: an item is registered, validated, active, escalated, and then either closed or archived with countersignature. The exact control names vary by deployment surface, but the doctrinal requirement is constant: state change must be attributable, reversible only through authorised lanes, and reconstructable from logs or ledger material.

#### 4.2.6 Security posture

Security posture is interpreted through the track's regulatory anchors, especially Basel Committee — Corporate governance principles for banks. Threat modelling follows STRIDE: spoofed personas, tampered evidence, repudiated acts, leaked routing or custody context, degraded availability, and privilege misuse. The module is expected to emit sufficient evidence for later sovereign review.

#### 4.2.7 Operational posture

Operationally, `KoreID (governance plane)` is supervised through named runbooks, corridor dashboards, and moderation-ready evidence packs. Operators, architects, and auditors use the module to verify that `AppealDossier` remains within the drift, timing, or governance boundaries declared by the track.
### 4.3 Sentinel (enforcement lane)

#### 4.3.1 Purpose and charter

`Sentinel (enforcement lane)` is treated in this handbook as a sovereign control surface inside the Governance Family track. Its charter is to make `SovereignQuorum` and related corridor evidence attributable, reviewable, and governable within the broader posture 'Quorum maths for sovereign approvals.'.

#### 4.3.2 Subsystems and named components

1. RevocationDecree service surface
2. ConsentOfTheGoverned service surface
3. GovernanceTransparencyReport service surface
4. EthicsCommitteeManifest service surface
5. SanctionedActionsLedger service surface
6. PublicRecordBundle service surface

#### 4.3.3 Data model with retention rules

| Field | Meaning | Retention |
|---|---|---|
| `sentinel-enforcement-lane_id` | Primary identifier | 7 years |
| `corridor_ref` | Corridor or routing reference | 7 years |
| `persona_ref` | Responsible persona or committee reference | 7 years |
| `state_code` | Canonical state or posture code | 7 years |
| `evidence_ref` | Pointer to signed artefact or witness record | 7 years |
| `recorded_at` | Timestamp of capture or state change | 7 years |

#### 4.3.4 Public interfaces

- `GET /v1/governance/sentinel-enforcement-lane/status`
- `GET /v1/governance/sentinel-enforcement-lane/evidence/{id}`
- `POST /v1/governance/sentinel-enforcement-lane/review`
- `POST /v1/governance/sentinel-enforcement-lane/attest`

#### 4.3.5 State machines

The module participates in the track workflow by exposing reviewable status transitions around `SovereignQuorum` and `RatificationLedger`. Faculty treat these transitions as evidence-bearing states: an item is registered, validated, active, escalated, and then either closed or archived with countersignature. The exact control names vary by deployment surface, but the doctrinal requirement is constant: state change must be attributable, reversible only through authorised lanes, and reconstructable from logs or ledger material.

#### 4.3.6 Security posture

Security posture is interpreted through the track's regulatory anchors, especially ISO 37001 (Anti-bribery management). Threat modelling follows STRIDE: spoofed personas, tampered evidence, repudiated acts, leaked routing or custody context, degraded availability, and privilege misuse. The module is expected to emit sufficient evidence for later sovereign review.

#### 4.3.7 Operational posture

Operationally, `Sentinel (enforcement lane)` is supervised through named runbooks, corridor dashboards, and moderation-ready evidence packs. Operators, architects, and auditors use the module to verify that `RatificationLedger` remains within the drift, timing, or governance boundaries declared by the track.


## 5. Cross-Module Flows

### 5.1 Flow 1 - Intake to sealed evidence

| Step | Module | Action | Evidence |
|---|---|---|---|
| 1 | KoreNation (governance fabric) | Intake the governing event | signed request or identifier |
| 2 | KoreID (governance plane) | Validate policy and scope | countersigned review note |
| 3 | Sentinel (enforcement lane) | Seal or publish the reviewed result | durable evidence envelope |

### 5.2 Flow 2 - Drift, exception, or incident

| Step | Module | Action | Evidence |
|---|---|---|---|
| 1 | KoreNation (governance fabric) | Detect off-nominal posture | metric, identifier, or state code |
| 2 | Sentinel (enforcement lane) | Escalate through the doctrinal lane | escalation or incident note |
| 3 | Board or reviewer lane | Close with attributable decision | signed closing record |

### 5.3 Flow 3 - Audit and re-attestation

| Step | Module | Action | Evidence |
|---|---|---|---|
| 1 | Faculty / operator lane | Gather track evidence | runbook or case bundle |
| 2 | Review lane | Compare against pillar and regulation | moderation worksheet |
| 3 | Auditor or Board lane | Ratify, reject, or renew | signed attestation |

## 6. Regulatory and Standards Anchors

1. OECD Principles of Corporate Governance matters because the Kore Nation interprets it as a sovereign obligation on governance family evidence, control, and review quality.
2. Basel Committee — Corporate governance principles for banks matters because the track maps it to a specific evidence, control, or review obligation inside the named modules.
3. ISO 37001 (Anti-bribery management) matters because the track maps it to a specific evidence, control, or review obligation inside the named modules.
4. ISO 37301 (Compliance management) matters because the track maps it to a specific evidence, control, or review obligation inside the named modules.
5. UN Convention against Corruption matters because the track maps it to a specific evidence, control, or review obligation inside the named modules.

## 7. Concept Catalogue

### 7.1 `RoleClaim (GOV)`

KoreID JSON claim marking a principal as Governance family. In course doctrine, the concept is always read against the modules `KoreNation (governance fabric)` and the pillar 'Sovereign doctrine authoring and ratification.'.

### 7.2 `DoctrineEnvelope`

Signed doctrinal document ratified by the governing quorum. In course doctrine, the concept is always read against the modules `KoreID (governance plane)` and the pillar 'Bond of Honour issuance, retention, and revocation.'.

### 7.3 `SovereignQuorum`

Quorum definition per approval category. In course doctrine, the concept is always read against the modules `Sentinel (enforcement lane)` and the pillar 'Quorum maths for sovereign approvals.'.

### 7.4 `BondOfHonour`

Sovereign bond document signed by principals. In course doctrine, the concept is always read against the modules `KoreNation (governance fabric)` and the pillar 'Appeals and Bond Court procedure.'.

### 7.5 `AppealDossier`

Bond Court appeal dossier with full evidentiary chain. In course doctrine, the concept is always read against the modules `KoreID (governance plane)` and the pillar 'Treaty making with external sovereign partners.'.

### 7.6 `RatificationLedger`

Append-only ledger of doctrinal ratifications. In course doctrine, the concept is always read against the modules `Sentinel (enforcement lane)` and the pillar 'Governance transparency and public ledger posture.'.

### 7.7 `TreatyInstrument`

External treaty instrument with counterparty state. In course doctrine, the concept is always read against the modules `KoreNation (governance fabric)` and the pillar 'Sovereign doctrine authoring and ratification.'.

### 7.8 `GovernanceBallot`

Ballot record for sovereign votes. In course doctrine, the concept is always read against the modules `KoreID (governance plane)` and the pillar 'Bond of Honour issuance, retention, and revocation.'.

### 7.9 `RevocationDecree`

Sovereign revocation decree for a principal. In course doctrine, the concept is always read against the modules `Sentinel (enforcement lane)` and the pillar 'Quorum maths for sovereign approvals.'.

### 7.10 `ConsentOfTheGoverned`

Recorded consent of the wider sovereign membership. In course doctrine, the concept is always read against the modules `KoreNation (governance fabric)` and the pillar 'Appeals and Bond Court procedure.'.

### 7.11 `GovernanceTransparencyReport`

Quarterly transparency report pack. In course doctrine, the concept is always read against the modules `KoreID (governance plane)` and the pillar 'Treaty making with external sovereign partners.'.

### 7.12 `EthicsCommitteeManifest`

Signed manifest of ethics committee membership. In course doctrine, the concept is always read against the modules `Sentinel (enforcement lane)` and the pillar 'Governance transparency and public ledger posture.'.

### 7.13 `SanctionedActionsLedger`

Ledger of sanctioned actions the governance family takes. In course doctrine, the concept is always read against the modules `KoreNation (governance fabric)` and the pillar 'Sovereign doctrine authoring and ratification.'.

### 7.14 `PublicRecordBundle`

Public record bundle for citizen review. In course doctrine, the concept is always read against the modules `KoreID (governance plane)` and the pillar 'Bond of Honour issuance, retention, and revocation.'.

### 7.15 `SovereignJudgement`

Signed sovereign judgement from the Bond Court. In course doctrine, the concept is always read against the modules `Sentinel (enforcement lane)` and the pillar 'Quorum maths for sovereign approvals.'.

## 8. Worked Exemplars

### 8.1 Worked Exemplar 1

Scenario: the candidate is given a live-shaped governance family event involving `RoleClaim (GOV)` and a governance or control question tied to `DoctrineEnvelope`.

Actors: named operators, reviewers, and governance holders from `KoreNation (governance fabric)`.

Pre-conditions: corridor entitlement is valid, the relevant evidence bundle exists, and the event is still within the doctrinal time or drift boundary.

Narrative: the exemplar walks step by step through intake, verification, control decision, evidence sealing, and the final moderation or escalation outcome. Expected outputs include attributable state, audit-ready identifiers, and a clear record of who acted and why. Failure branches show what happens when evidence is stale, unsigned, or route-conflicted.

Evidentiary artefacts: signed extracts, countersigned notes, identifiers, and the final review envelope preserved for the Board of Examiners.

### 8.2 Worked Exemplar 2

Scenario: the candidate is given a live-shaped governance family event involving `DoctrineEnvelope` and a governance or control question tied to `SovereignQuorum`.

Actors: named operators, reviewers, and governance holders from `KoreID (governance plane)`.

Pre-conditions: corridor entitlement is valid, the relevant evidence bundle exists, and the event is still within the doctrinal time or drift boundary.

Narrative: the exemplar walks step by step through intake, verification, control decision, evidence sealing, and the final moderation or escalation outcome. Expected outputs include attributable state, audit-ready identifiers, and a clear record of who acted and why. Failure branches show what happens when evidence is stale, unsigned, or route-conflicted.

Evidentiary artefacts: signed extracts, countersigned notes, identifiers, and the final review envelope preserved for the Board of Examiners.

### 8.3 Worked Exemplar 3

Scenario: the candidate is given a live-shaped governance family event involving `SovereignQuorum` and a governance or control question tied to `BondOfHonour`.

Actors: named operators, reviewers, and governance holders from `Sentinel (enforcement lane)`.

Pre-conditions: corridor entitlement is valid, the relevant evidence bundle exists, and the event is still within the doctrinal time or drift boundary.

Narrative: the exemplar walks step by step through intake, verification, control decision, evidence sealing, and the final moderation or escalation outcome. Expected outputs include attributable state, audit-ready identifiers, and a clear record of who acted and why. Failure branches show what happens when evidence is stale, unsigned, or route-conflicted.

Evidentiary artefacts: signed extracts, countersigned notes, identifiers, and the final review envelope preserved for the Board of Examiners.

### 8.4 Worked Exemplar 4

Scenario: the candidate is given a live-shaped governance family event involving `BondOfHonour` and a governance or control question tied to `AppealDossier`.

Actors: named operators, reviewers, and governance holders from `KoreNation (governance fabric)`.

Pre-conditions: corridor entitlement is valid, the relevant evidence bundle exists, and the event is still within the doctrinal time or drift boundary.

Narrative: the exemplar walks step by step through intake, verification, control decision, evidence sealing, and the final moderation or escalation outcome. Expected outputs include attributable state, audit-ready identifiers, and a clear record of who acted and why. Failure branches show what happens when evidence is stale, unsigned, or route-conflicted.

Evidentiary artefacts: signed extracts, countersigned notes, identifiers, and the final review envelope preserved for the Board of Examiners.

### 8.5 Worked Exemplar 5

Scenario: the candidate is given a live-shaped governance family event involving `AppealDossier` and a governance or control question tied to `RatificationLedger`.

Actors: named operators, reviewers, and governance holders from `KoreID (governance plane)`.

Pre-conditions: corridor entitlement is valid, the relevant evidence bundle exists, and the event is still within the doctrinal time or drift boundary.

Narrative: the exemplar walks step by step through intake, verification, control decision, evidence sealing, and the final moderation or escalation outcome. Expected outputs include attributable state, audit-ready identifiers, and a clear record of who acted and why. Failure branches show what happens when evidence is stale, unsigned, or route-conflicted.

Evidentiary artefacts: signed extracts, countersigned notes, identifiers, and the final review envelope preserved for the Board of Examiners.

## 9. Common Pitfalls and Corrective Doctrine

1. Pitfall: treating `RoleClaim (GOV)` as self-explanatory. Sovereign cost: hidden ambiguity reaches production or moderation. Corrective doctrine: force the candidate to tie the concept back to a named module, actor, and evidence surface.
2. Pitfall: mishandling `DoctrineEnvelope`. Sovereign cost: governance, timing, or control drift. Corrective doctrine: return to the named module, doctrinal pillar, and signed evidence pack before acting.
3. Pitfall: mishandling `SovereignQuorum`. Sovereign cost: governance, timing, or control drift. Corrective doctrine: return to the named module, doctrinal pillar, and signed evidence pack before acting.
4. Pitfall: mishandling `BondOfHonour`. Sovereign cost: governance, timing, or control drift. Corrective doctrine: return to the named module, doctrinal pillar, and signed evidence pack before acting.
5. Pitfall: mishandling `AppealDossier`. Sovereign cost: governance, timing, or control drift. Corrective doctrine: return to the named module, doctrinal pillar, and signed evidence pack before acting.
6. Pitfall: mishandling `RatificationLedger`. Sovereign cost: governance, timing, or control drift. Corrective doctrine: return to the named module, doctrinal pillar, and signed evidence pack before acting.
7. Pitfall: mishandling `TreatyInstrument`. Sovereign cost: governance, timing, or control drift. Corrective doctrine: return to the named module, doctrinal pillar, and signed evidence pack before acting.
8. Pitfall: mishandling `GovernanceBallot`. Sovereign cost: governance, timing, or control drift. Corrective doctrine: return to the named module, doctrinal pillar, and signed evidence pack before acting.
9. Pitfall: mishandling `RevocationDecree`. Sovereign cost: governance, timing, or control drift. Corrective doctrine: return to the named module, doctrinal pillar, and signed evidence pack before acting.
10. Pitfall: mishandling `ConsentOfTheGoverned`. Sovereign cost: governance, timing, or control drift. Corrective doctrine: return to the named module, doctrinal pillar, and signed evidence pack before acting.

## 10. Exam Preparation Map

Candidates should map the syllabus learning outcomes to three recurring tasks: naming real modules and concepts correctly, defending the doctrinal consequence of a control or evidence decision, and producing a sealed evidence bundle that a moderator or sovereign auditor can read without reconstruction.

## 11. Reading List

1. docs/whitepapers/korenet-certification-roles.md
2. docs/whitepapers/build/courses/curriculum.py
3. OECD Principles of Corporate Governance
4. Basel Committee — Corporate governance principles for banks
5. ISO 37001 (Anti-bribery management)
6. ISO 37301 (Compliance management)
7. UN Convention against Corruption
8. KoreNation (governance fabric) doctrine and production operating notes
9. KoreID (governance plane) doctrine and production operating notes
10. Sentinel (enforcement lane) doctrine and production operating notes
11. RoleClaim (GOV) handling standard
12. DoctrineEnvelope handling standard
13. SovereignQuorum handling standard
14. BondOfHonour handling standard
15. AppealDossier handling standard
16. RatificationLedger handling standard
17. TreatyInstrument handling standard
18. GovernanceBallot handling standard
19. RevocationDecree handling standard
20. ConsentOfTheGoverned handling standard
21. GovernanceTransparencyReport handling standard
22. EthicsCommitteeManifest handling standard
23. SanctionedActionsLedger handling standard
24. PublicRecordBundle handling standard
25. SovereignJudgement handling standard

## 12. Closing Statement

The Governance Family handbook exists to keep the credential anchored to live subsystem and governance reality. The candidate who masters it can explain what the named modules do, what the named concepts mean, and why sovereign review would accept or reject a given action or evidence pack.
