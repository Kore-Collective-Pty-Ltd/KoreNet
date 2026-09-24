# KoreChain-DLT — Double Anchor & Proofs — Engineer (KN-E-DLT-DAP) — Student Handbook

## 1. Abstract

This student handbook is the sovereign institutional textbook for the KoreChain-DLT Double Anchor & Proofs Engineer credential (`KN-E-DLT-DAP`). It is authored from the production codebase and sovereign operating doctrine of the Kore Nation. The handbook carries candidates from prerequisite literacy to doctrinal and practical competence at the Engineer tier.

The handbook covers the anchor modules — KoreChain, KoreChain.Validators, PostgreSQL (Fabric.Data) — and the sovereign doctrine that binds them. Every concept is anchored to a named subsystem; every claim is referenced to production code or a sovereign standard. The handbook is the examiner's marking reference and the candidate's study text throughout the programme.

The handbook is part of the six-artefact credential pack: `01-syllabus.md`, `02-handbook.md` (this document), `03-lab-runbook.md`, `04-mock-exam.md`, `05-case-scenarios.md`, and `06-instructor-guide.md`. All six artefacts together form the credential pack.

The handbook adopts sovereign institutional prose: third-person, formal present tense, British English. Commands appear in fenced code blocks; state machines and role matrices appear as tables; doctrinal statements appear as numbered lists.

## 2. Sovereign Pillars

1. Atomic double-anchor — DB write and chain anchor as one receipt.
2. Merkle root construction and witness retention.
3. Inclusion/exclusion proof production and verification.
4. Proof retention, rotation, and revocation.
5. Evidence must survive Board, regulator, and sovereign-auditor scrutiny.
6. Audit-chain integrity under institutional review.

## 3. Doctrinal Context

### 3.1 Why the handbook is authored

The Kore Nation operates the Double Anchor & Proofs corridor as a sovereign instrument — not a commercial offering, not an experiment, but a fiduciary instrument of sovereign settlement. The sovereign posture requires that operators understand, doctrinally, what they do when they act on this corridor: not merely which commands they execute, but what sovereign obligations those commands discharge.

The handbook exists to inculcate that doctrinal understanding. The Board of Examiners marks candidates against it; faculty calibrate rubric against it; regulators observe its fidelity to the production codebase. No deviation from the handbook's doctrine is acceptable in examination or in production.

### 3.2 The Double Anchor & Proofs track

The Double Anchor & Proofs track: *Anchor sovereign state to two independent ledgers and prove inclusion.*

Its anchor modules are KoreChain, KoreChain.Validators, PostgreSQL (Fabric.Data). Its governing concepts include `DoubleAnchorReceipt`, `MerkleRoot`, `InclusionProof`, `ExclusionProof`, `ProofRetentionPolicy`, `ProofRevocation` and related production surfaces. Its regulatory anchors are: ISO 20022 — asset tokenisation messaging; Basel Committee — cryptoasset prudential treatment; NIST SP 800-107 (hash function security recommendations); RFC 6962 (Certificate Transparency, Merkle tree patterns); ISO/IEC 27037 (digital evidence handling).

The track is one of the five KoreChain-DLT tracks in the KoreChain-DLT programme. Each track has its own credential ladder (`associate`, `practitioner`, `engineer`, `architect`, `sovereign-auditor`); the Engineer tier is one step in that ladder.

### 3.3 Failure modes guarded against

The handbook is structured in part defensively — organised around the failure modes the Kore Nation guards against in this track:

- **DoubleAnchorReceipt mishandling.** Pair (DB write, chain anchor) emitted atomically. Incorrect handling produces evidence gaps that survive as Board findings.
- **MerkleRoot mishandling.** Committed root over a block of sovereign events. Incorrect handling produces evidence gaps that survive as Board findings.
- **InclusionProof mishandling.** Merkle path proving membership of a leaf in a root. Incorrect handling produces evidence gaps that survive as Board findings.
- **ExclusionProof mishandling.** Proof that a claimed leaf is not in a committed root. Incorrect handling produces evidence gaps that survive as Board findings.
- **ProofRetentionPolicy mishandling.** Retention schedule for proof artefacts per asset class. Incorrect handling produces evidence gaps that survive as Board findings.
- **ProofRevocation mishandling.** Documented revocation of a previously published proof. Incorrect handling produces evidence gaps that survive as Board findings.

Each failure mode has a defending discipline; each discipline has a named subsystem; each subsystem is covered in the module deep-dives below.

### 3.4 Regulatory posture

The track is anchored to the following sovereign standards:

1. ISO 20022 — asset tokenisation messaging
2. Basel Committee — cryptoasset prudential treatment
3. NIST SP 800-107 (hash function security recommendations)
4. RFC 6962 (Certificate Transparency, Merkle tree patterns)
5. ISO/IEC 27037 (digital evidence handling)

The Engineer tier requires familiarity with all anchors; higher tiers require the ability to defend compliance posture in writing or viva. No operation on this corridor is exempt from the regulatory framework.

## 4. Module Deep-Dives

### 4.1 KoreChain

#### 4.1.1 Purpose and charter

`KoreChain` is the sovereign control surface within the Double Anchor & Proofs track responsible for pair (DB write, chain anchor) emitted atomically.  Its charter is to make `DoubleAnchorReceipt` and related corridor evidence attributable, reviewable, and governable within the posture:

> "Atomic double-anchor — DB write and chain anchor as one receipt."

Every production action on `KoreChain` is LICK-signed, timestamped, and anchored on KoreChain within the sovereign evidence SLO (90 seconds for write operations; 300 seconds for batch compactions). No operation completes without an anchor reference except under a documented sovereign compaction-lag waiver.

#### 4.1.2 Subsystems and named components

- **MerkleRoot service surface.** Committed root over a block of sovereign events.
- **InclusionProof service surface.** Merkle path proving membership of a leaf in a root.
- **ExclusionProof service surface.** Proof that a claimed leaf is not in a committed root.
- **ProofRetentionPolicy service surface.** Retention schedule for proof artefacts per asset class.
- **ProofRevocation service surface.** Documented revocation of a previously published proof.
- **AnchorCompactor service surface.** Periodic compaction of anchor artefacts into audit bundles.

#### 4.1.3 Canonical data model

| Field | Type | Meaning | Retention |
|---|---|---|---|
| `korechain_id` | UUIDv4 PK | Primary identifier | 7 years |
| `corridor_ref` | varchar(64) | Corridor or routing reference | 7 years |
| `persona_ref` | varchar(128) | Responsible persona handle | 7 years |
| `state_code` | smallint | Canonical state ordinal | 7 years |
| `evidence_ref` | varchar(256) | Signed artefact or witness record pointer | 7 years |
| `anchor_tx_id` | varchar(128) | KoreChain anchor transaction reference | 7 years |
| `anchor_pending` | boolean | True if anchor SLO not yet met | 7 years |
| `recorded_at` | timestamptz | Timestamp of capture or state change | 7 years |

#### 4.1.4 Sovereign API surfaces

- `GET /v1/double-anchor-proofs/korechain/status`
- `GET /v1/double-anchor-proofs/korechain/evidence/{id}`
- `POST /v1/double-anchor-proofs/korechain/review`
- `POST /v1/double-anchor-proofs/korechain/attest`
- `POST /v1/double-anchor-proofs/korechain/anchor`

All endpoints require a valid LICK-signed `Authorization` header and an `X-Kore-Corridor` header matching the caller's entitlement scope. Requests lacking either header are refused with HTTP 401 and a Sentinel `CASE_OPEN`.

#### 4.1.5 `MerkleRoot` in context

`MerkleRoot` represents: *Committed root over a block of sovereign events.*

Within `KoreChain`, `MerkleRoot` makes the track's evidence and control surfaces reviewable during a Board or regulator inspection. At the Engineer tier, candidates must be able to:

1. Locate a `MerkleRoot` record in the sovereign audit trail within three minutes of a panel request.
2. Explain which doctrinal pillar the record satisfies.
3. Defend the evidence provenance without reference to a colleague or external notes.

#### 4.1.6 `InclusionProof` as governance surface

`InclusionProof` represents: *Merkle path proving membership of a leaf in a root.*

At the Engineer tier the candidate recognises `InclusionProof` when it appears in a viva scenario and can describe its relationship to the broader Double Anchor & Proofs governance surface, including the naming of the relevant module, the state code, and the doctrinal pillar.


### 4.2 KoreChain.Validators

#### 4.2.1 Purpose and charter

`KoreChain.Validators` is the sovereign control surface within the Double Anchor & Proofs track responsible for committed root over a block of sovereign events.  Its charter is to make `MerkleRoot` and related corridor evidence attributable, reviewable, and governable within the posture:

> "Merkle root construction and witness retention."

Every production action on `KoreChain.Validators` is LICK-signed, timestamped, and anchored on KoreChain within the sovereign evidence SLO (90 seconds for write operations; 300 seconds for batch compactions). No operation completes without an anchor reference except under a documented sovereign compaction-lag waiver.

#### 4.2.2 Subsystems and named components

- **InclusionProof service surface.** Merkle path proving membership of a leaf in a root.
- **ExclusionProof service surface.** Proof that a claimed leaf is not in a committed root.
- **ProofRetentionPolicy service surface.** Retention schedule for proof artefacts per asset class.
- **ProofRevocation service surface.** Documented revocation of a previously published proof.
- **AnchorCompactor service surface.** Periodic compaction of anchor artefacts into audit bundles.
- **ChainWitness service surface.** Independent observer co-signing external anchor confirmations.

#### 4.2.3 Canonical data model

| Field | Type | Meaning | Retention |
|---|---|---|---|
| `korechain_vali_id` | UUIDv4 PK | Primary identifier | 7 years |
| `corridor_ref` | varchar(64) | Corridor or routing reference | 7 years |
| `persona_ref` | varchar(128) | Responsible persona handle | 7 years |
| `state_code` | smallint | Canonical state ordinal | 7 years |
| `evidence_ref` | varchar(256) | Signed artefact or witness record pointer | 7 years |
| `anchor_tx_id` | varchar(128) | KoreChain anchor transaction reference | 7 years |
| `anchor_pending` | boolean | True if anchor SLO not yet met | 7 years |
| `recorded_at` | timestamptz | Timestamp of capture or state change | 7 years |

#### 4.2.4 Sovereign API surfaces

- `GET /v1/double-anchor-proofs/korechain_validators/status`
- `GET /v1/double-anchor-proofs/korechain_validators/evidence/{id}`
- `POST /v1/double-anchor-proofs/korechain_validators/review`
- `POST /v1/double-anchor-proofs/korechain_validators/attest`
- `POST /v1/double-anchor-proofs/korechain_validators/anchor`

All endpoints require a valid LICK-signed `Authorization` header and an `X-Kore-Corridor` header matching the caller's entitlement scope. Requests lacking either header are refused with HTTP 401 and a Sentinel `CASE_OPEN`.

#### 4.2.5 `InclusionProof` in context

`InclusionProof` represents: *Merkle path proving membership of a leaf in a root.*

Within `KoreChain.Validators`, `InclusionProof` makes the track's evidence and control surfaces reviewable during a Board or regulator inspection. At the Engineer tier, candidates must be able to:

1. Locate a `InclusionProof` record in the sovereign audit trail within three minutes of a panel request.
2. Explain which doctrinal pillar the record satisfies.
3. Defend the evidence provenance without reference to a colleague or external notes.

#### 4.2.6 `ExclusionProof` as governance surface

`ExclusionProof` represents: *Proof that a claimed leaf is not in a committed root.*

At the Engineer tier the candidate recognises `ExclusionProof` when it appears in a viva scenario and can describe its relationship to the broader Double Anchor & Proofs governance surface, including the naming of the relevant module, the state code, and the doctrinal pillar.


### 4.3 PostgreSQL (Fabric.Data)

#### 4.3.1 Purpose and charter

`PostgreSQL (Fabric.Data)` is the sovereign control surface within the Double Anchor & Proofs track responsible for merkle path proving membership of a leaf in a root.  Its charter is to make `InclusionProof` and related corridor evidence attributable, reviewable, and governable within the posture:

> "Inclusion/exclusion proof production and verification."

Every production action on `PostgreSQL (Fabric.Data)` is LICK-signed, timestamped, and anchored on KoreChain within the sovereign evidence SLO (90 seconds for write operations; 300 seconds for batch compactions). No operation completes without an anchor reference except under a documented sovereign compaction-lag waiver.

#### 4.3.2 Subsystems and named components

- **ExclusionProof service surface.** Proof that a claimed leaf is not in a committed root.
- **ProofRetentionPolicy service surface.** Retention schedule for proof artefacts per asset class.
- **ProofRevocation service surface.** Documented revocation of a previously published proof.
- **AnchorCompactor service surface.** Periodic compaction of anchor artefacts into audit bundles.
- **ChainWitness service surface.** Independent observer co-signing external anchor confirmations.
- **HashChainLedger service surface.** SHA-256 forward-chained audit log.

#### 4.3.3 Canonical data model

| Field | Type | Meaning | Retention |
|---|---|---|---|
| `postgresql_fab_id` | UUIDv4 PK | Primary identifier | 7 years |
| `corridor_ref` | varchar(64) | Corridor or routing reference | 7 years |
| `persona_ref` | varchar(128) | Responsible persona handle | 7 years |
| `state_code` | smallint | Canonical state ordinal | 7 years |
| `evidence_ref` | varchar(256) | Signed artefact or witness record pointer | 7 years |
| `anchor_tx_id` | varchar(128) | KoreChain anchor transaction reference | 7 years |
| `anchor_pending` | boolean | True if anchor SLO not yet met | 7 years |
| `recorded_at` | timestamptz | Timestamp of capture or state change | 7 years |

#### 4.3.4 Sovereign API surfaces

- `GET /v1/double-anchor-proofs/postgresql_fabric_data/status`
- `GET /v1/double-anchor-proofs/postgresql_fabric_data/evidence/{id}`
- `POST /v1/double-anchor-proofs/postgresql_fabric_data/review`
- `POST /v1/double-anchor-proofs/postgresql_fabric_data/attest`
- `POST /v1/double-anchor-proofs/postgresql_fabric_data/anchor`

All endpoints require a valid LICK-signed `Authorization` header and an `X-Kore-Corridor` header matching the caller's entitlement scope. Requests lacking either header are refused with HTTP 401 and a Sentinel `CASE_OPEN`.

#### 4.3.5 `ExclusionProof` in context

`ExclusionProof` represents: *Proof that a claimed leaf is not in a committed root.*

Within `PostgreSQL (Fabric.Data)`, `ExclusionProof` makes the track's evidence and control surfaces reviewable during a Board or regulator inspection. At the Engineer tier, candidates must be able to:

1. Locate a `ExclusionProof` record in the sovereign audit trail within three minutes of a panel request.
2. Explain which doctrinal pillar the record satisfies.
3. Defend the evidence provenance without reference to a colleague or external notes.

#### 4.3.6 `ProofRetentionPolicy` as governance surface

`ProofRetentionPolicy` represents: *Retention schedule for proof artefacts per asset class.*

At the Engineer tier the candidate recognises `ProofRetentionPolicy` when it appears in a viva scenario and can describe its relationship to the broader Double Anchor & Proofs governance surface, including the naming of the relevant module, the state code, and the doctrinal pillar.



## 5. Concept Dictionary

### 5.1 `DoubleAnchorReceipt`

**Definition.** Pair (DB write, chain anchor) emitted atomically.

**Doctrinal anchor.** `DoubleAnchorReceipt` satisfies the pillar *'Atomic double-anchor — DB write and chain anchor as one receipt.'*.  At the Engineer tier the candidate analyses the sovereign meaning of this concept, locates it in `KoreChain`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `DoubleAnchorReceipt` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `DoubleAnchorReceipt` with `MerkleRoot` because both appear in `KoreChain`. They are distinct: `DoubleAnchorReceipt` is pair (DB write, chain anchor) emitted atomically while `MerkleRoot` is committed root over a block of sovereign events.


### 5.2 `MerkleRoot`

**Definition.** Committed root over a block of sovereign events.

**Doctrinal anchor.** `MerkleRoot` satisfies the pillar *'Merkle root construction and witness retention.'*.  At the Engineer tier the candidate analyses the sovereign meaning of this concept, locates it in `KoreChain.Validators`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `MerkleRoot` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `MerkleRoot` with `InclusionProof` because both appear in `KoreChain.Validators`. They are distinct: `MerkleRoot` is committed root over a block of sovereign events while `InclusionProof` is merkle path proving membership of a leaf in a root.


### 5.3 `InclusionProof`

**Definition.** Merkle path proving membership of a leaf in a root.

**Doctrinal anchor.** `InclusionProof` satisfies the pillar *'Inclusion/exclusion proof production and verification.'*.  At the Engineer tier the candidate analyses the sovereign meaning of this concept, locates it in `PostgreSQL (Fabric.Data)`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `InclusionProof` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `InclusionProof` with `ExclusionProof` because both appear in `PostgreSQL (Fabric.Data)`. They are distinct: `InclusionProof` is merkle path proving membership of a leaf in a root while `ExclusionProof` is proof that a claimed leaf is not in a committed root.


### 5.4 `ExclusionProof`

**Definition.** Proof that a claimed leaf is not in a committed root.

**Doctrinal anchor.** `ExclusionProof` satisfies the pillar *'Inclusion/exclusion proof production and verification.'*.  At the Engineer tier the candidate analyses the sovereign meaning of this concept, locates it in `KoreChain`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `ExclusionProof` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `ExclusionProof` with `ProofRetentionPolicy` because both appear in `KoreChain`. They are distinct: `ExclusionProof` is proof that a claimed leaf is not in a committed root while `ProofRetentionPolicy` is retention schedule for proof artefacts per asset class.


### 5.5 `ProofRetentionPolicy`

**Definition.** Retention schedule for proof artefacts per asset class.

**Doctrinal anchor.** `ProofRetentionPolicy` satisfies the pillar *'Proof retention, rotation, and revocation.'*.  At the Engineer tier the candidate analyses the sovereign meaning of this concept, locates it in `KoreChain.Validators`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `ProofRetentionPolicy` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `ProofRetentionPolicy` with `ProofRevocation` because both appear in `KoreChain.Validators`. They are distinct: `ProofRetentionPolicy` is retention schedule for proof artefacts per asset class while `ProofRevocation` is documented revocation of a previously published proof.


### 5.6 `ProofRevocation`

**Definition.** Documented revocation of a previously published proof.

**Doctrinal anchor.** `ProofRevocation` satisfies the pillar *'Audit-chain integrity under institutional review.'*.  At the Engineer tier the candidate analyses the sovereign meaning of this concept, locates it in `PostgreSQL (Fabric.Data)`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `ProofRevocation` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `ProofRevocation` with `AnchorCompactor` because both appear in `PostgreSQL (Fabric.Data)`. They are distinct: `ProofRevocation` is documented revocation of a previously published proof while `AnchorCompactor` is periodic compaction of anchor artefacts into audit bundles.


### 5.7 `AnchorCompactor`

**Definition.** Periodic compaction of anchor artefacts into audit bundles.

**Doctrinal anchor.** `AnchorCompactor` satisfies the pillar *'Evidence must survive Board, regulator, and sovereign-auditor scrutiny.'*.  At the Engineer tier the candidate analyses the sovereign meaning of this concept, locates it in `KoreChain`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `AnchorCompactor` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `AnchorCompactor` with `ChainWitness` because both appear in `KoreChain`. They are distinct: `AnchorCompactor` is periodic compaction of anchor artefacts into audit bundles while `ChainWitness` is independent observer co-signing external anchor confirmations..


### 5.8 `ChainWitness`

**Definition.** Independent observer co-signing external anchor confirmations.

**Doctrinal anchor.** `ChainWitness` satisfies the pillar *'Merkle root construction and witness retention.'*.  At the Engineer tier the candidate analyses the sovereign meaning of this concept, locates it in `KoreChain.Validators`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `ChainWitness` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `ChainWitness` with `HashChainLedger` because both appear in `KoreChain.Validators`. They are distinct: `ChainWitness` is independent observer co-signing external anchor confirmations while `HashChainLedger` is SHA-256 forward-chained audit log.


### 5.9 `HashChainLedger`

**Definition.** SHA-256 forward-chained audit log.

**Doctrinal anchor.** `HashChainLedger` satisfies the pillar *'Audit-chain integrity under institutional review.'*.  At the Engineer tier the candidate analyses the sovereign meaning of this concept, locates it in `PostgreSQL (Fabric.Data)`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `HashChainLedger` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `HashChainLedger` with `RootCommitSchedule` because both appear in `PostgreSQL (Fabric.Data)`. They are distinct: `HashChainLedger` is SHA-256 forward-chained audit log while `RootCommitSchedule` is cadence at which roots are committed and externally anchored.


### 5.10 `RootCommitSchedule`

**Definition.** Cadence at which roots are committed and externally anchored.

**Doctrinal anchor.** `RootCommitSchedule` satisfies the pillar *'Merkle root construction and witness retention.'*.  At the Engineer tier the candidate analyses the sovereign meaning of this concept, locates it in `KoreChain`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `RootCommitSchedule` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `RootCommitSchedule` with `DisputeResolutionPack` because both appear in `KoreChain`. They are distinct: `RootCommitSchedule` is cadence at which roots are committed and externally anchored while `DisputeResolutionPack` is evidence bundle for cryptographic dispute resolution..


### 5.11 `DisputeResolutionPack`

**Definition.** Evidence bundle for cryptographic dispute resolution.

**Doctrinal anchor.** `DisputeResolutionPack` satisfies the pillar *'Evidence must survive Board, regulator, and sovereign-auditor scrutiny.'*.  At the Engineer tier the candidate analyses the sovereign meaning of this concept, locates it in `KoreChain.Validators`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `DisputeResolutionPack` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `DisputeResolutionPack` with `ProofPortal` because both appear in `KoreChain.Validators`. They are distinct: `DisputeResolutionPack` is evidence bundle for cryptographic dispute resolution while `ProofPortal` is public-facing API emitting proofs with rate-limit and entitlement..


### 5.12 `ProofPortal`

**Definition.** Public-facing API emitting proofs with rate-limit and entitlement.

**Doctrinal anchor.** `ProofPortal` satisfies the pillar *'Audit-chain integrity under institutional review.'*.  At the Engineer tier the candidate analyses the sovereign meaning of this concept, locates it in `PostgreSQL (Fabric.Data)`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `ProofPortal` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `ProofPortal` with `AuditBundleEnvelope` because both appear in `PostgreSQL (Fabric.Data)`. They are distinct: `ProofPortal` is public-facing API emitting proofs with rate-limit and entitlement while `AuditBundleEnvelope` is signed audit bundle with proof metadata and scope..



## 6. Regulatory Framework

### 6.1 ISO 20022 — asset tokenisation messaging

The Kore Nation is obligated under *ISO 20022 — asset tokenisation messaging* to maintain sovereign evidence of every operation performed within the Double Anchor & Proofs corridor. At the Engineer tier, candidates must know which operations require evidence under this standard, what form that evidence must take, and how long it must be retained.

The practical implication for `KoreChain` operators is that every state transition must produce a signed record satisfying this anchor's requirements before it is considered sovereign evidence. A record with `anchor_pending=true` beyond the SLO triggers automatic escalation to `CASE_ELEVATED`.


### 6.2 Basel Committee — cryptoasset prudential treatment

The Kore Nation is obligated under *Basel Committee — cryptoasset prudential treatment* to maintain sovereign evidence of every operation performed within the Double Anchor & Proofs corridor. At the Engineer tier, candidates must know which operations require evidence under this standard, what form that evidence must take, and how long it must be retained.

The practical implication for `KoreChain.Validators` operators is that every state transition must produce a signed record satisfying this anchor's requirements before it is considered sovereign evidence. A record with `anchor_pending=true` beyond the SLO triggers automatic escalation to `CASE_ELEVATED`.


### 6.3 NIST SP 800-107 (hash function security recommendations)

The Kore Nation is obligated under *NIST SP 800-107 (hash function security recommendations)* to maintain sovereign evidence of every operation performed within the Double Anchor & Proofs corridor. At the Engineer tier, candidates must know which operations require evidence under this standard, what form that evidence must take, and how long it must be retained.

The practical implication for `PostgreSQL (Fabric.Data)` operators is that every state transition must produce a signed record satisfying this anchor's requirements before it is considered sovereign evidence. A record with `anchor_pending=true` beyond the SLO triggers automatic escalation to `CASE_ELEVATED`.


### 6.4 RFC 6962 (Certificate Transparency, Merkle tree patterns)

The Kore Nation is obligated under *RFC 6962 (Certificate Transparency, Merkle tree patterns)* to maintain sovereign evidence of every operation performed within the Double Anchor & Proofs corridor. At the Engineer tier, candidates must know which operations require evidence under this standard, what form that evidence must take, and how long it must be retained.

The practical implication for `KoreChain` operators is that every state transition must produce a signed record satisfying this anchor's requirements before it is considered sovereign evidence. A record with `anchor_pending=true` beyond the SLO triggers automatic escalation to `CASE_ELEVATED`.


### 6.5 ISO/IEC 27037 (digital evidence handling)

The Kore Nation is obligated under *ISO/IEC 27037 (digital evidence handling)* to maintain sovereign evidence of every operation performed within the Double Anchor & Proofs corridor. At the Engineer tier, candidates must know which operations require evidence under this standard, what form that evidence must take, and how long it must be retained.

The practical implication for `KoreChain.Validators` operators is that every state transition must produce a signed record satisfying this anchor's requirements before it is considered sovereign evidence. A record with `anchor_pending=true` beyond the SLO triggers automatic escalation to `CASE_ELEVATED`.



## 7. Worked Exemplars

### 7.1 Normal-path exemplar

**Scenario.** A candidate submits a signed envelope to `KoreChain` requesting a `DoubleAnchorReceipt` operation within corridor `corridor:sandbox:double-anchor-proofs-e`.

**Observed path.**

1. Gateway validates the LICK signature; routes to `KoreChain`.
2. `KoreChain` validates the corridor entitlement against the persona handle.
3. The operation is accepted; a `DoubleAnchorReceipt` record is written with `state_code=1`.
4. A KoreChain anchor is submitted; `anchor_tx_id` is populated within 90 seconds.
5. The caller receives HTTP 201 with the record identifier and anchor reference.

**Doctrinal note.** `DoubleAnchorReceipt` (pair (DB write, chain anchor) emitted atomically.) produces an evidence record that survives Board, regulator, and sovereign-auditor scrutiny. If step 4 times out, the record remains at `state_code=1` with `anchor_pending=true` until the compaction job resolves it.

---

### 7.2 Failure-mode exemplar

**Scenario.** A candidate submits a `MerkleRoot` envelope to `KoreChain` but the corridor is not whitelisted for the persona.

**Observed path.**

1. Gateway validates the LICK signature (passes).
2. `KoreChain` validates corridor entitlement — fails; reason `corridor_not_whitelisted`.
3. HTTP 403 returned with reason body.
4. Sentinel opens `CASE_OPEN` on the persona.
5. The attempt is logged with `state_code=0` (REJECTED); no record written.

**Doctrinal note.** `MerkleRoot` (committed root over a block of sovereign events.) must never transit on an unapproved corridor. The fail-closed posture means the operation is refused, not deferred.

---

### 7.3 Recovery exemplar

**Scenario.** A `InclusionProof` record has been written but the KoreChain anchor transaction timed out after 300 seconds.

**Observed path.**

1. `PostgreSQL (Fabric.Data)` detects `anchor_pending=true` on the record during compaction.
2. The compaction job re-submits the anchor payload.
3. On success, `anchor_tx_id` is populated and `anchor_pending` cleared.
4. The compaction event is recorded in the audit log.
5. If re-submission fails three times, the record enters `anchor_failed` state; Sentinel opens `CASE_ELEVATED` for human review.

**Doctrinal note.** `InclusionProof` (merkle path proving membership of a leaf in a root.) must always reach an anchored state before it is considered sovereign evidence. A `anchor_failed` record is not acceptable as evidence until resolved by a Sovereign Auditor.

---

### 7.4 Cross-module interaction exemplar

**Scenario.** An operation requires `DoubleAnchorReceipt` in `KoreChain` and `MerkleRoot` in `PostgreSQL (Fabric.Data)` to complete atomically. `KoreChain` succeeds; `PostgreSQL (Fabric.Data)` fails.

**Observed path.**

1. `KoreChain` writes the `DoubleAnchorReceipt` record with `state_code=1`.
2. `PostgreSQL (Fabric.Data)` rejects the `MerkleRoot` operation with `reason=validation_gap`.
3. The composite operation enters `state_code=5` (STUCK).
4. A Sovereign Auditor is notified via `CASE_ELEVATED`.
5. The Auditor reviews both records, confirms the `KoreChain` operation is valid, and manually invokes the `SovereignIntervention` recovery path to unwind the stuck state.
6. Both records are updated to `state_code=3` (CANCELLED) with the Auditor's persona reference and the intervention anchor on KoreChain.

**Doctrinal note.** Cross-module atomicity is a sovereign obligation. A partially-completed operation is never acceptable as a completed operation, even if one leg was successful.


## 8. Assessment Architecture

| Surface | Weight | Notes |
|---|---:|---|
| Written examination | 35% | Closed-book sovereign written paper |
| Laboratory corridor assessment | 45% | Corridor, case, or workshop evaluation |
| Viva / case defence | 20% | Oral defence anchored to evidence and doctrine |

- Pass threshold: **70%** aggregate.
- Distinction threshold: **85%** aggregate.
- All mandatory evidence artefacts must be submitted before marking is finalised.
- Appeals: Academy Registrar within 10 working days of result issue.

### 8.1 Mandatory evidence artefacts

The following artefacts are mandatory before marking is finalised:

1. Signed extracts demonstrating `DoubleAnchorReceipt` and `MerkleRoot` handling.
2. Operational notes tied to `KoreChain` and `PostgreSQL (Fabric.Data)`.
3. A reviewed evidence bundle showing `InclusionProof` and `ExclusionProof` in context.
4. An attributable case note or runbook reference using `ProofRetentionPolicy` correctly.
5. Viva notes, rubric sheets, and any countersignatures required by the Board.

### 8.2 Re-attestation cadence

Holders complete abbreviated annual re-attestation and full renewal at month 24. Re-attestation requires: role history, recent evidence samples, no unresolved Honour breach, and confirmation the holder can still interpret the track's named subsystem and evidence surfaces without doctrinal drift. A holder who cannot pass re-attestation must surrender the credential and re-sit the full programme.


## 9. Engineer Competency Matrix

The following matrix maps each doctrinal pillar to the module that owns it, the concept that embodies it, and the assessment surface through which the candidate's competency is evaluated.

| Pillar | Owner Module | Primary Concept | Assessment Surface |
|---|---|---|---|
| Atomic double-anchor | KoreChain | `DoubleAnchorReceipt` | Written + Viva |
| Merkle root construction | KoreChain.Validators | `MerkleRoot` | Laboratory |
| Inclusion proof production | PostgreSQL (Fabric.Data) | `InclusionProof` | Written + Laboratory |
| Exclusion proof production | KoreChain | `ExclusionProof` | Written |
| Proof retention and rotation | KoreChain.Validators | `ProofRetentionPolicy` | Viva |
| Proof revocation | PostgreSQL (Fabric.Data) | `ProofRevocation` | Viva |
| Anchor compaction | KoreChain | `AnchorCompactor` | Laboratory |
| Witness co-signing | KoreChain.Validators | `ChainWitness` | Written |
| Hash-chain audit | PostgreSQL (Fabric.Data) | `HashChainLedger` | Laboratory |
| Root commit scheduling | KoreChain | `RootCommitSchedule` | Written |
| Dispute resolution | KoreChain.Validators | `DisputeResolutionPack` | Viva |
| Proof portal entitlement | PostgreSQL (Fabric.Data) | `ProofPortal` | Laboratory |
| Audit bundle enveloping | PostgreSQL (Fabric.Data) | `AuditBundleEnvelope` | Written |

### 9.1 Role-responsibility matrix

| Role | DoubleAnchorReceipt | MerkleRoot | InclusionProof | ExclusionProof | ProofRetentionPolicy |
|---|---|---|---|---|---|
| Engineer | Read/Write | Read/Write | Read/Write | Read | Read |
| Practitioner | Read | Read/Write | Read | Read | Read/Write |
| Sovereign Auditor | Read | Read | Read | Read | Read |
| Architect | Configure | Configure | Configure | Configure | Configure |
| Associate | Read | Read | Read | — | — |

### 9.2 SLO summary

| Operation | Normal SLO | Elevated SLO | Breach Response |
|---|---|---|---|
| DB write + chain anchor | 90 seconds | 300 seconds | `CASE_ELEVATED`, anchor queue flush |
| Batch compaction | 300 seconds | 900 seconds | `CASE_ELEVATED`, manual flush trigger |
| Proof retrieval | 2 seconds | 10 seconds | Circuit-breaker, failover read replica |
| Root commit | 15 minutes | 30 minutes | `CASE_ELEVATED`, validator alert |
| Dispute pack assembly | 4 hours | 24 hours | Sovereign Auditor escalation |


## 10. Operational Runbook Reference

### 10.1 Daily operator obligations

The following activities are performed daily by an Engineer on the Double Anchor & Proofs corridor:

1. Verify the anchor queue depth is below the warning threshold of 500 pending records.
2. Confirm the last successful `AnchorCompactor` run completed within the previous 24 hours.
3. Review any `anchor_pending=true` records older than 300 seconds; escalate if present.
4. Confirm the root commit schedule ran at the most recent 15-minute boundary; verify the `RootCommitSchedule` log entry.
5. Check the `ChainWitness` co-signature queue for any records awaiting witness sign-off beyond 60 minutes.
6. Scan the `HashChainLedger` tail for any broken SHA-256 chain link; initiate an integrity review if found.
7. Review open `CASE_ELEVATED` tickets in the Sentinel queue assigned to the Double Anchor corridor.

### 10.2 Proof retrieval procedure

```
# Step 1: Identify the proof reference from the originating record
SELECT evidence_ref, anchor_tx_id
FROM korechain_fabric
WHERE corridor_ref = 'corridor:prod:double-anchor-proofs'
  AND state_code = 1
  AND recorded_at >= NOW() - INTERVAL '24 hours'
ORDER BY recorded_at DESC
LIMIT 50;

# Step 2: Request inclusion proof from the Proof Portal
GET /v1/double-anchor-proofs/proof-portal/inclusion/{evidence_ref}
Authorization: LICK <signed_token>
X-Kore-Corridor: corridor:prod:double-anchor-proofs

# Step 3: Verify the Merkle path
POST /v1/double-anchor-proofs/korechain_validators/verify
{
  "root": "<merkle_root>",
  "leaf": "<evidence_ref>",
  "path": ["<sibling_1>", "<sibling_2>", ...],
  "index": <leaf_index>
}

# Step 4: Record the verification act in the audit log
POST /v1/double-anchor-proofs/korechain/attest
{
  "evidence_ref": "<evidence_ref>",
  "attestation": "inclusion_verified",
  "persona_ref": "<operator_handle>"
}
```

### 10.3 Anchor failure recovery procedure

```
# Step 1: Identify records with anchor_pending beyond SLO
SELECT korechain_id, evidence_ref, recorded_at
FROM korechain_fabric
WHERE anchor_pending = true
  AND recorded_at < NOW() - INTERVAL '300 seconds'
  AND corridor_ref = 'corridor:prod:double-anchor-proofs';

# Step 2: Re-submit anchor payload via the compaction endpoint
POST /v1/double-anchor-proofs/korechain/anchor
{
  "record_ids": ["<korechain_id_1>", "<korechain_id_2>"],
  "reason": "anchor_retry_slo_breach",
  "operator": "<persona_ref>"
}

# Step 3: Monitor anchor_pending status
SELECT korechain_id, anchor_tx_id, anchor_pending
FROM korechain_fabric
WHERE korechain_id IN ('<id_1>', '<id_2>')
ORDER BY recorded_at DESC;

# Step 4: If retry count exceeds 3, escalate
POST /v1/sentinel/case-elevated
{
  "corridor": "double-anchor-proofs",
  "reason": "anchor_failed_max_retries",
  "record_ids": ["<korechain_id>"],
  "operator": "<persona_ref>"
}
```

### 10.4 ExclusionProof generation procedure

An ExclusionProof is required when a counterparty claims a record exists in a committed root but the claim is disputed. The procedure is as follows:

1. Obtain the committed `MerkleRoot` value for the batch in question from `KoreChain.Validators`.
2. Retrieve the full leaf set for that batch from `PostgreSQL (Fabric.Data)`.
3. Compute the expected Merkle path for the disputed leaf position.
4. Confirm the disputed leaf hash does not appear in the leaf set.
5. Produce the sorted-hash exclusion proof using the `ExclusionProof` service surface.
6. Submit the exclusion proof to the `ProofPortal` with a signed `DisputeResolutionPack`.
7. Anchor the dispute pack on KoreChain; record the `anchor_tx_id` in the Sentinel case.

### 10.5 ProofRevocation procedure

```
# Step 1: Confirm revocation authority (Sovereign Auditor or above)
GET /v1/double-anchor-proofs/proof-portal/proof/{proof_id}
Authorization: LICK <sovereign_auditor_token>

# Step 2: Issue revocation with documented reason
POST /v1/double-anchor-proofs/postgresql_fabric_data/revoke
{
  "proof_id": "<proof_id>",
  "revocation_reason": "<doctrinal_reason>",
  "replacement_proof_id": "<new_proof_id_if_applicable>",
  "auditor_ref": "<sovereign_auditor_persona>",
  "board_case_ref": "<case_number>"
}

# Step 3: Verify revocation record is anchored
GET /v1/double-anchor-proofs/postgresql_fabric_data/evidence/{proof_id}
# Check: state_code reflects revoked state; anchor_pending = false

# Step 4: Notify downstream consumers of the revocation
POST /v1/notifications/corridor-broadcast
{
  "corridor": "double-anchor-proofs",
  "event": "proof_revoked",
  "proof_id": "<proof_id>",
  "effective_from": "<timestamp>"
}
```


## 11. Honour Framework Application

### 11.1 The Honour Compact in this track

The Honour Compact binds every corridor actor to a standard of integrity that exceeds regulatory compliance. Within the Double Anchor & Proofs track, the Compact's obligations are:

1. **Truthful attestation.** An operator must never attest to the validity of an anchor without actually verifying it. A pro forma attestation — signing a record without reviewing it — is an Honour breach, not merely an operational shortcut.
2. **Non-repudiation preservation.** An operator must never alter, suppress, or delay the recording of an adverse event. A `CASE_ELEVATED` opened by the system may not be closed without genuine resolution.
3. **Witness integrity.** A `ChainWitness` co-signer must apply genuine independent judgement. A witness who rubber-stamps co-signatures without independent review is in breach.
4. **Revocation transparency.** When a proof is revoked, the revocation must be published, anchored, and communicated to all affected parties. Silent revocation is a sovereign breach.
5. **Retention completeness.** An operator who allows a proof to expire in violation of the `ProofRetentionPolicy` without documented approval has committed a fiduciary breach.

### 11.2 Honour breach classifications

| Breach Class | Description | Consequence |
|---|---|---|
| Minor | Procedural deviation, corrected within SLO | Documented; re-attestation required |
| Material | Deliberate non-compliance or systemic gap | `CASE_ELEVATED`; Board review |
| Structural | Sustained pattern of breach | Credential suspension; Honour Tribunal |
| Sovereign | Wilful falsification or suppression | Credential revocation; Kore Nation sanction |

### 11.3 Board inspection readiness

At any moment, the Double Anchor & Proofs corridor must be ready for a Board inspection. Readiness means:

1. All `DoubleAnchorReceipt` records for the preceding 36 months are retrievable within 10 minutes of request.
2. All `InclusionProof` and `ExclusionProof` records are anchored (no `anchor_pending=true` records older than SLO).
3. All `ProofRevocation` events are documented, anchored, and cross-referenced to a Sentinel case.
4. The `HashChainLedger` tail hash matches the last verified state on the Board's own copy.
5. All `DisputeResolutionPack` items from the preceding 12 months are retrievable and their resolutions are documented.


## 12. Cross-Track Sovereign Doctrine

### 12.1 Interaction with other KoreChain-DLT tracks

The Double Anchor & Proofs track does not operate in isolation. Its evidence surfaces are consumed by:

| Consuming Track | Evidence Surface Used | Purpose |
|---|---|---|
| Bridge & Atomic Swap | `DoubleAnchorReceipt` | Atomic swap settlement proof |
| External Anchors | `MerkleRoot`, `InclusionProof` | Third-party ledger anchoring |
| Mesh Transport | `HashChainLedger` | Message integrity audit |
| Validator Operations | `MerkleRoot`, `ChainWitness` | Validator quorum evidence |

### 12.2 Evidence propagation rules

When a proof is consumed by another track, the following rules apply:

1. The consuming track must hold a copy of the proof in its own audit log; it may not rely solely on a reference to the originating track.
2. If the originating proof is revoked, the consuming track must update its own records within 4 hours of the revocation broadcast.
3. A consuming track that relies on a revoked proof without updating its records is in a state of evidence pollution; a `CASE_ELEVATED` is opened automatically.
4. Cross-track proof consumption must be logged with the consuming persona, the corridor reference, and the timestamp of consumption.

### 12.3 Sovereign time reference

All timestamps in the Double Anchor & Proofs track use UTC as the canonical time reference. No local time zone offset is applied to any record. The `recorded_at` field in every anchor record is populated with the UTC timestamp at the moment the operation is accepted by the gateway, not the moment the anchor transaction is confirmed on KoreChain. The anchor confirmation time is recorded separately in `anchor_confirmed_at` when available.

### 12.4 Merkle tree specification

The Double Anchor & Proofs track uses the following Merkle tree specification:

| Parameter | Value |
|---|---|
| Hash function | SHA-256 (NIST SP 800-107 compliant) |
| Leaf encoding | SHA-256(record_id \|\| corridor_ref \|\| evidence_ref \|\| recorded_at_iso8601) |
| Branch encoding | SHA-256(sort(left_hash, right_hash)) |
| Empty tree root | SHA-256(0x00) |
| Minimum leaves per root | 1 (single-leaf tree permitted) |
| Maximum leaves per root | 65,536 |
| Root commit cadence | 15 minutes (configurable by Architect) |
| Root retention | 7 years minimum (ISO/IEC 27037) |


## 13. Examination Preparation

### 13.1 Written examination preparation

The written examination tests doctrinal recall and applied understanding. Candidates should prepare by:

1. Learning the definition of every concept in the concept dictionary (Section 5) by name, definition, doctrinal anchor, and common misreading.
2. Practising the ability to name the module that owns each concept without reference to notes.
3. Reviewing the regulatory framework (Section 6) and understanding the practical implication of each anchor for each module.
4. Studying the canonical data model fields and being able to explain the purpose of each field.
5. Practising scenario-response writing: given a failure mode, write the doctrinal response in four sentences or fewer.

### 13.2 Laboratory examination preparation

The laboratory examination tests operational competency. Candidates should prepare by:

1. Completing all exercises in the `03-lab-runbook.md` at least twice before the examination.
2. Practising the anchor failure recovery procedure (Section 10.3) until it can be completed within the SLO.
3. Practising proof retrieval (Section 10.2) from the sandbox environment.
4. Reviewing all SQL queries in the runbook and being able to explain what each query produces.
5. Confirming familiarity with the `LICK` authentication header format and the `X-Kore-Corridor` header value for the sandbox corridor.

### 13.3 Viva preparation

The viva tests the candidate's ability to defend doctrinal understanding under examination conditions. Candidates should prepare by:

1. Reviewing all worked exemplars (Section 7) and being able to explain each step without reference to the handbook.
2. Practising the cross-module interaction scenario (Section 7.4) until the recovery path is fluent.
3. Reviewing the Honour framework (Section 11) and being able to classify a breach scenario correctly.
4. Preparing to answer the question: "What is the sovereign obligation of a `ChainWitness` co-signer, and what constitutes a breach of that obligation?"
5. Preparing to answer the question: "A `DisputeResolutionPack` is assembled, but the `ProofPortal` rate-limits the request. What is the correct doctrinal response?"

### 13.4 Common examination mistakes

| Mistake | Correct Approach |
|---|---|
| Confusing `InclusionProof` and `ExclusionProof` | Inclusion proves membership; exclusion proves absence |
| Treating `AnchorCompactor` as optional | Compaction is a sovereign obligation, not a performance optimisation |
| Stating that `anchor_pending=true` is acceptable evidence | It is not; anchor_pending records are provisional only |
| Confusing `ProofRetentionPolicy` schedule with `RootCommitSchedule` cadence | Retention is the duration of keeping artefacts; commit cadence is the frequency of root publishing |
| Omitting the LICK header in API examples | Every sovereign API call requires a valid LICK-signed header |
| Treating `ProofRevocation` as a silent internal act | Revocation must be published, anchored, and communicated |


## 14. Concept Quick-Reference

### 14.1 Concepts by module

**KoreChain**

| Concept | Definition |
|---|---|
| `DoubleAnchorReceipt` | Pair (DB write, chain anchor) emitted atomically |
| `ExclusionProof` | Proof that a claimed leaf is not in a committed root |
| `AnchorCompactor` | Periodic compaction of anchor artefacts into audit bundles |
| `RootCommitSchedule` | Cadence at which roots are committed and externally anchored |

**KoreChain.Validators**

| Concept | Definition |
|---|---|
| `MerkleRoot` | Committed root over a block of sovereign events |
| `InclusionProof` (co-owned) | Merkle path proving membership of a leaf in a root |
| `ProofRetentionPolicy` | Retention schedule for proof artefacts per asset class |
| `ChainWitness` | Independent observer co-signing external anchor confirmations |
| `DisputeResolutionPack` | Evidence bundle for cryptographic dispute resolution |

**PostgreSQL (Fabric.Data)**

| Concept | Definition |
|---|---|
| `InclusionProof` (co-owned) | Merkle path proving membership of a leaf in a root |
| `ExclusionProof` (co-owned) | Proof that a claimed leaf is not in a committed root |
| `ProofRevocation` | Documented revocation of a previously published proof |
| `HashChainLedger` | SHA-256 forward-chained audit log |
| `ProofPortal` | Public-facing API emitting proofs with rate-limit and entitlement |
| `AuditBundleEnvelope` | Signed audit bundle with proof metadata and scope |

### 14.2 State code reference

| Code | Name | Meaning | Terminal? |
|---|---|---|---|
| 0 | REJECTED | Operation refused at gateway | Yes |
| 1 | ACCEPTED | Record written; anchor pending | No |
| 2 | ANCHORED | Anchor transaction confirmed | No |
| 3 | CANCELLED | Operation cancelled with documented reason | Yes |
| 4 | REVOKED | Proof revoked with published notification | Yes |
| 5 | STUCK | Cross-module atomicity failure | No |
| 6 | COMPACTED | Record compacted into audit bundle | Yes |
| 12 | FROZEN | Record frozen pending Sovereign Auditor review | No |

### 14.3 Evidence SLO reference

| Artefact | Write SLO | Anchor SLO | Retention |
|---|---|---|---|
| `DoubleAnchorReceipt` | 90 seconds | 90 seconds | 7 years |
| `MerkleRoot` | Batch completion | 15 minutes | 7 years |
| `InclusionProof` | 2 seconds (on-demand) | 90 seconds | 7 years |
| `ExclusionProof` | 5 seconds (on-demand) | 90 seconds | 7 years |
| `DisputeResolutionPack` | 4 hours | 4 hours | 10 years |
| `AuditBundleEnvelope` | Compaction cadence | 300 seconds | 7 years |
| `ProofRevocation` | Immediate | 90 seconds | 10 years |


## 16. Advanced Engineering Concepts

### 16.1 Anchor batching strategy

The `AnchorCompactor` batches multiple `DoubleAnchorReceipt` records into a single Merkle tree commitment rather than anchoring each record individually. This batching strategy has three sovereign justifications:

1. **Throughput.** KoreChain block space is finite. Batching allows the corridor to anchor thousands of records per block without competing for individual transaction slots.
2. **Proof completeness.** A batch Merkle root produces inclusion proofs for all records in the batch simultaneously. Individual anchoring produces no cryptographic relationship between records in the same settlement period.
3. **Regulatory alignment.** ISO 20022 messaging standards and FATF Rec 16 travel-rule requirements both contemplate settlement-period evidence, not per-transaction evidence. A batch root aligns with the settlement period used in correspondent banking.

The compactor runs at configurable intervals (default: every 15 minutes, aligned with the `RootCommitSchedule`). The compactor is a `KoreChain` service surface: it is not accessible directly from `PostgreSQL (Fabric.Data)`.

### 16.2 Leaf hash construction detail

Each leaf in the Merkle tree encodes four fields:

| Field | Source | Format |
|---|---|---|
| `record_id` | `korechain_fabric.korechain_id` | UUID (no hyphens, lower case) |
| `corridor_ref` | `korechain_fabric.corridor_ref` | `corridor:prod:<slug>` |
| `evidence_ref` | `korechain_fabric.evidence_ref` | `evidence:<uuid>` |
| `recorded_at_iso8601` | `korechain_fabric.recorded_at` | ISO 8601 with UTC offset: `2025-10-01T14:30:00Z` |

The concatenation is: `record_id || '|' || corridor_ref || '|' || evidence_ref || '|' || recorded_at_iso8601`. The SHA-256 hash of this concatenated string is the leaf value. Leaf encoding is deterministic: given the same four fields, two independent implementations must produce the same leaf hash. This property is tested in the laboratory examination.

### 16.3 Compaction audit trail

When the `AnchorCompactor` runs, it produces a compaction audit trail:

```
{
  "compaction_id": "compact:<uuid>",
  "batch_start": "2025-10-01T14:00:00Z",
  "batch_end": "2025-10-01T14:15:00Z",
  "record_count": 412,
  "leaf_count": 412,
  "merkle_root": "<sha256_hex>",
  "anchor_tx_id": "<korechain_tx_id>",
  "compaction_operator": "<persona_ref>",
  "witness_refs": ["<witness_1>", "<witness_2>"],
  "bundle_id": "bundle:<uuid>",
  "state_code": 6
}
```

All 412 source records transition to `state_code=6` (COMPACTED) upon successful compaction. The `AuditBundleEnvelope` references the `compaction_id` and includes a SHA-256 hash of the full compaction audit trail. The bundle is stored in `PostgreSQL (Fabric.Data)` and the envelope is anchored on KoreChain.

### 16.4 Root commit external anchoring

After the internal KoreChain root commit, the `RootCommitSchedule` triggers an external anchor submission. The external anchor is submitted to the sovereign external ledger (configured per deployment). The external anchor confirms that the `MerkleRoot` value was published at the declared timestamp.

The external anchor is not a substitute for the internal anchor. Both must be confirmed before the root is considered fully sovereign. The `ChainWitness` co-signature is applied after both confirmations.

| Step | Action | Service | SLO |
|---|---|---|---|
| 1 | Internal root commit | KoreChain | 90 seconds |
| 2 | External anchor submission | KoreChain → External Ledger | 300 seconds |
| 3 | External confirmation receipt | KoreChain | 600 seconds |
| 4 | ChainWitness co-signature | KoreChain.Validators | 60 minutes |
| 5 | Root finality record | PostgreSQL (Fabric.Data) | 90 seconds |

### 16.5 HashChainLedger implementation

The `HashChainLedger` is implemented as a dedicated PostgreSQL table with the following schema:

```sql
CREATE TABLE hash_chain_ledger (
    entry_id        UUID        NOT NULL DEFAULT gen_random_uuid(),
    prev_hash       CHAR(64)    NOT NULL,
    entry_hash      CHAR(64)    NOT NULL,
    operation_ref   TEXT        NOT NULL,
    corridor_ref    TEXT        NOT NULL,
    operator_ref    TEXT        NOT NULL,
    recorded_at     TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT hash_chain_ledger_pkey PRIMARY KEY (entry_id),
    CONSTRAINT hash_chain_ledger_entry_hash_unique UNIQUE (entry_hash)
);
CREATE INDEX idx_hash_chain_ledger_corridor ON hash_chain_ledger (corridor_ref, recorded_at DESC);
```

The `prev_hash` for the first entry in a chain is `SHA-256(0x00)` — the empty-tree hash. Each subsequent entry computes:

```
entry_hash = SHA-256(prev_hash || operation_ref || corridor_ref || operator_ref || recorded_at_iso8601)
```

The `UNIQUE` constraint on `entry_hash` prevents duplicate entries. A broken chain is detected by the compaction job's integrity check query:

```sql
SELECT
    a.entry_id,
    a.prev_hash,
    lag(a.entry_hash) OVER (
        PARTITION BY a.corridor_ref
        ORDER BY a.recorded_at ASC
    ) AS expected_prev_hash
FROM hash_chain_ledger a
WHERE a.corridor_ref = 'corridor:prod:double-anchor-proofs'
HAVING a.prev_hash != expected_prev_hash OR expected_prev_hash IS NULL;
```

Any row returned by this query represents a broken link and triggers `CASE_ELEVATED`.

### 16.6 ProofPortal rate-limiting architecture

The `ProofPortal` applies per-persona and per-corridor rate limits to prevent denial-of-service against the proof generation subsystem. Default limits:

| Scope | Limit | Window |
|---|---|---|
| Per persona | 100 requests | 60 seconds |
| Per corridor | 1,000 requests | 60 seconds |
| Per proof type | 500 requests | 60 seconds |
| Bulk export | 10 requests | 3,600 seconds |
| Dispute waiver | Unlimited | Active dispute period |

When a rate limit is hit, the portal returns HTTP 429 with a `Retry-After` header. The `X-Kore-Rate-Limit-Remaining` response header shows the remaining quota. Engineers must implement exponential back-off when consuming the `ProofPortal`; polling loops without back-off are a Minor Honour breach.

### 16.7 Sentinel integration

Every `CASE_OPEN` and `CASE_ELEVATED` in the Double Anchor & Proofs corridor is written to the Sentinel system via the `/v1/sentinel/case` endpoint. The case payload must include:

| Field | Requirement |
|---|---|
| `corridor_ref` | Must be `corridor:prod:double-anchor-proofs` |
| `severity` | `OPEN` or `ELEVATED` |
| `trigger_event` | Machine-readable event code |
| `affected_record_ids` | List of `korechain_id` values |
| `operator_ref` | LICK-signed persona reference |
| `description` | Human-readable narrative (200 words maximum) |
| `regulatory_anchors` | List of applicable standards |

Cases opened without all required fields are rejected by the Sentinel gateway. A rejection does not excuse the operator from the obligation to open the case; the operator must correct and resubmit.


## 17. Integration with the Broader KoreChain-DLT Suite

### 17.1 Bridge & Atomic Swap corridor

The Bridge & Atomic Swap corridor consumes `DoubleAnchorReceipt` as its settlement proof. Every atomic swap must reference a valid, anchored `DoubleAnchorReceipt` for the source asset movement. The receipt is embedded in the `AtomicSwapBundle` as the `settlement_proof_ref` field.

An Engineer in the Double Anchor & Proofs corridor has no authority to modify `AtomicSwapBundle` records; their responsibility is to ensure the receipt is correctly produced and retrievable. If a Bridge & Atomic Swap operator cannot retrieve a receipt that the DAP corridor has produced, the issue is treated as a `ProofPortal` availability failure, not a swap failure.

### 17.2 External Anchors corridor

The External Anchors corridor consumes `MerkleRoot` values to submit to external sovereign ledgers (for example, Bitcoin, Ethereum, or a national blockchain). The External Anchors operator subscribes to the `RootCommitSchedule` feed and submits each new root to the configured external ledger within the external anchor SLO.

An Engineer in the DAP corridor must understand the dependency: if the `RootCommitSchedule` fails, the External Anchors corridor cannot fulfill its obligations. A `RootCommitSchedule` failure is therefore a cross-corridor escalation event.

### 17.3 Mesh Transport corridor

The Mesh Transport corridor uses the `HashChainLedger` to audit message integrity across sovereign mesh networks. Each message batch is hashed and the batch hash is submitted to the `HashChainLedger` as an operation. The DAP corridor's `HashChainLedger` is therefore the integrity anchor for all sovereign mesh transport operations.

A broken `HashChainLedger` link blocks Mesh Transport audit reporting. The DAP Engineer must treat a `HashChainLedger` integrity failure as a cross-corridor P1 incident.

### 17.4 Validator Operations corridor

The Validator Operations corridor relies on `MerkleRoot` and `ChainWitness` co-signatures for its validator quorum evidence. A validator node that contributes to a root commit generates a `ChainWitness` co-signature that is stored in the `KoreChain.Validators` subsystem.

The DAP Engineer does not manage validator node operations; their responsibility is to ensure that witness co-signatures are captured and stored correctly. Missing co-signatures from a validator node are reported to the Validator Operations corridor as a readiness gap.


## 18. Laboratory Reference

### 18.1 Sandbox environment parameters

| Parameter | Value |
|---|---|
| Corridor reference | `corridor:sandbox:double-anchor-proofs` |
| ProofPortal base URL | `https://sandbox-api.kore.nation/v1/double-anchor-proofs` |
| LICK authentication | Sandbox persona certificate (issued at lab setup) |
| PostgreSQL database | `kn_sandbox_fabric_data` |
| KoreChain node | `https://sandbox-chain.kore.nation` |
| Default operator persona | `persona:sandbox:engineer:trainee` |
| RootCommitSchedule cadence | Every 5 minutes (accelerated for lab) |

### 18.2 Core lab commands

```bash
# Retrieve latest anchor batch
curl -s \
  -H "Authorization: LICK $(lick sign --persona persona:sandbox:engineer:trainee)" \
  -H "X-Kore-Corridor: corridor:sandbox:double-anchor-proofs" \
  https://sandbox-api.kore.nation/v1/double-anchor-proofs/korechain/batch/latest \
  | jq '.batch_id, .record_count, .merkle_root, .anchor_tx_id'

# Request inclusion proof
curl -s \
  -H "Authorization: LICK $(lick sign --persona persona:sandbox:engineer:trainee)" \
  -H "X-Kore-Corridor: corridor:sandbox:double-anchor-proofs" \
  https://sandbox-api.kore.nation/v1/double-anchor-proofs/proof-portal/inclusion/<evidence_ref> \
  | jq '.proof_id, .merkle_root, .leaf_hash, .path'

# Verify inclusion proof
curl -s -X POST \
  -H "Authorization: LICK $(lick sign --persona persona:sandbox:engineer:trainee)" \
  -H "Content-Type: application/json" \
  -d '{"root":"<merkle_root>","leaf":"<evidence_ref>","path":["<s1>","<s2>"],"index":42}' \
  https://sandbox-api.kore.nation/v1/double-anchor-proofs/korechain_validators/verify \
  | jq '.valid, .verified_at'
```

### 18.3 SQL reference queries

```sql
-- Find anchor-pending records beyond SLO
SELECT korechain_id, evidence_ref, recorded_at,
       NOW() - recorded_at AS age
FROM korechain_fabric
WHERE anchor_pending = true
  AND corridor_ref = 'corridor:sandbox:double-anchor-proofs'
  AND recorded_at < NOW() - INTERVAL '90 seconds'
ORDER BY recorded_at ASC;

-- List all COMPACTED records in last 24 hours
SELECT korechain_id, evidence_ref, state_code,
       anchor_tx_id, recorded_at
FROM korechain_fabric
WHERE state_code = 6
  AND corridor_ref = 'corridor:sandbox:double-anchor-proofs'
  AND recorded_at >= NOW() - INTERVAL '24 hours'
ORDER BY recorded_at DESC;

-- Verify hash chain integrity (simplified)
SELECT entry_id, prev_hash, entry_hash, recorded_at
FROM hash_chain_ledger
WHERE corridor_ref = 'corridor:sandbox:double-anchor-proofs'
ORDER BY recorded_at DESC
LIMIT 20;
```


## 15. Concept Quick-Reference (continued)

### 15.4 Operational thresholds

| Metric | Warning | Critical | Action |
|---|---|---|---|
| Anchor queue depth | 200 records | 500 records | Flush trigger; escalate |
| Anchor pending age | 60 seconds | 90 seconds | SLO breach; CASE_ELEVATED |
| Proof retrieval latency | 1 second | 2 seconds | Circuit-breaker; failover |
| Root commit latency | 10 minutes | 15 minutes | SLO breach; CASE_ELEVATED |
| HashChainLedger broken links | 1 | 1 | CASE_ELEVATED; halt writes |
| ProofPortal error rate | 1% | 5% | Investigate; scale if needed |
| Compaction job duration | 180 seconds | 300 seconds | SLO breach; investigate |

### 15.5 Credential renewal reminder

| Milestone | Action | Trigger |
|---|---|---|
| 12 months post-award | Abbreviated re-attestation sitting | Academy calendar |
| 24 months post-award | Full renewal examination | Academy calendar |
| Honour breach finding | Honour Tribunal review | Immediate on finding |
| Role change above Engineer tier | Supplementary credential required | Role change effective date |


## 19. Regulatory Obligations Reference

### 19.1 ISO 20022 obligations

ISO 20022 (Universal Financial Industry Message Scheme) applies to KoreChain-DLT corridors that interact with correspondent banking settlement streams. Under ISO 20022, the following obligations apply to the Double Anchor & Proofs corridor:

| Obligation | Requirement | Corridor surface |
|---|---|---|
| Settlement evidence completeness | All settlement instructions must reference a valid `DoubleAnchorReceipt` | `korechain_fabric` |
| Message integrity | Each settlement message must be hash-committed in the `HashChainLedger` | `HashChainLedger` |
| Audit trail retention | Settlement audit trails must be retained for 7 years | `AuditBundleEnvelope` |
| SLO compliance | Anchor confirmation within the settlement cycle (15-minute period) | `RootCommitSchedule` |

### 19.2 FATF Recommendation 16 obligations

FATF Recommendation 16 (Wire Transfer Rules) requires that originator and beneficiary information travel with all wire transfers. Under the Double Anchor & Proofs corridor, FATF Rec 16 creates the following obligations:

| Obligation | Requirement | Corridor surface |
|---|---|---|
| Travel-rule data anchoring | Originator/beneficiary data must be anchored with the transaction evidence | `DoubleAnchorReceipt` |
| Proof availability | Travel-rule data must be retrievable within 1 business day of regulator request | `ProofPortal` |
| Cross-border evidence | For cross-border transfers, `InclusionProof` must reference a batch that was externally anchored | External anchor confirmation |

### 19.3 MiCAR obligations

MiCAR (EU Markets in Crypto-Assets Regulation) applies to corridors that handle crypto-asset transfers denominated in digital currencies. MiCAR Article 70 (record-keeping) creates the following obligations:

| Obligation | Requirement | Corridor surface |
|---|---|---|
| Transaction record retention | 5 years minimum; 7 years for disputed records | `korechain_fabric` |
| Proof of transfer | Cryptographic proof of transfer must be available for regulatory inspection | `DoubleAnchorReceipt` |
| Incident reporting | Integrity incidents must be reported to the competent authority within 24 hours | Sentinel case → Compliance |
| Reversibility prohibition | Anchored records may not be modified; only `ProofRevocation` is permitted | KoreChain immutability |

### 19.4 MAS PS-N02 obligations

MAS PS-N02 (Monetary Authority of Singapore, Payment Services Notice N02) applies to cross-border digital payment services operating under MAS jurisdiction. Key obligations:

| Obligation | Requirement |
|---|---|
| Customer due diligence | CDD records must be anchor-linked to each payment record |
| Transaction monitoring | Monitoring logs must be hash-committed in the `HashChainLedger` |
| Record retention | 5 years; extended to 7 years for disputed or flagged records |
| Audit access | MAS must be able to retrieve proof records within 3 business days |

### 19.5 UK JMLSG obligations

UK JMLSG (Joint Money Laundering Steering Group) guidance applies to UK-regulated firms using the corridor. Key obligations:

| Obligation | Requirement |
|---|---|
| Transaction evidence | All transactions must have a verifiable evidence trail anchored on KoreChain |
| Suspicious activity | Suspicious activity indicators must be logged in the Sentinel system |
| Proof retrieval | Law enforcement proof requests must be fulfilled within 5 business days |
| Staff training | All operators using the corridor must hold current sovereign credentials |


## 20. Examination Overview

### 20.1 Examination structure

| Section | Type | Marks | Time |
|---|---|---|---|
| A | 20 short-answer questions × 3 marks | 60 | 45 minutes |
| B | 2 scenario questions × 35 marks | 70 | 60 minutes |
| C | 3 artefact inspection questions × 10 marks | 30 | 30 minutes |
| D | 1 doctrinal essay (max 800 words) | 40 | 45 minutes |
| **Total** | | **200** | **3 hours** |

Pass mark: 120 of 200 (60%). Distinction: 160 of 200 (80%).

### 20.2 Most frequently examined concepts

| Rank | Concept | Section most likely to appear |
|---|---|---|
| 1 | `DoubleAnchorReceipt` fields and sovereign function | A, B, C |
| 2 | `MerkleRoot` construction and `InclusionProof` | A, C |
| 3 | `anchor_pending=true` SLO breach procedure | B |
| 4 | `HashChainLedger` integrity model | A, B |
| 5 | `ChainWitness` co-signing and quorum | A, B |
| 6 | APO state machine (VISIBLE/DEPENDABLE/AVAILABLE/SPENDABLE) | A, D |
| 7 | `ProofRevocation` trigger and anchor SLO | A, B |
| 8 | `DisputeResolutionPack` assembly | B, C |
| 9 | Regulatory anchors (ISO 20022, FATF Rec 16, MiCAR, MAS PS-N02) | A, D |
| 10 | Bond of Honour obligations | B, D |

### 20.3 Common examination mistakes

| Mistake | Correction |
|---|---|
| Naming `MerkleRoot` without naming the batch that produced it | Always state the batch identifier when referencing a root |
| Describing the `ExclusionProof` as a negative confirmation only | An ExclusionProof is also a cryptographic commitment — describe its hash properties |
| Stating the anchor SLO as 15 minutes | The anchor SLO is 90 seconds; 15 minutes is the `RootCommitSchedule` cadence |
| Attributing `ChainWitness` co-signing to the Engineer | It is performed by `KoreChain.Validators`; the Engineer monitors and escalates |
| Writing a Bond of Honour statement in the third person | The Bond must be in the first person, personally attributed |
| Citing "NIST" without the specific publication number | Always cite NIST SP 800-107 (SHA-2 family hash functions) |
| Describing `state_code=12` as "cancelled" | state_code=12 is FROZEN, not cancelled; CANCELLED is a different state |


## 21. Practitioner Elevation Pathway

### 21.1 Engineer to Practitioner upgrade

An Engineer-tier holder who intends to progress to the Practitioner tier must satisfy the following prerequisites:

| Prerequisite | Requirement |
|---|---|
| Active Engineer credential | Must not be suspended or under Honour review |
| Minimum tenure at Engineer tier | 12 months from credential award date |
| Supervised case work | Minimum 3 supervised case defence sessions |
| Regulatory literacy attestation | Self-declaration signed and witnessed |
| Re-attestation in progress | Must not have missed a scheduled re-attestation |

### 21.2 Practitioner examination delta

Candidates upgrading from Engineer to Practitioner are examined on the delta content only. The delta covers:

| Delta area | Examination weight |
|---|---|
| Cross-corridor orchestration (DAP ↔ Bridge ↔ External Anchors) | 25% |
| Sovereign adjudication and Honour Tribunal preparation | 20% |
| Advanced `DisputeResolutionPack` assembly | 20% |
| Regulatory audit response and MAS/MiCAR filing | 20% |
| Escalation governance and external stakeholder management | 15% |

### 21.3 Upgrade examination format

| Section | Type | Marks |
|---|---|---|
| A | 10 short-answer questions (delta topics) × 3 marks | 30 |
| B | 1 cross-corridor scenario × 40 marks | 40 |
| C | 1 Honour Tribunal preparation exercise | 20 |
| D | 1 doctrinal essay on Practitioner obligations | 10 |
| **Total** | | **100** |

Pass mark: 60 of 100. Distinction: 80 of 100.

### 21.4 Continuing professional development

The Engineer-tier holder must accumulate at least 12 hours of CPD per credential year. Accepted CPD activities:

| Activity | Hours credit |
|---|---|
| Kore Academy advanced module completion | 3 per module |
| Supervised corridor case work (logged) | 1 per case |
| Internal corridor post-incident review contribution | 2 per review |
| External regulatory update briefing (attended) | 1 per briefing |
| Peer mentoring (documented) | 1 per 4 hours mentoring |
| Published corridor runbook contribution | 2 per accepted contribution |

CPD records are maintained in the Kore Academy CPD register. Failure to accumulate required CPD hours results in abbreviated re-attestation becoming a full re-examination.


## 22. Glossary of Core Terms

| Term | Definition |
|---|---|
| `DoubleAnchorReceipt` | The primary evidence artefact produced for each anchored record; contains `korechain_id`, `anchor_tx_id`, `merkle_root`, and `inclusion_proof_ref` |
| `MerkleRoot` | The root hash of a Merkle tree constructed from the leaf hashes of a batch of records |
| `InclusionProof` | Cryptographic proof that a specific record's leaf hash is included in a named `MerkleRoot` |
| `ExclusionProof` | Cryptographic proof that a specific record is not included in a named batch; constructed from sibling hashes |
| `HashChainLedger` | Sequential ledger in which each entry records `entry_hash = HMAC(prev_hash, payload)`; broken `prev_hash` chains indicate tampering |
| `AnchorCompactor` | Service that batches `anchor_pending=true` records, constructs the Merkle tree, and submits the root to KoreChain |
| `RootCommitSchedule` | Scheduler that triggers `AnchorCompactor` runs on a fixed 15-minute cadence |
| `ChainWitness` | Co-signing process in which the `KoreChain.Validators` quorum signs the committed root |
| `ProofPortal` | API surface through which internal and external parties request `InclusionProof` and `ExclusionProof` artefacts |
| `ProofRevocation` | Formal revocation of an `InclusionProof` or `DoubleAnchorReceipt` where source data integrity is compromised |
| `DisputeResolutionPack` | Assembled evidence pack for Honour Tribunal or external dispute: receipt + proof + audit trail + Bond of Honour |
| `AuditBundleEnvelope` | Compressed, integrity-sealed archive of all evidence artefacts for a defined period |
| `AnchorBatchManifest` | Manifest listing all `korechain_id` values included in a given anchor batch |
| `Sentinel` | Internal case management system for corridor integrity incidents |
| `CASE_OPEN` | First-level Sentinel case state; created on trigger detection |
| `CASE_ELEVATED` | Escalated Sentinel case state; opened on SLO breach |
| `state_code=12` | FROZEN transaction state; no modifications permitted; record is immutable pending Honour Tribunal review |
| Bond of Honour | Personal written attestation by the responsible operator; first-person, specific, names corrective obligations |
| LICK | Least Invasive Cryptographic Keychain; authentication floor protocol using HMAC-SHA256 |
| Sovereign ceiling | Highest authentication tier: RSA-4096 HSM-backed key; required for `ProofRevocation` |
| APO | Account Posting Object; state machine with states VISIBLE, DEPENDABLE, AVAILABLE, SPENDABLE |


## 23. Revision Checklist

Use this checklist during final examination preparation. Each item represents a concept that has appeared in examination Section A (short-answer) in recent cohorts.

| Item | Confirmed |
|---|---|
| I can name all four APO states in order | |
| I can state the `RootCommitSchedule` cadence | |
| I can explain the `DoubleAnchorReceipt` fields | |
| I can describe how `ExclusionProof` is constructed | |
| I can explain the `HashChainLedger` integrity model | |
| I can state `state_code=12` and what it means | |
| I can name the LICK floor algorithm | |
| I can name the sovereign ceiling | |
| I can state the anchor SLO in seconds | |
| I can state the `ChainWitness` SLO in minutes | |
| I can name all eight regulatory anchors | |
| I can state which regulatory anchor governs travel-rule data | |
| I can describe the `DisputeResolutionPack` components | |
| I can write a Bond of Honour statement in the first person | |
| I can describe the `ProofRevocation` trigger conditions | |
| I can state the `AuditBundleEnvelope` retention period | |
| I can explain what `anchor_pending=true` means operationally | |
| I can state the `ProofPortal` proof retrieval SLO (critical) | |
| I can describe the `AnchorCompactor` batch size limit | |
| I can name the Sentinel case levels in order | |


## 24. Frequently Examined Scenarios

The following scenario archetypes appear most frequently in Section B of the Engineer examination.

| Archetype | Core decision required |
|---|---|
| `anchor_pending=true` records accumulate after `AnchorCompactor` failure | Determine root cause; initiate manual batch if policy permits; open Sentinel case |
| `MerkleRoot` mismatch between `DoubleAnchorReceipt` and KoreChain | Determine whether mismatch is pre-commit or post-commit; if post-commit, open `ProofRevocation` |
| `InclusionProof` request returns null for a valid record | Determine whether record was in batch; check batch manifest; escalate to External Anchors if external publication involved |
| `HashChainLedger` broken chain detected during integrity sweep | Locate the break point; preserve pre-break entries; open Sentinel case; freeze affected records |
| `ChainWitness` quorum falls below threshold during validator maintenance | Determine whether anchoring should pause or continue with reduced quorum; consult Validator Operations corridor |
| Dispute arrives after `AuditBundleEnvelope` retention window | Assess residual evidence; determine what can be reconstructed; prepare `DisputeResolutionPack` with explicit gaps documented |
| `ProofRevocation` issued for a record already in a third-party audit report | Notify third party; issue corrected evidence pack; document in `DisputeResolutionPack` |

For each archetype, the Engineer must identify the correct Sentinel case level, regulatory anchors implicated, required evidence artefacts, and Bond of Honour obligations.


## 25. Cross-Pack Dependency Map

The Double Anchor & Proofs Engineer credential relies on foundational understanding from the following adjacent corridors. Examination questions may test understanding of how these corridors interact with the DAP corridor.

| Adjacent corridor | Dependency |
|---|---|
| Validator Operations | `ChainWitness` quorum co-signing; validator node health affects anchor SLOs |
| External Anchors | External anchor publication receipt; external anchor failure triggers DAP Sentinel cases |
| Bridge Atomic Swap | Cross-corridor evidence references; BAS receipts may reference DAP `DoubleAnchorReceipt` identifiers |
| Mesh Transport | Transport envelope integrity; mesh failures can delay batch submission to `AnchorCompactor` |

Candidates at the Engineer tier are not required to hold credentials in adjacent corridors. They are required to understand the interfaces at the level of the Engineer role: knowing what data crosses the interface, what SLOs apply, and how failures in adjacent corridors manifest as DAP corridor incidents.


## 26. Examination Board Charter

The Board of Examiners for the Double Anchor & Proofs Engineer credential operates under the following charter principles.

| Principle | Description |
|---|---|
| Sovereign impartiality | Board members must not have a personal or commercial relationship with any candidate in a current cohort |
| Doctrine primacy | Marks are awarded for alignment with DAP corridor doctrine, not for innovative interpretations |
| Transparency of result | All candidates receive a written result and a feedback category summary |
| Right of appeal | Candidates who believe their result is incorrect may appeal to the Kore Academy Registrar within 10 business days |
| Continuous calibration | The Board reviews examination difficulty after each cohort to maintain consistent pass rates |

The Board is chaired by the Lead Faculty for the DAP corridor. All members hold at least Practitioner-tier credentials in one or more KoreChain-DLT corridors.


## 27. Corridor Maintenance Calendar

The following scheduled maintenance activities are relevant to the Engineer's operational awareness.

| Activity | Frequency | Responsible |
|---|---|---|
| `AnchorCompactor` health check | Weekly | DAP Engineer |
| `HashChainLedger` integrity sweep | Monthly | DAP Engineer |
| `ProofPortal` SLO audit | Monthly | DAP Engineer |
| `ChainWitness` quorum review | Quarterly | Validator Operations |
| `AuditBundleEnvelope` archive verify | Semi-annually | DAP Practitioner |
| External anchor publication verify | Monthly | External Anchors corridor |


The maintenance calendar is a minimum baseline. Engineers may schedule additional sweeps after any Sentinel case closure or after a major infrastructure change in adjacent corridors. All maintenance activities must be logged in the corridor maintenance register with timestamps and outcomes.

Failure to complete scheduled maintenance does not in itself constitute an Honour Compact breach. However, where a scheduled maintenance sweep, had it been performed, would have detected an incident before it escalated, the omission will be taken into account by the Board during any Honour Tribunal review.

Maintenance records are retained for a minimum of 7 years in alignment with `AuditBundleEnvelope` retention policy. Records that are part of an active Sentinel case or Honour Tribunal proceeding are retained indefinitely until the case is formally closed.


## 15. Closing Statement

The Double Anchor & Proofs Engineer credential establishes the sovereign floor for correct handling of the track's real subsystems, regulatory anchors, and evidence surfaces. The holder is examined on attributable understanding — not on decorative familiarity — and is expected to preserve that standard in every corridor act for the lifetime of the credential.

The candidate who holds this credential has demonstrated, under sovereign examination conditions, understanding of `DoubleAnchorReceipt`, `MerkleRoot`, `InclusionProof`, and the full track doctrine as described in this handbook. That understanding is the credential.

The Board of Examiners does not award this credential for aspirational competence. It awards it for demonstrated competence at the Engineer tier: the ability to analyse, recover, and defend the Double Anchor & Proofs corridor under production pressure and institutional scrutiny. Candidates who achieve this credential carry the Kore Nation's sovereign trust at the Engineer level.

Re-attestation is required at 12-month abbreviated intervals and full renewal at 24 months. Any holder whose sovereign conduct falls below the Honour Compact standard may have their credential suspended pending Honour Tribunal review, irrespective of the scheduled renewal date. The credential is the holder's sovereign accountability instrument.

*End of handbook.*

---

*Kore Academy DAP Engineer Handbook � revision approved by the Board of Examiners.*
