# KoreChain-DLT - Bridge & Atomic Swap - Sovereign Auditor (KN-SA-DLT-BAS) - Student Handbook

## 1. Abstract

This handbook is the sovereign institutional textbook for the KoreChain-DLT Bridge & Atomic Swap Sovereign Auditor credential. It is authored from the live curriculum registry and the Kore Nation's operating doctrine and is intended to teach candidates how the track's named modules, concepts, and regulatory anchors fit together as a governed system rather than as isolated terms.

The handbook follows the shared course-material contract used throughout the repository: abstract and pillars, historical and doctrinal context, a module deep-dive for every anchor module, cross-module flows, regulatory interpretation, a concept catalogue, worked exemplars, pitfalls, exam preparation mapping, and a reading list. It is designed to be used alongside the other five artefacts in the same unit.

## 2. Sovereign Pillars

1. HTLC construction and sovereign time-bounds.
2. Bridge custody keys under threshold cryptography.
3. Atomic swap lifecycle — propose, fund, claim, refund.
4. Bridge observability — flows, inventory, drift.
5. Defence against re-entrancy and partial-swap exploits.
6. Recovery via SovereignIntervention primitive.
7. Evidence must survive Board, regulator, and sovereign-auditor scrutiny.

## 3. Historical and Doctrinal Context

### 3.1 Why the Kore Nation authored this track

The Bridge & Atomic Swap track exists because sovereign operations need a common doctrine for the modules KoreBridge, KoreVault, KoreChain, KoreNation (corridor plane). Without that doctrine, candidates can memorise tool names while still failing to preserve the evidence, timing, security, or governance posture that the Nation requires.

### 3.2 Sovereign posture

The sovereign posture of this track is defined by its doctrinal pillars: HTLC construction and sovereign time-bounds. Bridge custody keys under threshold cryptography. The Nation therefore treats every route, state, anchor, or role event in this track as part of a reviewable institutional system rather than a local convenience.

### 3.3 Failure modes guarded against

The track is designed to guard against stale evidence, unsigned action, governance drift, route ambiguity, timing ambiguity, uncontrolled recovery, and summary dashboards or summaries that claim more certainty than the underlying modules can justify.

### 4.1 KoreBridge

#### 4.1.1 Purpose and charter

`KoreBridge` is treated in this handbook as a sovereign control surface inside the Bridge & Atomic Swap track. Its charter is to make `HTLC` and related corridor evidence attributable, reviewable, and governable within the broader posture 'HTLC construction and sovereign time-bounds.'.

#### 4.1.2 Subsystems and named components

1. HTLC service surface
2. SwapProposal service surface
3. BridgeCustodyKey service surface
4. ClaimProofWindow service surface
5. ReentrancyGuard service surface
6. SovereignIntervention service surface

#### 4.1.3 Data model with retention rules

| Field | Meaning | Retention |
|---|---|---|
| `korebridge_id` | Primary identifier | 7 years |
| `corridor_ref` | Corridor or routing reference | 7 years |
| `persona_ref` | Responsible persona or committee reference | 7 years |
| `state_code` | Canonical state or posture code | 7 years |
| `evidence_ref` | Pointer to signed artefact or witness record | 7 years |
| `recorded_at` | Timestamp of capture or state change | 7 years |

#### 4.1.4 Public interfaces

- `GET /v1/bridge-atomic-swap/korebridge/status`
- `GET /v1/bridge-atomic-swap/korebridge/evidence/{id}`
- `POST /v1/bridge-atomic-swap/korebridge/review`
- `POST /v1/bridge-atomic-swap/korebridge/attest`

#### 4.1.5 State machines

The module participates in the track workflow by exposing reviewable status transitions around `HTLC` and `ClaimProofWindow`. Faculty treat these transitions as evidence-bearing states: an item is registered, validated, active, escalated, and then either closed or archived with countersignature. The exact control names vary by deployment surface, but the doctrinal requirement is constant: state change must be attributable, reversible only through authorised lanes, and reconstructable from logs or ledger material.

#### 4.1.6 Security posture

Security posture is interpreted through the track's regulatory anchors, especially ISO 20022 asset-tokenisation messaging. Threat modelling follows STRIDE: spoofed personas, tampered evidence, repudiated acts, leaked routing or custody context, degraded availability, and privilege misuse. The module is expected to emit sufficient evidence for later sovereign review.

#### 4.1.7 Operational posture

Operationally, `KoreBridge` is supervised through named runbooks, corridor dashboards, and moderation-ready evidence packs. Operators, architects, and auditors use the module to verify that `ClaimProofWindow` remains within the drift, timing, or governance boundaries declared by the track.
### 4.2 KoreVault

#### 4.2.1 Purpose and charter

`KoreVault` is treated in this handbook as a sovereign control surface inside the Bridge & Atomic Swap track. Its charter is to make `SwapProposal` and related corridor evidence attributable, reviewable, and governable within the broader posture 'Bridge custody keys under threshold cryptography.'.

#### 4.2.2 Subsystems and named components

1. ReentrancyGuard service surface
2. SovereignIntervention service surface
3. BridgeInventory service surface
4. SwapTelemetry service surface
5. PartialFillBuffer service surface
6. FeeRouter service surface

#### 4.2.3 Data model with retention rules

| Field | Meaning | Retention |
|---|---|---|
| `korevault_id` | Primary identifier | 7 years |
| `corridor_ref` | Corridor or routing reference | 7 years |
| `persona_ref` | Responsible persona or committee reference | 7 years |
| `state_code` | Canonical state or posture code | 7 years |
| `evidence_ref` | Pointer to signed artefact or witness record | 7 years |
| `recorded_at` | Timestamp of capture or state change | 7 years |

#### 4.2.4 Public interfaces

- `GET /v1/bridge-atomic-swap/korevault/status`
- `GET /v1/bridge-atomic-swap/korevault/evidence/{id}`
- `POST /v1/bridge-atomic-swap/korevault/review`
- `POST /v1/bridge-atomic-swap/korevault/attest`

#### 4.2.5 State machines

The module participates in the track workflow by exposing reviewable status transitions around `SwapProposal` and `ReentrancyGuard`. Faculty treat these transitions as evidence-bearing states: an item is registered, validated, active, escalated, and then either closed or archived with countersignature. The exact control names vary by deployment surface, but the doctrinal requirement is constant: state change must be attributable, reversible only through authorised lanes, and reconstructable from logs or ledger material.

#### 4.2.6 Security posture

Security posture is interpreted through the track's regulatory anchors, especially FATF Rec 16 Travel Rule (VASP-to-VASP). Threat modelling follows STRIDE: spoofed personas, tampered evidence, repudiated acts, leaked routing or custody context, degraded availability, and privilege misuse. The module is expected to emit sufficient evidence for later sovereign review.

#### 4.2.7 Operational posture

Operationally, `KoreVault` is supervised through named runbooks, corridor dashboards, and moderation-ready evidence packs. Operators, architects, and auditors use the module to verify that `ReentrancyGuard` remains within the drift, timing, or governance boundaries declared by the track.
### 4.3 KoreChain

#### 4.3.1 Purpose and charter

`KoreChain` is treated in this handbook as a sovereign control surface inside the Bridge & Atomic Swap track. Its charter is to make `BridgeCustodyKey` and related corridor evidence attributable, reviewable, and governable within the broader posture 'Atomic swap lifecycle — propose, fund, claim, refund.'.

#### 4.3.2 Subsystems and named components

1. PartialFillBuffer service surface
2. FeeRouter service surface
3. BridgeAttestation service surface
4. CorridorWhitelist service surface
5. SwapRefundPath service surface
6. WitnessCommittee service surface

#### 4.3.3 Data model with retention rules

| Field | Meaning | Retention |
|---|---|---|
| `korechain_id` | Primary identifier | 7 years |
| `corridor_ref` | Corridor or routing reference | 7 years |
| `persona_ref` | Responsible persona or committee reference | 7 years |
| `state_code` | Canonical state or posture code | 7 years |
| `evidence_ref` | Pointer to signed artefact or witness record | 7 years |
| `recorded_at` | Timestamp of capture or state change | 7 years |

#### 4.3.4 Public interfaces

- `GET /v1/bridge-atomic-swap/korechain/status`
- `GET /v1/bridge-atomic-swap/korechain/evidence/{id}`
- `POST /v1/bridge-atomic-swap/korechain/review`
- `POST /v1/bridge-atomic-swap/korechain/attest`

#### 4.3.5 State machines

The module participates in the track workflow by exposing reviewable status transitions around `BridgeCustodyKey` and `SovereignIntervention`. Faculty treat these transitions as evidence-bearing states: an item is registered, validated, active, escalated, and then either closed or archived with countersignature. The exact control names vary by deployment surface, but the doctrinal requirement is constant: state change must be attributable, reversible only through authorised lanes, and reconstructable from logs or ledger material.

#### 4.3.6 Security posture

Security posture is interpreted through the track's regulatory anchors, especially MiCAR — CASP requirements for crypto-asset services. Threat modelling follows STRIDE: spoofed personas, tampered evidence, repudiated acts, leaked routing or custody context, degraded availability, and privilege misuse. The module is expected to emit sufficient evidence for later sovereign review.

#### 4.3.7 Operational posture

Operationally, `KoreChain` is supervised through named runbooks, corridor dashboards, and moderation-ready evidence packs. Operators, architects, and auditors use the module to verify that `SovereignIntervention` remains within the drift, timing, or governance boundaries declared by the track.
### 4.4 KoreNation (corridor plane)

#### 4.4.1 Purpose and charter

`KoreNation (corridor plane)` is treated in this handbook as a sovereign control surface inside the Bridge & Atomic Swap track. Its charter is to make `ClaimProofWindow` and related corridor evidence attributable, reviewable, and governable within the broader posture 'Bridge observability — flows, inventory, drift.'.

#### 4.4.2 Subsystems and named components

1. SwapRefundPath service surface
2. WitnessCommittee service surface
3. BridgeIncidentDossier service surface
4. HTLC service surface
5. SwapProposal service surface
6. BridgeCustodyKey service surface

#### 4.4.3 Data model with retention rules

| Field | Meaning | Retention |
|---|---|---|
| `korenation-corridor-plane_id` | Primary identifier | 7 years |
| `corridor_ref` | Corridor or routing reference | 7 years |
| `persona_ref` | Responsible persona or committee reference | 7 years |
| `state_code` | Canonical state or posture code | 7 years |
| `evidence_ref` | Pointer to signed artefact or witness record | 7 years |
| `recorded_at` | Timestamp of capture or state change | 7 years |

#### 4.4.4 Public interfaces

- `GET /v1/bridge-atomic-swap/korenation-corridor-plane/status`
- `GET /v1/bridge-atomic-swap/korenation-corridor-plane/evidence/{id}`
- `POST /v1/bridge-atomic-swap/korenation-corridor-plane/review`
- `POST /v1/bridge-atomic-swap/korenation-corridor-plane/attest`

#### 4.4.5 State machines

The module participates in the track workflow by exposing reviewable status transitions around `ClaimProofWindow` and `BridgeInventory`. Faculty treat these transitions as evidence-bearing states: an item is registered, validated, active, escalated, and then either closed or archived with countersignature. The exact control names vary by deployment surface, but the doctrinal requirement is constant: state change must be attributable, reversible only through authorised lanes, and reconstructable from logs or ledger material.

#### 4.4.6 Security posture

Security posture is interpreted through the track's regulatory anchors, especially MAS PS-N02 DPT and DPT-gateway rules. Threat modelling follows STRIDE: spoofed personas, tampered evidence, repudiated acts, leaked routing or custody context, degraded availability, and privilege misuse. The module is expected to emit sufficient evidence for later sovereign review.

#### 4.4.7 Operational posture

Operationally, `KoreNation (corridor plane)` is supervised through named runbooks, corridor dashboards, and moderation-ready evidence packs. Operators, architects, and auditors use the module to verify that `BridgeInventory` remains within the drift, timing, or governance boundaries declared by the track.


## 5. Cross-Module Flows

### 5.1 Flow 1 - Intake to sealed evidence

| Step | Module | Action | Evidence |
|---|---|---|---|
| 1 | KoreBridge | Intake the governing event | signed request or identifier |
| 2 | KoreVault | Validate policy and scope | countersigned review note |
| 3 | KoreNation (corridor plane) | Seal or publish the reviewed result | durable evidence envelope |

### 5.2 Flow 2 - Drift, exception, or incident

| Step | Module | Action | Evidence |
|---|---|---|---|
| 1 | KoreBridge | Detect off-nominal posture | metric, identifier, or state code |
| 2 | KoreNation (corridor plane) | Escalate through the doctrinal lane | escalation or incident note |
| 3 | Board or reviewer lane | Close with attributable decision | signed closing record |

### 5.3 Flow 3 - Audit and re-attestation

| Step | Module | Action | Evidence |
|---|---|---|---|
| 1 | Faculty / operator lane | Gather track evidence | runbook or case bundle |
| 2 | Review lane | Compare against pillar and regulation | moderation worksheet |
| 3 | Auditor or Board lane | Ratify, reject, or renew | signed attestation |

## 6. Regulatory and Standards Anchors

1. ISO 20022 asset-tokenisation messaging matters because the Kore Nation interprets it as a sovereign obligation on bridge & atomic swap evidence, control, and review quality.
2. FATF Rec 16 Travel Rule (VASP-to-VASP) matters because the track maps it to a specific evidence, control, or review obligation inside the named modules.
3. MiCAR — CASP requirements for crypto-asset services matters because the track maps it to a specific evidence, control, or review obligation inside the named modules.
4. MAS PS-N02 DPT and DPT-gateway rules matters because the track maps it to a specific evidence, control, or review obligation inside the named modules.
5. UK JMLSG guidance on cryptoasset onboarding matters because the track maps it to a specific evidence, control, or review obligation inside the named modules.

## 7. Concept Catalogue

### 7.1 `HTLC`

Hashed time-locked contract governing an atomic swap. In course doctrine, the concept is always read against the modules `KoreBridge` and the pillar 'HTLC construction and sovereign time-bounds.'.

### 7.2 `SwapProposal`

Originator proposal describing both legs and expiry. In course doctrine, the concept is always read against the modules `KoreVault` and the pillar 'Bridge custody keys under threshold cryptography.'.

### 7.3 `BridgeCustodyKey`

Threshold-signed custody key holding bridge inventory. In course doctrine, the concept is always read against the modules `KoreChain` and the pillar 'Atomic swap lifecycle — propose, fund, claim, refund.'.

### 7.4 `ClaimProofWindow`

Window within which claim proofs must be presented. In course doctrine, the concept is always read against the modules `KoreNation (corridor plane)` and the pillar 'Bridge observability — flows, inventory, drift.'.

### 7.5 `ReentrancyGuard`

Defence preventing re-entrant claim or refund attempts. In course doctrine, the concept is always read against the modules `KoreBridge` and the pillar 'Defence against re-entrancy and partial-swap exploits.'.

### 7.6 `SovereignIntervention`

Quorum-gated primitive rescuing stuck swaps. In course doctrine, the concept is always read against the modules `KoreVault` and the pillar 'Recovery via SovereignIntervention primitive.'.

### 7.7 `BridgeInventory`

Live inventory ledger per asset class and corridor. In course doctrine, the concept is always read against the modules `KoreChain` and the pillar 'HTLC construction and sovereign time-bounds.'.

### 7.8 `SwapTelemetry`

Telemetry stream exposing bridge health metrics. In course doctrine, the concept is always read against the modules `KoreNation (corridor plane)` and the pillar 'Bridge custody keys under threshold cryptography.'.

### 7.9 `PartialFillBuffer`

Transient buffer holding partially-filled swaps. In course doctrine, the concept is always read against the modules `KoreBridge` and the pillar 'Atomic swap lifecycle — propose, fund, claim, refund.'.

### 7.10 `FeeRouter`

Splits fees across Kore Nation, corridor, and operator accounts. In course doctrine, the concept is always read against the modules `KoreVault` and the pillar 'Bridge observability — flows, inventory, drift.'.

### 7.11 `BridgeAttestation`

Periodic cryptographic attestation of bridge state. In course doctrine, the concept is always read against the modules `KoreChain` and the pillar 'Defence against re-entrancy and partial-swap exploits.'.

### 7.12 `CorridorWhitelist`

Whitelist of permitted bridge corridors per counterparty. In course doctrine, the concept is always read against the modules `KoreNation (corridor plane)` and the pillar 'Recovery via SovereignIntervention primitive.'.

### 7.13 `SwapRefundPath`

Deterministic refund path if the counterparty fails. In course doctrine, the concept is always read against the modules `KoreBridge` and the pillar 'HTLC construction and sovereign time-bounds.'.

### 7.14 `WitnessCommittee`

Committee validating bridge swap evidence. In course doctrine, the concept is always read against the modules `KoreVault` and the pillar 'Bridge custody keys under threshold cryptography.'.

### 7.15 `BridgeIncidentDossier`

Canonical dossier for bridge incidents and resolutions. In course doctrine, the concept is always read against the modules `KoreChain` and the pillar 'Atomic swap lifecycle — propose, fund, claim, refund.'.

## 8. Worked Exemplars

### 8.1 Worked Exemplar 1

Scenario: the candidate is given a live-shaped bridge & atomic swap event involving `HTLC` and a governance or control question tied to `SwapProposal`.

Actors: named operators, reviewers, and governance holders from `KoreBridge`.

Pre-conditions: corridor entitlement is valid, the relevant evidence bundle exists, and the event is still within the doctrinal time or drift boundary.

Narrative: the exemplar walks step by step through intake, verification, control decision, evidence sealing, and the final moderation or escalation outcome. Expected outputs include attributable state, audit-ready identifiers, and a clear record of who acted and why. Failure branches show what happens when evidence is stale, unsigned, or route-conflicted.

Evidentiary artefacts: signed extracts, countersigned notes, identifiers, and the final review envelope preserved for the Board of Examiners.

### 8.2 Worked Exemplar 2

Scenario: the candidate is given a live-shaped bridge & atomic swap event involving `SwapProposal` and a governance or control question tied to `BridgeCustodyKey`.

Actors: named operators, reviewers, and governance holders from `KoreVault`.

Pre-conditions: corridor entitlement is valid, the relevant evidence bundle exists, and the event is still within the doctrinal time or drift boundary.

Narrative: the exemplar walks step by step through intake, verification, control decision, evidence sealing, and the final moderation or escalation outcome. Expected outputs include attributable state, audit-ready identifiers, and a clear record of who acted and why. Failure branches show what happens when evidence is stale, unsigned, or route-conflicted.

Evidentiary artefacts: signed extracts, countersigned notes, identifiers, and the final review envelope preserved for the Board of Examiners.

### 8.3 Worked Exemplar 3

Scenario: the candidate is given a live-shaped bridge & atomic swap event involving `BridgeCustodyKey` and a governance or control question tied to `ClaimProofWindow`.

Actors: named operators, reviewers, and governance holders from `KoreChain`.

Pre-conditions: corridor entitlement is valid, the relevant evidence bundle exists, and the event is still within the doctrinal time or drift boundary.

Narrative: the exemplar walks step by step through intake, verification, control decision, evidence sealing, and the final moderation or escalation outcome. Expected outputs include attributable state, audit-ready identifiers, and a clear record of who acted and why. Failure branches show what happens when evidence is stale, unsigned, or route-conflicted.

Evidentiary artefacts: signed extracts, countersigned notes, identifiers, and the final review envelope preserved for the Board of Examiners.

### 8.4 Worked Exemplar 4

Scenario: the candidate is given a live-shaped bridge & atomic swap event involving `ClaimProofWindow` and a governance or control question tied to `ReentrancyGuard`.

Actors: named operators, reviewers, and governance holders from `KoreNation (corridor plane)`.

Pre-conditions: corridor entitlement is valid, the relevant evidence bundle exists, and the event is still within the doctrinal time or drift boundary.

Narrative: the exemplar walks step by step through intake, verification, control decision, evidence sealing, and the final moderation or escalation outcome. Expected outputs include attributable state, audit-ready identifiers, and a clear record of who acted and why. Failure branches show what happens when evidence is stale, unsigned, or route-conflicted.

Evidentiary artefacts: signed extracts, countersigned notes, identifiers, and the final review envelope preserved for the Board of Examiners.

### 8.5 Worked Exemplar 5

Scenario: the candidate is given a live-shaped bridge & atomic swap event involving `ReentrancyGuard` and a governance or control question tied to `SovereignIntervention`.

Actors: named operators, reviewers, and governance holders from `KoreBridge`.

Pre-conditions: corridor entitlement is valid, the relevant evidence bundle exists, and the event is still within the doctrinal time or drift boundary.

Narrative: the exemplar walks step by step through intake, verification, control decision, evidence sealing, and the final moderation or escalation outcome. Expected outputs include attributable state, audit-ready identifiers, and a clear record of who acted and why. Failure branches show what happens when evidence is stale, unsigned, or route-conflicted.

Evidentiary artefacts: signed extracts, countersigned notes, identifiers, and the final review envelope preserved for the Board of Examiners.

## 9. Common Pitfalls and Corrective Doctrine

1. Pitfall: treating `HTLC` as self-explanatory. Sovereign cost: hidden ambiguity reaches production or moderation. Corrective doctrine: force the candidate to tie the concept back to a named module, actor, and evidence surface.
2. Pitfall: mishandling `SwapProposal`. Sovereign cost: governance, timing, or control drift. Corrective doctrine: return to the named module, doctrinal pillar, and signed evidence pack before acting.
3. Pitfall: mishandling `BridgeCustodyKey`. Sovereign cost: governance, timing, or control drift. Corrective doctrine: return to the named module, doctrinal pillar, and signed evidence pack before acting.
4. Pitfall: mishandling `ClaimProofWindow`. Sovereign cost: governance, timing, or control drift. Corrective doctrine: return to the named module, doctrinal pillar, and signed evidence pack before acting.
5. Pitfall: mishandling `ReentrancyGuard`. Sovereign cost: governance, timing, or control drift. Corrective doctrine: return to the named module, doctrinal pillar, and signed evidence pack before acting.
6. Pitfall: mishandling `SovereignIntervention`. Sovereign cost: governance, timing, or control drift. Corrective doctrine: return to the named module, doctrinal pillar, and signed evidence pack before acting.
7. Pitfall: mishandling `BridgeInventory`. Sovereign cost: governance, timing, or control drift. Corrective doctrine: return to the named module, doctrinal pillar, and signed evidence pack before acting.
8. Pitfall: mishandling `SwapTelemetry`. Sovereign cost: governance, timing, or control drift. Corrective doctrine: return to the named module, doctrinal pillar, and signed evidence pack before acting.
9. Pitfall: mishandling `PartialFillBuffer`. Sovereign cost: governance, timing, or control drift. Corrective doctrine: return to the named module, doctrinal pillar, and signed evidence pack before acting.
10. Pitfall: mishandling `FeeRouter`. Sovereign cost: governance, timing, or control drift. Corrective doctrine: return to the named module, doctrinal pillar, and signed evidence pack before acting.

## 10. Exam Preparation Map

Candidates should map the syllabus learning outcomes to three recurring tasks: naming real modules and concepts correctly, defending the doctrinal consequence of a control or evidence decision, and producing a sealed evidence bundle that a moderator or sovereign auditor can read without reconstruction.

## 11. Reading List

1. docs/whitepapers/korechain-certification.md
2. docs/whitepapers/build/courses/curriculum.py
3. ISO 20022 asset-tokenisation messaging
4. FATF Rec 16 Travel Rule (VASP-to-VASP)
5. MiCAR — CASP requirements for crypto-asset services
6. MAS PS-N02 DPT and DPT-gateway rules
7. UK JMLSG guidance on cryptoasset onboarding
8. KoreBridge doctrine and production operating notes
9. KoreVault doctrine and production operating notes
10. KoreChain doctrine and production operating notes
11. KoreNation (corridor plane) doctrine and production operating notes
12. HTLC handling standard
13. SwapProposal handling standard
14. BridgeCustodyKey handling standard
15. ClaimProofWindow handling standard
16. ReentrancyGuard handling standard
17. SovereignIntervention handling standard
18. BridgeInventory handling standard
19. SwapTelemetry handling standard
20. PartialFillBuffer handling standard
21. FeeRouter handling standard
22. BridgeAttestation handling standard
23. CorridorWhitelist handling standard
24. SwapRefundPath handling standard
25. WitnessCommittee handling standard

## 12. Closing Statement

The Bridge & Atomic Swap handbook exists to keep the credential anchored to live subsystem and governance reality. The candidate who masters it can explain what the named modules do, what the named concepts mean, and why sovereign review would accept or reject a given action or evidence pack.
