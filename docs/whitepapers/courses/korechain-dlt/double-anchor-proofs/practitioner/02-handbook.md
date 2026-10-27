# KoreChain-DLT — Double Anchor & Proofs — Practitioner (KN-P-DLT-DAP) — Student Handbook

## 1. Abstract

This student handbook is the sovereign institutional textbook for the KoreChain-DLT Double Anchor & Proofs Practitioner credential (`KN-P-DLT-DAP`, reference `KN-CM-DLT-DAP-P-001`). It is authored from the production codebase and sovereign operating doctrine of the Kore Nation. The handbook carries candidates from prerequisite literacy to doctrinal and practical competence at the Practitioner tier.

The handbook covers the three anchor modules — KoreChain, KoreChain.Validators, and PostgreSQL (Fabric.Data) — and the sovereign doctrine that binds them. Every concept is anchored to a named subsystem; every claim is referenced to production code or a sovereign standard. The handbook is the examiner's marking reference and the candidate's study text throughout the ten-week programme.

The handbook forms part of the six-artefact credential pack: `01-syllabus.md`, `02-handbook.md` (this document), `03-lab-runbook.md`, `04-mock-exam.md`, `05-case-scenarios.md`, and `06-instructor-guide.md`. All six artefacts together constitute the full credential pack and must be treated as an indivisible sovereign instrument.

The handbook adopts sovereign institutional prose throughout: third-person, formal present tense, British English. Commands appear in fenced code blocks. State machines and role matrices appear as tables. Doctrinal statements appear as numbered lists. No deviation from this presentational standard is acceptable in examination reproduction.

The Practitioner tier emphasises operational management: the practitioner manages the health, scheduling, and corrective maintenance of the double-anchor proof infrastructure on a routine basis. The practitioner executes SLO-breach responses, proof-rotation cycles, anchor-compaction scheduling, corridor-entitlement management, and evidence-completeness checks without requiring escalation for routine matters. Escalation judgment — knowing when a situation exceeds the practitioner's mandate — is itself an examined competency at this tier.


## 2. Sovereign Pillars

The six sovereign pillars of the Double Anchor & Proofs track are:

1. Atomic double-anchor — DB write and chain anchor as one receipt.
2. Merkle root construction and witness retention.
3. Inclusion/exclusion proof production and verification.
4. Proof retention, rotation, and revocation.
5. Evidence must survive Board, regulator, and sovereign-auditor scrutiny.
6. Audit-chain integrity under institutional review.

Every subsystem, concept, procedure, and assessment criterion in this handbook is traceable to one or more of these six pillars. Candidates who cannot articulate the pillar satisfied by a given operation cannot pass the Practitioner examination.


## 3. Doctrinal Context

### 3.1 Why the handbook is authored

The Kore Nation operates the Double Anchor & Proofs corridor as a sovereign instrument — not a commercial product, not an experimental feature, but a fiduciary instrument of sovereign settlement. The sovereign posture requires that practitioners understand, doctrinally, what they do when they act on this corridor: not merely which commands they execute, but which sovereign obligations those commands discharge, which pillar they reinforce, and which regulatory anchor they satisfy.

The handbook exists to inculcate that doctrinal understanding. The Board of Examiners marks candidates against it; faculty calibrate assessment rubrics against it; regulators and sovereign auditors observe its fidelity to the production codebase at each annual review cycle. No deviation from the handbook's doctrine is acceptable in examination, in production operation, or in regulatory submission.

Faculty are required to read this handbook in full before the first delivery session of any cohort. The handbook is the faculty's primary reference when resolving candidate disputes. Any perceived inconsistency between the handbook and the production codebase is escalated in writing to the Lead Faculty and from there to the Board of Examiners; it is never resolved by individual faculty interpretation.

### 3.2 The Double Anchor & Proofs track

The Double Anchor & Proofs track embodies the sovereign objective: *Anchor sovereign state to two independent ledgers and prove inclusion.* The track operates across three anchor modules:

- **KoreChain** — the primary sovereign control surface, responsible for atomically pairing each database write with a chain anchor, and for managing the `DoubleAnchorReceipt`, `ExclusionProof`, `AnchorCompactor`, `AuditBundleEnvelope`, and `RootCommitSchedule` service surfaces.
- **KoreChain.Validators** — the independent validation layer, responsible for constructing and committing `MerkleRoot` records, maintaining `ChainWitness` quorum, and managing `ProofRetentionPolicy`, `DisputeResolutionPack`, `ForensicReplayKit`, and `WitnessLedger` surfaces.
- **PostgreSQL (Fabric.Data)** — the sovereign data persistence layer, responsible for storing and serving `InclusionProof`, `ExclusionProof`, `ProofRevocation`, `HashChainLedger`, and `ProofPortal` surfaces.

KoreChain anchors every 15 minutes on the standard `RootCommitSchedule` cadence. Individual write operations carry a 90-second anchor SLO. Batch compaction operations carry a 300-second SLO. These SLOs are not aspirational targets — they are operational bounds whose breach triggers defined sovereign procedures.

The track is one of the five KoreChain-DLT tracks in the KoreChain-DLT programme. Each track has its own credential ladder (associate, practitioner, engineer, architect, sovereign-auditor). The Practitioner tier is positioned above associate and below engineer; it qualifies the holder for routine operational management of the track's infrastructure and for first-response incident handling, while reserving architecture decisions and independent audit to higher tiers.

### 3.3 Failure modes guarded against

The handbook is structured in part defensively — organised around the failure modes the Kore Nation guards against in this track. Each failure mode has a defending discipline; each discipline has a named subsystem; each subsystem is covered in the module deep-dives in section 4.

- **DoubleAnchorReceipt mishandling.** Pair (DB write, chain anchor) emitted atomically. Incorrect handling produces an evidence gap: a database record that exists but is not sovereign evidence because it has no chain anchor. The gap persists silently until a compaction run detects `anchor_pending=true` beyond SLO, at which point `CASE_ELEVATED` is raised automatically.
- **MerkleRoot mishandling.** Committed root over a block of sovereign events. A `MerkleRoot` without `ChainWitness` quorum is not sovereign evidence. All downstream `InclusionProof` records derived from a quorum-deficient root inherit the deficiency and are inadmissible until the root is remediated.
- **InclusionProof mishandling.** Merkle path proving membership of a leaf in a root. A proof that returns `verified=false` from `ForensicReplayKit` indicates chain-integrity corruption; corridor operations on the affected window must be suspended immediately.
- **ExclusionProof mishandling.** Proof that a claimed leaf is not in a committed root. Submitting an exclusion proof for a leaf that is provably in the root is a false-exclusion claim; when deliberate, it is a Bond of Honour infraction.
- **ProofRetentionPolicy mishandling.** Retention schedule for proof artefacts per asset class. A policy with `retention_days` below 2555 is a compliance breach under ISO 20022, Basel Committee, and ISO/IEC 27037. The practitioner who configures or applies a non-compliant policy bears personal regulatory liability.
- **ProofRevocation mishandling.** Documented revocation of a previously published proof. Using `deleted=true` as a substitute for a properly anchored `ProofRevocation` record is a chain-integrity breach. Only a `ProofRevocation` record with `state_code=3` and a populated `anchor_tx_id` constitutes valid sovereign revocation.

### 3.4 Regulatory posture

The track is anchored to five sovereign standards:

1. **ISO 20022** — asset tokenisation messaging. Governs message structure and retention for all tokenised-asset operations. Minimum retention 7 years.
2. **Basel Committee** — cryptoasset prudential treatment. Governs capital-adequacy records; `MerkleRoot` records used as capital evidence must achieve valid 3-of-5 `ChainWitness` quorum.
3. **NIST SP 800-107** — hash function security recommendations. Mandates SHA-256 or stronger for all `HashChainLedger` leaf construction; deprecates MD5 and SHA-1 absolutely.
4. **RFC 6962** — Certificate Transparency, Merkle tree patterns. Governs the append-only structure of `HashChainLedger`; any chain break (mismatched `prev_leaf_hash`) is a direct RFC 6962 violation.
5. **ISO/IEC 27037** — digital evidence handling. Governs chain-of-custody, admissibility, and hot-access SLA (4-hour delivery for records under active legal demand) for all sovereign evidence artefacts.

The Practitioner tier requires working familiarity with all five anchors: the practitioner must know which anchor applies to a given operation, what it requires, and what its retention period implies for day-to-day operations. The practitioner does not need to be able to draft regulatory submissions independently — that is an architect or sovereign-auditor competency — but must be able to identify which anchor is at risk in any given incident and respond accordingly.

### 3.5 Practitioner-tier position in the sovereign operating model

The practitioner occupies a defined position in the three-layer sovereign operating model:

- **Layer 1 — Operational (Practitioner).** Routine health checks, compaction scheduling, SLO monitoring, first-response incident handling, corrective actions within the practitioner's authorised mandate. The practitioner does not require escalation for operations that resolve within the defined SLO windows and do not create new evidence gaps.
- **Layer 2 — Oversight (Engineer / Architect).** Architecture changes, cross-corridor policy changes, sustained incident management beyond the practitioner's resolution window, module reconfiguration.
- **Layer 3 — Sovereign (Sovereign Auditor / Board).** Regulatory submissions, Bond Court matters, indefinite-retention decisions, Honour breach proceedings, quorum-deficiency remediation with retrospective regulatory notification.

A practitioner who acts unilaterally on a Layer 2 or Layer 3 matter — for example by manually patching an anchor record or deleting evidence without a `ProofRevocation` — is in breach of role. The practitioner's escalation obligation is itself an examined competency. Knowing when to escalate, and to whom, is as important as knowing how to execute routine operations.


## 4. Module Deep-Dives

### 4.1 KoreChain

#### 4.1.1 Purpose and charter

`KoreChain` is the sovereign primary anchor module within the Double Anchor & Proofs track. Its foundational responsibility is to pair each database write with a chain anchor atomically, producing a `DoubleAnchorReceipt` that is sovereign evidence from the moment the anchor transaction is confirmed. Its charter additionally encompasses compaction management (`AnchorCompactor`), exclusion proof production (`ExclusionProof`), audit bundle packaging (`AuditBundleEnvelope`), and commit scheduling (`RootCommitSchedule`).

Every production action on `KoreChain` is LICK-signed, timestamped, and anchored within the sovereign evidence SLO (90 seconds for write operations; 300 seconds for batch compactions). No operation completes as sovereign evidence without a populated `anchor_tx_id`. The only permitted exception is an `anchor_pending=true` record still within its SLO window; such records are not yet sovereign evidence and must not be released downstream until the anchor is confirmed.

#### 4.1.2 Subsystems and named components

| Component | Role | Pillar Satisfied |
|---|---|---|
| `DoubleAnchorReceipt` | Pair (DB write, chain anchor) emitted atomically | Atomic double-anchor — DB write and chain anchor as one receipt |
| `ExclusionProof` | Proof that a claimed leaf is not in a committed root | Proof retention, rotation, and revocation |
| `AnchorCompactor` | Periodic compaction of anchor artefacts into audit bundles | Evidence must survive Board, regulator, and sovereign-auditor scrutiny |
| `AuditBundleEnvelope` | Signed audit bundle with proof metadata and scope | Atomic double-anchor — DB write and chain anchor as one receipt |
| `RootCommitSchedule` | Cadence at which roots are committed and externally anchored | Proof retention, rotation, and revocation |
| `MerkleRoot` (secondary surface) | Committed root over a block of sovereign events | Merkle root construction and witness retention |

#### 4.1.3 Canonical data model

| Field | Type | Meaning | Retention |
|---|---|---|---|
| `korechain_id` | UUIDv4 PK | Primary identifier for this anchor record | 7 years |
| `corridor_ref` | varchar(64) | Corridor or routing reference | 7 years |
| `persona_ref` | varchar(128) | Responsible persona handle (LICK identity) | 7 years |
| `state_code` | smallint | Canonical state ordinal (0=REJECTED, 1=ACCEPTED, 3=CANCELLED, 5=STUCK) | 7 years |
| `evidence_ref` | varchar(256) | Signed artefact or witness record pointer | 7 years |
| `anchor_tx_id` | varchar(128) | KoreChain anchor transaction reference; null while `anchor_pending=true` | 7 years |
| `anchor_pending` | boolean | True if anchor SLO not yet met; false once `anchor_tx_id` is populated | 7 years |
| `recorded_at` | timestamptz | Timestamp of capture or state change; immutable after write | 7 years |
| `compaction_bundle_ref` | varchar(128) | Reference to the `AuditBundleEnvelope` that absorbed this record; null until compaction | 7 years |
| `idempotency_key` | UUIDv4 | Client-generated idempotency key; prevents duplicate anchor submissions | 7 years |

#### 4.1.4 Sovereign API surfaces

| Endpoint | Method | Purpose | Auth |
|---|---|---|---|
| `/v1/double-anchor-proofs/korechain/status` | GET | Corridor and module health check | LICK + corridor entitlement |
| `/v1/double-anchor-proofs/korechain/evidence/{id}` | GET | Retrieve a specific anchor record by `korechain_id` | LICK + corridor entitlement |
| `/v1/double-anchor-proofs/korechain/review` | POST | Submit an anchor record for review and state transition | LICK + corridor entitlement |
| `/v1/double-anchor-proofs/korechain/attest` | POST | Attest an anchor record after review | LICK + corridor entitlement |
| `/v1/double-anchor-proofs/korechain/anchor` | POST | Submit a new `DoubleAnchorReceipt` anchor request | LICK + corridor entitlement |
| `/v1/anchor-compactor/last-run` | GET | Query the last compaction run for a corridor | LICK + corridor entitlement |
| `/v1/anchor-compactor/run` | POST | Force a compaction run (requires Sovereign Auditor co-signature) | LICK + SA co-sig |

All endpoints require a valid LICK-signed `Authorization` header and an `X-Kore-Corridor` header matching the caller's corridor entitlement scope. Requests lacking either header are refused with HTTP 401 and a Sentinel `CASE_OPEN` on the calling persona. Requests with a valid LICK signature but an incorrect or absent corridor entitlement are refused with HTTP 403 and `reason=entitlement_not_found`.

#### 4.1.5 `MerkleRoot` in KoreChain context

`MerkleRoot` — committed root over a block of sovereign events — appears in `KoreChain` as a secondary governance surface. The root is constructed by `KoreChain.Validators` but is published and anchored via `KoreChain`'s anchor endpoint. The practitioner's operational responsibility on `KoreChain` with respect to `MerkleRoot` is:

1. Verify that the last root anchor for each corridor was submitted within the 15-minute `RootCommitSchedule` cadence.
2. Confirm that the root's `anchor_tx_id` is populated within 90 seconds of submission.
3. Identify any root in `anchor_pending=true` state beyond the SLO and trigger the compaction re-submission path.
4. In the event of a `ChainWitness` quorum failure, flag the root as `state_code=5` (STUCK) and escalate to the Layer 2 operator.

The practitioner does not modify `MerkleRoot` records directly; all root construction is delegated to `KoreChain.Validators`. The practitioner's role on `KoreChain` with respect to roots is monitoring, SLO enforcement, and escalation.

#### 4.1.6 Day-to-day practitioner operations on KoreChain

The practitioner's routine engagement with `KoreChain` consists of the following daily tasks:

**Morning health check.** Query `GET /v1/double-anchor-proofs/korechain/status` for each entrusted corridor. Confirm that: (a) `anchor_pending` count is zero or within the current compaction window; (b) the last `AnchorCompactor` run completed within schedule; (c) no `anchor_failed` records exist; (d) the module returns HTTP 200 with `status=HEALTHY`.

**Compaction window management.** Review the `RootCommitSchedule` for the day and confirm that no compaction window overlaps with a high-traffic settlement period. If a schedule conflict exists, co-ordinate with the Layer 2 operator before the window opens.

**SLO breach first response.** When a record enters `anchor_pending=true` beyond 90 seconds, confirm the compaction service is running and has queued the record for re-anchoring. Document the breach in the corridor's operational log with the `korechain_id`, persona, and timestamp. If three consecutive compaction attempts fail, escalate immediately per section 6.4.

**Evidence completeness check.** Before any regulatory submission or audit review, run the evidence-completeness protocol described in section 6.6. Confirm that all records in the submission window have a populated `anchor_tx_id` and that none are in `anchor_failed` state.


### 4.2 KoreChain.Validators

#### 4.2.1 Purpose and charter

`KoreChain.Validators` is the sovereign independent validation layer within the Double Anchor & Proofs track. Its primary responsibility is the construction, commitment, and witness-quorum management of `MerkleRoot` records. It also manages the `ChainWitness` pool, `ProofRetentionPolicy` governance, `DisputeResolutionPack` assembly, `ForensicReplayKit` operations, and `WitnessLedger` maintenance.

The independence of `KoreChain.Validators` from `KoreChain` is a sovereign design requirement. The validator layer must not share personnel, key material, or infrastructure with the primary anchor layer. Any arrangement in which the same entity controls both `KoreChain` and `KoreChain.Validators` violates the independence requirement and is a direct breach of the Basel Committee prudential standard.

Every production action on `KoreChain.Validators` is LICK-signed, timestamped, and anchored within the sovereign SLO. The `ChainWitness` quorum SLO is 60 minutes from root publication. A root that fails quorum within this window enters `state_code=5` (STUCK) and the practitioner must investigate the non-responsive witnesses.

#### 4.2.2 Subsystems and named components

| Component | Role | Pillar Satisfied |
|---|---|---|
| `MerkleRoot` | Committed root over a block of sovereign events | Merkle root construction and witness retention |
| `ChainWitness` | Independent observer co-signing external anchor confirmations | Atomic double-anchor — DB write and chain anchor as one receipt |
| `ProofRetentionPolicy` | Retention schedule for proof artefacts per asset class | Proof retention, rotation, and revocation |
| `DisputeResolutionPack` | Evidence bundle for cryptographic dispute resolution | Proof retention, rotation, and revocation |
| `ForensicReplayKit` | Tool reproducing a proof from raw ledger data | Merkle root construction and witness retention |
| `WitnessLedger` | Ledger of external anchor confirmations with independent signers | Inclusion/exclusion proof production and verification |
| `InclusionProof` (secondary surface) | Merkle path proving membership of a leaf in a root | Inclusion/exclusion proof production and verification |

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
| `witness_count` | smallint | Number of `ChainWitness` co-signatures obtained | 7 years |
| `quorum_reached` | boolean | True once 3-of-5 independent co-signatures are confirmed | 7 years |
| `root_hash` | char(64) | SHA-256 hex root hash of the committed Merkle tree | 7 years |
| `leaf_count` | integer | Number of events included in this root | 7 years |

#### 4.2.4 Sovereign API surfaces

| Endpoint | Method | Purpose | Auth |
|---|---|---|---|
| `/v1/double-anchor-proofs/korechain_validators/status` | GET | Module health check | LICK + corridor entitlement |
| `/v1/double-anchor-proofs/korechain_validators/evidence/{id}` | GET | Retrieve a specific validator record | LICK + corridor entitlement |
| `/v1/double-anchor-proofs/korechain_validators/review` | POST | Submit for review | LICK + corridor entitlement |
| `/v1/double-anchor-proofs/korechain_validators/attest` | POST | Attest a validated record | LICK + corridor entitlement |
| `/v1/double-anchor-proofs/korechain_validators/anchor` | POST | Submit a `MerkleRoot` anchor request | LICK + corridor entitlement |
| `/v1/chain-witness/quorum` | GET | Query quorum state for a root | LICK + corridor entitlement |
| `/v1/forensic-replay/inclusion-proof` | POST | Generate `InclusionProof` via `ForensicReplayKit` | LICK + corridor entitlement |
| `/v1/forensic-replay/exclusion-proof` | POST | Generate `ExclusionProof` via `ForensicReplayKit` | LICK + corridor entitlement |

#### 4.2.5 `InclusionProof` in KoreChain.Validators context

`InclusionProof` — a Merkle path proving membership of a leaf in a root — is a secondary surface on `KoreChain.Validators`. The validator module is the authority for all `InclusionProof` generation because it holds the `MerkleRoot` state and the `ForensicReplayKit` tooling. The practitioner's operational responsibility on this module with respect to `InclusionProof` is:

1. Confirm that `ForensicReplayKit` returns `REPLAY_VERIFIED` for all proofs submitted as sovereign evidence.
2. Monitor the proof generation queue and confirm that proofs are delivered within the corridor's configured proof-generation SLO.
3. Flag any proof returning `verified=false` immediately; open `CASE_ELEVATED`; suspend corridor operations in the affected window.
4. Confirm that the `root_hash` in each `InclusionProof` matches an externally anchored `MerkleRoot` record with a populated `anchor_tx_id`.

#### 4.2.6 Day-to-day practitioner operations on KoreChain.Validators

The practitioner's routine engagement with `KoreChain.Validators` includes:

**Witness quorum monitoring.** After each `MerkleRoot` anchor submission, poll `GET /v1/chain-witness/quorum?root_id={root_id}` until `quorum_reached=true` or the 60-minute SLO expires. Document each quorum check in the corridor operational log.

**Retention policy review.** At least monthly, query `GET /v1/proof-retention/policy?asset_class={class}` for each asset class on entrusted corridors. Confirm that `retention_days` is not below 2555. Confirm that `bond_court_override` is correctly set for any corridor with active Bond Court matters. Flag any approaching policy expiry to the Sovereign Auditor with at least 30 days notice.

**Forensic replay health check.** Weekly, run `ForensicReplayKit` on a sample of five randomly selected `InclusionProof` records for each corridor. Confirm `REPLAY_VERIFIED` for all five. Document the result in the corridor's weekly health report.

**Dispute resolution pack readiness.** Confirm that the `DisputeResolutionPack` assembly procedure in section 6.6 is executable for each entrusted corridor — that all required data sources are accessible and that the Sovereign Auditor co-signature mechanism is functioning.


### 4.3 PostgreSQL (Fabric.Data)

#### 4.3.1 Purpose and charter

`PostgreSQL (Fabric.Data)` is the sovereign data persistence layer within the Double Anchor & Proofs track. It is the authoritative store for `InclusionProof` records, the `HashChainLedger`, `ProofRevocation` records, and the `ProofPortal` API surface. It is also responsible for `ExclusionProof` persistence and the `WitnessLedger` (shared with `KoreChain.Validators`).

The persistence layer operates under append-only integrity constraints enforced at the database level. No record may be deleted; the `deleted` column is prohibited on sovereign tables. State changes are effected by appending new records with updated `state_code` values. The `HashChainLedger` enforces forward-chain integrity via a `prev_leaf_hash` column that is validated on every append; a mismatched `prev_leaf_hash` is rejected with HTTP 409 and `reason=chain_tip_mismatch`.

#### 4.3.2 Subsystems and named components

| Component | Role | Pillar Satisfied |
|---|---|---|
| `InclusionProof` | Merkle path proving membership of a leaf in a root | Inclusion/exclusion proof production and verification |
| `ExclusionProof` | Proof that a claimed leaf is not in a committed root | Proof retention, rotation, and revocation |
| `ProofRevocation` | Documented revocation of a previously published proof | Audit-chain integrity under institutional review |
| `HashChainLedger` | SHA-256 forward-chained audit log | Merkle root construction and witness retention |
| `ProofPortal` | Public-facing API emitting proofs with rate-limit and entitlement | Audit-chain integrity under institutional review |
| `WitnessLedger` | Ledger of external anchor confirmations with independent signers | Inclusion/exclusion proof production and verification |
| `ProofRetentionPolicy` (secondary) | Retention schedule for proof artefacts per asset class | Proof retention, rotation, and revocation |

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
| `prev_leaf_hash` | char(64) | SHA-256 of the preceding `HashChainLedger` leaf; enforces forward-chain integrity | 7 years |
| `leaf_hash` | char(64) | SHA-256 of this leaf's canonical payload | 7 years |
| `proof_path` | jsonb | Ordered sibling-hash list for `InclusionProof` verification | 7 years |
| `revocation_reason` | varchar(32) | One of DATA_CORRECTION, COURT_ORDER, SOVEREIGN_DIRECTIVE | 7 years |

#### 4.3.4 Sovereign API surfaces

| Endpoint | Method | Purpose | Auth |
|---|---|---|---|
| `/v1/double-anchor-proofs/postgresql_fabric_data/status` | GET | Module health check | LICK + corridor entitlement |
| `/v1/double-anchor-proofs/postgresql_fabric_data/evidence/{id}` | GET | Retrieve a specific persistence record | LICK + corridor entitlement |
| `/v1/double-anchor-proofs/postgresql_fabric_data/review` | POST | Submit for review | LICK + corridor entitlement |
| `/v1/double-anchor-proofs/postgresql_fabric_data/attest` | POST | Attest a record | LICK + corridor entitlement |
| `/v1/double-anchor-proofs/postgresql_fabric_data/anchor` | POST | Submit a persistence anchor | LICK + corridor entitlement |
| `/v1/hashchain-ledger/tip` | GET | Retrieve current chain tip (for leaf construction) | LICK + corridor entitlement |
| `/v1/hashchain-ledger/append` | POST | Append a new leaf to the `HashChainLedger` | LICK + corridor entitlement |
| `/v1/proof-revocation` | POST | Submit a `ProofRevocation` record | LICK + SA co-sig |
| `/v1/proof-portal/proofs/{id}` | GET | Public proof retrieval (rate-limited, entitlement-gated) | LICK + corridor entitlement |

#### 4.3.5 `ExclusionProof` in PostgreSQL (Fabric.Data) context

`ExclusionProof` — proof that a claimed leaf is not in a committed root — is a primary persistence surface on `PostgreSQL (Fabric.Data)`. The practitioner's operational responsibility with respect to `ExclusionProof` is:

1. Before generating any `ExclusionProof`, confirm via `ForensicReplayKit` that `leaf_found=false` for the target payload and root.
2. Never submit an `ExclusionProof` where `leaf_found=true`; this is a false-exclusion claim and constitutes a Bond of Honour infraction when deliberate.
3. Confirm that the `ExclusionProof` record obtains `anchor_tx_id` within the SLO before treating it as sovereign evidence.
4. Retain all `ExclusionProof` records for the minimum 7 years; for records relating to Bond Court matters, retention is indefinite.

#### 4.3.6 Day-to-day practitioner operations on PostgreSQL (Fabric.Data)

**HashChainLedger integrity check.** Daily, run the chain-tip verification query against the `HashChainLedger` for each entrusted corridor. Confirm that the most recent leaf's `prev_leaf_hash` matches the prior leaf's `leaf_hash`. Any mismatch is a chain-break and triggers immediate `CASE_ELEVATED`.

**ProofPortal rate-limit monitoring.** Monitor the `ProofPortal` access logs for each corridor. Confirm that no corridor has exceeded its per-hour rate limit. Investigate any 429 responses that indicate unusual access patterns; these may indicate an unauthorised proof-extraction attempt.

**ProofRevocation audit.** Weekly, query all `ProofRevocation` records for each corridor and confirm that: (a) each has a populated `anchor_tx_id`; (b) the `revocation_reason` is one of the three permitted values; (c) the original proof record is still present in the audit trail. Any `ProofRevocation` with `anchor_tx_id=null` beyond the SLO is a compliance gap.


### 4.4 Sovereign Evidence SLO Reference

Practitioners are expected to monitor SLO adherence in real time and act on breaches without external prompting. The following table is the operational SLO reference for the Double Anchor & Proofs track.

| Operation | SLO Window | Breach Trigger | Auto-Response | Practitioner Action |
|---|---|---|---|---|
| Single-record write → `anchor_tx_id` populated | 90 seconds | `anchor_pending=true` beyond 90s | Compaction job re-submits | Document breach; monitor re-submission |
| Batch compaction → all pending records anchored | 300 seconds | Three consecutive failures | `anchor_failed` state; `CASE_ELEVATED` auto-raised | Submit root-cause report within 24 hours |
| `ChainWitness` quorum achieved (3-of-5) | 60 minutes | Quorum not reached within SLO | Root enters `state_code=5` (STUCK) | Investigate non-responsive witnesses; escalate to Layer 2 |
| `MerkleRoot` commit (15-minute cadence) | 15 minutes | Commit missed | `RootCommitSchedule` flags overdue | Confirm compaction is running; document skip |
| `ProofRetentionPolicy` re-attestation | 24 months | Policy expires without renewal | Sovereign Auditor notified | Initiate re-attestation at least 30 days before expiry |
| Legal-demand hot-access delivery | 4 hours | Request received but not fulfilled within window | Escalation to Sovereign Auditor | Confirm `AuditBundleEnvelope` for affected records is packaged; deliver |

The escalation ladder for SLO breaches is the practitioner's standing operating procedure (see section 6.4 for the full response ladder).

**State code reference**

| Code | Meaning | Permitted transitions |
|---:|---|---|
| 0 | REJECTED — operation refused; no sovereign record written | Final |
| 1 | ACCEPTED — operation succeeded; `anchor_tx_id` populated | → 3 (via ProofRevocation) |
| 3 | CANCELLED — superseded by `ProofRevocation` or sovereign intervention | Final |
| 5 | STUCK — pending quorum or manual resolution | → 1 (on resolution); → 0 (on abandonment) |

There is no `LEGAL_HOLD` state code. Indefinite retention for Bond Court matters is achieved through `CASE_ELEVATED` with a `legal_hold_annotation` field on the Sentinel case record. A practitioner who applies `deleted=true` or an undocumented state code on any sovereign evidence record is in direct breach of the LICK integrity requirement and the RFC 6962 append-only obligation.


### 4.5 LICK Cryptographic Standards

The LICK (Ledger-Integrated Cryptographic Key) framework governs all signing, verification, and key-rotation operations on sovereign evidence artefacts. The practitioner must understand the following operational parameters:

| Parameter | Floor | Ceiling | Standard |
|---|---|---|---|
| Message authentication | HMAC-SHA256 | RSA-4096 HSM | NIST SP 800-107 |
| Leaf hash construction | SHA-256 (RFC 6962 prefix: `0x00 || leaf_data`) | SHA-512 | RFC 6962, NIST SP 800-107 |
| Envelope signature | HMAC-SHA256 with corridor-scoped key | RSA-4096 in HSM | NIST SP 800-107 |
| Key rotation cadence | At least every 24 months (aligned with credential re-attestation) | As required by Sovereign Auditor directive | ISO/IEC 27037 |
| Deprecated algorithms | MD5 — never | SHA-1 — never | NIST SP 800-107 |

The LICK floor is HMAC-SHA256; no operation on any sovereign evidence surface may use a weaker algorithm. The LICK ceiling for high-assurance operations (regulatory submission, Bond Court evidence packaging) is RSA-4096 in a hardware security module (HSM). Any key material stored outside an HSM for ceiling-class operations is a LICK breach.

The practitioner's routine responsibility is to confirm that the LICK key family handle for each entrusted corridor is current, that no key has expired, and that any key-rotation event is logged in the corridor's operational record and anchored on KoreChain within the standard 90-second write SLO.


## 5. Concept Dictionary

### 5.1 `DoubleAnchorReceipt`

**Definition.** Pair (DB write, chain anchor) emitted atomically.

**Doctrinal anchor.** `DoubleAnchorReceipt` satisfies the pillar *'Atomic double-anchor — DB write and chain anchor as one receipt.'* Every `DoubleAnchorReceipt` represents an atomic unit: the database record and its chain anchor are produced together or neither is sovereign evidence. A partial double-anchor — where the DB write exists but the chain anchor does not — is an evidence gap, not a partial success.

**Subsystem location.** `KoreChain` is the primary module for `DoubleAnchorReceipt`.

**Assessment signal.** Panels present scenarios where `DoubleAnchorReceipt` is missing or corrupted. The candidate names the subsystem, identifies the failure mode, states the recovery procedure (re-queue via compaction; document breach; three-failure escalation path), and cites the applicable regulatory anchor (ISO 20022).

**Common misreading.** Candidates sometimes conflate `DoubleAnchorReceipt` with `MerkleRoot` because both appear in `KoreChain`. They are distinct: `DoubleAnchorReceipt` is the atomic pair for a single event; `MerkleRoot` is the committed root over a whole block of events.

**Operational procedure.** To issue a `DoubleAnchorReceipt`:
1. Construct a LICK-signed envelope containing `corridor_ref`, `persona_handle`, `payload_hash` (SHA-256 of the event payload), and `idempotency_key` (client-generated UUIDv4).
2. Submit via `POST /v1/double-anchor-proofs/korechain/anchor`.
3. Confirm response carries `state_code=1` (ACCEPTED) and `anchor_pending=true`.
4. Poll `GET /v1/double-anchor-proofs/korechain/evidence/{id}` until `anchor_pending=false` and `anchor_tx_id` is populated.
5. Record the confirmed `anchor_tx_id` in the corridor operational log.
6. Do not release the record downstream as sovereign evidence until step 5 is complete.

**Failure consequence.** If the DB write succeeds but the chain anchor is not submitted — for example due to network failure between write and anchor submission — the double-anchor atomicity guarantee is broken. The practitioner detects the gap via `anchor_pending=true` during compaction, triggers re-anchoring, and logs the incident under the practitioner's persona handle. Gap persistence across three compaction cycles mandates `CASE_ELEVATED` and a 24-hour root-cause report to the Board of Examiners.

**Regulatory anchor.** ISO 20022 — asset tokenisation messaging (record retention; 7 years minimum).


### 5.2 `MerkleRoot`

**Definition.** Committed root over a block of sovereign events.

**Doctrinal anchor.** `MerkleRoot` satisfies the pillar *'Merkle root construction and witness retention.'* The root is the cryptographic commitment to an entire batch of events; it enables efficient membership proofs (via `InclusionProof`) and non-membership proofs (via `ExclusionProof`) without revealing or retaining all individual event payloads.

**Subsystem location.** `KoreChain.Validators` is the primary module for `MerkleRoot`.

**Assessment signal.** Panels test whether the candidate can distinguish the root from the proof: the root is the commitment; the proof is the path from a leaf to that root.

**Common misreading.** Candidates sometimes conflate `MerkleRoot` with `InclusionProof` because both appear in `KoreChain.Validators`. They are distinct: `MerkleRoot` is the batch commitment; `InclusionProof` is the per-leaf membership path.

**Operational procedure.** To verify an existing `MerkleRoot`:
1. Retrieve the record via `GET /v1/double-anchor-proofs/korechain_validators/evidence/{id}`.
2. Confirm `anchor_tx_id` is populated (root is anchored on KoreChain).
3. Confirm `quorum_reached=true` and `witness_count >= 3`.
4. Confirm `leaf_count` matches the number of events in the commit window.
5. If any of steps 2–4 fail, the root is not sovereign evidence; open `CASE_ELEVATED`.

**`MerkleRoot` construction (reference).** The binary Merkle tree is constructed over all pending `HashChainLedger` leaf records in the commit window using the RFC 6962 leaf-hash construction: `H(0x00 || leaf_data)`. Internal nodes use `H(0x01 || left_child || right_child)`. The root hash is the SHA-256 hex representation of the tree root.

**Failure consequence.** A `MerkleRoot` record with `anchor_tx_id=null` after the SLO is a sovereign evidence gap for all events in the commit window. A `MerkleRoot` with `witness_count < 3` is inadmissible under Basel Committee standards. A `MerkleRoot` with `leaf_count=0` (empty window) is valid and must be documented to prevent a gap misread by `ForensicReplayKit`.

**Regulatory anchor.** Basel Committee — cryptoasset prudential treatment; RFC 6962 — Merkle tree construction.


### 5.3 `InclusionProof`

**Definition.** Merkle path proving membership of a leaf in a root.

**Doctrinal anchor.** `InclusionProof` satisfies the pillar *'Inclusion/exclusion proof production and verification.'* An `InclusionProof` is the cryptographic demonstration that a specific event was included in a committed `MerkleRoot`. It enables any party with the root hash and the proof path to independently verify membership without access to the full event set.

**Subsystem location.** `PostgreSQL (Fabric.Data)` is the primary module for `InclusionProof` persistence; `KoreChain.Validators` generates the proof via `ForensicReplayKit`.

**Assessment signal.** Panels test whether the candidate can describe what `REPLAY_FAILED` means from `ForensicReplayKit` and what the immediate sovereign response is.

**Common misreading.** Candidates sometimes conflate `InclusionProof` with `ExclusionProof`. They are logical complements: `InclusionProof` asserts that the leaf *is* in the root; `ExclusionProof` asserts that it is *not*.

**Operational procedure.** To generate an `InclusionProof`:
1. Retrieve `leaf_id` and its position in the `HashChainLedger`.
2. Identify the `MerkleRoot` for the commit window containing that leaf.
3. Invoke `ForensicReplayKit`: `POST /v1/forensic-replay/inclusion-proof?leaf_id={leaf_id}&root_id={root_id}`.
4. Confirm the response carries `verified=true`, `proof_path` (ordered sibling-hash list), `leaf_hash`, and `root_hash`.
5. Confirm that the `root_hash` matches the anchored `MerkleRoot` record's `root_hash`.
6. The proof is sovereign-certifiable only when all of steps 4 and 5 pass.

**Failure consequence.** `verified=false` from `ForensicReplayKit` indicates a chain-integrity breach: the leaf data may have been altered, the root may be wrong, or the proof path is corrupted. The practitioner must open `CASE_ELEVATED` immediately, suspend corridor operations in the affected window, and commission a full forensic audit.

**Regulatory anchor.** NIST SP 800-107 — hash function security; RFC 6962 — Merkle tree proof construction.


### 5.4 `ExclusionProof`

**Definition.** Proof that a claimed leaf is not in a committed root.

**Doctrinal anchor.** `ExclusionProof` satisfies the pillar *'Proof retention, rotation, and revocation.'* An `ExclusionProof` is the cryptographic demonstration that a specific event was *not* included in a committed `MerkleRoot`. It is used when a party asserts that an event did not occur in a given time window; the proof is the non-membership certificate.

**Subsystem location.** `KoreChain` is the primary module for `ExclusionProof`.

**Assessment signal.** Panels test whether the candidate understands that submitting an `ExclusionProof` for a leaf that is provably in the root is a false-exclusion claim and a Bond of Honour infraction when deliberate.

**Common misreading.** Candidates sometimes invert the semantics of `InclusionProof` and `ExclusionProof`. The naming is definitive: inclusion proves the leaf *is* present; exclusion proves it *is not* present.

**Operational procedure.** To generate an `ExclusionProof`:
1. Invoke `ForensicReplayKit`: `POST /v1/forensic-replay/exclusion-proof?payload_hash={sha256_hash}&root_id={root_id}`.
2. Confirm the response carries `leaf_found=false` and a signed non-membership certificate.
3. If `leaf_found=true`, do not proceed — the event is in the root and an exclusion proof may not be submitted.
4. Retain both the `ForensicReplayKit` response and the non-membership certificate as evidence artefacts.
5. Submit the non-membership certificate anchored via `POST /v1/double-anchor-proofs/korechain/anchor`.

**Failure consequence.** Submitting an `ExclusionProof` where `leaf_found=true` is a false-exclusion claim. When inadvertent, it is an evidence integrity breach requiring immediate `CASE_ELEVATED` and Sovereign Auditor review. When deliberate, it is a Bond of Honour infraction. The practitioner bears personal responsibility to confirm `leaf_found=false` before submitting any `ExclusionProof` to any tribunal, regulator, or internal proceeding.

**Regulatory anchor.** RFC 6962 — non-membership proofs; ISO/IEC 27037 — digital evidence admissibility.


### 5.5 `ProofRetentionPolicy`

**Definition.** Retention schedule for proof artefacts per asset class.

**Doctrinal anchor.** `ProofRetentionPolicy` satisfies the pillar *'Proof retention, rotation, and revocation.'* The policy specifies the minimum number of days for which proof artefacts must be retained for each asset class. The sovereign floor is 2555 days (seven years). Bond Court matters and active regulatory dispute proceedings require indefinite retention.

**Subsystem location.** `KoreChain.Validators` is the primary module for `ProofRetentionPolicy` governance.

**Assessment signal.** Panels test whether the candidate knows the minimum retention days (2555) and the conditions under which retention extends beyond that minimum.

**Common misreading.** Candidates sometimes confuse the policy expiry cycle (24-month re-attestation) with the record retention period (minimum 2555 days). These are independent: the policy itself must be re-attested every 24 months, but the records it governs must be retained for at least 2555 days from creation.

**Operational procedure.** To review or update a `ProofRetentionPolicy`:
1. Query `GET /v1/proof-retention/policy?asset_class={class}`.
2. Confirm `retention_days >= 2555`.
3. Confirm `bond_court_override` is set correctly for corridors with active Bond Court matters.
4. Confirm `reviewed_by` reflects a current Sovereign Auditor persona handle.
5. To update, submit `PATCH /v1/proof-retention/policy/{policy_id}` with updated fields signed by the Sovereign Auditor.
6. No policy change takes effect until the SA co-signature is confirmed and the change is anchored on KoreChain.

**Failure consequence.** A `ProofRetentionPolicy` with `retention_days` below 2555 is a compliance breach under ISO 20022, Basel Committee, and ISO/IEC 27037. Any proof deleted under a non-compliant policy is an unrecoverable evidence gap. The practitioner who configures or applies a non-compliant policy must report the breach to the Sovereign Auditor within 24 hours of discovery.

**Regulatory anchor.** ISO 20022 — retention schedule; ISO/IEC 27037 — evidence retention obligations.


### 5.6 `ProofRevocation`

**Definition.** Documented revocation of a previously published proof.

**Doctrinal anchor.** `ProofRevocation` satisfies the pillar *'Audit-chain integrity under institutional review.'* Revocation is an append operation, not a deletion. The original proof record remains in the audit trail; the revocation record is the authoritative cancellation evidence. Only a `ProofRevocation` with `state_code=3` (CANCELLED) and a populated `anchor_tx_id` constitutes valid sovereign revocation.

**Subsystem location.** `PostgreSQL (Fabric.Data)` is the primary module for `ProofRevocation` persistence.

**Assessment signal.** Panels test whether the candidate knows that `deleted=true` is not a valid substitute for `ProofRevocation`. The correct answer always names the `state_code=3` requirement and the `anchor_tx_id` obligation.

**Common misreading.** Candidates sometimes assume that revoking a proof removes it from the audit trail. Revocation does not remove; it supersedes. The original record, the revocation record, and the anchor of the revocation record are all retained for the full 7-year minimum.

**Operational procedure.** To revoke a previously published proof:
1. Submit `POST /v1/proof-revocation` with: `original_proof_id`, `revocation_reason` (one of: `DATA_CORRECTION`, `COURT_ORDER`, `SOVEREIGN_DIRECTIVE`), `revoked_by` (Sovereign Auditor persona handle), and `corridor_ref`.
2. Confirm the response creates a new `ProofRevocation` record with `state_code=3` linked to the original via `original_proof_ref`.
3. Poll until `anchor_tx_id` is populated on the revocation record.
4. Document the revocation in the corridor operational log.
5. Notify any external parties who received the original proof; communicate the revocation anchor reference.

**Failure consequence.** A proof that should be revoked but is not remains live in the audit trail and may be presented as valid evidence. The practitioner must never accept `deleted=true` as a substitute. `deleted=true` does not create a sovereign revocation record and does not satisfy ISO/IEC 27037 chain-of-custody requirements.

**Regulatory anchor.** ISO/IEC 27037 — chain-of-custody for revoked evidence; ISO 20022 — record lifecycle management.


### 5.7 `AnchorCompactor`

**Definition.** Periodic compaction of anchor artefacts into audit bundles.

**Doctrinal anchor.** `AnchorCompactor` satisfies the pillar *'Evidence must survive Board, regulator, and sovereign-auditor scrutiny.'* Compaction is the process by which individually anchored records are assembled into signed `AuditBundleEnvelope` objects that are delivered to regulators, legal counterparties, or stored in long-term sovereign evidence repositories.

**Subsystem location.** `KoreChain` is the primary module for `AnchorCompactor`.

**Assessment signal.** Panels present scenarios where three consecutive compaction runs have failed. The candidate must state: (1) all pending records enter `anchor_failed` state; (2) Sentinel auto-raises `CASE_ELEVATED`; (3) the practitioner submits a root-cause report within 24 hours.

**Common misreading.** Candidates sometimes assume compaction is optional or background-only. Compaction is a sovereign obligation: without it, `anchor_pending=true` records cannot be assembled into `AuditBundleEnvelopes` and cannot be delivered within the 4-hour hot-access SLA.

**Operational procedure.** To monitor and manage `AnchorCompactor`:
1. Query `GET /v1/anchor-compactor/last-run?corridor_ref={ref}` each morning.
2. Confirm `completed_at` is within the expected schedule window (last run less than 15 minutes ago for corridors under the standard `RootCommitSchedule`).
3. Confirm `records_processed` matches the expected count for the window.
4. Confirm `bundles_emitted` is greater than zero for any window with records.
5. If compaction is overdue, investigate; if three runs have failed, `CASE_ELEVATED` will already be raised — submit root-cause report within 24 hours.
6. Force a compaction run only with Sovereign Auditor co-signature: `POST /v1/anchor-compactor/run`.

**Failure consequence.** Three consecutive failed compaction runs result in all pending records entering `anchor_failed` state, blocking the ISO/IEC 27037-compliant bundle assembly. Records cannot be delivered to a legal demand within the 4-hour hot-access SLA. The practitioner must escalate before the SLA expires.

**Regulatory anchor.** ISO/IEC 27037 — timely evidence delivery; ISO 20022 — bundle completeness.


### 5.8 `ChainWitness`

**Definition.** Independent observer co-signing external anchor confirmations.

**Doctrinal anchor.** `ChainWitness` satisfies the pillar *'Atomic double-anchor — DB write and chain anchor as one receipt.'* The witness pool provides the independence guarantee required by the Basel Committee standard: no single entity controls the assertion that a `MerkleRoot` is valid. The minimum quorum of 3-of-5 independent observers ensures that quorum manipulation requires the compromise of at least three independent parties.

**Subsystem location.** `KoreChain.Validators` is the primary module for `ChainWitness` management.

**Assessment signal.** Panels test the independence requirement. A `ChainWitness` pool where a single entity controls more than one observer role, or where the anchor submitter is also a co-signer, is a sovereignty breach.

**Common misreading.** Candidates sometimes assume that 3-of-5 means three out of the same five witnesses every time. The independence requirement means each observer must be genuinely independent; having five nominally different handles controlled by the same operator does not satisfy the requirement.

**Operational procedure.** To monitor `ChainWitness` quorum:
1. After each `MerkleRoot` anchor submission, query `GET /v1/chain-witness/quorum?root_id={root_id}`.
2. Poll until `quorum_reached=true` or the 60-minute SLO expires.
3. If `quorum_reached=false` at SLO expiry, the root enters `state_code=5` (STUCK).
4. Investigate non-responsive witnesses: confirm each witness's LICK key is current and their corridor entitlement is valid.
5. Re-request co-signatures from non-responsive witnesses; if a witness cannot be reached, escalate to the Layer 2 operator who manages the witness pool.
6. Do not derive `InclusionProof` or `ExclusionProof` records from a root in `state_code=5` until quorum is achieved or the root is superseded.

**Failure consequence.** A root without valid 3-of-5 quorum is inadmissible under Basel Committee standards. Self-attestation — where the anchor submitter is also a co-signer — is a direct breach of the independence requirement and mandates `CASE_ELEVATED` immediately.

**Regulatory anchor.** Basel Committee — independent verification of capital records; NIST SP 800-107 — key independence.


### 5.9 `HashChainLedger`

**Definition.** SHA-256 forward-chained audit log.

**Doctrinal anchor.** `HashChainLedger` satisfies the pillar *'Merkle root construction and witness retention.'* The ledger is the source-of-truth for all event payloads from which `MerkleRoot` records are constructed. Each leaf references its predecessor via `prev_leaf_hash`, forming a tamper-evident forward chain. Any alteration to a historical leaf breaks the chain at that point and is detectable by a chain-tip integrity check.

**Subsystem location.** `PostgreSQL (Fabric.Data)` is the primary module for `HashChainLedger`.

**Assessment signal.** Panels present a `chain_tip_mismatch` error. The candidate must: (1) retrieve the current chain tip; (2) re-construct the leaf with the updated `prev_leaf_hash`; (3) re-sign; (4) resubmit. Skipping the re-hash is a sovereign breach.

**Common misreading.** Candidates sometimes treat the `HashChainLedger` as a simple log. It is a cryptographically chained structure: each leaf's `prev_leaf_hash` is the SHA-256 of the prior leaf's `leaf_hash`. Appending out of sequence breaks the chain and is rejected with HTTP 409.

**Operational procedure.** To append a leaf to the `HashChainLedger`:
1. Retrieve the current chain tip: `GET /v1/hashchain-ledger/tip?corridor_ref={ref}`. Record `tip_leaf_hash` and `tip_position`.
2. Compute the new leaf's `leaf_hash`: `SHA-256(corridor_ref || persona_ref || payload_hash || recorded_at || tip_position+1)`.
3. Set `prev_leaf_hash` to `tip_leaf_hash`.
4. Sign the leaf payload with the LICK key family.
5. Submit: `POST /v1/hashchain-ledger/append` with the signed leaf.
6. On HTTP 409 (`chain_tip_mismatch`): retrieve the updated tip and repeat from step 1.

**Failure consequence.** A chain break — where `prev_leaf_hash` at position N does not match `leaf_hash` at position N-1 — is a direct RFC 6962 violation. All `InclusionProof` records for leaves in the affected range are potentially compromised. The practitioner must open `CASE_ELEVATED` immediately, preserve the raw chain-tip audit and break evidence, and not attempt to manually re-link without Sovereign Auditor authorisation.

**Regulatory anchor.** RFC 6962 — append-only log integrity; NIST SP 800-107 — SHA-256 mandatory for leaf construction.


### 5.10 `RootCommitSchedule`

**Definition.** Cadence at which roots are committed and externally anchored.

**Doctrinal anchor.** `RootCommitSchedule` satisfies the pillar *'Proof retention, rotation, and revocation.'* The schedule governs how often `KoreChain.Validators` collects pending `HashChainLedger` leaves, constructs a `MerkleRoot`, and anchors it on KoreChain. The standard cadence on the Double Anchor & Proofs track is every 15 minutes. Missed commits create evidence gaps for all events that were due to be included in the missed window.

**Subsystem location.** `KoreChain` is the primary module for `RootCommitSchedule` monitoring and enforcement.

**Assessment signal.** Panels test the two SLO windows governed by `RootCommitSchedule`: the 90-second write SLO for individual anchor writes, and the 300-second batch compaction SLO for `AnchorCompactor` cycles.

**Common misreading.** Candidates sometimes conflate the 15-minute commit cadence with the 90-second anchor SLO. These are independent: the 15-minute cadence determines how often a root is committed; the 90-second SLO determines how quickly each individual operation's anchor is confirmed.

**Operational procedure.** To verify `RootCommitSchedule` adherence:
1. Query the compaction run history: `GET /v1/anchor-compactor/last-run?corridor_ref={ref}`.
2. Confirm that `completed_at` is within the last 15 minutes.
3. Confirm that `next_scheduled_at` is no more than 15 minutes in the future.
4. Any gap in the run history indicates a missed commit; investigate immediately.
5. Document all missed commits in the corridor operational log with timestamps and root causes.

**Failure consequence.** A missed commit means all events in the missed window remain in `anchor_pending=true` beyond the SLO. Any downstream reliance on those records as committed evidence is invalid until a subsequent successful commit closes the gap. If the gap persists across three consecutive missed commits, `CASE_ELEVATED` is raised and the Sovereign Auditor must attest the gap before subsequent evidence from the affected corridor can be relied upon.

**Regulatory anchor.** ISO 20022 — operational continuity; Basel Committee — timely capital records.


### 5.11 `DisputeResolutionPack`

**Definition.** Evidence bundle for cryptographic dispute resolution.

**Doctrinal anchor.** `DisputeResolutionPack` satisfies the pillar *'Proof retention, rotation, and revocation.'* The pack is a formally assembled collection of evidence artefacts that supports the cryptographic resolution of a corridor dispute, regulatory inquiry, or Bond Court proceeding. It must be complete, independently verifiable, and assembled in the defined five-step procedure.

**Subsystem location.** `KoreChain.Validators` is the primary module for `DisputeResolutionPack` assembly.

**Assessment signal.** Panels test whether the candidate knows the five-step assembly procedure and what constitutes an inadmissible pack. A pack submitted without `REPLAY_VERIFIED` from `ForensicReplayKit` is incomplete and inadmissible.

**Five-step assembly procedure:**
1. Identify `corridor_ref` and the time window under dispute.
2. Retrieve all `HashChainLedger`, `InclusionProof`, `ExclusionProof`, and `MerkleRoot` records in the window.
3. Run `ForensicReplayKit` on each record; confirm `REPLAY_VERIFIED` for all.
4. Obtain Sovereign Auditor countersignature on the assembled pack.
5. Record the pack closure with `state_code=1` (ACCEPTED) and anchor it on KoreChain.

**Failure consequence.** A `DisputeResolutionPack` submitted without completing all five steps is doctrinally incomplete. Bond Court will not accept it. The submitting party bears the burden of recall and resubmission; the original submission is a Bond of Honour infraction if done knowingly.

**Regulatory anchor.** ISO/IEC 27037 — admissibility of digital evidence bundles.


### 5.12 `ProofPortal`

**Definition.** Public-facing API emitting proofs with rate-limit and entitlement.

**Doctrinal anchor.** `ProofPortal` satisfies the pillar *'Audit-chain integrity under institutional review.'* The portal is the externally accessible surface through which regulators, counterparties, and auditors retrieve sovereign proofs. It enforces corridor entitlement checks and per-corridor rate limits to prevent unauthorised bulk extraction.

**Subsystem location.** `PostgreSQL (Fabric.Data)` is the primary module for `ProofPortal`.

**Assessment signal.** Panels test the HTTP response codes: HTTP 403 for missing entitlement (`reason=entitlement_not_found`); HTTP 429 for rate-limit breach (with `Retry-After` header).

**Operational procedure.** The practitioner monitors `ProofPortal` access logs daily for:
- Unusual request volume patterns that may indicate bulk extraction.
- 429 responses that indicate rate-limit pressure; investigate whether the requesting party has legitimate high-volume needs and whether their corridor entitlement should be adjusted.
- 403 responses that indicate access attempts from unauthorised personas; open Sentinel case if pattern is sustained.

**Regulatory anchor.** ISO 20022 — controlled data dissemination; ISO/IEC 27037 — evidence access audit trail.


### 5.13 `AuditBundleEnvelope`

**Definition.** Signed audit bundle with proof metadata and scope.

**Doctrinal anchor.** `AuditBundleEnvelope` satisfies the pillar *'Atomic double-anchor — DB write and chain anchor as one receipt.'* An `AuditBundleEnvelope` is the packaging that enables delivery of sovereign evidence records to external parties (regulators, auditors, Bond Court). It carries: the records, their proof paths, the `MerkleRoot` references, the `anchor_tx_id` values, and a Sovereign Auditor co-signature. Any bundle without a populated Sovereign Auditor co-signature is inadmissible.

**Subsystem location.** `KoreChain` is the primary module for `AuditBundleEnvelope` assembly and signing.

**Assessment signal.** Panels test the contents of a complete `AuditBundleEnvelope`. The candidate lists: records, proof paths, root references, anchor transaction IDs, scope statement, and SA co-signature.

**Operational procedure.** `AuditBundleEnvelope` objects are produced by the `AnchorCompactor` automatically when a compaction run completes. The practitioner confirms: (1) all records in the bundle have populated `anchor_tx_id` values; (2) the Sovereign Auditor co-signature is present; (3) the bundle scope statement correctly identifies the corridor and time window. Delivery of a bundle is via secure channel; the delivery event itself must be logged in the corridor operational record.

**Regulatory anchor.** ISO/IEC 27037 — evidence packaging and delivery; ISO 20022 — bundle scope and completeness.


### 5.14 `ForensicReplayKit`

**Definition.** Tool reproducing a proof from raw ledger data.

**Doctrinal anchor.** `ForensicReplayKit` satisfies the pillar *'Merkle root construction and witness retention.'* The kit enables independent verification of any `InclusionProof` or `ExclusionProof` by reconstructing the proof from raw `HashChainLedger` data, without relying on stored proof paths. This independence is critical: a proof whose replay diverges from its stored path indicates data mutation between publication and review.

**Subsystem location.** `KoreChain.Validators` is the primary module for `ForensicReplayKit`.

**Assessment signal.** Panels present `REPLAY_FAILED: raw_leaf_hash_mismatch`. The candidate identifies this as a potential chain-integrity breach, not a system error, and states the correct response: (1) do not release downstream evidence; (2) open `CASE_ELEVATED`; (3) preserve the raw replay output; (4) do not attempt manual correction.

**Operational procedure.** Weekly forensic health check:
```bash
korecli forensic-replay verify \
  --corridor corridor:sandbox:double-anchor-proofs-p \
  --sample-size 5 \
  --out ./evidence/weekly-forensic-check-$(date +%Y%m%d).json
```
Confirm all five sampled proofs return `REPLAY_VERIFIED`. Document the result in the corridor weekly health report.

**Regulatory anchor.** NIST SP 800-107 — independent hash verification; RFC 6962 — proof integrity.


### 5.15 `WitnessLedger`

**Definition.** Ledger of external anchor confirmations with independent signers.

**Doctrinal anchor.** `WitnessLedger` satisfies the pillar *'Inclusion/exclusion proof production and verification.'* The ledger is the persistent record of all `ChainWitness` co-signatures for every `MerkleRoot` anchor. It is the authoritative source for quorum verification: an assertion that quorum was achieved must be backed by a `WitnessLedger` record showing at least three independent co-signatures.

**Subsystem location.** `PostgreSQL (Fabric.Data)` is the primary persistence module for `WitnessLedger`; `KoreChain.Validators` manages the quorum logic.

**Assessment signal.** Panels test whether the candidate can verify quorum from the `WitnessLedger` rather than merely accepting `quorum_reached=true`. The candidate must also know that a `WitnessLedger` entry from a non-independent signer (controlled by the same entity as the anchor submitter) is invalid.

**Operational procedure.** To verify `WitnessLedger` integrity for a given root:
1. Query `GET /v1/chain-witness/quorum?root_id={root_id}`.
2. Examine the `co_signatures` list; confirm each signer's persona handle is independently registered.
3. Confirm no persona handle appears more than once.
4. Confirm no signer persona is also the anchor submitter for the same root.
5. If any of these checks fail, the quorum record is invalid; open `CASE_ELEVATED`.

**Regulatory anchor.** Basel Committee — independent witness requirement for capital records; ISO/IEC 27037 — independent attestation.


## 5. Concept Dictionary

### 5.1 `DoubleAnchorReceipt`

**Definition.** Pair (DB write, chain anchor) emitted atomically.

**Doctrinal anchor.** `DoubleAnchorReceipt` satisfies the pillar *'Atomic double-anchor — DB write and chain anchor as one receipt.'* Every `DoubleAnchorReceipt` represents an atomic unit: the database record and its chain anchor are produced together or neither is sovereign evidence. A partial result — where the DB write exists but the chain anchor does not — is an evidence gap.

**Subsystem location.** `KoreChain`.

**Assessment signal.** Panels present scenarios where `DoubleAnchorReceipt` is missing. The candidate names the subsystem, identifies the failure mode, states the recovery procedure, and cites the applicable regulatory anchor (ISO 20022).

**Common misreading.** Candidates conflate `DoubleAnchorReceipt` with `MerkleRoot` because both appear in `KoreChain`. They are distinct: `DoubleAnchorReceipt` is the atomic pair for a single event; `MerkleRoot` is the committed root over an entire block of events.

**Operational procedure.**
1. Construct a LICK-signed envelope: `corridor_ref`, `persona_handle`, `payload_hash` (SHA-256 of the event payload), `idempotency_key` (UUIDv4).
2. Submit via `POST /v1/double-anchor-proofs/korechain/anchor`.
3. Confirm response carries `state_code=1` (ACCEPTED) and `anchor_pending=true`.
4. Poll `GET /v1/double-anchor-proofs/korechain/evidence/{id}` until `anchor_pending=false` and `anchor_tx_id` is populated.
5. Record the confirmed `anchor_tx_id` in the corridor operational log.
6. Do not release the record downstream as sovereign evidence until step 5 is complete.

**Failure consequence.** If the DB write succeeds but the chain anchor is not submitted, the atomicity guarantee is broken. The practitioner detects the gap via `anchor_pending=true` during compaction, triggers re-anchoring, and logs the incident under their persona handle. Gap persistence across three compaction cycles mandates `CASE_ELEVATED` and a 24-hour root-cause report.

**Regulatory anchor.** ISO 20022 — asset tokenisation messaging; 7-year minimum retention.


### 5.2 `MerkleRoot`

**Definition.** Committed root over a block of sovereign events.

**Doctrinal anchor.** `MerkleRoot` satisfies the pillar *'Merkle root construction and witness retention.'* The root is the cryptographic commitment to an entire batch of events, enabling efficient membership proofs (`InclusionProof`) and non-membership proofs (`ExclusionProof`) without retaining all individual event payloads.

**Subsystem location.** `KoreChain.Validators` (primary). Also appears as a secondary governance surface on `KoreChain`.

**Assessment signal.** Panels test whether the candidate can distinguish the root from the proof: the root is the commitment; the proof is the path from a leaf to that root.

**Common misreading.** Candidates conflate `MerkleRoot` with `InclusionProof` because both appear in `KoreChain.Validators`. The root is the batch commitment; the inclusion proof is the per-leaf membership path.

**RFC 6962 construction.** The binary Merkle tree is constructed over all pending `HashChainLedger` leaves using: leaf nodes `H(0x00 || leaf_data)`; internal nodes `H(0x01 || left_child || right_child)`. The root hash is the SHA-256 hex representation of the tree root.

**Operational verification.**
1. Retrieve the record via `GET /v1/double-anchor-proofs/korechain_validators/evidence/{id}`.
2. Confirm `anchor_tx_id` is populated.
3. Confirm `quorum_reached=true` and `witness_count >= 3`.
4. Confirm `leaf_count` matches the expected events in the commit window.
5. Any failure in steps 2–4 means the root is not sovereign evidence; open `CASE_ELEVATED`.

**Failure consequence.** A `MerkleRoot` with `anchor_tx_id=null` after the SLO is a sovereign evidence gap for all events in the commit window. A root with `witness_count < 3` is inadmissible under Basel Committee standards.

**Regulatory anchor.** Basel Committee — cryptoasset prudential treatment; RFC 6962 — Merkle tree construction.


### 5.3 `InclusionProof`

**Definition.** Merkle path proving membership of a leaf in a root.

**Doctrinal anchor.** `InclusionProof` satisfies the pillar *'Inclusion/exclusion proof production and verification.'* An `InclusionProof` enables any party with the root hash and the proof path to independently verify that a specific event was included in a committed `MerkleRoot`.

**Subsystem location.** `PostgreSQL (Fabric.Data)` (persistence); `KoreChain.Validators` (generation via `ForensicReplayKit`).

**Operational procedure.**
1. Retrieve `leaf_id` and its position in the `HashChainLedger`.
2. Identify the `MerkleRoot` for the commit window containing that leaf.
3. Invoke `ForensicReplayKit`: `POST /v1/forensic-replay/inclusion-proof?leaf_id={leaf_id}&root_id={root_id}`.
4. Confirm response carries `verified=true`, `proof_path`, `leaf_hash`, and `root_hash`.
5. Confirm that `root_hash` matches the anchored `MerkleRoot` record.
6. The proof is sovereign-certifiable only when all checks in steps 4 and 5 pass.

**Failure consequence.** `verified=false` from `ForensicReplayKit` indicates a chain-integrity breach. The practitioner must open `CASE_ELEVATED` immediately, suspend corridor operations in the affected window, and commission a full forensic audit.

**Regulatory anchor.** NIST SP 800-107 — hash function security; RFC 6962 — Merkle tree proof construction.


### 5.4 `ExclusionProof`

**Definition.** Proof that a claimed leaf is not in a committed root.

**Doctrinal anchor.** `ExclusionProof` satisfies the pillar *'Proof retention, rotation, and revocation.'* An `ExclusionProof` is the cryptographic demonstration that a specific event was not included in a committed `MerkleRoot`. It is used when a party asserts that an event did not occur in a given time window.

**Subsystem location.** `KoreChain` (primary).

**Operational procedure.**
1. Invoke `ForensicReplayKit`: `POST /v1/forensic-replay/exclusion-proof?payload_hash={sha256_hash}&root_id={root_id}`.
2. Confirm response carries `leaf_found=false` and a signed non-membership certificate.
3. If `leaf_found=true`, do not proceed — an exclusion proof may not be submitted for a leaf that is provably in the root.
4. Submit the non-membership certificate anchored via `POST /v1/double-anchor-proofs/korechain/anchor`.

**Failure consequence.** Submitting an `ExclusionProof` where `leaf_found=true` is a false-exclusion claim. When inadvertent, it is an evidence integrity breach requiring immediate `CASE_ELEVATED`. When deliberate, it is a Bond of Honour infraction. The practitioner bears personal responsibility for confirming `leaf_found=false`.

**Regulatory anchor.** RFC 6962 — non-membership proofs; ISO/IEC 27037 — digital evidence admissibility.


### 5.5 `ProofRetentionPolicy`

**Definition.** Retention schedule for proof artefacts per asset class.

**Doctrinal anchor.** `ProofRetentionPolicy` satisfies the pillar *'Proof retention, rotation, and revocation.'* The policy specifies the minimum days for which proof artefacts must be retained per asset class. The sovereign floor is 2555 days (seven years). Bond Court matters require indefinite retention.

**Subsystem location.** `KoreChain.Validators` (primary).

**Assessment signal.** Panels test the minimum retention days (2555) and conditions for extended retention.

**Common misreading.** The policy's 24-month re-attestation cycle is independent of the record retention period. The policy must be re-attested every 24 months; records governed by it must be retained for at least 2555 days.

**Operational procedure.**
1. Query `GET /v1/proof-retention/policy?asset_class={class}`.
2. Confirm `retention_days >= 2555`.
3. Confirm `bond_court_override` is correctly set for corridors with active Bond Court matters.
4. Confirm `reviewed_by` is a current Sovereign Auditor persona handle.
5. Flag any policy with fewer than 30 days until its 24-month re-attestation deadline to the Sovereign Auditor.

**Failure consequence.** A policy with `retention_days < 2555` is a compliance breach. Any proof deleted under a non-compliant policy is an unrecoverable evidence gap. Report to the Sovereign Auditor within 24 hours of discovery.

**Regulatory anchor.** ISO 20022 — retention schedule; ISO/IEC 27037 — evidence retention obligations.


### 5.6 `ProofRevocation`

**Definition.** Documented revocation of a previously published proof.

**Doctrinal anchor.** `ProofRevocation` satisfies the pillar *'Audit-chain integrity under institutional review.'* Revocation is an append operation, not a deletion. The original proof record remains in the audit trail; the revocation record is the authoritative cancellation evidence.

**Subsystem location.** `PostgreSQL (Fabric.Data)` (primary).

**Common misreading.** `deleted=true` is not a valid substitute for `ProofRevocation`. The `deleted=true` flag does not create a sovereign revocation record and does not satisfy ISO/IEC 27037 chain-of-custody. Only a `ProofRevocation` record with `state_code=3` (CANCELLED) and a populated `anchor_tx_id` constitutes valid sovereign revocation.

**Operational procedure.**
1. Submit `POST /v1/proof-revocation` with: `original_proof_id`, `revocation_reason` (one of `DATA_CORRECTION`, `COURT_ORDER`, `SOVEREIGN_DIRECTIVE`), `revoked_by` (SA persona handle), and `corridor_ref`.
2. Confirm the response creates a new record with `state_code=3` linked to the original via `original_proof_ref`.
3. Poll until `anchor_tx_id` is populated on the revocation record.
4. Document in the corridor operational log.
5. Notify all external parties who received the original proof; communicate the revocation anchor reference.

**Failure consequence.** A proof that should be revoked but is not remains live in the audit trail. `deleted=true` does not constitute revocation. Only a properly anchored `ProofRevocation` with `state_code=3` satisfies the regulatory requirement.

**Regulatory anchor.** ISO/IEC 27037 — chain-of-custody for revoked evidence; ISO 20022 — record lifecycle management.


### 5.7 `AnchorCompactor`

**Definition.** Periodic compaction of anchor artefacts into audit bundles.

**Doctrinal anchor.** `AnchorCompactor` satisfies the pillar *'Evidence must survive Board, regulator, and sovereign-auditor scrutiny.'* Compaction assembles individually anchored records into signed `AuditBundleEnvelope` objects for delivery to regulators and legal counterparties.

**Subsystem location.** `KoreChain` (primary).

**Assessment signal.** After three consecutive failed compaction runs: all pending records enter `anchor_failed` state; Sentinel auto-raises `CASE_ELEVATED`; the practitioner submits a root-cause report within 24 hours.

**Operational procedure.**
1. Query `GET /v1/anchor-compactor/last-run?corridor_ref={ref}` each morning.
2. Confirm `completed_at` is within the expected schedule window.
3. Confirm `records_processed` matches the expected count; `bundles_emitted > 0` for non-empty windows.
4. Force a compaction run only with Sovereign Auditor co-signature: `POST /v1/anchor-compactor/run`.

**Failure consequence.** Three consecutive failures block ISO/IEC 27037-compliant bundle assembly and the 4-hour hot-access SLA. Escalate before the SLA expires.

**Regulatory anchor.** ISO/IEC 27037 — timely evidence delivery; ISO 20022 — bundle completeness.


### 5.8 `ChainWitness`

**Definition.** Independent observer co-signing external anchor confirmations.

**Doctrinal anchor.** `ChainWitness` satisfies the pillar *'Atomic double-anchor — DB write and chain anchor as one receipt.'* The minimum quorum of 3-of-5 independent observers ensures no single entity can unilaterally assert that a `MerkleRoot` is valid.

**Subsystem location.** `KoreChain.Validators` (primary).

**Independence requirement.** No single entity may control more than one observer role. The anchor submitter may not also be a co-signer. Self-attestation is a direct sovereignty breach.

**Operational procedure.**
1. After each `MerkleRoot` anchor submission, poll `GET /v1/chain-witness/quorum?root_id={root_id}` until `quorum_reached=true` or the 60-minute SLO expires.
2. If `quorum_reached=false` at SLO expiry, the root enters `state_code=5` (STUCK).
3. Investigate non-responsive witnesses; re-request co-signatures.
4. Do not derive `InclusionProof` or `ExclusionProof` records from a root in `state_code=5`.

**Failure consequence.** A root without valid 3-of-5 quorum is inadmissible under Basel Committee standards. Self-attestation mandates `CASE_ELEVATED`.

**Regulatory anchor.** Basel Committee — independent verification; NIST SP 800-107 — key independence.


### 5.9 `HashChainLedger`

**Definition.** Ordered ledger of SHA-256 hashes forming a back-link chain.

**Doctrinal anchor.** `HashChainLedger` satisfies the pillar *'Audit-chain integrity under institutional review.'* Each entry carries the hash of its predecessor, producing a tamper-evident sequential record. Any retrospective alteration to any entry invalidates all subsequent chain hashes.

**Subsystem location.** `PostgreSQL (Fabric.Data)` (primary).

**Verification procedure.**
1. Retrieve ten consecutive ledger entries via `GET /v1/hash-chain/entries?corridor_ref={ref}&limit=10`.
2. Confirm that for each entry `n`, `prev_hash` equals the `SHA-256` of entry `n-1` serialised as canonical JSON.
3. Any mismatch terminates the integrity check and mandates `CASE_ELEVATED`.

**Failure consequence.** A broken back-link chain is a chain-integrity breach. The practitioner may not assert the integrity of any record after the break point until the chain is forensically reconstructed.

**Regulatory anchor.** ISO/IEC 27037 — electronic evidence chain-of-custody; NIST SP 800-107 — hash integrity requirements.


### 5.10 `RootCommitSchedule`

**Definition.** Timed schedule governing `MerkleRoot` commit windows and `AnchorCompactor` runs.

**Doctrinal anchor.** `RootCommitSchedule` satisfies the pillar *'Audit-chain integrity under institutional review.'* The schedule defines when pending `HashChainLedger` leaves are batched into a `MerkleRoot`, ensuring that no evidence window exceeds the maximum elapsed time without a committed root.

**Subsystem location.** `KoreChain.Validators` (primary).

**Assessment signal.** Panels test the maximum permitted elapsed time between root commits and the consequence of a missed schedule.

**Operational procedure.**
1. Query `GET /v1/root-commit-schedule?corridor_ref={ref}` to confirm the next scheduled commit time.
2. Confirm `next_commit_due_at` does not exceed the policy maximum (corridor-specific; typically 1 hour for operational corridors).
3. A missed commit triggers `CASE_ELEVATED` if not remediated within the grace period.
4. Force a root commit only with Sovereign Auditor co-signature: `POST /v1/root-commit/force`.

**Failure consequence.** A missed `RootCommitSchedule` means events accumulated in the unanchored window are not sovereign evidence until the next successful root commit. Do not release those records downstream.

**Regulatory anchor.** ISO 20022 — timely settlement finality records; Basel Committee — audit trail requirements.


### 5.11 `DisputeResolutionPack`

**Definition.** Bundle of proof artefacts assembled for dispute or litigation.

**Doctrinal anchor.** `DisputeResolutionPack` satisfies the pillar *'Evidence must survive Board, regulator, and sovereign-auditor scrutiny.'* When a settlement record is disputed, a `DisputeResolutionPack` is the practitioner's primary response artefact. It bundles the `DoubleAnchorReceipt`, the `MerkleRoot`, the `InclusionProof`, the `HashChainLedger` segment, the `AuditBundleEnvelope`, and the `WitnessLedger` co-signatures for the relevant time window.

**Subsystem location.** `PostgreSQL (Fabric.Data)` (primary assembly); `KoreChain.Validators` (proof generation).

**Assembly procedure.**
1. Confirm the disputed record `state_code` in `PostgreSQL (Fabric.Data)`.
2. Retrieve its `DoubleAnchorReceipt`, `anchor_tx_id`, and the `MerkleRoot` for its commit window.
3. Invoke `ForensicReplayKit` to regenerate the `InclusionProof`.
4. Retrieve the `HashChainLedger` segment spanning the relevant window (minimum five entries either side).
5. Retrieve the `AuditBundleEnvelope` covering the window.
6. Retrieve the `WitnessLedger` co-signatures for the `MerkleRoot`.
7. Assemble all artefacts into `POST /v1/dispute-resolution-pack` with `dispute_ref` and `corridor_ref`.
8. Confirm response status `200` and `pack_state=READY`.

**Failure consequence.** A `DisputeResolutionPack` with missing artefacts (`InclusionProof`, `WitnessLedger`, `AuditBundleEnvelope`) is inadmissible in Bond Court. The assembler's persona handle is recorded in the pack; defective assembly is a practitioner-level infraction.

**Regulatory anchor.** ISO/IEC 27037 — chain-of-custody for litigation; Basel Committee — evidence completeness.


### 5.12 `ProofPortal`

**Definition.** Authorised web interface for proof enquiry and bundle retrieval.

**Doctrinal anchor.** `ProofPortal` satisfies the pillar *'Audit-chain integrity under institutional review.'* The `ProofPortal` is the single authorised interface through which Board members, regulators, and external legal counterparties retrieve proof artefacts. Direct database queries are not a valid substitute because they bypass the audit log that `ProofPortal` creates for each retrieval.

**Subsystem location.** `KoreChain` (primary).

**Access control.** Access requires: `entitlement:double-anchor-proofs:sandbox:p` for practitioners; Sovereign Auditor-level entitlement for Board and regulator sessions. All sessions are logged in the `ProofPortal` audit trail with persona handle, timestamp, and retrieved artefact references.

**Common misreading.** Candidates sometimes assert that a practitioner may bypass `ProofPortal` for expediency. This is incorrect. All authorised retrievals must be via `ProofPortal` to maintain the audit trail. Bypassing `ProofPortal` is a Bond of Honour infraction.

**Operational procedure.**
1. Log in via `ProofPortal` using the corridor-scoped persona handle.
2. Navigate to the relevant corridor and time window.
3. Select the proof artefact type required (`InclusionProof`, `ExclusionProof`, or `AuditBundleEnvelope`).
4. Download; confirm the downloaded file's SHA-256 hash against the portal-provided hash before submission to external parties.


### 5.13 `AuditBundleEnvelope`

**Definition.** Signed container for periodic delivery of proof sets to regulators.

**Doctrinal anchor.** `AuditBundleEnvelope` satisfies the pillar *'Audit-chain integrity under institutional review.'* The envelope is the physical or electronic delivery artefact through which the Kore Nation satisfies its periodic reporting obligation to financial regulators and sovereign auditors.

**Subsystem location.** `PostgreSQL (Fabric.Data)` (persistence); `KoreChain` (`AnchorCompactor` assembly).

**Structure.** Each `AuditBundleEnvelope` contains: bundle period (start/end UTC timestamps), `corridor_ref`, count of `DoubleAnchorReceipt` records, count of `MerkleRoot` records, an ordered list of `anchor_tx_id` values, `WitnessLedger` co-signatures, `AnchorCompactor` run reference, and an outer LICK signature.

**Delivery SLA.** Delivery within four hours of the close of the bundle period (hot access SLA). Failure to deliver within the window is an audit-delivery breach. After three consecutive missed deliveries, Sentinel auto-raises `CASE_ELEVATED`.

**Regulatory anchor.** ISO 20022 — periodic reporting bundle; Basel Committee — timely regulatory delivery.


### 5.14 `ForensicReplayKit`

**Definition.** Toolset for replaying anchor chains and regenerating proofs.

**Doctrinal anchor.** `ForensicReplayKit` satisfies the pillar *'Evidence must survive Board, regulator, and sovereign-auditor scrutiny.'* During a Sovereign Audit, a regulatory inquiry, or Bond Court proceedings, the Sovereign Auditor uses `ForensicReplayKit` to replay the complete anchor chain and regenerate all proof artefacts from first principles, verifying that the chain has not been retrospectively altered.

**Subsystem location.** `KoreChain.Validators` (primary).

**Practitioner obligation.** The practitioner does not operate `ForensicReplayKit` unilaterally. Its invocation is authorised by the Sovereign Auditor. The practitioner's obligation is to ensure that all anchor records, `HashChainLedger` entries, `WitnessLedger` co-signatures, and `AuditBundleEnvelope` objects are complete and accessible when `ForensicReplayKit` is invoked.

**Common misreading.** `ForensicReplayKit` is not a debugging tool for routine operations. It is a forensic instrument for post-hoc chain verification. Using it for routine operations introduces audit-trail contamination risk.

**Replay verification.** After `ForensicReplayKit` completes:
1. Confirm `chain_integrity=true`.
2. Confirm `gaps_detected=0`.
3. Confirm `proof_regeneration_rate=100%` (all proofs regenerated match the originals).
4. Any deviation mandates `CASE_ELEVATED`.

**Regulatory anchor.** ISO/IEC 27037 — forensic chain verification; NIST SP 800-107 — hash chain replay integrity.


### 5.15 `WitnessLedger`

**Definition.** Append-only log of `ChainWitness` co-signatures per root.

**Doctrinal anchor.** `WitnessLedger` satisfies the pillar *'Merkle root construction and witness retention.'* The `WitnessLedger` is the persistent, append-only record of every `ChainWitness` co-signature for every committed `MerkleRoot`. It is the evidentiary basis for confirming that quorum was reached independently and that no single entity controlled the attestation process.

**Subsystem location.** `KoreChain.Validators` (primary).

**Retention.** Entries in the `WitnessLedger` are subject to the same 7-year (2555-day) retention floor as all proof artefacts. Entries relevant to Bond Court matters are retained indefinitely.

**Operational verification.**
1. Query `GET /v1/witness-ledger?root_id={root_id}`.
2. Confirm `witness_count >= 3`.
3. Confirm no witness appears more than once.
4. Confirm `anchor_submitter` is not in the witness list (independence requirement).
5. All entries must carry individual LICK signatures.

**Failure consequence.** A `WitnessLedger` with fewer than three unique, independent entries is not sovereign evidence. Any `DisputeResolutionPack` or `AuditBundleEnvelope` that cites it is inadmissible.

**Regulatory anchor.** Basel Committee — independent verification records; ISO/IEC 27037 — witness and attestation records.


---

## 6. Operational Procedures

This section defines the standing procedures that a DAP-credentialled practitioner executes during routine corridor operations. Each procedure is characterised by its trigger condition, the systems it touches, and the decision points that govern escalation.

### 6.1 Anchor Health Check

The anchor health check is the practitioner's first action at the start of each operational shift. It establishes the sovereign status of every corridor under the practitioner's scope before any new anchoring activity is initiated.

**Trigger.** Start of shift; or any time an alert is received from Sentinel.

**Procedure.**
1. Query `GET /v1/double-anchor-proofs/korechain/health?corridor_ref={ref}` for each corridor in scope.
2. Confirm `anchor_online=true`, `compaction_lag_seconds < 300`, and `pending_count < threshold_max`.
3. Query `GET /v1/chain-witness/status?corridor_ref={ref}` and confirm `active_witnesses >= 3`.
4. Query `GET /v1/root-commit-schedule?corridor_ref={ref}` and confirm `next_commit_due_at` is within the schedule window.
5. Review `GET /v1/anchor-compactor/last-run?corridor_ref={ref}` and confirm `completed_at` within the expected window.
6. If any check returns an unexpected state, open a corridor health incident log entry in the operational log and escalate per the SLO breach response ladder (§6.4).

**Frequency.** At the start of every shift; every 60 minutes during high-volume windows.

**Evidence record.** Each health check result must be recorded in the corridor operational log under the practitioner's persona handle. The log entry format is: `{timestamp_utc} | {corridor_ref} | {check_id} | {result} | {persona_handle}`.


### 6.2 Compaction Scheduling Procedure

The `AnchorCompactor` executes on a corridor-specific schedule. The practitioner is responsible for confirming that compaction runs complete on time, reviewing run results, and escalating failures before the SLO expires.

**Trigger.** Scheduled compaction window; or following a manual compaction request with Sovereign Auditor co-signature.

**Procedure.**
1. At the start of each compaction window, query `GET /v1/anchor-compactor/last-run?corridor_ref={ref}`.
2. Confirm `status=COMPLETED` for the previous run.
3. At the close of the compaction window, confirm the new run status is `COMPLETED`.
4. Confirm `bundles_emitted` is non-zero for windows with pending records.
5. Confirm `records_failed=0`.
6. If `records_failed > 0`: review each failed record; attempt individual re-anchor; if re-anchor fails, open `CASE_ELEVATED`.
7. If `status=FAILED` at close of window: log the failure; attempt a recovery run (maximum one unilateral recovery attempt); if the recovery run also fails, open `CASE_ELEVATED` within 15 minutes and do not attempt a third run without Sovereign Auditor authorisation.

**Recovery run constraint.** The practitioner may authorise one unilateral recovery run per compaction failure. A second recovery run requires Sovereign Auditor co-signature. A third failure is an automatic `CASE_ELEVATED` escalation.


### 6.3 Proof-Rotation Calendar

Proof artefacts are subject to rotation schedules that ensure keys remain current and LICK compliance is maintained. The practitioner manages the rotation calendar and ensures that no artefact is retained under an expired LICK credential.

**Trigger.** 30-day advance warning from the `ProofRetentionPolicy` review cycle; or Sovereign Auditor directive.

**Procedure.**
1. Query `GET /v1/proof-retention/policy?asset_class={class}` for each asset class in scope.
2. Identify any policy with fewer than 30 days until its 24-month re-attestation deadline.
3. Submit the re-attestation request via `POST /v1/proof-retention/re-attest?policy_id={id}&reviewed_by={sa_persona_handle}`.
4. Confirm the response carries `next_review_at` advanced by exactly 24 months from the submission date.
5. Update the corridor rotation calendar with the new review deadline.
6. At LICK rotation points, confirm that all new proof artefacts are signed under the current LICK credential and that legacy artefacts signed under the expiring credential are re-signed within the migration window.

**LICK re-signing constraint.** Re-signing legacy artefacts requires dual-persona authorisation: the practitioner's corridor persona handle plus a second practitioner or Sovereign Auditor. Unilateral re-signing is a Bond of Honour infraction.


### 6.4 SLO Breach Response Ladder

The SLO breach response ladder is the practitioner's definitive decision tree for responding to performance and evidence SLO breaches. All breaches must be actioned within the timeframes defined below.

**SLO reference values.**

| SLO | Threshold | Breach condition | Response deadline |
|-----|-----------|-----------------|-------------------|
| Single-record write to `anchor_tx_id` populated | 90 seconds | `anchor_pending=true` after 90 s | Escalate within 10 minutes |
| Batch compaction | 300 seconds | `status!=COMPLETED` after 300 s | Recovery run within 15 minutes; `CASE_ELEVATED` if second failure |
| ChainWitness quorum | 60 minutes | `quorum_reached=false` after 60 min | `CASE_ELEVATED` immediately |
| Audit bundle delivery | 4 hours from close of bundle period | Bundle not delivered within 4 hours | Immediate escalation to Sovereign Auditor |

**Breach response procedure.**

1. **Detect.** Sentinel alert or shift health check reveals a breach.
2. **Log.** Record the breach in the corridor operational log: breach type, timestamp, affected records, and persona handle.
3. **Assess.** Determine whether the breach is in the first, second, or third occurrence for the current shift.
4. **First occurrence.** Attempt the defined recovery action (re-anchor, re-compaction, re-request witness co-signatures).
5. **Second occurrence.** Escalate to Shift Supervisor; do not attempt further unilateral recovery.
6. **Third occurrence or `CASE_ELEVATED`.** Suspend affected corridor operations; await Sovereign Auditor directive; do not resume until written clearance is received.
7. **Post-breach.** Submit a root-cause report within 24 hours of breach resolution.


### 6.5 Compaction Lag Monitoring

**Trigger.** Continuous; reviewed at each shift health check.

**Threshold.** `compaction_lag_seconds < 300` (aligned to the batch-compaction SLO).

**Procedure.**
1. Query `GET /v1/anchor-compactor/lag?corridor_ref={ref}`.
2. Confirm `lag_seconds < 300`.
3. If `lag_seconds >= 300` and `lag_seconds < 600`: log and monitor at 15-minute intervals.
4. If `lag_seconds >= 600`: open corridor health incident and escalate per the SLO breach response ladder.
5. If `lag_seconds >= 900` (three times the SLO): trigger `CASE_ELEVATED` and suspend non-critical anchoring activity.

**Rationale.** Sustained compaction lag degrades the 4-hour hot-access SLA for `AuditBundleEnvelope` delivery. Lag monitoring is therefore an integral part of regulatory delivery assurance.


---

## 7. Compliance and Regulatory Section

The practitioner operates within a multi-layered regulatory framework. This section defines the practitioner-level obligations imposed by each regulatory anchor, identifies the KoreChain-DLT artefacts to which each anchor applies, and specifies the minimum evidence standard required for compliance.

### 7.1 ISO 20022 — Asset Tokenisation Messaging

**Applicability.** ISO 20022 applies to all `DoubleAnchorReceipt` records produced within corridors that carry tokenised asset settlement messages. It defines the data model and message structure for settlement records that are transmitted to or received from ISO 20022-compliant counterparties.

**Practitioner obligation.**

| Obligation | Artefact | Evidence standard |
|------------|----------|-------------------|
| Record integrity | `DoubleAnchorReceipt` | `state_code=1`; `anchor_tx_id` populated |
| Retention minimum | All proof artefacts | 2555 days (7 years) |
| Bundle completeness | `AuditBundleEnvelope` | All records for the period; delivery within 4 hours |
| Re-attestation | `ProofRetentionPolicy` | Every 24 months; Sovereign Auditor co-signature |

**Consequences of non-compliance.** ISO 20022 non-compliance exposes the corridor to exclusion from the international interbank clearing network. The practitioner's responsibility is to ensure that all settlement records carried in their corridor meet the above standards on every operational day.


### 7.2 Basel Committee — Cryptoasset Prudential Treatment

**Applicability.** Basel Committee guidelines apply to all proof artefacts that support the prudential assessment of cryptoasset exposures. They impose a requirement for independent verification of anchor records.

**Practitioner obligation.**

| Obligation | Artefact | Evidence standard |
|------------|----------|-------------------|
| Independent verification | `MerkleRoot` | `quorum_reached=true`; `witness_count >= 3` |
| Independence of witnesses | `WitnessLedger` | No witness appears more than once; anchor submitter not in witness list |
| Evidence completeness | `DisputeResolutionPack` | All six artefact types present |
| Audit trail | `ProofPortal` | All retrievals logged with persona handle |

**Consequences of non-compliance.** Basel Committee non-compliance may result in an increased prudential capital charge for cryptoasset exposures carried in the corridor. The practitioner's responsibility is to maintain the independence and completeness of the witness chain on every root commit.


### 7.3 NIST SP 800-107 — Hash Function Security

**Applicability.** NIST SP 800-107 establishes the security requirements for hash functions used in digital signature and data integrity applications. All hash operations within KoreChain-DLT must comply with NIST SP 800-107 minimum standards.

**Practitioner obligation.**

| Obligation | Standard | Evidence standard |
|------------|----------|-------------------|
| Hash algorithm floor | HMAC-SHA256 (LICK floor) | All LICK signatures use SHA-256 or stronger |
| Hash algorithm ceiling | RSA-4096 HSM (LICK ceiling) | High-value artefacts signed with RSA-4096 HSM |
| Chain replay integrity | `HashChainLedger` | `prev_hash` verification passes for all entries |
| Proof regeneration | `ForensicReplayKit` | `proof_regeneration_rate=100%` |

**Consequences of non-compliance.** Use of a deprecated hash algorithm (e.g., SHA-1 or MD5) in any artefact immediately renders that artefact inadmissible. The practitioner must detect deprecated algorithms during shift health checks and raise `CASE_ELEVATED` if any are found.


### 7.4 RFC 6962 — Certificate Transparency (Merkle Tree Construction)

**Applicability.** RFC 6962 defines the Merkle tree construction used by `KoreChain.Validators` for `MerkleRoot` commits. The practitioner must be able to verify that the tree construction adheres to RFC 6962 conventions, particularly the domain-separation prefixes for leaf and internal nodes.

**Practitioner obligation.**

| Obligation | Standard | Evidence standard |
|------------|----------|-------------------|
| Leaf node construction | `H(0x00 || leaf_data)` | Confirmed in `ForensicReplayKit` replay |
| Internal node construction | `H(0x01 || left_child || right_child)` | Confirmed in `ForensicReplayKit` replay |
| Inclusion proof path | Sibling hashes from leaf to root | `verified=true` from `ForensicReplayKit` |
| Non-membership proof | Signed non-membership certificate | `leaf_found=false` confirmed before submission |

**Consequences of non-compliance.** A `MerkleRoot` constructed with incorrect node prefixes produces inclusion proofs that do not verify against the root. Any `DisputeResolutionPack` citing such a root is invalid. The practitioner must confirm RFC 6962 compliance before accepting a root commit as sovereign evidence.


### 7.5 ISO/IEC 27037 — Digital Evidence Handling

**Applicability.** ISO/IEC 27037 defines the principles for the identification, collection, acquisition, and preservation of digital evidence. It applies to all proof artefacts that may be submitted in legal proceedings or sovereign audits.

**Practitioner obligation.**

| Obligation | Artefact | Evidence standard |
|------------|----------|-------------------|
| Chain-of-custody | `HashChainLedger` | Unbroken back-link chain; no gaps |
| Revocation record | `ProofRevocation` | `state_code=3`; `anchor_tx_id` populated |
| No deletion substitute | `ProofRevocation` | `deleted=true` is not valid revocation |
| Forensic replay | `ForensicReplayKit` | SA-authorised; `chain_integrity=true` |
| Timely delivery | `AuditBundleEnvelope` | Within 4 hours of period close |
| Retention indefinite (Bond Court) | All artefacts | `bond_court_override=true` in `ProofRetentionPolicy` |

**Consequences of non-compliance.** ISO/IEC 27037 non-compliance renders proof artefacts inadmissible in Bond Court proceedings. Personal liability attaches to the practitioner whose persona handle is recorded in the artefact that failed the standard.

---

## 8. Practitioner Role Obligations

The following table defines the complete set of standing obligations for a DAP-credentialled practitioner. These obligations are not situational; they apply continuously during the tenure of the credential.

| Obligation | Description | Frequency | Evidence artefact |
|------------|-------------|-----------|-------------------|
| Shift health check | Run the anchor health check for all corridors in scope | Start of every shift; every 60 minutes during high-volume windows | Corridor operational log entry |
| SLO monitoring | Monitor compaction lag, anchor write latency, and ChainWitness quorum | Continuous | Sentinel alert log |
| Compaction review | Review `AnchorCompactor` run results | After each scheduled compaction window | Compaction run log |
| Proof-rotation calendar | Maintain `ProofRetentionPolicy` re-attestation calendar | Monthly review; 30-day advance flagging | Policy review log |
| `ProofPortal` access logging | All proof retrievals via `ProofPortal` only | Every retrieval | `ProofPortal` audit trail |
| `DisputeResolutionPack` assembly | Assemble complete packs on demand | Within 4 hours of dispute request | Pack assembly log |
| Incident reporting | Submit root-cause reports for all `CASE_ELEVATED` incidents | Within 24 hours of resolution | Incident report |
| Bond of Honour adherence | No self-attestation; no unilateral deletion; no `deleted=true` in place of revocation | Continuous | N/A — personal obligation |
| LICK compliance | All artefacts signed with current LICK credential; no deprecated algorithms | Continuous | Shift health check; LICK rotation log |
| Witness independence | Never co-sign a root as a `ChainWitness` if the practitioner is also the anchor submitter | Every root commit | `WitnessLedger` |
| Retention monitoring | No artefact deleted before 2555-day minimum; Bond Court artefacts indefinitely | Continuous | `ProofRetentionPolicy` |

---

## 9. Failure-Mode-to-Procedure Matrix

The failure-mode-to-procedure matrix maps every observable failure state to the practitioner's required response. The matrix is the practitioner's primary reference when the system enters an anomalous state.

| Failure mode | Observed state | Required procedure | Escalation trigger |
|-------------|---------------|-------------------|-------------------|
| Missing `anchor_tx_id` after 90 s | `anchor_pending=true` | Re-submit anchor request; confirm `corridor_ref` and `idempotency_key` | Not resolved within 10 minutes: `CASE_ELEVATED` |
| `state_code=0` (REJECTED) | Anchor submission rejected | Review rejection reason code; correct payload; re-submit | Three consecutive rejections: `CASE_ELEVATED` |
| `state_code=5` (STUCK) | Anchor or root stuck | Re-request pending co-signatures; verify `ChainWitness` availability | Not resolved within 30 minutes: `CASE_ELEVATED` |
| `state_code=3` (CANCELLED) with no `ProofRevocation` | Cancelled record without sovereign revocation | Issue `ProofRevocation` via `POST /v1/proof-revocation` | If unable to submit: `CASE_ELEVATED` |
| Compaction `status=FAILED` | `AnchorCompactor` run failed | One unilateral recovery run; second failure requires SA co-signature | Second failure: `CASE_ELEVATED` within 15 minutes |
| `witness_count < 3` after 60 minutes | ChainWitness quorum not reached | Investigate non-responsive witnesses; re-request co-signatures | `CASE_ELEVATED` immediately at 60-minute mark |
| `compaction_lag_seconds >= 600` | Sustained compaction lag | Log and escalate per §6.4 | Lag >= 900 s: `CASE_ELEVATED` immediately |
| Broken `HashChainLedger` back-link | `prev_hash` mismatch on any entry | Halt chain extension; open `CASE_ELEVATED`; await SA forensic replay | Immediate `CASE_ELEVATED`; no further anchoring |
| `ForensicReplayKit` `chain_integrity=false` | Chain integrity breach detected | Halt all corridor operations; await SA directive | Immediate; no self-recovery |
| `proof_regeneration_rate < 100%` | `ForensicReplayKit` replay partial | Halt corridor operations; open `CASE_ELEVATED`; await SA directive | Immediate |
| `AuditBundleEnvelope` delivery missed | Bundle not delivered within 4 hours | Immediate escalation to Sovereign Auditor | First miss: escalate; third consecutive miss: automatic `CASE_ELEVATED` |
| `ProofPortal` bypass | Artefact retrieved via direct DB query | Log the bypass; notify Sovereign Auditor; retract the delivery if external | Immediately notify SA |
| Self-attestation | Anchor submitter co-signed as `ChainWitness` | `CASE_ELEVATED` immediately; retract the root; re-issue with independent witnesses | Immediate; Bond of Honour infraction |
| `deleted=true` used as revocation | `ProofRevocation` not submitted | Issue proper `ProofRevocation` via API; log the error | Immediate if artefact was delivered externally |
| LICK credential expired | New artefacts signed under expired credential | Halt anchoring; rotate LICK; re-sign recent artefacts with dual-persona authorisation | Immediate |
| `ProofRetentionPolicy` `retention_days < 2555` | Policy non-compliant | Flag to Sovereign Auditor; do not delete any artefact governed by the policy | Immediate flag; 24-hour SA review deadline |

---

## 10. References

The following sources constitute the normative and informative reference framework for the KN-P-DLT-DAP credential. Candidates are expected to be conversant with the practitioner-relevant sections of each source.

1. **ISO 20022:2013 (and subsequent amendments)** — Universal financial industry message scheme. Applicable sections: Part 1 (Methodology), Annex A (Modelling principles), and the MX message catalogue for securities settlement and cryptoasset tokenisation.

2. **Basel Committee on Banking Supervision — Prudential Treatment of Cryptoasset Exposures (December 2022)** — Standards for the classification, capital treatment, and operational risk management of bank cryptoasset exposures. Applicable sections: §§ 20–35 (operational risk and evidence requirements), Annex 2 (verification independence).

3. **NIST Special Publication 800-107 Revision 1 — Recommendation for Applications Using Approved Hash Algorithms (August 2012)** — Minimum security requirements for hash functions in digital signature and integrity applications. Applicable sections: §§ 4–6 (security strengths, application constraints, key lifecycle).

4. **RFC 6962 — Certificate Transparency (June 2013)** — Describes the Merkle tree structure, leaf/internal node construction, inclusion proof generation, and audit proof verification. Applicable sections: §§ 2–3 (data structures and client behaviour).

5. **ISO/IEC 27037:2012 — Guidelines for Identification, Collection, Acquisition and Preservation of Digital Evidence** — Defines the principles and chain-of-custody requirements for digital evidence. Applicable sections: §§ 6–9 (identification, collection, acquisition, preservation).

6. **KoreChain-DLT Operational Specification — LICK Cryptographic Standard** — Internal specification governing the LICK credential hierarchy: floor HMAC-SHA256; ceiling RSA-4096 HSM; rotation periods; dual-persona re-signing requirements.

7. **KoreChain-DLT Operational Specification — Sovereign Evidence SLO Specification** — Defines the three principal SLOs: 90 seconds (single-record write); 300 seconds (batch compaction); 60 minutes (ChainWitness quorum). Defines breach thresholds, response timeframes, and escalation procedures.

8. **KoreChain-DLT Bond of Honour — Practitioner Schedule** — Defines the personal obligations that attach to the holder of credential `KN-P-DLT-DAP`, including prohibitions on self-attestation, unilateral deletion, `deleted=true` as revocation substitute, and `ProofPortal` bypass.

9. **KoreChain Subsystem Doctrine** — Production doctrine for `KoreChain`, `KoreChain.Validators`, and `PostgreSQL (Fabric.Data)`, including API surface reference, data model specification, and integration patterns.

10. **ForensicReplayKit Operating Manual** — Sovereign Auditor reference document for chain replay procedures, proof regeneration, and forensic chain-integrity verification. Not distributed to practitioners; practitioner obligations defined by §5.14 of this handbook.

---

## 11. Closing Statement

The Double Anchor and Proofs Practitioner handbook establishes the doctrinal, operational, and evidentiary standard for every holder of credential `KN-P-DLT-DAP`. The handbook is not a reference guide to be consulted occasionally; it is the candidate's internalised operating doctrine. The holder is expected to recall the six sovereign pillars, the fifteen named concepts, the five regulatory anchors, the four state codes, and the complete failure-mode-to-procedure matrix without reference to this document during examination or production operations.

The Bond of Honour is continuous and absolute. Every anchor transaction, every evidence record, every Sentinel case, and every shift log entry is a sovereign act under Bond. The holder who operates under this credential operates not as an individual but as an agent of the Kore Nation's sovereign commitment to immutable, attributable, and regulatorily defensible settlement records.

This document is classified `SOVEREIGN INSTITUTIONAL — RESTRICTED`. It must not be shared with any party who does not hold a current Kore Nation credential or an active Sovereign Auditor appointment. Reproduction without written authority from the Credential Registry constitutes a Bond of Honour infraction.


---

## Appendix A. Sandbox Walkthrough — End-to-End Anchor Cycle

The following walkthrough traces a single event from initial submission through `DoubleAnchorReceipt` confirmation, `MerkleRoot` commit, `ChainWitness` quorum, `AuditBundleEnvelope` assembly, and `InclusionProof` retrieval. Candidates are expected to be able to narrate this cycle from memory and identify the failure point in any variant presented by the panel.

### A.1 Pre-conditions

The practitioner has activated sandbox corridor `corridor:sandbox:double-anchor-proofs-p` under persona `persona:kn:sandbox:double-anchor-proofs:p:candidate-001`. The corridor has at least three active `ChainWitness` observers registered. The `AnchorCompactor` schedule is set to a 10-minute window for sandbox operations.

### A.2 Step 1 — Submit the Event for Double-Anchoring

```http
POST /v1/double-anchor-proofs/korechain/anchor
Content-Type: application/json
Authorization: LICK <hmac-sha256-signature>

{
  "corridor_ref": "corridor:sandbox:double-anchor-proofs-p",
  "persona_handle": "persona:kn:sandbox:double-anchor-proofs:p:candidate-001",
  "payload_hash": "<sha256-hex-of-event-payload>",
  "idempotency_key": "<uuidv4>"
}
```

Expected response: `state_code=1` (ACCEPTED), `anchor_pending=true`, `record_id` populated.

### A.3 Step 2 — Poll for `anchor_tx_id`

```http
GET /v1/double-anchor-proofs/korechain/evidence/{record_id}
```

Poll at 10-second intervals. Success condition: `anchor_pending=false` and `anchor_tx_id` is a non-empty string. SLO: 90 seconds. If `anchor_pending=true` at 90 seconds, trigger the SLO breach response (§6.4).

### A.4 Step 3 — Confirm `MerkleRoot` Commit

After the compaction window closes (sandbox: 10 minutes), the `AnchorCompactor` batches all pending `HashChainLedger` leaves into a `MerkleRoot`.

```http
GET /v1/hash-chain/root?corridor_ref=corridor:sandbox:double-anchor-proofs-p&window=latest
```

Confirm `root_hash` is populated, `leaf_count >= 1`, and `anchor_tx_id` is populated on the root record.

### A.5 Step 4 — Confirm `ChainWitness` Quorum

```http
GET /v1/chain-witness/quorum?root_id={root_id}
```

Success condition: `quorum_reached=true`, `witness_count >= 3`. SLO: 60 minutes from root submission. If not reached at 60 minutes, the root enters `state_code=5` (STUCK); trigger the SLO breach response.

### A.6 Step 5 — Retrieve `WitnessLedger` Entries

```http
GET /v1/witness-ledger?root_id={root_id}
```

Confirm three or more entries, each with a unique `witness_persona_handle`. Confirm the anchor submitter (`persona:kn:sandbox:double-anchor-proofs:p:candidate-001`) is not in the list.

### A.7 Step 6 — Confirm `AuditBundleEnvelope` Assembly

```http
GET /v1/anchor-compactor/last-run?corridor_ref=corridor:sandbox:double-anchor-proofs-p
```

Confirm `status=COMPLETED`, `bundles_emitted >= 1`. Then retrieve the bundle:

```http
GET /v1/audit-bundle?corridor_ref=corridor:sandbox:double-anchor-proofs-p&period=latest
```

Confirm `bundle_state=READY`, `anchor_tx_id` populated on the envelope, and `records_count` matches the known event count.

### A.8 Step 7 — Retrieve `InclusionProof`

```http
POST /v1/forensic-replay/inclusion-proof?leaf_id={leaf_id}&root_id={root_id}
```

Confirm `verified=true`, `proof_path` is non-empty, and `root_hash` matches the anchored `MerkleRoot`. This proof is now sovereign evidence for the original event.

### A.9 Failure Variant — `state_code=5` at Step 4

If `quorum_reached=false` at the 60-minute mark:
1. Open `CASE_ELEVATED` immediately.
2. Do not derive `InclusionProof` from this root.
3. Investigate non-responsive `ChainWitness` observers.
4. Re-request co-signatures with Sovereign Auditor notification.
5. Root remains in `state_code=5` until quorum is reached or the root is revoked and re-committed by Sovereign Auditor directive.

### A.10 Failure Variant — `anchor_tx_id` missing after 90 s at Step 2

1. Log the incident in the corridor operational log.
2. Confirm the `idempotency_key` was unique; if re-submitting, use the same key to prevent double-anchoring.
3. Re-submit once.
4. If second submission also fails to populate `anchor_tx_id` within 90 seconds, open `CASE_ELEVATED`.
5. Do not release the record as sovereign evidence until `anchor_tx_id` is confirmed.

---

## Appendix B. State Code Reference

| State code | Name | Description | Practitioner action |
|------------|------|-------------|---------------------|
| 0 | REJECTED | Submission rejected by validator | Review rejection reason; correct and re-submit |
| 1 | ACCEPTED | Submission accepted; anchor pending | Poll for `anchor_tx_id`; confirm within 90 s SLO |
| 3 | CANCELLED | Record cancelled via `ProofRevocation` | Issue `ProofRevocation` with `state_code=3`; never use `deleted=true` |
| 5 | STUCK | Root or anchor stuck awaiting quorum | Investigate; re-request; `CASE_ELEVATED` at SLO expiry |

---

## Appendix C. LICK Cryptographic Standard Summary

| Level | Algorithm | Use case | HSM required |
|-------|-----------|----------|--------------|
| Floor | HMAC-SHA256 | Standard event anchoring; proof signing | No |
| Operational | HMAC-SHA256 + Ed25519 | Witness co-signatures; bundle envelopes | Recommended |
| Ceiling | RSA-4096 | Bond Court artefacts; Sovereign Audit bundles | Yes (FIPS 140-2 Level 3 minimum) |

The practitioner must confirm the signing level of any artefact before acceptance. An artefact signed below the floor (e.g., HMAC-MD5 or HMAC-SHA1) is automatically non-sovereign. The practitioner bears personal responsibility for rejecting such artefacts.

