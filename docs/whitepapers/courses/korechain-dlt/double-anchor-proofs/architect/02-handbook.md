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

#### 4.1.2 Subsystems table

| Subsystem / Component     | Role in the corridor                                                               | Owning module        |
|---------------------------|------------------------------------------------------------------------------------|----------------------|
| `DoubleAnchorReceipt`     | Atomic composite record binding DB write and chain anchor                          | KoreChain            |
| `MerkleRoot`              | Committed tree root over a 15-minute window of event leaves                        | KoreChain            |
| `ExclusionProof`          | RFC 6962 non-inclusion proof over sorted leaf set                                  | KoreChain            |
| `AnchorCompactor`         | Batch service aggregating pending receipts into `AuditBundleEnvelope` records      | KoreChain            |
| `RootCommitSchedule`      | Cadence governance for root commits and external anchoring                         | KoreChain            |
| `AuditBundleEnvelope`     | Sealed, quorum-attested compaction bundle for Basel Committee submission            | KoreChain            |
| `ForensicReplayKit`       | First-principles replay tool for proof re-derivation from raw ledger data           | KoreChain.Validators |

#### 4.1.3 Canonical data model

All fields are retained for a minimum of seven years under sovereign doctrine. No field marked as immutable may be altered after the initial write; attempts to do so are rejected at the API layer with HTTP 403 and a Sentinel `CASE_OPEN`.

| Field                | Type          | Meaning                                              | Retention                   |
|----------------------|---------------|------------------------------------------------------|-----------------------------|
| `korechain_id`       | UUIDv4 PK     | Primary identifier for the anchor record             | 7 years; immutable after write |
| `corridor_ref`       | varchar(64)   | Corridor or routing reference                        | 7 years; must match entitlement |
| `persona_ref`        | varchar(128)  | Responsible persona handle                           | 7 years; LICK-verified at admission |
| `state_code`         | smallint      | Canonical state ordinal (0=REJECTED, 1=ACCEPTED)     | 7 years; monotonically advancing |
| `evidence_ref`       | varchar(256)  | Signed artefact or witness record pointer            | 7 years; verifiable against chain |
| `anchor_tx_id`       | varchar(128)  | KoreChain anchor transaction reference               | 7 years; null only while pending |
| `anchor_pending`     | boolean       | True if anchor SLO not yet met                       | 7 years; cleared by compactor |
| `merkle_root_ref`    | varchar(128)  | Reference to the MerkleRoot covering this record     | 7 years; set at root commit time |
| `proof_bundle_ref`   | varchar(256)  | Reference to the enclosing AuditBundleEnvelope       | 7 years; set at compaction time |
| `lick_signature`     | text          | HMAC-SHA256 envelope signature                       | 7 years; verified at admission |
| `rsa_signature`      | text          | RSA-4096 transaction signature                       | 7 years; verified at chain write |
| `recorded_at`        | timestamptz   | Timestamp of capture or state change                 | 7 years; UTC; NTP-synchronised |
| `anchor_resolved_at` | timestamptz   | Timestamp of anchor SLO resolution                   | 7 years; null while pending |
| `retention_class`    | varchar(32)   | Asset class governing retention schedule             | 7 years; drives ProofRetentionPolicy |
| `root_commit_window` | timestamptz   | Start timestamp of the 15-minute commit window       | 7 years; set by RootCommitSchedule |
| `bundle_hash`        | varchar(64)   | SHA-256 hash of the enclosing AuditBundleEnvelope    | 7 years; set at compaction time |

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
GET  /v1/double-anchor-proofs/korechain/chain-integrity/check
POST /v1/double-anchor-proofs/korechain/root/commit
```

#### 4.1.5 Architect-perspective design analysis

**Decision: SHA-256 with domain separation for Merkle tree hashing.** SHA-256 is selected as the hash function for all Merkle tree operations in compliance with NIST SP 800-107. Domain separation prefixes (`0x00` for leaf nodes, `0x01` for internal nodes) prevent second-preimage attacks in which an adversary might substitute a leaf hash for an internal node hash. This construction is consistent with RFC 6962, Section 2.1. The decision is documented in ADR-001.

**Decision: Binary Merkle tree over balanced-arity alternatives.** The binary topology was chosen over ternary and higher-arity alternatives because: (a) it minimises the proof path length in terms of hash operations per proof; (b) it is the canonical topology specified by RFC 6962; (c) it simplifies the `ForensicReplayKit` replay logic by avoiding variable-arity branching. An ternary tree would reduce tree depth by log(3)/log(2) ≈ 1.58 but would require the verifier to process up to twice as many sibling hashes per level, increasing proof verification time without meaningful security benefit.

**Decision: 15-minute RootCommitSchedule interval.** The 15-minute interval balances three competing constraints: (a) the write-path SLO (90 seconds) — events committed near the end of a window must resolve before the window closes; (b) the dispute resolution window — a dispute resolution must be initiable within one hour of event submission for standard corridors, which requires root commits at intervals shorter than one hour; (c) KoreChain resource cost — more frequent root commits increase the on-chain anchoring cost linearly. At 15 minutes, the anchor cost is four times per hour per corridor; at 5 minutes it would be twelve. The 15-minute choice is the sovereign-ratified optimum.

**Decision: HMAC-SHA256 at envelope level, RSA-4096 at transaction level.** Two-layer signing is mandated because: (a) HMAC-SHA256 provides fast, symmetric envelope integrity — suitable for high-throughput write paths; (b) RSA-4096 provides asymmetric non-repudiation at the transaction level — necessary because the signing party must be verifiable by a third party who does not share a symmetric secret. The combination satisfies both the LICK specification and ISO/IEC 27037 non-repudiation requirements without imposing RSA-4096 latency on every envelope.

**Topology options for double-anchor architecture.** The Architect must select from four recognised topologies for any corridor:

- **Topology A (in-process synchronous).** The database write and the chain anchor are issued within a single synchronous transaction. Atomicity is native; throughput is limited by the chain write latency. Suitable for low-throughput corridors where the chain write SLO is reliably met.

- **Topology B (out-of-process synchronous).** The database write is committed synchronously; the chain anchor is issued via a synchronous inter-process call before the receipt is returned. This separates infrastructure concerns while preserving synchronous semantics. Suitable for corridors where the chain node is on separate hardware but throughput is moderate.

- **Topology C (async queue with at-least-once delivery).** The database write is committed synchronously; the chain anchor request is placed on a durable queue. A provisional `DoubleAnchorReceipt` is returned immediately; the receipt is confirmed on anchor commitment. Suitable for high-throughput corridors where the write-path SLO cannot absorb chain write latency. The provisional state must be tracked and the confirmation must arrive within the SLO window.

- **Topology D (saga with compensating transaction).** Both the database write and the chain anchor are managed as saga steps with explicit compensating transactions. On failure of either step, the saga rolls back via the compensating transaction. Suitable for corridors requiring maximum resilience at the cost of implementation complexity. Topology D is mandated for all Basel Committee-classified bilateral confirmation corridors.

**Capacity planning for AnchorCompactor.** The `AnchorCompactor` must process all pending receipts within the 300-second compaction SLO. The capacity constraint is:

```
max_batch_size = floor( 300 * compactor_throughput_rps )
```

where `compactor_throughput_rps` is the compactor's processing rate in receipts per second. The sovereign reference compactor achieves approximately 500 receipts per second, yielding a maximum batch size of 150,000 receipts per 300-second window. At 8,000 events per 15-minute window (approximately 533 events per minute, approximately 8.9 events per second), the compactor processes one window's accumulation in approximately 16 seconds — well within the SLO. The capacity risk threshold is when event throughput exceeds 50,000 events per 15-minute window, at which point a second compactor instance should be provisioned.

---

### 4.2 KoreChain.Validators

#### 4.2.1 Purpose and charter

`KoreChain.Validators` is the independent validation layer whose charter is to attest to the correctness of the `KoreChain` anchor operations. It does not write to the chain; it reads from the chain and from the `HashChainLedger`, verifies that the two records are consistent, and co-signs the `AuditBundleEnvelope` records produced by the `AnchorCompactor`. The validation layer is the instrument by which the Kore Nation achieves the separation of concerns required under both the Basel Committee separation-of-duties doctrine and the ISO/IEC 27037 chain-of-custody requirement.

The validator layer must be deployed on infrastructure that is physically and network-separate from `KoreChain`. This is not a recommendation; it is an architectural invariant. A validation layer co-located with the anchor it validates provides no independent assurance.

#### 4.2.2 Subsystems table

| Subsystem / Component      | Role in the corridor                                                               | Constraint                         |
|----------------------------|------------------------------------------------------------------------------------|------------------------------------|
| `MerkleRoot`               | Validates re-derived root matches committed root                                    | Cross-verified against HashChainLedger |
| `InclusionProof`           | Constructs and verifies Merkle path for a given leaf                               | Path must satisfy RFC 6962         |
| `ProofRetentionPolicy`     | Holds and enforces the retention schedule per asset class                          | Minimum 7 years; Basel floor       |
| `ChainWitness`             | Co-signs anchor confirmations; participates in quorum                              | Separate LICK family from KoreChain |
| `DisputeResolutionPack`    | Assembles evidentiary bundle for formal dispute resolution                         | Must assemble within SLO           |
| `ProofPortal`              | Read-only proof API emitting proofs under entitlement and rate-limit               | Rate-limited at entitlement level  |
| `AuditBundleEnvelope`      | Receives and validates bundles from KoreChain AnchorCompactor                     | Must validate before co-signing    |
| `ForensicReplayKit`        | Replays proof derivation from raw ledger data; deployed outside primary domain      | Throughput ≥ 200 events/second     |
| `WitnessLedger`            | Append-only record of witness attestations and revocation events                   | Hash-chained; retained 7 years     |

#### 4.2.3 Canonical data model

| Field                    | Type          | Meaning                                                  | Retention                     |
|--------------------------|---------------|----------------------------------------------------------|-------------------------------|
| `validator_id`           | UUIDv4 PK     | Primary identifier for the validation record             | 7 years; immutable            |
| `anchor_ref`             | varchar(128)  | Reference to the KoreChain anchor being validated        | 7 years                       |
| `merkle_root_expected`   | varchar(64)   | Expected MerkleRoot as re-derived by the validator       | 7 years                       |
| `merkle_root_committed`  | varchar(64)   | MerkleRoot as committed to KoreChain                     | 7 years                       |
| `root_match`             | boolean       | True if both roots match                                 | 7 years                       |
| `validation_status`      | varchar(32)   | PENDING / PASS / FAIL / DISPUTED                         | 7 years                       |
| `quorum_threshold`       | smallint      | Minimum witnesses required for this corridor             | 7 years                       |
| `quorum_concurred`       | smallint      | Number of witnesses who concurred                        | 7 years                       |
| `quorum_met`             | boolean       | True if concurred >= threshold                           | 7 years                       |
| `retention_class`        | varchar(32)   | Asset class governing retention schedule                 | 7 years                       |
| `retention_expires_at`   | timestamptz   | Calculated expiry of the retention window                | 7 years; must be >= 7 years   |
| `witness_set_ref`        | varchar(256)  | Reference to the WitnessLedger entry for this cycle      | 7 years                       |
| `lick_signature`         | text          | HMAC-SHA256 validator envelope signature                 | 7 years                       |
| `validated_at`           | timestamptz   | Timestamp of validation completion                       | 7 years; UTC                  |
| `proof_policy_version`   | varchar(32)   | Version of the ProofRetentionPolicy applied              | 7 years                       |

#### 4.2.4 Sovereign API surfaces

```
GET  /v1/double-anchor-proofs/validators/status
GET  /v1/double-anchor-proofs/validators/proof/inclusion/{leaf_id}
GET  /v1/double-anchor-proofs/validators/proof/exclusion/{claimed_leaf_id}
POST /v1/double-anchor-proofs/validators/validate/{anchor_ref}
GET  /v1/double-anchor-proofs/validators/retention-policy/{corridor_ref}
POST /v1/double-anchor-proofs/validators/retention-policy/update
GET  /v1/double-anchor-proofs/validators/witness/quorum/{cycle_ref}
POST /v1/double-anchor-proofs/validators/witness/attest/{bundle_ref}
GET  /v1/double-anchor-proofs/validators/dispute/{dispute_ref}
POST /v1/double-anchor-proofs/validators/dispute/assemble
GET  /v1/double-anchor-proofs/validators/replay/{leaf_id}
POST /v1/double-anchor-proofs/validators/revoke/{proof_id}
GET  /v1/double-anchor-proofs/validators/witness-ledger/{corridor_ref}
POST /v1/double-anchor-proofs/validators/integrity-check
```

#### 4.2.5 Architect-perspective design analysis

**ChainWitness quorum configuration.** The quorum configuration is the most consequential design decision in the `KoreChain.Validators` module. The four recognised quorum classifications are:

| Classification | Minimum Concurring Witnesses | Regulatory Association                   |
|----------------|------------------------------|------------------------------------------|
| Minimum        | 1 of N                       | Internal audit; non-regulated corridors  |
| Standard       | 2 of N (N ≥ 3)               | ISO 20022 reporting; standard corridors  |
| Elevated       | 3 of N (N ≥ 5)               | Basel Committee prudential; regulated    |
| Maximum        | 4 of N (N ≥ 6)               | Sovereign tribunal; cross-border         |

The trade-offs between these classifications are availability versus assurance. A higher threshold provides stronger non-repudiation assurance but increases the probability that a quorum cannot be achieved during a network partition or node failure. The Architect must calculate the availability probability of the quorum for the expected witness availability profile.

For a 3-of-5 Elevated quorum with witnesses distributed across two availability zones (three in Zone A, two in Zone B), the quorum remains intact on the failure of any two witnesses, including both witnesses in Zone B. However, the failure of all three Zone A witnesses reduces available witnesses to two, below the threshold of three. This scenario must be documented as a degraded quorum contingency in the relevant ADR, and the corridor's operating manual must define the degraded attestation format and the notification obligations.

**ProofRetentionPolicy enforcement separation.** The `KoreChain.Validators` module holds the `ProofRetentionPolicy` and is the only module permitted to issue clearance for the `AnchorCompactor` to compact records. This separation ensures that no single module controls both the compaction action and the retention constraint. An `AnchorCompactor` that could read and modify the `ProofRetentionPolicy` would be able to compact records before their retention period expires.

**ForensicReplayKit deployment doctrine.** The `ForensicReplayKit` must be deployed outside the primary failure domain of both `KoreChain` and `KoreChain.Validators`. This is not merely for availability; it is for evidentiary independence. A `ForensicReplayKit` that shares its infrastructure with the chain being replayed cannot be used to attest to the integrity of that chain in a dispute — the replay output would not constitute independent evidence. The correct deployment is a geographically distinct replica environment with read-only access to both KoreChain and the `HashChainLedger`.

**Deferred co-signature protocol.** When one or more `ChainWitness` nodes are temporarily unreachable but the remaining nodes meet the quorum threshold, the compaction proceeds at the available quorum. The absent nodes must, on reconnection, verify the `AuditBundleEnvelope` hash for the missed cycle and co-sign it within 30 minutes. The deferred co-signatures are appended to the `WitnessLedger` with reconnection timestamps. This protocol is documented in ADR-002.

---

### 4.3 PostgreSQL (Fabric.Data)

#### 4.3.1 Purpose and charter

PostgreSQL (Fabric.Data) is the database-side anchor in the double-anchor pair. Its charter is to maintain the `HashChainLedger` (the append-only, SHA-256-chained record of all anchored events) and the `WitnessLedger` (the append-only record of all witness attestations and revocation events), and to provide the read path for the `ProofPortal`. The database layer is the forensic foundation: in any dispute or regulatory inspection, the `HashChainLedger` is the primary local record, and its integrity against the KoreChain anchor is the primary verification step.

The Architect must design the Fabric.Data deployment for three operational realities: (a) high-throughput write ingestion during peak settlement windows; (b) high-throughput read queries during regulatory audit cycles; and (c) long-term retention management across hot, warm, and cold storage tiers. These three realities impose conflicting storage and indexing requirements that the Architect must resolve explicitly in the storage tier ADR.

#### 4.3.2 Subsystems table

| Subsystem / Component   | Role in the corridor                                                              | Constraint                          |
|-------------------------|-----------------------------------------------------------------------------------|-------------------------------------|
| `HashChainLedger`       | SHA-256 forward-chained audit log of all anchored events                          | No row deletions; 7-year retention  |
| `WitnessLedger`         | Append-only record of ChainWitness attestations and revocation events             | No row deletions; 7-year retention  |
| `InclusionProof`        | Read path: queries the HashChainLedger to return the Merkle path for a leaf       | Must respond within proof-query SLO |
| `ExclusionProof`        | Read path: queries sorted leaf set to produce RFC 6962 non-inclusion proof        | Must respond within proof-query SLO |
| `ProofRevocation`       | Append-only revocation record; does not alter the original proof row              | No DELETE on HashChainLedger        |
| `ProofPortal`           | Public-facing read API with entitlement and rate-limit enforcement                | Read-only; replica pool             |
| `AuditBundleEnvelope`   | References to compacted bundles stored in KoreChain; local metadata for query     | Metadata only; full bundle on chain |

#### 4.3.3 Canonical data model (HashChainLedger)

| Field               | Type          | Meaning                                                  | Retention                     |
|---------------------|---------------|----------------------------------------------------------|-------------------------------|
| `hcl_row_id`        | bigserial PK  | Monotonically increasing row sequence number             | 7 years; immutable            |
| `corridor_ref`      | varchar(64)   | Corridor identifier                                      | 7 years                       |
| `event_id`          | UUIDv4        | Business event identifier                                | 7 years                       |
| `event_payload_hash`| varchar(64)   | SHA-256 hash of the event payload                        | 7 years                       |
| `prev_row_hash`     | varchar(64)   | SHA-256 hash of the preceding row (chain link)           | 7 years; genesis row is zero-hash |
| `this_row_hash`     | varchar(64)   | SHA-256 hash of this row (hash of payload_hash + prev_row_hash) | 7 years             |
| `merkle_leaf_pos`   | integer       | Position of this event in the current MerkleRoot window  | 7 years                       |
| `merkle_root_ref`   | varchar(128)  | Reference to the MerkleRoot that covers this event       | 7 years; set at root commit   |
| `anchor_tx_id`      | varchar(128)  | KoreChain transaction reference for this event           | 7 years; from DoubleAnchorReceipt |
| `retention_class`   | varchar(32)   | Asset class governing retention schedule                 | 7 years                       |
| `hot_until`         | timestamptz   | End of hot storage tier for this row                     | 7 years                       |
| `warm_until`        | timestamptz   | End of warm storage tier for this row                    | 7 years                       |
| `cold_archive_ref`  | varchar(256)  | Storage reference after warm tier expiry                 | 7 years                       |
| `recorded_at`       | timestamptz   | Timestamp of row insertion                               | 7 years; UTC                  |
| `revocation_ref`    | varchar(128)  | Reference to revocation record if proof is revoked       | 7 years; null if not revoked  |

#### 4.3.4 Sovereign API surfaces

```
GET  /v1/double-anchor-proofs/fabric-data/status
GET  /v1/double-anchor-proofs/fabric-data/ledger/row/{hcl_row_id}
GET  /v1/double-anchor-proofs/fabric-data/ledger/event/{event_id}
GET  /v1/double-anchor-proofs/fabric-data/proof/inclusion/{event_id}
GET  /v1/double-anchor-proofs/fabric-data/proof/exclusion/{claimed_event_id}
GET  /v1/double-anchor-proofs/fabric-data/witness-ledger/{corridor_ref}
POST /v1/double-anchor-proofs/fabric-data/revoke/{proof_id}
GET  /v1/double-anchor-proofs/fabric-data/integrity/check/{window_start}/{window_end}
GET  /v1/double-anchor-proofs/fabric-data/retention-status/{corridor_ref}
POST /v1/double-anchor-proofs/fabric-data/archive/tier-transition
GET  /v1/double-anchor-proofs/fabric-data/portal/query
GET  /v1/double-anchor-proofs/fabric-data/portal/audit-bundle/{cycle_ref}
```

#### 4.3.5 Architect-perspective design analysis

**Storage tier architecture.** The sovereign minimum retention of seven years combined with the high write throughput of a busy settlement corridor makes storage tier planning a first-class architectural concern. The reference design specifies three tiers:

- **Hot tier (0 to 90 days).** All rows remain in the primary PostgreSQL instance. All proof queries are served from hot tier. Hot tier must be sized to absorb peak write throughput plus the peak read throughput of both operational queries and audit queries. Indexing must cover both patterns.

- **Warm tier (90 days to 3 years).** Rows are migrated to a compressed, lower-cost PostgreSQL tablespace or a read-replica pool optimised for range queries. Proof queries against warm-tier rows are served with a defined latency tolerance (typically 2 seconds versus the hot-tier sub-second response).

- **Cold archive tier (3 years to 7 years and beyond).** Rows are exported to immutable object storage (encrypted, access-logged) with a defined retrieval SLO for forensic retrieval (typically 24 hours). Cold archive retrieval is exclusively via `ForensicReplayKit`; direct SQL queries against cold archive are not supported.

**Index design for dual query patterns.** The `HashChainLedger` must support two distinct query patterns: operational queries (look up a specific event by `event_id` or `anchor_tx_id`) and audit queries (range scan by `corridor_ref`, `retention_class`, and `recorded_at`). A single B-tree index on `event_id` is insufficient for the audit query pattern. The Architect must specify a compound index on `(corridor_ref, retention_class, recorded_at)` in addition to the primary key index, and a partial index on `(anchor_tx_id)` for the anchor lookup path. This index strategy is governed by the storage tier ADR.

**HashChainLedger row integrity design.** Every row carries `prev_row_hash` and `this_row_hash`. The integrity of the chain is verified by re-hashing all rows from genesis and confirming that each `this_row_hash` equals SHA-256(`prev_row_hash` || `event_payload_hash`). The Architect must design the integrity check cadence: sovereign doctrine requires a full incremental integrity check at least once per 24 hours. The check is executed by `KoreChain.Validators` against the Fabric.Data read replica; it does not touch the primary instance.

**ProofRevocation implementation.** The `ProofRevocation` surface appends a revocation record to the `WitnessLedger` and sets the `revocation_ref` field on the relevant `HashChainLedger` row. The original row data is not modified. The `ProofPortal` API checks the `revocation_ref` field on every `InclusionProof` response and includes a revocation notice in the response body if the field is non-null. The revocation record must include: the revocation timestamp, the revoking authority identifier (the LICK-signed identity of the Architect of Record who approved the revocation), the stated reason, and the Board approval reference if the revocation was outside the two permitted conditions.

**Cross-module integration architecture.** The three modules interact across four integration points: (a) `KoreChain` writes `DoubleAnchorReceipt` records that reference `HashChainLedger` row IDs — the row IDs must be allocated atomically with the database write to avoid gaps; (b) `KoreChain.Validators` reads both the `MerkleRoot` from `KoreChain` and the corresponding rows from `HashChainLedger` to perform the cross-layer validation — these two reads must be temporally consistent; (c) `KoreChain.AnchorCompactor` submits `AuditBundleEnvelope` metadata to `Fabric.Data` for local query storage; (d) `KoreChain.Validators.ProofPortal` reads from `Fabric.Data` exclusively and never writes. The Architect must design the consistency model for point (b): a clock skew between the KoreChain anchor timestamp and the `HashChainLedger` recorded_at timestamp must be bounded to less than 500 milliseconds, enforced by NTP synchronisation with an alert on drift exceeding 100 milliseconds.

---

## 5. Architecture Patterns

### 5.1 Double-anchor topology variants

The Architect must select the topology that matches the corridor's throughput profile, availability requirements, and regulatory classification. The four topology options (A, B, C, D) are described in Section 4.1.5. This section addresses the comparative analysis that governs the selection.

**Single-AnchorCompactor topology.** For corridors with peak throughput below 10,000 events per 15-minute window, a single `AnchorCompactor` instance is sufficient. The compactor is deployed adjacent to `KoreChain` but on separate infrastructure. The compactor reads from the `KoreChain` pending anchor queue and writes to the `AuditBundleEnvelope` registry. A single instance is simpler to monitor and simpler to scale manually if throughput increases. Its failure is visible immediately because no compaction cycles complete; the sentinel alert fires within one missed compaction interval.

**Distributed AnchorCompactor topology.** For corridors with peak throughput above 10,000 events per 15-minute window, or for corridors with availability requirements that preclude a single-instance compactor, two or more compactor instances are deployed. Each instance processes a partitioned subset of the anchor queue, determined by a consistent hashing scheme over the `corridor_ref`. The distributed topology increases throughput linearly with instance count but requires a coordinator to prevent double-compaction of the same receipt. The coordinator introduces a dependency; the Architect must design the coordinator's DR posture. The distributed topology is governed by ADR-003.

### 5.2 Proof-chain design patterns

**Linear proof chain.** In the linear pattern, each `HashChainLedger` row carries the hash of the immediately preceding row, forming a single, unbroken chain from genesis to the current state. This is the reference design. It is simple to verify (O(n) scan from any starting point), simple to replay, and simple to audit. Its weakness is that the integrity check must scan the entire chain from genesis to verify the current state, or must maintain checkpoint hashes at periodic intervals.

**Tree-of-chains pattern.** In the tree pattern, the `HashChainLedger` is partitioned into per-corridor sub-chains, each with its own genesis row. The roots of the sub-chains are then chained together into a corridor-level summary chain. This reduces the per-corridor integrity check to O(n/k) where k is the number of corridors, but introduces an additional structural layer that the `ForensicReplayKit` must understand. This pattern is considered for multi-corridor deployments with ten or more active corridors but is not the reference design for single-corridor or small-deployment scenarios.

### 5.3 ChainWitness quorum configuration trade-offs

The quorum configuration is a trade-off between assurance strength and availability. The following analysis covers the three most common configurations:

**3-of-5 Elevated quorum.** This is the sovereign reference configuration for Basel Committee-classified corridors. With five witnesses distributed across two availability zones, the quorum tolerates the complete failure of either zone (as long as the surviving zone has at least three witnesses) or the failure of any two individual witnesses regardless of zone. The availability probability for a 3-of-5 quorum with individual witness availability of 0.99 is approximately 0.9999, computed as the cumulative binomial probability of three or more successes from five trials. This is the minimum configuration for the Elevated classification.

**2-of-3 Standard quorum.** For corridors classified at the Standard level, the 2-of-3 configuration provides simple, two-zone redundancy: one witness per zone plus a third as a tiebreaker. The availability probability for 2-of-3 at 0.99 individual availability is approximately 0.9999. While numerically similar to 3-of-5, the assurance level is lower because the minimum threshold is two-thirds of the witness set (versus three-fifths for 3-of-5), meaning a single witness compromise is more consequential.

**4-of-7 Maximum quorum.** For sovereign tribunal or cross-border corridors, a 4-of-7 quorum provides the highest resilience: the quorum can lose any three witnesses and still attest. The availability probability at 0.99 individual witness availability is approximately 0.9999999. The trade-off is operational complexity: seven witnesses require governance overhead (key management, availability monitoring, and deferred co-signature tracking for up to three absent witnesses per cycle). This configuration is reserved for the Maximum classification.

### 5.4 Disaster recovery design

**Scenario: proof loss (HashChainLedger rows deleted).** The DR procedure follows the replay-before-restore principle: invoke `ForensicReplayKit` against KoreChain anchors to re-derive the deleted rows; insert the re-derived rows at the correct chain position; run a full incremental integrity check to verify continuity; post-recovery verify a sample of affected events. The RTO is governed by the `ForensicReplayKit` throughput: at 200 events per second, 92,160 events (48 hours at 8,000 events per hour) take approximately 460 seconds to re-derive. The declared RTO must account for this plus the overhead of the integrity check and verification steps.

**Scenario: anchor failure (KoreChain anchor node unavailable).** The DR procedure is: (a) escalate to Sentinel; (b) all pending `DoubleAnchorReceipt` records remain in `anchor_pending=true` state; (c) the `HashChainLedger` continues to accept writes, preserving the database-side anchor; (d) on restoration of the KoreChain node, the `AnchorCompactor` processes all `anchor_pending=true` records in a single compaction cycle under the SLO extension protocol (an emergency compaction SLO of 600 seconds is permitted under Board approval). No events are lost; evidence is temporarily unanchored but the database chain remains intact.

**Scenario: ForensicReplayKit unavailable.** If the `ForensicReplayKit` is unavailable during a DR event, the replay capability is suspended. This does not immediately compromise the evidence integrity of intact records, but it means that any dispute involving the affected time window cannot be resolved until the replay toolkit is restored. The Architect must document the maximum acceptable `ForensicReplayKit` downtime window (sovereign doctrine: four hours) and the escalation path if the downtime exceeds that window. A second `ForensicReplayKit` instance must be deployed outside the primary failure domain to prevent the single-point DR dependency.

---

## 6. Architecture Decision Records

### 6.1 ADR-001: ChainWitness Quorum Selection

**Context.** The corridor `CORRIDOR-REGEN-09` carries regulated securities under Basel Committee treatment. The sovereign architecture requires `ChainWitness` attestation for all `AuditBundleEnvelope` records. A quorum threshold must be selected that satisfies the Basel Committee Elevated requirement while remaining operationally achievable under the corridor's infrastructure constraints (two availability zones, maximum five witness nodes).

**Options Considered.**
1. 2-of-3 Standard quorum (three witnesses, two zones). Does not satisfy the Elevated requirement for Basel Committee corridors.
2. 3-of-5 Elevated quorum (five witnesses, two zones: three in Zone A, two in Zone B). Satisfies Elevated requirement; tolerates the failure of any two witnesses.
3. 4-of-7 Maximum quorum (seven witnesses, three zones). Exceeds the Elevated requirement; operationally feasible but introduces governance overhead for two additional witness nodes.

**Decision.** Option 2 (3-of-5 Elevated quorum) is adopted. The 3-of-5 configuration exactly satisfies the Elevated classification minimum, is achievable within the two-zone constraint, and introduces no unnecessary governance overhead.

**Consequences.**
- The corridor is compliant with the Basel Committee Elevated quorum requirement.
- A Zone A total failure reduces available witnesses to two (both in Zone B), which is below the threshold of three. This degraded quorum scenario is documented as a contingency: on Zone A failure, an automatic Board notification is issued and a 24-hour window is opened to restore Zone A or register a sixth witness. During this window, a degraded attestation format (2-of-5, Standard classification) is used with Board awareness.
- The Zone B failure scenario (both Zone B witnesses unreachable) leaves three Zone A witnesses available, exactly meeting the threshold. This is operationally valid but at the threshold margin; the Architect of Record must be alerted automatically.

---

### 6.2 ADR-002: AnchorCompactor Deployment Topology

**Context.** The `AnchorCompactor` for `CORRIDOR-REGEN-09` must process up to 12,000 events per 15-minute window within the 300-second compaction SLO. A deployment topology must be selected. Two options are available: single-instance deployment adjacent to `KoreChain`, or dual-instance deployment with a consistent hashing coordinator.

**Options Considered.**
1. Single-instance compactor. Simpler to deploy and monitor; failure is immediately visible. Maximum tested throughput is 500 receipts per second (150,000 per 300-second window), which is sufficient for 12,000 events per 15-minute window. Does not provide high availability.
2. Dual-instance compactor with consistent hashing coordinator. Higher availability; horizontal throughput scaling. Introduces coordinator as a dependency; coordinator failure stops both instances.
3. Dual-instance compactor with leader election. Higher availability without a coordinator dependency. Leader election latency adds up to 30 seconds of downtime on primary failure; this is within the compaction SLO extension protocol.

**Decision.** Option 3 (dual-instance with leader election) is adopted for `CORRIDOR-REGEN-09`. The peak throughput of 12,000 events per 15-minute window is within the single-instance capacity ceiling, but the dual-instance design provides availability resilience for a Basel Committee-classified corridor. Leader election latency is acceptable under the SLO extension protocol.

**Consequences.**
- The corridor achieves compaction high availability with no coordinator dependency.
- Leader election adds up to 30 seconds of compaction pause on primary failure; the corridor's operating manual documents this as expected behaviour.
- On throughput growth beyond 50,000 events per 15-minute window, the design transitions to a sharded multi-instance topology governed by a successor ADR.

---

### 6.3 ADR-003: ProofRetentionPolicy Storage Tiering

**Context.** The `HashChainLedger` for `CORRIDOR-REGEN-09` will accumulate approximately 504 million rows over seven years at a sustained throughput of 8,000 events per hour. Three storage tiers are available: hot (primary PostgreSQL instance), warm (compressed replica), and cold archive (immutable object storage). The tier boundaries and transition triggers must be specified.

**Options Considered.**
1. Hot-only (all rows on primary for 7 years). Highest query performance; highest storage cost. At an estimated 2 KB per row, seven years of accumulation requires approximately 1 TB of primary PostgreSQL storage. Operationally simple but prohibitively expensive for large corridors.
2. Hot/warm (2-tier: hot 90 days, warm 7 years). Reduces hot storage to approximately 35 GB at peak; warm tier uses compressed columnar storage at approximately 200 GB. Cold retrieval not supported; all rows remain SQL-queryable. Suitable for corridors with active forensic query requirements throughout the retention window.
3. Hot/warm/cold (3-tier: hot 90 days, warm 3 years, cold archive 4 years to deletion). Reduces warm tier to approximately 100 GB; cold archive compresses further to approximately 20 GB. Cold retrieval via `ForensicReplayKit` only; SQL queries against cold tier not supported. Annual cold archive retrieval test is required.

**Decision.** Option 3 (3-tier: hot/warm/cold) is adopted. The cold archive tier is operationally justified by the 7-year retention minimum: beyond the 3-year warm tier, the probability of a forensic query against historical records is low and the retrieval time tolerance is measured in hours, not seconds. The cold archive tier must be tested annually per ISO/IEC 27037 digital evidence preservation obligations.

**Consequences.**
- Storage cost is substantially reduced versus hot-only and hot/warm designs.
- Forensic queries against cold-tier data require `ForensicReplayKit` invocation and a 24-hour retrieval SLO.
- Annual cold archive retrieval test must be scheduled and documented. Failure to conduct the annual test is a compliance gap under ISO/IEC 27037.
- The tier transition logic is automated by a daily scheduled job in the `Fabric.Data` deployment; manual intervention is only required on retrieval failure.

---

## 7. Compliance Architecture Obligations

### 7.1 Obligations table

| Regulatory Anchor  | Pillar         | Concept(s)                                    | Architect Obligation                                                                                                   |
|--------------------|----------------|-----------------------------------------------|------------------------------------------------------------------------------------------------------------------------|
| ISO 20022          | Pillar 1, 5    | DoubleAnchorReceipt, AuditBundleEnvelope      | Design the intake API to validate ISO 20022 message schema at the boundary; `DoubleAnchorReceipt` must carry the ISO 20022 message identifier in the `evidence_ref` field. |
| ISO 20022          | Pillar 6       | HashChainLedger                               | The `corridor_ref` in `HashChainLedger` must map to the ISO 20022 channel identifier for audit traceability.           |
| Basel Committee    | Pillar 4, 5    | ProofRetentionPolicy, AuditBundleEnvelope     | Retention must be a minimum of 7 years for all Basel-classified asset classes; `AuditBundleEnvelope` must carry the Basel corridor classification. |
| Basel Committee    | Pillar 2, 6    | ChainWitness, MerkleRoot                      | `ChainWitness` quorum must be Elevated (3-of-5 minimum) for all Basel-classified corridors; quorum configuration must be ratified in an ADR. |
| NIST SP 800-107    | Pillar 2, 3    | MerkleRoot, InclusionProof, ExclusionProof    | SHA-256 with 0x00/0x01 domain separation is the sole permitted Merkle hash function; hash function must be reviewed at each NIST 5-year SHA-2 assessment cycle. |
| NIST SP 800-107    | Pillar 6       | HashChainLedger                               | `this_row_hash` and `prev_row_hash` must be computed with SHA-256; no deprecated hash function (SHA-1, MD5) may appear in any chain field. |
| RFC 6962           | Pillar 3       | InclusionProof, ExclusionProof                | Proof path construction must follow RFC 6962, Section 2.1 for inclusion proofs and Section 2.2 for non-inclusion proofs; binary tree topology mandated. |
| RFC 6962           | Pillar 2       | MerkleRoot, RootCommitSchedule                | Root commit timing must be documented in a `RootCommitSchedule` ADR; consistency proofs between successive roots must be producible on demand. |
| ISO/IEC 27037      | Pillar 5, 6    | WitnessLedger, AuditBundleEnvelope            | `AuditBundleEnvelope` production and submission must satisfy ISO/IEC 27037 chain-of-custody requirements; `WitnessLedger` is the primary governance evidence artefact. |
| ISO/IEC 27037      | Pillar 4       | ProofRevocation, ForensicReplayKit            | `ProofRevocation` must not destroy original proof records; `ForensicReplayKit` must be deployed outside the primary failure domain; annual cold archive retrieval test is mandatory. |

### 7.2 Architect role obligations

| Obligation                                                                              | Governing Standard       | Frequency                  |
|-----------------------------------------------------------------------------------------|--------------------------|----------------------------|
| Ratify all ADRs governing corridor proof infrastructure before first settlement event    | Sovereign doctrine       | Per corridor opening       |
| Verify ChainWitness quorum configuration against regulatory classification               | Basel Committee          | Per corridor opening; after any quorum change |
| Review ProofRetentionPolicy for compliance with 7-year minimum                          | Basel Committee          | Annual; on asset class change |
| Confirm cold archive retrieval test has been conducted                                  | ISO/IEC 27037            | Annual                     |
| Sign off hash function review at each NIST SP 800-107 5-year assessment cycle           | NIST SP 800-107          | Every 5 years              |
| Participate in Sovereign Proof Review Panel sessions                                    | Sovereign doctrine       | Quarterly                  |
| Produce compliance architecture report for each corridor triennial renewal              | Sovereign doctrine       | Triennial per corridor     |
| Declare RTO and RPO for every DR scenario in the corridor operating manual              | ISO/IEC 27037            | Per corridor; updated on any DR plan change |

---

## 8. Failure-Mode-to-Design-Remedy Matrix

| Failure Mode                               | Root Cause                                    | Design Remedy                                                                          | Governing ADR  |
|--------------------------------------------|-----------------------------------------------|----------------------------------------------------------------------------------------|----------------|
| DoubleAnchorReceipt non-atomicity          | Missing transactional framing                 | Wrap both writes in sovereign transaction context; rollback on either failure           | ADR-001        |
| MerkleRoot without anchor_tx_id            | RootCommitSchedule misconfiguration           | Enforce SLO alerting on anchor_pending=true past the 15-minute window boundary         | ADR-002        |
| InclusionProof non-reproducible            | Raw leaf data not retained                    | HashChainLedger retention enforced for 7 years minimum; cold archive test annual       | ADR-003        |
| ExclusionProof false positive              | Missing domain separation in tree hash        | 0x00 leaf prefix and 0x01 interior node prefix mandated; verified at SHA-256 impl layer | ADR-001       |
| ChainWitness quorum failure                | Insufficient witness N count or zone spread   | Elevated quorum (3-of-5) with explicit zone distribution documented in ADR             | ADR-001        |
| ProofRevocation breaks chain               | Proof row deleted rather than revoked         | ProofRevocation surface: no DELETE verb; revocation appends to WitnessLedger           | Sovereign doctrine |
| AnchorCompactor over-accumulation          | No scale triggers; fixed batch size           | Scale triggers at 2x batch size; leader election dual-instance; SLO extension protocol | ADR-002        |
| HashChainLedger tamper undetected          | No periodic integrity check                   | Daily incremental integrity check by KoreChain.Validators; Sentinel alert on failure    | Sovereign doctrine |
| ProofRetentionPolicy enforcement failure   | Compactor and retention policy in same module | Separation: KoreChain.Validators holds ProofRetentionPolicy; KoreChain cannot self-clear | Sovereign doctrine |
| KoreChain / Validators co-location         | Cost pressure circumventing invariant         | Architectural invariant verified at provision time; co-location fails deployment gate   | ADR-001        |
| ForensicReplayKit unavailable at DR        | Single instance in primary failure domain     | Second ForensicReplayKit deployed outside primary domain; 4-hour downtime SLA           | ADR-003        |

---

## 9. SLO and Performance Reference

### 9.1 Sovereign SLO table

| SLO Name | Value | Measured From | Measured To | Breach Action |
|---|---|---|---|---|
| Write-path SLO | 90 seconds | Event submission | `DoubleAnchorReceipt` issuance | Sentinel `CASE_OPEN`; anchor held in `anchor_pending=true` |
| Compaction SLO | 300 seconds | Compaction run start | Last `AuditBundleEnvelope` emitted | Sentinel escalation; SLO extension protocol activated |
| SLO extension (emergency) | 600 seconds | Compaction run start | Last envelope emitted | Board approval required; logged in ADR Registry |
| Root commit interval | 15 minutes | Window open | `MerkleRoot` committed | Alert if missed; all events in window held pending |
| Proof-query SLO (hot tier) | 5 seconds | `ProofPortal` query receipt | Proof returned | Logged as partial availability event |
| Proof-query SLO (warm tier) | 30 seconds | `ProofPortal` query receipt | Proof returned | Logged; no breach if tier is declared |
| ForensicReplayKit replay throughput | ≥ 200 events/second | Replay start | Last event re-derived | Alert if throughput falls below 100 events/second |
| ChainWitness deferred co-signature | 30 minutes | Reconnection | Co-signature appended | Sentinel alert if not co-signed within window |
| Dispute resolution (sync) | 90 seconds | Dispute received | `DisputeResolutionPack` returned | Escalate to Architect on-call |
| Dispute resolution (async) | 300 seconds | Dispute received | `DisputeResolutionPack` returned | Escalate to Architect on-call |
| Cold archive retrieval | 24 hours | Retrieval request | Data available | Logged in ISO/IEC 27037 retrieval register |
| Integrity check cadence | 24 hours | Previous check completion | Next check completion | Sentinel alert if check not started within window |

### 9.2 Capacity thresholds

| Threshold Name | Value | Trigger Action |
|---|---|---|
| Single-compactor capacity ceiling | 10,000 events per 15-minute window | Provision second compactor instance |
| Auto batch-size increase trigger | Queue depth exceeds 2× batch size | Increase batch size by 50% for current run |
| Sentinel escalation trigger | Queue depth exceeds 4× batch size | Open Sentinel case; alert Architect on-call |
| ForensicReplayKit throughput warning | < 100 events/second | Alert; review infrastructure allocation |
| Hot tier storage alert | > 80% of allocated hot tier | Trigger warm tier migration for oldest 20% of rows |
| Replication lag alert | > 120 seconds | Alert; check replication health |
| Replication lag critical | > 300 seconds | Sentinel `CASE_OPEN`; initiate manual sync |

### 9.3 Write-path SLO sizing rationale

The 90-second write-path SLO is set to satisfy three constraints simultaneously. First, the KoreChain anchor transaction must complete before the SLO expires; anchor transactions at the sovereign reference throughput complete within 30–60 seconds under normal conditions, leaving a 30-second margin. Second, the SLO must be short enough that the `RootCommitSchedule` 15-minute window can close with all events in the window having met their individual write-path SLO; 90 seconds is approximately 10% of the 15-minute window, which satisfies this constraint. Third, the SLO must be long enough that transient network latency events between `KoreChain` and `KoreChain.Validators` do not cause routine SLO breaches; 90 seconds provides this margin.

---

## 10. Examination Preparation

### 10.1 Architect-tier competency map

| Competency Domain | Examined Skill | Typical Question Type | Handbook Section |
|---|---|---|---|
| Topology selection | Select and justify double-anchor topology for a given corridor profile | Section B scenario | Section 4.1.5 |
| ADR authorship | Produce a ratifiable ADR for a design decision | Section C artefact inspection | Section 6 |
| Quorum configuration | Design ChainWitness quorum for regulatory classification | Section A; Section B | Sections 4.2.5, 5.3 |
| Capacity planning | Size AnchorCompactor for given throughput | Section A; Section B | Sections 4.1.5, 5.1 |
| Compliance architecture | Map design elements to regulatory anchors | Section A; Section D essay | Section 7 |
| Failure mode analysis | Identify failure modes and design remedies | Section A; Section C | Section 8 |
| Disaster recovery | Design DR architecture for declared RTO/RPO | Section B scenario | Section 5.4 |
| Storage tier design | Design HashChainLedger storage tiers for a given throughput | Section B; Section D | Section 4.3.5 |
| ProofRevocation | State permitted conditions; design revocation workflow | Section A | Sections 4.2.2, 4.3.2 |
| ForensicReplayKit | Describe replay architecture; state DR placement requirement | Section A | Section 4.2.5 |

### 10.2 High-value topics for Architect-tier examination

The following topics carry the highest examination weighting at the Architect tier. Candidates who cannot produce a continuous formal prose response to each of these prompts at the required depth are unlikely to pass Section B and Section D.

1. The four double-anchor topology options and the selection criteria for each. The Architect must be able to apply the selection criteria to a novel corridor specification and justify the selection against the corridor's throughput profile, bilateral confirmation requirement, and regulatory classification.

2. The ChainWitness quorum configuration trade-off analysis for 3-of-5 Elevated, 2-of-3 Standard, and 4-of-7 Maximum. The Architect must be able to compute the availability probability for each configuration and articulate the trade-off in formal prose.

3. The HashChainLedger storage tier architecture and the index design for dual query patterns. The Architect must be able to specify the three storage tiers, their boundary conditions, and the index strategy for both operational and audit query patterns.

4. The ProofRevocation workflow: the two permitted revocation conditions, the effect on existing AuditBundleEnvelope records, and the ProofPortal response behaviour. The Architect must be able to distinguish revocation from deletion and explain why deletion is architecturally prohibited.

5. The DR design for a primary-region failure: the sequence of steps, the role of the ForensicReplayKit, and the RTO calculation. The Architect must be able to specify the RTO for a given ForensicReplayKit throughput and RPO gap.

6. The compliance architecture obligations matrix: for each of the five regulatory anchors, the primary architecture obligations and the evidence artefact that demonstrates compliance. The Architect must be able to cite the anchor name, the obligation, and the artefact without reference materials.

### 10.3 Common examination errors at Architect tier

| Error | Why it is penalised | Correction |
|---|---|---|
| Stating topology selection without justification | The examination tests design reasoning, not design recall | State the criterion applied and how the corridor's profile satisfies it |
| Presenting a quorum configuration without availability analysis | The Board expects arithmetic support for architectural choices | State the binomial probability; identify the zone-failure scenario |
| ADR without all four fields | An ADR missing any field is not ratifiable | Use the four-field format: Context, Options, Decision, Consequences |
| Citing a regulatory anchor without naming the obligation | Partial citation is penalised | State the anchor, the specific obligation section, and the architecture element that satisfies it |
| DR plan without RTO calculation | The Board cannot accept an undeclared RTO | State the ForensicReplayKit throughput, the RPO gap estimate, and the resulting re-derivation time |
| Using bullet points for Section B/C/D responses | Sections B, C, and D require continuous formal prose | Convert bullet points to topic sentences with elaboration |
| Confusing InclusionProof with ExclusionProof | A mislabelled proof type is a marking failure | Memorise the precise definitions from Section 4.1.5 |

### 10.4 Revision checklist

1. Can you state the four topology options and the distinguishing architectural property of each?
2. Can you state the SLO values for write-path, compaction, and proof-query?
3. Can you produce a ratifiable ADR for the quorum configuration of a Basel Committee–classified corridor?
4. Can you explain the role of domain separation in the Merkle tree hash function?
5. Can you describe the three storage tiers and the transition triggers for a HashChainLedger?
6. Can you state the five regulatory anchors and the primary architecture obligation for each?
7. Can you design a DR plan that achieves a 30-minute RTO for a primary-region failure?
8. Can you identify all deficiencies in a non-conformant DoubleAnchorReceipt JSON artefact?
9. Can you state the two conditions under which ProofRevocation is permitted without Board approval?
10. Can you explain why co-location of KoreChain and KoreChain.Validators violates the separation-of-duties invariant?
11. Can you state the ProofRetentionPolicy minimum retention period and the regulatory anchor that mandates it?
12. Can you describe the ForensicReplayKit deployment requirements and the maximum acceptable downtime?

---

## 11. Cross-Module Integration Reference

### 11.1 Integration point matrix

| Integration Point | Source Module | Target Module | Consistency Requirement | SLO | Governing ADR |
|---|---|---|---|---|---|
| DoubleAnchorReceipt row ID allocation | Fabric.Data | KoreChain | Atomic; no gap | Write-path SLO | ADR-001 |
| MerkleRoot cross-layer validation | KoreChain | KoreChain.Validators | Temporally consistent; clock skew < 500ms | Root commit interval | ADR-002 |
| AuditBundleEnvelope metadata submission | KoreChain.AnchorCompactor | Fabric.Data | Synchronous; within compaction SLO | Compaction SLO | ADR-002 |
| ProofPortal read path | Fabric.Data | KoreChain.Validators.ProofPortal | Read-only; no writes from ProofPortal | Proof-query SLO | ADR-003 |
| HashChainLedger integrity check | Fabric.Data replica | KoreChain.Validators | Read-only; cadence 24 hours | 24-hour cadence | Sovereign doctrine |
| ProofRevocation propagation | Fabric.Data WitnessLedger | KoreChain.Validators.ProofPortal | Within 60 seconds of revocation event | 60 seconds | Sovereign doctrine |
| ForensicReplayKit read access | KoreChain + Fabric.Data | ForensicReplayKit (Region B) | Read-only; cross-region | Replay throughput SLO | ADR-003 |

### 11.2 Clock synchronisation requirement

All three modules must be NTP-synchronised to a common time source. The sovereign architecture requires that the clock skew between any two module instances does not exceed 100 milliseconds under normal operating conditions. An alert is raised if clock skew exceeds 100 milliseconds; a Sentinel case is opened if clock skew exceeds 500 milliseconds. The 500-millisecond threshold is the maximum permissible skew for the MerkleRoot cross-layer validation integration point; a skew greater than this value could cause a root commit to appear temporally inconsistent between KoreChain and KoreChain.Validators.

Clock skew is monitored by a dedicated NTP health check that runs every 60 seconds on all module instances. The health check result is published to the observability dashboard and stored in the corridor's operational log.

---

## 12. Glossary of Architect-Tier Terms

| Term | Definition |
|---|---|
| ADR | Architecture Decision Record. The canonical four-field document (Context, Options, Decision, Consequences) that governs every significant design decision in the proof infrastructure. |
| AnchorCompactor | The batch processing component that aggregates pending DoubleAnchorReceipt records into AuditBundleEnvelope objects. |
| AuditBundleEnvelope | The sealed, quorum-attested collection of DoubleAnchorReceipt records for a single compaction cycle. |
| Bond of Honour | The sovereign operating covenant binding all Architects to doctrine, non-repudiation, and immediate escalation of infractions. |
| ChainWitness | An independent node that co-signs anchor confirmations and participates in quorum attestation for AuditBundleEnvelope records. |
| Compaction SLO | The 300-second performance obligation for the AnchorCompactor to complete a batch compaction cycle. |
| DisputeResolutionPack | The bundle of evidentiary artefacts assembled by KoreChain.Validators in response to a formal dispute. |
| DoubleAnchorReceipt | The composite evidence record produced by simultaneous anchoring in the HashChainLedger and KoreChain. |
| ExclusionProof | An RFC 6962–compliant Merkle proof demonstrating the absence of a claimed event leaf from a committed root. |
| Fabric.Data | The PostgreSQL deployment that hosts the HashChainLedger and WitnessLedger for the corridor. |
| ForensicReplayKit | The replay and recovery toolset that re-derives proof records from raw chain anchors. |
| HashChainLedger | The PostgreSQL table recording each anchored event as a row in a SHA-256 forward-chained audit log. |
| InclusionProof | An RFC 6962–compliant Merkle path demonstrating that a specific event leaf is present in a committed root. |
| LICK | Layered Institutional Cryptographic Keychain. The sovereign signing specification mandating HMAC-SHA256 and RSA-4096. |
| MerkleRoot | The root node of the binary hash tree over all event leaves in a RootCommitSchedule window. |
| ProofPortal | The read-only API surface through which proofs are served to counterparties, auditors, and regulators. |
| ProofRetentionPolicy | The policy specifying retention schedules by asset class, with a sovereign minimum of seven years. |
| ProofRevocation | The sovereign act of withdrawing evidentiary validity of a proof without deleting the underlying record. |
| RootCommitSchedule | The cadence governance for Merkle root commits; canonical interval is 15 minutes. |
| WitnessLedger | The append-only PostgreSQL table recording ChainWitness attestations and revocation events. |
| Write-path SLO | The 90-second performance obligation for individual anchor writes from event submission to receipt issuance. |

---

## 13. Closing Statement

The KoreChain-DLT Double Anchor & Proofs Architect credential is the sovereign instrument by which the Kore Nation certifies that a practitioner can design, defend, and ratify the proof infrastructure on which the Kore Nation's sovereign evidence posture depends. The holder has demonstrated, under examination conditions equivalent to a live Board design review, the capacity to select topologies, configure quorums, plan compactor capacity, design DR architectures, and produce ratifiable ADRs that satisfy all five regulatory anchors of this track.

The Architect tier carries obligations beyond the examination itself: participation in the Sovereign Proof Review Panel, contribution to ADR ratification, and second-opinion signatory status for production proof infrastructure. These obligations are not aspirational; they are constitutive of the credential. An Architect who does not fulfil them is not operating at the credential tier they hold.

Re-attestation is required at 12-month abbreviated intervals and full renewal at 24 months. The credential is the holder's sovereign accountability instrument.

*End of handbook.*
