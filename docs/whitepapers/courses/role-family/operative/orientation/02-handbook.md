# Role Family - Operative Family - Orientation (KN-RF-OPS) - Student Handbook

## 1. Abstract

This handbook is the sovereign institutional textbook for the Role Family Operative Family Orientation credential. It is authored from the live curriculum registry and the Kore Nation's operating doctrine and is intended to teach candidates how the track's named modules, concepts, and regulatory anchors fit together as a governed system rather than as isolated terms.

The handbook follows the shared course-material contract used throughout the repository: abstract and pillars, historical and doctrinal context, a module deep-dive for every anchor module, cross-module flows, regulatory interpretation, a concept catalogue, worked exemplars, pitfalls, exam preparation mapping, and a reading list. It is designed to be used alongside the other five artefacts in the same unit.

## 2. Sovereign Pillars

1. Line-operator entitlement and scope.
2. Shift handover with sovereign witness.
3. Runbook execution under LICK-signed persona.
4. Incident first-responder duties.
5. Teller operations and client-facing conduct.
6. Watch rotation and fatigue management.
7. Role conduct remains attributable under Bond of Honour discipline.

## 3. Historical and Doctrinal Context

### 3.1 Why the Kore Nation authored this track

The Operative Family track exists because sovereign operations need a common doctrine for the modules KoreNet.API (operations plane), OmniView, KorePulse, KoreCard (teller operations). Without that doctrine, candidates can memorise tool names while still failing to preserve the evidence, timing, security, or governance posture that the Nation requires.

### 3.2 Sovereign posture

The sovereign posture of this track is defined by its doctrinal pillars: Line-operator entitlement and scope. Shift handover with sovereign witness. The Nation therefore treats every route, state, anchor, or role event in this track as part of a reviewable institutional system rather than a local convenience.

### 3.3 Failure modes guarded against

The track is designed to guard against stale evidence, unsigned action, governance drift, route ambiguity, timing ambiguity, uncontrolled recovery, and summary dashboards or summaries that claim more certainty than the underlying modules can justify.

### 4.1 KoreNet.API (operations plane)

#### 4.1.1 Purpose and charter

`KoreNet.API (operations plane)` is treated in this handbook as a sovereign control surface inside the Operative Family track. Its charter is to make `RoleClaim (OPS)` and related corridor evidence attributable, reviewable, and governable within the broader posture 'Line-operator entitlement and scope.'.

#### 4.1.2 Subsystems and named components

1. RoleClaim (OPS) service surface
2. ShiftHandoverEnvelope service surface
3. LineRunbookEnvelope service surface
4. FirstResponderDossier service surface
5. TellerSession service surface
6. WatchRotation service surface

#### 4.1.3 Data model with retention rules

| Field | Meaning | Retention |
|---|---|---|
| `korenet-api-operations-plane_id` | Primary identifier | 7 years |
| `corridor_ref` | Corridor or routing reference | 7 years |
| `persona_ref` | Responsible persona or committee reference | 7 years |
| `state_code` | Canonical state or posture code | 7 years |
| `evidence_ref` | Pointer to signed artefact or witness record | 7 years |
| `recorded_at` | Timestamp of capture or state change | 7 years |

#### 4.1.4 Public interfaces

- `GET /v1/operative/korenet-api-operations-plane/status`
- `GET /v1/operative/korenet-api-operations-plane/evidence/{id}`
- `POST /v1/operative/korenet-api-operations-plane/review`
- `POST /v1/operative/korenet-api-operations-plane/attest`

#### 4.1.5 State machines

The module participates in the track workflow by exposing reviewable status transitions around `RoleClaim (OPS)` and `FirstResponderDossier`. Faculty treat these transitions as evidence-bearing states: an item is registered, validated, active, escalated, and then either closed or archived with countersignature. The exact control names vary by deployment surface, but the doctrinal requirement is constant: state change must be attributable, reversible only through authorised lanes, and reconstructable from logs or ledger material.

#### 4.1.6 Security posture

Security posture is interpreted through the track's regulatory anchors, especially ISO/IEC 27035 (Incident management). Threat modelling follows STRIDE: spoofed personas, tampered evidence, repudiated acts, leaked routing or custody context, degraded availability, and privilege misuse. The module is expected to emit sufficient evidence for later sovereign review.

#### 4.1.7 Operational posture

Operationally, `KoreNet.API (operations plane)` is supervised through named runbooks, corridor dashboards, and moderation-ready evidence packs. Operators, architects, and auditors use the module to verify that `FirstResponderDossier` remains within the drift, timing, or governance boundaries declared by the track.
### 4.2 OmniView

#### 4.2.1 Purpose and charter

`OmniView` is treated in this handbook as a sovereign control surface inside the Operative Family track. Its charter is to make `ShiftHandoverEnvelope` and related corridor evidence attributable, reviewable, and governable within the broader posture 'Shift handover with sovereign witness.'.

#### 4.2.2 Subsystems and named components

1. TellerSession service surface
2. WatchRotation service surface
3. EscalationLadder service surface
4. OperativeAttestation service surface
5. BranchLedger service surface
6. CustomerContactLog service surface

#### 4.2.3 Data model with retention rules

| Field | Meaning | Retention |
|---|---|---|
| `omniview_id` | Primary identifier | 7 years |
| `corridor_ref` | Corridor or routing reference | 7 years |
| `persona_ref` | Responsible persona or committee reference | 7 years |
| `state_code` | Canonical state or posture code | 7 years |
| `evidence_ref` | Pointer to signed artefact or witness record | 7 years |
| `recorded_at` | Timestamp of capture or state change | 7 years |

#### 4.2.4 Public interfaces

- `GET /v1/operative/omniview/status`
- `GET /v1/operative/omniview/evidence/{id}`
- `POST /v1/operative/omniview/review`
- `POST /v1/operative/omniview/attest`

#### 4.2.5 State machines

The module participates in the track workflow by exposing reviewable status transitions around `ShiftHandoverEnvelope` and `TellerSession`. Faculty treat these transitions as evidence-bearing states: an item is registered, validated, active, escalated, and then either closed or archived with countersignature. The exact control names vary by deployment surface, but the doctrinal requirement is constant: state change must be attributable, reversible only through authorised lanes, and reconstructable from logs or ledger material.

#### 4.2.6 Security posture

Security posture is interpreted through the track's regulatory anchors, especially ISO 22301 (Business continuity management). Threat modelling follows STRIDE: spoofed personas, tampered evidence, repudiated acts, leaked routing or custody context, degraded availability, and privilege misuse. The module is expected to emit sufficient evidence for later sovereign review.

#### 4.2.7 Operational posture

Operationally, `OmniView` is supervised through named runbooks, corridor dashboards, and moderation-ready evidence packs. Operators, architects, and auditors use the module to verify that `TellerSession` remains within the drift, timing, or governance boundaries declared by the track.
### 4.3 KorePulse

#### 4.3.1 Purpose and charter

`KorePulse` is treated in this handbook as a sovereign control surface inside the Operative Family track. Its charter is to make `LineRunbookEnvelope` and related corridor evidence attributable, reviewable, and governable within the broader posture 'Runbook execution under LICK-signed persona.'.

#### 4.3.2 Subsystems and named components

1. BranchLedger service surface
2. CustomerContactLog service surface
3. FloorManagerManifest service surface
4. OpsBreakGlass service surface
5. OpsReattestation service surface
6. OperationalCapacityBudget service surface

#### 4.3.3 Data model with retention rules

| Field | Meaning | Retention |
|---|---|---|
| `korepulse_id` | Primary identifier | 7 years |
| `corridor_ref` | Corridor or routing reference | 7 years |
| `persona_ref` | Responsible persona or committee reference | 7 years |
| `state_code` | Canonical state or posture code | 7 years |
| `evidence_ref` | Pointer to signed artefact or witness record | 7 years |
| `recorded_at` | Timestamp of capture or state change | 7 years |

#### 4.3.4 Public interfaces

- `GET /v1/operative/korepulse/status`
- `GET /v1/operative/korepulse/evidence/{id}`
- `POST /v1/operative/korepulse/review`
- `POST /v1/operative/korepulse/attest`

#### 4.3.5 State machines

The module participates in the track workflow by exposing reviewable status transitions around `LineRunbookEnvelope` and `WatchRotation`. Faculty treat these transitions as evidence-bearing states: an item is registered, validated, active, escalated, and then either closed or archived with countersignature. The exact control names vary by deployment surface, but the doctrinal requirement is constant: state change must be attributable, reversible only through authorised lanes, and reconstructable from logs or ledger material.

#### 4.3.6 Security posture

Security posture is interpreted through the track's regulatory anchors, especially ISO 10002 (Customer complaint handling). Threat modelling follows STRIDE: spoofed personas, tampered evidence, repudiated acts, leaked routing or custody context, degraded availability, and privilege misuse. The module is expected to emit sufficient evidence for later sovereign review.

#### 4.3.7 Operational posture

Operationally, `KorePulse` is supervised through named runbooks, corridor dashboards, and moderation-ready evidence packs. Operators, architects, and auditors use the module to verify that `WatchRotation` remains within the drift, timing, or governance boundaries declared by the track.
### 4.4 KoreCard (teller operations)

#### 4.4.1 Purpose and charter

`KoreCard (teller operations)` is treated in this handbook as a sovereign control surface inside the Operative Family track. Its charter is to make `FirstResponderDossier` and related corridor evidence attributable, reviewable, and governable within the broader posture 'Incident first-responder duties.'.

#### 4.4.2 Subsystems and named components

1. OpsReattestation service surface
2. OperationalCapacityBudget service surface
3. WatchIncidentRegister service surface
4. RoleClaim (OPS) service surface
5. ShiftHandoverEnvelope service surface
6. LineRunbookEnvelope service surface

#### 4.4.3 Data model with retention rules

| Field | Meaning | Retention |
|---|---|---|
| `korecard-teller-operations_id` | Primary identifier | 7 years |
| `corridor_ref` | Corridor or routing reference | 7 years |
| `persona_ref` | Responsible persona or committee reference | 7 years |
| `state_code` | Canonical state or posture code | 7 years |
| `evidence_ref` | Pointer to signed artefact or witness record | 7 years |
| `recorded_at` | Timestamp of capture or state change | 7 years |

#### 4.4.4 Public interfaces

- `GET /v1/operative/korecard-teller-operations/status`
- `GET /v1/operative/korecard-teller-operations/evidence/{id}`
- `POST /v1/operative/korecard-teller-operations/review`
- `POST /v1/operative/korecard-teller-operations/attest`

#### 4.4.5 State machines

The module participates in the track workflow by exposing reviewable status transitions around `FirstResponderDossier` and `EscalationLadder`. Faculty treat these transitions as evidence-bearing states: an item is registered, validated, active, escalated, and then either closed or archived with countersignature. The exact control names vary by deployment surface, but the doctrinal requirement is constant: state change must be attributable, reversible only through authorised lanes, and reconstructable from logs or ledger material.

#### 4.4.6 Security posture

Security posture is interpreted through the track's regulatory anchors, especially FCA / FINRA conduct of business rules. Threat modelling follows STRIDE: spoofed personas, tampered evidence, repudiated acts, leaked routing or custody context, degraded availability, and privilege misuse. The module is expected to emit sufficient evidence for later sovereign review.

#### 4.4.7 Operational posture

Operationally, `KoreCard (teller operations)` is supervised through named runbooks, corridor dashboards, and moderation-ready evidence packs. Operators, architects, and auditors use the module to verify that `EscalationLadder` remains within the drift, timing, or governance boundaries declared by the track.


## 5. Cross-Module Flows

### 5.1 Flow 1 - Intake to sealed evidence

| Step | Module | Action | Evidence |
|---|---|---|---|
| 1 | KoreNet.API (operations plane) | Intake the governing event | signed request or identifier |
| 2 | OmniView | Validate policy and scope | countersigned review note |
| 3 | KoreCard (teller operations) | Seal or publish the reviewed result | durable evidence envelope |

### 5.2 Flow 2 - Drift, exception, or incident

| Step | Module | Action | Evidence |
|---|---|---|---|
| 1 | KoreNet.API (operations plane) | Detect off-nominal posture | metric, identifier, or state code |
| 2 | KoreCard (teller operations) | Escalate through the doctrinal lane | escalation or incident note |
| 3 | Board or reviewer lane | Close with attributable decision | signed closing record |

### 5.3 Flow 3 - Audit and re-attestation

| Step | Module | Action | Evidence |
|---|---|---|---|
| 1 | Faculty / operator lane | Gather track evidence | runbook or case bundle |
| 2 | Review lane | Compare against pillar and regulation | moderation worksheet |
| 3 | Auditor or Board lane | Ratify, reject, or renew | signed attestation |

## 6. Regulatory and Standards Anchors

1. ISO/IEC 27035 (Incident management) matters because the Kore Nation interprets it as a sovereign obligation on operative family evidence, control, and review quality.
2. ISO 22301 (Business continuity management) matters because the track maps it to a specific evidence, control, or review obligation inside the named modules.
3. ISO 10002 (Customer complaint handling) matters because the track maps it to a specific evidence, control, or review obligation inside the named modules.
4. FCA / FINRA conduct of business rules matters because the track maps it to a specific evidence, control, or review obligation inside the named modules.
5. OSH / ILO guidelines on shift work matters because the track maps it to a specific evidence, control, or review obligation inside the named modules.

## 7. Concept Catalogue

### 7.1 `RoleClaim (OPS)`

KoreID JSON claim marking a principal as Operative family. In course doctrine, the concept is always read against the modules `KoreNet.API (operations plane)` and the pillar 'Line-operator entitlement and scope.'.

### 7.2 `ShiftHandoverEnvelope`

Signed handover record with witness persona. In course doctrine, the concept is always read against the modules `OmniView` and the pillar 'Shift handover with sovereign witness.'.

### 7.3 `LineRunbookEnvelope`

Signed runbook envelope tied to a specific operation. In course doctrine, the concept is always read against the modules `KorePulse` and the pillar 'Runbook execution under LICK-signed persona.'.

### 7.4 `FirstResponderDossier`

Dossier produced by the first responder to an incident. In course doctrine, the concept is always read against the modules `KoreCard (teller operations)` and the pillar 'Incident first-responder duties.'.

### 7.5 `TellerSession`

Authorised teller session with customer-facing entitlement. In course doctrine, the concept is always read against the modules `KoreNet.API (operations plane)` and the pillar 'Teller operations and client-facing conduct.'.

### 7.6 `WatchRotation`

Rotation schedule with fatigue and on-call constraints. In course doctrine, the concept is always read against the modules `OmniView` and the pillar 'Watch rotation and fatigue management.'.

### 7.7 `EscalationLadder`

Defined ladder — operator → architect → auditor. In course doctrine, the concept is always read against the modules `KorePulse` and the pillar 'Line-operator entitlement and scope.'.

### 7.8 `OperativeAttestation`

Weekly attestation of operative scope and training. In course doctrine, the concept is always read against the modules `KoreCard (teller operations)` and the pillar 'Shift handover with sovereign witness.'.

### 7.9 `BranchLedger`

Ledger of branch-level operative events. In course doctrine, the concept is always read against the modules `KoreNet.API (operations plane)` and the pillar 'Runbook execution under LICK-signed persona.'.

### 7.10 `CustomerContactLog`

Signed contact log for every customer interaction. In course doctrine, the concept is always read against the modules `OmniView` and the pillar 'Incident first-responder duties.'.

### 7.11 `FloorManagerManifest`

Manifest of active floor managers on duty. In course doctrine, the concept is always read against the modules `KorePulse` and the pillar 'Teller operations and client-facing conduct.'.

### 7.12 `OpsBreakGlass`

Break-glass procedure scoped to operational crises. In course doctrine, the concept is always read against the modules `KoreCard (teller operations)` and the pillar 'Watch rotation and fatigue management.'.

### 7.13 `OpsReattestation`

Bi-weekly re-attestation cycle for operatives. In course doctrine, the concept is always read against the modules `KoreNet.API (operations plane)` and the pillar 'Line-operator entitlement and scope.'.

### 7.14 `OperationalCapacityBudget`

Per-team operational capacity budget. In course doctrine, the concept is always read against the modules `OmniView` and the pillar 'Shift handover with sovereign witness.'.

### 7.15 `WatchIncidentRegister`

Register of incidents during a watch rotation. In course doctrine, the concept is always read against the modules `KorePulse` and the pillar 'Runbook execution under LICK-signed persona.'.

## 8. Worked Exemplars

### 8.1 Worked Exemplar 1

Scenario: the candidate is given a live-shaped operative family event involving `RoleClaim (OPS)` and a governance or control question tied to `ShiftHandoverEnvelope`.

Actors: named operators, reviewers, and governance holders from `KoreNet.API (operations plane)`.

Pre-conditions: corridor entitlement is valid, the relevant evidence bundle exists, and the event is still within the doctrinal time or drift boundary.

Narrative: the exemplar walks step by step through intake, verification, control decision, evidence sealing, and the final moderation or escalation outcome. Expected outputs include attributable state, audit-ready identifiers, and a clear record of who acted and why. Failure branches show what happens when evidence is stale, unsigned, or route-conflicted.

Evidentiary artefacts: signed extracts, countersigned notes, identifiers, and the final review envelope preserved for the Board of Examiners.

### 8.2 Worked Exemplar 2

Scenario: the candidate is given a live-shaped operative family event involving `ShiftHandoverEnvelope` and a governance or control question tied to `LineRunbookEnvelope`.

Actors: named operators, reviewers, and governance holders from `OmniView`.

Pre-conditions: corridor entitlement is valid, the relevant evidence bundle exists, and the event is still within the doctrinal time or drift boundary.

Narrative: the exemplar walks step by step through intake, verification, control decision, evidence sealing, and the final moderation or escalation outcome. Expected outputs include attributable state, audit-ready identifiers, and a clear record of who acted and why. Failure branches show what happens when evidence is stale, unsigned, or route-conflicted.

Evidentiary artefacts: signed extracts, countersigned notes, identifiers, and the final review envelope preserved for the Board of Examiners.

### 8.3 Worked Exemplar 3

Scenario: the candidate is given a live-shaped operative family event involving `LineRunbookEnvelope` and a governance or control question tied to `FirstResponderDossier`.

Actors: named operators, reviewers, and governance holders from `KorePulse`.

Pre-conditions: corridor entitlement is valid, the relevant evidence bundle exists, and the event is still within the doctrinal time or drift boundary.

Narrative: the exemplar walks step by step through intake, verification, control decision, evidence sealing, and the final moderation or escalation outcome. Expected outputs include attributable state, audit-ready identifiers, and a clear record of who acted and why. Failure branches show what happens when evidence is stale, unsigned, or route-conflicted.

Evidentiary artefacts: signed extracts, countersigned notes, identifiers, and the final review envelope preserved for the Board of Examiners.

### 8.4 Worked Exemplar 4

Scenario: the candidate is given a live-shaped operative family event involving `FirstResponderDossier` and a governance or control question tied to `TellerSession`.

Actors: named operators, reviewers, and governance holders from `KoreCard (teller operations)`.

Pre-conditions: corridor entitlement is valid, the relevant evidence bundle exists, and the event is still within the doctrinal time or drift boundary.

Narrative: the exemplar walks step by step through intake, verification, control decision, evidence sealing, and the final moderation or escalation outcome. Expected outputs include attributable state, audit-ready identifiers, and a clear record of who acted and why. Failure branches show what happens when evidence is stale, unsigned, or route-conflicted.

Evidentiary artefacts: signed extracts, countersigned notes, identifiers, and the final review envelope preserved for the Board of Examiners.

### 8.5 Worked Exemplar 5

Scenario: the candidate is given a live-shaped operative family event involving `TellerSession` and a governance or control question tied to `WatchRotation`.

Actors: named operators, reviewers, and governance holders from `KoreNet.API (operations plane)`.

Pre-conditions: corridor entitlement is valid, the relevant evidence bundle exists, and the event is still within the doctrinal time or drift boundary.

Narrative: the exemplar walks step by step through intake, verification, control decision, evidence sealing, and the final moderation or escalation outcome. Expected outputs include attributable state, audit-ready identifiers, and a clear record of who acted and why. Failure branches show what happens when evidence is stale, unsigned, or route-conflicted.

Evidentiary artefacts: signed extracts, countersigned notes, identifiers, and the final review envelope preserved for the Board of Examiners.

## 9. Common Pitfalls and Corrective Doctrine

1. Pitfall: treating `RoleClaim (OPS)` as self-explanatory. Sovereign cost: hidden ambiguity reaches production or moderation. Corrective doctrine: force the candidate to tie the concept back to a named module, actor, and evidence surface.
2. Pitfall: mishandling `ShiftHandoverEnvelope`. Sovereign cost: governance, timing, or control drift. Corrective doctrine: return to the named module, doctrinal pillar, and signed evidence pack before acting.
3. Pitfall: mishandling `LineRunbookEnvelope`. Sovereign cost: governance, timing, or control drift. Corrective doctrine: return to the named module, doctrinal pillar, and signed evidence pack before acting.
4. Pitfall: mishandling `FirstResponderDossier`. Sovereign cost: governance, timing, or control drift. Corrective doctrine: return to the named module, doctrinal pillar, and signed evidence pack before acting.
5. Pitfall: mishandling `TellerSession`. Sovereign cost: governance, timing, or control drift. Corrective doctrine: return to the named module, doctrinal pillar, and signed evidence pack before acting.
6. Pitfall: mishandling `WatchRotation`. Sovereign cost: governance, timing, or control drift. Corrective doctrine: return to the named module, doctrinal pillar, and signed evidence pack before acting.
7. Pitfall: mishandling `EscalationLadder`. Sovereign cost: governance, timing, or control drift. Corrective doctrine: return to the named module, doctrinal pillar, and signed evidence pack before acting.
8. Pitfall: mishandling `OperativeAttestation`. Sovereign cost: governance, timing, or control drift. Corrective doctrine: return to the named module, doctrinal pillar, and signed evidence pack before acting.
9. Pitfall: mishandling `BranchLedger`. Sovereign cost: governance, timing, or control drift. Corrective doctrine: return to the named module, doctrinal pillar, and signed evidence pack before acting.
10. Pitfall: mishandling `CustomerContactLog`. Sovereign cost: governance, timing, or control drift. Corrective doctrine: return to the named module, doctrinal pillar, and signed evidence pack before acting.

## 10. Exam Preparation Map

Candidates should map the syllabus learning outcomes to three recurring tasks: naming real modules and concepts correctly, defending the doctrinal consequence of a control or evidence decision, and producing a sealed evidence bundle that a moderator or sovereign auditor can read without reconstruction.

## 11. Reading List

1. docs/whitepapers/korenet-certification-roles.md
2. docs/whitepapers/build/courses/curriculum.py
3. ISO/IEC 27035 (Incident management)
4. ISO 22301 (Business continuity management)
5. ISO 10002 (Customer complaint handling)
6. FCA / FINRA conduct of business rules
7. OSH / ILO guidelines on shift work
8. KoreNet.API (operations plane) doctrine and production operating notes
9. OmniView doctrine and production operating notes
10. KorePulse doctrine and production operating notes
11. KoreCard (teller operations) doctrine and production operating notes
12. RoleClaim (OPS) handling standard
13. ShiftHandoverEnvelope handling standard
14. LineRunbookEnvelope handling standard
15. FirstResponderDossier handling standard
16. TellerSession handling standard
17. WatchRotation handling standard
18. EscalationLadder handling standard
19. OperativeAttestation handling standard
20. BranchLedger handling standard
21. CustomerContactLog handling standard
22. FloorManagerManifest handling standard
23. OpsBreakGlass handling standard
24. OpsReattestation handling standard
25. OperationalCapacityBudget handling standard

## 12. Closing Statement

The Operative Family handbook exists to keep the credential anchored to live subsystem and governance reality. The candidate who masters it can explain what the named modules do, what the named concepts mean, and why sovereign review would accept or reject a given action or evidence pack.
