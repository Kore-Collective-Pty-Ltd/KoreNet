# KoreChain-DLT — Double Anchor & Proofs — Associate (KN-A-DLT-DAP) — Student Handbook

## 1. Abstract

This student handbook is the sovereign institutional textbook for the KoreChain-DLT Double Anchor & Proofs Associate credential (`KN-A-DLT-DAP`). It is authored from the production codebase and sovereign operating doctrine of the Kore Nation. The handbook carries candidates from prerequisite literacy to doctrinal and practical competence at the Associate tier.

The handbook covers the anchor modules — KoreChain, KoreChain.Validators, PostgreSQL (Fabric.Data) — and the sovereign doctrine that binds them. Every concept is anchored to a named subsystem; every claim is referenced to production code or a sovereign standard. The handbook is the examiner's marking reference and the candidate's study text throughout the programme.

The handbook is part of the six-artefact credential pack: `01-syllabus.md`, `02-handbook.md` (this document), `03-lab-runbook.md`, `04-mock-exam.md`, `05-case-scenarios.md`, and `06-instructor-guide.md`. All six artefacts together form the credential pack.

The handbook adopts sovereign institutional prose: third-person, formal present tense, British English. Commands appear in fenced code blocks; state machines and role matrices appear as tables; doctrinal statements appear as numbered lists.

The Associate tier is defined by Bloom levels Understand and Apply. At this tier, the candidate is expected to identify concepts by name, locate them within the correct named subsystem, describe their doctrinal purpose, recognise their failure modes, and apply basic operational procedures. The Associate tier does not require the candidate to architect, ratify, or independently audit — those powers belong to higher tiers. The candidate who holds `KN-A-DLT-DAP` is authorised for supervised operational work under the Bond of Honour, not independent sovereign action.

## 2. Sovereign Pillars

1. Atomic double-anchor — DB write and chain anchor as one receipt.
2. Merkle root construction and witness retention.
3. Inclusion/exclusion proof production and verification.
4. Proof retention, rotation, and revocation.
5. Evidence must survive Board, regulator, and sovereign-auditor scrutiny.
6. Audit-chain integrity under institutional review.

The pillars are not aspirational values. They are doctrinal constraints: every production operation on the Double Anchor & Proofs corridor is evaluated against them. An operation that breaches a pillar is not a sub-optimal operation — it is a sovereign infraction requiring Sentinel escalation and, potentially, Bond of Honour proceedings.

## 3. Doctrinal Context

### 3.1 Why the handbook is authored

The Kore Nation operates the Double Anchor & Proofs corridor as a sovereign instrument — not a commercial offering, not an experiment, but a fiduciary instrument of sovereign settlement. The sovereign posture requires that operators understand, doctrinally, what they do when they act on this corridor: not merely which commands they execute, but what sovereign obligations those commands discharge.

The handbook exists to inculcate that doctrinal understanding. The Board of Examiners marks candidates against it; faculty calibrate rubric against it; regulators observe its fidelity to the production codebase. No deviation from the handbook's doctrine is acceptable in examination or in production.

The handbook does not describe how the Kore Nation aspires to operate. It describes how the Kore Nation does operate. Candidates who encounter a discrepancy between the handbook and what they have been told by a colleague must raise the discrepancy with the Sovereign Auditor, not resolve it by informal consensus.

### 3.2 The Double Anchor & Proofs track

The Double Anchor & Proofs track carries the mission: *Anchor sovereign state to two independent ledgers and prove inclusion.*

Its anchor modules are KoreChain, KoreChain.Validators, PostgreSQL (Fabric.Data). Its governing concepts include `DoubleAnchorReceipt`, `MerkleRoot`, `InclusionProof`, `ExclusionProof`, `ProofRetentionPolicy`, `ProofRevocation`, `AnchorCompactor`, `ChainWitness`, `HashChainLedger`, `RootCommitSchedule`, `DisputeResolutionPack`, `ProofPortal`, `AuditBundleEnvelope`, `ForensicReplayKit`, and `WitnessLedger`. Its regulatory anchors are:

1. ISO 20022 — asset tokenisation messaging
2. Basel Committee — cryptoasset prudential treatment
3. NIST SP 800-107 (hash function security recommendations)
4. RFC 6962 (Certificate Transparency, Merkle tree patterns)
5. ISO/IEC 27037 (digital evidence handling)

The track is one of the five KoreChain-DLT tracks in the KoreChain-DLT programme. Each track has its own credential ladder (associate, practitioner, engineer, architect, sovereign-auditor); the Associate tier is the entry step. The Associate tier qualifies the holder for supervised operational work on the corridor. The Practitioner tier qualifies the holder for independent operational work. The Engineer tier qualifies the holder for production system configuration. The Architect tier qualifies the holder for sovereign design authority. The Sovereign-Auditor tier qualifies the holder to ratify evidence, chair Board panels, and issue waivers.

### 3.3 Failure modes guarded against

The handbook is structured in part defensively — organised around the failure modes the Kore Nation guards against in this track:

1. **DoubleAnchorReceipt mishandling.** Pair (DB write, chain anchor) emitted atomically. Incorrect handling produces evidence gaps that survive as Board findings.
2. **MerkleRoot mishandling.** Committed root over a block of sovereign events. Incorrect handling produces evidence gaps that survive as Board findings.
3. **InclusionProof mishandling.** Merkle path proving membership of a leaf in a root. Incorrect handling produces evidence gaps that survive as Board findings.
4. **ExclusionProof mishandling.** Proof that a claimed leaf is not in a committed root. Incorrect handling produces evidence gaps that survive as Board findings.
5. **ProofRetentionPolicy mishandling.** Retention schedule for proof artefacts per asset class. Incorrect handling produces evidence gaps that survive as Board findings.
6. **ProofRevocation mishandling.** Documented revocation of a previously published proof. Incorrect handling produces evidence gaps that survive as Board findings.
7. **AnchorCompactor failure.** Periodic compaction of anchor artefacts into audit bundles. Non-functional compactor produces accumulating unanchored artefacts.
8. **ChainWitness quorum failure.** Independent observer co-signing external anchor confirmations. Quorum failure produces roots that cannot be independently verified.
9. **HashChainLedger chain break.** SHA-256 forward-chained audit log. A chain break invalidates all evidence appended after the break point.
10. **RootCommitSchedule window violation.** Cadence at which roots are committed and externally anchored. Window violation produces roots with incomplete leaf sets.

Each failure mode has a defending discipline; each discipline has a named subsystem; each subsystem is covered in the module deep-dives below.

### 3.4 Regulatory posture

The track is anchored to the following sovereign standards:

1. **ISO 20022 — asset tokenisation messaging.** Governs the structure and completeness of corridor messaging records. An Associate must understand that every `DoubleAnchorReceipt` and `MerkleRoot` is an ISO 20022 messaging event; evidence produced on this corridor is subject to ISO 20022 field-completeness obligations.
2. **Basel Committee — cryptoasset prudential treatment.** Governs capital-affecting records and the auditability of cryptoasset positions. An Associate must understand that records affecting an entity's capital position require complete anchor chains and cannot be submitted as regulatory evidence while `anchor_tx_id=null`.
3. **NIST SP 800-107 (hash function security recommendations).** Governs the hash functions used in Merkle tree construction and `HashChainLedger` entries. An Associate must understand that SHA-256 is the approved minimum; MD5 and SHA-1 are deprecated and must not appear in sovereign records.
4. **RFC 6962 (Certificate Transparency, Merkle tree patterns).** Governs the append-only semantics of the audit log and the independence of Merkle root construction. An Associate must understand that logs must be append-only, that roots must be independently reproducible, and that any deviation is a sovereign integrity defect.
5. **ISO/IEC 27037 (digital evidence handling).** Governs the chain-of-custody obligations for all digital evidence produced on this corridor. An Associate must understand that evidence may only be transmitted to external parties after scope confirmation and hash-before-transmission; omitting either step breaks the chain-of-custody and may render the evidence inadmissible.

The Associate tier requires familiarity with all five anchors. The ability to name the correct anchor for a given scenario is an assessment signal for Distinction-level performance.

## 4. Module Deep-Dives

### 4.1 KoreChain

#### 4.1.1 Purpose and charter

`KoreChain` is the sovereign control surface within the Double Anchor & Proofs track responsible for the atomic pair — database write and chain anchor — emitted for every sovereign event. Its charter is to make `DoubleAnchorReceipt` and related corridor evidence attributable, reviewable, and governable under the posture:

> "Atomic double-anchor — DB write and chain anchor as one receipt."

Every production action on `KoreChain` is LICK-signed, timestamped, and anchored on KoreChain within the sovereign evidence SLO (90 seconds for write operations; 300 seconds for batch compactions). No operation completes without an anchor reference except under a documented sovereign compaction-lag waiver. The LICK-floor cryptographic requirement is HMAC-SHA256; the LICK-ceiling is RSA-4096 backed by an HSM. Requests signed below the floor are refused with HTTP 401 and a Sentinel `CASE_OPEN`.

KoreChain anchors every 15 minutes on the RootCommitSchedule cadence. Between cadence commits, individual `DoubleAnchorReceipt` records accumulate in the staging area. At each cadence interval, `AnchorCompactor` collects all staged records, constructs a Merkle tree, commits the root, and submits the `MerkleRoot` to the external anchor. The 15-minute cadence is the external anchor cycle; the 90-second SLO governs the internal record-writing step.

#### 4.1.2 Subsystems and named components

| Component | Role | Doctrinal pillar |
|---|---|---|
| `DoubleAnchorReceipt` | Atomic pair (DB write + chain anchor) for every sovereign event | Atomic double-anchor |
| `MerkleRoot` service surface | Committed root over a block of sovereign events | Merkle root construction and witness retention |
| `InclusionProof` service surface | Merkle path proving membership of a leaf in a root | Inclusion/exclusion proof production and verification |
| `ExclusionProof` service surface | Proof that a claimed leaf is not in a committed root | Proof retention, rotation, and revocation |
| `AnchorCompactor` | Periodic compaction of anchor artefacts into audit bundles | Evidence must survive Board scrutiny |
| `AuditBundleEnvelope` | Signed audit bundle with proof metadata and scope | Atomic double-anchor |
| `RootCommitSchedule` | Cadence at which roots are committed and externally anchored | Proof retention, rotation, and revocation |

#### 4.1.3 Canonical data model

| Field | Type | Meaning | Retention |
|---|---|---|---|
| `korechain_id` | UUIDv4 PK | Primary identifier of the KoreChain record | 7 years |
| `corridor_ref` | varchar(64) | Corridor or routing reference (e.g. `corridor:production:double-anchor-proofs-a`) | 7 years |
| `persona_ref` | varchar(128) | Responsible persona handle (e.g. `persona:kn:prod:double-anchor-proofs:operator-007`) | 7 years |
| `state_code` | smallint | Canonical state ordinal (0=REJECTED, 1=ACCEPTED, 3=CANCELLED, 5=STUCK) | 7 years |
| `evidence_ref` | varchar(256) | Signed artefact or witness record pointer | 7 years |
| `anchor_tx_id` | varchar(128) | KoreChain anchor transaction reference; null while `anchor_pending=true` | 7 years |
| `anchor_pending` | boolean | True if anchor SLO not yet met; must become false within 90 s for writes, 300 s for batch | 7 years |
| `recorded_at` | timestamptz | Timestamp of capture or state change; must be within NTP-verified 100 ms of wall clock | 7 years |

No field may be NULL at the point of anchoring except `anchor_tx_id` (which is null until the anchor confirms). A record with any other field null is a structural defect and must be quarantined and escalated to the Sovereign Auditor before any downstream evidence references it.

#### 4.1.4 Sovereign API surfaces

| Endpoint | Method | Purpose | Auth requirement |
|---|---|---|---|
| `/v1/double-anchor-proofs/korechain/status` | GET | Returns corridor operational status and last anchor timestamp | LICK-signed bearer + `X-Kore-Corridor` |
| `/v1/double-anchor-proofs/korechain/evidence/{id}` | GET | Retrieves a specific evidence record by UUID | LICK-signed bearer + `X-Kore-Corridor` |
| `/v1/double-anchor-proofs/korechain/review` | POST | Initiates a review session on a specified evidence set | LICK-signed bearer + `X-Kore-Corridor` |
| `/v1/double-anchor-proofs/korechain/attest` | POST | Submits a signed attestation envelope for a record | LICK-signed bearer + `X-Kore-Corridor` |
| `/v1/double-anchor-proofs/korechain/anchor` | POST | Re-submits an anchor request for a record where `anchor_pending=true` | LICK-signed bearer + `X-Kore-Corridor` |
| `/v1/anchor-compactor/last-run` | GET | Returns the most recent `AnchorCompactor` run status and `compacted_count` | LICK-signed bearer + `X-Kore-Corridor` |
| `/v1/anchor-compactor/run` | POST | Manually triggers a compaction cycle | LICK-signed bearer + `X-Kore-Corridor` (Coordinator role) |

All endpoints refuse requests lacking a LICK-signed `Authorization` header with HTTP 401 and a Sentinel `CASE_OPEN`. All endpoints refuse requests where the `X-Kore-Corridor` header does not match a whitelisted corridor with HTTP 403 and `reason=corridor_not_whitelisted`.

#### 4.1.5 `DoubleAnchorReceipt` — worked example

An operator submits the following LICK-signed envelope to `POST /v1/double-anchor-proofs/korechain/attest` at 14:00:00.000 UTC:

```json
{
  "corridor_ref": "corridor:production:double-anchor-proofs-a",
  "persona_ref": "persona:kn:prod:double-anchor-proofs:operator-007",
  "event_type": "ASSET_STATE_CHANGE",
  "event_payload_hash": "sha256:a3f4b91c...",
  "lick_signature": "hmac-sha256:sig:0x9F2E..."
}
```

**Step 1 — Gateway validation.** The gateway validates the LICK signature and corridor whitelist. Both pass; the request is routed to the `KoreChain` writer.

**Step 2 — DB write.** The writer creates a new `DoubleAnchorReceipt` record:

```json
{
  "korechain_id": "550e8400-e29b-41d4-a716-446655440099",
  "corridor_ref": "corridor:production:double-anchor-proofs-a",
  "persona_ref": "persona:kn:prod:double-anchor-proofs:operator-007",
  "state_code": 1,
  "evidence_ref": "sha256:a3f4b91c...",
  "anchor_tx_id": null,
  "anchor_pending": true,
  "recorded_at": "2024-01-15T14:00:00.032Z"
}
```

The DB write succeeds. `anchor_pending=true` and the SLO clock starts at 14:00:00.032 UTC.

**Step 3 — Asynchronous anchor submission.** The writer submits the anchor payload to the KoreChain anchor queue asynchronously. The operator's call returns HTTP 202 with the `korechain_id` immediately — the operator does not wait for the anchor.

**Step 4 — SLO monitoring.** The operator polls `GET /v1/double-anchor-proofs/korechain/evidence/550e8400-e29b-41d4-a716-446655440099` at 30-second intervals. At 14:00:42.110 UTC (42 seconds after write), the response shows:

```json
{
  "korechain_id": "550e8400-e29b-41d4-a716-446655440099",
  "anchor_tx_id": "ktx:0x8F33A1...",
  "anchor_pending": false,
  "state_code": 1
}
```

The `anchor_tx_id` is populated at 42 seconds, within the 90-second SLO. The record is complete sovereign evidence.

**SLO breach scenario.** If the poll at 14:01:31.000 UTC (91 seconds after write) still shows `anchor_pending=true`, the SLO is breached. The operator must not release the record as evidence; must open a Sentinel case; and must not attempt a manual re-anchor without Sovereign Auditor authorisation. The compaction service will auto-requeue the anchor. If three re-queue attempts fail, the record enters `anchor_failed` state, `CASE_ELEVATED` is opened, and no downstream evidence may reference this record until the Sovereign Auditor signs off on resolution or cancellation.

#### 4.1.6 `MerkleRoot` and `AnchorCompactor` — worked example

At 15:00:00 UTC the `AnchorCompactor` fires on its 15-minute cadence. It finds 47 `DoubleAnchorReceipt` records with `anchor_pending=true` in the staging area, all written in the preceding 15 minutes. The compaction service:

1. Retrieves all 47 records from the `HashChainLedger` staging partition.
2. Sorts records by `recorded_at` ascending.
3. Computes a SHA-256 Merkle tree over the 47 leaf hashes. The tree has depth ceil(log2(47)) = 6.
4. Writes a `MerkleRoot` record with `root_hash=sha256:7C2A9F...` and `leaf_count=47`.
5. Submits the root to the KoreChain external anchor queue.
6. At 15:02:17 UTC (137 seconds after compaction start, within the 300-second SLO), the anchor confirms: `anchor_tx_id=ktx:0x44BB3E...`.
7. All 47 staging records have `anchor_pending` cleared; their `anchor_tx_id` fields are updated to reference `ktx:0x44BB3E...` (the batch anchor transaction).

An `InclusionProof` for any of the 47 records can now be generated against `root_hash=sha256:7C2A9F...`.

#### 4.1.7 `ExclusionProof` — worked example

A regulator asks the operator to demonstrate that entity `KN-ENT-2024-0999` was NOT included in the Merkle root committed at 15:00:00 UTC. The operator submits a proof request to `PostgreSQL (Fabric.Data)` specifying entity `KN-ENT-2024-0999` and root `sha256:7C2A9F...`.

The proof service scans the `HashChainLedger` staging partition for the 15:00:00 UTC batch and confirms no record with `entity_ref=KN-ENT-2024-0999` exists. It constructs an exclusion path: the adjacent leaf hashes that bound the gap in the sorted leaf set where `KN-ENT-2024-0999` would appear if present. It writes an `ExclusionProof` record referencing both the root and the exclusion path. The proof must achieve `anchor_tx_id` within the SLO before it can be used as evidence.

The regulator can independently verify the exclusion by running `ForensicReplayKit` with the retained leaf records and confirming `leaf_found=false` for `KN-ENT-2024-0999`.


### 4.2 KoreChain.Validators

#### 4.2.1 Purpose and charter

`KoreChain.Validators` is the sovereign control surface within the Double Anchor & Proofs track responsible for committed root over a block of sovereign events. Its charter is to make `MerkleRoot` and related corridor evidence attributable, reviewable, and governable under the posture:

> "Merkle root construction and witness retention."

Every production action on `KoreChain.Validators` is LICK-signed, timestamped, and anchored on KoreChain within the sovereign evidence SLO (90 seconds for write operations; 300 seconds for batch compactions). No operation completes without an anchor reference except under a documented sovereign compaction-lag waiver.

`KoreChain.Validators` is the module that constructs and retains the Merkle root records and co-ordinates the `ChainWitness` quorum. It holds the `HashChainLedger` of all committed events and provides the inputs to `ForensicReplayKit` for independent proof verification. Without `KoreChain.Validators`, no proof produced on this corridor can be independently verified.

#### 4.2.2 Subsystems and named components

| Component | Role | Doctrinal pillar |
|---|---|---|
| `MerkleRoot` | Committed root over a block of sovereign events | Merkle root construction and witness retention |
| `InclusionProof` service surface | Merkle path proving membership of a leaf in a root | Inclusion/exclusion proof production and verification |
| `ExclusionProof` service surface | Proof that a claimed leaf is not in a committed root | Proof retention, rotation, and revocation |
| `ProofRetentionPolicy` service surface | Retention schedule for proof artefacts per asset class | Proof retention, rotation, and revocation |
| `ChainWitness` | Independent observer co-signing external anchor confirmations | Merkle root construction and witness retention |
| `HashChainLedger` | SHA-256 forward-chained audit log | Inclusion/exclusion proof production and verification |
| `DisputeResolutionPack` | Evidence bundle for cryptographic dispute resolution | Proof retention, rotation, and revocation |
| `ForensicReplayKit` | Tool reproducing a proof from raw ledger data | Evidence must survive Board scrutiny |
| `WitnessLedger` | Ledger of external anchor confirmations with independent signers | Inclusion/exclusion proof production and verification |

#### 4.2.3 Canonical data model

| Field | Type | Meaning | Retention |
|---|---|---|---|
| `korechain_vali_id` | UUIDv4 PK | Primary identifier | 7 years |
| `corridor_ref` | varchar(64) | Corridor or routing reference | 7 years |
| `persona_ref` | varchar(128) | Responsible persona handle | 7 years |
| `state_code` | smallint | Canonical state ordinal (0=REJECTED, 1=ACCEPTED, 3=CANCELLED, 5=STUCK) | 7 years |
| `evidence_ref` | varchar(256) | Signed artefact or witness record pointer | 7 years |
| `anchor_tx_id` | varchar(128) | KoreChain anchor transaction reference | 7 years |
| `anchor_pending` | boolean | True if anchor SLO not yet met | 7 years |
| `root_hash` | varchar(128) | SHA-256 Merkle root hash (populated for `MerkleRoot` records) | 7 years |
| `leaf_count` | integer | Number of leaves in this root's batch | 7 years |
| `witness_signatures` | jsonb | Array of independent `ChainWitness` co-signatures | 7 years |
| `recorded_at` | timestamptz | Timestamp of capture or state change | 7 years |

#### 4.2.4 Sovereign API surfaces

| Endpoint | Method | Purpose | Auth requirement |
|---|---|---|---|
| `/v1/double-anchor-proofs/korechain_validators/status` | GET | Returns validator operational status | LICK-signed bearer + `X-Kore-Corridor` |
| `/v1/double-anchor-proofs/korechain_validators/evidence/{id}` | GET | Retrieves a specific evidence record by UUID | LICK-signed bearer + `X-Kore-Corridor` |
| `/v1/double-anchor-proofs/korechain_validators/review` | POST | Initiates a review session on a specified evidence set | LICK-signed bearer + `X-Kore-Corridor` |
| `/v1/double-anchor-proofs/korechain_validators/attest` | POST | Submits a signed attestation for a validator record | LICK-signed bearer + `X-Kore-Corridor` |
| `/v1/double-anchor-proofs/korechain_validators/anchor` | POST | Re-submits an anchor request for a pending record | LICK-signed bearer + `X-Kore-Corridor` |
| `/v1/forensic-replay/run` | POST | Executes `ForensicReplayKit` for a specified proof and root | LICK-signed bearer + Sovereign Auditor entitlement |
| `/v1/chain-witness/quorum-status/{root_id}` | GET | Returns current witness co-signature count for a root | LICK-signed bearer + `X-Kore-Corridor` |

#### 4.2.5 `ChainWitness` — worked example

Following a `MerkleRoot` commit at 15:02:17 UTC, `KoreChain.Validators` broadcasts the proposed root hash `sha256:7C2A9F...` to all five registered `ChainWitness` observers at 15:02:18 UTC.

Each observer independently:
1. Retrieves its local replica of the `HashChainLedger` for the batch window.
2. Recomputes the SHA-256 Merkle tree from the 47 retained leaf records.
3. Compares the computed root to the broadcast root `sha256:7C2A9F...`.
4. If they match: signs the confirmation with its registered LICK key and returns a co-signature.
5. If they differ: the observer returns a `WITNESS_REJECTED` response with its computed root hash.

The module collects responses. By 15:07:44 UTC (5 minutes 26 seconds after broadcast, within the 60-minute quorum SLO), four of five observers have returned co-signatures. The quorum threshold of 3-of-5 is met; the root is confirmed. The `witness_signatures` field on the `MerkleRoot` record is populated with the four co-signature objects. The fifth observer's non-response is logged as `witness_timeout` in the `WitnessLedger`.

The completed `MerkleRoot` record now has `anchor_tx_id` populated and `witness_signatures` containing at least three entries. It is complete sovereign evidence.

**Quorum failure scenario.** If by 16:02:18 UTC (60 minutes after broadcast) fewer than three co-signatures have been received, the root enters `STUCK` state (`state_code=5`). The operator is notified. `CASE_ELEVATED` is opened on the responsible persona. The Sovereign Auditor investigates which observers failed to respond. No `InclusionProof` or `ExclusionProof` may be generated against an unwitnessed root.

#### 4.2.6 `ForensicReplayKit` — worked example

A Board of Examiners inspector requests independent verification of the `InclusionProof` for `KN-ENT-2024-0891` against root `sha256:7C2A9F...`. The operator invokes `ForensicReplayKit`:

```bash
korecli forensic-replay run \
  --corridor corridor:production:double-anchor-proofs-a \
  --proof-id incl:550e8400-e29b-41d4-a716-446655440200 \
  --root-id root:550e8400-e29b-41d4-a716-446655440150 \
  --out ./forensic-replay-output.json
```

The kit retrieves the raw leaf record for `KN-ENT-2024-0891` from `HashChainLedger`, recomputes the SHA-256 hash of the raw payload, then walks the retained sibling hashes from the leaf up to the root, recomputing each parent hash at each level. If the final computed root matches `sha256:7C2A9F...`, the kit returns `REPLAY_VERIFIED` with `leaf_found=true`. If the computed root differs, the kit returns `REPLAY_FAILED: raw_leaf_hash_mismatch`.

The output JSON carries:
- `replay_result`: `REPLAY_VERIFIED` or `REPLAY_FAILED`
- `leaf_found`: `true` or `false`
- `computed_root_hash`: the root hash computed during replay
- `stored_root_hash`: the root hash on record in `KoreChain.Validators`
- `tree_depth`: number of levels traversed
- `replay_timestamp`: UTC timestamp of the replay operation
- `kit_version`: version of `ForensicReplayKit` used (for chain-of-custody)

This output is itself a sovereign artefact and must be anchored before it can be submitted to the Board.


### 4.3 PostgreSQL (Fabric.Data)

#### 4.3.1 Purpose and charter

`PostgreSQL (Fabric.Data)` is the sovereign control surface within the Double Anchor & Proofs track responsible for Merkle path proving membership of a leaf in a root. Its charter is to make `InclusionProof` and related corridor evidence attributable, reviewable, and governable under the posture:

> "Inclusion/exclusion proof production and verification."

Every production action on `PostgreSQL (Fabric.Data)` is LICK-signed, timestamped, and anchored on KoreChain within the sovereign evidence SLO (90 seconds for write operations; 300 seconds for batch compactions). No operation completes without an anchor reference except under a documented sovereign compaction-lag waiver.

`PostgreSQL (Fabric.Data)` is the persistent data layer that stores all proof records, `HashChainLedger` entries, and `WitnessLedger` records. It is the source of truth for `InclusionProof` and `ExclusionProof` artefacts. The `ProofPortal` exposes a rate-limited, entitlement-controlled public API over these records. The `ProofRevocation` workflow writes revocation records to this module. All records are retained for a minimum of seven years under sovereign doctrine.

#### 4.3.2 Subsystems and named components

| Component | Role | Doctrinal pillar |
|---|---|---|
| `InclusionProof` | Merkle path proving membership of a leaf in a root | Inclusion/exclusion proof production and verification |
| `ExclusionProof` | Proof that a claimed leaf is not in a committed root | Proof retention, rotation, and revocation |
| `ProofRetentionPolicy` | Retention schedule for proof artefacts per asset class | Proof retention, rotation, and revocation |
| `ProofRevocation` | Documented revocation of a previously published proof | Audit-chain integrity under institutional review |
| `HashChainLedger` | SHA-256 forward-chained audit log | Inclusion/exclusion proof production and verification |
| `WitnessLedger` | Ledger of external anchor confirmations with independent signers | Inclusion/exclusion proof production and verification |
| `ProofPortal` | Public-facing API emitting proofs with rate-limit and entitlement | Audit-chain integrity under institutional review |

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
| `proof_type` | varchar(32) | `INCLUSION` or `EXCLUSION` | 7 years |
| `root_ref` | varchar(128) | Reference to the committed `MerkleRoot` this proof applies to | 7 years |
| `merkle_path` | jsonb | Ordered array of sibling hashes forming the Merkle path | 7 years |
| `leaf_hash` | varchar(128) | SHA-256 hash of the leaf record being proved | 7 years |
| `revoked_by` | varchar(128) | Reference to a `ProofRevocation` record, if revoked; null otherwise | 7 years |
| `recorded_at` | timestamptz | Timestamp of capture or state change | 7 years |

#### 4.3.4 Sovereign API surfaces

| Endpoint | Method | Purpose | Auth requirement |
|---|---|---|---|
| `/v1/double-anchor-proofs/postgresql_fabric_data/status` | GET | Returns data layer operational status | LICK-signed bearer + `X-Kore-Corridor` |
| `/v1/double-anchor-proofs/postgresql_fabric_data/evidence/{id}` | GET | Retrieves a specific evidence record | LICK-signed bearer + `X-Kore-Corridor` |
| `/v1/double-anchor-proofs/postgresql_fabric_data/review` | POST | Initiates a review session on an evidence set | LICK-signed bearer + `X-Kore-Corridor` |
| `/v1/double-anchor-proofs/postgresql_fabric_data/attest` | POST | Submits a signed attestation | LICK-signed bearer + `X-Kore-Corridor` |
| `/v1/double-anchor-proofs/postgresql_fabric_data/anchor` | POST | Re-submits anchor request for a pending record | LICK-signed bearer + `X-Kore-Corridor` |
| `/v1/proof-portal/inclusion/{root_id}/{entity_id}` | GET | Returns `InclusionProof` for an entity against a root | LICK-signed bearer + rate-limit header |
| `/v1/proof-portal/exclusion/{root_id}/{entity_id}` | GET | Returns `ExclusionProof` for an entity against a root | LICK-signed bearer + rate-limit header |
| `/v1/proof-revocation` | POST | Writes a `ProofRevocation` record; requires SA countersignature | LICK-signed bearer + Sovereign Auditor countersign |

#### 4.3.5 `InclusionProof` and `ExclusionProof` — worked example showing the mutual exclusion rule

Operator A submits a request for an `InclusionProof` for entity `KN-ENT-2024-0400` against root `sha256:9D1E4F...` (the 16:00:00 UTC batch). The proof service queries `HashChainLedger`: entity `KN-ENT-2024-0400` is found at leaf position 23 in the batch. The proof is generated with `proof_type=INCLUSION`, `leaf_hash=sha256:5A2B...`, and `merkle_path=[sha256:8C3D..., sha256:1F9A..., sha256:4E7B..., sha256:2C6D..., sha256:A1F3..., sha256:9B2E...]`.

Operator B, working on the same root but unaware of Operator A's submission, submits a request for an `ExclusionProof` for entity `KN-ENT-2024-0400` against root `sha256:9D1E4F...`. The proof service detects that an anchored `InclusionProof` already exists for this entity and this root. Under sovereign doctrine, an `InclusionProof` and an `ExclusionProof` must never both be accepted for the same entity against the same root. The proof service refuses Operator B's request with HTTP 409 and `reason=proof_contradiction_detected`. Sentinel opens `CASE_ELEVATED` on Operator B's persona for attempted contradiction submission.

#### 4.3.6 `ProofRevocation` — state transition

A `ProofRevocation` record is written when a previously published proof is found to be false, superseded, or issued in error. The state transition is:

```
Original proof: state_code=1 (ACCEPTED), anchor_tx_id=ktx:0x5C3A...
        |
        | ProofRevocation submitted with SA countersignature
        v
Revocation record: state_code=3 (CANCELLED), anchor_tx_id=null (pending)
        |
        | Anchor SLO: 90 seconds
        v
Revocation record: state_code=3 (CANCELLED), anchor_tx_id=ktx:0x7D4B...
```

Critically, `ProofRevocation` does not modify the original proof record. The original proof record retains its `state_code=1` and its original `anchor_tx_id`. The revocation record is a new, separate sovereign assertion that the original is no longer valid. Any system querying for valid proofs must check for the existence of a `ProofRevocation` record referencing the original before treating it as valid. A proof with `revoked_by` populated is not valid evidence regardless of its `state_code`.


### 4.4 Sovereign Evidence SLO Reference

All production operations within the Double Anchor & Proofs track are bound by the following sovereign evidence service-level obligations (SLOs). An SLO is not a target — it is an absolute sovereign obligation. Breach triggers automatic Sentinel escalation regardless of whether the anchor eventually succeeds.

| Operation type | SLO | First breach trigger | Escalation after 3 failures |
|---|---|---|---|
| Single-record write (`DoubleAnchorReceipt`, `InclusionProof`, `ExclusionProof`, `ProofRevocation`) | 90 seconds | `anchor_pending=true` beyond 90 s → auto-requeue | `CASE_ELEVATED` → Sovereign Auditor |
| Batch compaction (`AnchorCompactor`) | 300 seconds | `CASE_OPEN` on corridor coordinator | `CASE_ELEVATED` → Sovereign Auditor |
| `ChainWitness` quorum (3-of-5) | 60 minutes | Sovereign Auditor notification | Corridor suspension protocol |
| `ProofRetentionPolicy` re-attestation | 24 months | Registrar written warning | Delivery halt until renewed |
| KoreChain external anchor cadence | 15 minutes | Sentinel dashboard alert | `CASE_OPEN` on compaction coordinator |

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

**Doctrinal anchor.** `DoubleAnchorReceipt` satisfies the pillar *'Atomic double-anchor — DB write and chain anchor as one receipt.'* At the Associate tier the candidate understands the sovereign meaning of this concept, locates it in `KoreChain`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `DoubleAnchorReceipt` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `DoubleAnchorReceipt` with `MerkleRoot` because both appear in `KoreChain`. They are distinct: `DoubleAnchorReceipt` is the atomic pair for a single event while `MerkleRoot` is the committed root over a block of events.

**Operational procedure.** The operator submits a LICK-signed envelope to `POST /v1/double-anchor-proofs/korechain/attest`. The gateway validates the signature and corridor entitlement, writes the DB record (`state_code=1`, `anchor_pending=true`), and submits the anchor payload asynchronously. The operator polls `GET /v1/double-anchor-proofs/korechain/evidence/{id}` until `anchor_pending=false`. If `anchor_pending=true` persists beyond 90 seconds the operator must not release the record and must open a Sentinel case immediately.

**Failure consequence.** If `anchor_tx_id=null` persists beyond the SLO, the record is a sovereign evidence gap and all downstream operations referencing it are suspended. After three failed re-submissions Sentinel opens `CASE_ELEVATED`, the record enters `anchor_failed`, and no evidence package referencing it is admissible until the Sovereign Auditor signs off on resolution or cancellation.


### 5.2 `MerkleRoot`

**Definition.** Committed root over a block of sovereign events.

**Doctrinal anchor.** `MerkleRoot` satisfies the pillar *'Merkle root construction and witness retention.'* At the Associate tier the candidate understands the sovereign meaning of this concept, locates it in `KoreChain.Validators`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `MerkleRoot` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `MerkleRoot` with `InclusionProof` because both appear in `KoreChain.Validators`. They are distinct: `MerkleRoot` is the committed root over a block of events; `InclusionProof` is the Merkle path for a specific leaf within that root. The root precedes the proof; a proof without a root is incoherent.

**Operational procedure.** The operator does not write `MerkleRoot` records directly — `AnchorCompactor` constructs them during a batch compaction window on the 15-minute cadence. The compaction service aggregates a block of events, computes the SHA-256 Merkle tree, writes the root record, and submits the anchor payload. The operator monitors SLO compliance (300-second batch window) via the Sentinel dashboard.

**Failure consequence.** A `MerkleRoot` with `anchor_tx_id=null` cannot serve as the basis for `InclusionProof` or `ExclusionProof` generation. All proofs generated against an unanchored root are unverifiable. If discovered during a regulatory audit, every proof referencing the unanchored root must be re-evaluated and potentially re-issued under `ProofRevocation`.


### 5.3 `InclusionProof`

**Definition.** Merkle path proving membership of a leaf in a root.

**Doctrinal anchor.** `InclusionProof` satisfies the pillar *'Inclusion/exclusion proof production and verification.'* At the Associate tier the candidate understands the sovereign meaning of this concept, locates it in `PostgreSQL (Fabric.Data)`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `InclusionProof` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `InclusionProof` with `ExclusionProof` because both appear in `PostgreSQL (Fabric.Data)`. They are distinct: `InclusionProof` proves presence; `ExclusionProof` proves absence. An `InclusionProof` and an `ExclusionProof` must never both be accepted for the same entity against the same root — this constitutes a sovereign evidence contradiction.

**Operational procedure.** The operator submits a proof request specifying the target leaf identifier and the committed `MerkleRoot` identifier. The service verifies the leaf against `HashChainLedger` records for that root, constructs the Merkle path, and writes the proof record. The proof record must achieve `anchor_tx_id` within the SLO before it may be used in any downstream sovereign operation. Verification is performed by running `ForensicReplayKit` — a `REPLAY_VERIFIED` result confirms the proof is cryptographically sound.

**Failure consequence.** A cryptographically false `InclusionProof` (`ForensicReplayKit` returns `REPLAY_FAILED: raw_leaf_hash_mismatch`) is not an evidence gap — it is a false sovereign record. All downstream operations that relied on it are retrospectively contaminated. Resolution requires: (1) `ProofRevocation` (`state_code=3`) countersigned by the Sovereign Auditor; (2) a corrective `ExclusionProof` against the same root; (3) both artefacts anchored on KoreChain; (4) written regulator notification.


### 5.4 `ExclusionProof`

**Definition.** Proof that a claimed leaf is not in a committed root.

**Doctrinal anchor.** `ExclusionProof` satisfies the pillar *'Proof retention, rotation, and revocation.'* At the Associate tier the candidate understands the sovereign meaning of this concept, locates it in `KoreChain`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `ExclusionProof` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `ExclusionProof` with `ProofRetentionPolicy` because both appear in `KoreChain`. They are distinct: `ExclusionProof` is a cryptographic proof of non-membership; `ProofRetentionPolicy` is an administrative retention schedule.

**Operational procedure.** The operator submits a proof request naming the entity and the committed `MerkleRoot`. The service confirms the leaf is absent from the retained `HashChainLedger` records, constructs the exclusion path (the sorted boundary between adjacent leaves where the absent leaf would appear), and writes the proof record. An `ExclusionProof` and an `InclusionProof` must never both be accepted for the same entity against the same root. If both are submitted, the later submission triggers `CASE_ELEVATED` and both must be reviewed by the Sovereign Auditor.

**Failure consequence.** If an `ExclusionProof` is accepted but the entity is later found to be present in the root (confirmed by `ForensicReplayKit`), the exclusion proof is false. This constitutes a sovereign evidence contradiction. Both the false `ExclusionProof` and the correct `InclusionProof` must be submitted to the Sovereign Auditor; the false proof is revoked via `ProofRevocation`; the regulator is notified under ISO/IEC 27037.


### 5.5 `ProofRetentionPolicy`

**Definition.** Retention schedule for proof artefacts per asset class.

**Doctrinal anchor.** `ProofRetentionPolicy` satisfies the pillar *'Proof retention, rotation, and revocation.'* At the Associate tier the candidate understands the sovereign meaning of this concept, locates it in `KoreChain.Validators`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `ProofRetentionPolicy` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes describe the 7-year floor as a database parameter rather than a sovereign obligation. The sovereign obligation survives system migrations, technology decommissioning, and personnel changes. The retention period is an obligation on the Kore Nation, not a configuration value.

**Operational procedure.** `ProofRetentionPolicy` records are written at corridor setup and renewed every 24 months. The operator produces a policy record specifying: the corridor identifier, the proof types covered, the retention period (minimum 7 years under sovereign doctrine; indefinite for Bond Court matters), and the SA countersignature. The record must be anchored on KoreChain before any proofs on that corridor can be certified.

**Failure consequence.** An expired `ProofRetentionPolicy` (renewal window missed by more than the grace period) means all proofs on the affected corridor are technically operating without a sovereign retention mandate. The operator must cease certifying new proofs, acknowledge the gap in writing to the Sovereign Auditor, compile the gap analysis, and complete the re-attestation process before operations resume.


### 5.6 `ProofRevocation`

**Definition.** Documented revocation of a previously published proof.

**Doctrinal anchor.** `ProofRevocation` satisfies the pillar *'Audit-chain integrity under institutional review.'* At the Associate tier the candidate understands the sovereign meaning of this concept, locates it in `PostgreSQL (Fabric.Data)`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `ProofRevocation` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes conflate `ProofRevocation` with record deletion. `ProofRevocation` adds a new sovereign record (`state_code=3 CANCELLED`) to the chain — it does not remove or alter the original proof. Both the original and the revocation record are retained for seven years.

**Operational procedure.** `ProofRevocation` is triggered when a previously published proof is found to be false, superseded, or issued in error. The operator submits a revocation record referencing the original proof's identifier. The revocation record is written with `state_code=3` (CANCELLED) and must carry a Sovereign Auditor countersignature before anchoring. The revocation record carries the `reason_code`, the `revoked_by_persona_ref`, and the `sa_countersignature` fields in addition to the standard model fields.

**Failure consequence.** A proof that should be revoked but has no `ProofRevocation` record remains live in the audit trail as if it were valid. Any downstream operation, adjudication, or regulatory filing that relies on the unrevoked proof is contaminated. If the un-revoked proof is discovered during a Board inspection, the operator who knew of the falsification and did not initiate revocation faces Bond of Honour proceedings.


### 5.7 `AnchorCompactor`

**Definition.** Periodic compaction of anchor artefacts into audit bundles.

**Doctrinal anchor.** `AnchorCompactor` satisfies the pillar *'Evidence must survive Board, regulator, and sovereign-auditor scrutiny.'* At the Associate tier the candidate understands the sovereign meaning of this concept, locates it in `KoreChain`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `AnchorCompactor` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `AnchorCompactor` with `ChainWitness` because both contribute to evidence integrity. They are distinct: `AnchorCompactor` assembles and batches artefacts; `ChainWitness` independently co-signs the root of that batch.

**Operational procedure.** After the compaction cycle fires (cadence: every 15 minutes, SLO: 300 seconds), the operator confirms successful execution by querying `GET /v1/anchor-compactor/last-run`. The response must carry `status=COMPLETED` and a `compacted_count` greater than zero if anchor records were pending. If the status is `FAILED`, the operator re-triggers compaction manually via `POST /v1/anchor-compactor/run` and monitors until `COMPLETED`. Three consecutive `FAILED` cycles trigger automatic `CASE_ELEVATED`.

**Failure consequence.** If `AnchorCompactor` is absent or non-functional, anchor artefacts accumulate indefinitely in the staging area. Records with `anchor_pending=true` are never resolved; `AuditBundleEnvelope` production is blocked; and any regulatory discovery request during this period cannot be satisfied — the evidence is present in the database but has not been assembled into the sovereign-compliant bundle format required under ISO/IEC 27037.


### 5.8 `ChainWitness`

**Definition.** Independent observer co-signing external anchor confirmations.

**Doctrinal anchor.** `ChainWitness` satisfies the pillar *'Atomic double-anchor — DB write and chain anchor as one receipt.'* At the Associate tier the candidate understands the sovereign meaning of this concept, locates it in `KoreChain.Validators`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `ChainWitness` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `ChainWitness` with `HashChainLedger` because both appear in `KoreChain.Validators`. They are distinct: `ChainWitness` is the independent observer co-signing process; `HashChainLedger` is the forward-chained log of events that witnesses verify against.

**Operational procedure.** When a `MerkleRoot` commit is submitted, `ChainWitness` broadcasts the proposed root to all registered observers. Each observer independently validates the root against its own replica of the `HashChainLedger` and returns a signed co-signature. The module collects responses for up to 60 minutes (the ChainWitness quorum SLO). When at least 3-of-5 co-signatures are received, the root is confirmed and `anchor_tx_id` is populated.

**Failure consequence.** A `MerkleRoot` record without a valid 3-of-5 `ChainWitness` quorum co-signature cannot be used as independent evidence in a Board or regulatory proceeding — it is self-attesting, violating the `DEPENDABLE` pillar. Under Basel Committee obligations, capital records relying on an unwitnessed root must be disclosed as unverifiable in the relevant regulatory filing until the quorum record is retroactively satisfied under a Sovereign Auditor waiver.


### 5.9 `HashChainLedger`

**Definition.** SHA-256 forward-chained audit log.

**Doctrinal anchor.** `HashChainLedger` satisfies the pillar *'Merkle root construction and witness retention.'* At the Associate tier the candidate understands the sovereign meaning of this concept, locates it in `PostgreSQL (Fabric.Data)`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `HashChainLedger` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `HashChainLedger` with `RootCommitSchedule` because both appear in the same operational context. They are distinct: `HashChainLedger` is the continuous event log; `RootCommitSchedule` is the cadence at which batches of events from that log are committed to a root.

**Operational procedure.** Every sovereign event appended to `HashChainLedger` carries: `leaf_id` (UUIDv4), `event_ref`, `sha256_hash` of the event payload, and `prev_leaf_hash` (SHA-256 hash of the immediately preceding leaf). The appending module validates that `prev_leaf_hash` matches the stored hash of the previous record before writing. If the validation fails — indicating a chain break — the write is rejected and `CASE_ELEVATED` is opened automatically. The operator must never manually patch a leaf; all corrections are applied by appending a resolution leaf under Sovereign Auditor supervision.

**Failure consequence.** A chain break in `HashChainLedger` invalidates all evidence appended after the break point. No `InclusionProof` or `ExclusionProof` can be verified against a root constructed from a broken chain — the `ForensicReplayKit` will return `REPLAY_FAILED: chain_integrity_broken` for any proof in the post-break segment.


### 5.10 `RootCommitSchedule`

**Definition.** Cadence at which roots are committed and externally anchored.

**Doctrinal anchor.** `RootCommitSchedule` satisfies the pillar *'Proof retention, rotation, and revocation.'* At the Associate tier the candidate understands the sovereign meaning of this concept, locates it in `KoreChain`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `RootCommitSchedule` is missing or violated. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes describe `RootCommitSchedule` as optional configuration rather than a sovereign obligation. The 15-minute external anchor cadence is a sovereign posture constant, not a preference. Any root that falls outside the schedule window must be disclosed as an out-of-schedule commit.

**Operational procedure.** `RootCommitSchedule` defines: (1) the batch window duration (15 minutes between anchor commits); (2) the maximum leaf age within a batch (leaves older than the window must be collected in the subsequent batch rather than deferred indefinitely); (3) the anchor submission timestamp which must be within the schedule window to be schedule-compliant. The operator monitoring `RootCommitSchedule` compliance queries `GET /v1/double-anchor-proofs/korechain/status` and confirms `last_commit_within_schedule=true`.

**Failure consequence.** A root committed outside the schedule window is a schedule anomaly. It must be disclosed to the Sovereign Auditor and logged in the incident register. A pattern of off-schedule commits suggests compaction service degradation and triggers a structured investigation.


### 5.11 `DisputeResolutionPack`

**Definition.** Evidence bundle for cryptographic dispute resolution.

**Doctrinal anchor.** `DisputeResolutionPack` satisfies the pillar *'Proof retention, rotation, and revocation.'* At the Associate tier the candidate understands the sovereign meaning of this concept, locates it in `KoreChain.Validators`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario involving a dispute between counterparties where `DisputeResolutionPack` is the evidence basis. The candidate identifies the required components of the pack, explains the witness co-signature requirement, and states the anchoring obligations.

**Common misreading.** Candidates sometimes describe a `DisputeResolutionPack` as a collection of assertions — a party's claim that certain events occurred. A `DisputeResolutionPack` is a cryptographic evidence bundle: it contains anchored `MerkleRoot` records with `ChainWitness` co-signatures, the relevant `InclusionProof` or `ExclusionProof` records, and the `ForensicReplayKit` output confirming the proof chain. Assertions without cryptographic backing are not components of a valid pack.

**Operational procedure.** The operator assembles a `DisputeResolutionPack` by: (1) identifying the corridors and time windows covered by the dispute; (2) extracting all relevant `MerkleRoot` records with confirmed `ChainWitness` quorum; (3) extracting all relevant `InclusionProof` and `ExclusionProof` records; (4) running `ForensicReplayKit` for each proof to confirm `REPLAY_VERIFIED`; (5) assembling all artefacts into a signed bundle with a Sovereign Auditor counter-signature; (6) anchoring the bundle envelope on KoreChain.

**Failure consequence.** A `DisputeResolutionPack` that references an unanchored `MerkleRoot` or an unverified proof is inadmissible as sovereign evidence. If submitted to a Bond Court or regulator in this state, the submission constitutes a Bond of Honour infraction and potentially contempt of a sovereign proceeding.


### 5.12 `ProofPortal`

**Definition.** Public-facing API emitting proofs with rate-limit and entitlement.

**Doctrinal anchor.** `ProofPortal` satisfies the pillar *'Audit-chain integrity under institutional review.'* At the Associate tier the candidate understands the sovereign meaning of this concept, locates it in `PostgreSQL (Fabric.Data)`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where a `ProofPortal` response is received with an unexpected state code. The candidate explains the meaning of the state code, identifies any compliance concern, and states the corrective action.

**Common misreading.** Candidates sometimes treat `ProofPortal` as a simple query interface that mirrors the database state. `ProofPortal` is a sovereign-controlled access surface with rate-limiting and entitlement enforcement: it only emits proofs that have `anchor_tx_id` populated, `anchor_pending=false`, and no unresolved `ProofRevocation` record. A `ProofPortal` response of `state_code=1` does not mean "database record exists" — it means the record is complete sovereign evidence on all five criteria.

**Operational procedure.** The operator queries `GET /v1/proof-portal/inclusion/{root_id}/{entity_id}` or `GET /v1/proof-portal/exclusion/{root_id}/{entity_id}`. The portal returns either the full proof record (if all criteria are met) or an error with a specific `reason` code: `proof_not_found`, `anchor_pending`, `proof_revoked`, `rate_limit_exceeded`, or `entitlement_insufficient`. The rate-limit is expressed in proof-requests-per-minute per persona; exceeding it returns HTTP 429.

**Failure consequence.** A `ProofPortal` response of `state_code=1` with `anchor_tx_id=null` is an internal consistency error — the portal should never emit such a response. If one is observed, it indicates a data layer defect and must be escalated to `CASE_ELEVATED` immediately. The record in question must not be used as evidence until the defect is resolved.


### 5.13 `AuditBundleEnvelope`

**Definition.** Signed audit bundle with proof metadata and scope.

**Doctrinal anchor.** `AuditBundleEnvelope` satisfies the pillar *'Atomic double-anchor — DB write and chain anchor as one receipt.'* At the Associate tier the candidate understands the sovereign meaning of this concept, locates it in `KoreChain`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present an `AuditBundleEnvelope` artefact with `anchor_pending=true`. The candidate identifies the compliance concern, states the SLO that has been breached, and describes the corrective action required before the bundle can be submitted to a regulator.

**Common misreading.** Candidates sometimes treat an `AuditBundleEnvelope` as a folder or zip file of exported records. An `AuditBundleEnvelope` is a sovereign record in its own right: it has its own `korechain_id`, `state_code`, `anchor_tx_id`, and `anchor_pending` fields. The envelope must be anchored on KoreChain, not merely assembled. An assembled but unanchored envelope is not a valid sovereign submission.

**Operational procedure.** The operator assembles an `AuditBundleEnvelope` by: (1) specifying the scope (corridors, time window, record types, persona handles); (2) extracting all in-scope records from the relevant modules; (3) computing a SHA-256 hash of the bundle contents; (4) writing the envelope record with `scope_hash=sha256:...` and `record_count=N`; (5) submitting the envelope to the anchor queue; (6) waiting for `anchor_tx_id` to be populated within the SLO before transmitting to any external party. The envelope hash and the anchor transaction together constitute the chain-of-custody reference under ISO/IEC 27037.

**Failure consequence.** An `AuditBundleEnvelope` with `anchor_pending=true` is not transmittable as sovereign evidence. If transmitted to a regulator in this state, the chain-of-custody under ISO/IEC 27037 is not established and the bundle may be inadmissible. The Sovereign Auditor must endorse the envelope before any transmission.


### 5.14 `ForensicReplayKit`

**Definition.** Tool reproducing a proof from raw ledger data.

**Doctrinal anchor.** `ForensicReplayKit` satisfies the pillar *'Evidence must survive Board, regulator, and sovereign-auditor scrutiny.'* At the Associate tier the candidate understands the sovereign meaning of this concept, locates it in `KoreChain.Validators`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may ask the candidate to describe the steps `ForensicReplayKit` takes to verify an `InclusionProof`, and what the possible return values mean. The candidate must name `REPLAY_VERIFIED` and `REPLAY_FAILED: raw_leaf_hash_mismatch` and explain the sovereign consequence of each.

**Common misreading.** Candidates sometimes describe `ForensicReplayKit` as a debugging tool used only when something has gone wrong. `ForensicReplayKit` is a routine sovereignty tool: it is run as a standard step in Board inspections, regulatory audits, and `DisputeResolutionPack` assembly. Proofs that have never been independently verified by `ForensicReplayKit` are not considered fully attested under sovereign doctrine.

**Operational procedure.** The operator invokes `ForensicReplayKit` by submitting the proof identifier and the root identifier. The kit re-executes the original Merkle construction from the retained `HashChainLedger` leaf records, independently of the stored proof. The result is `REPLAY_VERIFIED` (proof is cryptographically sound) or `REPLAY_FAILED` with a specific failure code. Possible failure codes include: `raw_leaf_hash_mismatch` (the stored leaf hash does not match a re-hash of the raw record), `chain_integrity_broken` (the `HashChainLedger` has a break in the prev-leaf chain), and `root_not_found` (the referenced root has no retained leaf records).

**Failure consequence.** `REPLAY_FAILED` means the proof is cryptographically unverifiable. A Board of Examiners inspector who receives `REPLAY_FAILED` for any proof in an evidence set will reject the entire set until the failure is explained and resolved. The proof must be revoked via `ProofRevocation` and a corrective proof produced if the underlying data is intact.


### 5.15 `WitnessLedger`

**Definition.** Ledger of external anchor confirmations with independent signers.

**Doctrinal anchor.** `WitnessLedger` satisfies the pillar *'Inclusion/exclusion proof production and verification.'* At the Associate tier the candidate understands the sovereign meaning of this concept, locates it in `PostgreSQL (Fabric.Data)`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a `WitnessLedger` record showing fewer than 3 co-signatures. The candidate identifies the quorum deficiency, names the minimum threshold, and states the sovereign consequence.

**Common misreading.** Candidates sometimes conflate `WitnessLedger` with `HashChainLedger` because both are ledger records in `PostgreSQL (Fabric.Data)`. They serve distinct functions: `HashChainLedger` is the forward-chained log of events; `WitnessLedger` is the record of external observer co-signatures for committed roots. A `HashChainLedger` entry records that an event happened; a `WitnessLedger` entry records that independent observers confirmed the root containing that event.

**Operational procedure.** When a `MerkleRoot` achieves its 3-of-5 `ChainWitness` quorum, the `WitnessLedger` record is written: it carries the `root_ref`, the `witness_count` (minimum 3), the `witness_identifiers` array (the persona handles of the witnesses who co-signed), and the `quorum_achieved_at` timestamp. The `WitnessLedger` record is anchored on KoreChain within the 90-second SLO. The `WitnessLedger` record is the long-term archival evidence that the root was independently verified at the time of commitment.

**Failure consequence.** A `WitnessLedger` record with `witness_count` less than 3 indicates a quorum shortfall. The associated `MerkleRoot` cannot be used as independent evidence. Under Basel Committee requirements, any capital record that relies on a quorum-deficient root must be disclosed to the regulator as relying on unwitnessed evidence.


## 6. Compliance and Regulatory Obligations — Associate Tier

### 6.1 ISO 20022 — Asset Tokenisation Messaging

**What the Associate must understand.** ISO 20022 establishes the structure and completeness obligations for asset tokenisation messages exchanged on the corridor. Every `DoubleAnchorReceipt` is a messaging event subject to ISO 20022 field-completeness. The Associate must:

1. Identify which corridor events are ISO 20022 messaging events.
2. Confirm that all mandatory ISO 20022 fields (`corridor_ref`, `persona_ref`, `recorded_at`) are present and well-formed.
3. Recognise that a record with a null mandatory field is not ISO 20022 compliant and must be escalated.
4. Describe the disclosure obligation when an out-of-sequence event is detected in the ISO 20022 record set.

**What the Associate must be able to describe.** The Associate must be able to explain in a viva: "A `DoubleAnchorReceipt` record with `corridor_ref=null` is an ISO 20022 field-completeness failure. The record must be quarantined, escalated to the Sovereign Auditor, and a written disclosure prepared for any regulator who may have relied on the incomplete record."

### 6.2 Basel Committee — Cryptoasset Prudential Treatment

**What the Associate must understand.** The Basel Committee framework requires that records affecting an entity's capital or risk position are retained with a complete anchor chain and are producible for regulatory examination without modification. The Associate must:

1. Identify which corridor records are capital-affecting (any record affecting an asset position, liability position, or exposure metric).
2. Confirm that all capital-affecting records have `anchor_tx_id` populated and `anchor_pending=false`.
3. Recognise that a capital-affecting record with `anchor_tx_id=null` is not compliant with the Basel Committee prudential treatment framework and must be disclosed.
4. Describe the retention obligation: a minimum of seven years for capital-affecting records under sovereign doctrine, consistent with Basel Committee retention guidance.

**What the Associate must be able to describe.** The Associate must be able to explain the disclosure obligation: "Any capital-affecting record that is a sovereign evidence gap must be disclosed to the regulator with a written explanation of the anchor failure, the re-anchoring steps taken, and the final evidence state."

### 6.3 NIST SP 800-107 — Hash Function Security Recommendations

**What the Associate must understand.** NIST SP 800-107 governs the hash algorithms used in Merkle tree construction and `HashChainLedger` entries. The Associate must:

1. Name the approved hash algorithms: SHA-256, SHA-384, SHA-512.
2. Name the deprecated algorithms that must not appear in sovereign records: MD5, SHA-1.
3. Confirm that all `HashChainLedger` entries use an approved algorithm.
4. Describe the remediation path when a deprecated algorithm is discovered in an existing record.

**What the Associate must be able to describe.** The Associate must be able to explain the response to discovering an MD5 hash in a `HashChainLedger` entry: "An MD5 hash in a `HashChainLedger` entry is a NIST SP 800-107 compliance breach. The entry must be flagged, the regulator notified, and a corrective SHA-256 re-hash produced from the original raw data if available. If the original raw data is not available, the entry must be disclosed as a non-upgradeable compliance gap."

### 6.4 RFC 6962 — Certificate Transparency and Merkle Tree Patterns

**What the Associate must understand.** RFC 6962 governs the append-only semantics of the audit log and the independence of Merkle root construction. The Associate must:

1. Understand that the `HashChainLedger` is append-only: no entry may be modified or deleted after writing.
2. Understand that Merkle roots must be independently reproducible from the retained leaf records.
3. Recognise that a `ForensicReplayKit` result of `REPLAY_FAILED` indicates a violation of RFC 6962's reproducibility requirement.
4. Describe the consequence of a non-reproducible root in a dispute resolution context.

**What the Associate must be able to describe.** The Associate must be able to explain RFC 6962's relevance: "RFC 6962 requires that the audit log is append-only and that any committed root can be independently reproduced. A `MerkleRoot` that cannot be reproduced by `ForensicReplayKit` from the retained leaf records violates RFC 6962 and cannot be used in a `DisputeResolutionPack`."

### 6.5 ISO/IEC 27037 — Digital Evidence Handling

**What the Associate must understand.** ISO/IEC 27037 governs the chain-of-custody obligations for all digital evidence produced on this corridor. The Associate must:

1. Understand that the chain of custody begins at the point of original capture (`recorded_at`).
2. Understand that transmission to a regulator or Board requires a hash-before-transmission step that is itself retained as chain-of-custody evidence.
3. Recognise that scope confirmation in writing is required before any evidence extraction.
4. Describe the consequence of transmitting evidence without establishing the chain of custody.

**What the Associate must be able to describe.** The Associate must be able to explain: "Before transmitting an `AuditBundleEnvelope` to a regulator, I must: (1) obtain written scope confirmation from the Sovereign Auditor; (2) compute a SHA-256 hash of the bundle and timestamp it; (3) retain the hash and timestamp as chain-of-custody evidence. Transmitting without these steps breaks the ISO/IEC 27037 chain of custody and may render the evidence inadmissible."


## 7. Associate Role Obligations

The following table defines the operational obligations that the holder of `KN-A-DLT-DAP` must be able to discharge. The time targets are sovereign obligations, not aspirational targets.

| Obligation | Time target | Evidence required | Escalation if missed |
|---|---|---|---|
| Locate a named record in the audit trail when presented with a UUID | 3 minutes | Screenshot of record with `anchor_tx_id` visible | Invigilator notation; panel deduction |
| Identify the doctrinal pillar satisfied by a named concept | Immediate (no notes) | Verbal or written identification in assessment | Immediate fail on that question |
| Name the module in which a concept resides | Immediate (no notes) | Verbal or written identification in assessment | Immediate fail on that question |
| Recognise a sovereign evidence gap (`anchor_tx_id=null`) in a presented artefact | 2 minutes | Written identification with doctrinal basis | Panel deduction |
| State the sovereign SLO for a write operation | Immediate | Verbal: "90 seconds for writes, 300 seconds for batch" | Deduction |
| State the sovereign SLO for a batch compaction | Immediate | Verbal: "300 seconds" | Deduction |
| State the minimum `ChainWitness` quorum | Immediate | Verbal: "3-of-5" | Deduction |
| Name the applicable regulatory anchor for a presented scenario | 5 minutes | Written answer citing anchor name verbatim | Deduction |
| Draft a corrective action for a compliance gap | 15 minutes | Written corrective action referencing named records and anchors | Panel deduction |
| Describe the Bond of Honour obligation in a given scenario | Immediate | Verbal or written; no prompting | Deduction |
| Confirm that a `ProofRetentionPolicy` is current before operating | 5 minutes | Check of `recorded_at` and re-attestation date | Escalation to invigilator |
| Verify that an `AuditBundleEnvelope` is anchored before transmitting | 3 minutes | Confirmation of `anchor_pending=false` and `anchor_tx_id` populated | Do not transmit; escalate |


## 8. Failure Mode Reference

The following table provides a complete reference of failure modes that the Associate must be able to recognise, name, and describe. For each failure mode, the table identifies the describing term, the defending discipline, and the named subsystem.

| Failure mode | Describing term | Defending discipline | Named subsystem |
|---|---|---|---|
| DB write succeeds; chain anchor never populated | `anchor_pending=true` beyond SLO | Atomic double-anchor | `KoreChain` |
| Chain anchor confirmed; DB record missing | Orphaned anchor | Atomic double-anchor | `KoreChain` |
| Merkle root committed; `ChainWitness` quorum not reached | Unwitnessed root | Merkle root construction and witness retention | `KoreChain.Validators` |
| `InclusionProof` and `ExclusionProof` both exist for same entity/root | Proof contradiction | Inclusion/exclusion proof production and verification | `PostgreSQL (Fabric.Data)` |
| `ForensicReplayKit` returns `REPLAY_FAILED` for a stored proof | Non-reproducible proof | Evidence must survive Board scrutiny | `KoreChain.Validators` |
| `HashChainLedger` chain break at position N | Chain integrity break | Inclusion/exclusion proof production and verification | `PostgreSQL (Fabric.Data)` |
| `ProofRevocation` record exists but has `anchor_tx_id=null` | Unanchored revocation | Audit-chain integrity under institutional review | `PostgreSQL (Fabric.Data)` |
| `AnchorCompactor` has not fired within the 15-minute cadence | Schedule anomaly | Evidence must survive Board scrutiny | `KoreChain` |
| `ProofRetentionPolicy` re-attestation window exceeded by >30 days | Expired retention mandate | Proof retention, rotation, and revocation | `KoreChain.Validators` |
| `AuditBundleEnvelope` transmitted without hash-before-transmission | Chain-of-custody break | Audit-chain integrity under institutional review | `KoreChain` |
| `MerkleRoot` contains MD5-hashed leaf records | NIST hash deprecation breach | Evidence must survive Board scrutiny | `KoreChain.Validators` |
| Proof submitted after revocation; `revoked_by` field populated | Post-revocation proof use | Proof retention, rotation, and revocation | `PostgreSQL (Fabric.Data)` |
| `state_code=5` (STUCK) persists without Sovereign Auditor review | Cross-module atomicity failure | Atomic double-anchor | All modules |
| `DisputeResolutionPack` references unverified proof | Inadmissible dispute pack | Proof retention, rotation, and revocation | `KoreChain.Validators` |
| `WitnessLedger` shows `witness_count` < 3 | Quorum-deficient witness record | Merkle root construction and witness retention | `PostgreSQL (Fabric.Data)` |


## 9. References

1. `docs/whitepapers/korechain-certification.md`
2. ISO 20022 — asset tokenisation messaging
3. Basel Committee on Banking Supervision — cryptoasset prudential treatment
4. NIST SP 800-107 — Recommendation for Applications Using Approved Hash Algorithms
5. RFC 6962 — Certificate Transparency
6. ISO/IEC 27037 — Guidelines for Identification, Collection, Acquisition and Preservation of Digital Evidence

## 10. Operational Scenarios Reference

The following scenarios are drawn from production corridor operations and sovereign Board proceedings. The Associate must be able to identify the correct response for each scenario. This section supplements Section 5 (Concept Dictionary) and Section 8 (Failure Mode Reference).

### 10.1 Scenario: Record with `anchor_pending=true` at 95 seconds

**Presented condition.** An operator queries `GET /v1/double-anchor-proofs/korechain/evidence/550e8400-e29b-41d4-a716-446655440099` 95 seconds after the write was acknowledged. The response shows `anchor_pending=true`.

**Correct identification.** SLO breach: 90-second write SLO exceeded by 5 seconds. The record is a sovereign evidence gap.

**Correct action sequence.**
1. Do not reference, forward, or use the record as evidence.
2. Open a Sentinel case immediately.
3. Query `GET /v1/anchor-compactor/last-run` to determine whether the compaction service is functioning.
4. Do not attempt a manual re-anchor without Sovereign Auditor authorisation.
5. Document the breach timestamp, breach duration, and record identifier.
6. Monitor for the automatic re-queue: if `anchor_pending=false` is confirmed within the re-queue window and the anchor SLO is recorded accurately, the breach is a historical disclosure matter but the record recovers.
7. If three re-queue attempts fail: the record enters `anchor_failed` state, `CASE_ELEVATED` is opened, and the Sovereign Auditor is notified.

**Regulatory consequence.** If the 95-second breach is not disclosed in the compliance register, it is a compliance omission. The compliance register entry must state: record UUID, write timestamp, anchor confirmation timestamp, breach duration, re-queue attempts, and final resolution.

### 10.2 Scenario: `MerkleRoot` received with `leaf_count=0`

**Presented condition.** Following an `AnchorCompactor` run, the `MerkleRoot` record returned shows `leaf_count=0`.

**Correct identification.** Empty batch — the compaction cycle fired but found no leaf records in the staging area for this window.

**Possible causes.**
1. No sovereign events were written in the prior 15-minute window (normal during off-peak periods).
2. The staging area was already fully cleared by the previous batch.
3. The staging area query condition has a bug and is not selecting records that should be staged.

**Correct action sequence.**
1. Verify cause by querying the `HashChainLedger` staging partition for the window: if no records exist, cause 1 or 2 is confirmed.
2. If records exist in the staging partition but were not collected, escalate to `CASE_ELEVATED` — the compaction service has a collection defect.
3. Log the empty batch in the operational register.
4. An empty batch does not constitute a sovereign evidence gap by itself — it is notable only if events were known to have occurred during the window.

### 10.3 Scenario: `ChainWitness` observer returns `WITNESS_REJECTED`

**Presented condition.** One of the five registered `ChainWitness` observers responds with `WITNESS_REJECTED` after a `MerkleRoot` broadcast. The other four respond with co-signatures.

**Correct identification.** Single observer disagreement; quorum of 3-of-5 is met with the four agreeing co-signatures. The root proceeds.

**Correct action sequence.**
1. The four co-signatures satisfy the 3-of-5 quorum threshold. The root is confirmed.
2. The single `WITNESS_REJECTED` response must be logged in the `WitnessLedger` with the observer's identity, the observer's claimed computed root hash, and the timestamp.
3. The discrepancy must be investigated: obtain the observer's replica of the `HashChainLedger` for the window and run `ForensicReplayKit` against both replicas to determine whether the observer's hash or the confirmed hash is correct.
4. If the confirmed hash (agreed by four observers) is `REPLAY_VERIFIED`, the rejecting observer's replica has a local integrity issue and must be re-synchronised.
5. If the confirmed hash is `REPLAY_FAILED`, the four confirming observers have a common error and the Sovereign Auditor must be notified immediately.
6. A pattern of single-observer rejections from the same observer is a monitoring concern; escalate after 3 incidents.

### 10.4 Scenario: `ProofRevocation` submitted without Sovereign Auditor countersignature

**Presented condition.** A `ProofRevocation` record is written to `PostgreSQL (Fabric.Data)` with `sa_countersignature=null`.

**Correct identification.** Invalid revocation submission. A `ProofRevocation` record lacking the Sovereign Auditor countersignature must not be anchored.

**Correct action sequence.**
1. The record must remain in `anchor_pending=false` (never submitted to the anchor queue) until the SA countersignature is obtained.
2. Contact the Sovereign Auditor, provide the revocation basis and the identifier of the proof being revoked.
3. Once the SA countersignature is obtained, update the record, write it, and submit to the anchor queue.
4. If the original proof has been used in an `AuditBundleEnvelope` or `DisputeResolutionPack`, those artefacts must be re-assessed with the revocation noted.
5. If the invalid `ProofRevocation` was already transmitted to an external party (which should not have occurred), escalate to `CASE_ELEVATED` immediately.

### 10.5 Scenario: `ForensicReplayKit` returns `REPLAY_FAILED: chain_integrity_broken`

**Presented condition.** An operator runs `ForensicReplayKit` for an `InclusionProof` and receives `REPLAY_FAILED: chain_integrity_broken`.

**Correct identification.** The `HashChainLedger` has a break at a position within the leaf set for this proof's root. The `prev_leaf_hash` of some leaf record does not match the stored hash of the preceding record.

**Correct action sequence.**
1. Do not use any proof referencing this root as evidence.
2. Open `CASE_ELEVATED` immediately.
3. Identify the break position by querying the `HashChainLedger` for the affected batch window and walking the chain: the first leaf where `prev_leaf_hash` does not match the hash of the preceding leaf is the break point.
4. All proofs constructed against this root, and against any root whose batch window overlaps the break point, must be considered potentially compromised.
5. The Sovereign Auditor must be notified before any further operations on the affected corridor.
6. Notify the regulator if any capital-affecting records or evidence submitted to external parties relied on a proof from this root.

### 10.6 Scenario: `ProofPortal` returns `state_code=1` with `anchor_tx_id=null`

**Presented condition.** A `ProofPortal` response for a requested `InclusionProof` returns `state_code=1` with `anchor_tx_id=null`.

**Correct identification.** Internal consistency defect. Under correct operation, `ProofPortal` must never emit a record with `state_code=1` and `anchor_tx_id=null` simultaneously — `state_code=1 (ACCEPTED)` can only be reached if `anchor_pending=false` and `anchor_tx_id` is populated.

**Correct action sequence.**
1. Do not use this proof as evidence.
2. Open `CASE_ELEVATED` immediately.
3. Escalate to the corridor engineer with the specific record UUID and response payload.
4. Notify the Sovereign Auditor.
5. Do not access any other proof records from this `ProofPortal` instance until the defect is investigated.
6. If this record was cited in a `DisputeResolutionPack` or regulatory filing, notify the Sovereign Auditor so the filing can be corrected.

### 10.7 Scenario: `RootCommitSchedule` shows two roots committed within 3 minutes of each other

**Presented condition.** The schedule history shows two root commits at 15:00:00 UTC and 15:02:47 UTC.

**Correct identification.** Out-of-schedule double-commit. The sovereign cadence is one root every 15 minutes. Two roots within 3 minutes indicates either a manual trigger or a compaction service misfiring.

**Correct action sequence.**
1. Query the `HashChainLedger` to confirm both roots have non-overlapping leaf sets (i.e., the second root did not re-include leaves already included in the first).
2. If leaf sets are non-overlapping: the double-commit is a schedule anomaly but not an evidence corruption. Disclose in the operational register as an out-of-schedule commit.
3. If leaf sets overlap (same leaves in both roots): an evidence contradiction exists and `CASE_ELEVATED` must be opened. No proof from either root should be used until the overlap is resolved.
4. Identify the trigger source for the second commit. If it was a manual trigger, establish whether it was authorised.

### 10.8 Scenario: Bond of Honour obligation following a compliance gap discovery

**Presented condition.** During a Board inspection, an operator discovers that three `DoubleAnchorReceipt` records from 18 months ago have `anchor_tx_id=null` (SLO breach never resolved).

**Correct identification.** Historical sovereign evidence gaps with unresolved anchor failures. The operator has a Bond of Honour disclosure obligation.

**Correct action sequence.**
1. The operator must immediately report the discovery to the Sovereign Auditor; the Bond of Honour requires immediate disclosure, not deferred disclosure.
2. The operator must not attempt retroactive patching, deletion, or concealment of the records.
3. The operator must compile a gap analysis: affected records, timelines, downstream operations that relied on these records.
4. The Sovereign Auditor determines whether `SovereignIntervention` is required (which would require Board ratification).
5. If the records affected regulatory filings: the regulator must be notified under the applicable disclosure framework.
6. The 7-year retention obligation means these records must still be retained, even in their defective state, with the gap analysis appended as an annotation.

### 10.9 Scenario: `DisputeResolutionPack` assembled but includes an excluded proof

**Presented condition.** A `DisputeResolutionPack` has been assembled for a Bond Court proceeding. On inspection, it contains a proof with `revoked_by` populated (the proof was revoked 6 months ago via `ProofRevocation`).

**Correct identification.** Invalid pack component. A proof with `revoked_by` populated is not valid evidence regardless of its `state_code`.

**Correct action sequence.**
1. Do not submit the pack to the Bond Court in its current form.
2. Remove the revoked proof from the pack.
3. Determine whether the revoked proof's position in the argument can be replaced by another valid proof, or whether the argument must be reassessed.
4. If the revoked proof was the only evidence for a specific claim, that claim must be marked as unproven in the pack.
5. Re-assemble the pack, re-apply the Sovereign Auditor countersignature, re-anchor the `AuditBundleEnvelope`, and only then submit.
6. Disclosing the corrected pack to the Bond Court with a notation of the amendment may be required under sovereign disclosure obligations.

### 10.10 Scenario: Corridor inspection finds NIST-deprecated hash in `HashChainLedger`

**Presented condition.** During a compliance audit, the `HashChainLedger` for a corridor from two years ago is found to contain entries where `sha256_hash` is actually an MD5 hash (32-character hexadecimal rather than 64-character).

**Correct identification.** NIST SP 800-107 compliance breach. MD5 is deprecated and must not appear in sovereign records.

**Correct action sequence.**
1. The entries with MD5 hashes cannot be re-hashed retrospectively without the original raw data; if the original raw data is retained, a SHA-256 hash must be computed and appended as a corrective annotation (not a modification of the existing entry).
2. If the original raw data is not retained: the entry is a non-upgradeable compliance gap. This must be disclosed to the regulator as an unresolvable gap.
3. Any `InclusionProof` or `ExclusionProof` constructed against a Merkle tree containing MD5-hashed leaves is not NIST-compliant and must be reviewed with the Sovereign Auditor.
4. The root hash of any tree containing MD5 leaves is itself potentially non-NIST-compliant if the MD5 hashes were used as input to the Merkle construction.
5. A remediation plan must be documented and implemented to prevent future MD5 entries.


## 11. Doctrinal Assertions — Associate Tier

The following assertions are the foundational sovereign propositions that every holder of `KN-A-DLT-DAP` must be able to recite, defend, and apply. An Associate who cannot immediately confirm each assertion is not yet ready for the credential.

1. The sovereign posture constant is: *Bond of Honour continuous/absolute.*
2. KoreChain anchors every 15 minutes on the `RootCommitSchedule` cadence.
3. The LICK-floor cryptographic requirement is HMAC-SHA256.
4. The LICK-ceiling cryptographic requirement is RSA-4096 backed by an HSM.
5. The evidence write SLO is 90 seconds; the batch compaction SLO is 300 seconds.
6. The sovereign retention floor is seven years.
7. The `ChainWitness` quorum threshold is 3-of-5.
8. `DoubleAnchorReceipt` is the atomic pair: DB write and chain anchor as one receipt.
9. `MerkleRoot` is the committed root over a block of sovereign events.
10. `InclusionProof` is the Merkle path proving membership of a leaf in a root.
11. `ExclusionProof` is the proof that a claimed leaf is not in a committed root.
12. An `InclusionProof` and an `ExclusionProof` must never both be accepted for the same entity against the same root.
13. `ProofRetentionPolicy` is the retention schedule for proof artefacts per asset class.
14. `ProofRevocation` is the documented revocation of a previously published proof.
15. `AnchorCompactor` is the periodic compaction service that assembles audit bundles.
16. `ChainWitness` is the independent observer co-signing external anchor confirmations.
17. `HashChainLedger` is the SHA-256 forward-chained audit log.
18. `RootCommitSchedule` is the cadence at which roots are committed and externally anchored.
19. `DisputeResolutionPack` is the evidence bundle for cryptographic dispute resolution.
20. `ProofPortal` is the public-facing API emitting proofs with rate-limit and entitlement.
21. `AuditBundleEnvelope` is the signed audit bundle with proof metadata and scope.
22. `ForensicReplayKit` is the tool reproducing a proof from raw ledger data.
23. `WitnessLedger` is the ledger of external anchor confirmations with independent signers.
24. `state_code=0` means REJECTED.
25. `state_code=1` means ACCEPTED.
26. `state_code=3` means CANCELLED.
27. `state_code=5` means STUCK.
28. A record with `anchor_tx_id=null` is a sovereign evidence gap if `anchor_pending=true` beyond the SLO.
29. `ForensicReplayKit` must return `REPLAY_VERIFIED` before a proof is fully attested.
30. `ProofRevocation` does not modify the original proof; it adds a new sovereign assertion.
31. An `AuditBundleEnvelope` must be anchored before transmission to any external party.
32. ISO 20022 governs the structure and completeness of corridor messaging records.
33. The Basel Committee framework governs capital-affecting records and their auditability.
34. NIST SP 800-107 prohibits MD5 and SHA-1 in sovereign hash operations.
35. RFC 6962 requires that Merkle roots are independently reproducible from retained leaf records.
36. ISO/IEC 27037 requires hash-before-transmission and scope confirmation for all evidence.
37. A `ChainWitness` quorum shortfall means the root cannot be used as independent evidence.
38. A `HashChainLedger` chain break invalidates all evidence appended after the break point.
39. All proof artefacts must be retained for a minimum of seven years under sovereign doctrine.
40. The operator's Bond of Honour obligation requires immediate disclosure of discovered compliance gaps, not deferred disclosure.


## 12. Examination and Assessment Preparation

### 12.1 Written examination (60% of module mark)

The written examination has four sections and is three hours in duration. The candidate is permitted the module syllabus but no other notes.

**Section A — Short answer (20 questions, 2 marks each, 40 marks).** Each question targets a single concept, SLO, state code, or regulatory anchor. The correct answer is one or two sentences citing the name, module location, doctrinal pillar, and if applicable the SLO value. No marks for correct identification without module location; no marks for correct module location without concept name.

**Section B — Applied scenarios (3 scenarios, 15 marks each, 45 marks).** Each scenario presents a described production situation. The candidate must identify the concept(s) involved, name the module, state the correct action, and cite the sovereign doctrine or regulatory anchor. Answers that describe the correct action but cite no doctrine receive half marks. Answers that cite doctrine but prescribe the wrong action receive no marks.

**Section C — Artefact inspection (3 artefacts, 15 marks each, 45 marks).** Each artefact is a JSON document representing a production record with at least one compliance defect. The candidate must identify every defect (partial marks for each identified defect), name the applicable regulatory anchor or sovereign doctrine violated by each defect, and state the corrective action for each defect.

**Section D — Essay (1 essay question, 20 marks, 20 minutes).** The essay requires the candidate to defend the sovereign doctrine of the Double Anchor & Proofs track in the context of a specific institutional or regulatory challenge. The essay is marked on: precision of doctrine (correct concept names, correct module assignments); regulatory anchoring (minimum three regulatory anchors cited verbatim); and sovereign posture (Bond of Honour obligation acknowledged where applicable).

### 12.2 Laboratory assessment (30% of module mark)

The laboratory assessment is four hours in a supervised sovereign corridor environment. The candidate performs five to eight exercises drawn from the lab runbook (`03-lab-runbook.md`) without prior knowledge of which exercises have been selected.

Each exercise is assessed against three criteria: **Execution** (commands executed correctly and in the correct sequence — 50% of exercise marks); **Verification** (the candidate verifies the outcome against the SLO or doctrinal standard — 30% of exercise marks); **Narration** (the candidate narrates what they are doing and why at each step, citing doctrine — 20% of exercise marks).

### 12.3 Viva voce examination (10% of module mark)

The viva is 20 minutes in duration with two panel members and an appointed marker. The panel may draw from any concept in the handbook, any section of the syllabus, and any scenario from the case scenarios file. The viva tests the candidate's ability to reason under challenge: the panel will present incorrect information or contradictory scenarios and observe whether the candidate accepts them without scrutiny (which is a failing response) or challenges them by reference to doctrine (which is the expected response).

Candidates who pass the written examination and laboratory assessment but fail the viva must sit the viva again within 60 days. The credential is not issued until all three components are passed.

### 12.4 Common examination errors

1. **Module misassignment.** Correctly naming a concept but assigning it to the wrong module results in zero marks for that concept question. Module assignment is not negotiable: `DoubleAnchorReceipt` is `KoreChain`; `MerkleRoot` is `KoreChain.Validators`; `InclusionProof` is `PostgreSQL (Fabric.Data)`.

2. **Describing aspirational rather than obligatory doctrine.** Writing that an anchor "should" complete in 90 seconds is incorrect. The correct phrasing is that the anchor "must" complete in 90 seconds and that breach triggers automatic Sentinel escalation.

3. **Citing the wrong regulatory anchor.** Citing ISO 20022 for a hash function question (correct anchor: NIST SP 800-107) receives no regulatory anchor marks. Each scenario has one or more specifically applicable anchors; general citations of "compliance standards" receive no marks.

4. **Omitting the Bond of Honour in disclosure scenarios.** Any scenario involving discovery of a compliance gap, false record, or unrevoked proof has a Bond of Honour component. Answers that describe the technical corrective action but omit the immediate disclosure obligation lose the marks allocated to the sovereign posture criterion.

5. **Conflating `ProofRevocation` with record deletion.** A `ProofRevocation` adds a record; it does not delete one. Describing the revocation workflow as involving deletion triggers an immediate deduction.

6. **Omitting `ForensicReplayKit` from proof-verification workflows.** Any answer to a proof-verification question that omits `ForensicReplayKit` is incomplete. The kit is not optional — it is the mandatory independent verification step before any proof is certified.

7. **Describing `AuditBundleEnvelope` as an export format.** An `AuditBundleEnvelope` is a sovereign record, not an export format. It has its own `korechain_id`, `state_code`, and `anchor_tx_id`. Describing it as a "zip file of exported records" is incorrect.

8. **Treating `ProofRetentionPolicy` as a database configuration value.** The 7-year retention floor is a sovereign obligation that survives system migrations. Describing it as a configuration value is incorrect.

### 12.5 High-distinction signals

The examiners recognise the following as signals of high-distinction performance:

1. Naming the correct regulatory anchor (by full name and reference, e.g. "RFC 6962 — Certificate Transparency") for any scenario without prompting.
2. Distinguishing between failure modes at the same conceptual level (e.g. distinguishing `anchor_pending` SLO breach from `anchor_failed` state).
3. Correctly applying the state code transitions (0 REJECTED → 1 ACCEPTED → 3 CANCELLED or 5 STUCK) in a scenario without referring to notes.
4. Proactively invoking `ForensicReplayKit` in a proof-verification scenario without being prompted.
5. Referencing the `ChainWitness` quorum (3-of-5) as a specific threshold rather than a general "independent verification" concept.
6. Identifying that `ProofRevocation` requires Sovereign Auditor countersignature without being asked.
7. Correctly distinguishing between `WitnessLedger` and `HashChainLedger` when asked a question about "the ledger" without further specification.
8. Citing the Bond of Honour obligation immediately in any disclosure scenario, before being prompted.


## 13. Glossary of Sovereign Terms

| Term | Meaning in this credential pack |
|---|---|
| Anchor | The KoreChain transaction reference (`anchor_tx_id`) confirming a record has been written to the sovereign chain |
| Anchor_pending | `true` while the anchor SLO is running; `false` once `anchor_tx_id` is populated |
| Batch window | The 15-minute window collected by `AnchorCompactor` for each `MerkleRoot` commit |
| Bond of Honour | The sovereign obligation to act with integrity, immediate disclosure, and doctrinal fidelity at all times |
| CASE_OPEN | A Sentinel alert at the first-breach level; escalatable |
| CASE_ELEVATED | A Sentinel alert at the sovereign-escalation level; requires Sovereign Auditor response |
| Chain break | A point in `HashChainLedger` where `prev_leaf_hash` does not match the stored hash of the preceding entry |
| Corridor | A named sovereign instrument (e.g. `corridor:production:double-anchor-proofs-a`) |
| Doctrinal pillar | One of the six numbered sovereign doctrine statements that govern all track operations |
| Evidence gap | A record that should have `anchor_tx_id` but does not, because the anchor SLO was not met |
| Leaf | One record in the `HashChainLedger` batch used as input to Merkle tree construction |
| LICK | Layered Identity and Cryptographic Key — the minimum signing scheme required on all sovereign operations |
| LICK-ceiling | RSA-4096 backed by an HSM — the maximum LICK tier |
| LICK-floor | HMAC-SHA256 — the minimum acceptable LICK tier |
| Merkle path | The ordered array of sibling hashes needed to recompute a root from a single leaf |
| Proof contradiction | The state where both an `InclusionProof` and an `ExclusionProof` exist for the same entity against the same root |
| Quorum | The minimum number of `ChainWitness` co-signatures required to confirm a root: 3-of-5 |
| Re-attestation | The 24-monthly renewal of a `ProofRetentionPolicy` record with a new SA countersignature |
| Root | A `MerkleRoot` record: the SHA-256 hash committing a batch of `HashChainLedger` leaves |
| SA | Sovereign Auditor — the officer authorised to waive, intervene, counter-sign, and escalate on sovereign doctrine matters |
| Schedule anomaly | A root commit outside the 15-minute `RootCommitSchedule` window |
| Sentinel | The automated monitoring and alerting layer that generates `CASE_OPEN` and `CASE_ELEVATED` events |
| SLO | Sovereign-level obligation — not a target or guideline, but an absolute obligation whose breach triggers automatic escalation |
| Sovereign evidence | An anchored, LICK-signed, SLO-compliant record that can be used in Board, regulatory, or Bond Court proceedings |
| SovereignIntervention | A Board-ratified action by the Sovereign Auditor to resolve a cross-module atomicity failure |
| Staging area | The `HashChainLedger` partition holding records with `anchor_pending=true` awaiting the next compaction cycle |
| Track | One of the five thematic credential tracks within the KoreChain-DLT programme |
| Waiver | A documented SA or Board authorisation permitting a deviation from a sovereign obligation for a specified scope and duration |
| Witness timeout | A `ChainWitness` observer that did not respond within the quorum SLO window; logged in `WitnessLedger` |

## 14. The Bond of Honour — Application in the Double Anchor & Proofs Track

### 14.1 Nature and source

The Bond of Honour is the sovereign behavioural and fiduciary covenant that binds every person who operates on, administers, designs, or inspects a Kore Nation corridor. It is not a contractual provision that can be waived by agreement between parties. It is a sovereign posture constant: continuous and absolute. No operational pressure, business objective, management instruction, or time constraint suspends the Bond of Honour.

In the Double Anchor & Proofs track, the Bond of Honour has specific operational manifestations that the Associate must recognise and act on.

### 14.2 Immediate disclosure

The Bond of Honour requires that any compliance gap, false record, chain break, proof contradiction, unrevoked false proof, or sovereignty infraction discovered by an operator is disclosed to the Sovereign Auditor immediately upon discovery — not when it becomes convenient, not after the next review cycle, and not after an informal investigation by the discovering operator.

An operator who discovers a 90-second SLO breach at 09:15 must notify the Sovereign Auditor at 09:15. An operator who discovers a `HashChainLedger` chain break while assembling a `DisputeResolutionPack` must halt the assembly and notify the Sovereign Auditor before proceeding. An operator who notices that a colleague's `DoubleAnchorReceipt` has `anchor_tx_id=null` at 180 seconds must escalate that record, not assume the colleague is aware.

Delayed disclosure that is discovered to be deliberate or motivated by operational convenience is among the most serious Bond of Honour infractions on the corridor. It transforms a technical failure (an honest gap) into a sovereign integrity breach (a concealment).

### 14.3 Non-modification of records

The Bond of Honour prohibits any modification, deletion, or retrospective alteration of records in `HashChainLedger`, `WitnessLedger`, `KoreChain`, `KoreChain.Validators`, or `PostgreSQL (Fabric.Data)`. The append-only model required by RFC 6962 is reinforced by the Bond of Honour as a sovereign principle.

An operator who discovers an incorrect record must not correct it by modification. The correct procedure is:
1. Append a resolution leaf to `HashChainLedger` under Sovereign Auditor supervision.
2. Write a `ProofRevocation` record for any proof that relied on the incorrect data.
3. Produce a corrective proof if the underlying data supports one.
4. Anchor all artefacts in sequence.
5. Notify the regulator if any external filing relied on the incorrect record.

An operator who deletes a record from `HashChainLedger`, modifies a `DoubleAnchorReceipt`, or overwrites an `AuditBundleEnvelope` without the explicit written authorisation of the Sovereign Auditor and a ratified Board waiver is in breach of the Bond of Honour and faces proceedings.

### 14.4 Acting on behalf of an absent colleague

If an operator becomes aware that a colleague's records have compliance defects while that colleague is absent, the Bond of Honour requires the present operator to escalate the defects through the Sentinel system — not to suppress them to protect the colleague, and not to attempt informal resolution that bypasses the record.

The Kore Nation doctrine holds: "The sovereign evidence trail belongs to no individual; it belongs to the Kore Nation and to the communities it serves. Every individual who handles that evidence carries a share of the obligation for its integrity."

### 14.5 Responding to pressure to suppress disclosure

An operator who is instructed by a manager, colleague, or third party to: (a) not escalate a discovered gap; (b) modify a record to hide a compliance issue; (c) delay disclosure until a regulatory filing or business transaction is concluded; or (d) characterise a known compliance gap as within-tolerance without SA sign-off — must refuse the instruction and escalate the instruction itself to the Sovereign Auditor.

The Bond of Honour protects the operator who escalates in good faith. The operator who complies with the instruction to suppress is personally liable under the Bond of Honour regardless of who issued the instruction.


## 15. Cross-Module Atomicity and the STUCK State

### 15.1 Definition

`state_code=5` (STUCK) is the canonical signal for a cross-module atomicity failure: a condition where a sovereign operation required a correlated write across two or more modules and one or more writes succeeded while one or more writes failed, leaving the record set in an inconsistent state.

### 15.2 When STUCK arises

STUCK arises in the Double Anchor & Proofs track when:

1. A `DoubleAnchorReceipt` write in `KoreChain` succeeded, but the corresponding staging record in `HashChainLedger` was not written.
2. A `MerkleRoot` was committed in `KoreChain.Validators`, but the corresponding `WitnessLedger` record was not written within the quorum SLO.
3. A `ProofRevocation` was written to `PostgreSQL (Fabric.Data)`, but the `revoked_by` field on the original proof was not updated (the two fields are supposed to be written in a single atomic operation).
4. An `AuditBundleEnvelope` was written in `KoreChain`, but the `HashChainLedger` leaf reference for the bundle was not appended.

### 15.3 Operating procedure when STUCK is detected

1. Detect: `state_code=5` appears on any record, or a query reveals a record with no corresponding downstream record expected by the data model.
2. Do not attempt resolution without the Sovereign Auditor. STUCK records involve at least two modules, and resolving them requires understanding the full atomicity failure across both.
3. Open `CASE_ELEVATED` immediately.
4. Quarantine: do not issue any proof against a root that has any STUCK leaf record in its batch. Do not transmit any `AuditBundleEnvelope` that references a STUCK record.
5. The Sovereign Auditor determines whether `SovereignIntervention` (Board-ratified) is required or whether the gap can be resolved under a documented waiver.

### 15.4 Resolving STUCK without sovereign intervention

If the Sovereign Auditor determines the gap can be resolved without Board ratification (possible only if no external evidence submission relied on the STUCK record):

1. The missing write is executed under SA supervision, with the SA signing a resolution attestation.
2. The STUCK record is transitioned to `state_code=1 (ACCEPTED)` by writing a resolution leaf in `HashChainLedger` and re-submitting to the anchor queue.
3. The resolution leaf and the anchor confirmation are both logged in the compliance register.

### 15.5 Distinguishing STUCK from SLO breach

`state_code=5 (STUCK)` is not the same as an SLO breach (`anchor_pending=true` beyond 90 seconds). An SLO breach is a single-module failure where the DB write succeeded and the anchor has not yet confirmed. STUCK is a multi-module atomicity failure where at least one write that should have been correlated with the first write did not occur. The resolution path is different: an SLO breach resolves via re-queue; a STUCK resolves only under Sovereign Auditor supervision with a ratified resolution approach.


## 16. Sovereign Evidence Package Requirements

### 16.1 What constitutes a valid sovereign evidence package

For an evidence set to be a valid sovereign evidence package — admissible before a Board, regulator, or Bond Court — the following criteria must be met:

| Criterion | Requirement |
|---|---|
| All records have `anchor_tx_id` populated | No `anchor_pending=true` in any record in the package |
| All records have `state_code=1 (ACCEPTED)` or `state_code=3 (CANCELLED)` with documented revocation | No `state_code=5 (STUCK)` or `state_code=0 (REJECTED)` |
| No proof has `revoked_by` populated unless the revocation is itself acknowledged in the package | Revocations are disclosed, not hidden |
| All roots used by proofs in the package have 3-of-5 `ChainWitness` co-signatures | `WitnessLedger` confirms `witness_count >= 3` |
| All proofs are `REPLAY_VERIFIED` by `ForensicReplayKit` | Kit output included in package |
| The package is wrapped in an `AuditBundleEnvelope` with `anchor_tx_id` populated | Envelope is itself a sovereign record |
| The `AuditBundleEnvelope` carries Sovereign Auditor countersignature | SA has reviewed and endorsed the scope |
| Hash-before-transmission step has been performed and the hash is retained | ISO/IEC 27037 chain-of-custody established |
| Scope is confirmed in writing before extraction | ISO/IEC 27037 scope confirmation on record |
| The `ProofRetentionPolicy` for the corridor is current | Re-attestation is within the 24-month window |

Any package that does not meet all ten criteria is not a valid sovereign evidence package. The presenting party must disclose which criteria are not met and why.

### 16.2 Format for a valid sovereign evidence package

A valid sovereign evidence package comprises:

1. A cover sheet identifying: the requesting party, the responding party (Kore Nation), the case or proceeding reference, the Sovereign Auditor's name and countersignature reference, and the `AuditBundleEnvelope` UUID.
2. The `AuditBundleEnvelope` record in JSON, exported via `ProofPortal`, with `anchor_tx_id` visible.
3. For each proof in the package: the proof record in JSON, the `ForensicReplayKit` output confirming `REPLAY_VERIFIED`, and the `MerkleRoot` record confirming `ChainWitness` quorum.
4. The `WitnessLedger` records for all roots referenced.
5. The `HashChainLedger` chain export for the batch windows covered, with chain integrity confirmed.
6. The `ProofRetentionPolicy` record confirming currency.
7. The hash-before-transmission attestation (SHA-256 of the bundle, timestamped, SA-signed).

### 16.3 What the Associate must know about evidence packages

The Associate must understand that evidence packages are not assembled ad hoc. They are prepared by following the structured procedure above, under Sovereign Auditor supervision, with every component anchored before transmission. An Associate who is asked to produce an evidence package must: (1) open a Sovereign Auditor engagement; (2) confirm scope in writing; (3) assemble components in the order above; (4) obtain the SA countersignature; (5) anchor the envelope; (6) perform hash-before-transmission; (7) deliver.

An Associate who delivers an evidence package without following this procedure is in breach of the Bond of Honour regardless of whether the package contents are accurate.

## 17. Practical Quick-Reference Checklists

### 17.1 Pre-operation checklist — before submitting any sovereign record

1. Confirm `ProofRetentionPolicy` for the corridor is current (`recorded_at` within 24 months of today).
2. Confirm `AnchorCompactor` last-run status is `COMPLETED`.
3. Confirm `RootCommitSchedule` last commit was within the 15-minute window.
4. Confirm personal LICK key is current and at or above HMAC-SHA256 floor.
5. Confirm `X-Kore-Corridor` header matches the whitelisted corridor identifier.
6. Confirm no `CASE_ELEVATED` events are open on the corridor that would preclude operations.

Failure to confirm any of the above before submitting is a Bond of Honour pre-operation check omission. If a pre-operation check is failed and the omission is discovered during a subsequent review, the submitting operator bears responsibility for the resulting evidence gap.

### 17.2 Post-write SLO monitoring checklist

1. Record the write acknowledgement timestamp (`recorded_at` on the new record).
2. Set a SLO watch: 90 seconds for single records; 300 seconds for batch compaction runs.
3. At SLO expiry: query `GET /v1/double-anchor-proofs/{module}/evidence/{id}` and confirm `anchor_pending=false`.
4. If `anchor_pending=true` at SLO expiry: open Sentinel case; do not use the record; do not manually re-anchor without SA authorisation.
5. If `anchor_pending=false` at SLO expiry: record the `anchor_tx_id`, the anchor confirmation timestamp, and the elapsed anchor time in the operational log.

### 17.3 Proof-production checklist

1. Confirm the target `MerkleRoot` record has `anchor_tx_id` populated and `ChainWitness` quorum confirmed (3-of-5 co-signatures in `WitnessLedger`).
2. Confirm the target entity is in the `HashChainLedger` for the batch window (for `InclusionProof`) or absent from it (for `ExclusionProof`).
3. Confirm no proof of the opposite type exists for this entity against this root — no `InclusionProof` if generating `ExclusionProof`, and vice versa.
4. Submit the proof request via `ProofPortal` with correct corridor and persona headers.
5. After the proof record is written, confirm `anchor_pending=false` and `anchor_tx_id` populated within the SLO.
6. Run `ForensicReplayKit` against the new proof and confirm `REPLAY_VERIFIED`.
7. Log the proof UUID, root UUID, `ForensicReplayKit` output, and anchor timestamp in the operational log.

### 17.4 Evidence transmission checklist

1. Confirm all records in the evidence set have `anchor_tx_id` populated and `anchor_pending=false`.
2. Confirm no records in the evidence set have `revoked_by` populated (check for `ProofRevocation` records referencing any proof in the set).
3. Confirm all proofs are `REPLAY_VERIFIED` (ForensicReplayKit output for each proof).
4. Confirm all roots in the evidence set have `ChainWitness` quorum (`witness_count >= 3` in `WitnessLedger`).
5. Confirm the `ProofRetentionPolicy` is current.
6. Obtain Sovereign Auditor scope confirmation in writing.
7. Assemble and anchor the `AuditBundleEnvelope`.
8. Obtain Sovereign Auditor countersignature on the bundle.
9. Compute SHA-256 hash of the bundle and timestamp it. Retain both.
10. Transmit. Record the recipient, transmission timestamp, and the bundle SHA-256 in the operational log.

### 17.5 Compliance gap response checklist

1. Document the gap: type, affected record UUID(s), discovery timestamp, discovering operator.
2. Notify the Sovereign Auditor immediately (Bond of Honour: immediate disclosure).
3. Quarantine all affected records and all downstream operations relying on them.
4. Do not attempt self-resolution; await SA instructions.
5. Compile gap analysis: what relied on the affected records; which regulatory filings, if any, cited them; what has been quarantined.
6. Execute SA-authorised resolution steps; append resolution leaf to `HashChainLedger` as directed.
7. Write `ProofRevocation` records for any proofs affected, under SA countersignature.
8. Re-anchor all corrective artefacts.
9. Notify the regulator if any external filing was affected (under the applicable regulatory disclosure framework).
10. Log the entire incident in the compliance register: gap discovered, disclosed, analysed, resolved, regulator notified.


## 18. Concept Mapping — Concept to Module to Pillar

The following table provides a complete mapping from every named concept in the credential pack to its module location and the doctrinal pillar it satisfies. This table is the authoritative reference for examination marking.

| Concept | Module | Doctrinal pillar |
|---|---|---|
| `DoubleAnchorReceipt` | `KoreChain` | Atomic double-anchor — DB write and chain anchor as one receipt |
| `MerkleRoot` | `KoreChain.Validators` | Merkle root construction and witness retention |
| `InclusionProof` | `PostgreSQL (Fabric.Data)` | Inclusion/exclusion proof production and verification |
| `ExclusionProof` | `KoreChain` | Proof retention, rotation, and revocation |
| `ProofRetentionPolicy` | `KoreChain.Validators` | Proof retention, rotation, and revocation |
| `ProofRevocation` | `PostgreSQL (Fabric.Data)` | Audit-chain integrity under institutional review |
| `AnchorCompactor` | `KoreChain` | Evidence must survive Board, regulator, and sovereign-auditor scrutiny |
| `ChainWitness` | `KoreChain.Validators` | Atomic double-anchor — DB write and chain anchor as one receipt |
| `HashChainLedger` | `PostgreSQL (Fabric.Data)` | Merkle root construction and witness retention |
| `RootCommitSchedule` | `KoreChain` | Proof retention, rotation, and revocation |
| `DisputeResolutionPack` | `KoreChain.Validators` | Proof retention, rotation, and revocation |
| `ProofPortal` | `PostgreSQL (Fabric.Data)` | Audit-chain integrity under institutional review |
| `AuditBundleEnvelope` | `KoreChain` | Atomic double-anchor — DB write and chain anchor as one receipt |
| `ForensicReplayKit` | `KoreChain.Validators` | Evidence must survive Board, regulator, and sovereign-auditor scrutiny |
| `WitnessLedger` | `PostgreSQL (Fabric.Data)` | Inclusion/exclusion proof production and verification |

Note: `InclusionProof` appears as a service surface in multiple modules; the authoritative module assignment for examination purposes is `PostgreSQL (Fabric.Data)` (the persistent data layer where `InclusionProof` records are stored and emitted). Similarly `ExclusionProof` is stored in `PostgreSQL (Fabric.Data)` but its doctrinal home in the pillar hierarchy is `KoreChain` where its atomic anchor pairing is enforced.

This mapping is marked absolutely. An answer that names the correct concept with the wrong module receives no credit for the module-assignment element of that question.


## 19. Regulatory Quick-Reference

| Regulatory anchor | Standard name | Domain governed | Key Associate-tier obligation |
|---|---|---|---|
| ISO 20022 | Asset Tokenisation Messaging | Structure and completeness of corridor messaging records | Confirm all mandatory fields present on every `DoubleAnchorReceipt` |
| Basel Committee | Cryptoasset Prudential Treatment | Capital-affecting records and auditability | Confirm `anchor_tx_id` populated on all capital-affecting records |
| NIST SP 800-107 | Hash Function Security Recommendations | Hash algorithms in Merkle trees and `HashChainLedger` | Confirm SHA-256 used; detect and escalate MD5/SHA-1 |
| RFC 6962 | Certificate Transparency | Append-only audit log; reproducibility of Merkle roots | Confirm `HashChainLedger` is append-only; verify roots via `ForensicReplayKit` |
| ISO/IEC 27037 | Digital Evidence Handling | Chain of custody for all corridor evidence | Scope confirmation in writing; hash-before-transmission; retain hash |

The Associate must be able to cite each row above verbatim in a 30-second oral response. No partial credit for regulatory citations that omit the reference number (e.g. "an ISO standard about hashing" rather than "NIST SP 800-107").

## 20. Consolidated SLO and Threshold Reference

The following table consolidates every sovereign SLO and threshold referenced in this handbook into a single quick-reference. Candidates are required to know these values without notes.

| Parameter | Value | First breach consequence | Third-failure consequence |
|---|---|---|---|
| Single-record write anchor SLO | 90 seconds | Sentinel `CASE_OPEN`; operator must not use record | `CASE_ELEVATED`; Sovereign Auditor intervention; record enters `anchor_failed` |
| Batch compaction anchor SLO | 300 seconds | Sentinel `CASE_OPEN` on corridor coordinator | `CASE_ELEVATED`; Sovereign Auditor intervention |
| `ChainWitness` quorum (3-of-5) response window | 60 minutes | Sovereign Auditor notification | Corridor suspension protocol |
| `ProofRetentionPolicy` re-attestation period | 24 months | Registrar written warning | Delivery halt until renewed |
| KoreChain external anchor cadence | 15 minutes | Sentinel dashboard alert | `CASE_OPEN` on compaction coordinator |
| LICK-floor | HMAC-SHA256 | HTTP 401; `CASE_OPEN` on requesting persona | N/A — all requests refused below floor |
| LICK-ceiling | RSA-4096 + HSM | N/A — ceiling represents maximum, not trigger | N/A |
| Minimum retention floor | 7 years | Sovereign evidence gap for any deletion below floor | Bond of Honour proceedings |
| `ChainWitness` minimum quorum | 3-of-5 | Root cannot be used as independent evidence | Corridor suspension |
| `ForensicReplayKit` required result for certified proof | `REPLAY_VERIFIED` | Proof is not certified; use suspended | Sovereign Auditor investigation required |
| Maximum hash deprecation tolerance | SHA-256 minimum | NIST SP 800-107 breach; escalate | Non-upgradeable compliance gap |

## 21. Final Sovereign Admonition

The KoreChain-DLT Double Anchor & Proofs Associate credential is not a licence to act independently. It is the foundation for supervised sovereign operational work. The holder of `KN-A-DLT-DAP` operates under the oversight of at least one practitioner or engineer, acts under the Bond of Honour at all times, and escalates promptly when any deviation from doctrine is encountered.

The purpose of the double anchor is to make evidence unimpeachable. The evidence that every operator in the Kore Nation produces every day is evidence that may one day determine whether a counterparty was paid, whether a capital position was correctly stated, whether a settlement was honoured. The obligation is not technical. It is sovereign. Every completed anchor receipt is a small act of institutional fidelity; every SLO breach left unreported is a small act of institutional failure.

The Board of Examiners will mark against this handbook precisely because the Board measures the candidate not only for what they know but for the manner of a sovereign operator: precise, disciplined, disclosure-prompt, and doctrinally anchored. The candidate who holds the credential holds it as a trust on behalf of the communities that the Kore Nation serves.

## Appendix A. Worked Numerical Examples

### A.1 Computing a 4-leaf SHA-256 Merkle tree by hand

This appendix walks the candidate through a small worked example to reinforce the abstract description of Merkle tree construction in the module deep-dives.

**Given.** Four leaf records, each identified by their SHA-256 payload hash:

| Leaf index | Payload hash (abbreviated) |
|---|---|
| 0 | sha256:AA11... |
| 1 | sha256:BB22... |
| 2 | sha256:CC33... |
| 3 | sha256:DD44... |

**Step 1 — Pair and hash at depth 1.**

```
parent_01 = SHA256(sha256:AA11... || sha256:BB22...) = sha256:EE55...
parent_23 = SHA256(sha256:CC33... || sha256:DD44...) = sha256:FF66...
```

**Step 2 — Hash at depth 0 (root).**

```
root = SHA256(sha256:EE55... || sha256:FF66...) = sha256:GG77...
```

**Inclusion proof for leaf 2.** The Merkle path is: `[sha256:DD44..., sha256:EE55...]`. To verify:

```
step_1 = SHA256(sha256:CC33... || sha256:DD44...) → must equal sha256:FF66...
step_2 = SHA256(sha256:EE55... || sha256:FF66...) → must equal sha256:GG77...
```

If both steps produce the expected values, leaf 2 is included in root `sha256:GG77...`.

**Exclusion proof for a leaf with hash sha256:ZZ99...** The sorted order is: AA11, BB22, CC33, DD44. Hash `sha256:ZZ99...` sorts after DD44. The exclusion boundary is (DD44, end-of-set). The exclusion path confirms that no leaf between DD44 and the end of the batch set exists that matches `sha256:ZZ99...`.

### A.2 State transition walkthrough

**Scenario.** An operator writes a `DoubleAnchorReceipt` at 14:00:00 UTC. Trace the full state transition to `state_code=1` with `anchor_tx_id` confirmed.

| Timestamp | Event | `state_code` | `anchor_pending` | `anchor_tx_id` |
|---|---|---|---|---|
| 14:00:00.000 UTC | Write request received | — | — | — |
| 14:00:00.032 UTC | DB write confirms | 1 (ACCEPTED) | true | null |
| 14:00:00.033 UTC | Anchor payload submitted to queue | 1 (ACCEPTED) | true | null |
| 14:00:42.110 UTC | Anchor confirmation received | 1 (ACCEPTED) | false | ktx:0x8F33A1... |

Elapsed anchor time: 42.077 seconds (within the 90-second SLO). Record is complete sovereign evidence at 14:00:42.110 UTC.

### A.3 SLO breach walkthrough

**Scenario.** The same record as A.2, but the anchor confirmation does not arrive at 42 seconds. Continue the trace.

| Timestamp | Event | `state_code` | `anchor_pending` | Action required |
|---|---|---|---|---|
| 14:01:30.032 UTC | SLO clock reaches 90 seconds | 1 (ACCEPTED) | true | Open Sentinel CASE_OPEN; do not use record |
| 14:01:45.000 UTC | Auto-requeue attempt 1 | 1 (ACCEPTED) | true | Monitor |
| 14:02:30.000 UTC | Auto-requeue attempt 2 | 1 (ACCEPTED) | true | Monitor |
| 14:03:15.000 UTC | Auto-requeue attempt 3 | anchor_failed | — | CASE_ELEVATED; Sovereign Auditor notified |

At the third failed re-queue, `state_code` transitions to `anchor_failed`. No downstream operation may reference this record until the Sovereign Auditor resolves or cancels under a documented waiver.

## Appendix B. Abbreviations and Initialisms

| Abbreviation | Full form |
|---|---|
| DAP | Double Anchor & Proofs |
| DLT | Distributed Ledger Technology |
| HSM | Hardware Security Module |
| HMAC | Hash-based Message Authentication Code |
| KN | Kore Nation |
| LICK | Layered Identity and Cryptographic Key |
| LO | Learning Outcome |
| NTP | Network Time Protocol |
| SA | Sovereign Auditor |
| SLO | Sovereign-Level Obligation |
| UUID | Universally Unique Identifier (v4 throughout this track) |

## Appendix C. Sovereign Posture Constants Summary

The following constants are fixed by sovereign doctrine and may not be changed by configuration, management instruction, or commercial agreement. They are assessed as knowledge-without-notes items at the Associate tier.

| Constant | Value | Authority |
|---|---|---|
| Bond of Honour posture | Continuous / absolute | Kore Nation sovereign doctrine |
| KoreChain anchoring cadence | 15 minutes | Sovereign doctrine: KoreChain-DLT track |
| LICK-floor | HMAC-SHA256 | Sovereign doctrine: LICK framework |
| LICK-ceiling | RSA-4096 + HSM | Sovereign doctrine: LICK framework |
| Write SLO | 90 seconds | Sovereign evidence SLO |
| Batch compaction SLO | 300 seconds | Sovereign evidence SLO |
| ChainWitness quorum | 3-of-5 | Sovereign doctrine: KoreChain.Validators |
| Retention floor | 7 years | Sovereign doctrine: ProofRetentionPolicy |
| ProofRetentionPolicy re-attestation | 24 months | Sovereign doctrine: KoreChain.Validators |
| Approved hash minimum | SHA-256 | NIST SP 800-107 / sovereign doctrine |
| Deprecated hashes | MD5, SHA-1 | NIST SP 800-107 |

_End of KoreChain-DLT — Double Anchor & Proofs — Associate Student Handbook_

---

*This handbook is issued under the authority of the Kore Nation Board of Examiners. It constitutes the authoritative marking reference for all assessment activities within the `KN-A-DLT-DAP` credential. Faculty may not deviate from its doctrinal assertions without written authorisation from the Board. Candidates who encounter doctrinal discrepancies between this handbook and verbal instruction from faculty must report the discrepancy to the Sovereign Auditor and must not resolve it by accepting the verbal instruction as overriding.*

*Credential reference: KN-CM-DLT-DAP-A-001. Track: KoreChain-DLT Double Anchor & Proofs. Tier: Associate. Revision: current.*

*The credential pack for `KN-A-DLT-DAP` comprises six artefacts: `01-syllabus.md`, `02-handbook.md`, `03-lab-runbook.md`, `04-mock-exam.md`, `05-case-scenarios.md`, `06-instructor-guide.md`. This handbook is artefact 02 of 06. All six artefacts are part of the examined syllabus. Candidates are advised to read all six artefacts and to use the case scenarios and mock exam for self-assessment before the written examination and laboratory assessment.*

---

## Appendix D. Examination Day Reference Card

The following reference card summarises the key numbers and concepts that candidates are expected to hold in memory on examination day. No notes are permitted during the written examination or the viva.

| Item | Value |
|---|---|
| Write SLO | 90 seconds |
| Batch compaction SLO | 300 seconds |
| KoreChain cadence | 15 minutes |
| ChainWitness quorum | 3-of-5 |
| Retention floor | 7 years |
| Re-attestation period | 24 months |
| LICK-floor | HMAC-SHA256 |
| LICK-ceiling | RSA-4096 + HSM |
| REJECTED state code | 0 |
| ACCEPTED state code | 1 |
| CANCELLED state code | 3 |
| STUCK state code | 5 |
| Hash minimum (sovereign) | SHA-256 |
| Deprecated hashes | MD5, SHA-1 |
