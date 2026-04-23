# KoreChain-DLT - Double Anchor & Proofs - Sovereign Auditor (KN-SA-DLT-DAP) - Student Handbook

## 1. Abstract

This handbook is the sovereign institutional textbook for the KoreChain-DLT Double Anchor & Proofs Sovereign Auditor credential. It is authored from the live curriculum registry and the Kore Nation's operating doctrine and is intended to teach candidates how the track's named modules, concepts, and regulatory anchors fit together as a governed system rather than as isolated terms.

The handbook follows the shared course-material contract used throughout the repository: abstract and pillars, historical and doctrinal context, a module deep-dive for every anchor module, cross-module flows, regulatory interpretation, a concept catalogue, worked exemplars, pitfalls, exam preparation mapping, and a reading list. It is designed to be used alongside the other five artefacts in the same unit.

## 2. Sovereign Pillars

1. Atomic double-anchor — DB write and chain anchor as one receipt.
2. Merkle root construction and witness retention.
3. Inclusion/exclusion proof production and verification.
4. Proof retention, rotation, and revocation.
5. Cross-ledger reconciliation with cryptographic witness.
6. Audit-chain integrity under institutional review.
7. Evidence must survive Board, regulator, and sovereign-auditor scrutiny.

## 3. Historical and Doctrinal Context

### 3.1 Why the Kore Nation authored this track

The Double Anchor & Proofs track exists because sovereign operations need a common doctrine for the modules KoreChain, KoreChain.Validators, PostgreSQL (Fabric.Data). Without that doctrine, candidates can memorise tool names while still failing to preserve the evidence, timing, security, or governance posture that the Nation requires.

### 3.2 Sovereign posture

The sovereign posture of this track is defined by its doctrinal pillars: Atomic double-anchor — DB write and chain anchor as one receipt. Merkle root construction and witness retention. The Nation therefore treats every route, state, anchor, or role event in this track as part of a reviewable institutional system rather than a local convenience.

### 3.3 Failure modes guarded against

The track is designed to guard against stale evidence, unsigned action, governance drift, route ambiguity, timing ambiguity, uncontrolled recovery, and summary dashboards or summaries that claim more certainty than the underlying modules can justify.

### 4.1 KoreChain

#### 4.1.1 Purpose and charter

`KoreChain` is treated in this handbook as a sovereign control surface inside the Double Anchor & Proofs track. Its charter is to make `DoubleAnchorReceipt` and related corridor evidence attributable, reviewable, and governable within the broader posture 'Atomic double-anchor — DB write and chain anchor as one receipt.'.

#### 4.1.2 Subsystems and named components

1. DoubleAnchorReceipt service surface
2. MerkleRoot service surface
3. InclusionProof service surface
4. ExclusionProof service surface
5. ProofRetentionPolicy service surface
6. ProofRevocation service surface

#### 4.1.3 Data model with retention rules

| Field | Meaning | Retention |
|---|---|---|
| `korechain_id` | Primary identifier | 7 years |
| `corridor_ref` | Corridor or routing reference | 7 years |
| `persona_ref` | Responsible persona or committee reference | 7 years |
| `state_code` | Canonical state or posture code | 7 years |
| `evidence_ref` | Pointer to signed artefact or witness record | 7 years |
| `recorded_at` | Timestamp of capture or state change | 7 years |

#### 4.1.4 Public interfaces

- `GET /v1/double-anchor-proofs/korechain/status`
- `GET /v1/double-anchor-proofs/korechain/evidence/{id}`
- `POST /v1/double-anchor-proofs/korechain/review`
- `POST /v1/double-anchor-proofs/korechain/attest`

#### 4.1.5 State machines

The module participates in the track workflow by exposing reviewable status transitions around `DoubleAnchorReceipt` and `ExclusionProof`. Faculty treat these transitions as evidence-bearing states: an item is registered, validated, active, escalated, and then either closed or archived with countersignature. The exact control names vary by deployment surface, but the doctrinal requirement is constant: state change must be attributable, reversible only through authorised lanes, and reconstructable from logs or ledger material.

#### 4.1.6 Security posture

Security posture is interpreted through the track's regulatory anchors, especially ISO 20022 — asset tokenisation messaging. Threat modelling follows STRIDE: spoofed personas, tampered evidence, repudiated acts, leaked routing or custody context, degraded availability, and privilege misuse. The module is expected to emit sufficient evidence for later sovereign review.

#### 4.1.7 Operational posture

Operationally, `KoreChain` is supervised through named runbooks, corridor dashboards, and moderation-ready evidence packs. Operators, architects, and auditors use the module to verify that `ExclusionProof` remains within the drift, timing, or governance boundaries declared by the track.
### 4.2 KoreChain.Validators

#### 4.2.1 Purpose and charter

`KoreChain.Validators` is treated in this handbook as a sovereign control surface inside the Double Anchor & Proofs track. Its charter is to make `MerkleRoot` and related corridor evidence attributable, reviewable, and governable within the broader posture 'Merkle root construction and witness retention.'.

#### 4.2.2 Subsystems and named components

1. ProofRetentionPolicy service surface
2. ProofRevocation service surface
3. AnchorCompactor service surface
4. ChainWitness service surface
5. HashChainLedger service surface
6. RootCommitSchedule service surface

#### 4.2.3 Data model with retention rules

| Field | Meaning | Retention |
|---|---|---|
| `korechain-validators_id` | Primary identifier | 7 years |
| `corridor_ref` | Corridor or routing reference | 7 years |
| `persona_ref` | Responsible persona or committee reference | 7 years |
| `state_code` | Canonical state or posture code | 7 years |
| `evidence_ref` | Pointer to signed artefact or witness record | 7 years |
| `recorded_at` | Timestamp of capture or state change | 7 years |

#### 4.2.4 Public interfaces

- `GET /v1/double-anchor-proofs/korechain-validators/status`
- `GET /v1/double-anchor-proofs/korechain-validators/evidence/{id}`
- `POST /v1/double-anchor-proofs/korechain-validators/review`
- `POST /v1/double-anchor-proofs/korechain-validators/attest`

#### 4.2.5 State machines

The module participates in the track workflow by exposing reviewable status transitions around `MerkleRoot` and `ProofRetentionPolicy`. Faculty treat these transitions as evidence-bearing states: an item is registered, validated, active, escalated, and then either closed or archived with countersignature. The exact control names vary by deployment surface, but the doctrinal requirement is constant: state change must be attributable, reversible only through authorised lanes, and reconstructable from logs or ledger material.

#### 4.2.6 Security posture

Security posture is interpreted through the track's regulatory anchors, especially Basel Committee — cryptoasset prudential treatment. Threat modelling follows STRIDE: spoofed personas, tampered evidence, repudiated acts, leaked routing or custody context, degraded availability, and privilege misuse. The module is expected to emit sufficient evidence for later sovereign review.

#### 4.2.7 Operational posture

Operationally, `KoreChain.Validators` is supervised through named runbooks, corridor dashboards, and moderation-ready evidence packs. Operators, architects, and auditors use the module to verify that `ProofRetentionPolicy` remains within the drift, timing, or governance boundaries declared by the track.
### 4.3 PostgreSQL (Fabric.Data)

#### 4.3.1 Purpose and charter

`PostgreSQL (Fabric.Data)` is treated in this handbook as a sovereign control surface inside the Double Anchor & Proofs track. Its charter is to make `InclusionProof` and related corridor evidence attributable, reviewable, and governable within the broader posture 'Inclusion/exclusion proof production and verification.'.

#### 4.3.2 Subsystems and named components

1. HashChainLedger service surface
2. RootCommitSchedule service surface
3. DisputeResolutionPack service surface
4. ProofPortal service surface
5. AuditBundleEnvelope service surface
6. ForensicReplayKit service surface

#### 4.3.3 Data model with retention rules

| Field | Meaning | Retention |
|---|---|---|
| `postgresql-fabric-data_id` | Primary identifier | 7 years |
| `corridor_ref` | Corridor or routing reference | 7 years |
| `persona_ref` | Responsible persona or committee reference | 7 years |
| `state_code` | Canonical state or posture code | 7 years |
| `evidence_ref` | Pointer to signed artefact or witness record | 7 years |
| `recorded_at` | Timestamp of capture or state change | 7 years |

#### 4.3.4 Public interfaces

- `GET /v1/double-anchor-proofs/postgresql-fabric-data/status`
- `GET /v1/double-anchor-proofs/postgresql-fabric-data/evidence/{id}`
- `POST /v1/double-anchor-proofs/postgresql-fabric-data/review`
- `POST /v1/double-anchor-proofs/postgresql-fabric-data/attest`

#### 4.3.5 State machines

The module participates in the track workflow by exposing reviewable status transitions around `InclusionProof` and `ProofRevocation`. Faculty treat these transitions as evidence-bearing states: an item is registered, validated, active, escalated, and then either closed or archived with countersignature. The exact control names vary by deployment surface, but the doctrinal requirement is constant: state change must be attributable, reversible only through authorised lanes, and reconstructable from logs or ledger material.

#### 4.3.6 Security posture

Security posture is interpreted through the track's regulatory anchors, especially NIST SP 800-107 (hash function security recommendations). Threat modelling follows STRIDE: spoofed personas, tampered evidence, repudiated acts, leaked routing or custody context, degraded availability, and privilege misuse. The module is expected to emit sufficient evidence for later sovereign review.

#### 4.3.7 Operational posture

Operationally, `PostgreSQL (Fabric.Data)` is supervised through named runbooks, corridor dashboards, and moderation-ready evidence packs. Operators, architects, and auditors use the module to verify that `ProofRevocation` remains within the drift, timing, or governance boundaries declared by the track.


## 5. Cross-Module Flows

### 5.1 Flow 1 - Intake to sealed evidence

| Step | Module | Action | Evidence |
|---|---|---|---|
| 1 | KoreChain | Intake the governing event | signed request or identifier |
| 2 | KoreChain.Validators | Validate policy and scope | countersigned review note |
| 3 | PostgreSQL (Fabric.Data) | Seal or publish the reviewed result | durable evidence envelope |

### 5.2 Flow 2 - Drift, exception, or incident

| Step | Module | Action | Evidence |
|---|---|---|---|
| 1 | KoreChain | Detect off-nominal posture | metric, identifier, or state code |
| 2 | PostgreSQL (Fabric.Data) | Escalate through the doctrinal lane | escalation or incident note |
| 3 | Board or reviewer lane | Close with attributable decision | signed closing record |

### 5.3 Flow 3 - Audit and re-attestation

| Step | Module | Action | Evidence |
|---|---|---|---|
| 1 | Faculty / operator lane | Gather track evidence | runbook or case bundle |
| 2 | Review lane | Compare against pillar and regulation | moderation worksheet |
| 3 | Auditor or Board lane | Ratify, reject, or renew | signed attestation |

## 6. Regulatory and Standards Anchors

1. ISO 20022 — asset tokenisation messaging matters because the Kore Nation interprets it as a sovereign obligation on double anchor & proofs evidence, control, and review quality.
2. Basel Committee — cryptoasset prudential treatment matters because the track maps it to a specific evidence, control, or review obligation inside the named modules.
3. NIST SP 800-107 (hash function security recommendations) matters because the track maps it to a specific evidence, control, or review obligation inside the named modules.
4. RFC 6962 (Certificate Transparency, Merkle tree patterns) matters because the track maps it to a specific evidence, control, or review obligation inside the named modules.
5. ISO/IEC 27037 (digital evidence handling) matters because the track maps it to a specific evidence, control, or review obligation inside the named modules.

## 7. Concept Catalogue

### 7.1 `DoubleAnchorReceipt`

Pair (DB write, chain anchor) emitted atomically. In course doctrine, the concept is always read against the modules `KoreChain` and the pillar 'Atomic double-anchor — DB write and chain anchor as one receipt.'.

### 7.2 `MerkleRoot`

Committed root over a block of sovereign events. In course doctrine, the concept is always read against the modules `KoreChain.Validators` and the pillar 'Merkle root construction and witness retention.'.

### 7.3 `InclusionProof`

Merkle path proving membership of a leaf in a root. In course doctrine, the concept is always read against the modules `PostgreSQL (Fabric.Data)` and the pillar 'Inclusion/exclusion proof production and verification.'.

### 7.4 `ExclusionProof`

Proof that a claimed leaf is not in a committed root. In course doctrine, the concept is always read against the modules `KoreChain` and the pillar 'Proof retention, rotation, and revocation.'.

### 7.5 `ProofRetentionPolicy`

Retention schedule for proof artefacts per asset class. In course doctrine, the concept is always read against the modules `KoreChain.Validators` and the pillar 'Cross-ledger reconciliation with cryptographic witness.'.

### 7.6 `ProofRevocation`

Documented revocation of a previously published proof. In course doctrine, the concept is always read against the modules `PostgreSQL (Fabric.Data)` and the pillar 'Audit-chain integrity under institutional review.'.

### 7.7 `AnchorCompactor`

Periodic compaction of anchor artefacts into audit bundles. In course doctrine, the concept is always read against the modules `KoreChain` and the pillar 'Atomic double-anchor — DB write and chain anchor as one receipt.'.

### 7.8 `ChainWitness`

Independent observer co-signing external anchor confirmations. In course doctrine, the concept is always read against the modules `KoreChain.Validators` and the pillar 'Merkle root construction and witness retention.'.

### 7.9 `HashChainLedger`

SHA-256 forward-chained audit log. In course doctrine, the concept is always read against the modules `PostgreSQL (Fabric.Data)` and the pillar 'Inclusion/exclusion proof production and verification.'.

### 7.10 `RootCommitSchedule`

Cadence at which roots are committed and externally anchored. In course doctrine, the concept is always read against the modules `KoreChain` and the pillar 'Proof retention, rotation, and revocation.'.

### 7.11 `DisputeResolutionPack`

Evidence bundle for cryptographic dispute resolution. In course doctrine, the concept is always read against the modules `KoreChain.Validators` and the pillar 'Cross-ledger reconciliation with cryptographic witness.'.

### 7.12 `ProofPortal`

Public-facing API emitting proofs with rate-limit and entitlement. In course doctrine, the concept is always read against the modules `PostgreSQL (Fabric.Data)` and the pillar 'Audit-chain integrity under institutional review.'.

### 7.13 `AuditBundleEnvelope`

Signed audit bundle with proof metadata and scope. In course doctrine, the concept is always read against the modules `KoreChain` and the pillar 'Atomic double-anchor — DB write and chain anchor as one receipt.'.

### 7.14 `ForensicReplayKit`

Tool reproducing a proof from raw ledger data. In course doctrine, the concept is always read against the modules `KoreChain.Validators` and the pillar 'Merkle root construction and witness retention.'.

### 7.15 `WitnessLedger`

Ledger of external anchor confirmations with independent signers. In course doctrine, the concept is always read against the modules `PostgreSQL (Fabric.Data)` and the pillar 'Inclusion/exclusion proof production and verification.'.

## 8. Worked Exemplars

### 8.1 Worked Exemplar 1

Scenario: the candidate is given a live-shaped double anchor & proofs event involving `DoubleAnchorReceipt` and a governance or control question tied to `MerkleRoot`.

Actors: named operators, reviewers, and governance holders from `KoreChain`.

Pre-conditions: corridor entitlement is valid, the relevant evidence bundle exists, and the event is still within the doctrinal time or drift boundary.

Narrative: the exemplar walks step by step through intake, verification, control decision, evidence sealing, and the final moderation or escalation outcome. Expected outputs include attributable state, audit-ready identifiers, and a clear record of who acted and why. Failure branches show what happens when evidence is stale, unsigned, or route-conflicted.

Evidentiary artefacts: signed extracts, countersigned notes, identifiers, and the final review envelope preserved for the Board of Examiners.

### 8.2 Worked Exemplar 2

Scenario: the candidate is given a live-shaped double anchor & proofs event involving `MerkleRoot` and a governance or control question tied to `InclusionProof`.

Actors: named operators, reviewers, and governance holders from `KoreChain.Validators`.

Pre-conditions: corridor entitlement is valid, the relevant evidence bundle exists, and the event is still within the doctrinal time or drift boundary.

Narrative: the exemplar walks step by step through intake, verification, control decision, evidence sealing, and the final moderation or escalation outcome. Expected outputs include attributable state, audit-ready identifiers, and a clear record of who acted and why. Failure branches show what happens when evidence is stale, unsigned, or route-conflicted.

Evidentiary artefacts: signed extracts, countersigned notes, identifiers, and the final review envelope preserved for the Board of Examiners.

### 8.3 Worked Exemplar 3

Scenario: the candidate is given a live-shaped double anchor & proofs event involving `InclusionProof` and a governance or control question tied to `ExclusionProof`.

Actors: named operators, reviewers, and governance holders from `PostgreSQL (Fabric.Data)`.

Pre-conditions: corridor entitlement is valid, the relevant evidence bundle exists, and the event is still within the doctrinal time or drift boundary.

Narrative: the exemplar walks step by step through intake, verification, control decision, evidence sealing, and the final moderation or escalation outcome. Expected outputs include attributable state, audit-ready identifiers, and a clear record of who acted and why. Failure branches show what happens when evidence is stale, unsigned, or route-conflicted.

Evidentiary artefacts: signed extracts, countersigned notes, identifiers, and the final review envelope preserved for the Board of Examiners.

### 8.4 Worked Exemplar 4

Scenario: the candidate is given a live-shaped double anchor & proofs event involving `ExclusionProof` and a governance or control question tied to `ProofRetentionPolicy`.

Actors: named operators, reviewers, and governance holders from `KoreChain`.

Pre-conditions: corridor entitlement is valid, the relevant evidence bundle exists, and the event is still within the doctrinal time or drift boundary.

Narrative: the exemplar walks step by step through intake, verification, control decision, evidence sealing, and the final moderation or escalation outcome. Expected outputs include attributable state, audit-ready identifiers, and a clear record of who acted and why. Failure branches show what happens when evidence is stale, unsigned, or route-conflicted.

Evidentiary artefacts: signed extracts, countersigned notes, identifiers, and the final review envelope preserved for the Board of Examiners.

### 8.5 Worked Exemplar 5

Scenario: the candidate is given a live-shaped double anchor & proofs event involving `ProofRetentionPolicy` and a governance or control question tied to `ProofRevocation`.

Actors: named operators, reviewers, and governance holders from `KoreChain.Validators`.

Pre-conditions: corridor entitlement is valid, the relevant evidence bundle exists, and the event is still within the doctrinal time or drift boundary.

Narrative: the exemplar walks step by step through intake, verification, control decision, evidence sealing, and the final moderation or escalation outcome. Expected outputs include attributable state, audit-ready identifiers, and a clear record of who acted and why. Failure branches show what happens when evidence is stale, unsigned, or route-conflicted.

Evidentiary artefacts: signed extracts, countersigned notes, identifiers, and the final review envelope preserved for the Board of Examiners.

## 9. Common Pitfalls and Corrective Doctrine

1. Pitfall: treating `DoubleAnchorReceipt` as self-explanatory. Sovereign cost: hidden ambiguity reaches production or moderation. Corrective doctrine: force the candidate to tie the concept back to a named module, actor, and evidence surface.
2. Pitfall: mishandling `MerkleRoot`. Sovereign cost: governance, timing, or control drift. Corrective doctrine: return to the named module, doctrinal pillar, and signed evidence pack before acting.
3. Pitfall: mishandling `InclusionProof`. Sovereign cost: governance, timing, or control drift. Corrective doctrine: return to the named module, doctrinal pillar, and signed evidence pack before acting.
4. Pitfall: mishandling `ExclusionProof`. Sovereign cost: governance, timing, or control drift. Corrective doctrine: return to the named module, doctrinal pillar, and signed evidence pack before acting.
5. Pitfall: mishandling `ProofRetentionPolicy`. Sovereign cost: governance, timing, or control drift. Corrective doctrine: return to the named module, doctrinal pillar, and signed evidence pack before acting.
6. Pitfall: mishandling `ProofRevocation`. Sovereign cost: governance, timing, or control drift. Corrective doctrine: return to the named module, doctrinal pillar, and signed evidence pack before acting.
7. Pitfall: mishandling `AnchorCompactor`. Sovereign cost: governance, timing, or control drift. Corrective doctrine: return to the named module, doctrinal pillar, and signed evidence pack before acting.
8. Pitfall: mishandling `ChainWitness`. Sovereign cost: governance, timing, or control drift. Corrective doctrine: return to the named module, doctrinal pillar, and signed evidence pack before acting.
9. Pitfall: mishandling `HashChainLedger`. Sovereign cost: governance, timing, or control drift. Corrective doctrine: return to the named module, doctrinal pillar, and signed evidence pack before acting.
10. Pitfall: mishandling `RootCommitSchedule`. Sovereign cost: governance, timing, or control drift. Corrective doctrine: return to the named module, doctrinal pillar, and signed evidence pack before acting.

## 10. Exam Preparation Map

Candidates should map the syllabus learning outcomes to three recurring tasks: naming real modules and concepts correctly, defending the doctrinal consequence of a control or evidence decision, and producing a sealed evidence bundle that a moderator or sovereign auditor can read without reconstruction.

## 11. Reading List

1. docs/whitepapers/korechain-certification.md
2. docs/whitepapers/build/courses/curriculum.py
3. ISO 20022 — asset tokenisation messaging
4. Basel Committee — cryptoasset prudential treatment
5. NIST SP 800-107 (hash function security recommendations)
6. RFC 6962 (Certificate Transparency, Merkle tree patterns)
7. ISO/IEC 27037 (digital evidence handling)
8. KoreChain doctrine and production operating notes
9. KoreChain.Validators doctrine and production operating notes
10. PostgreSQL (Fabric.Data) doctrine and production operating notes
11. DoubleAnchorReceipt handling standard
12. MerkleRoot handling standard
13. InclusionProof handling standard
14. ExclusionProof handling standard
15. ProofRetentionPolicy handling standard
16. ProofRevocation handling standard
17. AnchorCompactor handling standard
18. ChainWitness handling standard
19. HashChainLedger handling standard
20. RootCommitSchedule handling standard
21. DisputeResolutionPack handling standard
22. ProofPortal handling standard
23. AuditBundleEnvelope handling standard
24. ForensicReplayKit handling standard
25. WitnessLedger handling standard

## 12. Closing Statement

The Double Anchor & Proofs handbook exists to keep the credential anchored to live subsystem and governance reality. The candidate who masters it can explain what the named modules do, what the named concepts mean, and why sovereign review would accept or reject a given action or evidence pack.
