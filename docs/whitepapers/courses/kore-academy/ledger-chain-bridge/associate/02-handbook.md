# Kore Academy — Ledger, Chain & Bridge — Associate (KN-A-LCB) — Student Handbook

## 1. Abstract

This handbook is the sovereign institutional textbook for the Kore Academy
Ledger, Chain & Bridge Associate credential. It is authored from the production
doctrine and operating patterns of the Kore Nation and introduces the candidate
to the chain plane (`KoreChain`), the bridge plane (`KoreBridge`), the proof and
observer surface (`KoreMesh`), and the validator governance plane
(`KoreChain.Validators`). The handbook explains how those modules cooperate to
produce lawful committed memory, bridge evidence, checkpoint continuity, and
recoverable ledger history.

The Associate tier is concerned with disciplined reading, interpretation, and
bounded execution. Candidates learn how to inspect `DoubleAnchorReceipt`
evidence, verify the meaning of `ValidatorQuorum`, interpret `ExternalAnchor`
progress, consume `ProofService` outputs, and recognise when `ReplayLedger`
material indicates a divergence, drift, or treaty-edge event. The handbook ties
every concept back to concrete components, data shapes, and operator duties so
that later lab work and examinations remain grounded in named subsystems.

The handbook is read alongside the syllabus, lab runbook, mock examination,
case scenarios, and instructor guide. Together the six artefacts form the full
credential pack. Candidates are expected to cite subsystem names, evidence
shapes, and regulatory anchors in formal British English throughout the course.

## 2. Sovereign Pillars

1. Committed state outranks anecdotal explanation.
2. Every bridge event must be attributable to custody and quorum evidence.
3. Checkpoints exist to preserve continuity, not to decorate dashboards.
4. Proof services are constitutional interfaces to sovereign memory.
5. External anchors expand evidence reach without diluting KoreChain authority.
6. Replay is mandatory whenever timing, ordering, or treaty edges are disputed.
7. Validator independence and observer independence are separate safeguards.
8. Honour applies to proof handling as much as to value handling.

## 3. Historical & Doctrinal Context

### 3.1 Why the Kore Nation authored the track

The Kore Nation uses chain anchoring and bridge evidence to preserve a memory
surface that remains inspectable even when operational systems are under stress.
Traditional database logs are necessary but insufficient in a sovereign corridor
where counterparties, regulators, and auditors may demand committed evidence
that can be reproduced independently. The Ledger, Chain & Bridge track was
authored to ensure that operators can reason about that evidence with the same
discipline expected of treasury or sanctions work.

### 3.2 Sovereign posture

The sovereign posture is that distributed-ledger machinery is not a theatre of
novelty. `KoreChain` is used because it provides attributable, quorum-ratified,
checkpointed memory. `KoreBridge` is used because cross-ledger movement without
custody and proof discipline would place the sovereign balance sheet at risk.
The constitutional question is always the same: can the Nation later prove what
it says happened, who authorised it, and why the event remained within treaty
and corridor bounds?

### 3.3 Failure modes guarded against

The track is structured around failure modes that routinely surface in bridge
and chain operations:

1. Detached database writes where operational state changes without a committed
   chain receipt.
2. False confidence in external confirmations without quorum-ratified KoreChain
   state.
3. Incomplete Merkle material that cannot be replayed independently.
4. Epoch drift where validator rotation is partially applied or poorly recorded.
5. Bridge claim narratives that ignore custody evidence or HTLC timing.
6. Fork or divergence events where teams cannot reconstruct the authoritative
   sequence quickly enough.

### 3.4 Associate posture

At Associate level the candidate is not asked to redesign the chain plane or to
operate rescue governance. The candidate is asked to read evidence correctly,
execute bounded proof and checkpoint tasks, and recognise when escalation to a
Practitioner, Engineer, or Architect is mandatory. That boundedness is itself a
sovereign control.

## 4. Module Deep-Dive

### 4.1 KoreChain

#### 4.1.1 Purpose & charter

`KoreChain` is the sovereign commitment plane that stores the Nation's durable
evidence roots, checkpoint references, and externally attestable memory. Its
charter is to preserve an inspectable history of events important enough to
survive beyond transient application logs.

#### 4.1.2 Subsystems and named components

1. `BlockCommitService` writes committed roots and block metadata.
2. `MerkleRootAssembler` produces canonical Merkle roots from accepted leaves.
3. `ReceiptIndexer` binds receipt identifiers to committed positions.
4. `CheckpointScheduler` defines periodic checkpoint cadence.
5. `AnchorPublisher` emits committed roots for observer and external-anchor use.
6. `ProofService` serves inclusion and exclusion proofs against committed roots.
7. `ReceiptArchive` holds historical proof and receipt payloads.

#### 4.1.3 Data model with retention rules

| Field | Meaning | Retention |
|---|---|---|
| `block_height` | Sequential committed height | Permanent |
| `block_hash` | Canonical block fingerprint | Permanent |
| `merkle_root` | Root for accepted evidence leaves | Permanent |
| `receipt_id` | Sovereign receipt handle | 7 years minimum |
| `checkpoint_id` | Periodic continuity reference | Permanent |
| `committed_at` | Quorum-ratified commit timestamp | Permanent |
| `observer_digest` | Watcher summary for anchor publication | 7 years |

#### 4.1.4 Public interfaces

- `GET /v1/chain/blocks/{height}` returns committed block metadata.
- `GET /v1/chain/receipts/{receiptId}` returns receipt and anchor references.
- `POST /v1/chain/proofs/inclusion` requests a proof for a receipt or leaf.
- `POST /v1/chain/proofs/exclusion` requests proof of absence under a root.
- `GET /v1/chain/checkpoints/{checkpointId}` returns checkpoint manifest data.

#### 4.1.5 State machines

`KoreChain` is governed by commitment stages rather than an end-user enum. The
Associate candidate must still understand that a leaf is only operationally
authoritative once it is accepted into a block, ratified by `ValidatorQuorum`,
and referenced by a committed receipt or checkpoint. Any upstream business flow
that also involves custody must still preserve `ApoState` in the order
`VISIBLE → DEPENDABLE → AVAILABLE → SPENDABLE`.

#### 4.1.6 Security posture

The chain plane relies on threshold signatures, canonical serialisation, and
HSM-bound signing keys for validator material. Threats include forged receipts,
withheld checkpoint publication, malformed proof requests, and stale observer
views. Defensive posture follows STRIDE: spoofing is resisted through quorum
identity and certificate control; tampering through hash-linked commitments;
repudiation through attributable signatures; information disclosure through
scoped proof responses; denial of service through bounded proof jobs; and
elevation of privilege through strict validator and observer entitlements.

#### 4.1.7 Operational posture

Operationally, `KoreChain` is expected to expose health, block-height progress,
checkpoint freshness, proof latency, and observer-delivery metrics. Failed proof
requests, checkpoint lag, or block-publishing stasis trigger an escalation into
the chain reliability lane.

### 4.2 KoreBridge

#### 4.2.1 Purpose & charter

`KoreBridge` governs cross-ledger movement under sovereign custody and evidence
discipline. Its charter is not merely to move assets but to ensure that every
bridge act remains attributable to a lawful proposal, custody hold, timing
discipline, and evidence envelope.

#### 4.2.2 Subsystems and named components

1. `SwapProposalService`
2. `BridgeFunder`
3. `ClaimWitness`
4. `RefundConductor`
5. `HtlcTimekeeper`
6. `BridgeInventory`
7. `BridgeAttestationPublisher`

#### 4.2.3 Data model with retention rules

| Field | Meaning | Retention |
|---|---|---|
| `swap_id` | Atomic swap identifier | 7 years |
| `hash_lock` | SHA-256 lock digest | 7 years |
| `expiry_at` | Refund boundary | 7 years |
| `inventory_compartment` | Bound custody compartment | 7 years |
| `attestation_id` | Bridge attestation handle | 7 years |
| `external_anchor_ref` | Linked external chain evidence | 7 years |

#### 4.2.4 Public interfaces

- `POST /v1/bridge/proposals`
- `POST /v1/bridge/swaps/{swapId}/fund`
- `POST /v1/bridge/swaps/{swapId}/claim`
- `POST /v1/bridge/swaps/{swapId}/refund`
- `GET /v1/bridge/attestations/{attestationId}`

#### 4.2.5 State machines

Associates need to read bridge state progression from proposal to funded,
claimed, refunded, or stuck outcome. They are also expected to understand that
the bridge never overrides custody-lawful spendability: where vault state is
relevant, `ApoState` remains canonical.

#### 4.2.6 Security posture

The bridge surface defends against replayed claims, malformed HTLC material,
single-operator custody action, and observer spoofing. Threshold-held bridge
keys, signed envelopes, event anchoring, and attestation cadence form the core
defensive posture.

#### 4.2.7 Operational posture

Operators monitor admitted proposals, expired swaps, attestation freshness,
claim latency, refund cadence, and custody-key health. Unexpected drift between
bridge attestation and KoreChain commitment is a reportable event.

### 4.3 KoreMesh

#### 4.3.1 Purpose & charter

`KoreMesh` is the proof and witness distribution plane that connects committed
chain evidence, observer signals, and downstream consumers. Its charter is to
deliver the evidence fabric without altering sovereign truth.

#### 4.3.2 Subsystems and named components

1. `MeshRelay`
2. `ObserverFeed`
3. `ProofBroker`
4. `AnchorFanout`
5. `ReplayStream`
6. `TreatyRouteResolver`
7. `ConfirmationDepthTracker`

#### 4.3.3 Data model with retention rules

| Field | Meaning | Retention |
|---|---|---|
| `route_id` | Treaty or corridor route handle | 5 years |
| `observer_event_id` | Published observer signal | 7 years |
| `confirmation_depth` | External-chain confirmation count | 7 years |
| `fanout_status` | Delivery result for subscribers | 2 years |
| `proof_request_id` | Downstream proof retrieval handle | 2 years |

#### 4.3.4 Public interfaces

- `GET /v1/mesh/anchors/{anchorId}`
- `GET /v1/mesh/observer-events/{eventId}`
- `POST /v1/mesh/proof-requests`
- `GET /v1/mesh/replay-stream/{streamId}`

#### 4.3.5 State machines

The mesh itself is not the source of truth; it expresses delivery and
confirmation progress. Associates must read mesh status as indicative and route
back to committed chain or bridge state for final authority.

#### 4.3.6 Security posture

Threats include stale observer feeds, message duplication, treaty-route drift,
and proof leakage beyond entitlement scope. Controls include signed brokered
responses, route entitlement checks, and auditable delivery logs.

#### 4.3.7 Operational posture

The mesh is monitored for backlog, fanout failures, stale confirmation-depth
updates, and replay-stream lag. It is an early-warning surface for wider chain
and bridge issues.

### 4.4 KoreChain.Validators

#### 4.4.1 Purpose & charter

`KoreChain.Validators` governs who may ratify blocks, rotate epochs, and sign
checkpoint continuity. Its charter is to keep chain authority collective,
inspectable, and slashing-aware.

#### 4.4.2 Subsystems and named components

1. `ValidatorRegistry`
2. `QuorumSigner`
3. `EpochRotator`
4. `CheckpointCommittee`
5. `SlashingJudge`
6. `GenesisPipeline`
7. `ValidatorHealthReporter`

#### 4.4.3 Data model with retention rules

| Field | Meaning | Retention |
|---|---|---|
| `validator_id` | Sovereign validator handle | Permanent |
| `epoch_id` | Rotation epoch | Permanent |
| `quorum_certificate` | Threshold signature bundle | Permanent |
| `health_vector` | Liveness and integrity summary | 7 years |
| `slashing_case_id` | Malfeasance dossier handle | 7 years |

#### 4.4.4 Public interfaces

- `GET /v1/validators/registry`
- `GET /v1/validators/epochs/{epochId}`
- `GET /v1/validators/quorum-certificates/{certificateId}`
- `GET /v1/validators/slashing-cases/{caseId}`

#### 4.4.5 State machines

Associates are not expected to operate validator governance, but they must read
the flow from validator registration to active epoch participation, checkpoint
signing, health review, and possible slashing referral.

#### 4.4.6 Security posture

The validator plane defends against equivocation, stale membership, threshold-key
misuse, and false health signalling. HSM-bound key families, registry review,
and attributable quorum certificates form the principal control surface.

#### 4.4.7 Operational posture

Validator teams monitor epoch rollover, quorum latency, signer availability,
checkpoint freshness, and health-report drift. Escalation is immediate whenever
quorum cannot be formed within tolerated windows.

## 5. Cross-Module Flows

### 5.1 Flow 1 — Database write to committed sovereign receipt

| Step | Module | Event | Evidence |
|---|---|---|---|
| 1 | Application service | Business event accepted | Signed request envelope |
| 2 | Database layer | Canonical row persisted | Row identifier and timestamp |
| 3 | KoreChain | Leaf accepted into Merkle set | Receipt seed |
| 4 | Validators | Quorum certificate issued | Threshold signature bundle |
| 5 | KoreChain | Block committed | `block_height`, `merkle_root` |
| 6 | KoreMesh | Receipt published | Brokered proof or receipt response |

Failure branches include missing row-to-leaf linkage, delayed quorum, and stale
receipt publication.

### 5.2 Flow 2 — Bridge attestation with external anchor

| Step | Module | Event | Evidence |
|---|---|---|---|
| 1 | KoreBridge | Swap attestation generated | `attestation_id` |
| 2 | KoreChain | Attestation root committed | `DoubleAnchorReceipt` |
| 3 | KoreMesh | Observer fanout initiated | `observer_event_id` |
| 4 | External chain | Root committed externally | `ExternalAnchor` reference |
| 5 | ChainObserver | Confirmation depth recorded | Observer digest |

Failure branches include external-chain delay, observer disagreement, or missing
bridge-to-chain mapping.

### 5.3 Flow 3 — Divergence review and replay

| Step | Module | Event | Evidence |
|---|---|---|---|
| 1 | Monitoring | Drift detected | Health event |
| 2 | Validators | Last good checkpoint identified | `checkpoint_id` |
| 3 | ReplayLedger | Event stream exported | Replay dossier |
| 4 | ProofService | Competing leaf presence checked | Inclusion / exclusion proof |
| 5 | Reliability lane | Corrective decision recorded | Incident note and anchor |

Failure branches include incomplete replay material, missing checkpoint context,
or human operators relying on screenshots instead of extractable evidence.

## 6. Regulatory & Standards Anchors

1. ISO 20022 tokenised-asset messaging matters because bridge and attestation
   envelopes must remain structured and interoperable across counterparties.
2. FATF Recommendation 16 matters because cross-ledger movement still requires
   attributable originator and beneficiary evidence.
3. Basel prudential treatment matters because bridge inventory and externally
   anchored exposures must be classified and governed.
4. MAS PS-N02 matters because operational resilience, key control, and incident
   governance are directly relevant to bridge and validator services.
5. FCA CP23/23 matters because external-chain activity may create regulated
   communication and promotion obligations when exposed to counterparties.

## 7. Concept Catalogue

- `DoubleAnchorReceipt`: canonical evidence pair linking a data write to a
  KoreChain commitment.
- `ValidatorQuorum`: threshold-signed collective authority required for commit.
- `ExternalAnchor`: externally committed hash or root extending proof reach.
- `MerkleProof`: reproducible branch from receipt leaf to committed root.
- `AtomicSwap`: custody- and time-bound exchange across ledgers.
- `ReplayLedger`: ordered event log supporting deterministic re-run.
- `GenesisPipeline`: activation sequence for validator service.
- `ProofService`: sovereign interface emitting inclusion and exclusion proofs.
- `ChainEpoch`: rotation period for validator membership and signing posture.
- `ForkRecoveryKit`: doctrine and tooling for divergence recovery.
- `SlashingPolicy`: attributable penalty framework for validator malfeasance.
- `HTLC`: hashed time-locked contract used in bridge claims and refunds.
- `CheckpointManifest`: periodic continuity artefact agreed by quorum.
- `ChainObserver`: independent watcher confirming external anchor progression.

## 8. Worked Exemplars

### 8.1 Exemplar 1 — Receipt verification for a treasury evidence request

Scenario: a treasury examiner asks whether a custodial write was properly
committed. The operator retrieves the row reference, obtains the matching
`DoubleAnchorReceipt`, verifies the inclusion proof against the committed root,
and records the block and checkpoint references. Failure branch: receipt exists
but checkpoint context is stale.

### 8.2 Exemplar 2 — External anchor delay without chain ambiguity

Scenario: the external BTC anchor has insufficient confirmations while KoreChain
already shows the attestation root committed. The correct conclusion is delayed
external confirmation, not missing sovereign truth. Failure branch: operator
reports the event as if the root itself were uncommitted.

### 8.3 Exemplar 3 — Swap claim dispute

Scenario: a claimant alleges that the bridge accepted a claim without valid
timing evidence. The operator inspects `swap_id`, HTLC expiry, bridge
attestation, chain commitment, and any observer notes before concluding whether
the claim was lawful.

### 8.4 Exemplar 4 — Replay after checkpoint drift

Scenario: monitoring shows a service lag between mesh fanout and checkpoint
publication. The operator uses `ReplayLedger` extracts plus the last healthy
`CheckpointManifest` to reconstruct the sequence and isolate the lag source.

### 8.5 Exemplar 5 — Quorum certificate inspection

Scenario: an auditor requests proof that a checkpoint was quorum-ratified. The
operator retrieves the `quorum_certificate`, validates signer membership against
the active epoch, and cross-checks the certificate against the checkpoint root.

## 9. Common Pitfalls & Corrective Doctrine

1. Treating external confirmation as stronger than KoreChain commit.
2. Accepting screenshots instead of reproducible proof material.
3. Forgetting to link bridge attestation back to custody context.
4. Confusing observer acknowledgement with validator ratification.
5. Ignoring checkpoint freshness when reading a receipt.
6. Assuming replay is only for catastrophic incidents.
7. Treating quorum latency as harmless operational noise.
8. Mixing corridor evidence from separate treaty routes.
9. Omitting confirmation-depth notes from external anchor review.
10. Failing to note whether exclusion proof or inclusion proof was requested.

## 10. Exam Preparation Map

The written paper tests named concepts, proof interpretation, and doctrinal
distinctions from sections 4 through 9. The lab runbook exercises proof requests,
checkpoint inspection, replay review, and bridge-evidence handling. The viva
expects the candidate to defend why a given chain or bridge artefact is or is
not constitutionally sufficient.

## 11. Reading List

1. `docs/whitepapers/koreacademy.md`
2. `docs/whitepapers/korechain-certification.md`
3. `docs/whitepapers/build/courses/curriculum.py`
4. RFC 6962
5. FATF Recommendation 16 guidance
6. Basel cryptoasset prudential treatment
7. MAS PS-N02 guidance
8. FCA CP23/23
9. NIST SP 800-57
10. FIPS 140-3
11. Academy Bond of Honour doctrine

## 12. Closing Statement

The Associate handbook teaches the candidate to read Kore Nation chain and
bridge evidence with the seriousness normally reserved for settlement or
sanctions operations. Every proof, checkpoint, attestation, and replay extract
is treated as institutional evidence rather than developer convenience.

The Associate who masters this handbook is prepared to enter supervised chain
and bridge work without confusing visibility for authority, observer signals for
committed truth, or external confirmation for sovereign memory.