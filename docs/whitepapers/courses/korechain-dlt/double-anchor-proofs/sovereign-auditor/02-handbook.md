# KoreChain-DLT — Double Anchor & Proofs — Sovereign Auditor (KN-SA-DLT-DAP) — Student Handbook

## 1. Abstract

This student handbook is the sovereign institutional textbook for the KoreChain-DLT Double Anchor & Proofs Sovereign Auditor credential (`KN-SA-DLT-DAP`). It is authored from the production codebase and sovereign operating doctrine of the Kore Nation. The handbook carries candidates from prerequisite literacy to doctrinal and practical competence at the Sovereign Auditor tier.

The Sovereign Auditor engages this track not as an operator or engineer but as an independent reviewer of the proof infrastructure itself. The auditor's mandate is to determine whether the Double Anchor & Proofs corridor produces evidence that is complete, attributable, temporally bounded, and regulatorily anchored. The auditor issues formal opinions, triggers SovereignIntervention where warranted, and stands accountable to the Board of Examiners and to the Bond of Honour for the accuracy of every finding.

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

The Sovereign Auditor tier imposes obligations beyond the operator. The holder of this credential is expected to identify deficiencies without being prompted, to articulate their regulatory basis, and to escalate independently if the evidence envelope is incomplete. The Bond of Honour is not an administrative formality at this level; it is the constitutional instrument under which every audit opinion is issued.

### 3.2 The Double Anchor & Proofs track

The Double Anchor & Proofs track: *Anchor sovereign state to two independent ledgers and prove inclusion.*

Its anchor modules are KoreChain, KoreChain.Validators, PostgreSQL (Fabric.Data). Its governing concepts include `DoubleAnchorReceipt`, `MerkleRoot`, `InclusionProof`, `ExclusionProof`, `ProofRetentionPolicy`, `ProofRevocation`, `AnchorCompactor`, `ChainWitness`, `HashChainLedger`, `RootCommitSchedule`, and `ForensicReplayKit`. Its regulatory anchors are: ISO 20022 — asset tokenisation messaging; Basel Committee — cryptoasset prudential treatment; NIST SP 800-107 (hash function security recommendations); RFC 6962 (Certificate Transparency, Merkle tree patterns); ISO/IEC 27037 (digital evidence handling).

The track is one of the five KoreChain-DLT tracks in the KoreChain-DLT programme. Each track has its own credential ladder (`associate`, `practitioner`, `engineer`, `architect`, `sovereign-auditor`); the Sovereign Auditor tier is one step in that ladder. The Sovereign Auditor exercises the supreme audit function within the track, reviewing the work of all lower tiers and issuing binding opinions.

### 3.3 The audit mandate in the Double Anchor & Proofs track

The Sovereign Auditor's mandate within Double Anchor & Proofs is specifically defined. The auditor does not operate the proof subsystems; the auditor reviews their outputs for completeness, correctness, and regulatory compliance. The audit mandate encompasses five domains:

1. **Evidence envelope completeness.** Every `DoubleAnchorReceipt`, `MerkleRoot`, `InclusionProof`, `ExclusionProof`, and `ProofRevocation` record must form a complete evidence envelope — that is, all required fields must be populated, all required LICK signatures must be present, and all anchor transaction identifiers must be resolved within the sovereign SLO.

2. **Merkle-proof verification.** The auditor independently verifies the mathematical correctness of Merkle proofs by recomputing paths from raw leaf hashes. The `ForensicReplayKit` is the canonical tool for this verification. The auditor does not rely on operator assertions as a substitute for mathematical verification.

3. **Chain-of-custody integrity.** Every artefact in the proof chain must carry a demonstrable chain of custody from production event to audit bundle. Gaps in custody — missing LICK signatures, absent anchor references, unexplained state transitions — are recorded as findings and escalated according to the deficiency matrix in §9.

4. **ProofRevocation review.** Every ProofRevocation record must be reviewed for legitimacy. The auditor confirms that the revocation was authorised by the appropriate sovereign persona, that the reason code is documented, and that downstream relying parties have been notified within the SLO.

5. **ProofRetentionPolicy compliance.** The auditor verifies that retention schedules are implemented and enforced. All proof artefacts must be retained for a minimum of seven years under sovereign doctrine; any artefact approaching or past its retention boundary without a renewal decision is recorded as a finding.

### 3.4 Failure modes guarded against

The handbook is structured in part defensively — organised around the failure modes the Kore Nation guards against in this track:

- **DoubleAnchorReceipt mishandling.** Pair (DB write, chain anchor) emitted atomically. Incorrect handling produces evidence gaps that survive as Board findings. The auditor confirms that no receipt exists without both a database write confirmation and a chain anchor transaction identifier.
- **MerkleRoot mishandling.** Committed root over a block of sovereign events. Incorrect handling produces evidence gaps that survive as Board findings. The auditor verifies that every block has a committed root and that the root is anchored on-chain within the 15-minute RootCommitSchedule cadence.
- **InclusionProof mishandling.** Merkle path proving membership of a leaf in a root. Incorrect handling produces evidence gaps that survive as Board findings. The auditor independently traverses at least three inclusion proof paths per audit cycle using the ForensicReplayKit.
- **ExclusionProof mishandling.** Proof that a claimed leaf is not in a committed root. Incorrect handling produces evidence gaps that survive as Board findings. The auditor verifies that exclusion proofs are issued only against committed roots and that the proof metadata is complete.
- **ProofRetentionPolicy mishandling.** Retention schedule for proof artefacts per asset class. Incorrect handling produces evidence gaps that survive as Board findings. The auditor reviews retention schedules against the seven-year sovereign minimum and the asset-class-specific requirements.
- **ProofRevocation mishandling.** Documented revocation of a previously published proof. Incorrect handling produces evidence gaps that survive as Board findings. The auditor reviews every revocation for legitimacy, authorisation, and downstream notification.

### 3.5 Regulatory posture

The track is anchored to the following sovereign standards:

1. ISO 20022 — asset tokenisation messaging: governs the data format and semantic content of anchor receipts and proof records.
2. Basel Committee — cryptoasset prudential treatment: governs the capital treatment implications of proof failures and retention gaps.
3. NIST SP 800-107 (hash function security recommendations): governs the hash algorithms used in Merkle tree construction and LICK HMAC-SHA256 signatures.
4. RFC 6962 (Certificate Transparency, Merkle tree patterns): provides the normative specification for Merkle tree structure against which the auditor verifies proof correctness.
5. ISO/IEC 27037 (digital evidence handling): governs the chain-of-custody requirements for all proof artefacts from production event through audit bundle submission.

The Sovereign Auditor tier requires mastery of all five anchors. The auditor must be able to cite the specific provision of each standard that applies to a given deficiency finding and to explain why deviation from that provision constitutes a sovereign finding rather than an operational note.

### 3.6 LICK and cryptographic posture

All proof operations in this track are protected by LICK (Layered Institutional Cryptographic Keychain). LICK HMAC-SHA256 is the minimum signing standard for all proof records; RSA-4096 is required for AuditBundle signatures and for any proof artefact submitted to the Board of Examiners. The Sovereign Auditor verifies LICK signatures on every sampled record during audit inspection. A proof record without a valid LICK signature is treated as unauthenticated and cannot satisfy the evidence envelope requirement.

The `RootCommitSchedule` mandates that roots are committed and externally anchored every 15 minutes. Any gap exceeding 15 minutes in the anchor timestamp sequence is a sovereign finding of category Medium or above, depending on the duration and the asset class affected.

## 4. Module Deep-Dives — Auditor Perspective

### 4.1 KoreChain

#### 4.1.1 Purpose and charter

`KoreChain` is the sovereign control surface within the Double Anchor & Proofs track responsible for the atomic emission of the pair (DB write, chain anchor) as a single receipt. Its charter is to make `DoubleAnchorReceipt` and related corridor evidence attributable, reviewable, and governable.

Every production action on `KoreChain` is LICK-signed, timestamped, and anchored within the sovereign evidence SLO (90 seconds for write operations; 300 seconds for batch compactions). No operation completes without an anchor reference except under a documented sovereign compaction-lag waiver.

#### 4.1.2 What the auditor reviews in KoreChain

The Sovereign Auditor examines KoreChain for the following:

1. **DoubleAnchorReceipt completeness.** Every receipt must have both `anchor_tx_id` populated and the database write confirmation timestamp. Receipts with `anchor_pending = true` beyond the 90-second SLO are immediate findings.
2. **ExclusionProof output quality.** Exclusion proofs must reference a committed `MerkleRoot`; proofs referencing null or pending roots are invalid.
3. **AnchorCompactor execution cadence.** The compactor must run and produce an AuditBundle at the configured schedule. Gaps in the bundle sequence are findings.
4. **RootCommitSchedule adherence.** The timestamp sequence of committed roots must show no gap exceeding 15 minutes. Any gap is recorded in the deficiency log.
5. **ForensicReplayKit availability.** The kit must be able to reproduce any proof from raw ledger data within the audit session. Inability to replay is a Critical finding.

#### 4.1.3 Completeness criteria for DoubleAnchorReceipt

A `DoubleAnchorReceipt` record is considered complete when all of the following criteria are satisfied:

| Field | Completeness requirement |
|---|---|
| `korechain_id` | UUIDv4, non-null |
| `corridor_ref` | Non-null, matches registered corridor |
| `persona_ref` | Non-null, LICK-signed persona |
| `state_code` | 1 (ACCEPTED) or documented exception |
| `evidence_ref` | Non-null, signed artefact pointer |
| `anchor_tx_id` | Non-null, resolved on-chain |
| `anchor_pending` | False (or waiver in place) |
| `recorded_at` | Within 90 seconds of DB write |

Any field failing its completeness requirement constitutes a gap in the evidence envelope and is recorded as a finding of at minimum Medium severity.

#### 4.1.4 Red flags in KoreChain

The following patterns indicate deficiencies requiring auditor escalation:

- Receipts with `anchor_pending = true` aged over 90 seconds without a waiver.
- Batch compactions not completed within 300 seconds without a documented lag waiver.
- `RootCommitSchedule` gaps exceeding 15 minutes.
- AuditBundle sequence numbers that are non-consecutive.
- LICK signatures on receipts that fail verification against the known key family.
- `ForensicReplayKit` replay failures on sampled proof paths.
- ExclusionProof records referencing uncommitted or null roots.

#### 4.1.5 Audit procedures for KoreChain

The following procedures constitute the KoreChain audit sub-programme:

```bash
# Retrieve all DoubleAnchorReceipt records with anchor_pending = true beyond SLO
korecli double-anchor-proofs audit \
  --module korechain \
  --concept doubleanchorreceipt \
  --filter "anchor_pending=true AND age_seconds > 90" \
  --out ./audit/korechain-pending-receipts.json

# Verify RootCommitSchedule cadence gaps
korecli double-anchor-proofs audit \
  --module korechain \
  --concept rootcommitschedule \
  --filter "gap_minutes > 15" \
  --out ./audit/korechain-rootcommit-gaps.json

# Run ForensicReplayKit on sampled inclusion paths
korecli double-anchor-proofs replay \
  --kit forensicreplaykit \
  --sample-size 10 \
  --corridor $AUDIT_CORRIDOR \
  --out ./audit/korechain-replay-results.json

# Produce AuditBundle completeness report
korecli double-anchor-proofs audit \
  --module korechain \
  --concept anchorcompactor \
  --bundle-gap-check true \
  --out ./audit/korechain-bundle-completeness.json
```

#### 4.1.6 Canonical data model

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

#### 4.1.7 Sovereign API surfaces

```
GET  /v1/double-anchor-proofs/korechain/status
GET  /v1/double-anchor-proofs/korechain/evidence/{id}
POST /v1/double-anchor-proofs/korechain/review
POST /v1/double-anchor-proofs/korechain/attest
POST /v1/double-anchor-proofs/korechain/anchor
```

All endpoints require a valid LICK-signed `Authorization` header and an `X-Kore-Corridor` header matching the caller's entitlement scope. Requests lacking either header are refused with HTTP 401 and a Sentinel `CASE_OPEN`.

### 4.2 KoreChain.Validators

#### 4.2.1 Purpose and charter

`KoreChain.Validators` is the sovereign control surface responsible for constructing and committing the `MerkleRoot` over blocks of sovereign events, retaining `ChainWitness` co-signatures, and enforcing `ProofRetentionPolicy` schedules.

Every production action on `KoreChain.Validators` is LICK-signed, timestamped, and anchored on KoreChain within the sovereign evidence SLO. No operation completes without an anchor reference except under a documented sovereign compaction-lag waiver.

#### 4.2.2 What the auditor reviews in KoreChain.Validators

1. **MerkleRoot completeness.** Every block must have a committed root. Blocks with null or pending roots are immediate findings.
2. **MerkleRoot un-anchored detection.** The auditor queries for `MerkleRoot` records where `anchor_tx_id IS NULL`. Each such record is a finding; records older than 15 minutes without an anchor are escalated.
3. **ChainWitness co-signatures.** Every externally anchored confirmation must carry at least one `ChainWitness` co-signature. Confirmations lacking a witness are invalid.
4. **ProofRetentionPolicy enforcement.** The auditor verifies that retention schedules are active for all asset classes currently trading on the corridor. Asset classes without a policy are a Critical finding.
5. **WitnessLedger continuity.** The WitnessLedger must show a continuous sequence. Gaps in the witness ledger sequence are findings.
6. **DisputeResolutionPack readiness.** The auditor verifies that dispute resolution packs are producible within the sovereign SLO.

#### 4.2.3 MerkleRoot un-anchored detection procedure

The following command identifies all un-anchored MerkleRoot records:

```bash
korecli double-anchor-proofs audit \
  --module korechain_validators \
  --concept merkleroot \
  --filter "anchor_tx_id IS NULL" \
  --corridor $AUDIT_CORRIDOR \
  --out ./audit/validators-unanchored-roots.json
```

The output lists all records with their block sequence number, creation timestamp, and age in seconds. Records aged over 900 seconds (15 minutes) are classified as High deficiencies; records aged over 3600 seconds (1 hour) are Critical.

#### 4.2.4 Completeness criteria for MerkleRoot

| Field | Completeness requirement |
|---|---|
| `korechain_vali_id` | UUIDv4, non-null |
| `corridor_ref` | Non-null, matches registered corridor |
| `persona_ref` | Non-null, LICK-signed persona |
| `state_code` | 1 (ACCEPTED) |
| `evidence_ref` | Non-null, signed artefact pointer |
| `anchor_tx_id` | Non-null, resolved on-chain |
| `anchor_pending` | False |
| `recorded_at` | Within 15 minutes of block closure |
| `chain_witness_ref` | Non-null for external anchor confirmations |

#### 4.2.5 InclusionProof and ExclusionProof verification from Validators

The auditor verifies inclusion and exclusion proofs by recomputing the Merkle path from the committed root stored in `KoreChain.Validators`. The verification procedure is:

```bash
# Verify a single inclusion proof path
korecli double-anchor-proofs verify \
  --type inclusion \
  --leaf-hash $LEAF_HASH \
  --root $COMMITTED_ROOT \
  --path-file ./evidence/inclusion-path.json \
  --out ./audit/inclusion-verify-result.json

# Verify a single exclusion proof
korecli double-anchor-proofs verify \
  --type exclusion \
  --leaf-hash $LEAF_HASH \
  --root $COMMITTED_ROOT \
  --boundary-file ./evidence/exclusion-boundary.json \
  --out ./audit/exclusion-verify-result.json
```

A successful verification writes `verified: true` and the recomputed root hash to the output file. The auditor archives both the input evidence file and the output verification result in the AuditBundle.

#### 4.2.6 Red flags in KoreChain.Validators

- `MerkleRoot` records with `anchor_tx_id IS NULL` aged over 15 minutes.
- Block sequence numbers that are non-consecutive, indicating missing blocks.
- `ChainWitness` co-signatures that fail LICK verification.
- `ProofRetentionPolicy` records absent for any asset class on the corridor.
- `WitnessLedger` gaps where entries are missing for a time window.
- `DisputeResolutionPack` that cannot be produced within the 300-second SLO.

#### 4.2.7 Canonical data model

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

### 4.3 PostgreSQL (Fabric.Data)

#### 4.3.1 Purpose and charter

`PostgreSQL (Fabric.Data)` is the sovereign persistence layer for the Double Anchor & Proofs track. It stores `InclusionProof` Merkle paths, `ExclusionProof` boundary proofs, `ProofRevocation` records, and the `HashChainLedger` forward-chained audit log. The auditor treats this module as the ground truth for all proof artefacts; discrepancies between the Fabric.Data store and on-chain anchors are Critical findings.

#### 4.3.2 What the auditor reviews in PostgreSQL (Fabric.Data)

1. **InclusionProof chain verification.** The auditor verifies that each InclusionProof Merkle path is mathematically consistent with the committed root stored in `KoreChain.Validators`. Any path that does not recompute to the committed root is a Critical finding.
2. **ExclusionProof review.** The auditor verifies that ExclusionProof records are issued only against committed roots and that boundary conditions are correct.
3. **ProofRevocation legitimacy review.** Every ProofRevocation record is reviewed for authorisation, reason code completeness, and downstream notification. Revocations lacking authorisation are a Critical finding.
4. **HashChainLedger continuity.** The auditor queries the HashChainLedger for sequence continuity. A broken SHA-256 forward chain is a Critical finding.
5. **Retention compliance.** The auditor verifies that no proof record has been deleted or altered within the seven-year retention window. Row-level audit logs must be intact.

#### 4.3.3 ProofRevocation review procedure

```bash
# Retrieve all ProofRevocation records for the audit window
korecli double-anchor-proofs audit \
  --module postgresql_fabric_data \
  --concept proofrevocation \
  --date-from $AUDIT_WINDOW_START \
  --date-to $AUDIT_WINDOW_END \
  --out ./audit/proofrevocation-records.json

# Verify authorisation for each revocation
korecli double-anchor-proofs verify \
  --type revocation-auth \
  --records-file ./audit/proofrevocation-records.json \
  --persona-registry $PERSONA_REGISTRY_ENDPOINT \
  --out ./audit/proofrevocation-auth-results.json
```

A ProofRevocation record is considered legitimate when: (a) the revoking persona holds the required entitlement, (b) the reason code is from the sovereign-approved enumeration, (c) the revocation is LICK-signed with RSA-4096, and (d) the downstream notification timestamp is within the SLO.

#### 4.3.4 HashChainLedger verification

The HashChainLedger uses SHA-256 forward chaining. Each entry `n` contains the hash `H(entry[n-1].hash || entry[n].payload)`. The auditor verifies chain continuity with:

```bash
korecli double-anchor-proofs audit \
  --module postgresql_fabric_data \
  --concept hashchainledger \
  --verify-chain true \
  --corridor $AUDIT_CORRIDOR \
  --out ./audit/hashchain-verification.json
```

A broken chain is detected when the computed forward hash for entry `n` does not match the stored hash for entry `n+1`. The auditor records the entry index, timestamp, and both hash values in the finding.

#### 4.3.5 Red flags in PostgreSQL (Fabric.Data)

- InclusionProof paths that do not recompute to the committed root.
- ProofRevocation records without a valid LICK-RSA-4096 signature.
- ProofRevocation records with no downstream notification timestamp.
- HashChainLedger entries where the forward hash does not match the next entry's stored hash.
- Proof records with `updated_at` timestamps within the retention window (indicating potential alteration).
- Missing proof records where the block sequence implies their existence.

#### 4.3.6 Canonical data model

| Field | Type | Meaning | Retention |
|---|---|---|---|
| `fabric_data_id` | UUIDv4 PK | Primary identifier | 7 years |
| `corridor_ref` | varchar(64) | Corridor or routing reference | 7 years |
| `persona_ref` | varchar(128) | Responsible persona handle | 7 years |
| `state_code` | smallint | Canonical state ordinal | 7 years |
| `evidence_ref` | varchar(256) | Signed artefact or witness record pointer | 7 years |
| `anchor_tx_id` | varchar(128) | KoreChain anchor transaction reference | 7 years |
| `anchor_pending` | boolean | True if anchor SLO not yet met | 7 years |
| `recorded_at` | timestamptz | Timestamp of capture or state change | 7 years |
| `chain_hash` | char(64) | SHA-256 forward chain hash | 7 years |

## 5. Audit Methodology

### 5.1 Evidence envelope for proof systems

The evidence envelope for the Double Anchor & Proofs track is the complete set of machine-verifiable artefacts that a Sovereign Auditor must assemble before issuing an audit opinion. An incomplete evidence envelope precludes the issuance of an unqualified opinion. The envelope comprises the following components:

| Component | Source module | Required for unqualified opinion |
|---|---|---|
| DoubleAnchorReceipt records (full population or stratified sample) | KoreChain | Yes |
| MerkleRoot records with anchor_tx_id resolved | KoreChain.Validators | Yes |
| InclusionProof records with verified Merkle paths | PostgreSQL (Fabric.Data) | Yes |
| ExclusionProof records with committed root references | KoreChain / Fabric.Data | Yes |
| ProofRevocation records with authorisation evidence | PostgreSQL (Fabric.Data) | Yes if any revocations in period |
| ProofRetentionPolicy records for all active asset classes | KoreChain.Validators | Yes |
| ChainWitness co-signatures for all external anchor confirmations | KoreChain.Validators | Yes |
| HashChainLedger continuity verification report | PostgreSQL (Fabric.Data) | Yes |
| AuditBundle completeness report | KoreChain (AnchorCompactor) | Yes |
| ForensicReplayKit replay verification for sampled proofs | KoreChain | Yes |
| RootCommitSchedule gap analysis | KoreChain | Yes |

Any component absent from the envelope must be noted in the audit opinion as a scope limitation. A scope limitation affecting a Critical component results in a qualified opinion or adverse opinion depending on the materiality assessment.

### 5.2 AuditBundle completeness checklist per proof type

#### 5.2.1 DoubleAnchorReceipt AuditBundle

The AuditBundle for DoubleAnchorReceipt must contain:

1. Full or stratified sample of receipt records with all fields populated.
2. `anchor_tx_id` resolution proof for each sampled receipt (on-chain lookup result).
3. LICK signature verification result for each sampled receipt.
4. SLO adherence summary (count of receipts within 90 seconds; count exceeding SLO).
5. `anchor_pending` exception register (records still pending beyond SLO at audit date).
6. AuditBundle sequence number confirming no gaps in the compaction log.

#### 5.2.2 MerkleRoot AuditBundle

The AuditBundle for MerkleRoot must contain:

1. Full population of MerkleRoot records for the audit period.
2. Un-anchored root report (records with `anchor_tx_id IS NULL`).
3. RootCommitSchedule gap analysis (time between consecutive committed roots).
4. ChainWitness co-signature verification results.
5. Block sequence continuity check (no missing block numbers).
6. Mathematical verification of at least 10% of committed roots by recomputation.

#### 5.2.3 InclusionProof AuditBundle

The AuditBundle for InclusionProof must contain:

1. Sample of InclusionProof records (minimum 5% of population or 30 records, whichever is greater).
2. ForensicReplayKit verification result for each sampled record.
3. Cross-reference to committed `MerkleRoot` for each sampled proof.
4. Leaf hash uniqueness check (no duplicate leaves in the same root).
5. LICK signature verification result for each sampled record.

#### 5.2.4 ExclusionProof AuditBundle

The AuditBundle for ExclusionProof must contain:

1. Full population of ExclusionProof records for the audit period.
2. Root reference validation (each exclusion proof references a committed, non-null root).
3. Boundary condition verification for sampled exclusion proofs.
4. LICK signature verification result for each sampled record.

#### 5.2.5 ProofRevocation AuditBundle

The AuditBundle for ProofRevocation must contain:

1. Full population of ProofRevocation records for the audit period.
2. Authorisation verification for each revocation.
3. Reason code classification summary.
4. Downstream notification timestamp verification.
5. Board notification record where SovereignIntervention was triggered.
6. RSA-4096 signature verification result for each revocation record.

### 5.3 Chain-of-custody requirements

The chain of custody for proof artefacts is governed by ISO/IEC 27037. The Sovereign Auditor must document the following for every artefact admitted to the evidence envelope:

1. **Collection method.** The command or API call used to retrieve the artefact, including the exact parameters, the caller persona, and the LICK key family used.
2. **Collection timestamp.** UTC timestamp of artefact retrieval, accurate to the millisecond.
3. **Integrity verification.** SHA-256 hash of the retrieved artefact computed immediately on collection and recorded in the custody log.
4. **Storage location.** The sovereign evidence folder path, with write permissions restricted to the auditor persona.
5. **Transmission record.** If the artefact is transmitted to the Board or to external regulators, the transmission method, recipient, and confirmation receipt are recorded.

The custody log itself must be LICK-signed and archived in the AuditBundle. Any break in the chain of custody — including an artefact that is retrieved without a LICK signature, or an artefact whose SHA-256 hash at collection does not match its hash at submission — is a finding.

### 5.4 Merkle-verification procedures

The Sovereign Auditor performs independent Merkle verification using the `ForensicReplayKit`. The procedure is as follows:

**Step 1: Identify the committed root.** Retrieve the committed MerkleRoot for the block under audit from KoreChain.Validators. Record the root hash and its anchor transaction identifier.

**Step 2: Retrieve the leaf hash set.** Retrieve the ordered set of leaf hashes for the block from PostgreSQL (Fabric.Data). Compute the expected root by building the Merkle tree bottom-up using HMAC-SHA256 as the combining function.

**Step 3: Compare computed root to committed root.** If the computed root matches the committed root, the block is verified. If they differ, this is a Critical finding.

**Step 4: Verify sampled inclusion proof paths.** For a sample of at least 10% of leaves, verify the inclusion proof path by traversing from the leaf to the root and confirming each sibling hash at each level.

**Step 5: Verify sampled exclusion proofs.** For each ExclusionProof in scope, verify that the claimed absent leaf hash is not present in the leaf set and that the boundary conditions are correct.

```bash
# ForensicReplayKit full block verification
korecli double-anchor-proofs replay \
  --kit forensicreplaykit \
  --block-id $BLOCK_ID \
  --root $COMMITTED_ROOT \
  --leaf-file ./evidence/block-leaves.json \
  --verify-inclusions \
  --verify-exclusions \
  --out ./audit/block-verification-result.json
```

### 5.5 Board reporting format

The Sovereign Auditor submits findings to the Board of Examiners in a standardised format. The Board report has the following required sections:

1. **Audit scope and period.** The corridor identifier, the audit period (start and end UTC timestamps), the modules in scope, and the concepts reviewed.
2. **Evidence envelope status.** A checklist of all required evidence envelope components (per §5.1) with their collection status (collected, not collected, partially collected).
3. **Opinion.** One of: (a) Unqualified — the proof infrastructure is complete and compliant; (b) Qualified — the proof infrastructure is materially complete with the stated exceptions; (c) Adverse — the proof infrastructure contains material deficiencies that preclude reliance; (d) Disclaimer — the auditor was unable to obtain sufficient evidence to form an opinion.
4. **Findings register.** All findings in severity order (Critical, High, Medium, Low, Informational), each with: finding ID, severity, concept affected, description, regulatory anchor, evidence reference, and management response.
5. **SovereignIntervention recommendations.** Any recommended interventions with their statutory basis.
6. **Auditor attestation.** The auditor's LICK-signed attestation including Bond of Honour re-affirmation.

## 6. Concept Encyclopaedia

### 6.1 DoubleAnchorReceipt

`DoubleAnchorReceipt` represents the pair (DB write, chain anchor) emitted atomically by `KoreChain`. The receipt is the fundamental unit of sovereign evidence in this track. It proves that a given event was recorded in the sovereign database and anchored on-chain as a single atomic operation. A receipt without both components is not a DoubleAnchorReceipt; it is a partial write, which is a sovereign deficiency.

From the auditor's perspective, a DoubleAnchorReceipt satisfies the evidence envelope requirement only when the receipt record is complete (all fields populated per §4.1.3), the LICK signature is valid, and the `anchor_tx_id` is resolved on-chain. The auditor does not accept operator attestation as a substitute for machine-verifiable evidence.

### 6.2 MerkleRoot

`MerkleRoot` represents the committed root over a block of sovereign events in `KoreChain.Validators`. The root is computed using HMAC-SHA256 over the ordered set of event leaf hashes, structured as a binary Merkle tree per RFC 6962. The auditor verifies the root by independent recomputation using the ForensicReplayKit.

The RootCommitSchedule mandates that roots are committed and externally anchored every 15 minutes. The auditor's gap analysis checks the timestamp sequence of committed roots and flags any interval exceeding 15 minutes as a finding. A gap of more than 60 minutes, absent a documented waiver, is a Critical finding.

### 6.3 InclusionProof

`InclusionProof` represents a Merkle path proving the membership of a specific leaf in a committed root, stored in `PostgreSQL (Fabric.Data)`. The proof consists of the leaf hash, the sibling hashes at each level of the tree, and the committed root hash. The auditor verifies the proof by recomputing the root from the leaf and sibling hashes and comparing the result to the committed root.

A valid InclusionProof is legally significant evidence that a specific event occurred within a specific block. The auditor treats a failed InclusionProof verification as evidence of tampering and escalates immediately to the Board.

### 6.4 ExclusionProof

`ExclusionProof` represents a proof that a claimed leaf is not in a committed root, produced by `KoreChain`. Exclusion proofs use the sorted Merkle tree structure specified in RFC 6962, where the absence of a leaf can be proven by presenting the two adjacent leaves that bound the position where the absent leaf would appear.

The auditor verifies ExclusionProof records by confirming that: (a) the bounding leaves are correctly ordered, (b) the bounding leaves are present in the committed root (verified by InclusionProof), and (c) the claimed absent leaf's hash falls between the two bounding leaf hashes.

### 6.5 ProofRetentionPolicy

`ProofRetentionPolicy` defines the retention schedule for proof artefacts per asset class, managed by `KoreChain.Validators`. The sovereign minimum retention period is seven years for all proof types. Asset classes with higher regulatory retention requirements (such as those subject to Basel Committee prudential rules) may have longer retention periods specified in their policy.

The auditor verifies that a policy exists for every active asset class on the corridor, that the policy specifies a retention period of at least seven years, and that the enforcement mechanism (archive schedule, deletion protection) is operational.

### 6.6 ProofRevocation

`ProofRevocation` is the documented revocation of a previously published proof, stored in `PostgreSQL (Fabric.Data)`. A proof may be revoked when a hash collision is discovered, when the anchor transaction is found to be fraudulent, or when a sovereign authority order requires revocation. The revocation record must identify the original proof by its evidence reference, state the reason code, name the revoking persona, carry an RSA-4096 LICK signature, and include the downstream notification timestamp.

The auditor reviews every ProofRevocation in the audit period. A revocation without valid authorisation is itself a sovereign finding. The auditor considers the systemic implications: if revocations are occurring at an elevated rate, this may indicate a systemic failure in the proof production pipeline that requires SovereignIntervention.

### 6.7 AnchorCompactor

`AnchorCompactor` performs periodic compaction of anchor artefacts into AuditBundles within `KoreChain`. The compactor runs on the sovereign schedule and produces a signed AuditBundle with a sequence number. The auditor verifies that the bundle sequence is continuous and that each bundle is LICK-signed with RSA-4096.

The compactor is the mechanism by which individual anchor events are consolidated into an auditable package suitable for Board submission. A compactor failure — one that results in a gap in the bundle sequence — is a High finding because it disrupts the continuity of the audit trail.

### 6.8 ChainWitness

`ChainWitness` is an independent observer that co-signs external anchor confirmations in `KoreChain.Validators`. The witness provides a second independent attestation that a root was committed and visible on the external chain at a given time. The auditor verifies ChainWitness co-signatures using the witness's known public key, separate from the operator's LICK family.

The absence of a ChainWitness co-signature on an external anchor confirmation is a finding because it reduces the confirmation to a single-party attestation, which does not satisfy the double-witness requirement of the sovereign operating posture.

### 6.9 HashChainLedger

`HashChainLedger` is the SHA-256 forward-chained audit log in `PostgreSQL (Fabric.Data)`. Each entry carries the hash of the previous entry combined with the current entry's payload, forming an append-only tamper-evident log. The auditor verifies the chain by recomputing the forward hash for each entry and confirming it matches the stored hash in the following entry.

A broken HashChainLedger chain is the most severe finding in this module. It indicates either database tampering or a defect in the entry-writing code. Either circumstance triggers immediate SovereignIntervention and the corridor is placed under sovereign review.

### 6.10 RootCommitSchedule

`RootCommitSchedule` defines the cadence at which roots are committed and externally anchored in `KoreChain`. The production schedule is every 15 minutes. The auditor extracts the timestamp of every committed root in the audit period and computes the inter-commit interval for each consecutive pair. Any interval exceeding 15 minutes is a finding. The finding severity escalates with duration: 16–30 minutes is Low; 31–60 minutes is Medium; 61–120 minutes is High; over 120 minutes is Critical.

### 6.11 ForensicReplayKit

`ForensicReplayKit` is the sovereign tool for reproducing a proof from raw ledger data, resident in `KoreChain`. The auditor uses the kit as the primary instrument for independent Merkle verification. The kit accepts a block identifier and a leaf set and produces the recomputed root, the inclusion proof paths for all leaves, and a comparison report against the committed root.

The ForensicReplayKit must be available and functional at all times during an audit session. An auditor who finds the kit unavailable or returning errors must record this as a Critical finding and suspend Merkle verification until the kit is restored.

## 7. Regulatory Certification per Anchor

### 7.1 ISO 20022 — Asset Tokenisation Messaging

ISO 20022 governs the semantic content and format of messages exchanged in asset tokenisation operations. Within the Double Anchor & Proofs track, ISO 20022 applies to the formatting of `DoubleAnchorReceipt` metadata, the structure of corridor reference fields, and the message envelope used when submitting proof records to counterparties. The Sovereign Auditor certifies ISO 20022 compliance by reviewing a sample of outbound proof-related messages and confirming that their structure adheres to the applicable ISO 20022 message schema.

### 7.2 Basel Committee — Cryptoasset Prudential Treatment

The Basel Committee's framework for cryptoasset prudential treatment applies to the capital implications of proof failures. A sustained failure to anchor MerkleRoots within the schedule, or a ProofRevocation at scale, may affect the prudential classification of assets on the corridor. The Sovereign Auditor reviews the proof failure log and considers whether any failure pattern meets the Basel Committee's reporting threshold for prudential notification.

### 7.3 NIST SP 800-107 — Hash Function Security Recommendations

NIST SP 800-107 provides the normative guidance on the security of hash functions. The Double Anchor & Proofs track uses HMAC-SHA256 as the combining function in Merkle tree construction. NIST SP 800-107 requires that the hash function is collision-resistant and pre-image resistant. The Sovereign Auditor certifies that no algorithm downgrade has occurred and that all hash operations in the audit period used HMAC-SHA256 or stronger.

### 7.4 RFC 6962 — Certificate Transparency and Merkle Tree Patterns

RFC 6962 provides the normative specification for Merkle tree structure used in Certificate Transparency logs. The Double Anchor & Proofs track adopts the RFC 6962 Merkle tree construction for InclusionProof and ExclusionProof operations. The Sovereign Auditor certifies compliance by verifying that the tree construction algorithm used in the ForensicReplayKit matches the RFC 6962 specification.

### 7.5 ISO/IEC 27037 — Digital Evidence Handling

ISO/IEC 27037 governs the identification, collection, acquisition, and preservation of digital evidence. All proof artefacts in the evidence envelope are handled under ISO/IEC 27037 procedures. The Sovereign Auditor certifies compliance by verifying that the chain-of-custody log (§5.3) is complete, that artefacts have not been modified after collection, and that storage and transmission procedures are compliant.

## 8. Sovereign Auditor Role Obligations

| Obligation | Standard | Trigger | Consequence of breach |
|---|---|---|---|
| Maintain Bond of Honour throughout audit | Kore Nation Doctrine | At credential issuance and at each audit session opening | Immediate credential suspension; Board referral |
| Issue audit opinion within 10 business days of evidence collection completion | Internal SLO | Completion of evidence envelope | Breach recorded in faculty notes; escalation to Board |
| Escalate Critical findings within 2 hours of identification | Sovereign Intervention Doctrine | Identification of Critical finding | Bond infraction if not escalated; Board referral |
| Perform independent Merkle verification for every audit engagement | RFC 6962; NIST SP 800-107 | Every audit session | Opinion is invalid without verification; qualified opinion mandatory |
| Archive AuditBundle with RSA-4096 signature | LICK doctrine | Completion of each audit engagement | Bundle is invalid; re-execution required |
| Retain all custody logs for 7 years | ISO/IEC 27037 | Audit completion | Regulatory finding; possible credential revocation |
| Notify Board of ProofRevocation patterns exceeding threshold | Basel Committee doctrine | 3 or more revocations in any 30-day period | Failure to notify is a High finding against the auditor |
| Re-affirm Bond of Honour annually | Bond doctrine | Each calendar year | Credential lapses if not re-affirmed |
| Complete annual abbreviated re-attestation | Credential policy | Month 12 post-issue | Credential suspended pending re-attestation |
| Complete full renewal at month 24 | Credential policy | Month 24 post-issue | Credential expires if not renewed |

## 9. Audit-Finding Severity Matrix

| Severity | Definition | Examples in this track | Escalation path | Resolution SLO |
|---|---|---|---|---|
| Critical | Proof infrastructure is materially compromised; sovereign settlement cannot be relied upon | Broken HashChainLedger; InclusionProof path recomputes to wrong root; ForensicReplayKit unavailable; un-anchored MerkleRoot aged over 2 hours | Immediate SovereignIntervention; Board notification within 2 hours | 24 hours for interim remediation |
| High | Significant deficiency in proof completeness or integrity; evidence envelope cannot be completed without remediation | DoubleAnchorReceipt with anchor_pending > 90 seconds and no waiver; RootCommitSchedule gap 61–120 minutes; AuditBundle sequence gap; ProofRevocation without authorisation | Escalation to Lead Auditor within 4 hours | 72 hours for remediation plan |
| Medium | Deficiency in evidence completeness or process adherence; evidence envelope incomplete but not critically compromised | RootCommitSchedule gap 31–60 minutes; ProofRetentionPolicy absent for one asset class; ChainWitness co-signature pending | Recorded in finding register; management response required | 10 business days |
| Low | Minor procedural gap; evidence envelope substantially complete | RootCommitSchedule gap 16–30 minutes; DisputeResolutionPack produced slightly outside SLO | Recorded in finding register; informational management response | 30 business days |
| Informational | Observation for improvement; no evidence gap | Minor API latency above expected baseline; non-critical logging verbosity | Noted in audit report appendix | No mandatory SLO |

## 10. Evidence Envelope Procedures — Step-by-Step

### 10.1 Phase 1 — Engagement Initiation

The Sovereign Auditor initiates the audit engagement by issuing a formal engagement notice to the corridor operator. The notice states the audit period, the modules in scope, the regulatory anchors to be assessed, and the expected date of the evidence submission request. The operator is given five business days to acknowledge the notice and three business days thereafter to begin producing the requested evidence.

The auditor opens an audit ledger entry on the HashChainLedger of the sovereign audit workspace. This entry is the root of the chain-of-custody log for the engagement. Every subsequent action — evidence collection, verification, finding identification — is appended to this ledger entry as a forward-chained record.

```bash
# Initiate audit engagement and create custody ledger entry
korecli double-anchor-proofs audit-engage \
  --corridor $AUDIT_CORRIDOR \
  --period-from $AUDIT_PERIOD_START \
  --period-to $AUDIT_PERIOD_END \
  --auditor-persona $AUDITOR_PERSONA \
  --modules korechain,korechain_validators,postgresql_fabric_data \
  --out ./audit/engagement-record.json
```

The engagement record carries a unique `audit_engagement_id` that is referenced in every subsequent artefact. The auditor signs the engagement record with their LICK-RSA-4096 key and archives it as the first entry in the custody log.

### 10.2 Phase 2 — Evidence Request and Collection

The auditor issues a structured evidence request specifying the proof types, date ranges, and population sizes for each component of the evidence envelope. The request is delivered over the corridor's authenticated messaging channel.

The auditor collects evidence using the sovereign CLI. Each collection command records the collection timestamp, the caller persona, and the LICK signature of the response:

```bash
# Collect DoubleAnchorReceipt population
korecli double-anchor-proofs collect \
  --module korechain \
  --concept doubleanchorreceipt \
  --period-from $AUDIT_PERIOD_START \
  --period-to $AUDIT_PERIOD_END \
  --audit-id $AUDIT_ENGAGEMENT_ID \
  --out ./audit/evidence/doubleanchorreceipts.json

# Collect MerkleRoot population
korecli double-anchor-proofs collect \
  --module korechain_validators \
  --concept merkleroot \
  --period-from $AUDIT_PERIOD_START \
  --period-to $AUDIT_PERIOD_END \
  --audit-id $AUDIT_ENGAGEMENT_ID \
  --out ./audit/evidence/merkleroots.json

# Collect InclusionProof sample
korecli double-anchor-proofs collect \
  --module postgresql_fabric_data \
  --concept inclusionproof \
  --period-from $AUDIT_PERIOD_START \
  --period-to $AUDIT_PERIOD_END \
  --sample-rate 0.05 \
  --audit-id $AUDIT_ENGAGEMENT_ID \
  --out ./audit/evidence/inclusionproofs-sample.json

# Collect ProofRevocation full population
korecli double-anchor-proofs collect \
  --module postgresql_fabric_data \
  --concept proofrevocation \
  --period-from $AUDIT_PERIOD_START \
  --period-to $AUDIT_PERIOD_END \
  --audit-id $AUDIT_ENGAGEMENT_ID \
  --out ./audit/evidence/proofrevocations.json
```

Immediately upon collection, the auditor computes the SHA-256 hash of each output file and records the hash in the custody log:

```bash
# Hash all collected evidence files and record in custody log
Get-ChildItem ./audit/evidence/ | ForEach-Object {
    $hash = (Get-FileHash $_.FullName -Algorithm SHA256).Hash
    "$($_.Name): $hash"
} | Out-File ./audit/evidence/custody-hashes.txt
korecli double-anchor-proofs custody-append \
  --audit-id $AUDIT_ENGAGEMENT_ID \
  --hashes-file ./audit/evidence/custody-hashes.txt \
  --auditor-persona $AUDITOR_PERSONA \
  --out ./audit/evidence/custody-log-entry.json
```

### 10.3 Phase 3 — Verification Execution

With evidence collected and custody hashes recorded, the auditor executes the verification programme. Verification proceeds in the following order:

1. HashChainLedger continuity verification.
2. MerkleRoot un-anchored detection.
3. RootCommitSchedule gap analysis.
4. DoubleAnchorReceipt completeness check.
5. InclusionProof Merkle verification via ForensicReplayKit.
6. ExclusionProof boundary verification.
7. ProofRevocation authorisation review.
8. ChainWitness co-signature verification.
9. ProofRetentionPolicy completeness review.
10. AuditBundle sequence continuity check.

Each step produces a verification result file that is appended to the custody log. A failed verification at any step is recorded immediately as a finding and does not halt the verification of subsequent steps unless the failure is Critical and the auditor determines that proceeding would produce misleading results.

### 10.4 Phase 4 — Finding Synthesis and Opinion Formulation

After verification, the auditor synthesises all findings into the findings register. Each finding is classified by severity (§9), assigned a finding ID of the form `F-<engagement-id>-<seq>`, and linked to its evidence reference, regulatory anchor, and the specific completeness criterion it violates.

The auditor then assesses the aggregate impact of all findings to determine the appropriate opinion type:

1. If no Critical or High findings are present, and Medium findings do not materially affect the completeness of the evidence envelope, the auditor may issue an Unqualified Opinion.
2. If High findings are present but are isolated and do not affect the mathematical integrity of the proof chain, the auditor may issue a Qualified Opinion with the specific exceptions stated.
3. If Critical findings are present — particularly any finding affecting the HashChainLedger continuity, the InclusionProof mathematical verification, or the ForensicReplayKit availability — the auditor must issue an Adverse Opinion unless the Critical findings are fully remediated before opinion issuance.
4. If the evidence envelope is so incomplete that the auditor cannot form a view on the integrity of the proof infrastructure, the auditor issues a Disclaimer of Opinion.

### 10.5 Phase 5 — Board Submission

The Board submission package comprises:

1. The signed audit opinion (LICK-RSA-4096).
2. The findings register.
3. The evidence envelope completeness checklist.
4. The custody log (HashChainLedger forward-chained).
5. The ForensicReplayKit verification results.
6. The AuditBundle completeness report.
7. Any SovereignIntervention recommendations.

The package is submitted to the Board of Examiners via the Academy secure submission portal. The submission receipt is archived in the engagement record. The auditor retains all evidence files and the custody log for seven years.

## 11. SovereignIntervention Triggers

### 11.1 Definition and authority

SovereignIntervention is the sovereign mechanism by which the Board of Examiners or the Sovereign Auditor causes immediate operational suspension of all or part of the Double Anchor & Proofs corridor. The trigger criteria are established in the sovereign operating doctrine and are not subject to operator override. The Sovereign Auditor is one of the four authorised signatories able to initiate a SovereignIntervention; the others are the Board Chair, the Corridor Sovereign, and the Chief Evidence Officer.

### 11.2 Trigger criteria for proof infrastructure

The following findings automatically trigger SovereignIntervention in the Double Anchor & Proofs track:

| Trigger | Classification | Automatic or discretionary |
|---|---|---|
| HashChainLedger chain broken at any entry | Critical | Automatic |
| InclusionProof path recomputes to wrong root for any sampled proof | Critical | Automatic |
| ForensicReplayKit unavailable for more than 2 hours during an audit session | Critical | Automatic |
| MerkleRoot un-anchored and aged over 4 hours without a waiver | Critical | Discretionary |
| ProofRevocation rate exceeding 5 per 24-hour window without Board pre-authorisation | High | Discretionary |
| AuditBundle sequence gap covering more than 3 consecutive compaction windows | High | Discretionary |
| LICK signature verification failure on any DoubleAnchorReceipt | Critical | Automatic |
| ChainWitness co-signature failure on a block covering sovereign settlement | High | Discretionary |

### 11.3 SovereignIntervention procedure

When a trigger criterion is met, the auditor executes the following procedure:

```bash
# File a SovereignIntervention notice
korecli double-anchor-proofs sovereign-intervene \
  --corridor $AUDIT_CORRIDOR \
  --trigger-finding $FINDING_ID \
  --auditor-persona $AUDITOR_PERSONA \
  --reason "Critical finding: [description]" \
  --notify-board true \
  --out ./audit/sovereign-intervention-notice.json
```

The intervention notice is LICK-RSA-4096 signed and recorded on the sovereign KoreChain. The corridor is placed in a `SUSPENDED` state pending the outcome of the Board review. The operator receives a copy of the notice and has 24 hours to submit a remediation plan.

### 11.4 Bond Court escalation

A finding that involves deliberate misconduct — including intentional hash chain manipulation, unauthorised ProofRevocation, falsification of anchor transaction identifiers, or suppression of evidence — is escalated to the Bond Court. The Bond Court operates under the Kore Nation sovereign constitution and has authority to revoke credentials, impose financial penalties, and recommend prosecution under the applicable sovereign jurisdiction. The Sovereign Auditor's role at Bond Court is as a witness of record; the auditor's custody log and signed findings register are submitted as evidence.

## 12. ProofRevocation Legitimacy Assessment

### 12.1 Framework for legitimacy review

The Sovereign Auditor assesses the legitimacy of each ProofRevocation record in the audit period against the following five-point framework:

1. **Authority.** Was the revoking persona authorised to revoke proofs of this type? The authorisation must be visible in the entitlement register at the time of revocation.
2. **Reason.** Is the reason code from the approved enumeration? Reason codes are: `HASH_COLLISION`, `FRAUDULENT_ANCHOR`, `SOVEREIGN_ORDER`, `CORRECTION_REISSUE`, `POLICY_EXPIRY`.
3. **Completeness.** Does the revocation record carry all required fields: original proof reference, revoking persona, reason code, revocation timestamp, downstream notification timestamp, and LICK-RSA-4096 signature?
4. **Notification.** Was the downstream notification delivered within the SLO (4 hours for Critical reason codes; 24 hours for others)?
5. **Systemic pattern.** Do the revocations in the audit period form a pattern that suggests a systemic failure in proof production?

### 12.2 Revocation finding classifications

| Assessment outcome | Finding severity | Required action |
|---|---|---|
| Revocation fully legitimate | No finding | Record in Board report as informational |
| Authority deficiency (persona not authorised) | Critical | Immediate SovereignIntervention; Board notification |
| Reason code outside enumeration | High | Finding raised; management response required |
| Missing required fields | High | Finding raised; original record to be corrected |
| Notification outside SLO | Medium | Finding raised; process improvement required |
| Pattern suggesting systemic failure (3+ in 30 days) | High | Board notification; root cause analysis required |

### 12.3 Revocation Board report extract

When the audit period contains any ProofRevocation records, the Board report must include a dedicated ProofRevocation section containing:

1. Total count of revocations in the period.
2. Breakdown by reason code.
3. Legitimacy assessment summary (all legitimate; one or more deficient).
4. Any SovereignIntervention actions triggered.
5. Systemic pattern assessment.
6. Recommendation on whether the revocation rate requires Basel Committee prudential notification.

## 13. Annual Re-Attestation and Credential Renewal

### 13.1 Annual abbreviated re-attestation

At month 12 from credential issuance, the Sovereign Auditor completes an abbreviated re-attestation. The re-attestation comprises:

1. A written viva of 90 minutes covering any changes to the production codebase or regulatory framework since the original examination.
2. A practical evidence review on a fresh sandbox engagement covering one randomly selected proof type.
3. Bond of Honour re-affirmation witnessed by the Registrar.
4. LICK key rotation and re-registration.

The re-attestation is assessed as Pass/Fail. A Pass with no conditions extends the credential to month 24. A Pass with conditions extends the credential to month 24 but records the conditions as mandatory remediation items. A Fail suspends the credential pending a further sitting within 90 days.

### 13.2 Full renewal at month 24

At month 24, the Sovereign Auditor completes the full renewal examination. The renewal examination follows the same structure as the original: four sections, 200 marks, 75% threshold. The renewal examination incorporates any concept updates issued since the last sitting. Candidates who fail the renewal examination have 60 days to re-sit; a second failure results in credential revocation.

### 13.3 Continuous professional development

Between re-attestation cycles, the Sovereign Auditor maintains currency by:

1. Attending the annual Double Anchor & Proofs practitioner symposium.
2. Reviewing all sovereign doctrine updates issued by the Board.
3. Completing at least two live audit engagements per year to maintain practical fluency.
4. Participating in the quarterly Bond of Honour review forum.

## 14. Anti-Pattern Compendium

The following anti-patterns are frequently observed in Sovereign Auditor candidate work and are specifically tested in the examination. Each represents a failure of doctrinal discipline that would produce an incorrect or incomplete audit opinion.

### 14.1 Accepting operator attestation in lieu of machine-verifiable evidence

The Sovereign Auditor must not accept an operator's verbal or written statement that a proof is correct as a substitute for machine-verifiable verification. The handbook is explicit: every inclusion proof must be verified by recomputing the Merkle path; every DoubleAnchorReceipt must have its `anchor_tx_id` resolved on-chain; every LICK signature must be verified against the known key family. An auditor who records "operator confirmed" as an evidence note without an accompanying machine-verifiable result has produced an inadequate audit.

### 14.2 Issuing an unqualified opinion without completing the full evidence envelope

The unqualified opinion is the most powerful instrument the Sovereign Auditor holds. It asserts that the proof infrastructure is complete and reliable. An unqualified opinion issued without completing all components of the evidence envelope (§5.1) is a sovereign breach. Even if the auditor believes the missing components are immaterial, they must be recorded as scope limitations; the opinion is then qualified.

### 14.3 Treating RootCommitSchedule gaps as operational notes rather than findings

A gap in the RootCommitSchedule is not an operational note. It is a deficiency against the sovereign SLO (every 15 minutes). A gap of any duration must be recorded in the findings register with the correct severity per §9. Candidates who record such gaps only in the narrative section of the Board report and omit them from the findings register have produced an incomplete findings register.

### 14.4 Reviewing ProofRevocation without verifying authorisation

A ProofRevocation review that does not include verification of the revoking persona's entitlement at the time of revocation is incomplete. The entitlement may have been valid at credential issuance but revoked before the revocation event; conversely, the persona may have obtained the required entitlement after the revocation. The auditor must verify the entitlement timestamp, not merely confirm that the persona holds the entitlement at the time of audit.

### 14.5 Failing to initiate SovereignIntervention on automatic triggers

The SovereignIntervention triggers in §11.2 marked "Automatic" are not discretionary. A Sovereign Auditor who identifies a broken HashChainLedger or a failed InclusionProof mathematical verification and does not immediately initiate SovereignIntervention has breached their Bond of Honour. The auditor may not defer intervention to await operator confirmation or management review; the intervention is filed first, and the explanation is provided subsequently.

### 14.6 Confusing ExclusionProof boundary validation with general absence assertion

An ExclusionProof is not a general assertion that a leaf is absent. It is a mathematical proof that relies on the sorted structure of the Merkle tree (per RFC 6962). A candidate who describes ExclusionProof verification as "confirm the leaf is not in the list" without referencing the boundary leaves and their inclusion proof has demonstrated a fundamental misunderstanding of the concept.

## 15. Examination Preparation Guidance

### 15.1 Section A preparation

Section A tests definitional fluency. The candidate must know: (a) the canonical definition of each of the eleven concepts in this track, including which module hosts each concept; (b) the doctrinal pillar each concept satisfies; (c) the primary regulatory anchor for each concept; (d) the evidence artefact produced by each concept operation; (e) the SLO applicable to each concept.

A useful preparation technique is to construct a matrix with all eleven concepts in the rows and the five attributes (module, pillar, regulatory anchor, evidence artefact, SLO) in the columns, then complete the matrix from memory and verify against the handbook.

### 15.2 Section B preparation

Section B tests applied doctrinal reasoning. Scenarios present a production situation — a failure, an inconsistency, an onboarding challenge — and require the candidate to apply sovereign doctrine to reach a defensible conclusion. Candidates should practise writing structured responses that: (1) identify the sovereign conflict or gap; (2) cite the relevant concept and module; (3) apply the correct regulatory anchor; (4) state the required escalation or corrective action; (5) specify the evidence artefacts that would be produced.

### 15.3 Section C preparation

Section C tests artefact inspection. Candidates are presented with a proof record (DoubleAnchorReceipt, MerkleRoot, ProofRevocation, etc.) and asked to identify completeness gaps and finding severity. Candidates should practise the completeness criteria tables in §4.1.3 and §4.2.4, and the finding severity matrix in §9.

### 15.4 Section D preparation

Section D tests doctrinal synthesis. The essay question requires the candidate to argue a position on a doctrinal issue — typically a trade-off between operational efficiency and proof completeness, or an analysis of how a regulatory framework applies to a specific scenario. Candidates should practise constructing arguments that cite specific regulatory provisions (not just the standard name) and that apply the Bond of Honour as a first-order constraint.

### 15.5 Viva preparation

The viva tests the candidate's ability to defend their written work under questioning. Panel members are permitted to challenge any assertion in the candidate's examination scripts. The candidate must be able to: (a) identify any record in the audit trail within three minutes; (b) explain the doctrinal basis for any finding they have raised; (c) perform a Merkle path verification by hand or CLI without reference to notes; (d) recite the SovereignIntervention trigger criteria from memory.


## 16. Glossary of Audit Terms

| Term | Definition |
|---|---|
| AuditBundle | A signed, compacted archive of anchor artefacts produced by the AnchorCompactor on the RootCommitSchedule |
| AuditBundle sequence gap | A missing or non-consecutive bundle sequence number indicating a compaction failure |
| Chain of custody | The documented, unbroken sequence of actions taken on an evidence artefact from collection to submission |
| ChainWitness | An independent observer co-signing external anchor confirmations in KoreChain.Validators |
| Committed root | A MerkleRoot that has been published and anchored on-chain with a resolved anchor_tx_id |
| Compaction-lag waiver | A documented sovereign authorisation permitting an anchor SLO to be exceeded for a stated reason and duration |
| DoubleAnchorReceipt | The atomic pair (DB write, chain anchor) emitted by KoreChain as the fundamental proof unit |
| Evidence envelope | The complete set of machine-verifiable artefacts assembled by the auditor before issuing an opinion |
| ExclusionProof | A mathematical proof that a claimed leaf is absent from a committed Merkle root |
| Findings register | The structured log of all audit findings, classified by severity, with regulatory anchors and management responses |
| ForensicReplayKit | The sovereign CLI tool for reproducing Merkle proofs from raw ledger data |
| HashChainLedger | The SHA-256 forward-chained append-only audit log in PostgreSQL (Fabric.Data) |
| InclusionProof | A Merkle path proving the membership of a specific leaf in a committed root |
| LICK | Layered Institutional Cryptographic Keychain — the sovereign signing framework |
| MerkleRoot | The committed root over a block of sovereign events, computed using HMAC-SHA256 |
| ProofRetentionPolicy | The retention schedule for proof artefacts per asset class, with a sovereign minimum of seven years |
| ProofRevocation | The documented revocation of a previously published proof, stored in PostgreSQL (Fabric.Data) |
| RootCommitSchedule | The cadence (every 15 minutes) at which roots are committed and externally anchored |
| Scope limitation | A component of the evidence envelope that could not be collected or verified, noted in the audit opinion |
| SovereignIntervention | The sovereign mechanism causing immediate operational suspension of the corridor |
| Un-anchored root | A MerkleRoot record whose anchor_tx_id remains null beyond the RootCommitSchedule cadence |

## 17. Regulatory Reference Compendium

### 17.1 ISO 20022 — Asset Tokenisation Messaging

ISO 20022 is the international standard for financial messaging. In the context of the Double Anchor & Proofs track, the relevant ISO 20022 message schemas govern the format of data carried in `corridor_ref`, `persona_ref`, and the evidence metadata fields of DoubleAnchorReceipt and MerkleRoot records. The Sovereign Auditor reviews a sample of proof records to confirm that the ISO 20022 field formats are observed. Non-conformance with ISO 20022 field formats is a Medium finding; it does not affect mathematical proof integrity but does affect regulatory interoperability.

Key provisions relevant to this track:

1. Asset tokenisation messages must carry a unique message identifier traceable to the originating sovereign event.
2. The message sender's legal entity identifier (LEI) must be present in the message header.
3. Timestamps must conform to ISO 8601 extended format with UTC timezone designation.
4. Correction messages must reference the original message identifier.

### 17.2 Basel Committee — Cryptoasset Prudential Treatment

The Basel Committee on Banking Supervision has issued guidance on the prudential treatment of cryptoassets. Assets tokenised on the KoreChain corridor are subject to this framework if the corridor operator is a regulated financial institution. Key provisions of relevance to the Sovereign Auditor:

1. **Group 1 cryptoassets** (those meeting defined criteria for stability and governance) may receive more favourable capital treatment. Proof integrity is a governance criterion; sustained proof failures may cause an asset to be reclassified to Group 2.
2. **Group 2 cryptoassets** are subject to a conservative capital treatment. A ProofRevocation at scale, or a sustained HashChainLedger failure, may require the operator to notify the prudential supervisor.
3. The Basel Committee requires that institutions hold records of all transactions in cryptoassets for a minimum of five years. The sovereign seven-year retention requirement exceeds this minimum.

The Sovereign Auditor assesses whether any findings in the audit period trigger a Basel Committee reporting obligation and includes this assessment in the Board report.

### 17.3 NIST SP 800-107 — Hash Function Security Recommendations

NIST SP 800-107 provides guidance on the security properties required of hash functions used in Federal information systems. The Double Anchor & Proofs track uses HMAC-SHA256 as the Merkle combining function. NIST SP 800-107 requires:

1. SHA-256 provides 256 bits of collision resistance and 256 bits of pre-image resistance under the NIST security strength model.
2. Applications requiring a security strength of 128 bits or greater must use SHA-256 or stronger.
3. Algorithm agility must be supported: the system must be capable of transitioning to a stronger algorithm if SHA-256 is compromised.

The Sovereign Auditor certifies that no hash downgrade has occurred in the audit period by reviewing the algorithm identifier fields in MerkleRoot and DoubleAnchorReceipt records.

### 17.4 RFC 6962 — Certificate Transparency and Merkle Tree Patterns

RFC 6962 defines the Merkle tree structure used in Certificate Transparency logs. The Double Anchor & Proofs track adopts the RFC 6962 binary Merkle tree for InclusionProof and ExclusionProof operations. Key RFC 6962 provisions:

1. **Leaf hash computation.** The leaf hash is computed as `HMAC-SHA256(0x00 || leaf_data)`.
2. **Internal hash computation.** Internal node hashes are computed as `HMAC-SHA256(0x01 || left_hash || right_hash)`.
3. **Inclusion proof structure.** An inclusion proof consists of the leaf hash and the sequence of sibling hashes from leaf to root.
4. **Consistency proof.** A consistency proof demonstrates that a later tree is an extension of an earlier tree.
5. **Sorted Merkle tree for exclusion.** To support ExclusionProof, leaves are sorted by hash value, enabling boundary-based exclusion proofs.

The Sovereign Auditor verifies that the ForensicReplayKit implements the RFC 6962 algorithm exactly, using the correct prefix bytes (0x00 for leaves, 0x01 for internal nodes) and the correct hash combination function.

### 17.5 ISO/IEC 27037 — Digital Evidence Handling

ISO/IEC 27037 provides guidelines for the identification, collection, acquisition, and preservation of digital evidence. All proof artefacts in the evidence envelope are subject to this standard. Key provisions of relevance to the Sovereign Auditor:

1. **Identification.** The auditor identifies all evidence sources before collection begins and documents them in the engagement record.
2. **Collection.** Evidence is collected in a manner that preserves its integrity. Commands that modify evidence records are not used during the collection phase.
3. **Acquisition.** Acquired evidence is immediately hashed and the hash recorded. Any change in the hash after acquisition indicates tampering.
4. **Preservation.** Evidence is stored in a manner that prevents accidental or deliberate modification. Write-protected evidence stores are preferred.
5. **Documentation.** The chain of custody is documented completely, from collection through submission. Any gap in the chain of custody is noted as a scope limitation.

## 18. Worked Example — Audit Engagement End-to-End

### 18.1 Scenario

The Sovereign Auditor conducts a scheduled quarterly audit of the `corridor:production:double-anchor-proofs-q1` corridor for the period 01 January to 31 March. The audit scope covers all eleven proof concepts in scope for the KN-SA-DLT-DAP credential.

### 18.2 Engagement initiation

The auditor opens the engagement:

```bash
korecli double-anchor-proofs audit-engage \
  --corridor corridor:production:double-anchor-proofs-q1 \
  --period-from 2025-01-01T00:00:00Z \
  --period-to 2025-03-31T23:59:59Z \
  --auditor-persona persona:kn:auditor:sovereign:001 \
  --modules korechain,korechain_validators,postgresql_fabric_data \
  --out ./audit/q1-2025/engagement-record.json
```

The engagement record shows `audit_engagement_id: AE-2025-Q1-001`.

### 18.3 Evidence collection

The auditor collects all evidence components and records their SHA-256 hashes. The MerkleRoot collection returns 12,960 records (15-minute cadence over 90 days = 8,640 expected; additional records indicate ad-hoc root commits). The DoubleAnchorReceipt collection returns 2,847,392 records; the auditor selects a stratified sample of 500 records (approximately 0.02%).

### 18.4 Verification and findings

Verification reveals the following:

- 3 MerkleRoot records with `anchor_tx_id IS NULL`, aged 18, 22, and 47 minutes respectively at the time of the audit. The two records aged 18 and 22 minutes are within the same compaction batch and are classified as a single Medium finding (gap 16–30 minutes). The record aged 47 minutes is classified as a High finding (gap 31–60 minutes).
- 1 ProofRevocation record with no downstream notification timestamp. Classified as Medium.
- HashChainLedger: continuous (no broken chain). No finding.
- ForensicReplayKit: all 50 sampled inclusion proof paths verified. No finding.
- RootCommitSchedule: 2 gaps exceeding 15 minutes (18 min and 22 min). Already captured in MerkleRoot finding.
- AuditBundle: 3 consecutive sequence numbers present; no gaps. No finding.
- ProofRetentionPolicy: present for all 4 active asset classes. No finding.

### 18.5 Opinion

The auditor issues a Qualified Opinion. The exceptions are: (a) MerkleRoot anchoring delay — 3 records; and (b) ProofRevocation notification gap — 1 record. Both exceptions are immaterial to the mathematical integrity of the proof chain. The audit opinion is LICK-RSA-4096 signed and submitted to the Board.

### 18.6 Lessons from this example

This example illustrates three important principles:

1. The classification of related findings as a single finding (the 18-minute and 22-minute gaps arising from the same compaction batch) is permissible but must be documented. The auditor must explain the aggregation rationale in the findings register.
2. A Qualified Opinion is not a finding against the auditor; it is the correct opinion where isolated, immaterial exceptions exist. An auditor who issues an Unqualified Opinion in the presence of any High finding has issued an incorrect opinion.
3. The absence of Critical findings does not guarantee an Unqualified Opinion; High findings also preclude an Unqualified Opinion unless they are fully remediated before opinion issuance.


## 19. Concept Interaction Map

### 19.1 DoubleAnchorReceipt and MerkleRoot

A `DoubleAnchorReceipt` is the unit record of a single sovereign event. A `MerkleRoot` is the aggregated commitment over a block of such records. Every DoubleAnchorReceipt that falls within a block must be represented as a leaf in that block's MerkleRoot. The auditor verifies this relationship by confirming that:

1. The count of DoubleAnchorReceipt records in a given 15-minute window matches the count of leaves in the corresponding MerkleRoot block.
2. The leaf hashes in the MerkleRoot block correspond to the HMAC-SHA256 hashes of the DoubleAnchorReceipt payloads.
3. The MerkleRoot's `recorded_at` timestamp falls within 15 minutes of the last DoubleAnchorReceipt in the block.

A discrepancy in item 1 — more receipts than leaves, or more leaves than receipts — is a Critical finding because it indicates either missing receipts or phantom leaf insertion.

### 19.2 MerkleRoot and InclusionProof

An `InclusionProof` is only valid relative to a specific committed `MerkleRoot`. The auditor cross-references every sampled InclusionProof against its claimed root: the root referenced in the proof must exist in the KoreChain.Validators record set, must have a resolved `anchor_tx_id`, and must have been committed before the proof was issued. A proof that references a root that was committed after the proof's `recorded_at` timestamp is invalid.

### 19.3 MerkleRoot and ExclusionProof

An `ExclusionProof` is similarly bound to a specific committed `MerkleRoot`. The proof is valid only if the root referenced is committed and the boundary leaves are genuine leaves in that root (verified by their own InclusionProofs). An ExclusionProof that references an un-anchored root has no sovereign validity.

### 19.4 ProofRevocation and InclusionProof

When an InclusionProof is revoked, the revocation record in PostgreSQL (Fabric.Data) must reference both the original `InclusionProof` record identifier and the `MerkleRoot` against which the proof was issued. The revocation does not invalidate the MerkleRoot itself; it only invalidates the specific proof. The auditor must verify that no downstream system continues to rely on a revoked proof.

### 19.5 AnchorCompactor and AuditBundle

The `AnchorCompactor` produces `AuditBundle` records by aggregating DoubleAnchorReceipt records, MerkleRoot records, and their associated proofs into a signed archive. Each AuditBundle covers a defined time window and carries a monotonically increasing sequence number. The ForensicReplayKit can replay any proof from the raw data within an AuditBundle.

The auditor reviews the AuditBundle production log to confirm that the sequence is unbroken and that each bundle was produced within the 300-second batch compaction SLO. A bundle that was produced outside the SLO without a waiver is a Low finding; a missing bundle is a High finding.

### 19.6 ChainWitness and HashChainLedger

The `ChainWitness` provides external co-signatures on anchor confirmations; the `HashChainLedger` provides the internal forward-chained integrity of the audit log. These two mechanisms operate in parallel: ChainWitness guards against a single operator falsifying anchor confirmations, while the HashChainLedger guards against post-facto modification of the audit log entries. The auditor verifies both independently.

### 19.7 ForensicReplayKit and the complete proof chain

The `ForensicReplayKit` is the auditor's most powerful verification tool because it is the only tool that can reproduce a proof independently from the raw ledger data, without relying on any pre-computed result stored in the production database. The replay procedure ensures that even if the PostgreSQL (Fabric.Data) store were tampered with, the auditor could detect the tampering by comparing the replayed proofs against the on-chain committed roots.

For this reason, the ForensicReplayKit must be used for every Merkle verification in an audit engagement. An auditor who accepts the stored InclusionProof paths from PostgreSQL (Fabric.Data) without replaying them from raw data has not completed the Merkle verification requirement.

## 20. Doctrine on the Bond of Honour

### 20.1 Constitutional basis

The Bond of Honour is the constitutional instrument of the Kore Nation sovereign operating posture. It is not a terms-of-service agreement, a professional code of conduct, or a non-disclosure agreement. It is the absolute personal undertaking of the credential holder to discharge their role with complete integrity, to place sovereign evidence above personal interest, and to escalate any observation that is relevant to Board, regulatory, or judicial proceedings without hesitation.

### 20.2 The Bond in audit practice

At the Sovereign Auditor level, the Bond of Honour has specific operational manifestations:

1. The auditor does not suppress findings because they are inconvenient for the operator or the Board.
2. The auditor does not delay SovereignIntervention to allow the operator time to remediate before the intervention is filed.
3. The auditor does not issue an opinion that is more favourable than the evidence supports.
4. The auditor does not accept any benefit — financial, reputational, or relational — from the operator in exchange for a more favourable opinion.
5. The auditor escalates immediately when they observe another person attempting to supress evidence, falsify records, or interfere with the audit process.

### 20.3 Bond infraction consequences

A Bond infraction at the Sovereign Auditor level is treated as a serious sovereign misconduct event. The consequences include:

1. Immediate suspension of the audit engagement.
2. Referral to the Board of Examiners for a disciplinary hearing.
3. Temporary suspension of the credential pending the hearing outcome.
4. If the infraction is upheld: permanent revocation of the credential and referral to Bond Court for potential further proceedings.

The Sovereign Auditor re-affirms the Bond of Honour at the opening of every audit session, at the annual re-attestation, and at the full renewal examination.

### 20.4 Bond of Honour re-affirmation text

The re-affirmation is recited in the presence of the Registrar or a delegated Lead Faculty member:

> I, [full name and persona handle], re-affirm my Bond of Honour as a holder of the Kore Nation Sovereign Auditor credential. I undertake to conduct every audit engagement with complete integrity, to record every finding that the evidence supports, to escalate every sovereign risk without hesitation, and to place the integrity of the proof infrastructure above all personal considerations. I acknowledge that any departure from this undertaking constitutes a Bond infraction and I accept the sovereign consequences thereof.

The re-affirmation is LICK-signed and recorded on the Bond ledger.


## 21. Regulatory Certification Reference Table

### 21.1 Purpose of the table

The table maps each of the eleven sovereign proof concepts to the regulatory anchor that governs it, the certification requirement that applies, and the audit test procedure the Sovereign Auditor employs to verify compliance. Candidates must be able to recall this mapping in full; the examiner may present a concept and require the candidate to supply the regulatory anchor, the certification requirement, and the audit test procedure without prompting.

### 21.2 Concept-to-regulation matrix

| Concept | Module | Regulatory Anchor | Certification Requirement | Audit Test Procedure |
|---|---|---|---|---|
| DoubleAnchorReceipt | KoreChain | ISO 20022; ISO/IEC 27037 | Every sovereign event recorded as atomic pair: DB write + chain anchor; both fields populated; LICK-signed | Retrieve 500-record stratified sample; verify `db_write_id` and `chain_anchor_tx_id` both non-null; confirm LICK signature resolves to issuing sovereign persona |
| MerkleRoot | KoreChain | RFC 6962; NIST SP 800-107 | Root committed every ≤15 min; `anchor_tx_id` non-null; SHA-256 leaf construction | Retrieve all MerkleRoot records for the audit period; count gaps > 15 min; verify SHA-256 construction on 3 sampled blocks via ForensicReplayKit |
| InclusionProof | KoreChain.Validators | RFC 6962; ISO/IEC 27037 | Merkle path mathematically verified for every sampled leaf; proof metadata complete | Traverse proof path for 50 sampled DoubleAnchorReceipt records via ForensicReplayKit; confirm every path resolves to the committed MerkleRoot |
| ExclusionProof | KoreChain.Validators | RFC 6962; ISO/IEC 27037 | Proof issued only against a committed (anchored) root; metadata complete | Retrieve all ExclusionProof records; verify each references a root with non-null `anchor_tx_id`; confirm `issued_at` > root `anchored_at` |
| ProofRetentionPolicy | KoreChain; PostgreSQL (Fabric.Data) | ISO/IEC 27037; Basel Committee | Policy present for every active asset class; minimum retention ≥ 2,555 days; no expired artefact without a renewal record | Retrieve all ProofRetentionPolicy records; confirm `minimum_retention_days ≥ 2555` for each; identify artefacts with `expiry_date < audit_date` lacking a renewal record |
| ProofRevocation | KoreChain | ISO 20022; ISO/IEC 27037 | Revocation authorised by a persona holding sovereign-revocation authority; reason code documented; downstream notification within 300 s SLO | Retrieve all ProofRevocation records; verify `authorised_by` persona authority; verify `downstream_notified_at` ≤ `revoked_at` + 300 s |
| AnchorCompactor | KoreChain | RFC 6962; NIST SP 800-107 | Epoch state machine terminates in `COMMITTED` or `SKIPPED`; no epoch in `PENDING` or `PARTIAL` beyond 90 s SLO | Retrieve AnchorCompactor epoch log; count epochs not in terminal state; verify any `PARTIAL` or `PENDING` epoch aged > 90 s is recorded as a deficiency |
| ChainWitness | KoreChain.Validators | ISO/IEC 27037; RFC 6962 | Witness count ≥ required quorum for every committed block; witness signatures resolve to active roster; rotation recorded | Retrieve ChainWitness records for all sampled blocks; verify `witness_count ≥ required_quorum`; verify each witness signature resolves to a persona in the active roster at commitment time |
| HashChainLedger | KoreChain; PostgreSQL (Fabric.Data) | NIST SP 800-107; ISO/IEC 27037 | Chain continuity unbroken; each entry's `prev_hash` matches the preceding entry's `record_hash` | Retrieve full HashChainLedger for the audit period; execute ForensicReplayKit hash chain integrity pass; confirm zero broken links |
| RootCommitSchedule | KoreChain | RFC 6962 | Schedule cadence ≤ 15 min; no scheduled slot missed without a recorded `SKIPPED` reason code | Retrieve RootCommitSchedule execution log; confirm every scheduled slot has a MerkleRoot record or a `SKIPPED` record with reason code |
| ForensicReplayKit | KoreChain.Validators | ISO/IEC 27037; NIST SP 800-107 | Kit produces deterministic output for same inputs; all sampled paths verified; replay log retained with audit bundle | Execute `ForensicReplayKit.replay` on 50 sampled DoubleAnchorReceipt records; confirm output matches on-chain committed roots; retain replay log as audit evidence |

### 21.3 Notes on regulatory provisions cited

**ISO 20022 (asset tokenisation messaging).** ISO 20022 governs the structure and semantic content of anchor receipts. A DoubleAnchorReceipt that omits a required ISO 20022 field is non-compliant and constitutes a sovereign finding. ProofRevocation records must likewise conform to the ISO 20022 cancellation message structure where they relate to tokenised asset records.

**Basel Committee (cryptoasset prudential treatment).** The Basel Committee framework governs the capital treatment implications of proof infrastructure failures. A corridor with persistent MerkleRoot anchoring gaps may attract heightened regulatory capital requirements for relying institutions. ProofRetentionPolicy deficiencies are particularly relevant: loss of proof artefacts beyond the retention horizon may preclude a loss-given-default calculation in a dispute.

**NIST SP 800-107 (hash function security recommendations).** NIST SP 800-107 governs the selection and use of hash algorithms. The Kore Nation uses SHA-256 throughout the double-anchor corridor. The auditor verifies that no legacy algorithm (MD5, SHA-1) appears in any proof artefact. A hash algorithm downgrade constitutes a Critical finding regardless of its impact on mathematical correctness.

**RFC 6962 (Certificate Transparency, Merkle tree patterns).** RFC 6962 provides the normative specification for Merkle tree structure. The auditor uses this specification as the reference against which ForensicReplayKit output is interpreted. Any deviation from RFC 6962 leaf-hash or path-hash construction constitutes a structural defect. The auditor must be able to explain the RFC 6962 Merkle tree construction rules from first principles.

**ISO/IEC 27037 (digital evidence handling).** ISO/IEC 27037 governs the chain-of-custody requirements for all proof artefacts from production event through audit bundle submission. The LICK signature on every proof artefact is the sovereign instrument by which ISO/IEC 27037 custody requirements are discharged. Any artefact with a broken or absent LICK signature is a chain-of-custody defect regardless of its mathematical validity.

## 22. Additional Worked Audit Examples

### 22.1 Example — AnchorCompactor epoch state-machine audit

#### 22.1.1 Scenario

During a mid-cycle spot check, the Sovereign Auditor audits the AnchorCompactor module for a 48-hour window. The corridor processes events at approximately 1,200 per minute; the AnchorCompactor groups them into epochs of 500 events. Expected epochs: approximately 3,456. The engineer reports three epochs were left in `PARTIAL` state during a maintenance window on 2025-04-01T03:00:00Z–03:45:00Z.

#### 22.1.2 Evidence collection

```bash
korecli double-anchor-proofs anchor-compactor epoch-log \
  --corridor corridor:production:double-anchor-proofs \
  --from 2025-04-01T00:00:00Z \
  --to 2025-04-02T23:59:59Z \
  --states PENDING,PARTIAL,COMMITTED,SKIPPED,FAILED \
  --out ./audit/spot-2025-04-01/epoch-log.json
```

The result contains 3,454 epoch records. Of these: 3,449 are `COMMITTED`; 3 are `PARTIAL` (sequence numbers 1,024–1,026, aged 47–53 minutes); 2 are `SKIPPED`. Sequence numbers 1,438 and 1,439 are absent.

#### 22.1.3 Findings

1. **PARTIAL epoch state — epochs 1,024–1,026 (High, aggregated).** Three consecutive epochs are in `PARTIAL` state well beyond the 90-second intra-operation SLO. Aggregated as a single High finding because all three share the same maintenance-window root cause. Regulatory anchors: RFC 6962 §2.1; NIST SP 800-107 §4.

2. **Missing sequence numbers 1,438 and 1,439 (High, pending escalation).** Two epoch records are absent from the log. An absent record is treated as a Critical candidate; classified High pending operator investigation, which must be completed within 24 hours. Regulatory anchor: ISO/IEC 27037 §8.3 (evidence completeness).

#### 22.1.4 Opinion issued

Qualified Opinion for the 48-hour window. Block range [1,024–1,026] and epochs at sequence [1,438–1,439] excluded from downstream relying-party certificates pending remediation and supplemental opinion.

#### 22.1.5 Lessons

Aggregation of consecutive `PARTIAL` epochs is appropriate when a common root cause is documented. The auditor must record the aggregation rationale explicitly. Missing sequence numbers are qualitatively distinct from failed epochs: an absent record leaves chain integrity unverifiable and is escalated irrespective of classification.

---

### 22.2 Example — ChainWitness roster audit

#### 22.2.1 Scenario

The Sovereign Auditor reviews ChainWitness records for a 30-day production period (2025-03-01 to 2025-03-31). The corridor requires a minimum quorum of three witnesses per committed MerkleRoot block. A roster rotation on 2025-03-15 replaced two of five witnesses. The auditor must verify: (a) `witness_count ≥ 3` for every block; (b) the rotation is properly recorded; (c) no witness signature references a persona outside the active roster at commitment time.

#### 22.2.2 Evidence collection

```bash
korecli double-anchor-proofs chain-witness list \
  --corridor corridor:production:double-anchor-proofs \
  --from 2025-03-01T00:00:00Z \
  --to 2025-03-31T23:59:59Z \
  --out ./audit/q1-2025/chainwitness-log.json

korecli double-anchor-proofs chain-witness roster-history \
  --corridor corridor:production:double-anchor-proofs \
  --out ./audit/q1-2025/chainwitness-roster-history.json
```

The log contains 2,880 records. The roster history shows: five witnesses from 2025-03-01 to 2025-03-14 23:59:59; three witnesses from 2025-03-15 00:00:00 (quorum exactly met).

#### 22.2.3 Findings

1. **Witness count = 2 for blocks at 2025-03-15T00:00:00Z–00:45:00Z (Critical).** Four blocks were committed immediately after the rotation before the new witnesses completed LICK key registration. Below-quorum is a Critical finding regardless of operational intent. Regulatory anchor: ISO/IEC 27037 §8 (witness integrity).

2. **Departed-persona signature on post-rotation blocks (High).** Three blocks at 2025-03-15T01:00:00Z–01:30:00Z carry a witness signature from `persona:kn:chainwitness:001`, which left the roster at 2025-03-14 23:59:59. A departed-persona signature on a post-rotation block is an evidence integrity defect. Regulatory anchor: ISO/IEC 27037 §7.2.

3. All remaining 2,873 blocks have `witness_count ≥ 3` and all signatures resolve to active roster members. No further findings.

#### 22.2.4 Opinion issued

Qualified Opinion with Critical exception for the four-block sub-quorum window. The four blocks are treated as unattested for downstream relying-party purposes until supplemental attestation is obtained.

#### 22.2.5 Lessons

Roster rotations must be timed to avoid sub-quorum windows. The Sovereign Auditor records the evidence of any gap without prescribing operational procedures. Zero tolerance applies to sub-quorum blocks: even one is a Critical finding irrespective of intent.

---

### 22.3 Example — ExclusionProof audit against a late-anchored root

#### 22.3.1 Scenario

A dispute arises in which a counterparty claims that sovereign event leaf hash `a3f7...b9e2` was excluded from the committed MerkleRoot for block sequence 4,712. The Sovereign Auditor must: (a) verify block 4,712 has a committed root; (b) verify the ExclusionProof mathematically; and (c) determine whether the proof was issued before or after the root was anchored on-chain.

#### 22.3.2 Evidence collection

```bash
korecli double-anchor-proofs merkle-root get \
  --corridor corridor:production:double-anchor-proofs \
  --block-seq 4712 \
  --out ./audit/dispute-4712/merkle-root.json

korecli double-anchor-proofs exclusion-proof get \
  --corridor corridor:production:double-anchor-proofs \
  --leaf-hash a3f7...b9e2 \
  --block-seq 4712 \
  --out ./audit/dispute-4712/exclusion-proof.json

korecli double-anchor-proofs forensic-replay verify-exclusion \
  --corridor corridor:production:double-anchor-proofs \
  --block-seq 4712 \
  --leaf-hash a3f7...b9e2 \
  --root-file ./audit/dispute-4712/merkle-root.json \
  --out ./audit/dispute-4712/exclusion-replay.json
```

Inspection reveals: `anchor_tx_id = NULL` at the time the ExclusionProof was issued. The root was anchored 37 minutes later. The ForensicReplayKit confirms the exclusion proof path is mathematically correct but flags the temporal ordering defect.

#### 22.3.3 Findings

1. **ExclusionProof issued against an unanchored root (High).** The proof was issued before the root attained sovereign finality. Doctrine requires exclusion proofs to reference only committed (on-chain anchored) roots. The mathematical correctness of the proof is noted as a mitigating factor but does not resolve the finding. Regulatory anchors: RFC 6962 §3; ISO/IEC 27037 §9.1.

#### 22.3.4 Expert statement issued

The auditor issues an expert statement (dispute engagement, not full audit opinion) noting: (a) the ExclusionProof is mathematically valid as of issuance; (b) it was issued against an unanchored root and therefore lacked sovereign finality at that time; (c) the subsequent root anchoring means the proof is recoverable as valid, but the temporal ordering defect is a matter of record. The expert statement is LICK-RSA-4096 signed and filed with the dispute record.

#### 22.3.5 Lessons

Mathematical correctness and sovereign validity are distinct properties. A proof may satisfy RFC 6962 path construction but fail the temporal ordering requirement. The auditor must always compare `issued_at` on an ExclusionProof with the `anchored_at` timestamp on the referenced root. An exclusion proof issued before anchoring is a High finding regardless of subsequent anchoring events.

## 23. Glossary Addendum

The following terms supplement the main glossary in §16. They are introduced in §§21–22 and are examinable.

**Aggregation (of findings).** The practice of recording multiple related deficiencies as a single finding in the findings register, where all deficiencies share a demonstrably common root cause, are contiguous in time or sequence, and are collectively material to the same sovereign pillar. The aggregate finding carries the highest severity of its constituent deficiencies. Aggregation must be explicitly justified; individual sub-findings must appear as entries under the aggregate.

**Asset-class retention schedule.** A ProofRetentionPolicy specification for a particular asset class defining the minimum retention period for all associated proof artefacts. The sovereign minimum is 2,555 days (7 years) for all classes; individual asset classes may carry longer requirements where the underlying regulatory regime demands it.

**Block sequence number.** A monotonically increasing integer assigned to each block of sovereign events grouped by the AnchorCompactor. Block sequence numbers are the primary key for MerkleRoot records and the shared reference key in ChainWitness, InclusionProof, and ExclusionProof records.

**Committed state (AnchorCompactor).** The terminal success state of an AnchorCompactor epoch, indicating that the block has been grouped, the MerkleRoot constructed, and the root anchored on-chain with a non-null `anchor_tx_id`. An epoch that does not reach `COMMITTED` or `SKIPPED` within the intra-operation SLO of 90 seconds is a deficiency.

**Compaction epoch.** The unit of AnchorCompactor processing: a discrete grouping of sovereign events into a block, followed by MerkleRoot construction and on-chain anchoring. Each epoch progresses through the state machine: `PENDING` → `PARTIAL` → `COMMITTED` (or `SKIPPED` / `FAILED`).

**Departed persona.** A sovereign persona removed from an active roster whose key material or signatures may still appear in historical records. Signatures by a departed persona on records committed after the departure time are evidence integrity defects classified as High findings.

**Dispute engagement.** An audit engagement conducted in response to a specific dispute rather than on a scheduled periodic basis. The product of a dispute engagement is an expert statement, not a full audit opinion. The Sovereign Auditor's Bond of Honour obligations apply equally to dispute engagements.

**Exclusion proof temporal ordering.** The requirement that an ExclusionProof is issued only after the MerkleRoot it references has been anchored on-chain (`anchor_tx_id` non-null). A proof issued against an unanchored root lacks sovereign finality and constitutes a High finding, even if the proof path is mathematically correct.

**Expert statement.** A formal written opinion issued by the Sovereign Auditor in a dispute engagement, addressing specific questions posed by the dispute resolution authority. It is LICK-RSA-4096 signed and is admissible as sovereign evidence. It is scoped to a specific question rather than covering a full audit period.

**Forensic replay determinism.** The property of the ForensicReplayKit by which the same inputs always produce the same output. Determinism is required for Kit output to be admissible as sovereign evidence; any non-deterministic behaviour is a Critical finding against the corridor infrastructure.

**Gap (RootCommitSchedule).** A scheduled slot in the RootCommitSchedule for which no MerkleRoot record or `SKIPPED` record exists. Gaps are High findings unless they fall within a pre-recorded maintenance window.

**Hash chain integrity pass.** The result of a ForensicReplayKit traversal of the full HashChainLedger for an audit period, confirming every `prev_hash` field matches the preceding entry's `record_hash` with zero broken links. A hash chain integrity pass is a required deliverable in every standard audit engagement.

**Maintenance window.** A pre-recorded period during which the corridor is permitted to operate in a degraded state (including `PARTIAL` or `SKIPPED` AnchorCompactor epochs) without those states constituting deficiencies, provided the window was recorded on the RootCommitSchedule in advance. A maintenance window does not retrospectively excuse sub-quorum ChainWitness blocks or ExclusionProofs issued against unanchored roots.

**Missing sequence number.** A gap in the AnchorCompactor epoch sequence number series, indicating an epoch record that should exist but has no entry. Missing sequence numbers are escalated for operator investigation within 24 hours and are treated as potential Critical findings regardless of interim classification.

**Prudential consequence.** A regulatory capital or supervisory action triggered by a persistent or severe proof infrastructure deficiency, relevant under the Basel Committee cryptoasset prudential framework. Critical findings in the double-anchor corridor must be assessed for prudential consequences and noted explicitly in the audit opinion.

**Quorum (ChainWitness).** The minimum number of witnesses required to attest a committed MerkleRoot block, specified in the corridor configuration. A block with fewer witnesses than the required quorum carries a Critical finding regardless of the mathematical correctness of the proof.

**Replay log.** The output file generated by a ForensicReplayKit execution, recording input parameters, intermediate hash computations, and the final verification result. The replay log must be retained as part of the audit bundle for the same retention period as the block it covers.

**Roster history.** The record of all ChainWitness roster changes (additions, removals, rotations) with the effective timestamp of each change. The auditor uses the roster history to verify that every witness signature on a committed block was made by a persona in the active roster at commitment time.

**Skipped state (AnchorCompactor).** The terminal state of an AnchorCompactor epoch that was not processed because the corridor was in a pre-recorded maintenance window or because the block contained zero events. A `SKIPPED` epoch must carry a reason code; absence of a reason code is a Medium finding.

**Stratified sample.** A sampling method in which the audit population is divided into strata (by asset class, time period, or event type) and a proportional selection is drawn from each stratum. The standard sample size for DoubleAnchorReceipt verification is 500 records for a population exceeding 100,000.

**Sub-quorum block.** A committed MerkleRoot block for which the ChainWitness count is below the corridor-defined quorum. Sub-quorum blocks are Critical findings and must be reported to the Board within 4 hours of discovery.

**Temporal ordering defect.** Any deficiency in which an artefact was issued, recorded, or anchored in a sequence that violates sovereign doctrine. Common examples: ExclusionProof issued before root anchoring; ProofRevocation downstream notification sent after the 300-second SLO; MerkleRoot anchoring delayed beyond the 15-minute cadence.

**Unattested block.** A committed MerkleRoot block excluded from downstream relying-party certificates because of one or more Critical witness findings, pending supplemental attestation or a remediated re-anchor.

---

*End of Handbook — KoreChain-DLT Double Anchor & Proofs Sovereign Auditor (KN-SA-DLT-DAP)*

## 24. Examination Preparation and Self-Assessment

### 24.1 Examination format summary

The closed-book final examination (`KN-SA-DLT-DAP-EXAM`) carries 200 marks distributed across four sections. The pass mark is 75% (150/200); the distinction mark is 90% (180/200). The examination is three hours in duration and is LICK-RSA-4096 signed by the candidate at submission.

| Section | Format | Marks | Weight |
|---|---|---|---|
| A — Short answer | 20 questions × 3 marks each | 60 | 30% |
| B — Scenario analysis | 3 scenarios × variable marks | 70 | 35% |
| C — Artefact inspection | 3 artefacts × 10 marks each | 30 | 15% |
| D — Essay | 1 question × 40 marks | 40 | 20% |
| **Total** | | **200** | **100%** |

### 24.2 Concept coverage map

Every concept in the double-anchor corridor is examinable in all four sections. The table below shows the minimum examination coverage expected per concept.

| Concept | Section A | Section B | Section C | Section D |
|---|---|---|---|---|
| DoubleAnchorReceipt | 1–2 questions | 1 scenario appearance | Possible artefact | Possible essay angle |
| MerkleRoot | 1–2 questions | 1 scenario appearance | Possible artefact | Likely essay angle |
| InclusionProof | 1 question | 1 scenario appearance | Possible artefact | Possible essay angle |
| ExclusionProof | 1 question | 1 scenario appearance | — | Possible essay angle |
| ProofRetentionPolicy | 1 question | 1 scenario appearance | Possible artefact | Likely essay angle |
| ProofRevocation | 1 question | 1 scenario appearance | — | Possible essay angle |
| AnchorCompactor | 1 question | 1 scenario appearance | Possible artefact | — |
| ChainWitness | 1 question | 1 scenario appearance | — | Possible essay angle |
| HashChainLedger | 1 question | 1 scenario appearance | — | — |
| RootCommitSchedule | 1 question | 1 scenario appearance | — | — |
| ForensicReplayKit | 1 question | Appears in most scenarios | Possible artefact | Likely essay angle |

### 24.3 Regulatory anchor recall requirements

The Sovereign Auditor tier requires regulatory anchors to be recalled without prompting. Candidates must memorise the five anchors and their scope:

1. **ISO 20022** — governs anchor receipt structure and tokenised asset message format.
2. **Basel Committee** — governs prudential capital implications of proof failures and retention gaps.
3. **NIST SP 800-107** — governs hash algorithm selection; mandates SHA-256; prohibits MD5 and SHA-1.
4. **RFC 6962** — governs Merkle tree structure; mandates leaf-hash prefix; specifies path-hash concatenation order.
5. **ISO/IEC 27037** — governs chain of custody; mandates LICK signature on every artefact; governs witness integrity.

In examination, the candidate must be able to identify which regulatory anchor applies to a given finding and cite the relevant provision.

### 24.4 Sovereign constants to recall

The following numerical constants appear throughout the examination and must be recalled without reference:

| Constant | Value |
|---|---|
| Intra-operation SLO | 90 seconds |
| Inter-module SLO | 300 seconds |
| RootCommitSchedule cadence | 15 minutes |
| Minimum proof retention | 7 years (2,555 days) |
| Board escalation window (Critical) | 4 hours |
| Operator investigation window (missing sequence) | 24 hours |
| Standard DoubleAnchorReceipt sample size | 500 records |
| Standard InclusionProof sample size | 50 paths |
| LICK HMAC algorithm | HMAC-SHA256 |
| LICK signature algorithm | RSA-4096 |
| Pass mark | 75% (150/200) |
| Distinction mark | 90% (180/200) |

### 24.5 Pre-examination self-assessment checklist

Candidates should verify mastery of each item before sitting the examination.

**Doctrinal foundations**

- [ ] The candidate can define all eleven sovereign proof concepts from memory, including the module that owns each.
- [ ] The candidate can explain the five sovereign pillars and map each concept to the pillar it supports.
- [ ] The candidate can articulate the five regulatory anchors, cite the relevant provision for a given deficiency, and explain why deviation constitutes a sovereign finding.
- [ ] The candidate can state all sovereign constants in §24.4 from memory.

**Deficiency classification**

- [ ] The candidate can correctly classify a deficiency as Critical, High, Medium, or Low given a described scenario.
- [ ] The candidate can identify when aggregation of findings is appropriate and can articulate the aggregation rationale.
- [ ] The candidate can explain the difference between a broken HashChainLedger and a missing AnchorCompactor sequence number, and why the latter may be more severe.

**Opinion issuance**

- [ ] The candidate can determine the correct opinion type (Unqualified, Qualified, Adverse, Scope Limitation) given a findings register.
- [ ] The candidate understands that any Critical finding prevents an Unqualified Opinion and that a Qualified Opinion is issued when Critical or High findings are present but isolated and immaterial to corridor integrity.
- [ ] The candidate can draft an expert statement for a dispute engagement, distinguishing it from a full audit opinion.

**Regulatory reasoning**

- [ ] The candidate can explain the Basel Committee prudential consequence of a persistent MerkleRoot anchoring gap.
- [ ] The candidate can explain why ISO/IEC 27037 requires a LICK signature on every proof artefact and what a missing signature implies for chain of custody.
- [ ] The candidate can recite the RFC 6962 Merkle tree leaf-hash and path-hash construction rules from first principles.
- [ ] The candidate can explain what NIST SP 800-107 requires regarding hash algorithm downgrade and why a downgrade is always a Critical finding.

**Practical skills**

- [ ] The candidate can construct and interpret the commands in §§18, 22 to collect evidence for each of the three worked audit scenarios.
- [ ] The candidate can interpret ForensicReplayKit output and identify a temporal ordering defect.
- [ ] The candidate can verify a ChainWitness roster against a roster history and identify a departed-persona signature defect.
- [ ] The candidate can verify an AnchorCompactor epoch log for PARTIAL/PENDING epochs and missing sequence numbers.

### 24.6 Recommended examination strategy

Candidates are advised to allocate examination time as follows:

1. **Section A (60 marks, 30%).** Attempt all twenty questions. If uncertain, write the best available answer and mark for review. Do not leave blanks: a partial answer may receive partial credit; a blank cannot. Allocate 30 minutes.

2. **Section B (70 marks, 35%).** Read all three scenarios before answering any. Identify which concepts are implicated in each scenario. Structure the response around: (a) findings identified; (b) severity classification; (c) regulatory anchor; (d) escalation action; (e) opinion or expert statement. Allocate 60 minutes.

3. **Section C (30 marks, 15%).** For each artefact, read the JSON or log extract carefully before writing. Identify all fields present and absent. Classify any deficiency before writing the narrative. Allocate 30 minutes.

4. **Section D (40 marks, 20%).** Read the essay question twice. Plan the response before writing. A well-structured plan with clear headings is valued above dense prose. The essay requires synthesis across multiple concepts and regulatory anchors; a response that addresses only one concept will not achieve a distinction. Allocate 30 minutes for planning and writing; reserve 10 minutes for review.

5. **Review (10 minutes).** Review all sections for completeness. Verify that the LICK submission signature is applied before final submission.

