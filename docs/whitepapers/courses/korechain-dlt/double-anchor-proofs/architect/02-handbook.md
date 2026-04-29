# KoreChain-DLT — Double Anchor & Proofs — Architect (KN-X-DLT-DAP) — Student Handbook

## 1. Abstract

This student handbook is the sovereign institutional textbook for the KoreChain-DLT Double Anchor & Proofs Architect credential (`KN-X-DLT-DAP`, reference `KN-CM-DLT-DAP-X-001`). It is authored from the production codebase and sovereign operating doctrine of the Kore Nation and carries candidates from prerequisite literacy to doctrinal and practical competence at the Architect tier. The Architect tier is the fourth level in the credential ladder for this track and is distinguished from lower tiers by its expectation that the holder can design, evaluate, and defend entire proof-infrastructure architectures, not merely operate within them.

The handbook covers the three anchor modules — KoreChain, KoreChain.Validators, and PostgreSQL (Fabric.Data) — and the sovereign doctrine that binds them into a coherent double-anchor proof subsystem. Every concept is anchored to a named subsystem; every architectural claim is referenced to production code or a sovereign standard. The handbook functions simultaneously as the examiner's marking reference and the candidate's study text throughout the eighteen-week programme.

The handbook belongs to the six-artefact credential pack: `01-syllabus.md`, `02-handbook.md` (this document), `03-lab-runbook.md`, `04-mock-exam.md`, `05-case-scenarios.md`, and `06-instructor-guide.md`. All six artefacts are read together; the handbook is the primary conceptual reference.

The handbook adopts sovereign institutional prose: third-person, formal present tense, British English. Commands appear in fenced code blocks; state machines, role matrices, capacity tables, and failure-mode analyses appear as structured tables; doctrinal statements appear as numbered lists. Architecture Decision Records (ADRs) are presented in the canonical four-field format: context, options considered, decision, consequences.

Candidates at the Architect tier are expected to move beyond procedural familiarity. They are expected to explain why the system is designed as it is, evaluate alternative topologies against sovereign constraints, identify compliance gaps in proposed designs, and produce ratifiable artefacts that the Board of Examiners and sovereign regulators can inspect and validate. An Architect who cannot explain the rationale for a design decision in continuous formal prose at examination standard has not achieved the credential threshold.

The eleven track concepts examined in this credential are: `DoubleAnchorReceipt`, `MerkleRoot`, `InclusionProof`, `ExclusionProof`, `ProofRetentionPolicy`, `ProofRevocation`, `AnchorCompactor`, `ChainWitness`, `HashChainLedger`, `RootCommitSchedule`, and `ForensicReplayKit`. Every architectural claim in this handbook traces to one or more of these concepts and to at least one of the five regulatory anchors: ISO 20022, Basel Committee, NIST SP 800-107, RFC 6962, and ISO/IEC 27037.

The LICK specification mandates HMAC-SHA256 for envelope-level signing and RSA-4096 for transaction-level non-repudiation. The sovereign SLOs are: 90 seconds for individual anchor writes (write-path SLO) and 300 seconds for batch compaction cycles (compaction SLO). The canonical `RootCommitSchedule` interval is 15 minutes. The minimum proof retention period under sovereign doctrine is seven years. These constants are not negotiable and are tested in every examination section.

The credential requires candidates to demonstrate mastery of capacity planning, DR design, cross-module integration architecture, and the preparation of ratifiable ADRs. Laboratory exercises require configuration of all three modules in a sandbox corridor; the mock examination assesses conceptual and analytical depth across four sections; the case-scenario collection presents live architectural defence scenarios drawn from the Kore Nation's operating experience. Faculty calibrate their marking against this handbook's doctrine as the primary marking reference.

---

## 2. Sovereign Pillars

1. Atomic double-anchor — DB write and chain anchor as one receipt.
2. Merkle root construction and witness retention.
3. Inclusion/exclusion proof production and verification.
4. Proof retention, rotation, and revocation.
5. Evidence must survive Board, regulator, and sovereign-auditor scrutiny.
6. Audit-chain integrity under institutional review.

These six pillars are not aspirational statements. They are operational constraints that shape every design decision covered in this handbook. An Architect candidate who cannot articulate how a proposed design element satisfies at least one pillar — and does not violate any other — has not understood the design. Each pillar maps to at least two of the eleven track concepts; the complete mapping is provided in the compliance obligations table in Section 7. The pillars are listed in examination responses by ordinal number and name; partial citation (number without name, or name without context) is penalised in marking.

---

## 3. Doctrinal Context

### 3.1 Why the handbook is authored

The Kore Nation operates the Double Anchor & Proofs corridor as a sovereign instrument. It is not a commercial product, not an experimental service, and not a best-efforts platform. It is a fiduciary instrument of sovereign settlement: the mechanism by which the Kore Nation makes its on-chain and off-chain state mutually provable under any inspection regime.

The sovereign posture requires that architects understand, doctrinally, what they design when they design for this corridor. An architect who chooses a binary Merkle tree because it is the default must be able to defend that choice against a Basel Committee auditor's challenge. An architect who specifies a `ChainWitness` quorum of three must be able to explain how three witnesses satisfies the sovereign non-repudiation requirement without creating an operational single-point-of-failure risk. An architect who designs a proof retention policy of seven years must be able to trace that choice to the relevant regulatory anchor.

This handbook inculcates that doctrinal understanding. Faculty calibrate their rubric against it; the Board of Examiners marks candidates against it; and sovereign regulators observe its fidelity to the production codebase. No deviation from the handbook's doctrine is acceptable in examination, in architecture review, or in production. The handbook is not a guide to the system; it is the authoritative statement of what the system is and why.

The Architect tier is the first credential tier from which graduates are admitted to the Sovereign Proof Review Panel. This admission status creates obligations beyond examination performance: Architect-tier graduates are expected to participate in live corridor design reviews, contribute to ADR ratification, and serve as second-opinion signatories for production proof infrastructure. The handbook prepares graduates for these obligations by treating design reasoning as an examinable skill equal in weight to factual recall.

### 3.2 The Double Anchor & Proofs track in the sovereign architecture

The Double Anchor & Proofs track executes the sovereign mandate: anchor sovereign state to two independent ledgers and prove inclusion. This mandate has three operational components.

The first component is the double anchor itself. Every sovereign event that passes through this corridor is written to two independent ledgers simultaneously: the PostgreSQL Fabric.Data store (the database anchor) and the KoreChain distributed ledger (the chain anchor). These two writes are bound into a single `DoubleAnchorReceipt`, emitted atomically. The atomicity is enforced at the architectural level — either both writes succeed and the receipt is emitted, or neither write is committed and the operation is rolled back under a documented exception protocol.

The second component is proof production. Given any historical event, the corridor can produce an `InclusionProof` (a Merkle path demonstrating that the event leaf is present in a committed `MerkleRoot`) or an `ExclusionProof` (a Merkle proof demonstrating that a claimed event is not present in a committed root). Both proof types are anchored; both are produced programmatically from the `HashChainLedger` via the `ForensicReplayKit` if required.

The third component is proof governance. Proofs are governed under a `ProofRetentionPolicy` that specifies retention schedules by asset class, with a sovereign minimum of seven years. Proofs that are superseded, incorrect, or subject to a legal hold are governed under `ProofRevocation`, which does not destroy the original proof but appends a signed revocation record to the chain.

Together, these three components create a sovereign evidence posture that satisfies all five regulatory anchors of this track and survives Board, regulator, and sovereign-auditor scrutiny. The Architect role is to design proof infrastructure that honours all three components under all anticipated load conditions, failure modes, and regulatory inspection scenarios.

The track does not exist in isolation. It receives events from upstream settlement corridors and from the Kore Nation's asset tokenisation pipeline. The Architect must understand the event schema contract between the upstream corridors and the double-anchor track, and must design the intake API to validate conformance to that contract at the boundary. Events that fail contract validation must be rejected at the intake layer with a signed rejection receipt; they must never silently drop.

### 3.3 Failure modes guarded against

The handbook is structured in part defensively — organised around the failure modes the Kore Nation guards against in this track. An Architect candidate must understand not only how the system works in its nominal path but also what the design protects against.

**Failure mode: DoubleAnchorReceipt non-atomicity.** If the DB write and chain anchor are not bound atomically, a partial write leaves the system in a state where one ledger has a record and the other does not. This creates an irreconcilable evidence gap. The guard is transactional framing: both writes proceed within the same sovereign transaction context; if either fails, both are rolled back and a failure receipt is anchored.

**Failure mode: MerkleRoot gap in the witness chain.** If `MerkleRoot` records are written without a corresponding `anchor_tx_id`, the roots are not independently verifiable. The guard is the `RootCommitSchedule`: roots are committed and externally anchored on a strict 15-minute cadence. Any root that reaches the `anchor_pending=true` state past its SLO window triggers an automatic compaction escalation.

**Failure mode: InclusionProof non-reproducibility.** If the raw leaf data is not retained, the `ForensicReplayKit` cannot re-derive an `InclusionProof` from first principles. The guard is the `HashChainLedger`: every leaf is retained with its position, hash, and parent root reference for a minimum of seven years.

**Failure mode: ExclusionProof false positive.** If the Merkle tree implementation does not use second-preimage-resistant construction, an adversary may be able to produce a spurious inclusion claim. The guard is NIST SP 800-107 compliance: the implementation mandates SHA-256 for all leaf and node hashing, with domain-separation prefixes on leaf versus internal nodes.

**Failure mode: ChainWitness quorum failure.** If too few witnesses are available to co-sign an external anchor confirmation, the confirmation is unwitnessed and cannot satisfy the sovereign non-repudiation requirement. The guard is quorum design: the architecture mandates a minimum of N witnesses with a threshold of M (M less than N), so that the loss of any (N minus M) witnesses does not prevent confirmation.

**Failure mode: ProofRevocation without chain continuity.** If a proof is simply deleted rather than revoked via the `ProofRevocation` protocol, the evidence chain is broken. The guard is architectural: the `ProofRevocation` surface does not expose a DELETE verb. Revocation appends a signed record; the original proof record is immutable.

**Failure mode: AnchorCompactor over-accumulation.** If the `AnchorCompactor` falls behind its schedule, the audit bundle backlog grows without bound, eventually causing write stalls. The guard is capacity planning: the handbook specifies compactor throughput thresholds and the conditions under which a second compactor instance must be provisioned.

**Failure mode: HashChainLedger tamper without detection.** If a row in the `HashChainLedger` is altered without triggering a chain integrity failure, the tamper is undetectable. The guard is the SHA-256 forward-chaining construction: each row hash incorporates the hash of the preceding row, so any alteration causes all subsequent hashes to fail verification during the periodic integrity check.

**Failure mode: ProofRetentionPolicy enforcement failure.** If the retention schedule is not enforced, records may be purged before the regulatory minimum, creating a forensic gap. The guard is separation of duties: the `AnchorCompactor` in KoreChain cannot compact records without explicit clearance from `KoreChain.Validators`, which holds and enforces the `ProofRetentionPolicy`.

**Failure mode: KoreChain and KoreChain.Validators co-location.** If the two modules are co-located on the same infrastructure or administered by the same personnel, the independence of the validation layer is compromised. The guard is the architectural co-location prohibition, which is an invariant documented in the topology ADR and verified at infrastructure provision time.

### 3.4 Regulatory posture

The track is anchored to the following sovereign standards. Each standard imposes specific architectural obligations, which are enumerated in full in Section 7.

1. **ISO 20022 — asset tokenisation messaging.** Governs the messaging formats and lifecycle obligations for asset tokenisation events. All events processed by this corridor must conform to ISO 20022 message schemas at the envelope level. The `DoubleAnchorReceipt` must carry ISO 20022-conformant message identifiers.

2. **Basel Committee — cryptoasset prudential treatment.** Governs risk and capital treatment of cryptoassets. Prudential inspectors must be able to verify the chain of custody for every anchored event. The `AuditBundleEnvelope` is designed to satisfy this requirement. Elevated quorum is required for all Basel Committee-classified corridors.

3. **NIST SP 800-107 (hash function security recommendations).** Governs the selection and parameterisation of cryptographic hash functions. SHA-256 with domain separation is the sole permissible Merkle hash function under this standard.

4. **RFC 6962 (Certificate Transparency, Merkle tree patterns).** Defines the structure and verification semantics of Merkle tree inclusion and consistency proofs. The `InclusionProof` and `ExclusionProof` structures must be compatible with RFC 6962 verification semantics.

5. **ISO/IEC 27037 (digital evidence handling).** Governs identification, collection, acquisition, and preservation of digital evidence. The `WitnessLedger` design and `AuditBundleEnvelope` publication process must satisfy the chain-of-custody requirements of this standard.

Compliance with these five anchors is not optional and is not conditional on throughput or cost. An architecture design that satisfies four of the five anchors is non-compliant. A design that achieves compliance with all five is the baseline; excellence is demonstrated by designs that achieve compliance at lower cost or higher throughput than the reference architecture.

### 3.5 Bond of Honour and the sovereign operating discipline

Every operation on this corridor is conducted under the Bond of Honour. The Bond is not a ceremonial statement; it is a sovereign operating constraint with legal standing within the Kore Nation's governance framework. An Architect operating under the Bond:

1. Does not release evidence that has not been verified against the anchor chain.
2. Does not sign an Architecture Decision Record that they cannot defend in a viva.
3. Does not certify a design as compliant with a regulatory anchor unless they have personally verified the mapping.
4. Does not suppress a failure mode from a design review because it is inconvenient or politically sensitive.
5. Escalates immediately to the Board of Examiners any finding that the Bond has been broken, whether by themselves or by another.
6. Does not co-locate `KoreChain` and `KoreChain.Validators` on shared infrastructure regardless of cost pressure.
7. Does not reduce the `RootCommitSchedule` interval beyond the sovereign canonical without a Board-ratified ADR.
8. Does not certify a `ProofRetentionPolicy` at less than seven years for any Basel Committee-classified asset class.

These obligations are not distinct from the architectural role; they are constitutive of it. A design produced in violation of the Bond is not a sovereign design. It is a liability.

### 3.6 Scalability and sovereign continuity doctrine

The sovereign continuity doctrine states that proof infrastructure must remain operationally capable throughout scaling events: throughput increases, new corridor admissions, regulatory reclassifications, and hardware lifecycle events. An Architect who designs a proof infrastructure that operates correctly at baseline throughput but fails to specify scale triggers, horizontal scaling paths, or degraded-mode protocols has produced an incomplete design.

The canonical scalability posture for this track is: design for three times the projected peak throughput at baseline; specify automated scale triggers at two times the baseline; and document the manual escalation path for throughput events that exceed the automated trigger ceiling. Capacity planning models are provided in Section 5.4 of this handbook. Every capacity planning model is referenced to a specific ADR that documents the design rationale for the baseline configuration.

Sovereign continuity further requires that every corridor has a documented degraded-mode protocol: a set of operating procedures and configuration changes that can be activated within 15 minutes to sustain the corridor's evidence production capability at reduced throughput while full capacity is being restored. A corridor without a documented degraded-mode protocol is not production-ready under sovereign doctrine.

### 3.7 Architecture Decision Record governance doctrine

Every significant design decision in the proof infrastructure must be documented as an Architecture Decision Record in the canonical four-field format: context, options considered, decision, consequences. The ADR is the primary artefact by which the Board of Examiners assesses an Architect's design rationale. An ADR that lacks any of the four fields is not ratifiable and must be returned for revision before the design it governs may proceed.

The ADR Registry is the sovereign repository for all ADRs. ADRs progress through the following states: DRAFT (under authorship), PENDING_RATIFICATION (submitted for review), RATIFIED (approved by Lead Faculty or Architect of Record), SUPERSEDED (replaced by a successor ADR), and REJECTED (declined at review). The Lead Faculty may ratify ADRs within the programme scope; the Board of Examiners ratifies ADRs with cross-corridor or regulatory implications. An Architect is required to maintain their ADR corpus in RATIFIED or PENDING_RATIFICATION status at all times; a corpus with unresolved DRAFT ADRs is a design debt.

---

## 4. Module Deep-Dives

### 4.1 KoreChain

#### 4.1.1 Purpose and charter

`KoreChain` is the distributed ledger module within the Double Anchor & Proofs track. Its charter is to receive, validate, and permanently anchor sovereign events emitted by the corridor, thereby making those events independently verifiable by any party with read access to the ledger. Within the track, `KoreChain` is the chain side of the double anchor: it holds the `DoubleAnchorReceipt` anchor references, commits `MerkleRoot` records on the `RootCommitSchedule`, and maintains the `AuditBundleEnvelope` structures that satisfy Basel Committee scrutiny.

`KoreChain` operating posture: every event write is LICK-signed using HMAC-SHA256 at the envelope level and RSA-4096 at the transaction signature level. Every anchor operation completes within the sovereign SLO of 90 seconds for individual writes and 300 seconds for batch compactions. Any anchor that has not resolved within its SLO window is escalated via the `AnchorCompactor` to a remediation queue.

At the Architect tier, the candidate must understand not merely what `KoreChain` does but why it is designed as it is. The design choices covered in this section — the transaction signature algorithm, the SLO window sizing, the compaction interval, the anchor reference schema — each have a sovereign or regulatory rationale that the Architect must articulate and defend.

#### 4.1.2 Subsystems and named components

- **`DoubleAnchorReceipt`.** The primary output artefact of the double-anchor operation. A signed record binding the database write identifier and the chain anchor transaction reference, emitted atomically upon successful completion of both writes.
- **`MerkleRoot`.** The committed root over a block of sovereign events. Roots are committed on the `RootCommitSchedule` cadence (every 15 minutes under the sovereign operating norm) and anchored to `KoreChain`.
- **`ExclusionProof`.** The proof that a claimed leaf is not present in a committed root. Uses the RFC 6962 non-inclusion proof construction over a sorted Merkle tree.
- **`AnchorCompactor`.** The periodic compaction service that resolves `anchor_pending=true` records, assembles compacted bundles, and submits them to the chain in a single anchored batch transaction.
- **`RootCommitSchedule`.** The cadence configuration that governs when roots are committed and externally anchored. The sovereign norm is a 15-minute interval; deviation requires a documented waiver and Board ADR ratification.
- **`AuditBundleEnvelope`.** The signed audit bundle structure containing proof metadata, scope declarations, and the cryptographic binding that satisfies Basel Committee chain-of-custody requirements.
- **`ForensicReplayKit`.** The tooling that reproduces any historical proof from raw ledger data, without relying on cached or pre-computed proof structures. Invocable independently of the live corridor; mandated throughput approximately 200 events per second.

#### 4.1.3 Canonical data model

All fields are retained for a minimum of seven years under sovereign doctrine. No field marked as immutable may be altered after the initial write; attempts to do so are rejected at the API layer with HTTP 403 and a Sentinel `CASE_OPEN`.

| Field                | Type          | Meaning                                              | Sovereign constraint        |
|----------------------|---------------|------------------------------------------------------|-----------------------------|
| `korechain_id`       | UUIDv4 PK     | Primary identifier for the anchor record             | Immutable after write       |
| `corridor_ref`       | varchar(64)   | Corridor or routing reference                        | Must match entitlement      |
| `persona_ref`        | varchar(128)  | Responsible persona handle                           | LICK-verified at admission  |
| `state_code`         | smallint      | Canonical state ordinal (0=REJECTED, 1=ACCEPTED)     | Monotonically advancing     |
| `evidence_ref`       | varchar(256)  | Signed artefact or witness record pointer            | Verifiable against chain    |
| `anchor_tx_id`       | varchar(128)  | KoreChain anchor transaction reference               | Null only while pending     |
| `anchor_pending`     | boolean       | True if anchor SLO not yet met                       | Cleared by compactor        |
| `merkle_root_ref`    | varchar(128)  | Reference to the MerkleRoot that covers this record  | Set at root commit time     |
| `proof_bundle_ref`   | varchar(256)  | Reference to the enclosing AuditBundleEnvelope       | Set at compaction time      |
| `lick_signature`     | text          | HMAC-SHA256 envelope signature                       | Verified at admission       |
| `rsa_signature`      | text          | RSA-4096 transaction signature                       | Verified at chain write     |
| `recorded_at`        | timestamptz   | Timestamp of capture or state change                 | UTC; NTP-synchronised       |
| `anchor_resolved_at` | timestamptz   | Timestamp of anchor SLO resolution                   | Null while pending          |
| `retention_class`    | varchar(32)   | Asset class governing retention schedule             | Drives ProofRetentionPolicy |

#### 4.1.4 Sovereign API surfaces

All endpoints require a valid LICK-signed `Authorization` header and an `X-Kore-Corridor` header matching the caller's entitlement scope. Requests lacking either header are refused with HTTP 401 and a Sentinel `CASE_OPEN`. Rate limiting on proof-production endpoints is enforced at the entitlement level.

```
GET  /v1/double-anchor-proofs/korechain/status
GET  /v1/double-anchor-proofs/korechain/evidence/{id}
GET  /v1/double-anchor-proofs/korechain/root/{root_ref}
GET  /v1/double-anchor-proofs/korechain/proof/inclusion/{leaf_id}
GET  /v1/double-anchor-proofs/korechain/proof/exclusion/{claimed_leaf_id}
POST /v1/double-anchor-proofs/korechain/review
POST /v1/double-anchor-proofs/korechain/attest
POST /v1/double-anchor-proofs/korechain/anchor
POST /v1/double-anchor-proofs/korechain/compact
GET  /v1/double-anchor-proofs/korechain/audit-bundle/{bundle_ref}
POST /v1/double-anchor-proofs/korechain/revoke/{proof_id}
GET  /v1/double-anchor-proofs/korechain/replay/{leaf_id}
```

#### 4.1.5 Architectural design decisions

**Decision: SHA-256 with domain separation for Merkle tree hashing.** SHA-256 is selected as the hash function for all Merkle tree operations in compliance with NIST SP 800-107. Domain separation prefixes (`0x00` for leaf nodes, `0x01` for internal nodes) prevent second-preimage attacks. This construction is consistent with RFC 6962. The decision is documented in ADR-001 (Section 6.1).

**Decision: Binary Merkle tree over balanced-arity alternatives.** The binary topology was chosen over ternary and higher-arity alternatives because: (a) it minimises the proof length in terms of hash count; (b) it is the topology specified by RFC 6962; (c) it simplifies the `ForensicReplayKit` replay logic. The ADR for this decision is ADR-001 (Section 6.1).

**Decision: 15-minute RootCommitSchedule interval.** The root commit interval of 15 minutes was selected as the shortest interval compatible with the compaction throughput of the `AnchorCompactor` under peak load conditions at the highest-volume corridor currently in production. The ADR is ADR-002 (Section 6.2).

**Decision: RSA-4096 for transaction signatures.** RSA-4096 is selected for the chain transaction signature to provide a minimum 128-bit classical security margin, consistent with NIST SP 800-57 recommendations for long-term key usage. The sovereign seven-year retention window requires that transaction signatures remain computationally infeasible to forge for the full retention period.

**Decision: Fail-closed on anchor SLO breach.** When an individual anchor write exceeds the 90-second SLO, the write is not silently retried. Instead, `anchor_pending` is set to `true`, a Sentinel advisory is raised, and the compactor queue picks up the record. This fail-closed posture ensures that SLO breaches are visible and auditable.

**Decision: AuditBundleEnvelope submission SLO of 30 minutes post-compaction.** The Basel Committee prudential inspection requirement specifies that audit bundles must be available to an inspector within 30 minutes of a request. The submission SLO of 30 minutes post-compaction ensures that a recently compacted bundle is in the ADR Registry before the inspection window opens.

#### 4.1.6 DoubleAnchorReceipt — architect perspective

`DoubleAnchorReceipt` is the binding artefact of the double-anchor protocol. At the architectural level, it is not a data record in isolation: it is the atomic boundary that guarantees the consistency invariant of the corridor. The consistency invariant is: for every sovereign event E, either both the database write record W(E) and the chain anchor record A(E) exist in their respective ledgers, or neither exists.

Architecturally, the double-anchor protocol operates as follows. The corridor write path acquires a distributed lock on the event identifier. Within the lock scope: (1) the DB write is committed to PostgreSQL within the Fabric.Data schema; (2) the chain anchor submission is sent to KoreChain; (3) upon confirmation of both writes, the `DoubleAnchorReceipt` is emitted and signed. If either write fails within the lock scope, the completed write is rolled back via the PostgreSQL transaction rollback and the KoreChain void protocol respectively, and a failure receipt is emitted and anchored as a negative evidence record.

The Architect must understand the distributed transaction semantics of this protocol. PostgreSQL provides ACID guarantees within its own transaction scope, but KoreChain is not a PostgreSQL participant. The atomicity of the double anchor is therefore not enforced by a single ACID transaction: it is enforced by the corridor lock-and-compensate protocol. This design trade-off is covered in ADR-002 and must be defensible in viva.

The Architect must also understand the failure path when the confirmation of the chain anchor is delayed beyond the 90-second SLO. In this scenario, the `DoubleAnchorReceipt` is emitted with `anchor_pending=true` and `anchor_tx_id=null`. The record is valid evidence of the DB write but is not yet valid evidence of the chain anchor. The `AnchorCompactor` resolves the pending state and updates the receipt when the chain confirmation arrives.

The three states of a `DoubleAnchorReceipt` that an Architect must be able to explain precisely are: (1) COMPLETE — both writes confirmed, `anchor_tx_id` populated, `anchor_pending=false`; (2) PROVISIONAL — DB write confirmed, chain anchor pending, `anchor_pending=true`; (3) FAILED — one or both writes failed, compensating transactions executed, failure receipt anchored with `state_code=0`. The Architect must specify in the topology ADR the maximum dwell time in the PROVISIONAL state before a Sentinel escalation is triggered.

#### 4.1.7 AnchorCompactor — architect perspective

The `AnchorCompactor` serves two distinct functions. The first function is remediation: it processes the compaction queue, submits outstanding anchor transactions to KoreChain, updates `anchor_tx_id` on resolved records, and clears `anchor_pending`. The remediation function is time-critical: records that remain pending past the `RootCommitSchedule` window will be excluded from the current root and included in the next, introducing a one-cycle evidence lag.

The second function is compaction: it assembles resolved records into `AuditBundleEnvelope` structures, signs the bundles, and submits them to the chain as a single anchored batch. Compaction reduces the per-record chain transaction overhead and is the primary mechanism by which the corridor sustains high event throughput without overloading the chain transaction capacity.

Per ADR-003, the default compactor configuration is: run interval 5 minutes; batch size 1,000 receipts. Scale triggers are defined at two times and four times the batch size. The compactor must be deployed on infrastructure that can sustain the batch compaction SLO of 300 seconds at the maximum configured batch size. Capacity planning for the `AnchorCompactor` is covered in Section 5.4.

The Architect must specify the compactor's failure mode. If the compactor process terminates mid-cycle, the partial batch must not be partially submitted: the entire cycle must be re-started from the beginning of the batch window. The compactor maintains a checkpoint after each successfully submitted bundle, so re-start completes from the last checkpoint rather than from the start of the entire run.

#### 4.1.8 ExclusionProof — architect perspective

`ExclusionProof` is the proof that a claimed leaf is not present in a committed `MerkleRoot`. It is architecturally distinct from a simple absence assertion: it is a cryptographic proof constructed from the sorted Merkle tree structure that demonstrates, for a specific claimed leaf value, that the leaf does not appear in the tree without revealing any other leaf values.

The RFC 6962 non-inclusion proof construction proceeds as follows. The Merkle tree is sorted by leaf hash. To prove that a claimed leaf L is not in the tree, the prover identifies the two leaves L-minus and L-plus that are the immediate predecessor and successor of L in the sorted order. The prover then produces inclusion proofs for both L-minus and L-plus. The verifier checks that both inclusion proofs are valid, that L-minus is less than L in the sort order, that L is less than L-plus in the sort order, and that no leaf between L-minus and L-plus can exist in the tree.

The Architect must understand the implications of this construction for the tree design: the sorted-leaf requirement means that leaves must be sortable by their hash representation, and the tree must support a sorted auxiliary index to enable efficient non-inclusion proof production. The sorted auxiliary index is a non-trivial addition to the `HashChainLedger` schema and must be explicitly covered in the capacity planning model for high-volume corridors.

#### 4.1.9 RootCommitSchedule — architect perspective

The `RootCommitSchedule` is the configuration artefact that governs when `MerkleRoot` records are committed and submitted to the chain. The schedule commits a root every 15 minutes under the sovereign operating norm. Each root covers all leaf events received in the preceding 15-minute window. The root commit is an atomic operation: it assembles the leaf set, constructs the Merkle tree, computes the root hash, and submits the root anchor transaction to KoreChain.

The Architect must understand the evidence gap implications of the schedule. If a corridor failure occurs at minute 14 of a 15-minute window, up to 14 minutes of events are in the accumulator and not yet anchored. These events are not lost (they are in the PostgreSQL store) but they are not independently verifiable until the next root commit. The sovereign operating doctrine requires that this evidence gap be documented in the `ProofRetentionPolicy` as a known and accepted risk, with a maximum gap duration of one full schedule interval.

The Architect must also specify the root commit's interaction with the `AnchorCompactor`. The root commit triggers a compaction eligible event: once the root is committed to KoreChain and confirmed, the leaves in that window become eligible for compaction into the next `AuditBundleEnvelope`. The compactor must not include leaves from a window whose root is in `anchor_pending` state.

#### 4.1.10 AuditBundleEnvelope — architect perspective

The `AuditBundleEnvelope` is the signed audit bundle structure that satisfies the Basel Committee chain-of-custody requirements for cryptoasset evidence. The envelope contains: (a) a unique bundle identifier; (b) the scope declaration specifying the corridor, asset class, and time window covered; (c) the set of anchor records included in the bundle; (d) the `MerkleRoot` references that cover those records; (e) a SHA-256 content hash over the bundle body; and (f) the RSA-4096 signature of the custodian persona.

The `AuditBundleEnvelope` is not a backup: it is a regulatory artefact. It must be produced and anchored whether or not the underlying records are at risk, and it must be producible on demand to a Basel Committee inspector within the inspection response window. An `AuditBundleEnvelope` submitted more than 30 minutes after the compaction cycle that produced it is in breach of the submission SLO and must be escalated to Sentinel.

The Architect must design the bundle assembly process to be idempotent. If the `AnchorCompactor` re-runs a compaction cycle after a failure, the re-run must produce an identical `AuditBundleEnvelope` for the same input set. Idempotency is verified by comparing the SHA-256 content hash of the re-produced bundle against the hash of the original; a mismatch indicates a non-deterministic element in the bundle assembly process that must be resolved before production admission.

#### 4.1.11 ForensicReplayKit — architect perspective

The `ForensicReplayKit` reproduces any historical proof from raw ledger data. It is invoked when a pre-computed proof is unavailable or when a regulator or sovereign auditor requests an independently reconstructed proof. Given a leaf identifier, the kit: (1) retrieves the raw leaf data from the `HashChainLedger`; (2) identifies the `MerkleRoot` window that covered the leaf; (3) retrieves all leaves in that window; (4) reconstructs the Merkle tree using the same hash function and domain-separation parameters as the original; (5) produces the inclusion proof from the reconstructed tree. The reconstructed proof is deterministic: it must match the original pre-computed proof exactly.

The Architect must design the `HashChainLedger` retention strategy to ensure that the `ForensicReplayKit` can reconstruct any proof within the seven-year retention window. This requires that raw leaf data and window boundaries are retained, not merely pre-computed proofs. The `ForensicReplayKit` mandated throughput of approximately 200 events per second must be achievable from cold archive storage, not merely from the hot tier.

Invocation of the `ForensicReplayKit` is mandated in three scenarios: (1) a disputed proof where the pre-computed proof is challenged; (2) a hash-chain break detected during a periodic integrity check; (3) a regional disaster recovery event requiring reconstruction of the affected window from the unaffected region's archive. The Architect must deploy the `ForensicReplayKit` outside the primary failure domain so that it remains available for scenario (3).


### 4.2 KoreChain.Validators

#### 4.2.1 Purpose and charter

`KoreChain.Validators` is the validation and attestation module within the Double Anchor & Proofs track. Its charter is to independently verify the correctness of `MerkleRoot` constructions, attest to the validity of `ChainWitness` co-signatures, enforce `ProofRetentionPolicy` schedules, and maintain the `WitnessLedger`. It operates as an independent control layer over `KoreChain`: it does not initiate anchor operations, but it validates and co-signs them.

The independence of `KoreChain.Validators` from `KoreChain` is an architectural invariant. The two modules must run on separate infrastructure, operate under separate entitlement scopes, and be administered by personnel who are themselves subject to separation-of-duties controls. An architecture that places `KoreChain` and `KoreChain.Validators` on the same host, under the same administration, or within the same trust boundary has violated this invariant and must be rejected at design review.

#### 4.2.2 Subsystems and named components

- **MerkleRoot validation surface.** Receives root commit notifications from KoreChain, re-derives the root from the leaf set independently, and confirms or disputes the root commitment.
- **ChainWitness attestation surface.** Manages registered witness personas, collects co-signatures, validates quorum thresholds, and emits the `WitnessLedger` entry upon quorum completion.
- **ProofRetentionPolicy enforcement surface.** Enforces the retention schedule for proof artefacts, triggers compaction at schedule boundaries, and flags retention violations to Sentinel.
- **DisputeResolutionPack assembly surface.** Assembles the evidence bundle required for cryptographic dispute resolution, including all chain-of-custody artefacts and the `ForensicReplayKit` output.
- **WitnessLedger persistence surface.** Maintains the append-only ledger of external anchor confirmations with independent signer co-signatures.
- **InclusionProof validation surface.** Independently verifies inclusion proofs submitted to the corridor and flags non-conforming proofs to Sentinel.

#### 4.2.3 Canonical data model

| Field               | Type          | Meaning                                              | Sovereign constraint           |
|---------------------|---------------|------------------------------------------------------|--------------------------------|
| `korechain_vali_id` | UUIDv4 PK     | Primary identifier for the validation record         | Immutable after write          |
| `corridor_ref`      | varchar(64)   | Corridor or routing reference                        | Must match KoreChain record    |
| `persona_ref`       | varchar(128)  | Responsible persona handle                           | LICK-verified at admission     |
| `state_code`        | smallint      | Canonical state ordinal (0=DISPUTED, 1=ATTESTED)     | Monotonically advancing        |
| `root_ref`          | varchar(128)  | Reference to the MerkleRoot being validated          | FK to KoreChain record         |
| `witness_quorum`    | smallint      | Number of witnesses who co-signed                    | Must meet configured threshold |
| `witness_threshold` | smallint      | Configured quorum threshold                          | Minimum 2 for sovereign ops    |
| `evidence_ref`      | varchar(256)  | Signed artefact or witness record pointer            | Verifiable against chain       |
| `anchor_tx_id`      | varchar(128)  | KoreChain anchor transaction reference               | Set upon attestation anchor    |
| `anchor_pending`    | boolean       | True if attestation anchor SLO not yet met           | Cleared by compactor           |
| `dispute_ref`       | varchar(256)  | Reference to DisputeResolutionPack if applicable     | Null unless disputed           |
| `recorded_at`       | timestamptz   | Timestamp of capture or state change                 | UTC; NTP-synchronised          |
| `retention_class`   | varchar(32)   | Asset class governing retention schedule             | Drives ProofRetentionPolicy    |
| `lick_signature`    | text          | HMAC-SHA256 envelope signature                       | Verified at admission          |

#### 4.2.4 Sovereign API surfaces

```
GET  /v1/double-anchor-proofs/korechain_validators/status
GET  /v1/double-anchor-proofs/korechain_validators/evidence/{id}
GET  /v1/double-anchor-proofs/korechain_validators/root/{root_ref}/attestation
POST /v1/double-anchor-proofs/korechain_validators/review
POST /v1/double-anchor-proofs/korechain_validators/attest
POST /v1/double-anchor-proofs/korechain_validators/witness/register
POST /v1/double-anchor-proofs/korechain_validators/witness/cosign
GET  /v1/double-anchor-proofs/korechain_validators/witness/quorum/{root_ref}
POST /v1/double-anchor-proofs/korechain_validators/dispute/{record_id}
GET  /v1/double-anchor-proofs/korechain_validators/dispute/{dispute_ref}/pack
GET  /v1/double-anchor-proofs/korechain_validators/retention/policy/{class}
POST /v1/double-anchor-proofs/korechain_validators/retention/rotate
```

#### 4.2.5 Architectural design decisions

**Decision: Validators operate on separate infrastructure from KoreChain.** The network boundary between the two modules is inspected and firewalled; the only permitted communication is via the defined API surfaces. This ensures that a compromise of `KoreChain` internal state cannot propagate undetected past the validation layer.

**Decision: ChainWitness quorum uses N-of-M threshold.** The quorum protocol uses a configurable N-of-M threshold where N is the number of available registered witnesses and M is the minimum co-signatures required. The sovereign operating norm requires M greater than or equal to 2. The ADR for the default configuration is ADR-002.

**Decision: ProofRetentionPolicy enforced by Validators, not by KoreChain.** Retention enforcement is placed in `KoreChain.Validators` rather than `KoreChain` to maintain separation of duties. The module that writes records should not be the sole module that decides when those records may be compacted. Any compaction request from `KoreChain` that refers to a record within its retention window is rejected with HTTP 403.

**Decision: Asynchronous notification path for root commit events.** Root commit notifications from `KoreChain` to `KoreChain.Validators` travel over a durable queue with at-least-once delivery semantics. This decouples the two modules' write paths and prevents a validator unavailability event from blocking `KoreChain` root commits. The notification queue is drained in order; out-of-order delivery causes a Sentinel advisory.

#### 4.2.6 MerkleRoot — validators perspective

At the close of each `RootCommitSchedule` window, `KoreChain` computes the Merkle root over the accumulated leaf set and submits a root commit notification to `KoreChain.Validators`. Upon receiving the notification, `KoreChain.Validators` independently fetches the leaf set from the `HashChainLedger` and re-derives the root hash. If the re-derived root matches the submitted root, the validator emits a `MerkleRoot` attestation record and triggers the `ChainWitness` co-signing flow. If the roots do not match, the validator emits a `CASE_DISPUTED` record, opens a Sentinel case, and places the root in quarantine pending the `DisputeResolutionPack` process.

The Architect must understand the performance implications of this design. The independent root re-derivation requires fetching and hashing the full leaf set for each window. Under the 15-minute schedule, this is a periodic batch operation; the throughput of `KoreChain.Validators` root derivation must complete before the next window closes. The re-derivation SLO is therefore 15 minutes; if re-derivation regularly approaches this limit, additional validator compute must be provisioned.

#### 4.2.7 ChainWitness — validators perspective

The `ChainWitness` subsystem manages the set of registered external observers who co-sign anchor confirmations. Upon attestation of a `MerkleRoot` by `KoreChain.Validators`, a co-sign notification is dispatched to all registered active witnesses. Each witness independently verifies the root and submits a co-signature. When M co-signatures have been collected (the quorum threshold), the `WitnessLedger` entry is written and the confirmation is anchored.

The Architect must design the witness set for availability resilience: witnesses must be distributed across at least two availability zones, with threshold M set such that the failure of any single zone does not prevent quorum. The four recognised quorum classifications are:

| Classification | Minimum Concurring | Minimum Registered | Regulatory Association                          |
|----------------|--------------------|--------------------|--------------------------------------------------|
| Minimum        | 1                  | 1                  | Internal audit; non-regulated corridors          |
| Standard       | 2                  | 3                  | ISO 20022 reporting; standard corridors          |
| Elevated       | 3                  | 5                  | Basel Committee prudential; regulated corridors  |
| Maximum        | 4                  | 6                  | Sovereign tribunal; cross-border settlement      |

#### 4.2.8 ProofRetentionPolicy — validators perspective

The `ProofRetentionPolicy` is the governance configuration specifying, per asset class, the retention schedule for proof artefacts. The minimum retention period under sovereign doctrine is seven years. The policy is enforced as a gate on compaction requests: before the `AnchorCompactor` may compact a record, `KoreChain.Validators` checks that the record retention class has not exceeded its schedule boundary. Records within the retention window are compaction-ineligible; records that have cleared the retention window are compaction-eligible but are not automatically purged.

The Architect must design the retention storage tier for cost and performance. Records within their retention window must be rapidly accessible for forensic replay; records that have exceeded their retention window may be archived to cold storage at the Architect's discretion. The PostgreSQL partition strategy for tiering is covered in Section 6.5.

#### 4.2.9 DisputeResolutionPack — validators perspective

The `DisputeResolutionPack` is the evidence bundle assembled by `KoreChain.Validators` when a cryptographic dispute arises. For a Basel Committee-regulated corridor, the prescribed composition is: the disputed record(s) in canonical signed form; the `MerkleRoot` attestation(s) relevant to the dispute; the `WitnessLedger` entries covering the relevant roots; the `InclusionProof` or `ExclusionProof` for the disputed leaf; the chain-of-custody record for each item; and the `ForensicReplayKit` replay output confirming the proof derivation.

The `DisputeResolutionPack` must be assembleable within the dispute resolution SLO, which is defined per corridor in the corridor's governance ADR. The typical SLO for a standard corridor is four hours from the time the dispute is opened; for a Basel Committee-regulated corridor, the SLO is two hours. The Architect must design the pack assembly process to meet these SLOs without requiring manual data assembly.

#### 4.2.10 WitnessLedger — validators perspective

The `WitnessLedger` is the append-only ledger of external anchor confirmations. Each entry records: the `MerkleRoot` reference, the list of co-signing witnesses by persona handle, the co-signature timestamps, the quorum threshold met, and the chain anchor transaction reference. The `WitnessLedger` must be immutable and independently verifiable. It is backed by the `HashChainLedger` in PostgreSQL (Fabric.Data), which provides the SHA-256 forward-chaining integrity guarantee.

The Architect must specify the `WitnessLedger` query interface. An ISO/IEC 27037-compliant chain-of-custody record requires that the provenance of each `WitnessLedger` entry can be established without relying solely on the `WitnessLedger` itself. The design achieves this by anchoring each `WitnessLedger` entry to KoreChain: the entry is not considered final until the chain anchor transaction for the entry is confirmed.

### 4.3 PostgreSQL (Fabric.Data)

#### 4.3.1 Purpose and charter

`PostgreSQL (Fabric.Data)` is the relational persistence module within the Double Anchor & Proofs track. Its charter is threefold: to provide the canonical data store for the `HashChainLedger`, to host the `ProofPortal` API that serves proofs to external requestors, and to maintain the `ProofRevocation` record set. It is the database side of the double anchor.

In the context of this track, PostgreSQL Fabric.Data provides the cryptographic integrity layer through the `HashChainLedger`, which maintains a SHA-256 forward-chained audit log. Every row written carries the SHA-256 hash of the previous row plus the row content, creating a tamper-evident chain. If any row is altered after writing, the chain hash of the subsequent row will not verify during the periodic integrity check.

The `ProofPortal` serves three query types to authorised external requestors: (1) point-of-time inclusion proof for a specified leaf; (2) batch exclusion sweep for a claimed leaf set; (3) audit bundle retrieval for a specified time window. Each query type is rate-limited by entitlement tier.

#### 4.3.2 Subsystems and named components

- **HashChainLedger persistence surface.** The SHA-256 forward-chained audit log. Every leaf event in the corridor is written here. Provides the raw data for `ForensicReplayKit` replay.
- **InclusionProof production surface.** Pre-computes and caches inclusion proofs for the most recently committed `MerkleRoot` windows. Serves proof requests via the `ProofPortal`.
- **ExclusionProof production surface.** Pre-computes and caches exclusion proofs. Maintains the sorted leaf index required for RFC 6962 non-inclusion proof construction.
- **ProofRevocation record set.** The append-only table of signed revocation records. No record may be deleted; revocation is modelled as a new row referencing the original.
- **ProofPortal API surface.** The rate-limited, entitlement-gated public API that serves proofs to authorised requestors. Makes no KoreChain API calls in the read path.

#### 4.3.3 Canonical data models

**HashChainLedger table**

| Field             | Type         | Meaning                                            | Sovereign constraint        |
|-------------------|--------------|----------------------------------------------------|-----------------------------|
| `hcl_id`          | bigserial PK | Monotonically increasing row identifier            | Never reassigned            |
| `leaf_id`         | UUIDv4       | Canonical leaf identifier                          | References the event record |
| `leaf_hash`       | bytea(32)    | SHA-256 hash of the leaf content                   | Domain-prefixed (0x00)      |
| `prev_row_hash`   | bytea(32)    | SHA-256 hash of the preceding row                  | Null only for genesis row   |
| `row_hash`        | bytea(32)    | SHA-256 hash of this row (prev_row_hash + content) | Computed on write; verified |
| `merkle_root_ref` | varchar(128) | MerkleRoot that covers this leaf                   | Set at root commit time     |
| `leaf_position`   | integer      | Position of this leaf in its root's leaf set       | Used for proof path         |
| `corridor_ref`    | varchar(64)  | Corridor reference                                 | Partitioning key            |
| `retention_class` | varchar(32)  | Asset class governing retention                    | Drives partition tiering    |
| `recorded_at`     | timestamptz  | Write timestamp                                    | UTC; NTP-synchronised       |
| `partition_key`   | integer      | Partition identifier (year-month encoded)          | Computed from recorded_at   |

**ProofRevocation table**

| Field               | Type         | Meaning                                           | Sovereign constraint              |
|---------------------|--------------|---------------------------------------------------|-----------------------------------|
| `revocation_id`     | UUIDv4 PK    | Identifier for the revocation record              | Immutable after write             |
| `proof_id`          | UUIDv4       | Reference to the revoked proof record             | Must exist; FK enforced           |
| `revocation_reason` | text         | Documented reason for revocation                  | Mandatory; minimum 50 characters  |
| `revocation_basis`  | varchar(64)  | Revocation trigger: FRAUDULENT_ANCHOR or KEY_COMPROMISE | Only two permissible values |
| `revoked_by`        | varchar(128) | Persona handle of the revoking authority          | Must hold revocation entitlement  |
| `revocation_sig`    | text         | RSA-4096 signature of the revoking authority      | Verified at admission             |
| `sovereign_ref`     | varchar(256) | Reference to sovereign authority or order         | Mandatory for court-ordered cases |
| `anchor_tx_id`      | varchar(128) | KoreChain anchor for the revocation record        | Set upon anchor confirmation      |
| `recorded_at`       | timestamptz  | Revocation timestamp                              | UTC; NTP-synchronised             |

#### 4.3.4 Sovereign API surfaces

```
GET  /v1/double-anchor-proofs/fabric-data/status
GET  /v1/double-anchor-proofs/fabric-data/ledger/{leaf_id}
GET  /v1/double-anchor-proofs/fabric-data/ledger/range/{from}/{to}
GET  /v1/double-anchor-proofs/fabric-data/proof/inclusion/{leaf_id}
GET  /v1/double-anchor-proofs/fabric-data/proof/exclusion/{claimed_leaf_id}
POST /v1/double-anchor-proofs/fabric-data/revoke/{proof_id}
GET  /v1/double-anchor-proofs/fabric-data/revocation/{proof_id}
GET  /v1/double-anchor-proofs/fabric-data/portal/proof/{leaf_id}
GET  /v1/double-anchor-proofs/fabric-data/portal/audit-bundle/{window_ref}
POST /v1/double-anchor-proofs/fabric-data/portal/exclusion-sweep
```

#### 4.3.5 Architectural design decisions

**Decision: Range partitioning by year-month on the HashChainLedger.** Enables efficient time-range queries for forensic replay, lifecycle management of partitions at retention boundaries, and cold-archive promotion of partitions older than the active-access window. The ADR for this decision is ADR-005.

**Decision: Pre-computed proof cache with invalidation on root conflict.** Inclusion and exclusion proofs are pre-computed and cached after each root commit. Cache entries are invalidated if the corresponding `MerkleRoot` enters a disputed state. The cache serves the `ProofPortal` at low latency; the `ForensicReplayKit` serves revocation-proof replay from the raw ledger.

**Decision: ProofRevocation uses append-only semantics.** The relational schema does not permit UPDATE or DELETE on proof records. Revocation is modelled as a new row in the `ProofRevocation` table linked to the original proof by `proof_id`. The original proof row remains immutable, satisfying ISO/IEC 27037 digital evidence preservation requirements. Only two revocation bases are permissible: `FRAUDULENT_ANCHOR` (the anchor transaction was fraudulently produced) and `KEY_COMPROMISE` (the signing key was compromised before the anchor was produced).

**Decision: ProofPortal read path makes no KoreChain API calls.** All proof data is served from the `HashChainLedger` and the pre-computed proof cache. KoreChain API calls in the read path would introduce write-path dependencies that degrade `ProofPortal` availability. The separation of read path from chain write path is an integration invariant documented in Section 5.6.


---

## 5. Architecture Patterns

### 5.1 Double-Anchor Topology Options

The corridor supports four recognised double-anchor topology options. The Architect selects one topology per corridor based on the corridor throughput requirements, bilateral confirmation obligations, availability zone count, and operational tolerance for provisional receipt state. Topology selection is documented in a ratifiable ADR.

| Topology | Name                             | DB Write        | Chain Anchor      | Receipt on Chain Delay | Suitable for                         |
|----------|----------------------------------|-----------------|-------------------|------------------------|--------------------------------------|
| A        | In-process sync                  | Sync, blocking  | Sync, same thread | Not possible (atomic)  | Low throughput; strict atomicity     |
| B        | Out-of-process sync              | Sync            | Sync, IPC call    | Not possible           | Medium throughput; sync guarantee    |
| C        | Async queue, at-least-once       | Sync            | Async queue       | anchor_pending=true    | High throughput; tolerates pending   |
| D        | Saga, compensating transaction   | Saga step 1     | Saga step 2       | anchor_pending=true    | Highest throughput; bilateral conf   |

**Topology A** achieves atomic consistency at the cost of throughput: the thread that processes the event cannot return until both writes are confirmed. This topology is unsuitable for corridors with peak throughput above approximately 500 events per minute because the synchronous chain anchor call dominates the write-path latency. It is appropriate for low-volume, high-value corridors (for example, sovereign settlement events that require zero-provisional-state evidence).

**Topology B** separates the chain anchor call into an inter-process communication invocation but keeps both calls synchronous in the overall write path. Throughput is improved over Topology A because the chain call can be pipelined, but the write path is still blocked until the chain confirms. This topology is suitable for corridors with peak throughput up to approximately 2,000 events per minute. The IPC overhead must be measured and included in the 90-second SLO budget.

**Topology C** decouples the chain anchor entirely: the DB write is committed synchronously and a chain anchor request is placed on a durable queue. The receipt is emitted with `anchor_pending=true` immediately after the DB write. The `AnchorCompactor` resolves the pending state asynchronously. This topology supports arbitrarily high throughput (up to the queue and compactor capacity) but produces provisional receipts. It is the default topology for standard corridors. Bilateral confirmation events require a downstream confirmation step before the receipt is considered final.

**Topology D** implements the saga pattern with a compensating transaction: the DB write is committed as saga step 1; the chain anchor is submitted as saga step 2. If saga step 2 fails, the compensating transaction rolls back saga step 1. This topology provides the highest resilience for bilateral confirmation events because the compensating transaction is explicitly defined and tested, but it requires the most implementation complexity and carries the highest operational overhead. It is the mandated topology for cross-border settlement corridors.

**Topology selection matrix for common scenarios.**

| Scenario                                   | Recommended Topology | Rationale                                      |
|--------------------------------------------|----------------------|------------------------------------------------|
| Internal audit corridor, low volume        | A                    | Atomic; zero provisional state; simple design  |
| ISO 20022 reporting corridor, medium volume| B                    | Sync guarantee; throughput adequate for load   |
| Asset tokenisation, high volume            | C                    | High throughput required; provisional tolerated|
| Cross-border settlement, bilateral confirm | D                    | Compensating transaction; bilateral SLA met    |

### 5.2 Merkle-Tree Design

The canonical Merkle tree design for this track is a binary balanced tree with SHA-256 hashing and domain separation. The Architect must understand three design axes and the sovereign constraints on each.

**Hash function selection.** NIST SP 800-107 mandates SHA-256 as the minimum acceptable hash function for new system designs at the 128-bit security level required for seven-year retention. SHA-384 and SHA-512 are acceptable alternatives for corridors requiring higher security margins. MD5 and SHA-1 are not acceptable and must be rejected at design review without exception.

**Arity selection.** Binary (each internal node has exactly two children) is the canonical selection, as specified in RFC 6962 and confirmed in ADR-001. The Architect must be able to explain why binary was chosen over ternary (lower absolute hash count per proof path for large trees) and sparse Merkle (more efficient updates in near-empty trees): binary is chosen because RFC 6962 compliance requires it for cross-verifier interoperability.

**Leaf sort order.** The canonical sort is by leaf hash value ascending. The sorted order is required for `ExclusionProof` construction: the proof requires identifying the immediate predecessor and successor of the claimed leaf in the sort order. An unsorted Merkle tree cannot produce RFC 6962-compliant non-inclusion proofs.

**Domain separation scheme.** The prefix `0x00` is prepended to the leaf content before hashing; the prefix `0x01` is prepended before hashing an internal node. This prevents an adversary from constructing a leaf whose hash value equals the hash of an internal node, which would allow a false inclusion proof. The Architect must verify that the implementation applies domain separation consistently; an implementation that applies domain separation to leaves but not to internal nodes still has the vulnerability.

**Tree balance.** The tree is balanced by padding the leaf set with null leaves to a power-of-two boundary if the leaf count is not already a power of two. Null leaves hash to the null hash (64 zero bytes for SHA-256). The Architect must document the padding scheme in the leaf set specification; a verifier that pads differently will produce a different root hash.

### 5.3 ChainWitness Quorum Configuration

The quorum configuration is the architectural governance decision that determines the minimum level of independent attestation required before an `AuditBundleEnvelope` is sealed. The decision has regulatory, operational, and availability zone implications.

**Quorum governance design principles.** (1) The quorum threshold M must be greater than or equal to 2 for all sovereign corridors. (2) The threshold M must be greater than or equal to 3 for all Basel Committee-classified corridors. (3) The registered witness set N must be at least M plus 1, ensuring that the loss of any single witness does not prevent quorum. (4) Witnesses must be distributed such that the failure of any single availability zone does not drop the available witnesses below M.

**Deferred co-signature protocol.** When a witness is temporarily unavailable at the time of a compaction cycle, the compaction may proceed at exactly the quorum threshold, provided: (a) the shortfall is exactly one; (b) a Sentinel advisory is raised; (c) the unavailable witness is required to co-sign the produced `AuditBundleEnvelope` within 30 minutes of reconnection.

**AZ distribution examples.**

For Standard quorum (N=3, M=2) in a two-zone deployment: two witnesses in Zone A, one in Zone B. Zone B failure leaves two witnesses available (at threshold). Zone A failure leaves one witness available (below threshold). This distribution does not survive Zone A failure without degradation; the Architect must document this limitation.

For Elevated quorum (N=5, M=3) in a three-zone deployment: two witnesses per zone. Any single zone failure leaves four witnesses available (above threshold). This is the recommended distribution for Elevated quorum; it survives single-zone failure and leaves headroom for a second simultaneous outage.

**Quorum state monitoring.** The Architect must deploy a quorum status monitor that evaluates the currently available witness count against the configured threshold every minute and raises a Sentinel advisory when the available count drops within one of the threshold. An advisory is preferable to an alert: the corridor continues operating; the Architect is informed before operational impact.

### 5.4 AnchorCompactor Capacity Planning Framework

The capacity planning framework for the `AnchorCompactor` ensures that the batch compaction SLO of 300 seconds is met at peak throughput for all configured corridors.

**Throughput input model.** Let T be the peak event throughput in events per 15-minute window. The events per compactor interval count is: I = T divided by (15 divided by R), where R is the compactor run interval in minutes. The batch size B must satisfy B greater than or equal to I at peak.

**Recommended batch size formula.** The minimum batch size for a given throughput and interval is B_min = T multiplied by R divided by 15. The recommended baseline batch size is 1.5 times B_min, rounded up to the nearest 500. This provides headroom for throughput variance without triggering scale triggers unnecessarily.

**Scale trigger table.**

| Trigger Condition                                   | Scaling Action                                              |
|-----------------------------------------------------|-------------------------------------------------------------|
| Queue depth exceeds 1x batch size before interval   | Trigger early compaction run immediately                    |
| Queue depth exceeds 2x batch size before interval   | Increase batch size by 50% for the current run              |
| Compaction duration exceeds SLO by more than 20%    | Reduce batch size by 25% for the next run                   |
| Compaction duration exceeds SLO by more than 50%    | Escalate to Sentinel; alert Architect on-call               |
| Queue depth uncleared after three consecutive runs  | Provision second compactor instance; alert Lead Faculty     |

**Worked example.** For a corridor with peak throughput T=3,000 events per 15-minute window and a compactor run interval R=5 minutes: I = 3,000 / (15/5) = 1,000 events per run. B_min = 1,000. Recommended batch size = 1,500 (1.5 x 1,000, rounded to nearest 500). The 2x trigger fires at queue depth 2,000; the early run trigger fires at 1,500. This configuration meets the SLO at peak and provides two scale steps before Sentinel escalation.

**SLO compliance checklist.** Before signing off a compactor configuration as production-ready, the Architect must confirm: (1) the batch size at baseline throughput meets the SLO in load testing with a 20% margin; (2) all scale triggers are configured and each has been exercised in a load test; (3) the compactor has dedicated CPU allocation sufficient to process the maximum batch size within the SLO; (4) the run interval is no greater than the `RootCommitSchedule` interval, ensuring that compacted records are included in the current root window.

### 5.5 Disaster Recovery Design Principles

Five sovereign DR design principles govern all proof-infrastructure recovery scenarios. An Architect must reference these principles explicitly in any DR plan submitted for ratification.

1. **Anchor primacy.** The KoreChain anchor is the primary source of truth for recovery. All recovery procedures begin by querying the chain for the affected time window before accessing any database backup or secondary replica.

2. **Replay before restore.** The `ForensicReplayKit` is invoked to re-derive records from the chain before any database restore from backup is attempted. If the chain anchors are sufficient to reconstruct the missing `HashChainLedger` rows, a backup restore must not be performed, as it risks introducing stale state.

3. **RPO declaration.** The declared RPO is the replica lag of the secondary Fabric.Data instance at the moment of failure, not a nominal zero. The declared RPO is the evidentiary basis for any regulatory notification obligation.

4. **Post-recovery verification.** The recovery is not declared complete until `ForensicReplayKit` confirms that all affected receipts are verifiable. A sample of at least 100 events uniformly distributed across the affected window must be verified before the corridor is marked as recovered.

5. **Regulatory notification timing.** The regulatory notification obligation is triggered by the RPO gap, not by the detection of the failure. An Architect who delays notification beyond the applicable obligation window has violated sovereign doctrine.

**RPO/RTO matrix for standard recovery scenarios.**

| Scenario                                    | Declared RPO          | Target RTO    | Primary Recovery Tool        |
|---------------------------------------------|-----------------------|---------------|------------------------------|
| Primary Fabric.Data storage failure         | Replica lag at failure| 90 minutes    | ForensicReplayKit            |
| HashChainLedger hash-chain break            | Zero (chain intact)   | 90 minutes    | ForensicReplayKit            |
| KoreChain anchor node failure               | Zero (DB intact)      | 60 minutes    | Secondary chain node         |
| Full primary-region failure                 | Replica lag at failure| 30 minutes    | ForensicReplayKit + Region B |
| ProofRevocation record loss                 | Zero (chain intact)   | 30 minutes    | WitnessLedger re-derivation  |

### 5.6 Cross-Module Integration Architecture

The three anchor modules integrate via defined API surfaces only; no shared database, shared internal message broker, or shared administration context is permissible. The Architect must document and enforce six integration invariants.

**Invariant 1.** The `KoreChain` to `KoreChain.Validators` notification path for root commit events is asynchronous with a durable queue. The queue must have at-least-once delivery semantics and a dead-letter channel for failed deliveries. Dead-letter entries trigger a Sentinel advisory within 5 minutes.

**Invariant 2.** The `KoreChain.Validators` to `PostgreSQL (Fabric.Data)` re-derivation path for leaf set retrieval is synchronous with a defined SLO of 5 minutes for a full 15-minute window leaf set at peak throughput.

**Invariant 3.** The `PostgreSQL (Fabric.Data)` to `KoreChain` anchor request path falls back to the compactor queue if the synchronous chain call fails. No anchor request is discarded without a compactor queue entry.

**Invariant 4.** The `ProofPortal` read path makes no chain API calls. All proof data is served from the `HashChainLedger` and the pre-computed proof cache.

**Invariant 5.** Failure handling is documented for all three inter-module communication channels: root commit notification failure, leaf set re-derivation failure, and anchor request failure. Each documented failure path has a defined escalation action and a Sentinel case type.

**Invariant 6.** The separation-of-duties invariant is machine-verifiable in the corridor topology specification: `KoreChain` and `KoreChain.Validators` endpoints must resolve to distinct IP address ranges with no overlapping network paths.

**Integration sequence for a nominal anchor cycle.**

```
1. Corridor event arrives at intake API
2. Intake validates ISO 20022 schema conformance
3. DB write committed to PostgreSQL Fabric.Data HashChainLedger
4. Chain anchor request submitted to KoreChain (sync or queue, per topology)
5. DoubleAnchorReceipt emitted (COMPLETE or PROVISIONAL per topology)
6. At RootCommitSchedule boundary: KoreChain commits MerkleRoot
7. KoreChain notifies KoreChain.Validators via durable queue
8. KoreChain.Validators re-derives root from HashChainLedger; attests or disputes
9. ChainWitness co-sign flow: quorum collected; WitnessLedger entry written
10. AnchorCompactor assembles AuditBundleEnvelope; signs; submits to ADR Registry
11. ProofPortal pre-computed cache updated with new root's inclusion/exclusion proofs
```

### 5.7 Scalability Architecture

The sovereign continuity doctrine requires that proof infrastructure scales horizontally without disrupting the `HashChainLedger` integrity guarantee.

**Horizontal scaling of ProofPortal instances.** `ProofPortal` instances may be scaled horizontally behind a load balancer. All instances read from the same `HashChainLedger` replica tier; no instance writes to the proof cache. The proof cache is a shared pre-populated store written exclusively by the `AnchorCompactor` at compaction time.

**Partition strategy for high-volume corridors.** For corridors exceeding 50,000 events per 15-minute window, the `HashChainLedger` is partitioned by a composite key of corridor identifier and year-month. Each partition is a separate physical table managed by PostgreSQL native range partitioning. The `ForensicReplayKit` must be aware of partition boundaries and execute cross-partition queries when a replay window spans a boundary.

**KoreChain.Validators scaling.** The root re-derivation load scales linearly with leaf count per window. At peak throughput, re-derivation of a full 15-minute window must complete within 15 minutes. If re-derivation duration exceeds 10 minutes (67% of the window), the Architect must provision a dedicated re-derivation worker with reserved CPU and memory.

---

## 6. Architecture Decision Records

Architecture Decision Records in this section are presented in the canonical four-field format: context, options considered, decision, consequences. These five ADRs are the foundational design decisions of the Double Anchor & Proofs infrastructure. Candidates are expected to cite ADR numbers when justifying design decisions in all examination sections.

### 6.1 ADR-001 — Binary Merkle Tree Topology Selection

**Context.** The corridor requires a Merkle tree construction for `MerkleRoot` commitment and proof production. The hash function and arity must satisfy NIST SP 800-107, RFC 6962 interoperability requirements, and second-preimage resistance for a seven-year retention window.

**Options considered.**

Option A: Binary tree, SHA-256 with 0x00/0x01 domain separation. Proof path length O(log2 N). RFC 6962 compliant. Supports third-party verifier interoperability.

Option B: Ternary tree, SHA-256. Proof path length O(log3 N), shorter in hash count for large N. Not RFC 6962 compliant. Requires custom verifier; ISO/IEC 27037 chain-of-custody risk if verifier is unavailable.

Option C: Sparse Merkle tree, SHA-256. Efficient non-inclusion proofs without sorted-leaf construction. Significantly more complex. Not specified in RFC 6962.

**Decision.** Option A. RFC 6962 compliance provides third-party verifier interoperability, satisfying the ISO/IEC 27037 chain-of-custody obligation for evidence produced to external inspection bodies.

**Consequences.** Proof paths are O(log2 N). Non-inclusion proofs require a sorted leaf auxiliary index. `ForensicReplayKit` replay logic is simplified. Third-party verifiers can validate proofs without proprietary tooling. SHA-256 hash function review is scheduled at the four-year mark within the seven-year retention window.

### 6.2 ADR-002 — RootCommitSchedule 15-Minute Interval and Topology Defaults

**Context.** The `RootCommitSchedule` interval governs how frequently `MerkleRoot` records are committed. A shorter interval provides fresher evidence anchoring; a longer interval reduces chain transaction frequency. The interval must be consistent with `AnchorCompactor` throughput capacity and the dispute resolution SLO.

**Options considered.**

Option A: 5-minute interval. Minimises evidence gap. Requires 3x the chain transaction volume of Option B. Compactor re-derivation burden is high at peak throughput.

Option B: 15-minute interval. Evidence gap maximum 15 minutes. Consistent with `AnchorCompactor` throughput at peak load. Chain transaction volume manageable.

Option C: 60-minute interval. Lowest chain transaction frequency. Evidence gap maximum 60 minutes. Breaches the standard corridor dispute resolution SLO.

**Decision.** Option B. The 15-minute interval is the sovereign canonical. Deviation to a longer interval requires a Board-ratified waiver ADR with explicit evidence gap risk acceptance; deviation to a shorter interval requires a demonstrated compactor capacity plan.

**Consequences.** Maximum evidence gap in a failure scenario is one full schedule interval. Root commit operations generate one chain transaction per 15 minutes per corridor. The dispute resolution window is bounded to 15 minutes from the event time to the root commit.

### 6.3 ADR-003 — AnchorCompactor Default Configuration

**Context.** The `AnchorCompactor` must be configured with a run interval, batch size, and scale triggers that guarantee the compaction SLO of 300 seconds at peak throughput. The default configuration must apply to a corridor at the median throughput tier.

**Options considered.**

Option A: Run interval 2 minutes, batch size 500. Frequent compaction; high overhead from frequent chain submissions.

Option B: Run interval 5 minutes, batch size 1,000. Moderate frequency; SLO met at median throughput. Scale triggers required for high-throughput events.

Option C: Run interval 15 minutes, batch size 3,000. Low frequency; SLO risk at peak throughput.

**Decision.** Option B. Run interval 5 minutes, batch size 1,000, with the four scale triggers defined in Section 5.4.

**Consequences.** One compaction cycle every 5 minutes. Scale triggers activate automatically at defined queue depth thresholds. High-throughput corridors must produce a corridor-specific capacity plan ADR. Sentinel escalation at greater than 50% SLO breach ensures capacity events are visible before they become regulatory incidents.

### 6.4 ADR-004 — Seven-Year Retention Minimum and Three-Tier Storage Design

**Context.** The `ProofRetentionPolicy` must specify a minimum retention period satisfying all regulatory anchors. The Basel Committee prudential framework requires retention sufficient for regulatory inspection and dispute resolution.

**Options considered.**

Option A: Five-year retention, annual audit. Does not satisfy Basel Committee minimum for regulated corridors. Rejected.

Option B: Seven-year retention, three storage tiers (hot 0–90 days, warm 90 days–3 years, cold archive 3–7 years). Satisfies Basel Committee minimum. Cost-effective through tiered storage.

Option C: Ten-year retention, all records in hot tier. Over-retained; cost-prohibitive for high-volume corridors.

**Decision.** Option B. Seven-year retention with three-tier storage. The seven-year floor is the sovereign minimum; individual asset classes may specify longer retention via supplementary configuration. Cold archive accessibility must be verified annually via a `ForensicReplayKit` test replay.

**Consequences.** All corridors carrying Basel Committee-classified assets must specify at least seven years of retention. The three-tier model requires lifecycle management automation. The annual cold archive test is a faculty-level compliance obligation.

### 6.5 ADR-005 — HashChainLedger Partition Strategy

**Context.** The `HashChainLedger` grows at a rate proportional to event throughput. For high-volume corridors, the table may exceed performance thresholds within 6–12 months. A partition strategy is required to maintain write performance and support lifecycle management.

**Options considered.**

Option A: Single unpartitioned table. Simple; degrades linearly with row count. Unacceptable for high-volume corridors.

Option B: Range partitioning by year-month on `recorded_at`. Efficient time-range queries. Supports lifecycle management by partition at retention boundaries.

Option C: Hash partitioning by `corridor_ref`. Even write distribution; does not support time-range queries. Unsuitable for forensic replay patterns.

**Decision.** Option B. Range partitioning by year-month on `recorded_at`, with a composite partition key of `(corridor_ref, partition_key)` for multi-tenant infrastructure.

**Consequences.** Partition boundaries must be pre-created; an automated job runs on the 25th of each month to create the next month's partition. The `ForensicReplayKit` must be partition-aware. Cross-partition replay queries incur a planning overhead that must be included in the replay throughput estimate.

---

## 7. Compliance Architecture Obligations per Regulatory Anchor

An Architect must be able to cite each obligation below by identifier during a design review or examination. The column headers are: obligation identifier, architectural element governed, design requirement, and evidence artefact demonstrating compliance.

### 7.1 ISO 20022

| Obligation ID    | Element                  | Design Requirement                                                             | Evidence Artefact                     |
|------------------|--------------------------|--------------------------------------------------------------------------------|---------------------------------------|
| ISO-20022-7.1.1  | DoubleAnchorReceipt      | Receipt must carry the ISO 20022 message identifier from the originating message | Receipt schema specification in ADR |
| ISO-20022-7.1.2  | Corridor API surface      | Incoming messages validated against ISO 20022 schemas before anchoring          | Schema validation test report        |
| ISO-20022-7.1.3  | ProofPortal              | Proof query responses include the ISO 20022 transaction reference                | ProofPortal integration test report  |
| ISO-20022-7.2.1  | AuditBundleEnvelope      | Envelope scope declaration identifies the ISO 20022 message class of covered events | AuditBundleEnvelope specification |

### 7.2 Basel Committee

| Obligation ID    | Element                  | Design Requirement                                                             | Evidence Artefact                     |
|------------------|--------------------------|--------------------------------------------------------------------------------|---------------------------------------|
| BC-CA-8.1.1      | ChainWitness quorum      | Elevated quorum (minimum 3-of-5) for all Basel Committee-classified corridors   | Quorum configuration ADR             |
| BC-CA-8.1.2      | ProofRetentionPolicy     | Minimum seven-year retention for all Basel Committee-classified event classes    | Retention policy ADR; ADR-004        |
| BC-CA-8.2.1      | AuditBundleEnvelope      | Envelope submitted to ADR Registry within 30 minutes of compaction               | ADR Registry submission timestamp    |
| BC-CA-8.2.2      | ForensicReplayKit        | Replay toolkit deployed outside the primary failure domain                       | ForensicReplayKit deployment ADR     |
| BC-CA-8.3.1      | DisputeResolutionPack    | Pack assembleable within the dispute resolution SLO                              | DisputeResolutionPack test report    |

### 7.3 NIST SP 800-107

| Obligation ID    | Element                  | Design Requirement                                                             | Evidence Artefact                     |
|------------------|--------------------------|--------------------------------------------------------------------------------|---------------------------------------|
| NIST-107-3.1.1   | MerkleRoot construction  | SHA-256 with 0x00/0x01 domain separation as sole Merkle hash function           | ADR-001; hash conformance test       |
| NIST-107-3.1.2   | HashChainLedger          | SHA-256 for all row hash computations in the forward-chained audit log           | Chain integrity check report         |
| NIST-107-3.2.1   | LICK specification       | HMAC-SHA256 for envelope signing; RSA-4096 for transaction signing               | LICK key family specification        |
| NIST-107-4.1.1   | All hash operations      | Hash function review clause at the four-year mark within the seven-year window   | Hash function review schedule        |

### 7.4 RFC 6962

| Obligation ID    | Element                  | Design Requirement                                                             | Evidence Artefact                     |
|------------------|--------------------------|--------------------------------------------------------------------------------|---------------------------------------|
| RFC6962-2.1.1    | MerkleRoot construction  | Binary tree topology for cross-verifier interoperability                         | ADR-001; RFC 6962 conformance        |
| RFC6962-2.1.2    | InclusionProof           | Proof path follows RFC 6962 sibling hash chain construction                      | InclusionProof schema specification  |
| RFC6962-2.2.1    | ExclusionProof           | Non-inclusion proof follows RFC 6962 sorted-leaf non-membership construction     | ExclusionProof schema specification  |
| RFC6962-2.2.2    | Sorted leaf index        | Leaves sortable by hash value; sorted auxiliary index maintained                 | HashChainLedger index specification  |

### 7.5 ISO/IEC 27037

| Obligation ID    | Element                  | Design Requirement                                                             | Evidence Artefact                     |
|------------------|--------------------------|--------------------------------------------------------------------------------|---------------------------------------|
| ISO27037-5.1.1   | HashChainLedger          | Forward-chained integrity prevents alteration without detection                  | Chain integrity check report         |
| ISO27037-5.1.2   | AuditBundleEnvelope      | Chain-of-custody documentation required for each artefact in the bundle          | AuditBundleEnvelope schema           |
| ISO27037-5.2.1   | ProofRevocation          | Original proof record not modified; revocation is append-only                    | ProofRevocation schema specification |
| ISO27037-5.2.2   | WitnessLedger            | Append-only ledger with independent signers as chain-of-custody evidence         | WitnessLedger specification          |
| ISO27037-6.1.1   | ForensicReplayKit        | Third-party verifiable proof reconstruction without proprietary tooling           | ForensicReplayKit interop statement  |

---

## 8. Architect Role Obligations

### 8.1 Obligations by programme phase

| Programme Phase            | Obligation                                                                          | Evidence Required                         |
|----------------------------|-------------------------------------------------------------------------------------|-------------------------------------------|
| Design initiation          | Produce corridor topology ADR before infrastructure is provisioned                  | ADR in PENDING_RATIFICATION status        |
| Quorum specification       | Produce quorum configuration ADR with AZ distribution plan                          | ADR in PENDING_RATIFICATION status        |
| Capacity planning          | Produce AnchorCompactor capacity plan before corridor goes live                     | Capacity plan in ADR Registry             |
| Retention design           | Produce ProofRetentionPolicy configuration with storage tier plan                   | Retention policy ADR in RATIFIED status   |
| Compliance review          | Conduct five-anchor compliance review before corridor admission                     | Gap analysis report in ADR Registry       |
| DR planning                | Produce DR plan with RPO, RTO, and replay procedure                                 | DR plan ADR in RATIFIED status            |
| Design review              | Review colleague ADRs within five working days of submission                        | ADR review annotation; ratification record|
| Post-incident              | Produce post-incident report within 24 hours of incident closure                    | Post-incident report in ADR Registry      |
| Credential renewal         | Produce updated compliance review aligned to any new regulatory anchor amendments   | Updated gap analysis in ADR Registry      |

### 8.2 Design review obligations

An Architect reviewing a colleague ADR must assess the document against the following criteria before issuing a ratification decision:

1. All four canonical fields (context, options, decision, consequences) are present and substantive.
2. The decision references at least one sovereign pillar and at least one regulatory anchor.
3. The options field compares at least two alternatives with analytical reasoning.
4. The consequences field identifies both positive and negative consequences.
5. The ADR does not conflict with any existing RATIFIED ADR without explicitly documenting the conflict resolution.
6. The ADR carries the submitter LICK-signed identity and the corridor scope declaration.

A review that issues RATIFIED status to an ADR failing criteria 1, 2, or 6 constitutes a Bond infraction by the reviewing Architect.

### 8.3 Evidence envelope obligations

The following artefacts must be present, signed, and in RATIFIED or PENDING_RATIFICATION status in the ADR Registry for any corridor under the Architect responsibility:

1. Topology selection ADR (one per corridor).
2. Quorum configuration ADR with AZ distribution plan (one per corridor).
3. AnchorCompactor capacity plan (one per corridor per throughput tier).
4. ProofRetentionPolicy configuration with storage tier plan (one per corridor).
5. Five-anchor compliance review report (one per corridor per regulatory renewal cycle).
6. DR plan (one per corridor; updated annually).
7. Cross-module integration architecture review (one per corridor per major release).
8. ForensicReplayKit deployment ADR (one per corridor).

---

## 9. Failure-Mode-to-Design-Remedy Matrix

The following matrix enumerates the failure modes the sovereign architecture guards against, the design remedy, the governing ADR, and the evidence artefact demonstrating the remedy is in place. This matrix is the primary reference for compliance architecture reviews and design gap analyses.

| Failure Mode                                     | Design Remedy                                                                      | ADR      | Evidence Artefact                         |
|--------------------------------------------------|------------------------------------------------------------------------------------|----------|-------------------------------------------|
| DoubleAnchorReceipt non-atomicity                | Lock-and-compensate protocol; rollback of completed write on partial failure        | ADR-002  | Integration test: partial failure replay  |
| MerkleRoot gap in witness chain                  | RootCommitSchedule 15-minute cadence; anchor_pending escalation                    | ADR-002  | RootCommitSchedule configuration          |
| InclusionProof non-reproducibility               | HashChainLedger seven-year raw leaf retention                                       | ADR-004  | ForensicReplayKit replay test report      |
| ExclusionProof false positive                    | SHA-256 domain separation (0x00/0x01 prefixes) per NIST SP 800-107                 | ADR-001  | Hash function conformance statement       |
| ChainWitness quorum failure                      | N-of-M quorum with AZ distribution; deferred co-signature protocol                  | ADR-002  | Quorum status report; AZ distribution map |
| ProofRevocation without chain continuity         | Append-only ProofRevocation surface; no DELETE on proof records                     | ADR-004  | ProofRevocation schema test               |
| AnchorCompactor over-accumulation                | Scale triggers at 2x and 4x batch size; Sentinel escalation at SLO breach           | ADR-003  | Scale trigger test report                 |
| HashChainLedger tamper without detection         | SHA-256 forward-chaining; periodic integrity check                                  | ADR-001  | Chain integrity check report              |
| ProofRetentionPolicy enforcement failure         | Separation of duties: KoreChain.Validators holds and enforces policy                | ADR-004  | Retention gate test; policy config ADR    |
| Cold archive inaccessibility at recall           | Annual cold archive accessibility test via ForensicReplayKit                        | ADR-004  | Annual accessibility test report          |
| KoreChain/Validators co-location                 | Infrastructure separation invariant; firewalled network boundary                   | ADR-002  | Network topology diagram; firewall rules  |
| ADR corpus gap at regulatory inspection          | Architect evidence envelope obligations (Section 8.3)                               | Handbook | ADR Registry completeness check report    |
| ProofPortal read-path chain dependency           | Integration invariant 4: no chain calls in read path                                | ADR-003  | ProofPortal integration architecture ADR  |
| ForensicReplayKit in primary failure domain      | ForensicReplayKit deployment ADR: secondary region deployment required              | ADR-003  | ForensicReplayKit deployment ADR          |
| Witness infrastructure shared dependency         | Witness AZ distribution plan: witnesses on independent infrastructure per zone      | ADR-002  | Witness registration records; AZ map      |
| AuditBundleEnvelope submission SLO breach        | Compactor output submitted to ADR Registry within 30 minutes; monitoring enabled    | ADR-003  | Submission timestamp audit; Sentinel log  |

---

## 10. Sovereign Glossary

The following definitions are canonical for examination purposes. A candidate who uses a term in an examination response with a definition that differs materially from the canonical definition will not receive full marks for that term, regardless of the accuracy of the surrounding argument.

**AnchorCompactor.** Periodic compaction service that resolves `anchor_pending=true` records, assembles `AuditBundleEnvelope` structures, and submits them to KoreChain in a single anchored batch transaction. Default configuration: run interval 5 minutes, batch size 1,000.

**AuditBundleEnvelope.** Signed audit bundle satisfying Basel Committee chain-of-custody requirements. Contains scope declaration, anchor records, MerkleRoot references, SHA-256 content hash, and RSA-4096 custodian signature. Submission SLO: 30 minutes post-compaction.

**ChainWitness.** Independent observer who co-signs external anchor confirmations. Co-signatures collected until quorum threshold M is reached; result written to WitnessLedger and anchored to KoreChain.

**DisputeResolutionPack.** Evidence bundle assembled by KoreChain.Validators for cryptographic dispute resolution. Contains disputed records, MerkleRoot attestations, WitnessLedger entries, inclusion or exclusion proofs, chain-of-custody records, and ForensicReplayKit replay output.

**DoubleAnchorReceipt.** Pair of (DB write, chain anchor) emitted atomically. States: COMPLETE, PROVISIONAL (anchor_pending=true), FAILED. Consistency invariant: either both writes exist or neither exists.

**ExclusionProof.** RFC 6962 non-inclusion proof over a sorted Merkle tree. Proves that a claimed leaf is not present in a committed MerkleRoot without revealing other leaf values.

**ForensicReplayKit.** Tool reproducing a proof from raw HashChainLedger data. Mandated in three scenarios: disputed proof, hash-chain break, regional DR. Mandated throughput: approximately 200 events per second. Must be deployed outside the primary failure domain.

**HashChainLedger.** SHA-256 forward-chained audit log in PostgreSQL Fabric.Data. Each row hashes the previous row hash plus the row content. Domain prefixes: 0x00 for leaves, 0x01 for internal nodes.

**InclusionProof.** Merkle path proving membership of a leaf in a committed MerkleRoot. Follows RFC 6962 sibling hash chain construction.

**LICK.** Layered Institutional Cryptographic Keychain. The sovereign key management framework specifying HMAC-SHA256 for envelope signing and RSA-4096 for transaction signing.

**MerkleRoot.** Committed root over a block of sovereign events. Committed on the RootCommitSchedule cadence (15-minute sovereign norm). Binary tree, SHA-256, domain-separated.

**ProofRetentionPolicy.** Retention schedule for proof artefacts per asset class. Sovereign minimum: seven years. Enforced by KoreChain.Validators, not by KoreChain.

**ProofRevocation.** Documented revocation of a previously published proof. Append-only: the original proof is not modified. Two permissible bases: FRAUDULENT_ANCHOR; KEY_COMPROMISE predating the anchor. Result anchored to KoreChain.

**RootCommitSchedule.** Cadence configuration governing when MerkleRoot records are committed and externally anchored. Sovereign canonical: every 15 minutes. Deviation requires Board-ratified ADR.

**WitnessLedger.** Append-only ledger of external anchor confirmations. Each entry records MerkleRoot reference, co-signing witnesses, co-signature timestamps, quorum threshold met, and chain anchor transaction reference.
