# Role Family - Technical Family - Orientation (KN-RF-TEC) - Student Handbook

## 1. Abstract

This handbook is the sovereign institutional textbook for the Role Family Technical Family Orientation credential. It is authored from the live curriculum registry and the Kore Nation's operating doctrine and is intended to teach candidates how the track's named modules, concepts, and regulatory anchors fit together as a governed system rather than as isolated terms.

The handbook follows the shared course-material contract used throughout the repository: abstract and pillars, historical and doctrinal context, a module deep-dive for every anchor module, cross-module flows, regulatory interpretation, a concept catalogue, worked exemplars, pitfalls, exam preparation mapping, and a reading list. It is designed to be used alongside the other five artefacts in the same unit.

## 2. Sovereign Pillars

1. Engineering boundaries — what TEC may author vs. what requires GOV consent.
2. Deployment entitlements and separation from production approvals.
3. Incident authoring and evidence discipline.
4. Sovereign code-review and sign-off cadence.
5. Postmortem ownership and corrective action doctrine.
6. Continuous re-attestation with manager + sovereign auditor.
7. Role conduct remains attributable under Bond of Honour discipline.

## 3. Historical and Doctrinal Context

### 3.1 Why the Kore Nation authored this track

The Technical Family track exists because sovereign operations need a common doctrine for the modules All core platform, DLT, and observability modules. Without that doctrine, candidates can memorise tool names while still failing to preserve the evidence, timing, security, or governance posture that the Nation requires.

### 3.2 Sovereign posture

The sovereign posture of this track is defined by its doctrinal pillars: Engineering boundaries — what TEC may author vs. what requires GOV consent. Deployment entitlements and separation from production approvals. The Nation therefore treats every route, state, anchor, or role event in this track as part of a reviewable institutional system rather than a local convenience.

### 3.3 Failure modes guarded against

The track is designed to guard against stale evidence, unsigned action, governance drift, route ambiguity, timing ambiguity, uncontrolled recovery, and summary dashboards or summaries that claim more certainty than the underlying modules can justify.

### 4.1 All core platform, DLT, and observability modules

#### 4.1.1 Purpose and charter

`All core platform, DLT, and observability modules` is treated in this handbook as a sovereign control surface inside the Technical Family track. Its charter is to make `RoleClaim (TEC)` and related corridor evidence attributable, reviewable, and governable within the broader posture 'Engineering boundaries — what TEC may author vs. what requires GOV consent.'.

#### 4.1.2 Subsystems and named components

1. RoleClaim (TEC) service surface
2. ChangeEnvelope service surface
3. ReviewQuorum service surface
4. DeployEntitlement service surface
5. IncidentScribe service surface
6. OnCallManifest service surface

#### 4.1.3 Data model with retention rules

| Field | Meaning | Retention |
|---|---|---|
| `all-core-platform,-dlt,-and-observability-modules_id` | Primary identifier | 7 years |
| `corridor_ref` | Corridor or routing reference | 7 years |
| `persona_ref` | Responsible persona or committee reference | 7 years |
| `state_code` | Canonical state or posture code | 7 years |
| `evidence_ref` | Pointer to signed artefact or witness record | 7 years |
| `recorded_at` | Timestamp of capture or state change | 7 years |

#### 4.1.4 Public interfaces

- `GET /v1/technical/all-core-platform,-dlt,-and-observability-modules/status`
- `GET /v1/technical/all-core-platform,-dlt,-and-observability-modules/evidence/{id}`
- `POST /v1/technical/all-core-platform,-dlt,-and-observability-modules/review`
- `POST /v1/technical/all-core-platform,-dlt,-and-observability-modules/attest`

#### 4.1.5 State machines

The module participates in the track workflow by exposing reviewable status transitions around `RoleClaim (TEC)` and `DeployEntitlement`. Faculty treat these transitions as evidence-bearing states: an item is registered, validated, active, escalated, and then either closed or archived with countersignature. The exact control names vary by deployment surface, but the doctrinal requirement is constant: state change must be attributable, reversible only through authorised lanes, and reconstructable from logs or ledger material.

#### 4.1.6 Security posture

Security posture is interpreted through the track's regulatory anchors, especially ISO/IEC 27001 (Information security management). Threat modelling follows STRIDE: spoofed personas, tampered evidence, repudiated acts, leaked routing or custody context, degraded availability, and privilege misuse. The module is expected to emit sufficient evidence for later sovereign review.

#### 4.1.7 Operational posture

Operationally, `All core platform, DLT, and observability modules` is supervised through named runbooks, corridor dashboards, and moderation-ready evidence packs. Operators, architects, and auditors use the module to verify that `DeployEntitlement` remains within the drift, timing, or governance boundaries declared by the track.


## 5. Cross-Module Flows

### 5.1 Flow 1 - Intake to sealed evidence

| Step | Module | Action | Evidence |
|---|---|---|---|
| 1 | All core platform, DLT, and observability modules | Intake the governing event | signed request or identifier |
| 2 | All core platform, DLT, and observability modules | Validate policy and scope | countersigned review note |
| 3 | All core platform, DLT, and observability modules | Seal or publish the reviewed result | durable evidence envelope |

### 5.2 Flow 2 - Drift, exception, or incident

| Step | Module | Action | Evidence |
|---|---|---|---|
| 1 | All core platform, DLT, and observability modules | Detect off-nominal posture | metric, identifier, or state code |
| 2 | All core platform, DLT, and observability modules | Escalate through the doctrinal lane | escalation or incident note |
| 3 | Board or reviewer lane | Close with attributable decision | signed closing record |

### 5.3 Flow 3 - Audit and re-attestation

| Step | Module | Action | Evidence |
|---|---|---|---|
| 1 | Faculty / operator lane | Gather track evidence | runbook or case bundle |
| 2 | Review lane | Compare against pillar and regulation | moderation worksheet |
| 3 | Auditor or Board lane | Ratify, reject, or renew | signed attestation |

## 6. Regulatory and Standards Anchors

1. ISO/IEC 27001 (Information security management) matters because the Kore Nation interprets it as a sovereign obligation on technical family evidence, control, and review quality.
2. ISO/IEC 20000-1 (Service management) matters because the track maps it to a specific evidence, control, or review obligation inside the named modules.
3. NIST SP 800-53 (Security and Privacy Controls) matters because the track maps it to a specific evidence, control, or review obligation inside the named modules.
4. SOC 2 Type II — Security, Availability, Processing Integrity matters because the track maps it to a specific evidence, control, or review obligation inside the named modules.
5. BCBS 239 (Risk data aggregation) matters because the track maps it to a specific evidence, control, or review obligation inside the named modules.

## 7. Concept Catalogue

### 7.1 `RoleClaim (TEC)`

KoreID JSON claim marking a principal as Technical family. In course doctrine, the concept is always read against the modules `All core platform, DLT, and observability modules` and the pillar 'Engineering boundaries — what TEC may author vs. what requires GOV consent.'.

### 7.2 `ChangeEnvelope`

Signed change record covering a code or config change. In course doctrine, the concept is always read against the modules `All core platform, DLT, and observability modules` and the pillar 'Deployment entitlements and separation from production approvals.'.

### 7.3 `ReviewQuorum`

Two-reviewer minimum quorum with sovereign signoff trail. In course doctrine, the concept is always read against the modules `All core platform, DLT, and observability modules` and the pillar 'Incident authoring and evidence discipline.'.

### 7.4 `DeployEntitlement`

Entitlement permitting deploy to a specific sovereign corridor. In course doctrine, the concept is always read against the modules `All core platform, DLT, and observability modules` and the pillar 'Sovereign code-review and sign-off cadence.'.

### 7.5 `IncidentScribe`

Role authoring incident dossiers for a fail-closed halt. In course doctrine, the concept is always read against the modules `All core platform, DLT, and observability modules` and the pillar 'Postmortem ownership and corrective action doctrine.'.

### 7.6 `OnCallManifest`

Signed manifest enumerating active on-call personas. In course doctrine, the concept is always read against the modules `All core platform, DLT, and observability modules` and the pillar 'Continuous re-attestation with manager + sovereign auditor.'.

### 7.7 `SandboxEnvelope`

Signed sandbox entitlement with scope and expiry. In course doctrine, the concept is always read against the modules `All core platform, DLT, and observability modules` and the pillar 'Engineering boundaries — what TEC may author vs. what requires GOV consent.'.

### 7.8 `BuildProvenance`

Attested build provenance including SBOM and signer. In course doctrine, the concept is always read against the modules `All core platform, DLT, and observability modules` and the pillar 'Deployment entitlements and separation from production approvals.'.

### 7.9 `ReattestationWindow`

Monthly re-attestation window for TEC principals. In course doctrine, the concept is always read against the modules `All core platform, DLT, and observability modules` and the pillar 'Incident authoring and evidence discipline.'.

### 7.10 `CodeCustodyKey`

Signing key ceremony bound to TEC family members. In course doctrine, the concept is always read against the modules `All core platform, DLT, and observability modules` and the pillar 'Sovereign code-review and sign-off cadence.'.

### 7.11 `ChaosDrillLog`

Ledger of chaos drills each TEC engineer has participated in. In course doctrine, the concept is always read against the modules `All core platform, DLT, and observability modules` and the pillar 'Postmortem ownership and corrective action doctrine.'.

### 7.12 `KnownDependencyRegistry`

Registry of third-party dependencies and their review status. In course doctrine, the concept is always read against the modules `All core platform, DLT, and observability modules` and the pillar 'Continuous re-attestation with manager + sovereign auditor.'.

### 7.13 `PerformanceBudgetContract`

Budget contract binding TEC deliverables to SLOs. In course doctrine, the concept is always read against the modules `All core platform, DLT, and observability modules` and the pillar 'Engineering boundaries — what TEC may author vs. what requires GOV consent.'.

### 7.14 `ContributorBond`

Bond of Honour extension for TEC contributors. In course doctrine, the concept is always read against the modules `All core platform, DLT, and observability modules` and the pillar 'Deployment entitlements and separation from production approvals.'.

### 7.15 `ArtefactAttestation`

Signed attestation of build and deploy artefacts. In course doctrine, the concept is always read against the modules `All core platform, DLT, and observability modules` and the pillar 'Incident authoring and evidence discipline.'.

## 8. Worked Exemplars

### 8.1 Worked Exemplar 1

Scenario: the candidate is given a live-shaped technical family event involving `RoleClaim (TEC)` and a governance or control question tied to `ChangeEnvelope`.

Actors: named operators, reviewers, and governance holders from `All core platform, DLT, and observability modules`.

Pre-conditions: corridor entitlement is valid, the relevant evidence bundle exists, and the event is still within the doctrinal time or drift boundary.

Narrative: the exemplar walks step by step through intake, verification, control decision, evidence sealing, and the final moderation or escalation outcome. Expected outputs include attributable state, audit-ready identifiers, and a clear record of who acted and why. Failure branches show what happens when evidence is stale, unsigned, or route-conflicted.

Evidentiary artefacts: signed extracts, countersigned notes, identifiers, and the final review envelope preserved for the Board of Examiners.

### 8.2 Worked Exemplar 2

Scenario: the candidate is given a live-shaped technical family event involving `ChangeEnvelope` and a governance or control question tied to `ReviewQuorum`.

Actors: named operators, reviewers, and governance holders from `All core platform, DLT, and observability modules`.

Pre-conditions: corridor entitlement is valid, the relevant evidence bundle exists, and the event is still within the doctrinal time or drift boundary.

Narrative: the exemplar walks step by step through intake, verification, control decision, evidence sealing, and the final moderation or escalation outcome. Expected outputs include attributable state, audit-ready identifiers, and a clear record of who acted and why. Failure branches show what happens when evidence is stale, unsigned, or route-conflicted.

Evidentiary artefacts: signed extracts, countersigned notes, identifiers, and the final review envelope preserved for the Board of Examiners.

### 8.3 Worked Exemplar 3

Scenario: the candidate is given a live-shaped technical family event involving `ReviewQuorum` and a governance or control question tied to `DeployEntitlement`.

Actors: named operators, reviewers, and governance holders from `All core platform, DLT, and observability modules`.

Pre-conditions: corridor entitlement is valid, the relevant evidence bundle exists, and the event is still within the doctrinal time or drift boundary.

Narrative: the exemplar walks step by step through intake, verification, control decision, evidence sealing, and the final moderation or escalation outcome. Expected outputs include attributable state, audit-ready identifiers, and a clear record of who acted and why. Failure branches show what happens when evidence is stale, unsigned, or route-conflicted.

Evidentiary artefacts: signed extracts, countersigned notes, identifiers, and the final review envelope preserved for the Board of Examiners.

### 8.4 Worked Exemplar 4

Scenario: the candidate is given a live-shaped technical family event involving `DeployEntitlement` and a governance or control question tied to `IncidentScribe`.

Actors: named operators, reviewers, and governance holders from `All core platform, DLT, and observability modules`.

Pre-conditions: corridor entitlement is valid, the relevant evidence bundle exists, and the event is still within the doctrinal time or drift boundary.

Narrative: the exemplar walks step by step through intake, verification, control decision, evidence sealing, and the final moderation or escalation outcome. Expected outputs include attributable state, audit-ready identifiers, and a clear record of who acted and why. Failure branches show what happens when evidence is stale, unsigned, or route-conflicted.

Evidentiary artefacts: signed extracts, countersigned notes, identifiers, and the final review envelope preserved for the Board of Examiners.

### 8.5 Worked Exemplar 5

Scenario: the candidate is given a live-shaped technical family event involving `IncidentScribe` and a governance or control question tied to `OnCallManifest`.

Actors: named operators, reviewers, and governance holders from `All core platform, DLT, and observability modules`.

Pre-conditions: corridor entitlement is valid, the relevant evidence bundle exists, and the event is still within the doctrinal time or drift boundary.

Narrative: the exemplar walks step by step through intake, verification, control decision, evidence sealing, and the final moderation or escalation outcome. Expected outputs include attributable state, audit-ready identifiers, and a clear record of who acted and why. Failure branches show what happens when evidence is stale, unsigned, or route-conflicted.

Evidentiary artefacts: signed extracts, countersigned notes, identifiers, and the final review envelope preserved for the Board of Examiners.

## 9. Common Pitfalls and Corrective Doctrine

1. Pitfall: treating `RoleClaim (TEC)` as self-explanatory. Sovereign cost: hidden ambiguity reaches production or moderation. Corrective doctrine: force the candidate to tie the concept back to a named module, actor, and evidence surface.
2. Pitfall: mishandling `ChangeEnvelope`. Sovereign cost: governance, timing, or control drift. Corrective doctrine: return to the named module, doctrinal pillar, and signed evidence pack before acting.
3. Pitfall: mishandling `ReviewQuorum`. Sovereign cost: governance, timing, or control drift. Corrective doctrine: return to the named module, doctrinal pillar, and signed evidence pack before acting.
4. Pitfall: mishandling `DeployEntitlement`. Sovereign cost: governance, timing, or control drift. Corrective doctrine: return to the named module, doctrinal pillar, and signed evidence pack before acting.
5. Pitfall: mishandling `IncidentScribe`. Sovereign cost: governance, timing, or control drift. Corrective doctrine: return to the named module, doctrinal pillar, and signed evidence pack before acting.
6. Pitfall: mishandling `OnCallManifest`. Sovereign cost: governance, timing, or control drift. Corrective doctrine: return to the named module, doctrinal pillar, and signed evidence pack before acting.
7. Pitfall: mishandling `SandboxEnvelope`. Sovereign cost: governance, timing, or control drift. Corrective doctrine: return to the named module, doctrinal pillar, and signed evidence pack before acting.
8. Pitfall: mishandling `BuildProvenance`. Sovereign cost: governance, timing, or control drift. Corrective doctrine: return to the named module, doctrinal pillar, and signed evidence pack before acting.
9. Pitfall: mishandling `ReattestationWindow`. Sovereign cost: governance, timing, or control drift. Corrective doctrine: return to the named module, doctrinal pillar, and signed evidence pack before acting.
10. Pitfall: mishandling `CodeCustodyKey`. Sovereign cost: governance, timing, or control drift. Corrective doctrine: return to the named module, doctrinal pillar, and signed evidence pack before acting.

## 10. Exam Preparation Map

Candidates should map the syllabus learning outcomes to three recurring tasks: naming real modules and concepts correctly, defending the doctrinal consequence of a control or evidence decision, and producing a sealed evidence bundle that a moderator or sovereign auditor can read without reconstruction.

## 11. Reading List

1. docs/whitepapers/korenet-certification-roles.md
2. docs/whitepapers/build/courses/curriculum.py
3. ISO/IEC 27001 (Information security management)
4. ISO/IEC 20000-1 (Service management)
5. NIST SP 800-53 (Security and Privacy Controls)
6. SOC 2 Type II — Security, Availability, Processing Integrity
7. BCBS 239 (Risk data aggregation)
8. All core platform, DLT, and observability modules doctrine and production operating notes
9. RoleClaim (TEC) handling standard
10. ChangeEnvelope handling standard
11. ReviewQuorum handling standard
12. DeployEntitlement handling standard
13. IncidentScribe handling standard
14. OnCallManifest handling standard
15. SandboxEnvelope handling standard
16. BuildProvenance handling standard
17. ReattestationWindow handling standard
18. CodeCustodyKey handling standard
19. ChaosDrillLog handling standard
20. KnownDependencyRegistry handling standard
21. PerformanceBudgetContract handling standard
22. ContributorBond handling standard
23. ArtefactAttestation handling standard
24. Kore Nation Bond of Honour doctrine
25. Board of Examiners moderation and evidence-retention policy

## 12. Closing Statement

The Technical Family handbook exists to keep the credential anchored to live subsystem and governance reality. The candidate who masters it can explain what the named modules do, what the named concepts mean, and why sovereign review would accept or reject a given action or evidence pack.
