# KoreChain-DLT — Double Anchor & Proofs — Architect (KN-X-DLT-DAP) — Mock Examination

## 1. Abstract

This document constitutes the mock examination for the KoreChain-DLT Double Anchor & Proofs Architect credential (`KN-X-DLT-DAP`). It is issued in draft form for candidate preparation; the live examination will differ in question wording and scenario parameters while remaining in the same structural and difficulty register.

The examination is divided into four sections. Section A comprises twenty structured knowledge questions, each carrying five marks. Section B comprises three system-design scenarios, each carrying twenty-five marks. Section C comprises three artefact inspection questions, each carrying twenty marks. Section D comprises one extended design essay carrying thirty marks. Total marks available: 325. Pass mark: 225 (69.2%). Distinction: 280 (86.2%).

All model answers in this document are ratifiable as Architect-tier responses. Candidates are expected to produce equivalent depth in the live examination. Bullet-point answers are not acceptable for Section B, C, or D questions; all narrative responses must be in continuous, formal prose.

Time allowed: 4 hours 30 minutes. No pause is permitted. The Bond of Honour applies throughout.

## 2. Section A — Structured Knowledge Questions

*Twenty questions, five marks each. Marks are awarded for accuracy and for specificity of reference. Generic or paraphrased answers receive partial credit only.*

---

**A-01.** Define `DoubleAnchorReceipt` and state precisely what distinguishes it from a single-anchor receipt in the context of the KoreChain-DLT architecture.

**Model answer.**
A `DoubleAnchorReceipt` is the composite evidence record produced when a business event is simultaneously anchored in the PostgreSQL `HashChainLedger` (the database-layer anchor) and committed to the KoreChain (the chain-layer anchor). The receipt carries: the event payload hash, the `HashChainLedger` row identifier and hash-chain position, the KoreChain transaction identifier, the `MerkleRoot` under which the event leaf is included, the root commit timestamp, the bilateral confirmation status (where applicable), and the LICK signature of the issuing node.

A single-anchor receipt carries only one of the two anchors — either the chain record or the database record — and cannot be independently verified from the other layer. The defining property of a `DoubleAnchorReceipt` is that any verifier who has access to only one anchor layer can still reconstruct and verify the receipt using the `ForensicReplayKit`, because the two anchors are cryptographically bound at issuance. If either anchor is unavailable, the other anchor is sufficient to attest to the event's existence and integrity, subject to re-derivation by `KoreChain.Validators`.

*(Full marks require: both anchor layers named, the cross-verification property stated, and the ForensicReplayKit referenced as the reconstruction mechanism.)*

---

**A-02.** State the SLO for the write path and the SLO for batch compaction in the KoreChain-DLT sovereign architecture. Identify the Handbook section that prescribes these SLOs.

**Model answer.**
The sovereign architecture prescribes a write-path SLO of 90 seconds (from event submission to `DoubleAnchorReceipt` issuance) and a batch compaction SLO of 300 seconds (from the start of a compaction run to the issuance of all compacted `AuditBundleEnvelope` records). These SLOs are defined in Handbook Section 5.7.

*(Full marks require: both values, both units, and the Handbook section number.)*

---

**A-03.** Name the four topology options available for a double-anchor corridor and state the distinguishing architectural property of each.

**Model answer.**
Topology A (in-process sync) writes the database record and issues the chain anchor within a single synchronous transaction. Topology B (out-of-process sync) writes the database record synchronously and then issues the chain anchor via a synchronous inter-process call before returning the receipt. Topology C (async queue with at-least-once delivery) writes the database record synchronously and queues the chain anchor request; the receipt is issued provisionally and confirmed on anchor commitment. Topology D (saga with compensating transaction) coordinates the two anchors via a distributed saga pattern, with a defined compensating transaction for anchor failure.

The distinguishing property of A is atomicity at the cost of throughput; B is the separation of concerns with synchronous guarantee; C is throughput at the cost of provisional receipt state; D is the highest resilience at the cost of implementation complexity.

---

**A-04.** Define `MerkleRoot` as used in the KoreChain-DLT double-anchor proof infrastructure. Identify the hash function used and explain the role of domain separation.

**Model answer.**
The `MerkleRoot` is the root node of the binary hash tree constructed over the set of event-leaf hashes accumulated during a `RootCommitSchedule` window. It represents the cryptographic commitment to the state of all anchored events in that window. In the sovereign architecture, SHA-256 is the mandated hash function (per NIST SP 800-107). Domain separation is achieved by prefixing leaf hashes with the byte `0x00` and interior node hashes with the byte `0x01`, preventing second pre-image attacks in which an adversary could substitute a leaf hash with an interior node hash. The `MerkleRoot` is committed to KoreChain at the end of each schedule window and recorded in the `HashChainLedger` as the root for that window. The root is the primary input to `InclusionProof` and `ExclusionProof` construction by `KoreChain.Validators`.

---

**A-05.** Distinguish between an `InclusionProof` and an `ExclusionProof`. In what regulatory context is each proof type primarily required?

**Model answer.**
An `InclusionProof` demonstrates that a specific event leaf is a member of the Merkle tree under a given root. It consists of the sibling hash chain from the leaf to the root; any verifier can reconstruct the path and confirm the root hash, proving the leaf was present in the committed window.

An `ExclusionProof` demonstrates that a specific event leaf is not a member of the tree under a given root. In the KoreChain-DLT architecture, exclusion proofs are constructed over sorted leaf sets, allowing the verifier to confirm that no leaf with the given event identifier occupies the position it would occupy if it were present.

`InclusionProof` is primarily required in regulatory contexts where a counterparty, auditor, or court demands proof that a specific transaction was anchored at a specific time (Basel Committee prudential treatment, ISO 20022 settlement audit). `ExclusionProof` is primarily required in regulatory contexts where the absence of a transaction must be proven — for example, to demonstrate that a disputed charge or instruction was never submitted to the corridor (ISO/IEC 27037 digital evidence handling).

---

**A-06.** Define `ProofRevocation` and state the two conditions under which a proof may be revoked. State the effect of revocation on existing audit bundles that contain the revoked proof.

**Model answer.**
`ProofRevocation` is the sovereign act of withdrawing the evidentiary validity of a previously issued proof record. Revocation does not delete the proof from the `HashChainLedger`; it marks the proof as revoked in the `WitnessLedger` with a revocation timestamp, a revoking authority identifier, and a stated reason.

The two conditions under which revocation is permitted are: (a) the proof was issued against a fraudulently constructed anchor (the event did not occur), or (b) the proof was issued against a key that has been demonstrated to have been compromised prior to the anchor timestamp. Revocation on any other grounds requires Board approval and a sovereign tribunal ruling.

Revocation does not alter the content of existing `AuditBundleEnvelope` records that include the revoked proof. Those bundles are stamped with a revocation notice in the `WitnessLedger` and are flagged as containing a revoked proof element in any ProofPortal query. The forensic integrity of the original bundle is preserved; the revocation record is appended, not substituted.

---

**A-07.** State the four quorum classifications for `ChainWitness` in the sovereign architecture. For each classification, state the minimum number of concurring witnesses required and the regulatory classification it is associated with.

**Model answer.**

| Classification | Minimum Concurring Witnesses | Regulatory Association                  |
|----------------|------------------------------|-----------------------------------------|
| Minimum        | 1 of N                       | Internal audit; non-regulated corridors |
| Standard       | 2 of N (N ≥ 3)               | ISO 20022 reporting; standard corridors |
| Elevated       | 3 of N (N ≥ 5)               | Basel Committee prudential; regulated   |
| Maximum        | 4 of N (N ≥ 6)               | Sovereign tribunal; cross-border        |

*(Full marks require all four rows with both values and the regulatory association.)*

---

**A-08.** Define `AnchorCompactor` and describe its role in the lifecycle of an `AuditBundleEnvelope`. What is the default run interval and default batch size specified in ADR-003?

**Model answer.**
The `AnchorCompactor` is the batch processing component that aggregates pending `DoubleAnchorReceipt` records into `AuditBundleEnvelope` objects. Each envelope represents a compacted batch of receipts from a single corridor, validated against the `MerkleRoot` for the relevant window, and sealed with a `ChainWitness` quorum attestation. The envelope is the canonical form of the audit record submitted to regulators and counterparties.

The `AnchorCompactor` is the mechanism by which individual receipts (which are written synchronously at event time) are elevated to audited bundle status (which requires quorum witness concurrence and root validation). Per ADR-003, the default run interval is 5 minutes and the default batch size is 1,000 receipts. If the queue depth exceeds 1,000 before the 5-minute interval elapses, the compactor triggers early.

---

**A-09.** Describe the `ForensicReplayKit` and identify the three scenarios in which its invocation is mandated by the sovereign architecture.

**Model answer.**
The `ForensicReplayKit` is the diagnostic and recovery toolset that replays the hash-chain derivation of a `DoubleAnchorReceipt` from raw anchors, reconstructing the proof from first principles. It accesses both the KoreChain anchor and the `HashChainLedger` record independently and verifies that the two anchors produce the same `MerkleRoot` for the relevant window.

The three scenarios requiring mandatory invocation are: (a) a disputed proof (when a counterparty asserts that a proof is incorrect), (b) a hash-chain break detected by the integrity check, and (c) a regional disaster recovery event in which `HashChainLedger` records for a time window must be re-derived from chain anchors.

---

**A-10.** Name the five regulatory anchors of the KoreChain-DLT double-anchor proofs track. For each, state the primary obligation it imposes on the corridor architecture.

**Model answer.**

| Regulatory Anchor       | Primary Architecture Obligation                                     |
|-------------------------|---------------------------------------------------------------------|
| ISO 20022               | All asset tokenisation messages in the canonical messaging format; proof receipts carry the ISO 20022 transaction reference. |
| Basel Committee         | Cryptoasset exposures on Basel-regulated corridors require Elevated quorum; proof retention of at least seven years. |
| NIST SP 800-107         | SHA-256 with domain separation as the sole Merkle hash function; hash function review at each five-year SHA-2 assessment cycle. |
| RFC 6962               | Merkle tree topology (binary balanced tree; 0x00/0x01 domain separation) and `InclusionProof` path construction to follow RFC 6962 patterns. |
| ISO/IEC 27037          | Digital evidence handling: proof records must be collected, preserved, and presented in a manner that maintains forensic integrity; `AuditBundleEnvelope` is the primary forensic artefact. |

---

**A-11.** Define `HashChainLedger` and explain how it provides tamper-evidence for anchored records in the absence of a live KoreChain connection.

**Model answer.**
The `HashChainLedger` is the PostgreSQL (Fabric.Data) table that records each anchored event as a row, where each row's hash is computed over the event payload hash plus the hash of the preceding row, forming an append-only hash chain. Because each row's hash depends on all prior rows, any insertion, deletion, or modification of any row will cause all subsequent row hashes to be invalid. A verifier that cannot reach KoreChain can still verify the internal chain integrity by re-hashing all rows from genesis and confirming that each row hash matches the computed value. The `MerkleRoot` values committed to KoreChain serve as external checkpoints that bind the internal chain to the external anchor at each `RootCommitSchedule` window boundary.

---

**A-12.** What is a `DisputeResolutionPack` and what is its prescribed composition for a Basel Committee–regulated corridor?

**Model answer.**
A `DisputeResolutionPack` is the bundle of evidentiary artefacts assembled by `KoreChain.Validators` in response to a formal dispute concerning the existence, content, or timing of a business event. For a Basel Committee–regulated corridor, the prescribed composition is: the original `DoubleAnchorReceipt`, the `InclusionProof` for the event leaf, the `AuditBundleEnvelope` containing the receipt, the `ChainWitness` quorum attestation for the relevant compaction cycle, the `MerkleRoot` commit record from KoreChain, and the `ForensicReplayKit` replay output confirming re-derivation. The pack must be assembled within the write-path SLO (90 seconds) if the dispute is synchronous, or within the compaction SLO (300 seconds) if the dispute is triggered by a batch audit.

---

**A-13.** Identify the four DR design principles prescribed in Handbook Section 5.5 and state how each is applied in a `HashChainLedger` recovery scenario.

**Model answer.**
The four DR design principles are: (1) Anchor primacy — the KoreChain anchor is the primary source of truth for recovery; all recovery begins from the chain. (2) Replay before restore — the `ForensicReplayKit` is invoked to re-derive records from the chain before any database restore from backup is attempted. (3) RPO declaration — the RPO is declared explicitly as the replica lag of the secondary Fabric.Data instance, not as a nominal zero. (4) Post-recovery verification — the recovery is not declared complete until `ForensicReplayKit` confirms that all affected receipts are verifiable.

Applied to a `HashChainLedger` recovery scenario: the anchor primacy principle means the administrator queries KoreChain for all anchor records in the affected time window before touching the database; replay before restore means the `ForensicReplayKit` re-derives and reinserts missing rows before any backup restore is attempted; RPO declaration means the incident record states the exact replica lag at the time of failure; post-recovery verification means a full incremental integrity check is run before the corridor is marked as recovered.

---

**A-14.** State the canonical `RootCommitSchedule` interval for a sovereign corridor. Identify the ADR that defines this interval and the two sovereign pillars that constrain it.

**Model answer.**
The canonical `RootCommitSchedule` interval is 15 minutes. This interval is defined in Handbook ADR-002. The two sovereign pillars that constrain it are: (1) the 90-second write-path SLO (the interval must be long enough to allow all events in a window to be anchored before the root is committed) and (2) the chain-anchor immutability principle (the interval must be short enough that a dispute about any event in a window can be resolved within the dispute resolution window, which is 1 hour for standard corridors).

---

**A-15.** What is the `ProofPortal` and what three query types must it support for Architect-tier compliance?

**Model answer.**
The `ProofPortal` is the read-only API surface through which counterparties, auditors, and regulators query proof records. It is decoupled from the chain write path and reads exclusively from the `HashChainLedger` and the `WitnessLedger`. The three query types required at Architect tier are: (1) point-of-time inclusion proof (given an event identifier and a timestamp, return the `InclusionProof` for that event); (2) batch exclusion sweep (given a set of event identifiers and a time window, return the `ExclusionProof` for each identifier that is absent from the window's tree); and (3) audit bundle retrieval (given a compaction cycle identifier, return the full `AuditBundleEnvelope` with all constituent receipts and the quorum attestation).

---

**A-16.** What is the `WitnessLedger` and how does it differ from the `HashChainLedger`?

**Model answer.**
The `WitnessLedger` is the PostgreSQL (Fabric.Data) table that records the attestation history of `ChainWitness` nodes: each quorum concurrence event, each revocation event, and each change to the witness set membership is recorded as an append-only row. The `WitnessLedger` provides the audit trail for the governance of the proof infrastructure itself, as distinct from the `HashChainLedger`, which provides the audit trail for anchored business events.

The `HashChainLedger` is the record of what happened in the corridor (business events). The `WitnessLedger` is the record of who attested to the corridor's state (governance events). Both ledgers are hash-chained and both are retained under the same `ProofRetentionPolicy`, but they serve distinct evidentiary purposes: the `HashChainLedger` is the primary artefact in a business dispute; the `WitnessLedger` is the primary artefact in a governance dispute.

---

**A-17.** What is an `AuditBundleEnvelope` and what fields must it carry to be accepted by the ADR Registry?

**Model answer.**
An `AuditBundleEnvelope` is the sealed, quorum-attested collection of `DoubleAnchorReceipt` records for a single compaction cycle. To be accepted by the ADR Registry, it must carry: the corridor identifier, the compaction cycle identifier (a composite of corridor and cycle timestamp), the `MerkleRoot` for the window, the hash of the leaf set, the count of included receipts, the LICK-signed attestation of each concurring `ChainWitness` node (minimum one per the applicable quorum classification), the compaction SLO compliance flag (whether the compaction completed within 300 seconds), and the `AuditBundleEnvelope` hash (a hash of the preceding fields, included at the end of the envelope to seal the record). The envelope must be submitted within 30 minutes of compaction completion.

---

**A-18.** State the two-part identity invariant for KoreChain.Validators and explain why the separation-of-duties requirement precludes them from running on the same infrastructure as KoreChain.

**Model answer.**
The two-part identity invariant is: (1) each `KoreChain.Validators` node must hold a distinct LICK key family from all `KoreChain` nodes, and (2) no `KoreChain.Validators` node may be reachable by the same network path as a `KoreChain` node (they must reside on separate infrastructure, not merely separate processes on the same host).

The separation-of-duties requirement exists because the validator's function is to verify the correctness of chain anchors. If a validator shared infrastructure with a chain node, a compromise of that infrastructure would simultaneously compromise both the anchor and the entity that attests to the anchor's correctness, eliminating the cross-layer integrity guarantee. An adversary who controls both the chain node and its validator could fabricate consistent but fraudulent `DoubleAnchorReceipt` records that would pass all verification checks. The separation requirement ensures that fabricating a valid receipt requires compromising two independent infrastructure domains.

---

**A-19.** Define `AnchorCompactor` scale triggers. Name all four trigger conditions specified in ADR-003 and state the scaling action for each.

**Model answer.**
`AnchorCompactor` scale triggers are the conditions under which the compactor configuration is dynamically adjusted to maintain the compaction SLO.

| Trigger Condition                    | Scaling Action                                          |
|--------------------------------------|---------------------------------------------------------|
| Queue depth exceeds 1× batch size before interval | Trigger early compaction run immediately   |
| Queue depth exceeds 2× batch size before interval | Increase batch size by 50% for the current run |
| Compaction duration exceeds SLO by >20%           | Reduce batch size by 25% for the next run   |
| Compaction duration exceeds SLO by >50%           | Escalate to Sentinel; alert Architect on-call  |

---

**A-20.** What does the LICK acronym stand for? State the two algorithms mandated by the LICK specification and explain how LICK is used in the signing of a `DoubleAnchorReceipt`.

**Model answer.**
LICK stands for Layered Institutional Cryptographic Keychain. The two algorithms mandated are HMAC-SHA256 (for message authentication codes used in high-throughput event signing) and RSA-4096 (for signing artefacts that require non-repudiation, such as `AuditBundleEnvelope` records and ADR submissions).

In the signing of a `DoubleAnchorReceipt`, the issuing node applies its LICK key family as follows: the event payload hash and the two anchor identifiers (chain transaction ID and `HashChainLedger` row ID) are concatenated and signed under HMAC-SHA256 using the issuing node's LICK HMAC key. The resulting MAC is embedded in the receipt. For receipts that require non-repudiation (bilateral confirmation events, settlement events), the receipt body is additionally signed under RSA-4096 using the issuing node's LICK signing key. Verifiers that have access to the issuing node's public key (registered in the `WitnessLedger`) can verify the signature before accepting the receipt.

---

## 3. Section B — System Design Scenarios

*Three scenarios, twenty-five marks each. Responses must be in continuous formal prose. Tables may supplement but may not substitute for prose.*

---

**B-01.** Sovereign Cross-Border Corridor Design

**Scenario.** The Board of KoreNet has resolved to establish a new sovereign corridor for cross-border regulated securities settlement between two sovereign zones. The corridor will carry Basel Committee–classified cryptoassets at a peak throughput of 30,000 events per 15-minute window. All settlement events require bilateral confirmation. The corridor must operate under Maximum quorum classification. Availability across two geographic regions (Region A and Region B) is mandatory; RPO must not exceed 5 minutes for any event type.

**Question.** Design the complete double-anchor proof infrastructure for this corridor. Your design must address: (a) topology selection and justification; (b) `ChainWitness` quorum configuration and witness distribution across the two regions; (c) `AnchorCompactor` capacity planning for peak throughput; (d) `ProofRetentionPolicy` configuration; (e) the DR plan for a Region A total failure, including RPO verification.

**Model answer.**

(a) *Topology selection.* At 30,000 events per 15-minute window, the corridor exceeds the synchronous throughput ceiling for Topology A (in-process sync). Topology D (saga with compensating transaction) is the correct selection for a Maximum quorum, cross-border, bilateral confirmation corridor at this throughput. The saga pattern allows the two anchor operations to be orchestrated with independent retry paths: the database write is committed as the first saga step; the chain anchor is issued as the second step with a compensating transaction (anchor withdrawal) defined for the case of database write failure before chain commit. This pattern provides the highest resilience and the cleanest failure semantics, at the cost of implementation complexity, which is appropriate for an Architect-tier design. The alternative of Topology C (async queue) is rejected because it produces provisional receipts, which are not acceptable for bilateral confirmation events under Basel Committee prudential treatment.

(b) *Quorum configuration.* Maximum quorum requires a minimum of four concurring witnesses from a set of at least six. With two geographic regions, the distribution plan is three witnesses in Region A and three in Region B (6-of-6 registered; 4-of-6 required for concurrence). This distribution ensures that a total failure of either region still leaves three witnesses available, which equals the Elevated quorum threshold. However, Maximum quorum (4-of-6) is not satisfiable with a single region, so a Maximum quorum window that experiences a single-region failure will degrade to an Elevated quorum attestation. The design must document this degradation behaviour explicitly and obtain Board approval for the degraded quorum window attestation format.

(c) *AnchorCompactor capacity planning.* Peak throughput of 30,000 events per 15-minute window is 2,000 events per minute or 33.3 events per second. The default batch size of 1,000 receipts will be exhausted in approximately 30 seconds at peak, triggering early compaction. The design must configure the compactor with an initial batch size of 2,500 (2× default) and a run interval of 60 seconds (reduced from the default 5 minutes) to ensure that the queue does not overflow. Scale triggers are set at 5,000 (2× batch size) for an automatic batch-size increase and at 10,000 for a Sentinel escalation. The compaction SLO must be met at 2,500 batch size; if profiling shows the SLO is at risk, the compactor is deployed on a dedicated instance with increased CPU allocation.

(d) *ProofRetentionPolicy.* All event classes on this corridor are Basel Committee–classified; the minimum retention period is seven years from the anchor date. Storage tier configuration: hot tier for 0–90 days (in-database, fully indexed); warm tier for 90 days–3 years (in-database, archived partition, index on anchor timestamp only); cold archive for 3–7 years (object storage with ADR Registry reference, annually audited accessibility check). The `HashChainLedger` is partitioned by corridor-month composite key.

(e) *DR plan for Region A total failure.* On detection of a Region A total failure (via the observability dashboard health check failure), the Sentinel case is opened immediately and the DR plan is activated. Step 1: determine the RPO — query Region B's Fabric.Data replica for the most recent committed row timestamp; this is the effective RPO boundary. Given the design uses a synchronous replication lag target of under 5 minutes, the expected RPO boundary is within 5 minutes of the failure time. Step 2: identify the RPO gap — query KoreChain for all anchor records committed after the RPO boundary; these are the events for which `HashChainLedger` rows may be missing from Region B. Step 3: invoke `ForensicReplayKit` to re-derive the missing `HashChainLedger` rows from the chain anchors in the RPO gap. Step 4: run an incremental integrity check on Region B's `HashChainLedger` after replay to confirm chain continuity. Step 5: promote Region B as the primary and redirect all traffic. Post-recovery verification: confirm that all events anchored before the failure have verifiable `DoubleAnchorReceipt` records on Region B.

---

**B-02.** Compliance Architecture Gap Remediation

**Scenario.** A review of the existing `CORRIDOR-FX-07` double-anchor proof architecture has identified three critical compliance gaps: (1) the `ChainWitness` quorum is configured at Standard (2-of-3), but the corridor carries Basel Committee–classified assets requiring Elevated; (2) the `ProofRetentionPolicy` is configured for 5 years, but Basel Committee obligations require 7 years; (3) the `ForensicReplayKit` is deployed co-located with the primary Fabric.Data instance, so a primary-region failure disables both the database and the recovery tool simultaneously.

**Question.** Design the remediation architecture for each gap. For each gap, produce: (a) the specific architectural change required; (b) the ADR that governs the change; (c) the evidence artefact that will demonstrate compliance post-remediation; (d) an estimate of the operational impact during remediation.

**Model answer.**

*Gap 1 — Quorum upgrade from Standard to Elevated.* The architectural change requires registering at least two additional `ChainWitness` nodes and reconfiguring the quorum threshold to 3-of-5. The new nodes must be provisioned on infrastructure separate from the existing three witnesses and separate from all KoreChain nodes (separation-of-duties invariant). The ADR governing this change is a new corridor-specific ADR (e.g., `CORRIDOR-FX-07-ADR-007`) with Context: existing 2-of-3 quorum does not satisfy Basel Committee Elevated requirement; Options: upgrade to 3-of-5 or 4-of-6; Decision: 3-of-5 selected as the minimum Elevated configuration (lower operational overhead than 4-of-6 while meeting the regulatory threshold); Consequences: two new witness nodes required; compaction latency may increase marginally due to additional attestation round-trip. Evidence artefact post-remediation: `quorum-status.json` from the `korecli validators quorum-status` command showing `quorum_class=ELEVATED` and `registered_witnesses=5`. Operational impact: a 30-minute compaction pause window while the new witnesses are registered and a test compaction cycle is run with 3-of-5 concurrence.

*Gap 2 — Retention policy extension from 5 to 7 years.* The architectural change requires extending the `ProofRetentionPolicy` for all event classes on `CORRIDOR-FX-07` from 5 years to 7 years, adding a cold archive tier for the 5–7-year period. The ADR documents the change, referencing the Basel Committee obligation by name and regulation number. Evidence artefact post-remediation: the updated `retention-policy.json` showing `retention_years=7` for all event classes, plus a `ProofPortal` query for an event in the 5–7-year range returning a valid `AuditBundleEnvelope`. Operational impact: the cold archive storage must be provisioned before the policy change takes effect; no operational pause is required for the policy update itself, but the storage provisioning must be confirmed.

*Gap 3 — ForensicReplayKit relocation to secondary region.* The architectural change requires deploying a `ForensicReplayKit` instance in Region B, configured to connect to the Region B replica `HashChainLedger` and to the KoreChain read endpoint (which is multi-region). The co-located Region A instance is retained as a secondary recovery tool but is no longer the primary DR recovery mechanism. The ADR documents the deployment pattern, referencing DR principle (4) (replay before restore) and the constraint that the recovery tool must survive the failure scenario it is designed to address. Evidence artefact post-remediation: a `ForensicReplayKit` replay test executed from Region B against a test event, with the replay output confirming correct re-derivation. Operational impact: none; the deployment is additive and does not modify the existing Region A instance.

---

**B-03.** Proof Availability Design for a High-Contention Audit Window

**Scenario.** The sovereign corridor `CORRIDOR-REGCAP-03` is subject to an annual regulatory capital audit in which the regulator's automated system simultaneously queries the `ProofPortal` for inclusion proofs for 50,000 events across a 12-month window. The current `ProofPortal` deployment is a single read replica of the `HashChainLedger`. Historical audit windows have caused `ProofPortal` response latency to degrade to over 10 minutes per query, which breaches the regulator's requirement of 30-second proof-delivery for individual events.

**Question.** Design the `ProofPortal` architecture that will satisfy the 30-second proof-delivery requirement during high-contention audit windows. Your design must address: read-path decoupling, index strategy, caching strategy, and the impact on proof correctness guarantees.

**Model answer.**

The root cause of the latency degradation is that the single `ProofPortal` read replica is serving both normal operational queries and the high-volume audit burst simultaneously, without index optimisation for the audit query pattern. The design addresses this in four layers.

*Read-path decoupling.* The `ProofPortal` read replicas are separated into two tiers: an operational tier (for normal query load) and an audit tier (provisioned on demand for scheduled audit windows). The audit tier replicas are pre-warmed by the invigilator before the audit window opens, using a scheduled pre-fetch of the `AuditBundleEnvelope` records for the audit period. This ensures the audit tier is serving from a warm cache rather than from cold storage at audit start.

*Index strategy.* The `HashChainLedger` on the audit tier replicas is indexed on (corridor_id, event_timestamp, event_leaf_hash). The standard operational index covers (corridor_id, event_id). The additional event_leaf_hash column in the audit index allows the `KoreChain.Validators` proof engine to locate the leaf's position in the Merkle tree directly, without a full tree traversal. The Merkle tree path is pre-materialised for each completed `RootCommitSchedule` window and stored as a read-optimised adjacency table.

*Caching strategy.* A proof result cache is deployed in front of the audit tier replicas. The cache key is (corridor_id, event_id, root_commit_id); the cache value is the serialised `InclusionProof`. Cache population is triggered at compaction time: when a compaction cycle completes and the `AuditBundleEnvelope` is sealed, the compactor publishes all inclusion proofs for the cycle to the cache. The cache TTL is 25 hours (longer than the standard 24-hour audit window). During the audit window, proof queries for completed cycles are served entirely from cache, with no `HashChainLedger` read required.

*Proof correctness impact.* The cache-served proof is identical in content to a live-generated proof; it was produced by the same `KoreChain.Validators` re-derivation path at compaction time. The cache does not modify the proof; it stores the signed, LICK-verified artefact. Correctness is maintained because the cache entry can only be invalidated if the underlying `MerkleRoot` changes, which is impossible after chain commitment. Revoked proofs are propagated to the cache within 60 seconds of the revocation event in the `WitnessLedger`, ensuring the cache does not serve stale validity status.

---

## 4. Section C — Artefact Inspection Questions

*Three questions, twenty marks each. Candidates are presented with an artefact; they identify errors, gaps, and compliance deficiencies.*

---

**C-01.** Artefact Inspection: Architecture Decision Record

The following ADR is presented for inspection. Identify all errors, gaps, and non-conformances. For each issue found, state: the issue description, the rule or standard violated, and the required correction.

```
ADR-FX09-012: RootCommitSchedule Interval Selection

Context: We need to decide how often to commit MerkleRoots to KoreChain.

Decision: 30 minutes.

Consequences: TBD.
```

**Model answer.** This ADR contains the following deficiencies:

1. *Missing Options field.* The canonical four-field ADR format requires a distinct Options field that enumerates the alternatives considered. This ADR jumps from Context directly to Decision without presenting any options. Correction: add an Options field listing at least two alternatives (e.g., 15-minute interval per ADR-002 canonical; 30-minute interval as proposed; 5-minute interval as aggressive option) with analysis of the SLO and throughput implications of each.

2. *Decision not justified.* The Decision field states a value (30 minutes) without citing any reasoning, sovereign pillar, or regulatory anchor. Correction: the Decision must cite the sovereign pillar and the regulatory context that supports the 30-minute interval. Note: the sovereign architecture specifies 15 minutes as the canonical interval per ADR-002; a deviation to 30 minutes requires explicit justification of why the longer interval is acceptable for the specific corridor.

3. *Consequences field is "TBD".* An ADR with incomplete Consequences is not ratifiable. The Consequences field must state both the positive consequences (e.g., lower compaction frequency, reduced KoreChain transaction cost) and the negative consequences (e.g., larger potential RPO gap in a failure scenario, longer dispute resolution window). Correction: complete the Consequences field before submission.

4. *Interval conflicts with sovereign canonical.* ADR-002 specifies 15 minutes as the canonical interval. A deviation to 30 minutes is permitted only if the corridor is not Basel Committee–classified. If the corridor carries Basel Committee assets, the 30-minute interval violates the Basel Committee quorum latency guidance. The ADR does not reference ADR-002 or address this conflict. Correction: add a reference to ADR-002 and explicitly state whether the corridor is Basel Committee–classified.

5. *No signatures or submitter identity.* The ADR is unsigned and carries no submitter identifier, date, or corridor scope. Correction: add the submitter LICK signature, the date, and the corridor identifier.

---

**C-02.** Artefact Inspection: DoubleAnchorReceipt

The following JSON artefact is presented for inspection. Identify all errors, gaps, and missing required fields.

```json
{
  "receipt_id": "receipt:fx09:20260428:001",
  "event_hash": "3a4b9c...",
  "chain_tx_id": "kc:tx:20260428:001",
  "root": "ab12cd...",
  "timestamp": "2026-04-28T12:34:56",
  "bilateral_confirmed": false
}
```

**Model answer.** The following fields are absent or erroneous:

1. *Missing `ledger_row_id`.* The `DoubleAnchorReceipt` must carry the `HashChainLedger` row identifier as the database-layer anchor reference. Correction: add `"ledger_row_id": "<identifier>"`.

2. *Missing `ledger_hash_chain_position`.* The receipt must carry the position (row index) of the event in the hash chain at the time of anchor, enabling `ForensicReplayKit` to locate the row without a full table scan. Correction: add `"ledger_hash_chain_position": <integer>`.

3. *`timestamp` is not ISO 8601 with timezone.* The value `"2026-04-28T12:34:56"` lacks a timezone suffix; sovereign architecture requires UTC with the explicit `Z` suffix. Correction: `"2026-04-28T12:34:56Z"`.

4. *Missing `lick_signature`.* The receipt must be signed by the issuing node under its LICK key family. Correction: add `"lick_signature": "<base64-encoded HMAC-SHA256 MAC>"` and `"lick_key_handle": "<key handle>"`.

5. *Missing `corridor_id`.* The receipt must carry the corridor identifier to allow routing in a multi-corridor environment. Correction: add `"corridor_id": "<corridor identifier>"`.

6. *Missing `root_commit_id`.* The root commit identifier (the schedule window identifier) is required to identify which `RootCommitSchedule` window's `MerkleRoot` this event falls under. Correction: add `"root_commit_id": "<schedule window identifier>"`.

7. *`bilateral_confirmed: false` for a receipt type requiring confirmation.* If the event type requires bilateral confirmation (as specified by the corridor configuration), a receipt with `bilateral_confirmed: false` is in a provisional state and must carry a `provisional_expiry` timestamp and a `pending_confirmation_id`. Correction: if the event type requires confirmation, add both fields; if it does not, add `"bilateral_confirmation_required": false` to make the status explicit.

---

**C-03.** Artefact Inspection: Compliance Architecture Review Report

The following extract from a compliance review report is presented for inspection. Identify all deficiencies in structure, content, and precision.

```
Review of CORRIDOR-PILOT-01 Double-Anchor Architecture

Regulatory compliance: GOOD
Security: ACCEPTABLE
Data retention: NEEDS IMPROVEMENT — retention period may not be long enough
Proof construction: GOOD

Overall: CONDITIONALLY APPROVED. Candidate must improve retention policy.
```

**Model answer.** This review report contains the following deficiencies:

1. *No regulatory anchor citations.* The report uses generic ratings ("GOOD", "ACCEPTABLE") without specifying which obligations under which standards have been reviewed. A compliant review report must enumerate each regulatory anchor (ISO 20022, Basel Committee, NIST SP 800-107, RFC 6962, ISO/IEC 27037) and assess each obligation individually. Correction: restructure the report with one section per regulatory anchor, listing each obligation reviewed and its pass/fail status.

2. *"Needs improvement" is not a gap description.* The retention finding does not state the obligation violated (e.g., "Basel Committee Annex 2, retention obligation: minimum 7 years"), the current configured value, or the required value. Correction: state the specific obligation, the current configuration ("retention_years=5 per current policy"), and the required value ("minimum 7 years per Basel Committee obligation").

3. *No architectural remedy proposed.* A compliant review report must propose the specific architectural change for each gap. Correction: state the architectural remedy for the retention gap.

4. *No evidence artefact specified.* The review must specify the artefact that will demonstrate compliance after remediation. Correction: add "evidence artefact required: `retention-policy.json` showing `retention_years=7` for all Basel-classified event types".

5. *"Conditionally Approved" without conditions specified with precision.* The verdict "Conditionally Approved" must list the specific conditions as numbered items, each with a named responsible party, a resolution deadline, and a verification method. Correction: restate the verdict as "Conditionally Approved, subject to: (1) ProofRetentionPolicy updated to 7 years minimum for all Basel Committee–classified event types, by [date], verified by re-running compliance check C-05."

6. *No submitter identity, corridor scope, or signature.* Correction: add the reviewer's LICK-signed identity, the corridor identifier, the review date, and the reviewer's role.

---

## 5. Section D — Extended Design Essay

*One question, thirty marks. Response must be in continuous formal prose, minimum 1,200 words. Tables and structured lists may supplement but may not substitute for prose.*

---

**D-01.** An Architect in the KoreChain-DLT double-anchor proofs programme is tasked with designing the proof-infrastructure architecture for a new corridor carrying regulated cryptoassets under Basel Committee prudential treatment. The Board has specified the following requirements: (a) proof availability of 99.95% measured over rolling 30 days; (b) dispute resolution time of under 5 minutes for 95% of disputes; (c) regulatory audit readiness at all times; and (d) a recovery time objective of 30 minutes in the event of a primary-region failure.

Write an extended design essay addressing: (1) the topology, quorum, and compactor architecture required to meet these requirements; (2) the proof availability architecture, including how 99.95% is achieved and measured; (3) the DR architecture required to achieve a 30-minute RTO; and (4) the regulatory audit readiness architecture, including the `ProofPortal` configuration and the `AuditBundleEnvelope` publication process. Your essay must reference at least four of the five regulatory anchors.

**Model answer.**

The design of a Basel Committee–regulated corridor with a 99.95% proof availability obligation represents the highest tier of sovereign proof infrastructure design. The four stated requirements interact: high availability demands redundancy; rapid dispute resolution demands low-latency proof retrieval; regulatory audit readiness demands completeness of the `AuditBundleEnvelope` corpus; and a 30-minute RTO demands that the recovery tooling is pre-positioned outside the failure domain. The following essay addresses each requirement in turn before synthesising the overall architecture.

*Topology, quorum, and compactor architecture.* A Basel Committee–classified corridor carrying the 99.95% availability obligation must select a topology that provides fault-tolerance without sacrificing the write-path SLO. Topology D (saga with compensating transaction) is the correct selection, as it permits the database write to succeed independently of the chain anchor attempt, with a compensating transaction defined for the failure path. This property is critical for meeting the 30-minute RTO: a primary-region failure during a Topology A or B write would leave in-flight events in an unresolvable state, whereas Topology D ensures that every event either completes both anchors or is safely compensated with a defined error receipt.

The quorum classification must be Elevated (minimum 3-of-5), as prescribed by the Basel Committee prudential obligation (Handbook Section 7.2). The witness distribution plan places two witnesses in Region A and three in Region B (or two in each of three availability zones, if three zones are available). This distribution ensures that a single-zone failure does not drop the available witness count below 3, preserving the Elevated quorum through the failure. The total registered witness count is 5; quorum is 3; the availability of 3 witnesses with any one zone offline is confirmed.

The `AnchorCompactor` must be configured for the peak throughput of the corridor, which, for a Basel Committee–classified corridor, is typically in the 10,000–30,000 events per 15-minute window range. For this design, a run interval of 90 seconds and a batch size of 1,500 is specified, with scale triggers at 3,000 (automatic batch increase to 2,250) and 6,000 (Sentinel escalation). The compaction SLO of 300 seconds must be met at the initial batch size; if profiling shows this cannot be achieved, the compactor is deployed on dedicated infrastructure with reserved CPU.

*Proof availability architecture.* The 99.95% availability target over rolling 30 days allows for a maximum of approximately 21.6 minutes of unavailability per 30-day period. Meeting this target requires that the `ProofPortal` is deployed in an active-active configuration across at least two availability zones, with a load balancer that routes queries to any available replica. The `HashChainLedger` read replicas are synchronously replicated (or have a replication lag under 60 seconds) so that a failover to a replica does not produce stale proof results.

Availability is measured by the observability system via synthetic proof queries: every 60 seconds, the observability agent issues an `InclusionProof` query for a known-good event and measures the response latency. A query that fails or exceeds the 30-second SLO is counted as a partial unavailability minute. The 99.95% measurement window is the rolling 30-day period, calculated as the proportion of 60-second synthetic query windows in which the `ProofPortal` returned a correct, timely proof. Failures are logged to the `WitnessLedger` as availability events for regulatory reporting.

*DR architecture for 30-minute RTO.* Meeting a 30-minute RTO for proof availability after a primary-region failure requires that all three recovery tools (`ForensicReplayKit`, the secondary Fabric.Data replica, and the KoreChain read endpoint) are available in the secondary region before the failure occurs. The `ForensicReplayKit` is deployed in Region B, connected to the Region B replica of the `HashChainLedger` and to the KoreChain read endpoint. The Region B replica is synchronously maintained with a target replication lag of under 5 minutes, which is the declared RPO.

On primary-region failure, the DR plan is activated as follows. Within 5 minutes: detect failure (synthetic query failure in observability), open Sentinel case, identify the RPO boundary (the timestamp of the last row committed to the Region B replica). Within 15 minutes: query KoreChain for all anchors committed after the RPO boundary (the RPO gap); invoke `ForensicReplayKit` in Region B to re-derive the missing `HashChainLedger` rows from the chain anchors. Within 25 minutes: run an incremental integrity check on the Region B `HashChainLedger` to confirm chain continuity after re-derivation. Within 30 minutes: promote Region B to primary, redirect all traffic, confirm `ProofPortal` is serving correct proofs from Region B. The 30-minute RTO is therefore achievable with a 5-minute detection, a 10-minute re-derivation (at `ForensicReplayKit` throughput of approximately 200 events per second, 5 minutes of RPO gap at peak throughput requires replay of approximately 10,000 events, which completes in approximately 50 seconds), and a 5-minute verification and promotion window.

*Regulatory audit readiness architecture.* Regulatory audit readiness under the five regulatory anchors requires that the `ProofPortal` can serve any proof query within 30 seconds at all times, including during audit windows. This is achieved by the pre-materialised inclusion proof cache described in Handbook Section 6.3: at compaction time, all inclusion proofs for the cycle are published to the cache. The cache is populated by the `AnchorCompactor` and is keyed by (corridor_id, event_id, root_commit_id).

The `AuditBundleEnvelope` publication process is the primary mechanism for regulatory audit readiness. Envelopes are published to the ADR Registry within 30 minutes of compaction completion, satisfying the submission SLO. For the annual regulatory audit, the envelope corpus is pre-validated by the `KoreChain.Validators` re-derivation check before the audit window opens; this identifies any missing or corrupt envelopes before the auditor's automated system begins querying.

ISO/IEC 27037 imposes the obligation that digital evidence is collected, preserved, and presented in a manner that maintains forensic integrity. The `AuditBundleEnvelope` satisfies this obligation by carrying: the LICK signatures of all concurring `ChainWitness` nodes, the `ForensicReplayKit` re-derivation confirmation hash, and the ADR Registry submission timestamp. These fields allow any verifier to confirm that the bundle was produced by the KoreChain-DLT system, was attested by the required quorum of independent witnesses, and was not modified after publication.

RFC 6962 governs the Merkle tree topology and `InclusionProof` path construction. Compliance is maintained by using SHA-256 with 0x00/0x01 domain separation for all Merkle tree hashes, and by constructing `InclusionProof` paths in the RFC 6962 format (ordered sibling hash list from leaf to root). NIST SP 800-107 governs the hash function selection; SHA-256 is the mandated function. Basel Committee prudential obligations govern the quorum classification and the retention period. The architecture described herein satisfies all four of these regulatory anchors concurrently.

The synthesis is an architecture in which topology, quorum, compactor, proof availability, DR, and audit readiness are co-designed rather than independently specified. The critical design constraint is the 30-minute RTO, which determines the secondary-region pre-positioning requirement, which in turn determines the replication and recovery tooling architecture. All other requirements are met within the bounds of that constraint.

---

## 6. Examination Reference Materials

*The following tables are provided for use during the mock examination only. They are not available in the live examination.*

### 6.1 SLO Quick Reference

| SLO Name | Value |
|---|---|
| Write-path SLO | 90 seconds |
| Compaction SLO | 300 seconds |
| Emergency compaction SLO extension | 600 seconds |
| Root commit interval | 15 minutes |
| Proof-query SLO (hot tier) | 5 seconds |
| Proof-query SLO (warm tier) | 30 seconds |
| ForensicReplayKit replay throughput minimum | 200 events/second |
| ChainWitness deferred co-signature window | 30 minutes |
| Dispute resolution (sync) | 90 seconds |
| Dispute resolution (async) | 300 seconds |
| Cold archive retrieval | 24 hours |
| Integrity check cadence | 24 hours |

### 6.2 Quorum Classification Quick Reference

| Classification | Minimum Concurring Witnesses | Regulatory Association |
|---|---|---|
| Minimum | 1 of N | Internal audit; non-regulated corridors |
| Standard | 2 of N (N ≥ 3) | ISO 20022 reporting; standard corridors |
| Elevated | 3 of N (N ≥ 5) | Basel Committee prudential; regulated |
| Maximum | 4 of N (N ≥ 6) | Sovereign tribunal; cross-border |

### 6.3 Regulatory Anchor Obligations Quick Reference

| Regulatory Anchor | Primary Architecture Obligation | Evidence Artefact |
|---|---|---|
| ISO 20022 | ISO 20022 message schema at the corridor boundary; message reference in DoubleAnchorReceipt | `ProofPortal` inclusion proof query response |
| Basel Committee | Elevated quorum for regulated corridors; 7-year retention minimum | `quorum-status.json`; `retention-policy.json` |
| NIST SP 800-107 | SHA-256 with 0x00/0x01 domain separation; no deprecated hash functions | Hash function review record in ADR Registry |
| RFC 6962 | Binary Merkle tree; RFC 6962 InclusionProof and ExclusionProof path construction | `ForensicReplayKit` replay output |
| ISO/IEC 27037 | Forensic integrity: collect, preserve, present; annual cold archive retrieval test | `AuditBundleEnvelope`; cold archive retrieval test record |

### 6.4 Storage Tier Quick Reference

| Tier | Boundary | Query Support | Retrieval Method | SLO |
|---|---|---|---|---|
| Hot | 0–90 days | All proof query types; full index | Direct SQL | 5 seconds |
| Warm | 90 days – 3 years | Range queries; limited index | Direct SQL (compressed replica) | 30 seconds |
| Cold archive | 3–7 years | Forensic retrieval only | ForensicReplayKit | 24 hours |

### 6.5 ADR State Transitions

| State | Description | Transition To |
|---|---|---|
| DRAFT | Under authorship by the Architect | PENDING_RATIFICATION (on submission) |
| PENDING_RATIFICATION | Submitted for review | RATIFIED or REJECTED |
| RATIFIED | Approved by Lead Faculty or Board of Examiners | SUPERSEDED (on successor ADR) |
| SUPERSEDED | Replaced by a successor ADR | Terminal |
| REJECTED | Declined at review | DRAFT (for revision and resubmission) |

---

## 7. Honour Compact and Appeal Process

### 7.1 Bond of Honour compact

The following statements are read by the invigilator at the commencement of the examination session. Candidates confirm their assent verbally before the examination begins.

1. All work submitted in this examination is my own.
2. I have not communicated examination content to any other candidate before, during, or after this sitting.
3. I understand that misrepresentation of my design rationale is a Bond infraction.
4. I will not cite a regulatory anchor unless I can state the obligation it imposes.
5. I will not produce an ADR without all four canonical fields.
6. I submit to the authority of the Board of Examiners in all matters of assessment.

### 7.2 Appeal process

| Step | Procedure | Deadline |
|---|---|---|
| 1 | Candidate requests formal review in writing to Lead Faculty | Within 5 working days of result notification |
| 2 | Lead Faculty reviews marked script; confirms or adjusts mark | Within 5 working days of review request |
| 3 | If candidate disagrees with Lead Faculty review, appeal to Board of Examiners | Within 3 working days of Lead Faculty review |
| 4 | Board of Examiners convenes a marking panel; final determination issued | Within 10 working days of appeal submission |
| 5 | Board determination is final; no further appeal path | Terminal |

---

*End of Mock Examination*
