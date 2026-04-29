# KoreChain-DLT -- Validator Operations -- Architect (KN-X-DLT-VO) -- Student Handbook

## 1. Abstract

This student handbook is the sovereign institutional textbook for the KoreChain-DLT Validator Operations
Architect credential (`KN-X-DLT-VO`, reference `KN-CM-DLT-VO-X-001`). It is authored from the production
codebase and sovereign operating doctrine of the Kore Nation. The handbook carries candidates from
prerequisite literacy to doctrinal and architectural competence at the Architect tier, encompassing the
design, specification, and governance of production KoreChain validator networks.

The Architect tier differs fundamentally from the Engineer tier in its locus of obligation: whereas the
Engineer executes within a defined topology, the Architect designs the topology itself. Every architectural
decision made at this tier is a sovereign commitment -- binding the network to a quorum size, a key custody
model, a slashing schedule, and a disaster-recovery posture that will govern real settlement for years.
The weight of that commitment is the doctrinal foundation of this handbook.

The handbook covers the three anchor modules -- `KoreChain.Validators`, `KoreChain`, `KoreMesh (validator
transport)` -- and the sovereign doctrine that binds them. Every concept is anchored to a named subsystem;
every architectural claim is referenced to production code or a sovereign standard. The handbook is the
examiner's marking reference and the candidate's study text throughout the programme.

The handbook is part of the six-artefact credential pack: `01-syllabus.md`, `02-handbook.md` (this
document), `03-lab-runbook.md`, `04-mock-exam.md`, `05-case-scenarios.md`, and `06-instructor-guide.md`.
All six artefacts together form the credential pack for `KN-X-DLT-VO`.

The handbook adopts sovereign institutional prose: third-person, formal present tense, British English.
Commands appear in fenced code blocks; topology options and trade-off matrices appear as tables; doctrinal
statements appear as numbered lists; Architecture Decision Records appear as structured subsections.

The credential is valid for 24 months from issue. Re-attestation is required annually. Full renewal at
month 24. The Bloom ceiling for this tier is Evaluate and Create across all fifteen learning outcomes.

---

## 2. Sovereign Pillars

1. Genesis pipeline -- stage-gated validator activation.
2. BFT quorum maths and threshold-signature operation.
3. Epoch rotation and key hygiene.
4. Slashing conditions and forfeiture ledger.
5. Validator observability -- DriftScore, QuestLedger.
6. Disaster recovery with deterministic replay.
7. Evidence must survive Board, regulator, and sovereign-auditor scrutiny.

The Architect tier adds an eighth obligation derived from the seven pillars above:

8. Every architectural decision that affects any of the seven pillars must be recorded in a ratified
   Architecture Decision Record (ADR) before it enters production, and that ADR must be retrievable
   within three minutes of a Board or regulator request.

Faculty must recite pillar 7 explicitly at the opening of every module delivery session to ensure the
sovereign posture is present in every candidate's working consciousness before module content begins.

---

## 3. Doctrinal Context

### 3.1 Why the Architect tier exists

The Kore Nation operates the Validator Operations corridor as a sovereign instrument of settlement -- not
a commercial offering, not an experiment, but a fiduciary instrument whose correctness is the basis of
sovereign finality. Sovereign finality demands infrastructure designed to sovereign standards: not merely
operationally competent infrastructure, but infrastructure whose topology, key hierarchy, consensus
parameters, slashing rules, and recovery procedures have been consciously designed, documented, and
ratified by a credentialled Architect.

An operator who holds only the Engineer credential can execute within a defined design. An operator who
holds the Architect credential can produce the design itself -- including specifying the quorum size,
placing validators across fault domains, choosing the key custody model, setting slashing thresholds, and
producing the disaster-recovery plan for validator-set loss. The Architect is accountable for those choices
in production, in audit, and before the Board of Examiners.

The Architect credential therefore demands Bloom levels of Evaluate and Create across all fifteen learning
outcomes, requiring candidates to synthesise design artefacts under examination conditions that are
functionally equivalent to production-shaping decisions. A candidate who can only describe a concept has
not reached the Architect tier; a candidate who can design a system that correctly implements the concept
under regulatory constraints has.

The prerequisite for the Architect credential is the Engineer credential in the same or an adjacent track,
together with 48 months of aggregate sovereign operating experience and at least one authored and ratified
sovereign design document on the record. These prerequisites are enforced by the Academy Registrar and
verified before assessment begins.

### 3.2 The Validator Operations track and its doctrinal posture

The Validator Operations track carries the mission statement: *Operate a production KoreChain validator
under sovereign discipline.*

Its anchor modules are `KoreChain.Validators`, `KoreChain`, and `KoreMesh (validator transport)`. Its
governing concepts include `GenesisPipeline`, `ValidatorKeyHierarchy`, `BFTQuorum`, `EpochRotation`,
`SlashingLedger`, `DoubleSignGuard`, `SafetyLivenessPair`, `ValidatorDossier`, `AttestationGossip`,
`ConsensusReplay`, `CheckpointManifest`, `BondSlashSchedule`, `FinalityCertificate`, `ValidatorUptimeSLO`,
and `EpochRetroAttestation`. Every concept is anchored to at least one of the five regulatory standards
that govern this track.

The track's regulatory anchors are:

1. BIS Principles for Financial Market Infrastructures -- governs network resilience, finality, and
   settlement certainty across the validator quorum.
2. MAS Notice PSN02 (PT & DPT operators) -- governs key custody, operational risk, and the
   `ValidatorDossier` obligations for legal-entity identification.
3. ISO/IEC 27035 (Incident management) -- governs incident response procedures, evidence capture, and
   the escalation chain from sentinel alert to Board notification.
4. SOC 2 Type II -- governs availability, confidentiality, and processing-integrity controls across
   the validator infrastructure.
5. IOSCO Principles for the oversight of ETN/ETP markets -- governs market-facing finality
   representations and the validator's role in producing `FinalityCertificate` records for external
   consumers.

The Architect must be able to map any design decision to the regulatory anchor that governs it, and to
show how the chosen design satisfies or strengthens that anchor's requirements. The inability to make
this mapping is treated as a doctrinal gap and is examined accordingly.

### 3.3 The Bond of Honour and its architectural dimension

The Bond of Honour is absolute. It binds all participants on the sovereign corridor --candidates,
operators, architects, and faculty -- unconditionally and without exception. For the Architect tier,
the Bond of Honour has a specific architectural dimension: the Architect must not ratify a design that
the Architect knows to be non-compliant or unsafe, even under commercial or operational pressure.
Ratification of a known-unsafe design is a Bond infraction of the highest severity and is referred to
the Board of Examiners and the Academy Registrar without exception.

Every ADR produced by an Architect candidate carries an implied Bond attestation. The candidate
certifies, in producing the ADR, that the design is compliant with all relevant regulatory anchors,
that the failure modes have been considered and mitigated, and that the evidence obligations have been
specified. Fabrication or omission in an ADR is treated as evidence fabrication under Bond doctrine,
which is a terminal Bond infraction resulting in immediate escalation to the Board and revocation of
any in-progress credential candidacy.

The Bond of Honour also applies to the design review process. When the Architect reviews a colleague's
ADR, the reviewing Architect certifies the adequacy of the design under their own Bond. Countersignature
of a defective ADR is a Bond infraction of the same severity as authoring a defective ADR.

### 3.4 Failure modes guarded against at the Architect tier

The handbook is structured in part defensively -- organised around the failure modes the Kore Nation
guards against at this tier. Each failure mode has a named design remedy; each remedy has evidence
obligations that the Architect must discharge.

- **Quorum-insufficiency failure.** A validator network designed with insufficient quorum size -- below
  the threshold of N validators with âŒˆ2N/3âŒ‰+1 required for finality -- cannot produce threshold
  signatures and will halt. The Architect must specify the minimum quorum size for the target corridor
  and provide fault-domain placement sufficient to survive a single-site failure without falling below
  threshold. Failure to do so is the primary compliance risk under BIS Principles.

- **Key-custody failure.** A validator key hierarchy designed without HSM custody for the root and
  epoch keys is non-compliant under MAS Notice PSN02. The Architect must specify HSM placement at all
  three tiers of the `ValidatorKeyHierarchy`, the key rotation schedules, and the delegation path from
  root to operational keys. The Architect must produce evidence that the design has been reviewed by
  the sovereign custodian before any validator is activated under it.

- **Slashing-governance failure.** A `BondSlashSchedule` that is too aggressive halts honest validators
  experiencing network degradation; one that is too permissive fails to deter misbehaviour. The
  Architect must specify penalty thresholds with documented economic reasoning, tie them to
  `DoubleSignGuard` detection parameters, and record the governance review that ratified the schedule.

- **Upgrade-race failure.** An uncoordinated validator upgrade leaves part of the quorum on an
  incompatible protocol version, breaking threshold aggregation. The Architect must produce an upgrade
  strategy that gates protocol version transitions through `GenesisPipeline` stage checks and enforces
  quorum-level version agreement before any epoch boundary is crossed.

- **Disaster-recovery failure.** Loss of sufficient validators to drop the live set below quorum
  threshold halts the network. The Architect must design a disaster-recovery path including cold-standby
  validators, deterministic replay via `ConsensusReplay`, and a sovereign-authorised emergency
  quorum-reconstitution procedure. The DR path must be tested at least quarterly.

- **Evidence-gap failure.** An anchor SLO breach leaves records without `anchor_tx_id` values. If
  sufficient records accumulate in the `anchor_pending=true` state, a regulatory inspection will find
  an evidentiary gap. The Architect must design the compaction watchdog and the anchor-retry pipeline
  to ensure that `anchor_pending` records are resolved within 300 seconds regardless of write volume.

### 3.5 Architectural scope of the LICK signing scheme

The LICK signing scheme -- HMAC-SHA256 for body integrity and RSA-4096 for envelope authenticity -- is
the sovereign authentication layer for all corridor operations. At the Architect tier, candidates must
understand LICK's architectural implications:

1. Every API request carries an `Authorization` header containing the LICK-signed envelope. The
   signature includes the request timestamp, preventing replay attacks beyond the 90-second SLO window.

2. Every evidence record written by a module is LICK-signed by the writing process. The signature is
   retained with the record for the full seven-year retention period, enabling post-hoc verification
   of evidence provenance.

3. The `FinalityCertificate` is a LICK-signed aggregate of the quorum's threshold signatures. The
   external consumer verification path relies on the RSA-4096 envelope to establish authenticity
   without requiring access to internal KoreChain state.

4. ADRs are LICK-signed by the authoring Architect and countersigned by the reviewing Architect. Both
   signatures are retained with the ADR and must be available to the Board of Examiners on demand.

---

## 4. Module Deep-Dives -- Architect Perspective

### 4.1 KoreChain.Validators

#### 4.1.1 Purpose and charter

`KoreChain.Validators` is the sovereign control surface responsible for the validator activation pipeline
with cryptographic stage gates. Its charter is to make `GenesisPipeline` and related corridor evidence
attributable, reviewable, and governable within the doctrinal posture:

> "Genesis pipeline -- stage-gated validator activation."

Every production action on `KoreChain.Validators` is LICK-signed (HMAC-SHA256/RSA-4096), timestamped,
and anchored on KoreChain within the sovereign evidence SLO: 90 seconds for write operations; 300 seconds
for batch compactions. KoreChain anchor cadence is at minimum every 15 minutes, independent of individual
write SLOs, ensuring that any 15-minute window in the audit trail has at least one anchor event. No
operation completes without an anchor reference except under a documented sovereign compaction-lag waiver
countersigned by the Lead Faculty or Board of Examiners.

#### 4.1.2 Architectural responsibilities for this module

At the Architect tier, candidates are responsible for designing the following surfaces within
`KoreChain.Validators`:

1. **GenesisPipeline stage-gate specification.** The Architect defines the cryptographic stage gates
   that a candidate validator must pass before entering the active set. The canonical gate sequence is:
   (a) key-generation attestation from the HSM; (b) `ValidatorDossier` submission and review acceptance;
   (c) HSM-custody proof for the operational key; (d) KoreID registration and persona certificate
   issuance; (e) quorum-sponsor countersignature from at least two existing active validators. The number
   and ordering of gates is fixed by design; the Architect must document the rationale for any deviation
   from the canonical sequence in an ADR.

2. **Validator activation topology.** The Architect specifies how new validators enter the active set
   without temporarily reducing the threshold below âŒˆ2N/3âŒ‰+1. The standard pattern is a two-phase
   activation: the new validator joins as an observer, accumulates `EpochRetroAttestation` records across
   at least one full epoch, and then graduates into the active signing set at the next epoch boundary.
   The graduation is gated through `GenesisPipeline` stage 5 (quorum-sponsor countersignature), which
   requires the current active quorum to threshold-sign the activation record.

3. **EpochRotation design.** The Architect specifies the epoch duration, the key-rotation schedule
   within each epoch, and the mechanism by which the new epoch's validator-set commitment is propagated
   through `KoreMesh`. The design must account for the risk that a key-rotation event coincides with a
   validator node restart, which can produce a `SafetyLivenessPair` violation if the operational key is
   not available within the restart window. The canonical mitigation is a pre-provisioned key: the new
   epoch's operational key is derived and loaded into the host HSM at least one slot before the epoch
   boundary, so that the validator can sign immediately upon epoch transition.

4. **ConsensusReplay storage design.** `ConsensusReplay` requires access to all `EpochRetroAttestation`
   records from the epoch being replayed, the `CheckpointManifest` preceding the replay window, and all
   block-level signing records within the window. The Architect must specify the storage architecture
   for these inputs -- including off-site replication, access controls, and integrity verification --
   such that replay is possible even after a full data-centre loss.

5. **FinalityCertificate production path.** The `FinalityCertificate` is the on-chain instrument of
   finality for external consumers. The Architect must design the production path: threshold-signature
   aggregation in `KoreMesh`, certificate assembly in `KoreChain.Validators`, write to `KoreChain` within
   the 90-second SLO, and publication to the external consumer endpoint. The consumer verification path
   must not require access to internal KoreChain state.

#### 4.1.3 Named subsystem components

| Component | Description | Architectural concern |
|---|---|---|
| `GenesisPipeline` | Validator activation pipeline with cryptographic stage gates | Stage-gate count, ordering, rollback path |
| `EpochRotation` | Periodic epoch boundary with validator set commitment | Duration, overlap window, commitment propagation |
| `SafetyLivenessPair` | Invariant pair observed on every block proposal | Monitoring surface, SLO breach threshold |
| `ConsensusReplay` | Deterministic replay tool for post-incident forensics | Storage requirements, retention, access controls |
| `FinalityCertificate` | Quorum-signed finality artefact for external consumers | Signature scheme, consumer verification path |

#### 4.1.4 Canonical data model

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
| `epoch_seq` | bigint | Epoch sequence number at time of record | 7 years |
| `validator_set_hash` | varchar(128) | Hash of active validator set commitment | 7 years |
| `genesis_stage` | smallint | Current GenesisPipeline stage ordinal (1--5) | 7 years |
| `finality_cert_ref` | varchar(256) | Reference to associated FinalityCertificate | 7 years |

All fields are retained for seven years per sovereign evidence doctrine, regardless of operational status.
The `anchor_pending` flag is the primary operational signal for the compaction watchdog; any record with
`anchor_pending=true` that is older than the 300-second batch SLO is escalated to Sentinel automatically.

#### 4.1.5 Sovereign API surfaces

```
GET  /v1/validator-operations/korechain_validators/status
GET  /v1/validator-operations/korechain_validators/evidence/{id}
POST /v1/validator-operations/korechain_validators/review
POST /v1/validator-operations/korechain_validators/attest
POST /v1/validator-operations/korechain_validators/anchor
GET  /v1/validator-operations/korechain_validators/epoch/{seq}
POST /v1/validator-operations/korechain_validators/genesis-stage/{stage}
GET  /v1/validator-operations/korechain_validators/validator-set
POST /v1/validator-operations/korechain_validators/finality-cert
GET  /v1/validator-operations/korechain_validators/consensus-replay/{checkpoint}
```

All endpoints require a valid LICK-signed `Authorization` header and an `X-Kore-Corridor` header matching
the caller's entitlement scope. Requests lacking either header are refused with HTTP 401 and a Sentinel
`CASE_OPEN`. All responses carry an `X-Kore-Anchor-Pending` header indicating whether the written record
has been anchored within the SLO.

#### 4.1.6 `ValidatorKeyHierarchy` architectural considerations

`ValidatorKeyHierarchy` represents: *Root/Epoch/Operational key tree with HSM custody.*

At the Architect tier, the candidate must design the full three-level hierarchy:

1. **Root key.** Generated and held entirely within a FIPS 140-2 Level 3 or equivalent HSM. Never
   exported in plaintext under any circumstances. Signs only epoch keys and ADR-level commitments.
   Rotation cadence: annual, requiring a Board-level key ceremony with M-of-N custodian quorum
   (minimum M=3, N=5). All ceremony events are LICK-signed and anchored to `KoreChain`.

2. **Epoch key.** Derived from the root key using the HSM's key-derivation function, with the epoch
   sequence number as the derivation parameter. Signs operational keys and `EpochRotation` commitment
   records. Rotation cadence: per epoch boundary. Distribution to per-data-centre epoch HSM clusters
   occurs in the pre-distribution window (the final 10% of the preceding epoch).

3. **Operational key.** Used for block signing and `AttestationGossip`. Lives in a hardware security
   module accessible to the running validator process but never directly accessible to operators.
   Rotation cadence: per epoch boundary, or on compromise detection via the key-revocation path.
   Derived from the epoch key by the per-data-centre epoch HSM at the start of each epoch.

The `FinalityCertificate` aggregation scheme must be compatible with all three key levels. The Architect
must specify the signing scheme (RSA-4096 for envelope, HMAC-SHA256 for body) at each key level and
document the chain-of-custody path from root to operational key in the `ValidatorDossier`.

#### 4.1.7 `BFTQuorum` capacity and sizing

`BFTQuorum` represents: *âŒˆ2N/3âŒ‰+1 threshold signature rule enforced per epoch.*

The Architect determines the value of N -- the total validator count -- and thereby the minimum quorum
threshold âŒˆ2N/3âŒ‰+1. The following table illustrates the relationship between N, threshold, and fault
tolerance:

| Total validators (N) | Quorum threshold âŒˆ2N/3âŒ‰+1 | Max byzantine faults | Min honest validators |
|---:|---:|---:|---:|
| 4 | 3 | 1 | 3 |
| 7 | 5 | 2 | 5 |
| 10 | 7 | 3 | 7 |
| 13 | 9 | 4 | 9 |
| 16 | 11 | 5 | 11 |
| 21 | 14 | 7 | 14 |
| 31 | 21 | 10 | 21 |

The Architect must select N based on: the corridor's fault-domain count; the expected churn rate; the
compliance requirement that a single-site failure must not reduce the live set below quorum; and the
latency budget imposed by the corridor's settlement SLO. The canonical minimum for a sovereign production
corridor is N=7, placing the quorum threshold at 5. For corridors requiring single-domain-loss tolerance
with three domains, N=10 is the minimum.

---

### 4.2 KoreChain

#### 4.2.1 Purpose and charter

`KoreChain` is the sovereign ledger and anchoring layer within the Validator Operations track. Its charter
is to make `ValidatorKeyHierarchy` and related corridor evidence attributable, reviewable, and governable
within the doctrinal posture:

> "BFT quorum maths and threshold-signature operation."

Every production write to `KoreChain` is LICK-signed (HMAC-SHA256/RSA-4096), timestamped, and anchored
within the sovereign SLO: 90 seconds for individual write operations; 300 seconds for batch compactions.
KoreChain anchor cadence is at minimum every 15 minutes regardless of write volume, ensuring that a
regulator querying the chain will never find a gap exceeding 15 minutes even under low-load conditions.

#### 4.2.2 Architectural responsibilities for this module

1. **SlashingLedger design.** The Architect specifies the `SlashingLedger` schema, the offence
   classification taxonomy (aligned with `BondSlashSchedule`), and the forfeiture calculation rules.
   The calculation must be deterministic: given the same evidence inputs and `BondSlashSchedule` version,
   all validators must compute the same slash amount. The `SlashingLedger` must be auditable by external
   regulators without requiring access to internal KoreChain state beyond the public ledger.

2. **ValidatorDossier lifecycle.** The Architect specifies the `ValidatorDossier` contents, the KYC/KYB
   depth required for each legal-entity type (individual, legal entity, regulated institution), the
   review cadence (at minimum annual, more frequently for high-value corridors), and the conditions under
   which a dossier becomes stale and triggers automatic validator suspension. MAS Notice PSN02 requires
   that dossier currency be demonstrated on demand to the regulator.

3. **CheckpointManifest cadence.** The Architect specifies the value of N in "committed checkpoint block
   enforced every N epochs" and the evidence obligations associated with each checkpoint. Checkpoints
   are the anchoring points for `ConsensusReplay`; an Architect who sets N too large increases the
   computational cost and elapsed time required for forensic replay after an incident. The canonical
   maximum is N=24 epochs, ensuring that no replay window exceeds 24 hours at a 1-hour epoch duration.

4. **ValidatorUptimeSLO enforcement architecture.** The `ValidatorUptimeSLO` -- 99.95 per cent
   block-signing availability per epoch -- must be enforced by automated monitoring that feeds into the
   `SlashingLedger`. The Architect designs the monitoring pipeline, the downtime detection threshold, the
   grace window before Tier 1 penalty applies, and the escalation chain from uptime breach to slash event.
   The monitoring pipeline must produce a `DriftScore` metric visible in the observability dashboard.

5. **Seven-year retention architecture.** All `KoreChain` records are retained for seven years per
   sovereign evidence doctrine. The Architect must design the retention architecture: primary storage,
   off-site replication, integrity-check cadence, and the procedure for producing a certified retention
   extract on regulator request.

#### 4.2.3 Named subsystem components

| Component | Description | Architectural concern |
|---|---|---|
| `SlashingLedger` | Forfeiture record for validator misbehaviour | Offence taxonomy, determinism, external auditability |
| `ValidatorDossier` | Canonical dossier covering legal entity, custody, insurance | Review cadence, staleness threshold, MAS PSN02 alignment |
| `CheckpointManifest` | Committed checkpoint block enforced every N epochs | Checkpoint interval, replay cost, retention |
| `ValidatorUptimeSLO` | 99.95 per cent block-signing availability SLO per epoch | Monitoring pipeline, DriftScore, grace window |

#### 4.2.4 Canonical data model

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
| `slash_basis_points` | smallint | Slash amount as basis points of bonded stake | 7 years |
| `offence_class` | varchar(32) | Offence class from sovereign taxonomy | 7 years |
| `dossier_ref` | varchar(256) | Reference to associated ValidatorDossier | 7 years |
| `checkpoint_seq` | bigint | CheckpointManifest sequence number | 7 years |

#### 4.2.5 Sovereign API surfaces

```
GET  /v1/validator-operations/korechain/status
GET  /v1/validator-operations/korechain/evidence/{id}
POST /v1/validator-operations/korechain/review
POST /v1/validator-operations/korechain/attest
POST /v1/validator-operations/korechain/anchor
GET  /v1/validator-operations/korechain/slashing-ledger/{validator_id}
POST /v1/validator-operations/korechain/slashing-ledger/record
GET  /v1/validator-operations/korechain/dossier/{entity_ref}
POST /v1/validator-operations/korechain/dossier/submit
GET  /v1/validator-operations/korechain/checkpoint/{seq}
GET  /v1/validator-operations/korechain/uptime/{validator_id}/{epoch_seq}
```

All endpoints enforce LICK-signed `Authorization` and `X-Kore-Corridor` headers. `POST` endpoints
additionally require an `X-Kore-Bond-Attestation` header confirming the caller's Bond of Honour status
for the current session.

#### 4.2.6 `BFTQuorum` design implications for KoreChain

The quorum threshold âŒˆ2N/3âŒ‰+1 determines the minimum signature count required before `KoreChain` will
accept a block as final. The Architect must ensure that the `FinalityCertificate` production path --
from threshold-signature aggregation in `KoreMesh` to record writing in `KoreChain` -- completes within
the 90-second write SLO. Under peak load with N=31, the aggregation path must complete within 30 seconds
to allow for the remaining 60-second network-to-write transit time. This imposes a concrete latency
budget on the gossip-layer design and on the RSA-4096 signature-verification throughput of each validator.

#### 4.2.7 `EpochRotation` coordination via KoreChain

`EpochRotation` is anchored to `KoreChain` through the epoch commitment record, which serves as the
canonical reference for all downstream processes that depend on the current validator set. The Architect
must design the commitment record to include: the new validator-set hash; the epoch sequence number; the
reference to the preceding `CheckpointManifest`; and the threshold signature of the outgoing epoch's
quorum attesting to the handover. Any element missing from the commitment record is a `SafetyLivenessPair`
violation at the epoch boundary and must be escalated to Sentinel immediately.

The epoch commitment record is written at the epoch boundary by the outgoing epoch's proposer. It must
be anchored to `KoreChain` within 90 seconds of the boundary timestamp. If the anchor fails, the
`anchor_pending` watchdog escalates to Sentinel, and the network enters a degraded state until the
commitment record is anchored or the sovereign compaction-lag waiver is invoked.

---

### 4.3 KoreMesh (validator transport)

#### 4.3.1 Purpose and charter

`KoreMesh (validator transport)` is the sovereign peer-to-peer transport layer carrying attestations,
block proposals, and epoch messages across the validator network. Its charter is to make `BFTQuorum` and
related corridor evidence attributable, reviewable, and governable within the doctrinal posture:

> "Epoch rotation and key hygiene."

`KoreMesh` is the subsystem most directly exposed to network-level adversaries. Its design must ensure
that the `AttestationGossip` channel cannot be poisoned with double-signed messages and that the
`DoubleSignGuard` detector has sufficient evidence to raise a slash event before a conflicting fork can
accumulate threshold-level support among honest validators.

#### 4.3.2 Architectural responsibilities for this module

1. **Gossip topology design.** The Architect specifies the overlay topology for `AttestationGossip`.
   The topology affects both propagation latency -- which must fit within the block-proposal window --
   and resilience to node-churn, which must not drop the gossip fanout below the minimum threshold
   required for `BFTQuorum` to observe all attestations before the signing deadline. The canonical
   choice for a N=10 corridor is a structured gossip overlay with fanout=4 and a propagation time of
   approximately 3 hops (t_gossip â‰ˆ 150 ms for inter-continental deployment).

2. **DoubleSignGuard placement.** `DoubleSignGuard` runs as a detector on each validator node and on
   designated sentinel nodes. The Architect must specify: the detection window (the number of slots back
   the guard checks for conflicting signatures on the same block height); the evidence-packaging format
   for a detected double-sign event (including the two conflicting signatures, the block hashes, and
   the validator's persona reference); and the automatic escalation path from detection to
   `SlashingLedger` entry.

3. **BondSlashSchedule integration.** The `BondSlashSchedule` defines the economic penalty schedule
   tied to offence severity. The Architect must ensure that the schedule is consistent with the
   `SlashingLedger` taxonomy in `KoreChain`, that the penalty magnitudes are ratified by the sovereign
   governance body, and that the schedule is published as a sovereign standard document with a version
   identifier referenced in every `SlashingLedger` entry.

4. **EpochRetroAttestation collection.** At epoch close, each validator produces an
   `EpochRetroAttestation` covering its duties during the epoch. The Architect designs the collection
   window (canonical: 60 seconds after epoch boundary), the aggregation mechanism (threshold-signed
   collection by the incoming epoch's quorum), and the storage path for retrospective attestations,
   which are mandatory evidence inputs for any `ConsensusReplay` operation.

5. **AttestationGossip monitoring.** The Architect must design an observability pipeline that tracks
   gossip health: per-validator fanout, message delivery latency, and duplicate-message rate. Anomalies
   in gossip health are early indicators of network partitions or Byzantine behaviour and must feed into
   the Sentinel alert pipeline.

#### 4.3.3 Named subsystem components

| Component | Description | Architectural concern |
|---|---|---|
| `BFTQuorum` | âŒˆ2N/3âŒ‰+1 threshold signature rule enforced per epoch | Aggregation latency, signature scheme |
| `DoubleSignGuard` | Detector preventing double-signing across forks | Detection window, evidence format, escalation |
| `AttestationGossip` | Peer gossip channel carrying attestations across mesh | Topology, fanout, propagation latency |
| `BondSlashSchedule` | Economic penalty schedule tied to offence severity | Governance, versioning, KoreChain consistency |
| `EpochRetroAttestation` | End-of-epoch retrospective attestation of duties performed | Collection window, aggregation, replay compat |

#### 4.3.4 Canonical data model

| Field | Type | Meaning | Retention |
|---|---|---|---|
| `mesh_id` | UUIDv4 PK | Primary identifier | 7 years |
| `corridor_ref` | varchar(64) | Corridor or routing reference | 7 years |
| `persona_ref` | varchar(128) | Responsible persona handle | 7 years |
| `state_code` | smallint | Canonical state ordinal | 7 years |
| `evidence_ref` | varchar(256) | Signed artefact or witness record pointer | 7 years |
| `anchor_tx_id` | varchar(128) | KoreChain anchor transaction reference | 7 years |
| `anchor_pending` | boolean | True if anchor SLO not yet met | 7 years |
| `recorded_at` | timestamptz | Timestamp of capture or state change | 7 years |
| `gossip_fanout` | smallint | Observed gossip fanout at record time | 7 years |
| `double_sign_flag` | boolean | True if double-sign evidence is attached | 7 years |
| `retro_attest_ref` | varchar(256) | Reference to EpochRetroAttestation record | 7 years |
| `slash_schedule_ver` | varchar(32) | BondSlashSchedule version identifier | 7 years |

#### 4.3.5 Sovereign API surfaces

```
GET  /v1/validator-operations/koremesh/status
GET  /v1/validator-operations/koremesh/evidence/{id}
POST /v1/validator-operations/koremesh/attest
POST /v1/validator-operations/koremesh/anchor
GET  /v1/validator-operations/koremesh/gossip/topology
GET  /v1/validator-operations/koremesh/gossip/health
POST /v1/validator-operations/koremesh/double-sign/report
GET  /v1/validator-operations/koremesh/retro-attest/{epoch_seq}
POST /v1/validator-operations/koremesh/retro-attest/submit
GET  /v1/validator-operations/koremesh/slash-schedule/{version}
```

---

## 5. Architecture Patterns

### 5.1 Quorum Topology Options

The Architect chooses a quorum topology for every new corridor deployment. The canonical options and
their trade-offs are as follows.

| Topology | Description | N | Threshold | Fault tolerance | Notes |
|---|---|---:|---:|---|---|
| Symmetric-7 | 7 validators, 3 domains (3-2-2) | 7 | 5 | 1 domain max 2 validators | Minimum for sovereign corridors |
| Symmetric-10 | 10 validators, 5 domains (2-2-2-2-2) | 10 | 7 | 1 domain with single-loss tolerance | Standard production choice |
| Symmetric-16 | 16 validators, 4 domains (4-4-4-4) | 16 | 11 | 1 domain loss; partial 2nd | High-throughput corridor |
| Asymmetric-7+3 | 7 active + 3 cold-standby validators | 7 | 5 active | 1 domain + standby activation | DR-mandated corridors |
| Rolling-21 | 21 validators with epoch-by-epoch rotation | 21 | 14 | 2 domains simultaneously | High-churn corridors |

The fault-tolerance column assumes that validators are placed to satisfy the domain-placement rule: no
single fault domain contains more than âŒŠN/3âŒ‹ validators.

#### 5.1.1 Fault-domain placement rules

1. No single fault domain may contain more than âŒŠN/3âŒ‹ validators, where N is the total active
   validator count.
2. No two validators that together constitute more than âŒŠ(N-1)/3âŒ‹ of the total set may share a
   physical network segment.
3. Each validator must have an independent power circuit, network uplink, and storage subsystem within
   its fault domain.
4. Cold-standby validators must be placed in a fault domain that does not overlap with any active
   validator's domain.
5. Geographic placement must satisfy BIS Principles resilience requirements: a single-site physical
   failure must not halt the network.

#### 5.1.2 Scalability under load

Under peak transaction load, the `BFTQuorum` aggregation path is the primary throughput bottleneck.
The Architect must model the per-block signature-aggregation time as a function of N and gossip latency:

```
t_agg = t_gossip * ceil(log2(N)) + t_verify * (N - threshold + 1)
```

Where `t_gossip` is the single-hop `AttestationGossip` propagation time and `t_verify` is the
per-signature RSA-4096 verification time (approximately 0.5 ms on reference hardware). For N=10 and
t_gossip=50 ms: t_agg â‰ˆ 50*ceil(log2(10)) + 0.5*(10-7+1) = 50*4 + 2 = 202 ms. This is well within
the 90-second finality SLO but must be held in mind when setting the block interval for high-throughput
scenarios.

#### 5.1.3 Geographic placement and BIS Principles alignment

For corridors governed by BIS Principles for Financial Market Infrastructures, the network must tolerate
a single-site failure without SLO breach. This requires that the quorum threshold can be satisfied from
the remaining sites after removing the largest single site. The Architect must demonstrate this property
explicitly in the topology ADR, using a fault-domain table to show that the remaining validators exceed
âŒˆ2N/3âŒ‰+1 after removing any single domain. For N=10 with a 2-2-2-2-2 placement, removal of any single
domain leaves 8 validators, which exceeds the threshold of 7. BIS single-site-loss tolerance is satisfied.

### 5.2 Key Management Architecture

#### 5.2.1 HSM placement model

The sovereign key management architecture for `ValidatorKeyHierarchy` requires three tiers of HSM
placement, each at a distinct security level:

| Tier | Key type | HSM class minimum | Location | Access model |
|---|---|---|---|---|
| Root | Root signing key | FIPS 140-2 Level 3 | Sovereign vault, offline | M=3-of-5 custodian quorum |
| Epoch | Epoch signing key | FIPS 140-2 Level 2 | Per-data-centre HSM cluster | Automated, root-HSM countersigned |
| Operational | Block-signing key | FIPS 140-2 Level 2 | Per-validator host HSM | Automated, per-epoch derivation |

The Root HSM is offline except during key-generation ceremonies and annual rotation ceremonies. All
ceremony events are LICK-signed by the attending custodians, anchored to `KoreChain` within the 90-second
SLO, and included in the relevant `ValidatorDossier` entries.

#### 5.2.2 Key rotation design

The key rotation schedule addresses the following risk scenarios:

1. **Rotation race condition.** A validator's operational key rotates while a block proposal is in
   flight. The design provisions the new operational key before the epoch boundary and runs both keys
   in parallel for a grace window of one slot, then decommissions the old key atomically.

2. **Epoch key synchronisation failure.** The epoch key must be distributed to all validators before
   the epoch boundary. The pre-distribution window is the final 10 per cent of the preceding epoch.
   Each validator acknowledges receipt; the epoch boundary is only permitted to proceed if all active
   validators have acknowledged. A validator that fails to acknowledge is marked SUSPENDED before the
   boundary.

3. **Root key ceremony failure.** If the root key ceremony fails, no new epoch keys can be generated.
   The Architect must design a contingency path including a sovereign emergency key-custody procedure,
   documented in the ADR, that allows the ceremony to be retried without network downtime.

#### 5.2.3 Key revocation path

When a validator key is suspected of compromise, the revocation path proceeds through the following steps:

```bash
# Step 1: Signal compromise via sovereign client
korecli validator-operations key-revoke \
  --validator-id <id> \
  --key-level operational \
  --evidence <evidence_ref> \
  --corridor <corridor_ref>

# Step 2: KoreChain.Validators marks validator SUSPENDED (state_code=7)
# Step 3: KoreMesh stops accepting attestations from the revoked key
# Step 4: DoubleSignGuard enters heightened monitoring for the validator slot

# Step 5: Generate replacement operational key via epoch HSM
korecli validator-operations key-generate \
  --validator-id <id> \
  --key-level operational \
  --epoch-seq <current_epoch> \
  --out ./new-key.proof

# Step 6: Re-enter active set via GenesisPipeline expedited path
korecli validator-operations genesis-stage advance \
  --validator-id <id> \
  --stage 3 \
  --evidence ./new-key.proof \
  --corridor <corridor_ref>
```

The entire revocation-to-reactivation path must complete within one epoch to avoid a sustained reduction
in the active validator count.

### 5.3 Consensus Protocol Design

#### 5.3.1 Protocol selection rationale

The KoreChain validator network uses a Byzantine Fault Tolerant consensus protocol with threshold-
signature aggregation. The Architect must make the following design decisions for each corridor:

1. **Block interval.** The canonical block interval for a sovereign settlement corridor is 6 seconds,
   providing a throughput ceiling of approximately 10 blocks per minute under nominal conditions.

2. **Proposal rotation scheme.** The block-proposer role rotates among validators each round using a
   deterministic round-robin rotation keyed to the epoch commitment, preventing predictable proposer
   selection without consuming additional entropy or introducing proposer-election complexity.

3. **View-change timeout.** The timeout after which non-producing validators request a view change.
   The canonical value is 4 x block_interval (24 seconds). Shorter timeouts improve liveness under
   transient failures but increase the overhead of view changes under degraded network conditions.

4. **Finality rule.** A block is final when it has accumulated âŒˆ2N/3âŒ‰+1 threshold signatures on its
   hash. The `FinalityCertificate` is produced immediately upon finalisation and written to `KoreChain`
   within the 90-second SLO. No block is treated as final by external consumers before the certificate
   is anchored.

#### 5.3.2 Safety and liveness invariants

The `SafetyLivenessPair` invariant must hold on every block proposal. Safety and liveness are competing
properties in the presence of network partitions (as established by the FLP impossibility result). The
KoreChain design prioritises safety over liveness: the network halts rather than produces conflicting
finalised blocks.

- **Safety:** No two conflicting blocks are final. Safety holds as long as fewer than âŒŠ(N-1)/3âŒ‹
  validators are byzantine, regardless of network conditions.
- **Liveness:** The network produces blocks continuously. Liveness holds as long as more than âŒˆ2N/3âŒ‰
  validators are honest and responsive. Liveness may be temporarily sacrificed during a network
  partition; it is restored as soon as the partition heals without violating safety.

The Architect must document the expected liveness recovery time after a partition event, as a function
of the view-change timeout and the partition duration, in the topology ADR.

#### 5.3.3 Protocol upgrade coordination

Consensus protocol upgrades require coordinated deployment across the full active validator set. The
canonical upgrade procedure gates activation through `GenesisPipeline`:

```bash
# Step 1: Deploy new protocol version to all validators as inactive feature flag
# (performed during epoch N-2 before target activation epoch N)

# Step 2: Submit governance proposal for activation at epoch N
korecli governance proposal create \
  --type protocol-upgrade \
  --target-epoch <N> \
  --protocol-version-hash <hash> \
  --corridor <corridor_ref>

# Step 3: Collect threshold-signature approval from current quorum
# (minimum âŒˆ2N/3âŒ‰+1 signatures required)

# Step 4: At epoch N boundary, GenesisPipeline stages the activation
# Validators not at the new version are marked SUSPENDED before the boundary

# Step 5: Epoch N commitment record includes the protocol version hash
# Post-boundary blocks on the old version are DoubleSignGuard events
```

### 5.4 Disaster Recovery for Validator Set Loss

#### 5.4.1 Failure scenarios and recovery tiers

| Scenario | Validators lost | Network state | Recovery path | Target RTO |
|---|---|---|---|---|
| Single-node failure | 1 | Running (quorum intact) | Hot-standby automatic failover | < 60 s |
| Single-site failure | Up to âŒŠN/3âŒ‹ | Running (quorum intact) | Cold-standby activation via GenesisPipeline | < 15 min |
| Split quorum | > âŒŠ(N-1)/3âŒ‹ | Halted | Sovereign reconstitution procedure | < 4 hours |
| Total set loss | All nodes | Halted | Deterministic replay + sovereign re-genesis | < 24 hours |

The Architect must document and test each recovery tier at least quarterly. Test evidence must be
archived alongside the corridor's DR plan with the standard seven-year retention.

#### 5.4.2 ConsensusReplay for forensic and operational recovery

`ConsensusReplay` is the deterministic replay tool for post-incident forensics and for bootstrapping
replacement validators. The Architect must ensure that replay inputs are available and that the replay
procedure is tested.

```bash
# Initiate ConsensusReplay from last CheckpointManifest
korecli validator-operations consensus-replay \
  --checkpoint-seq <N> \
  --target-block <target_height> \
  --evidence-store s3://sovereign-evidence/validator-ops/ \
  --retro-attest-store s3://sovereign-evidence/retro-attest/ \
  --out ./replay-output/ \
  --verify-hash <checkpoint_manifest_hash>
```

The `--verify-hash` parameter ensures that the replay output is deterministic: if the output hash does
not match the `CheckpointManifest` hash for the same block range, the replay has diverged, which is
itself a Board-level escalation event.

#### 5.4.3 Emergency quorum reconstitution

If the live validator set falls below quorum threshold, the network halts and the sovereign
reconstitution procedure is invoked:

```bash
# Step 1: Board-level authorisation (requires M-of-N Board members)
korecli board reconstitution-authorise \
  --corridor <corridor_ref> \
  --evidence <evidence_ref>

# Step 2: Activate cold-standby validators via GenesisPipeline expedited path
korecli validator-operations genesis-stage batch-advance \
  --validators cold-standby-list.json \
  --authorisation-ref <board_auth_ref> \
  --corridor <corridor_ref>

# Step 3: Produce CheckpointManifest at last final block before halt
korecli validator-operations checkpoint create \
  --block-height <last_final_height> \
  --corridor <corridor_ref>

# Step 4: Verify replay from checkpoint to halt point
korecli validator-operations consensus-replay \
  --checkpoint-seq <last_seq> \
  --target-block <halt_height>

# Step 5: Resume network at reconstituted quorum
korecli validator-operations epoch-start \
  --quorum-source reconstituted \
  --corridor <corridor_ref>
```

A post-reconstitution audit report must be submitted to the Board of Examiners within 48 hours. The
report must include: the root cause of the set loss; the actions taken; the timeline; the evidence
references for each step; and the `anchor_tx_id` values for all reconstitution records.

---

## 6. Architecture Decision Records

Architecture Decision Records are the primary evidence artefact for the Architect tier. Each ADR is
LICK-signed by the authoring Architect, countersigned by the reviewing Architect, anchored to `KoreChain`
within the 90-second SLO, and retained for seven years. The following three ADRs illustrate the required
format, depth, and regulatory alignment.

### 6.1 ADR-001: Quorum Size Selection for Sovereign Settlement Corridors

**Status:** Ratified
**Credential reference:** `KN-CM-DLT-VO-X-001`
**Anchor status:** Anchored to KoreChain at ratification

#### Context

The corridor requires a BFT quorum sufficient to tolerate a single-site failure without halting. The
deployment environment provides five geographically distributed data centres, each in a separate network
segment and power domain. The corridor's settlement SLO requires block finality within 90 seconds.

#### Decision

Select N=10 validators placed across five fault domains in a 2-2-2-2-2 distribution. The quorum
threshold is âŒˆ2x10/3âŒ‰+1 = 7 of 10. After removing any single fault domain (2 validators), the remaining
8 validators exceed the quorum threshold of 7. Single-site-loss tolerance is satisfied.

Three cold-standby validators are provisioned in a sixth domain, on-call for activation via the
`GenesisPipeline` expedited path. The cold-standby set raises the effective N to 13 when activated,
with a threshold of 9, providing a second layer of fault tolerance for scenarios where two domains
are simultaneously unavailable.

#### Consequences

1. Infrastructure cost is proportionally higher than a minimal N=7 design, but the additional three
   validators provide quantifiable risk reduction against the cost of a corridor halt.
2. The gossip propagation time increases marginally for N=10; modelled t_agg â‰ˆ 180 ms at t_gossip=50 ms.
3. `BondSlashSchedule` economic parameters must be calibrated for N=10 to maintain deterrence strength.
4. `ValidatorDossier` programme must cover 10+3=13 legal entities.

#### Regulatory alignment

This decision aligns with BIS Principles for Financial Market Infrastructures, Principle 17 (Operational
Risk), which requires that a financial market infrastructure identify, monitor, and manage its operational
risks and ensure adequate system resilience. Single-site-loss tolerance satisfies the resilience
requirement for a sovereign settlement corridor.

#### Evidence obligation

This ADR is LICK-signed and anchored to `KoreChain`. The fault-domain analysis table must be filed
alongside the ADR. HSM provisioning records for all 13 validators must reference this ADR's anchor
transaction identifier. Retained 7 years.

---

### 6.2 ADR-002: Validator Key Hierarchy and HSM Custody Model

**Status:** Ratified
**Credential reference:** `KN-CM-DLT-VO-X-001`
**Anchor status:** Anchored to KoreChain at ratification

#### Context

The corridor's `ValidatorKeyHierarchy` must satisfy MAS Notice PSN02 operational risk requirements for
key custody. An assessment of the prior design found that operational keys were stored in software key
stores on validator hosts, which provides no hardware attestation and is non-compliant under PSN02.
Additionally, the root key was held by a single custodian, which does not satisfy the sovereignty
requirement for M-of-N custodian quorum.

#### Decision

Adopt a three-tier HSM custody model as specified in Section 5.2 of this handbook. The specific
parameters for this corridor are:

- Root HSM: Thales Luna Network HSM (FIPS 140-2 Level 3) in a sovereign vault, offline.
  Access: M=3 of N=5 designated sovereign custodians.
- Epoch HSM cluster: Per-data-centre Thales Luna Network HSM (FIPS 140-2 Level 2), online.
  Access: Automated by the epoch-key distribution service, countersigned by root HSM.
- Operational HSM: Per-validator Thales Luna Network HSM (FIPS 140-2 Level 2), online.
  Access: Automated by the validator process; never accessible to operators directly.

Key rotation cadence: root key annual; epoch key per epoch boundary; operational key per epoch boundary.

#### Consequences

1. HSM procurement, commissioning, and maintenance represent a material infrastructure cost.
2. Epoch key distribution adds approximately 5 seconds to epoch-boundary processing.
3. Root key ceremony requires physical custodian attendance and takes approximately 4 hours.
4. Operational key compromise is remediable within one slot without halting the network.
5. Root key ceremony failure halts new-validator activation until the ceremony is retried.

#### Regulatory alignment

This decision satisfies MAS Notice PSN02 Section 4.3 (Operational Risk Management) and Section 5.1
(Business Continuity). It also satisfies SOC 2 Type II CC6.1 (Logical access controls) by ensuring
that no single individual has unilateral access to any key tier above the operational level.

#### Evidence obligation

HSM commissioning records for all three tiers, custodian quorum constitution records, and records of
every key-generation ceremony must be included in each affected `ValidatorDossier` and retained for
seven years. The `ValidatorDossier` review must verify HSM currency at each annual review.

---

### 6.3 ADR-003: SlashingLedger Offence Taxonomy and BondSlashSchedule

**Status:** Ratified
**Credential reference:** `KN-CM-DLT-VO-X-001`
**Anchor status:** Anchored to KoreChain at ratification

#### Context

The corridor requires a deterministic `SlashingLedger` with a `BondSlashSchedule` that deters
misbehaviour without inadvertently slashing honest validators under network degradation. The schedule
must be auditable by external regulators, consistent across all validators' local computation, and
ratified by the sovereign governance body before entering production.

#### Decision

Adopt a three-tier offence taxonomy. The taxonomy and associated penalties are as follows:

| Tier | Offence | Detection mechanism | Penalty | Grace window |
|---|---|---|---|---|
| 1 -- Minor | Missed block signing (uptime < 99.95%) | `ValidatorUptimeSLO` monitor | 0.5% bonded stake per epoch | 2 epochs |
| 2 -- Major | Equivocation (two conflicting votes, same height) | `DoubleSignGuard` | 5.0% bonded stake, immediate | None |
| 3 -- Sovereign | Double-sign on a finalised block | `DoubleSignGuard` + `CheckpointManifest` | 100% bonded stake + ejection | None |

All penalty computations are deterministic given the evidence inputs and the `BondSlashSchedule`
version identifier. Every `SlashingLedger` entry references the schedule version. The `QuestLedger`
tracks unresolved slash events for the observability dashboard.

The Tier 2 threshold for "conflicting votes, same height" requires that both votes be signed with the
same epoch operational key. Key-rotation-period votes on different heights are not Tier 2 events.

#### Consequences

1. Tier 1 grace window absorbs routine maintenance windows and transient network events.
2. Tier 2 penalty at 5% per event means that 20 equivocation events fully exhaust the bond.
3. Tier 3 penalty terminates the validator relationship and triggers `GenesisPipeline` de-registration.
4. All penalty events are visible in the `DriftScore` observability metric.

#### Regulatory alignment

This decision aligns with IOSCO Principles for the oversight of ETN/ETP markets, Principle 7, requiring
finality certainty. Tier 3 penalties enforce finality at the economic level by making attacks
economically irrational. It also aligns with BIS Principles Principle 3 (Framework for the
comprehensive management of risks), which requires controls proportionate to the risks managed.

#### Evidence obligation

The `BondSlashSchedule` version identifier must be present in every `SlashingLedger` entry. Each slash
event must produce a LICK-signed evidence record containing: offence evidence reference; offence tier;
computed penalty in basis points; `anchor_tx_id`; and `BondSlashSchedule` version. Retained 7 years.

---

## 7. Compliance Architecture Obligations

The Architect holds obligations across all five regulatory anchors at the design level. The table below
maps each anchor to the design surfaces it governs and the evidence artefacts it requires.

| Regulatory anchor | Governed design surfaces | Required evidence artefacts | Retention |
|---|---|---|---|
| BIS Principles for Financial Market Infrastructures | Quorum topology, fault-domain placement, finality guarantee, network resilience, DR | Topology ADR, fault-domain analysis, `FinalityCertificate` records, DR test evidence | 7 years |
| MAS Notice PSN02 (PT & DPT operators) | `ValidatorKeyHierarchy` custody, `ValidatorDossier` programme, operational risk controls | HSM commissioning records, key ceremony records, `ValidatorDossier` currency log | 7 years |
| ISO/IEC 27035 (Incident management) | Incident detection pipeline, escalation chain, evidence preservation during incident | Sentinel case records, `ConsensusReplay` invocation logs, post-incident audit reports | 7 years |
| SOC 2 Type II | Availability controls, logical access, processing integrity, `ValidatorUptimeSLO` | Uptime monitoring logs, `DoubleSignGuard` alert records, access control reviews | 7 years |
| IOSCO Principles (ETN/ETP markets) | `FinalityCertificate` production, finality certainty, consumer verification path | `FinalityCertificate` records, external consumer verification logs | 7 years |

### 7.1 Sovereign compliance for consensus-level requirements

Regulatory requirements that operate at the consensus level cannot be addressed by application-layer
controls alone. The Architect must embed compliance into the consensus design itself:

1. **Finality certainty (BIS / IOSCO).** The `FinalityCertificate` is the on-chain instrument of
   finality. The certificate must include the quorum-signature aggregation, the block hash, the epoch
   sequence number, and an IOSCO-compliant finality statement. The external consumer verification path
   must not require access to internal `KoreChain` state.

2. **Double-spend prevention (BIS).** The `DoubleSignGuard` is the technical instrument of double-spend
   prevention at the consensus level. Its detection window must be sufficient to catch all equivocation
   attempts across the validator set and produce a Tier 2 slash event before any conflicting block can
   accumulate threshold-level support.

3. **Validator accountability (MAS PSN02).** The `ValidatorDossier` is the compliance instrument for
   validator accountability. Every entity in the quorum must have a current, complete, and Board-ratified
   dossier. Dossier staleness must be detected and remediated before any regulatory inspection.

4. **Incident evidence chain (ISO/IEC 27035).** Every incident affecting the validator network must
   produce a Sentinel case record, a timeline, and a `ConsensusReplay` or manual-investigation output.
   The evidence chain must be complete and unbroken from detection to resolution.

---

## 8. Architect Role Obligations

The following table defines the Architect's specific obligations within the `KN-X-DLT-VO` programme.

| Obligation | Surface | Frequency | Evidence required | Regulatory anchor |
|---|---|---|---|---|
| Produce quorum topology ADR | `BFTQuorum` / `KoreMesh` | Per new corridor | Signed ADR, fault-domain table, BIS Principles mapping | BIS Principles |
| Specify HSM custody model | `ValidatorKeyHierarchy` / `KoreChain` | Per deployment | HSM commissioning record, custody quorum constitution, PSN02 mapping | MAS PSN02 |
| Ratify `BondSlashSchedule` | `SlashingLedger` / `KoreMesh` | Per governance cycle | Signed governance record, schedule version ID, IOSCO mapping | IOSCO Principles |
| Design validator upgrade strategy | `GenesisPipeline` / all modules | Per protocol upgrade | Upgrade strategy ADR, test evidence, SOC 2 mapping | SOC 2 Type II |
| Produce DR design and test | `ConsensusReplay` / `CheckpointManifest` | Per corridor; quarterly test | DR design document, quarterly test evidence | BIS Principles |
| Review `ValidatorDossier` currency | `ValidatorDossier` / `KoreChain` | Annual minimum; quarterly for high-value | Dossier review log, currency attestation, PSN02 mapping | MAS PSN02 |
| Validate `SafetyLivenessPair` invariant | `SafetyLivenessPair` / all modules | Per epoch review | Invariant-check log, epoch performance summary, ISO 27035 mapping | ISO/IEC 27035 |
| Countersign `FinalityCertificate` design | `FinalityCertificate` / `KoreChain` | Per protocol version | Signed design review record, IOSCO mapping | IOSCO / BIS |
| Maintain seven-year evidence archive | All modules | Continuous | Archive integrity check, retention log, regulator-extract test | All anchors |
| Escalate Bond infraction | Bond of Honour | Immediate on observation | Escalation record to Board of Examiners, unconditional | Bond doctrine |

---

## 9. Failure-Mode-to-Design-Remedy Matrix

The following matrix maps each identified failure mode to the design remedy the Architect is responsible
for implementing. The Architect must extend this matrix as new failure modes are identified through
incident review or regulatory assessment.

| Failure mode | Subsystems affected | Design remedy | Evidence obligation |
|---|---|---|---|
| Quorum below threshold after site failure | `BFTQuorum`, `KoreMesh` | N>=10, 5-domain placement; cold-standby | Topology ADR, fault-domain analysis |
| Root key compromise | `ValidatorKeyHierarchy`, `KoreChain` | Offline root HSM, M=3-of-5 custodians, annual ceremony | Key ceremony records, custodian log |
| Epoch key distribution failure before boundary | `ValidatorKeyHierarchy`, `KoreChain.Validators` | Pre-distribution window (10% of epoch), receipt acknowledgement | Distribution log, epoch commitment record |
| Double-sign event | `DoubleSignGuard`, `SlashingLedger` | Detection window >= finality depth; Tier 2 auto-escalation | Alert record, `SlashingLedger` entry |
| Uptime SLO breach | `ValidatorUptimeSLO`, `SlashingLedger` | Automated monitoring, `DriftScore` feed, 2-epoch grace for Tier 1 | Uptime log, epoch performance summary |
| Protocol version split across quorum | `GenesisPipeline`, `BFTQuorum` | Feature-flag gate, epoch-boundary activation, threshold governance approval | Governance proposal, activation record |
| Gossip propagation failure | `AttestationGossip`, `BFTQuorum` | Redundant gossip paths; fanout monitoring; automatic topology repair | Gossip health log, fanout alert records |
| ConsensusReplay data unavailable | `ConsensusReplay`, `CheckpointManifest` | Off-site archive; checkpoint cadence <= 24 hours; quarterly DR test | Archive integrity check, checkpoint log |
| `ValidatorDossier` staleness | `ValidatorDossier`, `KoreChain` | Automated staleness detection; auto-suspension at T+90 days without review | Dossier review log, suspension event record |
| `SafetyLivenessPair` violation at epoch boundary | `SafetyLivenessPair`, `EpochRotation` | Pre-provisioned key, 1-slot parallel run, atomic decommission | Epoch-boundary log, key-handover timing record |
| `FinalityCertificate` production failure | `FinalityCertificate`, `KoreChain` | Retry within 90-second SLO; Sentinel alert at T+10 s without certificate | Certificate production log, Sentinel alert |
| `ConsensusReplay` divergence | `ConsensusReplay`, `CheckpointManifest` | Hash verification against `CheckpointManifest`; divergence = Board escalation | Replay verification report, hash comparison |
| `anchor_pending` accumulation | All modules | Compaction watchdog; 300-second SLO enforcement; automatic re-queue | Watchdog log, anchor retry records |
| Validator not responsive during view change | `SafetyLivenessPair`, `KoreMesh` | View-change timeout = 4x block_interval; `ValidatorUptimeSLO` monitor | View-change log, uptime alert record |

---

## 10. Examination Readiness Summary

At the Architect tier, the candidate must demonstrate the following competencies without external
reference during viva, written examination, or artefact-inspection sessions:

1. Name all fifteen learning outcome concepts and map each to its subsystem and doctrinal pillar.
   The fifteen concepts are: `GenesisPipeline`, `ValidatorKeyHierarchy`, `BFTQuorum`, `EpochRotation`,
   `SlashingLedger`, `DoubleSignGuard`, `SafetyLivenessPair`, `ValidatorDossier`, `AttestationGossip`,
   `ConsensusReplay`, `CheckpointManifest`, `BondSlashSchedule`, `FinalityCertificate`,
   `ValidatorUptimeSLO`, and `EpochRetroAttestation`.

2. Compute the BFT quorum threshold âŒˆ2N/3âŒ‰+1 for any given N and verify whether a stated fault-domain
   placement satisfies single-site-loss tolerance under BIS Principles.

3. Describe the three-tier `ValidatorKeyHierarchy` and state the FIPS 140-2 level required at each tier,
   together with the rotation cadence and the ceremony requirements for the root tier.

4. Recite the five regulatory anchors and map at least two named design surfaces to each anchor.

5. Produce a draft ADR in examination conditions -- covering context, decision, consequences, regulatory
   alignment, and evidence obligation -- within 30 minutes, to a standard acceptable to the Board.

6. Locate, in the audit trail, any named concept record within three minutes of a panel request,
   citing the `anchor_tx_id` and the `state_code` without assistance.

7. Explain the failure-mode-to-design-remedy matrix row for any given failure mode, including all
   evidence obligations associated with the remedy and the regulatory anchors that govern it.

8. Demonstrate understanding of the LICK signing scheme (HMAC-SHA256/RSA-4096) and explain its role
   in the evidence SLO (90-second write; 300-second batch) and in the 15-minute KoreChain anchor
   cadence.

The credential `KN-X-DLT-VO` is awarded when the candidate demonstrates all of the above at a standard
acceptable to the Board of Examiners. It is valid for 24 months and requires annual abbreviated
re-attestation. Full renewal is required at month 24.

---

## 10. Failure-Mode Matrix

The following matrix defines the canonical failure modes for sovereign validator infrastructure,
their detection mechanisms, their impact on safety and liveness, and the required response path.

| Failure mode | Detection mechanism | Safety impact | Liveness impact | Response path |
|---|---|---|---|---|
| Quorum-insufficiency (< threshold active) | `AttestationGossip` quorum counter | None (chain halts safely) | CRITICAL (halted) | Emergency quorum reconstitution |
| Epoch key distribution failure | Distribution service acknowledgement window | None (if caught before boundary) | MAJOR (boundary halted) | Suspend unacknowledged validators; proceed with reduced set |
| Operational key compromise (suspected) | Out-of-band signal; anomalous signing pattern | HIGH (potential equivocation) | Moderate (one validator out) | Suspend immediately; initiate key revocation |
| Double-sign -- equivocation | `DoubleSignGuard` Tier 2 alert | LOW (no finalised conflict) | None (one validator penalised) | Tier 2 slash; evidence record; `SlashingLedger` entry |
| Double-sign -- finality attack | `DoubleSignGuard` Tier 3 alert | CRITICAL (conflicting finalised blocks) | None | Tier 3 slash (100%); network halt; Board escalation |
| Validator uptime breach | `DriftScore` alert; `QuestLedger` trend | None | Low-Moderate | Grace window; Tier 1 slash if persistent |
| Anchor SLO breach (individual) | `anchor_pending` watchdog (T+90s) | None | None | Alert; investigate; resolve within 300s |
| Anchor SLO breach (batch) | `anchor_pending` watchdog (T+300s) | None | None | Sentinel `CASE_OPEN`; compaction-lag waiver if systemic |
| Anchor cadence breach (> 15 min) | Cadence monitor | None | None | Escalate; Board notification |
| `ValidatorDossier` staleness (> 12 months) | Annual review calendar | None | None | Expedited review; T+90d suspension rule |
| HSM hardware failure (operational tier) | HSM health monitor | None (if detected) | MAJOR (validator offline) | Standby HSM activation; key re-load |
| HSM hardware failure (epoch tier) | Distribution service error | MAJOR (if during pre-distribution) | MAJOR | Emergency epoch-key generation; Board notification |
| Root key ceremony failure | Ceremony attendance confirmation | None (if root key not expired) | None | Reschedule; emergency procedure if root key near expiry |
| `ConsensusReplay` divergence | Hash comparison in DR test | FORENSIC (past state uncertain) | None | Forensic investigation; Board notification; ISOC 27035 report |
| `CheckpointManifest` missing | DR test pre-check | FORENSIC | None | Reconstruct from `EpochRetroAttestation` chain; document gap |
| Split-protocol epoch boundary | Protocol version check in `GenesisPipeline` gate | CRITICAL (potential incompatibility) | CRITICAL | Halt; roll back or advance validators; re-arm gate |
| `ValidatorUptimeSLO` below SLO (consecutive epochs) | `DriftScore` trend; `QuestLedger` | None | Low-Moderate | Tier 1 slash after grace; investigate root cause |
| Network partition (< threshold visible) | Gossip connectivity monitor | None (chain halts safely) | CRITICAL | Wait for partition heal; DR test if prolonged |
| LICK signature verification failure | Gateway 401 response; Sentinel alert | None (request rejected) | None | Key rotation check; investigate expired or revoked key |
| `corridor_ref` mismatch in API request | Gateway header validation | None (request rejected) | None | Investigate misconfiguration; update request headers |

---

## 11. Architect Role Obligations

The Architect credential holder (`KN-X-DLT-VO`) is bound by the following obligations, which are
enforced by the Bond of Honour and are active for as long as the credential is held.

### 11.1 Design Obligations

1. Every corridor design produced by the credential holder must include a quorum specification
   demonstrating single-site-loss tolerance, a regulatory compliance mapping table, and an evidence
   obligation schedule. Designs that omit any of these components are incomplete and may not be
   countersigned.
2. Every ADR must be LICK-signed by the authoring Architect and countersigned by a second credential
   holder. An ADR countersigned by a person who is not a credential holder is void.
3. Every design must be anchored to `KoreChain` within 90 seconds of the LICK signature being applied.

### 11.2 Review Obligations

4. A credential holder who countersigns an ADR is held to the same Bond liability as the author.
   Countersigning a defective ADR is a Bond infraction of the same severity as authoring the defect.
5. A credential holder who identifies a design defect in another Architect's work must notify the
   authoring Architect and, if the defect is not resolved within 5 business days, escalate to the
   Lead Faculty.
6. A credential holder may not countersign their own ADR. Self-countersignature is void.

### 11.3 Evidence Obligations

7. The credential holder must ensure that all evidence records produced under their authority are
   anchored to `KoreChain` within the applicable SLO and retained for seven years.
8. The credential holder must respond to any regulatory or sovereign-auditor evidence request within
   the timeframe specified in the request. Failure to respond is a MAJOR Bond infraction.
9. The credential holder must maintain a current understanding of all five regulatory anchors and
   their implications for every corridor they have designed or reviewed.

### 11.4 Ongoing Competency

10. The credential holder must complete an annual credential renewal review with the Lead Faculty
    or Board of Examiners. Failure to complete the annual renewal results in credential suspension.
11. The credential holder must disclose any material change in their circumstances that affects
    their ability to fulfil the Architect role (e.g., change of employer, regulatory sanction) to
    the Board of Examiners within 30 days of the change.

---

## 12. Examination Readiness Checklist

Before the credential examination, every candidate should be able to answer affirmatively to every
item on this checklist without reference to any document.

**Sovereign doctrine**
- [ ] I can recite the Seven Sovereign Pillars in order.
- [ ] I can state the individual write SLO (90 seconds) and the batch compaction SLO (300 seconds).
- [ ] I can state the KoreChain anchor cadence (15 minutes).
- [ ] I can state the evidence retention period (7 years).

**Quorum mathematics**
- [ ] I can compute the BFT threshold formula: âŒˆ2N/3âŒ‰+1.
- [ ] I can verify single-site-loss tolerance for any given placement.
- [ ] I can compute t_agg given N and t_gossip.
- [ ] I can state the minimum N for a sovereign production corridor (N=7).

**GenesisPipeline**
- [ ] I can describe all five stages in order and state the evidence produced by each.
- [ ] I can describe the two-phase validator activation pattern.
- [ ] I can explain the feature-flag gate mechanism and its governance prerequisite.

**Slashing**
- [ ] I can identify all three tiers, their penalties, and their grace windows.
- [ ] I can distinguish Tier 2 equivocation from Tier 3 finality attack.
- [ ] I can produce a `SlashingLedger` entry with all mandatory fields.

**Key hygiene**
- [ ] I can describe the three-tier `ValidatorKeyHierarchy` and the custody model for each tier.
- [ ] I can cite the FIPS 140-2 Level 3 requirement for the root tier.
- [ ] I can describe the pre-distribution window and the epoch key rotation ceremony.

**Evidence and regulatory anchors**
- [ ] I can map each of the five regulatory anchors to the design decisions they govern.
- [ ] I can describe the LICK signing scheme (HMAC-SHA256/RSA-4096).
- [ ] I can describe the `Authorization` and `X-Kore-Corridor` header requirements.
- [ ] I can state the seven-year retention scope (all fields, all records, unconditional).

**Disaster recovery**
- [ ] I can describe the `ConsensusReplay` input requirements.
- [ ] I can state the maximum checkpoint interval (24 epochs).
- [ ] I can describe the DR test pass criteria (hash comparison + RTO).

---

## 13. Quick Reference -- Key Values

| Parameter | Value | Source |
|---|---|---|
| Individual write SLO | 90 seconds | Sovereign doctrine |
| Batch compaction SLO | 300 seconds | Sovereign doctrine |
| KoreChain anchor cadence (minimum) | 15 minutes | Sovereign doctrine |
| Evidence retention period | 7 years | Sovereign doctrine |
| Minimum N for production corridor | 7 | Sovereign production policy |
| BFT threshold formula | âŒˆ2N/3âŒ‰+1 | BFT mathematics |
| Max domain size (single-site-loss) | âŒŠN/3âŒ‹ | Sovereign topology policy |
| Max checkpoint interval | 24 epochs | Sovereign DR policy |
| FIPS 140-2 root tier | Level 3 | MAS Notice PSN02 |
| FIPS 140-2 epoch/operational tier | Level 2 minimum | MAS Notice PSN02 |
| ValidatorUptimeSLO | 99.95% | Sovereign SLO policy |
| Tier 1 slash penalty | 0.5% bonded stake | BondSlashSchedule |
| Tier 1 grace window | 2 epochs | BondSlashSchedule |
| Tier 2 slash penalty | 5% bonded stake | BondSlashSchedule |
| Tier 2 grace window | None | BondSlashSchedule |
| Tier 3 slash penalty | 100% bonded stake | BondSlashSchedule |
| Tier 3 grace window | None | BondSlashSchedule |
| Pre-distribution window open | T-54 minutes | Epoch rotation protocol |
| Pre-distribution window close | T-8 minutes | Epoch rotation protocol |
| LICK signature scheme | HMAC-SHA256 body + RSA-4096 envelope | KoreID LICK specification |
| API rejection response | HTTP 401 + Sentinel CASE_OPEN | Sovereign API policy |
| ValidatorDossier review period | Annual | MAS Notice PSN02 |
| Suspension trigger (stale dossier) | T+90 days past deadline | Sovereign validator policy |
| DR test cadence | Quarterly | Sovereign DR policy |

---

## 14. Sovereign Evidence Chain -- End-to-End Flow

The complete end-to-end flow of a sovereign evidence record from genesis to seven-year archive is
described below. Every step is mandatory and must be evidenced for the record to be considered
complete under sovereign doctrine.

### Step 1: Record creation

The sovereign client module creates the initial record with `anchor_pending=true` and
`anchor_tx_id=null`. The `recorded_at` timestamp is set to the current UTC time. The `state_code`
is set to the current validator state. The `evidence_ref` is computed as:

```
evidence_ref = "ev:lick:sha256:" + HMAC-SHA256(record_body, lick_hmac_key)
```

The LICK RSA-4096 envelope is applied and the record is submitted to the write endpoint.

### Step 2: Anchor submission

The anchor service picks up the record within the 90-second individual write SLO. It constructs
a KoreChain transaction containing: the LICK hash of the record; the `corridor_ref`; the
`recorded_at` timestamp; and the `korechain_vali_id`. The transaction is broadcast to the
KoreChain network and the `anchor_tx_id` is populated in the record.

### Step 3: Anchor confirmation

When the KoreChain transaction achieves finality (a `FinalityCertificate` is produced for the block
containing the transaction), the `anchor_pending` flag is set to `false`. The record is now
immutable and considered fully anchored.

### Step 4: Batch compaction

At the compaction interval (maximum 300 seconds for any single record), the compaction service
aggregates all records in the current window into a compaction batch. The batch hash is written
to `KoreChain` as a batch anchor transaction.

### Step 5: Evidence store archival

After compaction, all records are written to the evidence store (air-gapped, read-only,
geographically redundant). The evidence store write is itself anchored: the write confirmation
is a LICK-signed receipt containing the store path and the batch hash.

### Step 6: Seven-year retention

The evidence store enforces a minimum retention policy of seven years from `recorded_at`. Records
cannot be deleted before the retention period expires. Read access is controlled by the
sovereign evidence access policy; write access (post-initial write) is prohibited.

### Step 7: Evidence extract on demand

On regulator or sovereign-auditor request, a certified extract is produced: the record set is
exported as LICK-signed JSON, the batch hash is verified against the `KoreChain` batch anchor
transaction, and the extract is accompanied by a certificate of authenticity signed by the Lead
Faculty or Board.

---

## 15. Module Interaction Diagram (Textual)

The following describes the interaction between the three sovereign modules during normal validator
operation. This description replaces any diagrammatic representation that would require graphical
tooling.

**KoreChain.Validators** is the primary ledger module. It holds the canonical state of all validators
and all evidence records. It exposes read and write endpoints authenticated by the LICK scheme.
It writes anchor transactions to **KoreChain** at the individual and batch SLO cadences. It queries
**KoreMesh** for gossip topology metrics (fanout, connectivity score) to populate the `DriftScore`
inputs for the `QuestLedger`.

**KoreMesh** is the gossip layer module. It operates the `AttestationGossip` protocol, propagating
attestation fragments from each validator node to the aggregator nodes. It maintains the gossip
fanout configuration and monitors per-node connectivity. It exposes a metrics endpoint consumed by
`KoreChain.Validators` and a topology-control endpoint consumed by `GenesisPipeline` when activating
or suspending validators.

**KoreChain** is the settlement layer module. It is the immutable ledger that receives anchor
transactions from `KoreChain.Validators`. It produces `FinalityCertificate` records when blocks
achieve the BFT quorum threshold. It exposes a read-only public endpoint for anchor verification
by external consumers, and a write endpoint for anchor transaction submission (restricted to
`KoreChain.Validators` service accounts via LICK-signed requests).

---

## 16. Regulatory Anchor Reference

### BIS Principles for Financial Market Infrastructures

Relevant principles:
- **Principle 1 (Legal basis):** The corridor's validator identity and governance framework must be
  grounded in a clear legal basis, including defined rights and obligations for each validator entity.
- **Principle 17 (Operational risk):** Identify and manage operational risks; maintain adequate
  system capacity and resilience; single-site-loss tolerance mandatory for systemically important corridors.
- **Principle 22 (Communication procedures and standards):** Use internationally accepted communication
  procedures and standards; `KoreChain` anchoring satisfies this by providing a public, verifiable record.

### MAS Notice PSN02 (Payment Token and Digital Payment Token Operators)

Relevant sections:
- **Section 4.3 (Operational risk management):** HSM key custody at FIPS 140-2 Level 3 for root tier;
  validator entity KYC/KYB via `ValidatorDossier`; annual review cadence mandatory.

### ISO/IEC 27035 (Information security incident management)

Relevant clauses:
- **Clause 6 (Plan and prepare):** Incident response plan must be documented, tested quarterly via
  DR test, and maintained current.
- **Clause 7 (Detect and report):** All sovereign alerts (Sentinel `CASE_OPEN`, anchor SLO breach)
  are detecting events that must be reported per the incident response plan.
- **Clause 9 (Close and improve):** Every incident must produce a post-incident report anchored to
  `KoreChain` and retained for seven years.

### SOC 2 Type II

Relevant trust services criteria:
- **CC7.2 (System incident response):** Documented incident response; regular testing; evidence retention.
- **A1.2 (Availability monitoring):** `ValidatorUptimeSLO` monitoring satisfies this criterion.

### IOSCO Principles for the Oversight of ETN/ETP Markets

Relevant principles:
- **Principle 7 (Settlement finality):** The `FinalityCertificate` design, including external
  consumer verification without access to internal state, is designed to satisfy this principle.

---

## 17. Examination Readiness Summary

The Architect credential (`KN-X-DLT-VO`, Reference `KN-CM-DLT-VO-X-001`) is awarded to candidates
who demonstrate sovereign-level mastery of validator operations architecture. The examination tests
this mastery across four sections: knowledge recall (Section A), applied architectural judgement
(Section B), evidence inspection (Section C), and integrated doctrine (Section D).

The mark scheme rewards precision. A candidate who correctly names a regulatory anchor but
attributes the wrong principle fails that criterion. A candidate who correctly computes the BFT
threshold but states the wrong minimum N for a production corridor fails that criterion. Sovereign
infrastructure does not tolerate approximation; neither does the examination.

Candidates are advised that the Bond of Honour applies in the examination room. Every regulatory
citation is an attestation. Every evidence record specification is a commitment. The Bond is not
a formality; it is the sovereign doctrine in miniature, applied to the candidate themselves.

A candidate who achieves 140/200 with no section below 50% and no outstanding MAJOR Bond
infraction is awarded the credential. The credential is held for life subject to annual renewal.

The credential renewal review requires the credential holder to demonstrate ongoing familiarity
with: any changes to the regulatory anchors since the previous review; any updates to the sovereign
production policy or sovereign doctrine; and any changes to the KoreChain.Validators, KoreMesh, or
KoreChain modules that affect the design obligations in Â§11 of this handbook. Renewal is unconditional
upon completion of this review; there is no examination at renewal.
