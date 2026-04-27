# KoreChain-DLT — Double Anchor & Proofs — Associate (KN-A-DLT-DAP) — Student Handbook

## 1. Abstract

This student handbook is the sovereign institutional textbook for the KoreChain-DLT Double Anchor & Proofs Associate credential (`KN-A-DLT-DAP`). It is authored from the production codebase and sovereign operating doctrine of the Kore Nation. The handbook carries candidates from prerequisite literacy to doctrinal and practical competence at the Associate tier.

The handbook covers the anchor modules — KoreChain, KoreChain.Validators, PostgreSQL (Fabric.Data) — and the sovereign doctrine that binds them. Every concept is anchored to a named subsystem; every claim is referenced to production code or a sovereign standard. The handbook is the examiner's marking reference and the candidate's study text throughout the programme.

The handbook is part of the six-artefact credential pack: `01-syllabus.md`, `02-handbook.md` (this document), `03-lab-runbook.md`, `04-mock-exam.md`, `05-case-scenarios.md`, and `06-instructor-guide.md`. All six artefacts together form the credential pack.

The handbook adopts sovereign institutional prose: third-person, formal present tense, British English. Commands appear in fenced code blocks; state machines and role matrices appear as tables; doctrinal statements appear as numbered lists.

## 2. Sovereign Pillars

1. Atomic double-anchor — DB write and chain anchor as one receipt.
2. Merkle root construction and witness retention.
3. Inclusion/exclusion proof production and verification.
4. Proof retention, rotation, and revocation.
5. Cross-ledger reconciliation with cryptographic witness.
6. Audit-chain integrity under institutional review.
7. Evidence must survive Board, regulator, and sovereign-auditor scrutiny.

## 3. Doctrinal Context

### 3.1 Why the handbook is authored

The Kore Nation operates the Double Anchor & Proofs corridor as a sovereign instrument — not a commercial offering, not an experiment, but a fiduciary instrument of sovereign settlement. The sovereign posture requires that operators understand, doctrinally, what they do when they act on this corridor: not merely which commands they execute, but what sovereign obligations those commands discharge.

The handbook exists to inculcate that doctrinal understanding. The Board of Examiners marks candidates against it; faculty calibrate rubric against it; regulators observe its fidelity to the production codebase. No deviation from the handbook's doctrine is acceptable in examination or in production.

### 3.2 The Double Anchor & Proofs track

The Double Anchor & Proofs track: *Anchor sovereign state to two independent ledgers and prove inclusion.*

Its anchor modules are KoreChain, KoreChain.Validators, PostgreSQL (Fabric.Data). Its governing concepts include `DoubleAnchorReceipt`, `MerkleRoot`, `InclusionProof`, `ExclusionProof`, `ProofRetentionPolicy`, `ProofRevocation` and related production surfaces. Its regulatory anchors are: ISO 20022 — asset tokenisation messaging; Basel Committee — cryptoasset prudential treatment; NIST SP 800-107 (hash function security recommendations); RFC 6962 (Certificate Transparency, Merkle tree patterns); ISO/IEC 27037 (digital evidence handling).

The track is one of the five KoreChain-DLT tracks in the KoreChain-DLT programme. Each track has its own credential ladder (`associate`, `practitioner`, `engineer`, `architect`, `sovereign-auditor`); the Associate tier is one step in that ladder.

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

The Associate tier requires familiarity with all anchors; higher tiers require the ability to defend compliance posture in writing or viva. No operation on this corridor is exempt from the regulatory framework.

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

Within `KoreChain`, `MerkleRoot` makes the track's evidence and control surfaces reviewable during a Board or regulator inspection. At the Associate tier, candidates must be able to:

1. Locate a `MerkleRoot` record in the sovereign audit trail within three minutes of a panel request.
2. Explain which doctrinal pillar the record satisfies.
3. Defend the evidence provenance without reference to a colleague or external notes.

#### 4.1.6 `InclusionProof` as governance surface

`InclusionProof` represents: *Merkle path proving membership of a leaf in a root.*

At the Associate tier the candidate recognises `InclusionProof` when it appears in a viva scenario and can describe its relationship to the broader Double Anchor & Proofs governance surface, including the naming of the relevant module, the state code, and the doctrinal pillar.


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

Within `KoreChain.Validators`, `InclusionProof` makes the track's evidence and control surfaces reviewable during a Board or regulator inspection. At the Associate tier, candidates must be able to:

1. Locate a `InclusionProof` record in the sovereign audit trail within three minutes of a panel request.
2. Explain which doctrinal pillar the record satisfies.
3. Defend the evidence provenance without reference to a colleague or external notes.

#### 4.2.6 `ExclusionProof` as governance surface

`ExclusionProof` represents: *Proof that a claimed leaf is not in a committed root.*

At the Associate tier the candidate recognises `ExclusionProof` when it appears in a viva scenario and can describe its relationship to the broader Double Anchor & Proofs governance surface, including the naming of the relevant module, the state code, and the doctrinal pillar.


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

Within `PostgreSQL (Fabric.Data)`, `ExclusionProof` makes the track's evidence and control surfaces reviewable during a Board or regulator inspection. At the Associate tier, candidates must be able to:

1. Locate a `ExclusionProof` record in the sovereign audit trail within three minutes of a panel request.
2. Explain which doctrinal pillar the record satisfies.
3. Defend the evidence provenance without reference to a colleague or external notes.

#### 4.3.6 `ProofRetentionPolicy` as governance surface

`ProofRetentionPolicy` represents: *Retention schedule for proof artefacts per asset class.*

At the Associate tier the candidate recognises `ProofRetentionPolicy` when it appears in a viva scenario and can describe its relationship to the broader Double Anchor & Proofs governance surface, including the naming of the relevant module, the state code, and the doctrinal pillar.


### 4.4 Sovereign Evidence SLO Reference

All production operations within the Double Anchor & Proofs track are bound by the following sovereign evidence service-level obligations (SLOs). An SLO is not a target — it is an absolute sovereign obligation. Breach triggers automatic Sentinel escalation regardless of whether the anchor eventually succeeds.

| Operation type | SLO | First breach trigger | Escalation after 3 failures |
|---|---|---|---|
| Single-record write | 90 seconds | `anchor_pending=true` beyond 90 s → auto-requeue | `CASE_ELEVATED` → Sovereign Auditor |
| Batch compaction (`AnchorCompactor`) | 300 seconds | `CASE_OPEN` on corridor coordinator | `CASE_ELEVATED` → Sovereign Auditor |
| `ChainWitness` quorum (3-of-5) | 60 minutes | Sovereign Auditor notification | Corridor suspension protocol |
| `ProofRetentionPolicy` re-attestation | 24 months | Registrar written warning | Delivery halt until renewed |

**Post-failure escalation ladder.** After three consecutive failed anchor re-submissions on any single record: (1) the record enters `anchor_failed` state; (2) Sentinel opens `CASE_ELEVATED` on the responsible persona; (3) a Sovereign Auditor determines whether `SovereignIntervention` is required; (4) no downstream evidence may reference the `anchor_failed` record until the Sovereign Auditor signs off on either resolution or cancellation under a documented sovereign waiver.

**State code reference.** Canonical state ordinals used across all modules:

| state_code | Name | Meaning |
|---|---|---|
| 0 | REJECTED | Operation refused; no record written; CASE_OPEN on persona |
| 1 | ACCEPTED | Record written; anchor SLO running |
| 3 | CANCELLED | Revoked or rolled back; `ProofRevocation` record anchored |
| 5 | STUCK | Cross-module atomicity failure; `CASE_ELEVATED`; awaits SA |

Note: there is no `LEGAL_HOLD` state code. Matters requiring legal preservation use `CASE_ELEVATED` with an indefinite retention annotation in the dossier — the record itself retains its original `state_code`.


## 5. Concept Dictionary

### 5.1 `DoubleAnchorReceipt`

**Definition.** Pair (DB write, chain anchor) emitted atomically.

**Doctrinal anchor.** `DoubleAnchorReceipt` satisfies the pillar *'Atomic double-anchor — DB write and chain anchor as one receipt.'*.  At the Associate tier the candidate understands the sovereign meaning of this concept, locates it in `KoreChain`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `DoubleAnchorReceipt` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `DoubleAnchorReceipt` with `MerkleRoot` because both appear in `KoreChain`. They are distinct: `DoubleAnchorReceipt` is pair (DB write, chain anchor) emitted atomically while `MerkleRoot` is committed root over a block of sovereign events..

**Operational procedure.** The operator submits a LICK-signed envelope to `POST /v1/double-anchor-proofs/korechain/attest`. The gateway validates the signature and corridor entitlement, writes the DB record (`state_code=1`, `anchor_pending=true`), and submits the anchor payload asynchronously. The operator polls `GET /v1/double-anchor-proofs/korechain/evidence/{id}` until `anchor_pending=false`. If `anchor_pending=true` persists beyond 90 seconds the operator must not release the record and must open a Sentinel case immediately.

**Failure consequence.** If `anchor_tx_id=null` persists beyond the SLO, the record is a sovereign evidence gap and all downstream operations referencing it are suspended. After three failed re-submissions Sentinel opens `CASE_ELEVATED`, the record enters `anchor_failed`, and no evidence package referencing it is admissible until the Sovereign Auditor signs off on resolution or cancellation.


### 5.2 `MerkleRoot`

**Definition.** Committed root over a block of sovereign events.

**Doctrinal anchor.** `MerkleRoot` satisfies the pillar *'Merkle root construction and witness retention.'*.  At the Associate tier the candidate understands the sovereign meaning of this concept, locates it in `KoreChain.Validators`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `MerkleRoot` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `MerkleRoot` with `InclusionProof` because both appear in `KoreChain.Validators`. They are distinct: `MerkleRoot` is committed root over a block of sovereign events while `InclusionProof` is merkle path proving membership of a leaf in a root..

**Operational procedure.** The operator does not write `MerkleRoot` records directly — `AnchorCompactor` constructs them during a batch compaction window. The compaction service aggregates a block of events, computes the SHA-256 Merkle tree, writes the root record, and submits the anchor payload. The operator monitors SLO compliance (300-second batch window) via the Sentinel dashboard. An SLO breach triggers `CASE_OPEN` on the coordinator persona; a re-queue is attempted automatically.

**Failure consequence.** A `MerkleRoot` with `anchor_tx_id=null` cannot serve as the basis for `InclusionProof` or `ExclusionProof` generation. All proofs generated against an unanchored root are unverifiable. If discovered during a regulatory audit, every proof referencing the unanchored root must be re-evaluated and potentially re-issued under `ProofRevocation`.


### 5.3 `InclusionProof`

**Definition.** Merkle path proving membership of a leaf in a root.

**Doctrinal anchor.** `InclusionProof` satisfies the pillar *'Inclusion/exclusion proof production and verification.'*.  At the Associate tier the candidate understands the sovereign meaning of this concept, locates it in `PostgreSQL (Fabric.Data)`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `InclusionProof` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `InclusionProof` with `ExclusionProof` because both appear in `PostgreSQL (Fabric.Data)`. They are distinct: `InclusionProof` is merkle path proving membership of a leaf in a root while `ExclusionProof` is proof that a claimed leaf is not in a committed root..

**Operational procedure.** The operator submits a proof request specifying the target leaf identifier and the committed `MerkleRoot` identifier. The service verifies the leaf against `HashChainLedger` records for that root, constructs the Merkle path, and writes the proof record. The proof record must achieve `anchor_tx_id` within the SLO before it may be used in any downstream sovereign operation. Verification is performed by running `ForensicReplayKit` — a `REPLAY_VERIFIED` result confirms the proof is cryptographically sound.

**Failure consequence.** A cryptographically false `InclusionProof` (`ForensicReplayKit` returns `REPLAY_FAILED: raw_leaf_hash_mismatch`) is not an evidence gap — it is a false sovereign record. All downstream operations that relied on it are retrospectively contaminated. Resolution requires: (1) `ProofRevocation` (`state_code=3`) countersigned by the Sovereign Auditor; (2) a corrective `ExclusionProof` against the same root; (3) both artefacts anchored on KoreChain; (4) written regulator notification.


### 5.4 `ExclusionProof`

**Definition.** Proof that a claimed leaf is not in a committed root.

**Doctrinal anchor.** `ExclusionProof` satisfies the pillar *'Proof retention, rotation, and revocation.'*.  At the Associate tier the candidate understands the sovereign meaning of this concept, locates it in `KoreChain`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `ExclusionProof` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `ExclusionProof` with `ProofRetentionPolicy` because both appear in `KoreChain`. They are distinct: `ExclusionProof` is proof that a claimed leaf is not in a committed root while `ProofRetentionPolicy` is retention schedule for proof artefacts per asset class..

**Operational procedure.** The operator submits a proof request naming the entity and the committed `MerkleRoot`. The service confirms the leaf is absent from the retained `HashChainLedger` records, constructs the exclusion path, and writes the proof record. An `ExclusionProof` and an `InclusionProof` must never both be accepted for the same entity against the same root — if both are submitted, the later submission should trigger a `CASE_ELEVATED` and both must be reviewed by the Sovereign Auditor.

**Failure consequence.** If an `ExclusionProof` is accepted but the entity is later found to be present in the root (confirmed by `ForensicReplayKit`), the exclusion proof is false. This constitutes a sovereign evidence contradiction. Both the false `ExclusionProof` and the correct `InclusionProof` must be submitted to the Sovereign Auditor; the false proof is revoked via `ProofRevocation`; the regulator is notified under ISO/IEC 27037.


### 5.5 `ProofRetentionPolicy`

**Definition.** Retention schedule for proof artefacts per asset class.

**Doctrinal anchor.** `ProofRetentionPolicy` satisfies the pillar *'Cross-ledger reconciliation with cryptographic witness.'*.  At the Associate tier the candidate understands the sovereign meaning of this concept, locates it in `KoreChain.Validators`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `ProofRetentionPolicy` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `ProofRetentionPolicy` with `ProofRevocation` because both appear in `KoreChain.Validators`. They are distinct: `ProofRetentionPolicy` is retention schedule for proof artefacts per asset class while `ProofRevocation` is documented revocation of a previously published proof..

**Operational procedure.** `ProofRetentionPolicy` records are written at corridor setup and renewed every 24 months. The operator produces a policy record specifying: the corridor identifier, the proof types covered, the retention period (minimum 7 years under sovereign doctrine; indefinite for Bond Court matters), and the SA countersignature. The record must be anchored on KoreChain before any proofs on that corridor can be certified.

**Failure consequence.** An expired `ProofRetentionPolicy` (renewal window missed by more than the grace period) means all proofs on the affected corridor are technically operating without a sovereign retention mandate. The operator must cease certifying new proofs, acknowledge the gap in writing to the Sovereign Auditor, compile the gap analysis, and complete the re-attestation process before operations resume.


### 5.6 `ProofRevocation`

**Definition.** Documented revocation of a previously published proof.

**Doctrinal anchor.** `ProofRevocation` satisfies the pillar *'Audit-chain integrity under institutional review.'*.  At the Associate tier the candidate understands the sovereign meaning of this concept, locates it in `PostgreSQL (Fabric.Data)`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `ProofRevocation` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `ProofRevocation` with `AnchorCompactor` because both appear in `PostgreSQL (Fabric.Data)`. They are distinct: `ProofRevocation` is documented revocation of a previously published proof while `AnchorCompactor` is periodic compaction of anchor artefacts into audit bundles..

**Operational procedure.** `ProofRevocation` is triggered when a previously published proof is found to be false, superseded, or issued in error. The operator submits a revocation record referencing the original proof's identifier. The revocation record is written with `state_code=3` (CANCELLED) and must carry a Sovereign Auditor countersignature before anchoring. Critically, `ProofRevocation` does not delete the original proof record — both the original and the revocation record are retained for seven years. The revocation record is the sovereign assertion that the original is no longer valid.

**Failure consequence.** A proof that should be revoked but has no `ProofRevocation` record remains live in the audit trail as if it were valid. Any downstream operation, adjudication, or regulatory filing that relies on the unrevoked proof is contaminated. If the un-revoked proof is discovered during a Board inspection, the operator who knew of the falsification and did not initiate revocation faces Bond of Honour proceedings.


### 5.7 `AnchorCompactor`

**Definition.** Periodic compaction of anchor artefacts into audit bundles.

**Doctrinal anchor.** `AnchorCompactor` satisfies the pillar *'Evidence must survive Board, regulator, and sovereign-auditor scrutiny.'*.  At the Associate tier the candidate understands the sovereign meaning of this concept, locates it in `KoreChain`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `AnchorCompactor` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `AnchorCompactor` with `ChainWitness` because both appear in `KoreChain`. They are distinct: `AnchorCompactor` is periodic compaction of anchor artefacts into audit bundles while `ChainWitness` is independent observer co-signing external anchor confirmations..


### 5.8 `ChainWitness`

**Definition.** Independent observer co-signing external anchor confirmations.

**Doctrinal anchor.** `ChainWitness` satisfies the pillar *'Atomic double-anchor — DB write and chain anchor as one receipt.'*.  At the Associate tier the candidate understands the sovereign meaning of this concept, locates it in `KoreChain.Validators`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `ChainWitness` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `ChainWitness` with `HashChainLedger` because both appear in `KoreChain.Validators`. They are distinct: `ChainWitness` is independent observer co-signing external anchor confirmations while `HashChainLedger` is sHA-256 forward-chained audit log..


### 5.9 `HashChainLedger`

**Definition.** SHA-256 forward-chained audit log.

**Doctrinal anchor.** `HashChainLedger` satisfies the pillar *'Merkle root construction and witness retention.'*.  At the Associate tier the candidate understands the sovereign meaning of this concept, locates it in `PostgreSQL (Fabric.Data)`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `HashChainLedger` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `HashChainLedger` with `RootCommitSchedule` because both appear in `PostgreSQL (Fabric.Data)`. They are distinct: `HashChainLedger` is sHA-256 forward-chained audit log while `RootCommitSchedule` is cadence at which roots are committed and externally anchored..


### 5.10 `RootCommitSchedule`

**Definition.** Cadence at which roots are committed and externally anchored.

**Doctrinal anchor.** `RootCommitSchedule` satisfies the pillar *'Inclusion/exclusion proof production and verification.'*.  At the Associate tier the candidate understands the sovereign meaning of this concept, locates it in `KoreChain`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `RootCommitSchedule` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `RootCommitSchedule` with `DisputeResolutionPack` because both appear in `KoreChain`. They are distinct: `RootCommitSchedule` is cadence at which roots are committed and externally anchored while `DisputeResolutionPack` is evidence bundle for cryptographic dispute resolution..


### 5.11 `DisputeResolutionPack`

**Definition.** Evidence bundle for cryptographic dispute resolution.

**Doctrinal anchor.** `DisputeResolutionPack` satisfies the pillar *'Proof retention, rotation, and revocation.'*.  At the Associate tier the candidate understands the sovereign meaning of this concept, locates it in `KoreChain.Validators`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `DisputeResolutionPack` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `DisputeResolutionPack` with `ProofPortal` because both appear in `KoreChain.Validators`. They are distinct: `DisputeResolutionPack` is evidence bundle for cryptographic dispute resolution while `ProofPortal` is public-facing API emitting proofs with rate-limit and entitlement..


### 5.12 `ProofPortal`

**Definition.** Public-facing API emitting proofs with rate-limit and entitlement.

**Doctrinal anchor.** `ProofPortal` satisfies the pillar *'Cross-ledger reconciliation with cryptographic witness.'*.  At the Associate tier the candidate understands the sovereign meaning of this concept, locates it in `PostgreSQL (Fabric.Data)`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `ProofPortal` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `ProofPortal` with `AuditBundleEnvelope` because both appear in `PostgreSQL (Fabric.Data)`. They are distinct: `ProofPortal` is public-facing API emitting proofs with rate-limit and entitlement while `AuditBundleEnvelope` is signed audit bundle with proof metadata and scope..



## 6. Regulatory Framework

### 6.1 ISO 20022 — asset tokenisation messaging

The Kore Nation is obligated under *ISO 20022 — asset tokenisation messaging* to maintain sovereign evidence of every operation performed within the Double Anchor & Proofs corridor. At the Associate tier, candidates must know which operations require evidence under this standard, what form that evidence must take, and how long it must be retained.

The practical implication for `KoreChain` operators is that every state transition must produce a signed record satisfying this anchor's requirements before it is considered sovereign evidence. A record with `anchor_pending=true` beyond the SLO triggers automatic escalation to `CASE_ELEVATED`.


### 6.2 Basel Committee — cryptoasset prudential treatment

The Kore Nation is obligated under *Basel Committee — cryptoasset prudential treatment* to maintain sovereign evidence of every operation performed within the Double Anchor & Proofs corridor. At the Associate tier, candidates must know which operations require evidence under this standard, what form that evidence must take, and how long it must be retained.

The practical implication for `KoreChain.Validators` operators is that every state transition must produce a signed record satisfying this anchor's requirements before it is considered sovereign evidence. A record with `anchor_pending=true` beyond the SLO triggers automatic escalation to `CASE_ELEVATED`.


### 6.3 NIST SP 800-107 (hash function security recommendations)

The Kore Nation is obligated under *NIST SP 800-107 (hash function security recommendations)* to maintain sovereign evidence of every operation performed within the Double Anchor & Proofs corridor. At the Associate tier, candidates must know which operations require evidence under this standard, what form that evidence must take, and how long it must be retained.

The practical implication for `PostgreSQL (Fabric.Data)` operators is that every state transition must produce a signed record satisfying this anchor's requirements before it is considered sovereign evidence. A record with `anchor_pending=true` beyond the SLO triggers automatic escalation to `CASE_ELEVATED`.


### 6.4 RFC 6962 (Certificate Transparency, Merkle tree patterns)

The Kore Nation is obligated under *RFC 6962 (Certificate Transparency, Merkle tree patterns)* to maintain sovereign evidence of every operation performed within the Double Anchor & Proofs corridor. At the Associate tier, candidates must know which operations require evidence under this standard, what form that evidence must take, and how long it must be retained.

The practical implication for `KoreChain` operators is that every state transition must produce a signed record satisfying this anchor's requirements before it is considered sovereign evidence. A record with `anchor_pending=true` beyond the SLO triggers automatic escalation to `CASE_ELEVATED`.


### 6.5 ISO/IEC 27037 (digital evidence handling)

The Kore Nation is obligated under *ISO/IEC 27037 (digital evidence handling)* to maintain sovereign evidence of every operation performed within the Double Anchor & Proofs corridor. At the Associate tier, candidates must know which operations require evidence under this standard, what form that evidence must take, and how long it must be retained.

The practical implication for `KoreChain.Validators` operators is that every state transition must produce a signed record satisfying this anchor's requirements before it is considered sovereign evidence. A record with `anchor_pending=true` beyond the SLO triggers automatic escalation to `CASE_ELEVATED`.



## 7. Worked Exemplars

### 7.1 Normal-path exemplar

**Scenario.** A candidate submits a signed envelope to `KoreChain` requesting a `DoubleAnchorReceipt` operation within corridor `corridor:sandbox:double-anchor-proofs-a`.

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
| Written examination | 60% | Closed-book sovereign written paper |
| Laboratory corridor assessment | 30% | Corridor, case, or workshop evaluation |
| Viva / case defence | 10% | Oral defence anchored to evidence and doctrine |

- Pass threshold: **60%** aggregate.
- Distinction threshold: **80%** aggregate.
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


## 9. Closing Statement

The Double Anchor & Proofs Associate credential establishes the sovereign floor for correct handling of the track's real subsystems, regulatory anchors, and evidence surfaces. The holder is examined on attributable understanding — not on decorative familiarity — and is expected to preserve that standard in every corridor act for the lifetime of the credential.

The candidate who holds this credential has demonstrated, under sovereign examination conditions, understanding of `DoubleAnchorReceipt`, `MerkleRoot`, `InclusionProof`, and the full track doctrine as described in this handbook. That understanding is the credential.

*End of handbook.*
