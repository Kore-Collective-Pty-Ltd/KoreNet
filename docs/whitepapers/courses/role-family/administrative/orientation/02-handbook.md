# Role Family - Administrative Family - Orientation (KN-RF-ADM) - Student Handbook

## 1. Abstract

This handbook is the sovereign institutional textbook for the Role Family Administrative Family Orientation credential. It is authored from the live curriculum registry and the Kore Nation's operating doctrine and is intended to teach candidates how the track's named modules, concepts, and regulatory anchors fit together as a governed system rather than as isolated terms.

The handbook follows the shared course-material contract used throughout the repository: abstract and pillars, historical and doctrinal context, a module deep-dive for every anchor module, cross-module flows, regulatory interpretation, a concept catalogue, worked exemplars, pitfalls, exam preparation mapping, and a reading list. It is designed to be used alongside the other five artefacts in the same unit.

## 2. Sovereign Pillars

1. Records discipline and cryptographic archival.
2. Vendor onboarding with sovereign entitlement binding.
3. Treaty administration and counterparty registry.
4. Separation of duties between ADM and TEC/GOV.
5. Administrative reporting cadence and audit trail.
6. Escalation paths to Sovereign Auditor / Bond Court.
7. Role conduct remains attributable under Bond of Honour discipline.

## 3. Historical and Doctrinal Context

### 3.1 Why the Kore Nation authored this track

The Administrative Family track exists because sovereign operations need a common doctrine for the modules KoreID (admin plane), KoreNation (administrative fabric), KoreVault (records). Without that doctrine, candidates can memorise tool names while still failing to preserve the evidence, timing, security, or governance posture that the Nation requires.

### 3.2 Sovereign posture

The sovereign posture of this track is defined by its doctrinal pillars: Records discipline and cryptographic archival. Vendor onboarding with sovereign entitlement binding. The Nation therefore treats every route, state, anchor, or role event in this track as part of a reviewable institutional system rather than a local convenience.

### 3.3 Failure modes guarded against

The track is designed to guard against stale evidence, unsigned action, governance drift, route ambiguity, timing ambiguity, uncontrolled recovery, and summary dashboards or summaries that claim more certainty than the underlying modules can justify.

### 4.1 KoreID (admin plane)

#### 4.1.1 Purpose and charter

`KoreID (admin plane)` is treated in this handbook as a sovereign control surface inside the Administrative Family track. Its charter is to make `RoleClaim (ADM)` and related corridor evidence attributable, reviewable, and governable within the broader posture 'Records discipline and cryptographic archival.'.

#### 4.1.2 Subsystems and named components

1. RoleClaim (ADM) service surface
2. CounterpartyRegistry service surface
3. TreatyManifest service surface
4. VendorOnboardingDossier service surface
5. RecordsLedger service surface
6. AdministrativeReviewQuorum service surface

#### 4.1.3 Data model with retention rules

| Field | Meaning | Retention |
|---|---|---|
| `koreid-admin-plane_id` | Primary identifier | 7 years |
| `corridor_ref` | Corridor or routing reference | 7 years |
| `persona_ref` | Responsible persona or committee reference | 7 years |
| `state_code` | Canonical state or posture code | 7 years |
| `evidence_ref` | Pointer to signed artefact or witness record | 7 years |
| `recorded_at` | Timestamp of capture or state change | 7 years |

#### 4.1.4 Public interfaces

- `GET /v1/administrative/koreid-admin-plane/status`
- `GET /v1/administrative/koreid-admin-plane/evidence/{id}`
- `POST /v1/administrative/koreid-admin-plane/review`
- `POST /v1/administrative/koreid-admin-plane/attest`

#### 4.1.5 State machines

The module participates in the track workflow by exposing reviewable status transitions around `RoleClaim (ADM)` and `VendorOnboardingDossier`. Faculty treat these transitions as evidence-bearing states: an item is registered, validated, active, escalated, and then either closed or archived with countersignature. The exact control names vary by deployment surface, but the doctrinal requirement is constant: state change must be attributable, reversible only through authorised lanes, and reconstructable from logs or ledger material.

#### 4.1.6 Security posture

Security posture is interpreted through the track's regulatory anchors, especially ISO 9001 (Quality management). Threat modelling follows STRIDE: spoofed personas, tampered evidence, repudiated acts, leaked routing or custody context, degraded availability, and privilege misuse. The module is expected to emit sufficient evidence for later sovereign review.

#### 4.1.7 Operational posture

Operationally, `KoreID (admin plane)` is supervised through named runbooks, corridor dashboards, and moderation-ready evidence packs. Operators, architects, and auditors use the module to verify that `VendorOnboardingDossier` remains within the drift, timing, or governance boundaries declared by the track.
### 4.2 KoreNation (administrative fabric)

#### 4.2.1 Purpose and charter

`KoreNation (administrative fabric)` is treated in this handbook as a sovereign control surface inside the Administrative Family track. Its charter is to make `CounterpartyRegistry` and related corridor evidence attributable, reviewable, and governable within the broader posture 'Vendor onboarding with sovereign entitlement binding.'.

#### 4.2.2 Subsystems and named components

1. RecordsLedger service surface
2. AdministrativeReviewQuorum service surface
3. ConsentRegister service surface
4. AdminAttestation service surface
5. RetentionSchedule service surface
6. PrivacyImpactAssessment service surface

#### 4.2.3 Data model with retention rules

| Field | Meaning | Retention |
|---|---|---|
| `korenation-administrative-fabric_id` | Primary identifier | 7 years |
| `corridor_ref` | Corridor or routing reference | 7 years |
| `persona_ref` | Responsible persona or committee reference | 7 years |
| `state_code` | Canonical state or posture code | 7 years |
| `evidence_ref` | Pointer to signed artefact or witness record | 7 years |
| `recorded_at` | Timestamp of capture or state change | 7 years |

#### 4.2.4 Public interfaces

- `GET /v1/administrative/korenation-administrative-fabric/status`
- `GET /v1/administrative/korenation-administrative-fabric/evidence/{id}`
- `POST /v1/administrative/korenation-administrative-fabric/review`
- `POST /v1/administrative/korenation-administrative-fabric/attest`

#### 4.2.5 State machines

The module participates in the track workflow by exposing reviewable status transitions around `CounterpartyRegistry` and `RecordsLedger`. Faculty treat these transitions as evidence-bearing states: an item is registered, validated, active, escalated, and then either closed or archived with countersignature. The exact control names vary by deployment surface, but the doctrinal requirement is constant: state change must be attributable, reversible only through authorised lanes, and reconstructable from logs or ledger material.

#### 4.2.6 Security posture

Security posture is interpreted through the track's regulatory anchors, especially ISO 30301 (Records management). Threat modelling follows STRIDE: spoofed personas, tampered evidence, repudiated acts, leaked routing or custody context, degraded availability, and privilege misuse. The module is expected to emit sufficient evidence for later sovereign review.

#### 4.2.7 Operational posture

Operationally, `KoreNation (administrative fabric)` is supervised through named runbooks, corridor dashboards, and moderation-ready evidence packs. Operators, architects, and auditors use the module to verify that `RecordsLedger` remains within the drift, timing, or governance boundaries declared by the track.
### 4.3 KoreVault (records)

#### 4.3.1 Purpose and charter

`KoreVault (records)` is treated in this handbook as a sovereign control surface inside the Administrative Family track. Its charter is to make `TreatyManifest` and related corridor evidence attributable, reviewable, and governable within the broader posture 'Treaty administration and counterparty registry.'.

#### 4.3.2 Subsystems and named components

1. RetentionSchedule service surface
2. PrivacyImpactAssessment service surface
3. VendorRiskScoring service surface
4. AdminBreakGlass service surface
5. RegulatorRegistry service surface
6. BondCourtDossier service surface

#### 4.3.3 Data model with retention rules

| Field | Meaning | Retention |
|---|---|---|
| `korevault-records_id` | Primary identifier | 7 years |
| `corridor_ref` | Corridor or routing reference | 7 years |
| `persona_ref` | Responsible persona or committee reference | 7 years |
| `state_code` | Canonical state or posture code | 7 years |
| `evidence_ref` | Pointer to signed artefact or witness record | 7 years |
| `recorded_at` | Timestamp of capture or state change | 7 years |

#### 4.3.4 Public interfaces

- `GET /v1/administrative/korevault-records/status`
- `GET /v1/administrative/korevault-records/evidence/{id}`
- `POST /v1/administrative/korevault-records/review`
- `POST /v1/administrative/korevault-records/attest`

#### 4.3.5 State machines

The module participates in the track workflow by exposing reviewable status transitions around `TreatyManifest` and `AdministrativeReviewQuorum`. Faculty treat these transitions as evidence-bearing states: an item is registered, validated, active, escalated, and then either closed or archived with countersignature. The exact control names vary by deployment surface, but the doctrinal requirement is constant: state change must be attributable, reversible only through authorised lanes, and reconstructable from logs or ledger material.

#### 4.3.6 Security posture

Security posture is interpreted through the track's regulatory anchors, especially GDPR / POPIA (data protection). Threat modelling follows STRIDE: spoofed personas, tampered evidence, repudiated acts, leaked routing or custody context, degraded availability, and privilege misuse. The module is expected to emit sufficient evidence for later sovereign review.

#### 4.3.7 Operational posture

Operationally, `KoreVault (records)` is supervised through named runbooks, corridor dashboards, and moderation-ready evidence packs. Operators, architects, and auditors use the module to verify that `AdministrativeReviewQuorum` remains within the drift, timing, or governance boundaries declared by the track.


## 5. Cross-Module Flows

### 5.1 Flow 1 - Intake to sealed evidence

| Step | Module | Action | Evidence |
|---|---|---|---|
| 1 | KoreID (admin plane) | Intake the governing event | signed request or identifier |
| 2 | KoreNation (administrative fabric) | Validate policy and scope | countersigned review note |
| 3 | KoreVault (records) | Seal or publish the reviewed result | durable evidence envelope |

### 5.2 Flow 2 - Drift, exception, or incident

| Step | Module | Action | Evidence |
|---|---|---|---|
| 1 | KoreID (admin plane) | Detect off-nominal posture | metric, identifier, or state code |
| 2 | KoreVault (records) | Escalate through the doctrinal lane | escalation or incident note |
| 3 | Board or reviewer lane | Close with attributable decision | signed closing record |

### 5.3 Flow 3 - Audit and re-attestation

| Step | Module | Action | Evidence |
|---|---|---|---|
| 1 | Faculty / operator lane | Gather track evidence | runbook or case bundle |
| 2 | Review lane | Compare against pillar and regulation | moderation worksheet |
| 3 | Auditor or Board lane | Ratify, reject, or renew | signed attestation |

## 6. Regulatory and Standards Anchors

1. ISO 9001 (Quality management) matters because the Kore Nation interprets it as a sovereign obligation on administrative family evidence, control, and review quality.
2. ISO 30301 (Records management) matters because the track maps it to a specific evidence, control, or review obligation inside the named modules.
3. GDPR / POPIA (data protection) matters because the track maps it to a specific evidence, control, or review obligation inside the named modules.
4. ISO 27005 (Risk management) matters because the track maps it to a specific evidence, control, or review obligation inside the named modules.
5. BCBS 230 (Operational risk management) matters because the track maps it to a specific evidence, control, or review obligation inside the named modules.

## 7. Concept Catalogue

### 7.1 `RoleClaim (ADM)`

KoreID JSON claim marking a principal as Administrative family. In course doctrine, the concept is always read against the modules `KoreID (admin plane)` and the pillar 'Records discipline and cryptographic archival.'.

### 7.2 `CounterpartyRegistry`

Canonical registry of counterparties with sovereign entitlements. In course doctrine, the concept is always read against the modules `KoreNation (administrative fabric)` and the pillar 'Vendor onboarding with sovereign entitlement binding.'.

### 7.3 `TreatyManifest`

Signed treaty doc binding a counterparty to the Kore Nation. In course doctrine, the concept is always read against the modules `KoreVault (records)` and the pillar 'Treaty administration and counterparty registry.'.

### 7.4 `VendorOnboardingDossier`

Complete onboarding dossier with KYC/AML, attestations. In course doctrine, the concept is always read against the modules `KoreID (admin plane)` and the pillar 'Separation of duties between ADM and TEC/GOV.'.

### 7.5 `RecordsLedger`

Long-term cryptographic archive of sovereign records. In course doctrine, the concept is always read against the modules `KoreNation (administrative fabric)` and the pillar 'Administrative reporting cadence and audit trail.'.

### 7.6 `AdministrativeReviewQuorum`

Quorum of ADM signatories for record actions. In course doctrine, the concept is always read against the modules `KoreVault (records)` and the pillar 'Escalation paths to Sovereign Auditor / Bond Court.'.

### 7.7 `ConsentRegister`

Register of consent events and counterparty signed bonds. In course doctrine, the concept is always read against the modules `KoreID (admin plane)` and the pillar 'Records discipline and cryptographic archival.'.

### 7.8 `AdminAttestation`

Periodic attestation of ADM principal status and scope. In course doctrine, the concept is always read against the modules `KoreNation (administrative fabric)` and the pillar 'Vendor onboarding with sovereign entitlement binding.'.

### 7.9 `RetentionSchedule`

Records retention schedule by document class. In course doctrine, the concept is always read against the modules `KoreVault (records)` and the pillar 'Treaty administration and counterparty registry.'.

### 7.10 `PrivacyImpactAssessment`

PIA attached to any new cross-border dataset. In course doctrine, the concept is always read against the modules `KoreID (admin plane)` and the pillar 'Separation of duties between ADM and TEC/GOV.'.

### 7.11 `VendorRiskScoring`

Scoring rubric applied to every vendor. In course doctrine, the concept is always read against the modules `KoreNation (administrative fabric)` and the pillar 'Administrative reporting cadence and audit trail.'.

### 7.12 `AdminBreakGlass`

Break-glass primitive reserved for administrative crises. In course doctrine, the concept is always read against the modules `KoreVault (records)` and the pillar 'Escalation paths to Sovereign Auditor / Bond Court.'.

### 7.13 `RegulatorRegistry`

Registry of regulators, mandates, and contact personas. In course doctrine, the concept is always read against the modules `KoreID (admin plane)` and the pillar 'Records discipline and cryptographic archival.'.

### 7.14 `BondCourtDossier`

Dossier formatted for Bond Court escalation. In course doctrine, the concept is always read against the modules `KoreNation (administrative fabric)` and the pillar 'Vendor onboarding with sovereign entitlement binding.'.

### 7.15 `AdminReattestation`

Quarterly re-attestation cycle for ADM principals. In course doctrine, the concept is always read against the modules `KoreVault (records)` and the pillar 'Treaty administration and counterparty registry.'.

## 8. Worked Exemplars

### 8.1 Worked Exemplar 1

Scenario: the candidate is given a live-shaped administrative family event involving `RoleClaim (ADM)` and a governance or control question tied to `CounterpartyRegistry`.

Actors: named operators, reviewers, and governance holders from `KoreID (admin plane)`.

Pre-conditions: corridor entitlement is valid, the relevant evidence bundle exists, and the event is still within the doctrinal time or drift boundary.

Narrative: the exemplar walks step by step through intake, verification, control decision, evidence sealing, and the final moderation or escalation outcome. Expected outputs include attributable state, audit-ready identifiers, and a clear record of who acted and why. Failure branches show what happens when evidence is stale, unsigned, or route-conflicted.

Evidentiary artefacts: signed extracts, countersigned notes, identifiers, and the final review envelope preserved for the Board of Examiners.

### 8.2 Worked Exemplar 2

Scenario: the candidate is given a live-shaped administrative family event involving `CounterpartyRegistry` and a governance or control question tied to `TreatyManifest`.

Actors: named operators, reviewers, and governance holders from `KoreNation (administrative fabric)`.

Pre-conditions: corridor entitlement is valid, the relevant evidence bundle exists, and the event is still within the doctrinal time or drift boundary.

Narrative: the exemplar walks step by step through intake, verification, control decision, evidence sealing, and the final moderation or escalation outcome. Expected outputs include attributable state, audit-ready identifiers, and a clear record of who acted and why. Failure branches show what happens when evidence is stale, unsigned, or route-conflicted.

Evidentiary artefacts: signed extracts, countersigned notes, identifiers, and the final review envelope preserved for the Board of Examiners.

### 8.3 Worked Exemplar 3

Scenario: the candidate is given a live-shaped administrative family event involving `TreatyManifest` and a governance or control question tied to `VendorOnboardingDossier`.

Actors: named operators, reviewers, and governance holders from `KoreVault (records)`.

Pre-conditions: corridor entitlement is valid, the relevant evidence bundle exists, and the event is still within the doctrinal time or drift boundary.

Narrative: the exemplar walks step by step through intake, verification, control decision, evidence sealing, and the final moderation or escalation outcome. Expected outputs include attributable state, audit-ready identifiers, and a clear record of who acted and why. Failure branches show what happens when evidence is stale, unsigned, or route-conflicted.

Evidentiary artefacts: signed extracts, countersigned notes, identifiers, and the final review envelope preserved for the Board of Examiners.

### 8.4 Worked Exemplar 4

Scenario: the candidate is given a live-shaped administrative family event involving `VendorOnboardingDossier` and a governance or control question tied to `RecordsLedger`.

Actors: named operators, reviewers, and governance holders from `KoreID (admin plane)`.

Pre-conditions: corridor entitlement is valid, the relevant evidence bundle exists, and the event is still within the doctrinal time or drift boundary.

Narrative: the exemplar walks step by step through intake, verification, control decision, evidence sealing, and the final moderation or escalation outcome. Expected outputs include attributable state, audit-ready identifiers, and a clear record of who acted and why. Failure branches show what happens when evidence is stale, unsigned, or route-conflicted.

Evidentiary artefacts: signed extracts, countersigned notes, identifiers, and the final review envelope preserved for the Board of Examiners.

### 8.5 Worked Exemplar 5

Scenario: the candidate is given a live-shaped administrative family event involving `RecordsLedger` and a governance or control question tied to `AdministrativeReviewQuorum`.

Actors: named operators, reviewers, and governance holders from `KoreNation (administrative fabric)`.

Pre-conditions: corridor entitlement is valid, the relevant evidence bundle exists, and the event is still within the doctrinal time or drift boundary.

Narrative: the exemplar walks step by step through intake, verification, control decision, evidence sealing, and the final moderation or escalation outcome. Expected outputs include attributable state, audit-ready identifiers, and a clear record of who acted and why. Failure branches show what happens when evidence is stale, unsigned, or route-conflicted.

Evidentiary artefacts: signed extracts, countersigned notes, identifiers, and the final review envelope preserved for the Board of Examiners.

## 9. Common Pitfalls and Corrective Doctrine

1. Pitfall: treating `RoleClaim (ADM)` as self-explanatory. Sovereign cost: hidden ambiguity reaches production or moderation. Corrective doctrine: force the candidate to tie the concept back to a named module, actor, and evidence surface.
2. Pitfall: mishandling `CounterpartyRegistry`. Sovereign cost: governance, timing, or control drift. Corrective doctrine: return to the named module, doctrinal pillar, and signed evidence pack before acting.
3. Pitfall: mishandling `TreatyManifest`. Sovereign cost: governance, timing, or control drift. Corrective doctrine: return to the named module, doctrinal pillar, and signed evidence pack before acting.
4. Pitfall: mishandling `VendorOnboardingDossier`. Sovereign cost: governance, timing, or control drift. Corrective doctrine: return to the named module, doctrinal pillar, and signed evidence pack before acting.
5. Pitfall: mishandling `RecordsLedger`. Sovereign cost: governance, timing, or control drift. Corrective doctrine: return to the named module, doctrinal pillar, and signed evidence pack before acting.
6. Pitfall: mishandling `AdministrativeReviewQuorum`. Sovereign cost: governance, timing, or control drift. Corrective doctrine: return to the named module, doctrinal pillar, and signed evidence pack before acting.
7. Pitfall: mishandling `ConsentRegister`. Sovereign cost: governance, timing, or control drift. Corrective doctrine: return to the named module, doctrinal pillar, and signed evidence pack before acting.
8. Pitfall: mishandling `AdminAttestation`. Sovereign cost: governance, timing, or control drift. Corrective doctrine: return to the named module, doctrinal pillar, and signed evidence pack before acting.
9. Pitfall: mishandling `RetentionSchedule`. Sovereign cost: governance, timing, or control drift. Corrective doctrine: return to the named module, doctrinal pillar, and signed evidence pack before acting.
10. Pitfall: mishandling `PrivacyImpactAssessment`. Sovereign cost: governance, timing, or control drift. Corrective doctrine: return to the named module, doctrinal pillar, and signed evidence pack before acting.

## 10. Exam Preparation Map

Candidates should map the syllabus learning outcomes to three recurring tasks: naming real modules and concepts correctly, defending the doctrinal consequence of a control or evidence decision, and producing a sealed evidence bundle that a moderator or sovereign auditor can read without reconstruction.

## 11. Reading List

1. docs/whitepapers/korenet-certification-roles.md
2. docs/whitepapers/build/courses/curriculum.py
3. ISO 9001 (Quality management)
4. ISO 30301 (Records management)
5. GDPR / POPIA (data protection)
6. ISO 27005 (Risk management)
7. BCBS 230 (Operational risk management)
8. KoreID (admin plane) doctrine and production operating notes
9. KoreNation (administrative fabric) doctrine and production operating notes
10. KoreVault (records) doctrine and production operating notes
11. RoleClaim (ADM) handling standard
12. CounterpartyRegistry handling standard
13. TreatyManifest handling standard
14. VendorOnboardingDossier handling standard
15. RecordsLedger handling standard
16. AdministrativeReviewQuorum handling standard
17. ConsentRegister handling standard
18. AdminAttestation handling standard
19. RetentionSchedule handling standard
20. PrivacyImpactAssessment handling standard
21. VendorRiskScoring handling standard
22. AdminBreakGlass handling standard
23. RegulatorRegistry handling standard
24. BondCourtDossier handling standard
25. AdminReattestation handling standard

## 12. Closing Statement

The Administrative Family handbook exists to keep the credential anchored to live subsystem and governance reality. The candidate who masters it can explain what the named modules do, what the named concepts mean, and why sovereign review would accept or reject a given action or evidence pack.
