# KoreChain-DLT — Double Anchor & Proofs — Practitioner (KN-P-DLT-DAP) — Student Handbook

## 1. Abstract

This student handbook is the sovereign institutional textbook for the KoreChain-DLT Double Anchor & Proofs Practitioner credential (`KN-P-DLT-DAP`). It is authored from the production codebase and sovereign operating doctrine of the Kore Nation. The handbook carries candidates from prerequisite literacy to doctrinal and practical competence at the Practitioner tier.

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

The track is one of the five KoreChain-DLT tracks in the KoreChain-DLT programme. Each track has its own credential ladder (`associate`, `practitioner`, `engineer`, `architect`, `sovereign-auditor`); the Practitioner tier is one step in that ladder.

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

The Practitioner tier requires familiarity with all anchors; higher tiers require the ability to defend compliance posture in writing or viva. No operation on this corridor is exempt from the regulatory framework.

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

Within `KoreChain`, `MerkleRoot` makes the track's evidence and control surfaces reviewable during a Board or regulator inspection. At the Practitioner tier, candidates must be able to:

1. Locate a `MerkleRoot` record in the sovereign audit trail within three minutes of a panel request.
2. Explain which doctrinal pillar the record satisfies.
3. Defend the evidence provenance without reference to a colleague or external notes.

#### 4.1.6 `InclusionProof` as governance surface

`InclusionProof` represents: *Merkle path proving membership of a leaf in a root.*

At the Practitioner tier the candidate recognises `InclusionProof` when it appears in a viva scenario and can describe its relationship to the broader Double Anchor & Proofs governance surface, including the naming of the relevant module, the state code, and the doctrinal pillar.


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

Within `KoreChain.Validators`, `InclusionProof` makes the track's evidence and control surfaces reviewable during a Board or regulator inspection. At the Practitioner tier, candidates must be able to:

1. Locate a `InclusionProof` record in the sovereign audit trail within three minutes of a panel request.
2. Explain which doctrinal pillar the record satisfies.
3. Defend the evidence provenance without reference to a colleague or external notes.

#### 4.2.6 `ExclusionProof` as governance surface

`ExclusionProof` represents: *Proof that a claimed leaf is not in a committed root.*

At the Practitioner tier the candidate recognises `ExclusionProof` when it appears in a viva scenario and can describe its relationship to the broader Double Anchor & Proofs governance surface, including the naming of the relevant module, the state code, and the doctrinal pillar.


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

Within `PostgreSQL (Fabric.Data)`, `ExclusionProof` makes the track's evidence and control surfaces reviewable during a Board or regulator inspection. At the Practitioner tier, candidates must be able to:

1. Locate a `ExclusionProof` record in the sovereign audit trail within three minutes of a panel request.
2. Explain which doctrinal pillar the record satisfies.
3. Defend the evidence provenance without reference to a colleague or external notes.

#### 4.3.6 `ProofRetentionPolicy` as governance surface

`ProofRetentionPolicy` represents: *Retention schedule for proof artefacts per asset class.*

At the Practitioner tier the candidate recognises `ProofRetentionPolicy` when it appears in a viva scenario and can describe its relationship to the broader Double Anchor & Proofs governance surface, including the naming of the relevant module, the state code, and the doctrinal pillar.


### 4.4 Sovereign Evidence SLO Reference

Practitioners are expected to monitor SLO adherence in real time and act on breaches without escalation prompting. The following table is the operational SLO reference for the Double Anchor & Proofs track.

| Operation | SLO | Trigger on breach |
|---|---|---|
| Single-record write → `anchor_tx_id` populated | 90 seconds | `anchor_pending=true` flagged; compaction job re-submits |
| Batch compaction → all pending records anchored | 300 seconds | `anchor_failed` state; automatic `CASE_ELEVATED` |
| `ChainWitness` quorum achieved (3-of-5) | 60 minutes | Root enters `state_code=5` (STUCK); operator investigates unresponsive witnesses |
| `ProofRetentionPolicy` re-attestation | 24 months | Policy expires; Sovereign Auditor must re-sign before expiry |

The escalation ladder for SLO breaches is the practitioner's standing operating procedure:

1. `anchor_pending=true` beyond SLO → compaction job auto-retries.
2. Three failed retries → record enters `anchor_failed` → Sentinel opens `CASE_ELEVATED`.
3. `CASE_ELEVATED` unresolved within the defined review window → Sovereign Auditor engagement required.
4. Sovereign Auditor unable to resolve → `SovereignIntervention` path invoked.

**State code quick-reference**

| Code | Meaning |
|---:|---|
| 0 | REJECTED — operation refused; no record written |
| 1 | ACCEPTED — operation succeeded; record written and anchored |
| 3 | CANCELLED — record superseded by `ProofRevocation` or intervention |
| 5 | STUCK — operation pending; awaiting quorum or manual resolution |

There is no `LEGAL_HOLD` state code. Indefinite retention for Bond Court matters is achieved through `CASE_ELEVATED` with a `legal_hold_annotation` field on the case record. A practitioner who applies `deleted=true` or a custom state code on a sovereign evidence record is in direct breach of the LICK integrity requirement.


## 5. Concept Dictionary

### 5.1 `DoubleAnchorReceipt`

**Definition.** Pair (DB write, chain anchor) emitted atomically.

**Doctrinal anchor.** `DoubleAnchorReceipt` satisfies the pillar *'Atomic double-anchor — DB write and chain anchor as one receipt.'*.  At the Practitioner tier the candidate applys the sovereign meaning of this concept, locates it in `KoreChain`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `DoubleAnchorReceipt` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `DoubleAnchorReceipt` with `MerkleRoot` because both appear in `KoreChain`. They are distinct: `DoubleAnchorReceipt` is pair (DB write, chain anchor) emitted atomically while `MerkleRoot` is committed root over a block of sovereign events.

**Operational procedure.** To issue a `DoubleAnchorReceipt`, construct a LICK-signed envelope containing: `corridor_ref`, `persona_handle`, `payload_hash` (SHA-256 of the event payload), and `idempotency_key` (UUIDv4, client-generated). Submit via `POST /v1/double-anchor-proofs/korechain/anchor`. The response carries `state_code=1` (ACCEPTED), `doubleareceipt_id`, and `anchor_pending=true`. Poll `GET /v1/double-anchor-proofs/korechain/evidence/{doubleareceipt_id}` until `anchor_pending=false` and `anchor_tx_id` is populated. The record must not be treated as sovereign evidence until the anchor is confirmed and `anchor_tx_id` is non-null.

**Failure consequence.** If the DB write succeeds but the chain anchor is not submitted — for example due to network failure between the write and anchor submission — the double-anchor atomicity guarantee is broken. The record exists in the database but is not sovereign evidence. The practitioner detects the gap via `anchor_pending=true` during compaction, triggers re-anchoring, and logs the incident under the practitioner's persona handle. Gap persistence beyond three compaction cycles mandates `CASE_ELEVATED`.


### 5.2 `MerkleRoot`

**Definition.** Committed root over a block of sovereign events.

**Doctrinal anchor.** `MerkleRoot` satisfies the pillar *'Merkle root construction and witness retention.'*.  At the Practitioner tier the candidate applys the sovereign meaning of this concept, locates it in `KoreChain.Validators`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `MerkleRoot` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `MerkleRoot` with `InclusionProof` because both appear in `KoreChain.Validators`. They are distinct: `MerkleRoot` is committed root over a block of sovereign events while `InclusionProof` is merkle path proving membership of a leaf in a root.

**Operational procedure.** A `MerkleRoot` is produced by collecting all pending `HashChainLedger` leaf records in the current commit window, computing a binary Merkle tree over their SHA-256 hashes using the RFC 6962 leaf-hash construction (`H(0x00 || leaf_data)`), and submitting the root via `POST /v1/double-anchor-proofs/korechain_validators/anchor`. The submitted root must include: `root_hash`, `leaf_count`, `commit_window_start`, `commit_window_end`, and `corridor_ref`. The operation is not complete until `ChainWitness` quorum (minimum 3-of-5) is obtained and `anchor_tx_id` is populated within the 60-minute quorum SLO.

**Failure consequence.** A `MerkleRoot` record with `anchor_tx_id=null` after the SLO is a sovereign evidence gap for all events in the commit window. The practitioner must trigger the recovery procedure immediately: force a re-anchor via `POST /v1/double-anchor-proofs/korechain_validators/anchor` with the same root payload and a new `idempotency_key`. A `MerkleRoot` with `leaf_count=0` is valid (empty window) but must be documented in the audit log to prevent a gap misread by forensic tools.


### 5.3 `InclusionProof`

**Definition.** Merkle path proving membership of a leaf in a root.

**Doctrinal anchor.** `InclusionProof` satisfies the pillar *'Inclusion/exclusion proof production and verification.'*.  At the Practitioner tier the candidate applys the sovereign meaning of this concept, locates it in `PostgreSQL (Fabric.Data)`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `InclusionProof` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `InclusionProof` with `ExclusionProof` because both appear in `PostgreSQL (Fabric.Data)`. They are distinct: `InclusionProof` is merkle path proving membership of a leaf in a root while `ExclusionProof` is proof that a claimed leaf is not in a committed root.

**Operational procedure.** To generate an `InclusionProof`, retrieve the `leaf_id` and its position in the `HashChainLedger`, identify the `MerkleRoot` for the commit window containing that leaf, and invoke `ForensicReplayKit`: `POST /v1/forensic-replay/inclusion-proof?leaf_id={leaf_id}&root_id={root_id}`. The response carries `proof_path` (ordered sibling hash list), `leaf_hash`, `root_hash`, and `verified=true|false`. The proof is sovereign-certifiable only when `verified=true` and the `root_hash` matches an externally anchored `MerkleRoot` record with a populated `anchor_tx_id`.

**Failure consequence.** An `InclusionProof` returning `verified=false` from `ForensicReplayKit` indicates that the leaf is not provably a member of the stated root — the leaf data may have been altered, the root may be wrong, or the proof path is corrupted. The practitioner must open `CASE_ELEVATED` immediately, suspend corridor operations in the affected window, and commission a full forensic audit across all leaves in the window. No downstream proof derived from this root may be certified until the audit is complete.


### 5.4 `ExclusionProof`

**Definition.** Proof that a claimed leaf is not in a committed root.

**Doctrinal anchor.** `ExclusionProof` satisfies the pillar *'Proof retention, rotation, and revocation.'*.  At the Practitioner tier the candidate applys the sovereign meaning of this concept, locates it in `KoreChain`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `ExclusionProof` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `ExclusionProof` with `ProofRetentionPolicy` because both appear in `KoreChain`. They are distinct: `ExclusionProof` is proof that a claimed leaf is not in a committed root while `ProofRetentionPolicy` is retention schedule for proof artefacts per asset class.

**Operational procedure.** To generate an `ExclusionProof`, provide the event payload and target root to `ForensicReplayKit`: `POST /v1/forensic-replay/exclusion-proof?payload_hash={sha256_hash}&root_id={root_id}`. The response carries `leaf_found=true|false` and, when `leaf_found=false`, the non-membership certificate. An `ExclusionProof` is only valid when the response confirms `leaf_found=false` and the non-membership certificate is signed. A response where `leaf_found=true` means the event is in the root — the claim is false and must not be submitted.

**Failure consequence.** Submitting an `ExclusionProof` for an event that is provably in the committed root — i.e., `leaf_found=true` — is a false exclusion claim. When inadvertent, it is an evidence integrity breach requiring immediate `CASE_ELEVATED` and Sovereign Auditor review. When deliberate, it is a Bond of Honour infraction. The practitioner bears personal responsibility to confirm `leaf_found=false` before submitting any `ExclusionProof` to any tribunal, regulator, or internal proceeding.


### 5.5 `ProofRetentionPolicy`

**Definition.** Retention schedule for proof artefacts per asset class.

**Doctrinal anchor.** `ProofRetentionPolicy` satisfies the pillar *'Proof retention, rotation, and revocation.'*.  At the Practitioner tier the candidate applys the sovereign meaning of this concept, locates it in `KoreChain.Validators`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `ProofRetentionPolicy` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `ProofRetentionPolicy` with `ProofRevocation` because both appear in `KoreChain.Validators`. They are distinct: `ProofRetentionPolicy` is retention schedule for proof artefacts per asset class while `ProofRevocation` is documented revocation of a previously published proof.

**Operational procedure.** To review or update a `ProofRetentionPolicy`, query `GET /v1/proof-retention/policy?asset_class={class}`. The response carries `policy_id`, `asset_class`, `retention_days` (minimum 2555 — seven years), `bond_court_override=true|false`, and `reviewed_by`. To update a policy, submit `PATCH /v1/proof-retention/policy/{policy_id}` with the updated fields signed by the Sovereign Auditor. No policy change takes effect until the Sovereign Auditor co-signature is confirmed and the change is anchored on KoreChain.

**Failure consequence.** A `ProofRetentionPolicy` with `retention_days` below 2555 is a compliance breach under ISO 20022, Basel Committee, and ISO/IEC 27037. Any proof deleted under a non-compliant policy cannot be recovered. The practitioner who configures or applies a non-compliant policy must report the breach to the Sovereign Auditor within 24 hours of discovery; the Sovereign Auditor then determines which deleted records must be flagged as unrecoverable evidence gaps in the regulatory file.


### 5.6 `ProofRevocation`

**Definition.** Documented revocation of a previously published proof.

**Doctrinal anchor.** `ProofRevocation` satisfies the pillar *'Audit-chain integrity under institutional review.'*.  At the Practitioner tier the candidate applys the sovereign meaning of this concept, locates it in `PostgreSQL (Fabric.Data)`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `ProofRevocation` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `ProofRevocation` with `AnchorCompactor` because both appear in `PostgreSQL (Fabric.Data)`. They are distinct: `ProofRevocation` is documented revocation of a previously published proof while `AnchorCompactor` is periodic compaction of anchor artefacts into audit bundles.

**Operational procedure.** To revoke a previously published proof, submit `POST /v1/proof-revocation` with: `original_proof_id`, `revocation_reason` (one of: `DATA_CORRECTION`, `COURT_ORDER`, `SOVEREIGN_DIRECTIVE`), `revoked_by` (Sovereign Auditor persona handle), and `corridor_ref`. The operation creates a new record in `PostgreSQL (Fabric.Data)` with `state_code=3` (CANCELLED), linked to the original via `original_proof_ref`. The original proof record is NOT deleted — it remains in the audit trail. The revocation record must obtain `anchor_tx_id` within the SLO before it is considered sovereign evidence of revocation.

**Failure consequence.** A proof that should be revoked but is not — for example a proof withdrawn by court order — remains live in the audit trail and may be presented as valid evidence by any party who queries it. The practitioner must never accept `deleted=true` as a substitute for `ProofRevocation`. The `deleted=true` flag does not create a sovereign revocation record and does not satisfy ISO/IEC 27037 chain-of-custody. Only a correctly anchored `ProofRevocation` record with `state_code=3` and a populated `anchor_tx_id` constitutes valid sovereign revocation.


### 5.7 `AnchorCompactor`

**Definition.** Periodic compaction of anchor artefacts into audit bundles.

**Doctrinal anchor.** `AnchorCompactor` satisfies the pillar *'Evidence must survive Board, regulator, and sovereign-auditor scrutiny.'*.  At the Practitioner tier the candidate applys the sovereign meaning of this concept, locates it in `KoreChain`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `AnchorCompactor` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `AnchorCompactor` with `ChainWitness` because both appear in `KoreChain`. They are distinct: `AnchorCompactor` is periodic compaction of anchor artefacts into audit bundles while `ChainWitness` is independent observer co-signing external anchor confirmations.

**Operational procedure.** To query the last compaction run, issue `GET /v1/anchor-compactor/last-run?corridor_ref={ref}`. The response carries `run_id`, `completed_at`, `records_processed`, `bundles_emitted`, and `next_scheduled_at`. If compaction is overdue, force a run via `POST /v1/anchor-compactor/run` with `corridor_ref` and the Sovereign Auditor co-signature. The SLO for batch compaction is 300 seconds. If three consecutive compaction runs fail, all pending records enter `anchor_failed` state and `CASE_ELEVATED` is raised automatically.

**Failure consequence.** A failed compaction run means all `anchor_pending=true` records from the affected window are not yet committed to an `AuditBundleEnvelope`. They remain pending until the next successful run. If the failure persists across three attempts, the ISO/IEC 27037-compliant bundle is blocked and the records cannot be delivered to a legal demand within the 4-hour hot-access SLA. The practitioner must escalate to `CASE_ELEVATED` and notify the Sovereign Auditor before the access SLA expires.


### 5.8 `ChainWitness`

**Definition.** Independent observer co-signing external anchor confirmations.

**Doctrinal anchor.** `ChainWitness` satisfies the pillar *'Atomic double-anchor — DB write and chain anchor as one receipt.'*.  At the Practitioner tier the candidate applys the sovereign meaning of this concept, locates it in `KoreChain.Validators`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `ChainWitness` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `ChainWitness` with `HashChainLedger` because both appear in `KoreChain.Validators`. They are distinct: `ChainWitness` is independent observer co-signing external anchor confirmations while `HashChainLedger` is SHA-256 forward-chained audit log.

**Operational procedure.** `ChainWitness` quorum requires a minimum of 3-of-5 independent observers to co-sign an external anchor confirmation within the 60-minute quorum SLO. To query the current quorum state for a given root, issue `GET /v1/chain-witness/quorum?root_id={root_id}`. The response carries `witness_count`, `quorum_reached=true|false`, `co_signatures` (list), and `state_code`. If the quorum is not reached within 60 minutes, the root enters `state_code=5` (STUCK) and the practitioner must investigate the non-responsive witnesses and re-request their co-signatures.

**Failure consequence.** A `ChainWitness` pool where a single entity controls more than one observer role violates the independence requirement. Self-attesting roots — where the anchor submitter is also a co-signer — are a direct breach of the DEPENDABLE pillar. Under Basel Committee capital disclosure obligations, a `MerkleRoot` that did not achieve valid 3-of-5 independent quorum is not an acceptable capital record. The practitioner who discovers a self-attestation or quorum manipulation must open `CASE_ELEVATED` immediately and suspend further anchor submissions until the witness pool is re-validated.


### 5.9 `HashChainLedger`

**Definition.** SHA-256 forward-chained audit log.

**Doctrinal anchor.** `HashChainLedger` satisfies the pillar *'Merkle root construction and witness retention.'*.  At the Practitioner tier the candidate applys the sovereign meaning of this concept, locates it in `PostgreSQL (Fabric.Data)`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `HashChainLedger` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `HashChainLedger` with `RootCommitSchedule` because both appear in `PostgreSQL (Fabric.Data)`. They are distinct: `HashChainLedger` is SHA-256 forward-chained audit log while `RootCommitSchedule` is cadence at which roots are committed and externally anchored.

**Operational procedure.** To append a leaf to the `HashChainLedger`, submit the event payload to `POST /v1/hash-chain-ledger/append` with: `corridor_ref`, `event_payload_hash` (SHA-256 of the raw event), `prev_leaf_hash` (hash of the immediately preceding leaf, or `null` for the genesis leaf), and `idempotency_key`. The service validates that `prev_leaf_hash` matches the current chain tip; a mismatch returns HTTP 409 with `reason=chain_tip_mismatch`. On success, the response carries `leaf_id`, `leaf_hash` (computed), `position`, and `appended_at`.

**Failure consequence.** A `chain_tip_mismatch` error indicates either a concurrent write from another caller or an attempt to insert out of order. The practitioner must NOT manually patch the chain or skip the failing leaf. The correct response is to query the current chain tip (`GET /v1/hash-chain-ledger/tip?corridor_ref={ref}`), refresh `prev_leaf_hash`, and retry the append. If the mismatch persists after three retries, a chain-break event must be raised as `CASE_ELEVATED`. Per RFC 6962 append-only semantics, no record can be deleted or retroactively inserted; only a correctly ordered corrective leaf appended by the Sovereign Auditor can address a genuine chain break.


### 5.10 `RootCommitSchedule`

**Definition.** Cadence at which roots are committed and externally anchored.

**Doctrinal anchor.** `RootCommitSchedule` satisfies the pillar *'Inclusion/exclusion proof production and verification.'*.  At the Practitioner tier the candidate applys the sovereign meaning of this concept, locates it in `KoreChain`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `RootCommitSchedule` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `RootCommitSchedule` with `DisputeResolutionPack` because both appear in `KoreChain`. They are distinct: `RootCommitSchedule` is cadence at which roots are committed and externally anchored while `DisputeResolutionPack` is evidence bundle for cryptographic dispute resolution.

**Operational procedure.** `RootCommitSchedule` governs two SLO cycles: single-record write operations (90-second SLO) and batch compaction (300-second SLO). To query the last scheduled commit, issue `GET /v1/root-commit/last?corridor_ref={ref}`. The response carries `commit_id`, `committed_at`, `root_hash`, `anchor_tx_id`, and `next_scheduled_at`. If a scheduled commit has not executed by `next_scheduled_at`, the practitioner must investigate the scheduler and force a commit via `POST /v1/root-commit/force` with the Sovereign Auditor co-signature.

**Failure consequence.** A missed commit cycle creates an evidence gap for all events in the affected window. Every record whose `anchor_tx_id` was meant to be populated in that cycle remains at `anchor_pending=true`. This gap affects the compliance posture under all five regulatory anchors. The practitioner must either force the delayed commit or — if the commit cannot be executed — raise `CASE_ELEVATED` and document the gap explicitly so that any regulatory filing referencing events from the affected window is annotated accordingly.


### 5.11 `DisputeResolutionPack`

**Definition.** Evidence bundle for cryptographic dispute resolution.

**Doctrinal anchor.** `DisputeResolutionPack` satisfies the pillar *'Proof retention, rotation, and revocation.'*.  At the Practitioner tier the candidate applys the sovereign meaning of this concept, locates it in `KoreChain.Validators`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `DisputeResolutionPack` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `DisputeResolutionPack` with `ProofPortal` because both appear in `KoreChain.Validators`. They are distinct: `DisputeResolutionPack` is evidence bundle for cryptographic dispute resolution while `ProofPortal` is public-facing API emitting proofs with rate-limit and entitlement.

**Operational procedure.** To assemble a `DisputeResolutionPack`, the practitioner follows a five-step procedure: (1) Identify `corridor_ref` and the time window of the dispute. (2) Retrieve all relevant records from `PostgreSQL (Fabric.Data)` for the window. (3) Invoke `ForensicReplayKit` across those records and confirm `REPLAY_VERIFIED` for each; any `REPLAY_FAILED: raw_leaf_hash_mismatch` must be escalated before the pack is assembled. (4) Obtain the Sovereign Auditor's signature on the bundle manifest. (5) Submit the finalised pack with `state_code=1` to the dispute proceedings. A pack assembled without the Sovereign Auditor signature is inadmissible.

**Failure consequence.** A `DisputeResolutionPack` submitted without all five steps completed is inadmissible in Bond Court. If step 3 returns any `REPLAY_FAILED` result, the pack is tainted and must be held as `evidence_suspect=true` until the forensic issue is resolved. Submitting an `evidence_suspect=true` pack to a proceeding is a Bond of Honour infraction. The practitioner is personally accountable for the completeness and integrity of any pack they assemble, sign, or submit.


### 5.12 `ProofPortal`

**Definition.** Public-facing API emitting proofs with rate-limit and entitlement.

**Doctrinal anchor.** `ProofPortal` satisfies the pillar *'Proof retention, rotation, and revocation.'*.  At the Practitioner tier the candidate applys the sovereign meaning of this concept, locates it in `PostgreSQL (Fabric.Data)`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `ProofPortal` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `ProofPortal` with `AuditBundleEnvelope` because both appear in `PostgreSQL (Fabric.Data)`. They are distinct: `ProofPortal` is public-facing API emitting proofs with rate-limit and entitlement while `AuditBundleEnvelope` is signed audit bundle with proof metadata and scope.

**Operational procedure.** All `ProofPortal` requests must be LICK-signed. On receipt, the portal performs two checks: entitlement (does the requesting persona hold a valid corridor entitlement?) and rate-limit (has the persona exceeded the per-corridor request quota?). A request without a valid entitlement receives HTTP 403 with `reason=entitlement_not_found`. A request exceeding the rate limit receives HTTP 429 with a `Retry-After` header. Responses must never have `anchor_tx_id`, `chain_witness_ref`, or `state_code` stripped from the payload, including when the response is served from cache.

**Failure consequence.** A `ProofPortal` configuration that bypasses entitlement checks — for example by whitelisting all corridor traffic without per-persona validation — constitutes a silent entitlement bypass. Any proof delivered under a silent entitlement bypass is a disclosure event and must be reported to the Sovereign Auditor within 24 hours. A rate-limit bypass — where a persona exceeds quota without receiving HTTP 429 — is a `CASE_ELEVATED` event, triggers token revocation, and requires a full audit of all proofs delivered during the bypass window.



## 6. Regulatory Framework

### 6.1 ISO 20022 — asset tokenisation messaging

ISO 20022 governs the structured message format used across the Double Anchor & Proofs corridor. Every cross-corridor record must carry the `evidence_ref` field populated with the `doubleareceipt_id` or equivalent anchor reference; an empty `evidence_ref` in a cross-corridor record is a protocol violation and must be rejected at the gateway before the record is written.

Retention under ISO 20022 runs for seven years from the date of settlement or corridor close, whichever is later. A gap in the corridor evidence chain — any window where records exist without a corresponding anchored `MerkleRoot` — triggers `CASE_OPEN` for the affected period. Practitioners must be able to identify the `evidence_ref` field in a live record, confirm it is non-null, and demonstrate how to retrieve the corresponding `DoubleAnchorReceipt` from `KoreChain` by corridor reference and time window.


### 6.2 Basel Committee — cryptoasset prudential treatment

Basel Committee requirements apply to capital records touching the Double Anchor & Proofs corridor. Every capital record must achieve `ChainWitness` quorum — a minimum of 3-of-5 independent observers — before it is admissible as a capital disclosure record. A capital record with `witness_count` below 3 is incomplete and must be held pending quorum.

Availability SLA for capital records is 24 hours: any capital record that cannot be retrieved within 24 hours of a regulatory request is a Basel availability breach. Retention runs for seven years from the end of the reporting period. Practitioners must be able to query `GET /v1/chain-witness/quorum?root_id={root_id}` for a given capital record, confirm `quorum_reached=true` and `witness_count >= 3`, and demonstrate how to remediate a record that missed quorum.


### 6.3 NIST SP 800-107 (hash function security recommendations)

NIST SP 800-107 sets the cryptographic floor for all hash operations in the corridor. SHA-256 is the minimum acceptable algorithm; RSA-4096 in an HSM is the sovereign ceiling for signed artefacts. MD5 and SHA-1 are deprecated and must not appear in any new record; any `HashChainLedger` leaf or `MerkleRoot` computed using MD5 or SHA-1 must be quarantined immediately on detection.

The quarantine procedure is: (1) flag the affected records with `algorithm_deprecated=true`; (2) open `CASE_ELEVATED`; (3) invoke the re-hashing path only under a written sovereign waiver from the Sovereign Auditor. Re-hashing without a sovereign waiver is itself a breach. Practitioners must be able to verify the hash algorithm used for a given leaf record, identify deprecated algorithm usage in a forensic audit output, and describe the quarantine and waiver procedure without reference to notes.

The practical implication for `PostgreSQL (Fabric.Data)` operators is that every state transition must produce a signed record satisfying this anchor's requirements before it is considered sovereign evidence. A record with `anchor_pending=true` beyond the SLO triggers automatic escalation to `CASE_ELEVATED`.


### 6.4 RFC 6962 (Certificate Transparency, Merkle tree patterns)

RFC 6962 governs the append-only semantics of the `HashChainLedger`. No leaf record may be deleted, overwritten, or retroactively inserted. Any change to an existing record must be expressed as a new leaf — a corrective or revocation leaf — appended in correct sequence. A `ProofRevocation` record is the only valid mechanism for cancelling a previously published proof; deletion is not permitted.

`ForensicReplayKit` is the arbiter of RFC 6962 compliance. If a replay produces any result other than `REPLAY_VERIFIED`, the practitioner must treat it as a potential chain integrity breach and open `CASE_ELEVATED` immediately. A contradiction between a published `InclusionProof` and the current `HashChainLedger` state — for example, a leaf hash that was valid at proof issuance but no longer matches the chain — is a `CASE_ELEVATED` event. Practitioners must be able to reproduce this check using `ForensicReplayKit` and interpret its `leaf_found` and `verified` outputs under examination conditions.


### 6.5 ISO/IEC 27037 (digital evidence handling)

ISO/IEC 27037 governs the chain-of-custody for all sovereign evidence records in the corridor. Every record produced, transferred, or presented as evidence must be wrapped in an `AuditBundleEnvelope` — the standard ISO/IEC 27037-compliant discovery format used in the corridor. A record delivered outside an `AuditBundleEnvelope` does not satisfy chain-of-custody and is inadmissible.

Access SLAs under ISO/IEC 27037: hot records (age below seven years) must be retrievable within four hours of a legal demand; Bond Court matters carry indefinite retention and must remain accessible until the matter is formally closed by order of the Bond Court. The `deleted=true` flag does not constitute valid revocation and does not satisfy chain-of-custody — only a `ProofRevocation` record with `state_code=3` and a confirmed `anchor_tx_id` meets this standard. Practitioners must be able to assemble an `AuditBundleEnvelope` on demand, confirm that all records within it carry valid `anchor_tx_id` references, and defend the completeness of the bundle under examination.



## 7. Worked Exemplars

### 7.1 Normal-path exemplar

**Scenario.** A candidate submits a signed envelope to `KoreChain` requesting a `DoubleAnchorReceipt` operation within corridor `corridor:sandbox:double-anchor-proofs-p`.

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
| Written examination | 45% | Closed-book sovereign written paper |
| Laboratory corridor assessment | 40% | Corridor, case, or workshop evaluation |
| Viva / case defence | 15% | Oral defence anchored to evidence and doctrine |

- Pass threshold: **65%** aggregate.
- Distinction threshold: **82%** aggregate.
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

The Double Anchor & Proofs Practitioner credential establishes the sovereign floor for correct handling of the track's real subsystems, regulatory anchors, and evidence surfaces. The holder is examined on attributable understanding — not on decorative familiarity — and is expected to preserve that standard in every corridor act for the lifetime of the credential.

The candidate who holds this credential has demonstrated, under sovereign examination conditions, understanding of `DoubleAnchorReceipt`, `MerkleRoot`, `InclusionProof`, and the full track doctrine as described in this handbook. That understanding is the credential.

*End of handbook.*
