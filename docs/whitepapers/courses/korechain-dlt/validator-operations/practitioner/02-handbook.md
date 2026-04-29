# KoreChain-DLT — Validator Operations — Practitioner (KN-P-DLT-VO) — Student Handbook

## 1. Abstract

This student handbook is the sovereign institutional textbook for the KoreChain-DLT Validator Operations Practitioner credential (`KN-P-DLT-VO`). It is authored from the production codebase and sovereign operating doctrine of the Kore Nation. The handbook carries candidates from prerequisite literacy to doctrinal and practical competence at the Practitioner tier.

The handbook covers the anchor modules — KoreChain.Validators, KoreChain, KoreMesh (validator transport) — and the sovereign doctrine that binds them. Every concept is anchored to a named subsystem; every claim is referenced to production code or a sovereign standard. The handbook is the examiner's marking reference and the candidate's study text throughout the programme.

The handbook is part of the six-artefact credential pack: `01-syllabus.md`, `02-handbook.md` (this document), `03-lab-runbook.md`, `04-mock-exam.md`, `05-case-scenarios.md`, and `06-instructor-guide.md`. All six artefacts together form the credential pack.

The handbook adopts sovereign institutional prose: third-person, formal present tense, British English. Commands appear in fenced code blocks; state machines and role matrices appear as tables; doctrinal statements appear as numbered lists.

## 2. Sovereign Pillars

1. Genesis pipeline — stage-gated validator activation.
2. BFT quorum maths and threshold-signature operation.
3. Epoch rotation and key hygiene.
4. Slashing conditions and forfeiture ledger.
5. Validator observability — DriftScore, QuestLedger.
6. Disaster recovery with deterministic replay.
7. Evidence must survive Board, regulator, and sovereign-auditor scrutiny.

## 3. Doctrinal Context

### 3.1 Why the handbook is authored

The Kore Nation operates the Validator Operations corridor as a sovereign instrument — not a commercial offering, not an experiment, but a fiduciary instrument of sovereign settlement. The sovereign posture requires that operators understand, doctrinally, what they do when they act on this corridor: not merely which commands they execute, but what sovereign obligations those commands discharge.

The handbook exists to inculcate that doctrinal understanding. The Board of Examiners marks candidates against it; faculty calibrate rubric against it; regulators observe its fidelity to the production codebase. No deviation from the handbook's doctrine is acceptable in examination or in production.

### 3.2 The Validator Operations track

The Validator Operations track: *Operate a production KoreChain validator under sovereign discipline.*

Its anchor modules are KoreChain.Validators, KoreChain, KoreMesh (validator transport). Its governing concepts include `GenesisPipeline`, `ValidatorKeyHierarchy`, `BFTQuorum`, `EpochRotation`, `SlashingLedger`, `DoubleSignGuard` and related production surfaces. Its regulatory anchors are: BIS Principles for Financial Market Infrastructures; MAS Notice PSN02 (PT & DPT operators); ISO/IEC 27035 (Incident management); SOC 2 Type II; IOSCO Principles for the oversight of ETN/ETP markets.

The track is one of the five KoreChain-DLT tracks in the KoreChain-DLT programme. Each track has its own credential ladder (`associate`, `practitioner`, `engineer`, `architect`, `sovereign-auditor`); the Practitioner tier is one step in that ladder.

### 3.3 Failure modes guarded against

The handbook is structured in part defensively — organised around the failure modes the Kore Nation guards against in this track:

- **GenesisPipeline mishandling.** Validator activation pipeline with cryptographic stage gates. Incorrect handling produces evidence gaps that survive as Board findings.
- **ValidatorKeyHierarchy mishandling.** Root/Epoch/Operational key tree with HSM custody. Incorrect handling produces evidence gaps that survive as Board findings.
- **BFTQuorum mishandling.** ⌈2N/3⌉+1 threshold signature rule enforced per epoch. Incorrect handling produces evidence gaps that survive as Board findings.
- **EpochRotation mishandling.** Periodic epoch boundary with validator set commitment. Incorrect handling produces evidence gaps that survive as Board findings.
- **SlashingLedger mishandling.** Forfeiture record for validator misbehaviour. Incorrect handling produces evidence gaps that survive as Board findings.
- **DoubleSignGuard mishandling.** Detector preventing double-signing across forks. Incorrect handling produces evidence gaps that survive as Board findings.

Each failure mode has a defending discipline; each discipline has a named subsystem; each subsystem is covered in the module deep-dives below.

### 3.4 Regulatory posture

The track is anchored to the following sovereign standards:

1. BIS Principles for Financial Market Infrastructures
2. MAS Notice PSN02 (PT & DPT operators)
3. ISO/IEC 27035 (Incident management)
4. SOC 2 Type II
5. IOSCO Principles for the oversight of ETN/ETP markets

The Practitioner tier requires familiarity with all anchors; higher tiers require the ability to defend compliance posture in writing or viva. No operation on this corridor is exempt from the regulatory framework.

## 4. Module Deep-Dives

### 4.1 KoreChain.Validators

#### 4.1.1 Purpose and charter

`KoreChain.Validators` is the sovereign control surface within the Validator Operations track responsible for validator activation pipeline with cryptographic stage gates.  Its charter is to make `GenesisPipeline` and related corridor evidence attributable, reviewable, and governable within the posture:

> "Genesis pipeline — stage-gated validator activation."

Every production action on `KoreChain.Validators` is LICK-signed, timestamped, and anchored on KoreChain within the sovereign evidence SLO (90 seconds for write operations; 300 seconds for batch compactions). No operation completes without an anchor reference except under a documented sovereign compaction-lag waiver.

#### 4.1.2 Subsystems and named components

| Component | Description | Practitioner responsibility |
|---|---|---|
| `GenesisPipeline` | Validator activation pipeline with cryptographic stage gates | Execute stage-gate checks; confirm activation anchor within SLO |
| `EpochRotation` | Periodic epoch boundary with validator set commitment | Execute pre-rotation checklist; commit epoch key; verify post-rotation state |
| `SafetyLivenessPair` | Invariant pair observed on every block proposal | Monitor block-proposal logs; escalate when pair invariant fails |
| `ConsensusReplay` | Deterministic replay tool for post-incident forensics | Initiate replay only after Sovereign Auditor clearance; archive replay log |
| `FinalityCertificate` | Quorum-signed finality artefact for external consumers | Confirm certificate issuance for every settled block; escalate missing certificates |
| `ValidatorUptimeSLO` | 99.95% block-signing availability SLO per epoch | Report daily uptime against SLO; initiate SLO-breach response ladder when threshold breached |

#### 4.1.3 Canonical data model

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

State ordinals: REJECTED=0, ACCEPTED=1, CANCELLED=3, STUCK=5. No other state codes are valid for KoreChain.Validators records.

#### 4.1.4 Sovereign API surfaces

- `GET /v1/validator-operations/korechain_validators/status` — Returns current validator set state including epoch, SLO metrics, and any `anchor_pending` flags.
- `GET /v1/validator-operations/korechain_validators/evidence/{id}` — Returns a signed evidence record by primary key.
- `POST /v1/validator-operations/korechain_validators/review` — Submits a review assertion; requires LICK-signed body at HMAC-SHA256 floor minimum.
- `POST /v1/validator-operations/korechain_validators/attest` — Submits an attestation; produces an `anchor_tx_id` within 90 seconds under normal KoreChain cadence.
- `POST /v1/validator-operations/korechain_validators/anchor` — Forces an anchor submission for a record with `anchor_pending=true`; requires escalation-level entitlement.
- `POST /v1/validator-operations/korechain_validators/epoch-rotate` — Initiates an epoch rotation event; stage-gated; requires epoch key commitment on HSM before acceptance.
- `POST /v1/validator-operations/korechain_validators/genesis-activate` — Advances a validator through the GenesisPipeline stage sequence; each stage gate must pass independently.

All endpoints require a valid LICK-signed `Authorization` header and an `X-Kore-Corridor` header matching the caller's entitlement scope. Requests lacking either header are refused with HTTP 401 and a Sentinel `CASE_OPEN`.

#### 4.1.5 Practitioner operational procedures for KoreChain.Validators

The practitioner executes the following routine procedures against `KoreChain.Validators`:

**Daily health check.**

1. Query `GET /v1/validator-operations/korechain_validators/status` and confirm: (a) `epoch_state = ACTIVE`, (b) `anchor_pending_count = 0`, (c) `slo_pct` for each validator is at or above 99.5%.
2. Review the last 15-minute KoreChain anchor window — confirm no blocks were processed outside the 15-minute cadence.
3. Review `SafetyLivenessPair` invariant logs — confirm no failures in the last 24 hours.
4. Write a daily health note to the `ValidatorDossier` for each managed validator.

**SLO breach response ladder.**

| SLO reading | Response | Escalation trigger |
|---|---|---|
| 99.5–99.95% | Log and monitor; no immediate action | None |
| 99.0–99.5% | Open `CASE_OPEN` in Sentinel; notify shift supervisor | 30-minute SLO review |
| 98.0–99.0% | Initiate SLO-breach runbook; preserve all validator logs | Immediate Sovereign Auditor notification |
| Below 98.0% | Suspend affected validator; open `CASE_ELEVATED`; initiate emergency recovery | Board notification within 1 hour |

**Validator health indicators.**

| Indicator | Nominal range | Escalation threshold |
|---|---|---|
| Block-signing uptime | ≥ 99.95% per epoch | < 99.5% triggers `CASE_OPEN` |
| Anchor SLO | anchor_tx_id within 90 seconds | > 300 seconds triggers `CASE_ELEVATED` |
| SafetyLivenessPair invariant | Zero failures per block | Any failure triggers immediate escalation |
| DoubleSignGuard clean run | Zero detections per 1000 blocks | Any detection triggers suspension and Board notification |
| EpochRotation latency | Key committed ≥ 48 hours before boundary | < 12 hours remaining triggers emergency HSM ceremony |

#### 4.1.6 `EpochRotation` in context

`EpochRotation` represents: *Periodic epoch boundary with validator set commitment.*

Within `KoreChain.Validators`, `EpochRotation` makes the track's evidence and control surfaces reviewable during a Board or regulator inspection. At the Practitioner tier, candidates must be able to:

1. Locate a `EpochRotation` record in the sovereign audit trail within three minutes of a panel request.
2. Explain which doctrinal pillar the record satisfies.
3. Defend the evidence provenance without reference to a colleague or external notes.
4. Execute the epoch rotation sequence from the pre-rotation checklist through to post-rotation verification.
5. Escalate any rotation failure to the Sovereign Auditor immediately and without independent remediation.

#### 4.1.7 `SafetyLivenessPair` as governance surface

`SafetyLivenessPair` represents: *Invariant pair observed on every block proposal.*

At the Practitioner tier the candidate recognises `SafetyLivenessPair` when it appears in a viva scenario and can describe its relationship to the broader Validator Operations governance surface, including the naming of the relevant module, the state code, and the doctrinal pillar. The candidate also explains what happens operationally when the pair invariant fails on a live block: the block is not finalised; the validator's `FinalityCertificate` for that block is withheld; and the incident is escalated to `CASE_ELEVATED`.

### 4.2 KoreChain

#### 4.2.1 Purpose and charter

`KoreChain` is the sovereign control surface within the Validator Operations track responsible for root/Epoch/Operational key tree with HSM custody.  Its charter is to make `ValidatorKeyHierarchy` and related corridor evidence attributable, reviewable, and governable within the posture:

> "BFT quorum maths and threshold-signature operation."

Every production action on `KoreChain` is LICK-signed, timestamped, and anchored on KoreChain within the sovereign evidence SLO (90 seconds for write operations; 300 seconds for batch compactions). No operation completes without an anchor reference except under a documented sovereign compaction-lag waiver.

#### 4.2.2 Subsystems and named components

| Component | Description | Practitioner responsibility |
|---|---|---|
| `ValidatorKeyHierarchy` | Root/Epoch/Operational key tree with HSM custody | Monitor HSM slot availability; initiate key ceremonies; archive key-rotation events |
| `SlashingLedger` | Forfeiture record for validator misbehaviour | Review open forfeiture records daily; ensure each is anchored and escalated within SLO |
| `ValidatorDossier` | Canonical dossier covering legal entity, custody, insurance | Write weekly operational notes; confirm MAS Notice PSN02 fields are current |
| `CheckpointManifest` | Committed checkpoint block enforced every N epochs | Verify checkpoint commitment after each epoch; escalate missing checkpoints |
| `ValidatorUptimeSLO` | 99.95% block-signing availability SLO per epoch | Track per-epoch uptime; produce SLO report at epoch boundary |

#### 4.2.3 Canonical data model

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

#### 4.2.4 Sovereign API surfaces

- `GET /v1/validator-operations/korechain/status` — Returns KoreChain chain-head state, last anchor block, and pending anchor queue depth.
- `GET /v1/validator-operations/korechain/evidence/{id}` — Returns a signed evidence record by primary key.
- `POST /v1/validator-operations/korechain/review` — Submits a review assertion; LICK-signed envelope required.
- `POST /v1/validator-operations/korechain/attest` — Submits an attestation targeting the `ValidatorKeyHierarchy` surface.
- `POST /v1/validator-operations/korechain/anchor` — Forces a re-anchor submission for a record with `anchor_pending=true`.
- `GET /v1/validator-operations/korechain/slash-ledger` — Returns open forfeiture records filtered by corridor and epoch.
- `GET /v1/validator-operations/korechain/checkpoint/{epoch}` — Returns the `CheckpointManifest` for the specified epoch.

All endpoints require a valid LICK-signed `Authorization` header and an `X-Kore-Corridor` header matching the caller's entitlement scope. Requests lacking either header are refused with HTTP 401 and a Sentinel `CASE_OPEN`.

#### 4.2.5 Practitioner operational procedures for KoreChain

**Weekly SlashingLedger review.**

1. Query `GET /v1/validator-operations/korechain/slash-ledger` and retrieve all records with `state_code=1` (ACCEPTED) and `resolved_at=null`.
2. For each open record: confirm `anchor_tx_id` is populated; confirm `BondSlashSchedule` penalty has been applied; notify the affected validator's dossier contact.
3. Records older than 48 hours with `anchor_tx_id=null` are escalated to `CASE_ELEVATED` without delay.
4. Write the review outcome to the weekly `ValidatorDossier` operational note.

**ValidatorKeyHierarchy key ceremony checklist.**

1. Confirm the epoch boundary is at least 48 hours away.
2. Obtain HSM slot allocation from the infrastructure team.
3. Generate the Epoch key within the HSM boundary; produce the key attestation report.
4. Submit the key commitment record via `POST /v1/validator-operations/korechain_validators/epoch-rotate`.
5. Confirm `anchor_tx_id` is populated within 90 seconds.
6. Archive the HSM attestation report and the commitment record to the `ValidatorDossier`.

#### 4.2.6 `SlashingLedger` in context

`SlashingLedger` represents: *Forfeiture record for validator misbehaviour.*

Within `KoreChain`, `SlashingLedger` makes the track's evidence and control surfaces reviewable during a Board or regulator inspection. At the Practitioner tier, candidates must be able to:

1. Locate a `SlashingLedger` record in the sovereign audit trail within three minutes of a panel request.
2. Explain which doctrinal pillar the record satisfies.
3. Defend the evidence provenance without reference to a colleague or external notes.
4. Describe the `BondSlashSchedule` penalty tier associated with the offence category.

#### 4.2.7 `ValidatorDossier` as governance surface

`ValidatorDossier` represents: *Canonical dossier covering legal entity, custody, insurance.*

At the Practitioner tier the candidate recognises `ValidatorDossier` when it appears in a viva scenario and can describe its relationship to the broader Validator Operations governance surface, including the naming of the relevant module, the state code, and the doctrinal pillar. The candidate also explains what a practitioner writes into the dossier each week, what triggers an unscheduled dossier update, and which MAS Notice PSN02 fields the dossier must contain.

### 4.3 KoreMesh (validator transport)

#### 4.3.1 Purpose and charter

`KoreMesh (validator transport)` is the sovereign control surface within the Validator Operations track responsible for ⌈2N/3⌉+1 threshold signature rule enforced per epoch.  Its charter is to make `BFTQuorum` and related corridor evidence attributable, reviewable, and governable within the posture:

> "Epoch rotation and key hygiene."

Every production action on `KoreMesh (validator transport)` is LICK-signed, timestamped, and anchored on KoreChain within the sovereign evidence SLO (90 seconds for write operations; 300 seconds for batch compactions). No operation completes without an anchor reference except under a documented sovereign compaction-lag waiver.

#### 4.3.2 Subsystems and named components

| Component | Description | Practitioner responsibility |
|---|---|---|
| `BFTQuorum` | ⌈2N/3⌉+1 threshold signature rule enforced per epoch | Monitor quorum threshold per block; escalate any below-threshold block |
| `DoubleSignGuard` | Detector preventing double-signing across forks | Review detection logs daily; initiate suspension immediately on detection |
| `AttestationGossip` | Peer gossip channel carrying attestations across mesh | Confirm gossip propagation within 2 blocks; escalate latency anomalies |
| `BondSlashSchedule` | Economic penalty schedule tied to offence severity | Apply correct penalty tier on each `SlashingLedger` entry; confirm `anchor_tx_id` |
| `EpochRetroAttestation` | End-of-epoch retrospective attestation of duties performed | Identify missed blocks before epoch close; submit retro-attestation before boundary |

#### 4.3.3 Canonical data model

| Field | Type | Meaning | Retention |
|---|---|---|---|
| `koremesh_valid_id` | UUIDv4 PK | Primary identifier | 7 years |
| `corridor_ref` | varchar(64) | Corridor or routing reference | 7 years |
| `persona_ref` | varchar(128) | Responsible persona handle | 7 years |
| `state_code` | smallint | Canonical state ordinal | 7 years |
| `evidence_ref` | varchar(256) | Signed artefact or witness record pointer | 7 years |
| `anchor_tx_id` | varchar(128) | KoreChain anchor transaction reference | 7 years |
| `anchor_pending` | boolean | True if anchor SLO not yet met | 7 years |
| `recorded_at` | timestamptz | Timestamp of capture or state change | 7 years |

#### 4.3.4 Sovereign API surfaces

- `GET /v1/validator-operations/koremesh_validator_transport/status` — Returns mesh health including quorum threshold, gossip latency, and last DoubleSignGuard scan.
- `GET /v1/validator-operations/koremesh_validator_transport/evidence/{id}` — Returns a signed evidence record by primary key.
- `POST /v1/validator-operations/koremesh_validator_transport/review` — Submits a review assertion; LICK-signed body required.
- `POST /v1/validator-operations/koremesh_validator_transport/attest` — Submits an attestation targeting the `BFTQuorum` or `AttestationGossip` surface.
- `POST /v1/validator-operations/koremesh_validator_transport/anchor` — Forces a re-anchor submission for a record with `anchor_pending=true`.
- `GET /v1/validator-operations/koremesh_validator_transport/quorum/{epoch}` — Returns the `BFTQuorum` threshold-signature record for the specified epoch.
- `POST /v1/validator-operations/koremesh_validator_transport/retro-attest` — Submits an `EpochRetroAttestation` for specified missed blocks.

All endpoints require a valid LICK-signed `Authorization` header and an `X-Kore-Corridor` header matching the caller's entitlement scope. Requests lacking either header are refused with HTTP 401 and a Sentinel `CASE_OPEN`.

#### 4.3.5 Practitioner operational procedures for KoreMesh

**Daily DoubleSignGuard and BFTQuorum review.**

1. Query `GET /v1/validator-operations/koremesh_validator_transport/status` and confirm: (a) `doublesignguard_state = CLEAN`, (b) `quorum_threshold_breaches_24h = 0`, (c) `gossip_latency_p99 < 2 blocks`.
2. Review the last 1000 blocks for any `DoubleSignGuard` detection events.
3. For each below-threshold block, confirm a `CASE_OPEN` was raised and the relevant validator's operator was notified.
4. Review `EpochRetroAttestation` status — confirm no outstanding missed-block retro-attestations are awaiting submission.

**EpochRetroAttestation pre-boundary check.**

1. In the 24 hours before the epoch boundary, run:
```
korenet-cli validator retro-attest check --epoch <N> --persona $OPERATOR_PERSONA
```
2. Any missed blocks identified must have a retro-attestation submitted before the boundary block is finalised.
3. Retro-attestations submitted after the boundary are invalid; the validator incurs a `SlashingLedger` entry.
4. Archive the retro-attestation command output and the resulting `anchor_tx_id` to the evidence folder.

#### 4.3.6 `DoubleSignGuard` in context

`DoubleSignGuard` represents: *Detector preventing double-signing across forks.*

Within `KoreMesh (validator transport)`, `DoubleSignGuard` makes the track's evidence and control surfaces reviewable during a Board or regulator inspection. At the Practitioner tier, candidates must be able to:

1. Locate a `DoubleSignGuard` record in the sovereign audit trail within three minutes of a panel request.
2. Explain which doctrinal pillar the record satisfies.
3. Defend the evidence provenance without reference to a colleague or external notes.
4. Execute the immediate suspension sequence for an offending validator without waiting for Sovereign Auditor guidance on the suspension action itself (suspension is mandatory on detection; clearance is required for restoration).

#### 4.3.7 `AttestationGossip` as governance surface

`AttestationGossip` represents: *Peer gossip channel carrying attestations across mesh.*

At the Practitioner tier the candidate recognises `AttestationGossip` when it appears in a viva scenario and can describe its relationship to the broader Validator Operations governance surface, including the naming of the relevant module, the state code, and the doctrinal pillar. The candidate also explains what gossip latency anomaly looks like in the KoreMesh observability dashboard, what the escalation threshold is (> 2 blocks propagation delay triggers `CASE_OPEN`), and how the practitioner determines whether the anomaly is a network partition or a validator-side failure.

## 5. Concept Dictionary

### 5.1 `GenesisPipeline`

**Definition.** Validator activation pipeline with cryptographic stage gates.

**Doctrinal anchor.** `GenesisPipeline` satisfies the pillar *'Genesis pipeline — stage-gated validator activation.'*.  At the Practitioner tier the candidate applies the sovereign meaning of this concept, locates it in `KoreChain.Validators`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `GenesisPipeline` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Practitioner operational signal.** The practitioner monitors the `GenesisPipeline` stage sequence during every new validator activation. Stages 0 through 5 must each pass before the next begins; a stall at any stage requires a `CASE_OPEN` in Sentinel and notification of the Sovereign Auditor before any manual advance of the stage gate.

**Common misreading.** Candidates sometimes equate `GenesisPipeline` with `EpochRotation` because both appear in `KoreChain.Validators`. They are distinct: `GenesisPipeline` is validator activation pipeline with cryptographic stage gates while `EpochRotation` is periodic epoch boundary with validator set commitment.

### 5.2 `ValidatorKeyHierarchy`

**Definition.** Root/Epoch/Operational key tree with HSM custody.

**Doctrinal anchor.** `ValidatorKeyHierarchy` satisfies the pillar *'BFT quorum maths and threshold-signature operation.'*.  At the Practitioner tier the candidate applies the sovereign meaning of this concept, locates it in `KoreChain`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `ValidatorKeyHierarchy` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Practitioner operational signal.** The practitioner verifies HSM slot allocation before each epoch key ceremony. A missing Epoch key as the boundary approaches within 12 hours triggers an emergency key ceremony; a missing Root key triggers immediate suspension and Board notification. The key hierarchy is documented in the `ValidatorDossier` for each managed validator.

**Common misreading.** Candidates sometimes equate `ValidatorKeyHierarchy` with `SlashingLedger` because both appear in `KoreChain`. They are distinct: `ValidatorKeyHierarchy` is root/Epoch/Operational key tree with HSM custody while `SlashingLedger` is forfeiture record for validator misbehaviour.

### 5.3 `BFTQuorum`

**Definition.** ⌈2N/3⌉+1 threshold signature rule enforced per epoch.

**Doctrinal anchor.** `BFTQuorum` satisfies the pillar *'Epoch rotation and key hygiene.'*.  At the Practitioner tier the candidate applies the sovereign meaning of this concept, locates it in `KoreMesh (validator transport)`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `BFTQuorum` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Practitioner operational signal.** The practitioner reviews `BFTQuorum` threshold-signature records for every epoch. A block in which the threshold was not met is a finality anomaly; the practitioner escalates to `CASE_ELEVATED` immediately and preserves all gossip and attestation logs from the relevant block window. No below-threshold block may be accepted as settled without a Sovereign Auditor clearance.

**Common misreading.** Candidates sometimes equate `BFTQuorum` with `DoubleSignGuard` because both appear in `KoreMesh (validator transport)`. They are distinct: `BFTQuorum` is ⌈2N/3⌉+1 threshold signature rule enforced per epoch while `DoubleSignGuard` is detector preventing double-signing across forks.

### 5.4 `EpochRotation`

**Definition.** Periodic epoch boundary with validator set commitment.

**Doctrinal anchor.** `EpochRotation` satisfies the pillar *'Slashing conditions and forfeiture ledger.'*.  At the Practitioner tier the candidate applies the sovereign meaning of this concept, locates it in `KoreChain.Validators`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `EpochRotation` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Practitioner operational signal.** The practitioner owns the epoch rotation calendar. In the 48 hours before each boundary, the practitioner executes the pre-rotation checklist (§12.1) and confirms HSM readiness, BFTQuorum validator set, and ValidatorUptimeSLO status. A missed rotation is a sovereign incident; the practitioner does not attempt manual recovery without `SovereignIntervention` clearance.

**Common misreading.** Candidates sometimes equate `EpochRotation` with `SafetyLivenessPair` because both appear in `KoreChain.Validators`. They are distinct: `EpochRotation` is periodic epoch boundary with validator set commitment while `SafetyLivenessPair` is invariant pair observed on every block proposal.

### 5.5 `SlashingLedger`

**Definition.** Forfeiture record for validator misbehaviour.

**Doctrinal anchor.** `SlashingLedger` satisfies the pillar *'Validator observability — DriftScore, QuestLedger.'*.  At the Practitioner tier the candidate applies the sovereign meaning of this concept, locates it in `KoreChain`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `SlashingLedger` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Practitioner operational signal.** The practitioner reviews open `SlashingLedger` records at the start of each working day. An open record with `anchor_tx_id=null` beyond 48 hours is escalated to `CASE_ELEVATED` without waiting for further instruction. The practitioner notifies the affected validator's dossier contact of every new forfeiture entry within 2 hours of the `SlashingLedger` record reaching `state_code=1`.

**Common misreading.** Candidates sometimes equate `SlashingLedger` with `ValidatorDossier` because both appear in `KoreChain`. They are distinct: `SlashingLedger` is forfeiture record for validator misbehaviour while `ValidatorDossier` is canonical dossier covering legal entity, custody, insurance.

### 5.6 `DoubleSignGuard`

**Definition.** Detector preventing double-signing across forks.

**Doctrinal anchor.** `DoubleSignGuard` satisfies the pillar *'Disaster recovery with deterministic replay.'*.  At the Practitioner tier the candidate applies the sovereign meaning of this concept, locates it in `KoreMesh (validator transport)`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `DoubleSignGuard` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Practitioner operational signal.** The practitioner confirms `DoubleSignGuard` is active and returning `state=CLEAN` before every epoch rotation. A detection event requires: immediate suspension of the offending validator's attestation key via the HSM emergency revocation command; opening a `CASE_ELEVATED` in Sentinel; and notification of the on-call Sovereign Auditor within 30 minutes. No restoration is attempted without `SovereignIntervention` clearance.

**Common misreading.** Candidates sometimes equate `DoubleSignGuard` with `AttestationGossip` because both appear in `KoreMesh (validator transport)`. They are distinct: `DoubleSignGuard` is detector preventing double-signing across forks while `AttestationGossip` is peer gossip channel carrying attestations across mesh.

### 5.7 `SafetyLivenessPair`

**Definition.** Invariant pair observed on every block proposal.

**Doctrinal anchor.** `SafetyLivenessPair` satisfies the pillar *'Genesis pipeline — stage-gated validator activation.'*.  At the Practitioner tier the candidate applies the sovereign meaning of this concept, locates it in `KoreChain.Validators`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `SafetyLivenessPair` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `SafetyLivenessPair` with `ConsensusReplay` because both appear in `KoreChain.Validators`. They are distinct: `SafetyLivenessPair` is invariant pair observed on every block proposal while `ConsensusReplay` is deterministic replay tool for post-incident forensics.

### 5.8 `ValidatorDossier`

**Definition.** Canonical dossier covering legal entity, custody, insurance.

**Doctrinal anchor.** `ValidatorDossier` satisfies the pillar *'BFT quorum maths and threshold-signature operation.'*.  At the Practitioner tier the candidate applies the sovereign meaning of this concept, locates it in `KoreChain`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `ValidatorDossier` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Practitioner operational signal.** The practitioner writes a weekly operational note to the `ValidatorDossier` for each managed validator covering: epoch number, DriftScore, any `SlashingLedger` entries, incident summary, and Bond of Honour compliance confirmation. An unscheduled update is written whenever a `SlashingLedger` entry, `DoubleSignGuard` detection, or `CASE_ELEVATED` occurs. The dossier must satisfy all MAS Notice PSN02 fields at all times.

**Common misreading.** Candidates sometimes equate `ValidatorDossier` with `CheckpointManifest` because both appear in `KoreChain`. They are distinct: `ValidatorDossier` is canonical dossier covering legal entity, custody, insurance while `CheckpointManifest` is committed checkpoint block enforced every N epochs.

### 5.9 `AttestationGossip`

**Definition.** Peer gossip channel carrying attestations across mesh.

**Doctrinal anchor.** `AttestationGossip` satisfies the pillar *'Epoch rotation and key hygiene.'*.  At the Practitioner tier the candidate applies the sovereign meaning of this concept, locates it in `KoreMesh (validator transport)`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `AttestationGossip` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `AttestationGossip` with `BondSlashSchedule` because both appear in `KoreMesh (validator transport)`. They are distinct: `AttestationGossip` is peer gossip channel carrying attestations across mesh while `BondSlashSchedule` is economic penalty schedule tied to offence severity.

### 5.10 `ConsensusReplay`

**Definition.** Deterministic replay tool for post-incident forensics.

**Doctrinal anchor.** `ConsensusReplay` satisfies the pillar *'Slashing conditions and forfeiture ledger.'*.  At the Practitioner tier the candidate applies the sovereign meaning of this concept, locates it in `KoreChain.Validators`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `ConsensusReplay` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `ConsensusReplay` with `FinalityCertificate` because both appear in `KoreChain.Validators`. They are distinct: `ConsensusReplay` is deterministic replay tool for post-incident forensics while `FinalityCertificate` is quorum-signed finality artefact for external consumers.

### 5.11 `CheckpointManifest`

**Definition.** Committed checkpoint block enforced every N epochs.

**Doctrinal anchor.** `CheckpointManifest` satisfies the pillar *'Validator observability — DriftScore, QuestLedger.'*.  At the Practitioner tier the candidate applies the sovereign meaning of this concept, locates it in `KoreChain`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `CheckpointManifest` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `CheckpointManifest` with `ValidatorUptimeSLO` because both appear in `KoreChain`. They are distinct: `CheckpointManifest` is committed checkpoint block enforced every N epochs while `ValidatorUptimeSLO` is 99.95% block-signing availability SLO per epoch.

### 5.12 `BondSlashSchedule`

**Definition.** Economic penalty schedule tied to offence severity.

**Doctrinal anchor.** `BondSlashSchedule` satisfies the pillar *'Disaster recovery with deterministic replay.'*.  At the Practitioner tier the candidate applies the sovereign meaning of this concept, locates it in `KoreMesh (validator transport)`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `BondSlashSchedule` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Penalty tier table.**

| Offence | Penalty tier | Bond deduction | `SlashingLedger` state |
|---|---|---|---|
| Missed block attestation (isolated) | Tier 1 — Minor | 0.01% of bonded stake | `state_code=1`, auto-resolved |
| Attestation gossip timeout (> 2 blocks) | Tier 2 — Standard | 0.1% of bonded stake | `state_code=1`, requires dossier note |
| BFTQuorum below-threshold contribution | Tier 3 — Significant | 1.0% of bonded stake | `state_code=1`, Sovereign Auditor review |
| Double-sign detection | Tier 4 — Severe | 5.0% of bonded stake + suspension | `state_code=1`, Board notification |
| Consecutive double-sign or HSM key leak | Tier 5 — Disqualifying | 100% of bonded stake + deregistration | `state_code=1`, criminal referral |

The practitioner applies the correct tier at the point of `SlashingLedger` entry creation; no independent negotiation of the tier is permitted.

**Common misreading.** Candidates sometimes equate `BondSlashSchedule` with `EpochRetroAttestation` because both appear in `KoreMesh (validator transport)`. They are distinct: `BondSlashSchedule` is economic penalty schedule tied to offence severity while `EpochRetroAttestation` is end-of-epoch retrospective attestation of duties performed.

### 5.13 `FinalityCertificate`

**Definition.** Quorum-signed finality artefact for external consumers.

**Doctrinal anchor.** `FinalityCertificate` satisfies the pillar *'Genesis pipeline — stage-gated validator activation.'*.  At the Practitioner tier the candidate applies the sovereign meaning of this concept, locates it in `KoreChain.Validators`, and can describe what goes wrong when it is absent or mis-applied.

**Practitioner operational signal.** The practitioner confirms that a `FinalityCertificate` is issued for every block in which the BFTQuorum threshold was met. A missing certificate for a settled block is a sovereign evidence gap; the practitioner escalates to `CASE_ELEVATED` and does not release downstream evidence until the gap is resolved by the Sovereign Auditor.

### 5.14 `ValidatorUptimeSLO`

**Definition.** 99.95% block-signing availability SLO per epoch.

**Doctrinal anchor.** `ValidatorUptimeSLO` satisfies the pillar *'Validator observability — DriftScore, QuestLedger.'*.  At the Practitioner tier the candidate applies the sovereign meaning of this concept, locates it in `KoreChain`, and can describe what goes wrong when it is absent or mis-applied.

**Practitioner operational signal.** The practitioner produces a per-epoch SLO report for each managed validator. A reading below 99.5% triggers the SLO breach response ladder defined in §4.1.5. The SLO report is written to the `ValidatorDossier` at each epoch boundary and retained for seven years under sovereign doctrine.

### 5.15 `EpochRetroAttestation`

**Definition.** End-of-epoch retrospective attestation of duties performed.

**Doctrinal anchor.** `EpochRetroAttestation` satisfies the pillar *'Epoch rotation and key hygiene.'*.  At the Practitioner tier the candidate applies the sovereign meaning of this concept, locates it in `KoreMesh (validator transport)`, and can describe what goes wrong when it is absent or mis-applied.

**Practitioner operational signal.** The practitioner identifies all missed-block attestations in the 24 hours before the epoch boundary and submits `EpochRetroAttestation` records before the boundary block is finalised. A retro-attestation submitted after the boundary is invalid and triggers a `BondSlashSchedule` Tier 1 or Tier 2 penalty depending on the missed-block count.

## 6. Operational Procedures

### 6.1 Validator health-check procedure (daily)

The practitioner executes this procedure at the start of each working day for every validator under management.

**Step 1 — Status query.**

```
korenet-cli validator status \
  --corridor corridor:production:validator-operations \
  --persona $OPERATOR_PERSONA \
  --output json > ./daily-health/$(date +%Y%m%d)-status.json
```

**Step 2 — SLO review.**

- Confirm `slo_pct ≥ 99.5%` for each validator.
- Confirm `anchor_pending_count = 0`.
- Confirm `doublesignguard_state = CLEAN`.

**Step 3 — Anchor queue review.**

```
korenet-cli validator anchor-queue status \
  --corridor corridor:production:validator-operations \
  --persona $OPERATOR_PERSONA
```

Any record with `anchor_pending=true` and `recorded_at` older than 90 seconds requires immediate escalation.

**Step 4 — SlashingLedger review.**

```
korenet-cli validator slash-ledger list \
  --corridor corridor:production:validator-operations \
  --open-only --persona $OPERATOR_PERSONA
```

Each open record is reviewed; records older than 48 hours with `anchor_tx_id=null` are escalated to `CASE_ELEVATED`.

**Step 5 — Health note.**

Write a signed health note to each `ValidatorDossier` citing: date, epoch number, SLO reading, open cases, and Bond of Honour confirmation.

**Completion standard.** Health check is complete when: (a) no `anchor_pending=true` records exist; (b) all `SlashingLedger` open records have been reviewed; (c) health note is anchored on KoreChain within 90 seconds.

### 6.2 Validator registration workflow

The practitioner manages the full lifecycle from `GenesisPipeline` application to ACTIVE state.

| Step | Action | Command | Expected state |
|---|---|---|---|
| 1 | Submit `ValidatorDossier` with MAS PSN02 fields | `korenet-cli validator dossier submit` | SUBMITTED |
| 2 | Confirm Registrar identity verification | Monitor `GenesisPipeline` stage 1 | IDENTITY_VERIFIED |
| 3 | Initiate HSM key ceremony | `korenet-cli validator hsm commission` | HSM_READY |
| 4 | Commit Epoch key | `korenet-cli validator key commit --epoch <N>` | KEY_COMMITTED |
| 5 | Confirm BFTQuorum inclusion | `korenet-cli validator quorum verify --epoch <N>` | QUORUM_INCLUDED |
| 6 | Confirm ACTIVE state and `FinalityCertificate` for first block | `korenet-cli validator status` | ACTIVE |

A failure at any step requires a `CASE_OPEN` in Sentinel. Stage gate advancement is never performed manually by the practitioner; only the Sovereign Auditor may invoke `SovereignIntervention` to advance a stalled pipeline.

### 6.3 Validator rotation workflow

Epoch key rotation is executed on every epoch boundary for every active validator.

**Pre-rotation actions (T-48 hours).**

1. Execute pre-rotation checklist (§12.1 of this handbook).
2. Confirm HSM slot available for incoming epoch key.
3. Confirm `BFTQuorum` validator set for incoming epoch meets ⌈2N/3⌉+1 threshold with at least 10% headroom.
4. Alert on-call Sovereign Auditor of scheduled rotation.

**Rotation execution (at boundary).**

```
# Verify epoch boundary block
korenet-cli validator epoch status --epoch <N>

# Commit epoch N+1 key from HSM
korenet-cli validator key commit --epoch <N+1> --hsm-slot <slot_id>

# Confirm BFTQuorum for epoch N+1
korenet-cli validator quorum verify --epoch <N+1>

# Submit EpochRetroAttestation for any missed blocks in epoch N
korenet-cli validator retro-attest --epoch <N> --missed-blocks <csv_list>
```

**Post-rotation verification (within 30 minutes).**

1. Confirm `EpochRotation` record for epoch N: `state_code=1`, `anchor_tx_id` populated.
2. Confirm `ValidatorKeyHierarchy` record for epoch N+1: `state_code=1`, `anchor_tx_id` populated.
3. Confirm first `BFTQuorum` threshold signature in epoch N+1 is present at boundary+1.
4. Write epoch rotation note to `ValidatorDossier`.

**Failure response.** Any failure during rotation is a sovereign incident. Open `CASE_OPEN`, preserve all records, notify on-call Sovereign Auditor. Do not attempt manual recovery.

### 6.4 Validator decommissioning workflow

| Step | Action | Condition |
|---|---|---|
| 1 | Resolve all open `SlashingLedger` records | No open forfeiture records may exist at decommission |
| 2 | Submit `EpochRetroAttestation` for all remaining duty blocks | Confirmed via `retro-attest check` |
| 3 | Remove validator from BFTQuorum set for next epoch | `korenet-cli validator quorum remove --epoch <N+1>` |
| 4 | Archive `ValidatorDossier` with decommission note | `korenet-cli validator dossier close --reason decommission` |
| 5 | Revoke HSM key slots | `korenet-cli validator hsm revoke --all-epochs` |
| 6 | Confirm `FinalityCertificate` issued for last validator block | Verify via `korechain_validators/evidence/{id}` |
| 7 | Confirm Sovereign Auditor acknowledgement of decommission | Written acknowledgement required before step 5 |

A validator whose decommission is incomplete at the next epoch boundary will continue to be included in the `BFTQuorum` validator set and may incur slashing penalties if it is not actively signing.

### 6.5 SLO breach response ladder

| SLO tier | Threshold | Practitioner action | Escalation |
|---|---|---|---|
| Green | ≥ 99.95% | No action required; record in health note | None |
| Amber-1 | 99.5–99.95% | Increase monitoring cadence; log daily | Shift supervisor notification |
| Amber-2 | 99.0–99.5% | Open `CASE_OPEN`; investigate root cause; initiate 30-min review cycle | Sovereign Auditor notification |
| Red-1 | 98.0–99.0% | Initiate SLO-breach runbook; preserve all logs; notify counterparties | Board notification within 2 hours |
| Red-2 | Below 98.0% | Suspend affected validator; open `CASE_ELEVATED`; initiate emergency recovery | Board notification within 1 hour; regulator notification within 24 hours |

### 6.6 Evidence archiving workflow

All evidence produced in the Validator Operations corridor is archived following this workflow.

1. At exercise or operation completion, gather all `result.json` files, span identifiers, and observability screenshots.
2. Produce a signed archive envelope:
```
korenet-cli evidence archive create \
  --corridor corridor:production:validator-operations \
  --persona $OPERATOR_PERSONA \
  --source ./evidence/<session>/ \
  --out ./evidence-archive/<date>-<session>.tar.lick
```
3. Submit the archive to the Academy Corridor:
```
korenet-cli evidence archive submit \
  --file ./evidence-archive/<date>-<session>.tar.lick \
  --corridor corridor:production:validator-operations
```
4. Confirm `anchor_tx_id` is returned for the archive submission within 90 seconds.
5. Record the archive anchor reference in the `ValidatorDossier` weekly operational note.
6. Retain archive under the seven-year sovereign doctrine retention policy.

### 6.7 Quorum monitoring procedure

The practitioner monitors BFTQuorum threshold compliance continuously and reviews formally before each epoch boundary.

**Continuous monitoring checks.**

1. `quorum_threshold_breaches_24h = 0` — any breach triggers `CASE_OPEN` and immediate Sovereign Auditor notification.
2. `gossip_latency_p99 < 2 blocks` — a P99 above 2 blocks triggers investigation; above 5 blocks triggers `CASE_ELEVATED`.
3. Validator count in the quorum set satisfies ⌈2N/3⌉+1 with at least 10% headroom at all times.

**Pre-epoch formal review.**

1. Retrieve quorum manifest for outgoing epoch:
```
korenet-cli validator quorum manifest --epoch <N>
```
2. Confirm all validators in the manifest have `slo_pct ≥ 99.5%` for the outgoing epoch.
3. Confirm no validators in the manifest have open `SlashingLedger` records or `CASE_ELEVATED` status.
4. Write quorum review note to `ValidatorDossier`.

## 7. Compliance and Regulatory Obligations

### 7.1 BIS Principles for Financial Market Infrastructures

The BIS PFMI obligates the Kore Nation to maintain continuous, attributable evidence of all settlement-critical operations. At the Practitioner tier, the specific obligations are:

1. Every block-signing operation produces a `FinalityCertificate` anchored on KoreChain within the SLO.
2. Every `BFTQuorum` threshold-signature record is retained for seven years with `anchor_tx_id` populated.
3. Any finality anomaly (below-threshold block) is escalated within 90 minutes and documented in the incident record.
4. `ValidatorUptimeSLO` reports are produced per epoch and submitted to the compliance dossier.

**Practitioner obligation.** The practitioner confirms BIS PFMI compliance in the weekly `ValidatorDossier` note. Any gap identified in the weekly review is escalated to the Sovereign Auditor as a `CASE_OPEN`.

### 7.2 MAS Notice PSN02 (PT & DPT operators)

MAS Notice PSN02 obligates the Kore Nation to maintain a current and accurate legal-entity record for every validator. At the Practitioner tier, the specific obligations are:

1. The `ValidatorDossier` for each managed validator contains: legal entity name, registered jurisdiction, custody arrangement, insurance coverage, and HSM certificate details.
2. Any change to the legal-entity record is updated in the `ValidatorDossier` within 5 working days and submitted to the Academy Registrar.
3. `ValidatorKeyHierarchy` key-rotation events are documented in the `ValidatorDossier` with the HSM attestation report reference.
4. The dossier is produced for Registrar inspection on 24 hours notice.

**Practitioner obligation.** The practitioner is the named custodian of the `ValidatorDossier` for each assigned validator. Failure to maintain the dossier is a sovereign evidence infraction that escalates to the Board of Examiners.

### 7.3 ISO/IEC 27035 (Incident management)

ISO/IEC 27035 obligates the Kore Nation to manage incidents in a structured, documented, and attributable manner. At the Practitioner tier, the specific obligations are:

1. Every `CASE_OPEN` is created within 30 minutes of the triggering event.
2. Every `CASE_ELEVATED` is escalated to the Sovereign Auditor within 30 minutes of elevation.
3. An incident record is written for every `DoubleSignGuard` detection event, `SlashingLedger` Tier 3–5 entry, and finality anomaly.
4. Incident records are retained for seven years; Tier 4–5 records extend to ten years.

**Practitioner obligation.** The practitioner is the first responder for all Validator Operations incidents. The practitioner opens the Sentinel case, preserves evidence, escalates, and refrains from independent remediation until cleared by the Sovereign Auditor.

### 7.4 SOC 2 Type II

SOC 2 Type II requires continuous operational controls and evidence of their operation. At the Practitioner tier, the specific obligations are:

1. Daily health checks are performed and health notes are anchored on KoreChain for the full audit period.
2. `DoubleSignGuard` clean-run status is documented per day in the health note.
3. Key ceremonies are documented with HSM attestation reports and anchor references.
4. Evidence bundles are submitted to the Academy Corridor within 24 hours of the generating event.

### 7.5 IOSCO Principles for the oversight of ETN/ETP markets

IOSCO Principles require that market-infrastructure finality is documented and attributable. At the Practitioner tier, the specific obligations are:

1. Every `FinalityCertificate` produced is retained with its `anchor_tx_id` for seven years.
2. Any block for which a `FinalityCertificate` was not produced is reported in the incident record.
3. `BFTQuorum` records are made available to the Sovereign Auditor within 24 hours of a panel request.

## 8. Practitioner Role Obligations

| Obligation | Trigger | Deadline | Escalation if missed |
|---|---|---|---|
| Daily health check written to `ValidatorDossier` | Working day opening | Within 2 hours of session start | `CASE_OPEN` on operator persona |
| `SlashingLedger` review | Daily | Within 2 hours of session start | Shift supervisor notification |
| `DoubleSignGuard` suspension | Detection event | Immediate (within 5 minutes) | `CASE_ELEVATED`; Board notification |
| Incident `CASE_OPEN` creation | Triggering event | Within 30 minutes | `CASE_ELEVATED` escalation |
| Sovereign Auditor notification | `CASE_ELEVATED` | Within 30 minutes of elevation | Board notification |
| Epoch rotation pre-checklist | T-48 hours before boundary | Complete before T-24 hours | Emergency escalation |
| `EpochRetroAttestation` submission | Missed blocks in current epoch | Before epoch boundary block | `BondSlashSchedule` Tier 2 penalty |
| `ValidatorDossier` weekly note | Each working week | Before end of third working day | Compliance dossier gap |
| Evidence archive submission | Session or operation completion | Within 24 hours | Evidence-gap finding |
| HSM key ceremony | T-48 hours before boundary | Complete before T-12 hours | Emergency HSM ceremony protocol |
| SLO report production | Epoch boundary | Within 6 hours of boundary | SOC 2 control gap |

The Bond of Honour applies to all obligations in this table. A practitioner who knowingly misses a deadline without documented escalation has breached the Bond and is referred to the Board of Examiners.

## 9. Failure-Mode-to-Procedure Matrix

| Failure mode | Detection method | Immediate action | Evidence to preserve | Escalation target |
|---|---|---|---|---|
| `GenesisPipeline` stage stall | `korechain_validators/status` shows stage < 5 | Open `CASE_OPEN`; do not advance stage manually | Stage-gate log; Sentinel case | Sovereign Auditor |
| `ValidatorKeyHierarchy` HSM gap | Key ceremony fails; `anchor_tx_id=null` | Suspend validator; alert infrastructure team | HSM error log; key commitment record | Sovereign Auditor + infrastructure |
| `BFTQuorum` below-threshold block | KoreMesh quorum monitor alert | Escalate to `CASE_ELEVATED`; preserve gossip logs | Gossip latency log; quorum manifest | Sovereign Auditor |
| `EpochRotation` key missed | Pre-rotation checklist fails at T-12h | Initiate emergency HSM ceremony | HSM slot status; ceremony request | Infrastructure team + Sovereign Auditor |
| `SlashingLedger` open record > 48h with `anchor_tx_id=null` | Daily SlashingLedger review | Escalate to `CASE_ELEVATED`; re-queue for anchor | SlashingLedger record; compaction log | Sovereign Auditor |
| `DoubleSignGuard` detection | KoreMesh detection alert | Suspend attestation key via HSM revocation; open `CASE_ELEVATED` | Detection event log; `SlashingLedger` entry | Sovereign Auditor + Board |
| `SafetyLivenessPair` invariant failure | Block-proposal monitoring alert | Open `CASE_ELEVATED`; withhold `FinalityCertificate` | Block proposal log; invariant check record | Sovereign Auditor |
| `AttestationGossip` latency > 5 blocks | KoreMesh gossip monitor alert | Open `CASE_ELEVATED`; investigate node connectivity | Gossip latency log; mesh topology snapshot | Sovereign Auditor |
| `ValidatorUptimeSLO` below 98% | Daily SLO report | Suspend validator; initiate emergency recovery | SLO report; block-signing log | Board + Sovereign Auditor |
| `CheckpointManifest` missing for completed epoch | Post-epoch verification check | Open `CASE_ELEVATED`; do not advance chain state | Epoch manifest log; KoreChain anchor queue | Sovereign Auditor |
| `FinalityCertificate` missing for settled block | Post-settlement verification | Open `CASE_ELEVATED`; escalate to Sovereign Auditor | Block record; BFTQuorum record | Sovereign Auditor + IOSCO reporting |
| `ConsensusReplay` initiated without clearance | Sentinel detects replay without `SovereignIntervention` record | Halt replay; open `CASE_ELEVATED`; escalate immediately | Replay activation log; `SovereignIntervention` audit | Board of Examiners |
| Anchor SLO breach > 300 seconds | `anchor_pending=true` monitor | Re-queue anchor; document delay | Anchor queue log; compaction record | Shift supervisor; Sovereign Auditor if > 5 minutes |
| Bond of Honour breach | Any undeclared deviation from procedure | Halt operations; escalate to Board | All contemporaneous evidence | Board of Examiners immediately |

## 10. Regulatory Framework

### 10.1 BIS Principles for Financial Market Infrastructures

The Kore Nation is obligated under *BIS Principles for Financial Market Infrastructures* to maintain sovereign evidence of every operation performed within the Validator Operations corridor. At the Practitioner tier, candidates must know which operations require evidence under this standard, what form that evidence must take, and how long it must be retained.

The practical implication for `KoreChain.Validators` operators is that every state transition must produce a signed record satisfying this anchor's requirements before it is considered sovereign evidence. A record with `anchor_pending=true` beyond the SLO triggers automatic escalation to `CASE_ELEVATED`.

### 10.2 MAS Notice PSN02 (PT & DPT operators)

The Kore Nation is obligated under *MAS Notice PSN02 (PT & DPT operators)* to maintain sovereign evidence of every operation performed within the Validator Operations corridor. At the Practitioner tier, candidates must know which operations require evidence under this standard, what form that evidence must take, and how long it must be retained.

The practical implication for `KoreChain` operators is that every state transition must produce a signed record satisfying this anchor's requirements before it is considered sovereign evidence. A record with `anchor_pending=true` beyond the SLO triggers automatic escalation to `CASE_ELEVATED`.

### 10.3 ISO/IEC 27035 (Incident management)

The Kore Nation is obligated under *ISO/IEC 27035 (Incident management)* to maintain sovereign evidence of every operation performed within the Validator Operations corridor. At the Practitioner tier, candidates must know which operations require evidence under this standard, what form that evidence must take, and how long it must be retained.

The practical implication for `KoreMesh (validator transport)` operators is that every state transition must produce a signed record satisfying this anchor's requirements before it is considered sovereign evidence. A record with `anchor_pending=true` beyond the SLO triggers automatic escalation to `CASE_ELEVATED`.

### 10.4 SOC 2 Type II

The Kore Nation is obligated under *SOC 2 Type II* to maintain sovereign evidence of every operation performed within the Validator Operations corridor. At the Practitioner tier, candidates must know which operations require evidence under this standard, what form that evidence must take, and how long it must be retained.

### 10.5 IOSCO Principles for the oversight of ETN/ETP markets

The Kore Nation is obligated under *IOSCO Principles for the oversight of ETN/ETP markets* to maintain sovereign evidence of every operation performed within the Validator Operations corridor. At the Practitioner tier, candidates must know which operations require evidence under this standard, what form that evidence must take, and how long it must be retained.

## 11. Worked Exemplars

### 11.1 Normal-path exemplar

**Scenario.** A candidate submits a signed envelope to `KoreChain.Validators` requesting a `GenesisPipeline` operation within corridor `corridor:sandbox:validator-operations-p`.

**Observed path.**

1. Gateway validates the LICK signature; routes to `KoreChain.Validators`.
2. `KoreChain.Validators` validates the corridor entitlement against the persona handle.
3. The operation is accepted; a `GenesisPipeline` record is written with `state_code=1`.
4. A KoreChain anchor is submitted; `anchor_tx_id` is populated within 90 seconds.
5. The caller receives HTTP 201 with the record identifier and anchor reference.

**Doctrinal note.** `GenesisPipeline` (validator activation pipeline with cryptographic stage gates.) produces an evidence record that survives Board, regulator, and sovereign-auditor scrutiny. If step 4 times out, the record remains at `state_code=1` with `anchor_pending=true` until the compaction job resolves it.

### 11.2 Failure-mode exemplar

**Scenario.** A candidate submits a `ValidatorKeyHierarchy` envelope to `KoreChain.Validators` but the corridor is not whitelisted for the persona.

**Observed path.**

1. Gateway validates the LICK signature (passes).
2. `KoreChain.Validators` validates corridor entitlement — fails; reason `corridor_not_whitelisted`.
3. HTTP 403 returned with reason body.
4. Sentinel opens `CASE_OPEN` on the persona.
5. The attempt is logged with `state_code=0` (REJECTED); no record written.

**Doctrinal note.** `ValidatorKeyHierarchy` (root/Epoch/Operational key tree with HSM custody.) must never transit on an unapproved corridor. The fail-closed posture means the operation is refused, not deferred.

### 11.3 Recovery exemplar

**Scenario.** A `BFTQuorum` record has been written but the KoreChain anchor transaction timed out after 300 seconds.

**Observed path.**

1. `KoreMesh (validator transport)` detects `anchor_pending=true` on the record during compaction.
2. The compaction job re-submits the anchor payload.
3. On success, `anchor_tx_id` is populated and `anchor_pending` cleared.
4. The compaction event is recorded in the audit log.
5. If re-submission fails three times, the record enters `anchor_failed` state; Sentinel opens `CASE_ELEVATED` for human review.

**Doctrinal note.** `BFTQuorum` (⌈2N/3⌉+1 threshold signature rule enforced per epoch.) must always reach an anchored state before it is considered sovereign evidence.

### 11.4 Cross-module interaction exemplar

**Scenario.** An operation requires `GenesisPipeline` in `KoreChain.Validators` and `ValidatorKeyHierarchy` in `KoreChain` to complete atomically. `KoreChain.Validators` succeeds; `KoreChain` fails.

**Observed path.**

1. `KoreChain.Validators` writes the `GenesisPipeline` record with `state_code=1`.
2. `KoreChain` rejects the `ValidatorKeyHierarchy` operation with `reason=validation_gap`.
3. The composite operation enters `state_code=5` (STUCK).
4. A Sovereign Auditor is notified via `CASE_ELEVATED`.
5. The Auditor reviews both records and manually invokes the `SovereignIntervention` recovery path.
6. Both records are updated to `state_code=3` (CANCELLED) with the Auditor's persona reference and the intervention anchor.

**Doctrinal note.** Cross-module atomicity is a sovereign obligation. A partially-completed operation is never acceptable as a completed operation, even if one leg was successful.

## 12. Assessment Architecture

| Surface | Weight | Notes |
|---|---:|---|
| Written examination | 45% | Closed-book sovereign written paper |
| Laboratory corridor assessment | 40% | Corridor, case, or workshop evaluation |
| Viva / case defence | 15% | Oral defence anchored to evidence and doctrine |

- Pass threshold: **65%** aggregate.
- Distinction threshold: **82%** aggregate.
- All mandatory evidence artefacts must be submitted before marking is finalised.
- Appeals: Academy Registrar within 10 working days of result issue.

### 12.1 Mandatory evidence artefacts

The following artefacts are mandatory before marking is finalised:

1. Signed extracts demonstrating `GenesisPipeline` and `ValidatorKeyHierarchy` handling.
2. Operational notes tied to `KoreChain.Validators` and `KoreMesh (validator transport)`.
3. A reviewed evidence bundle showing `BFTQuorum` and `EpochRotation` in context.
4. An attributable case note or runbook reference using `SlashingLedger` correctly.
5. Viva notes, rubric sheets, and any countersignatures required by the Board.
6. A completed daily health check note anchored on KoreChain from the laboratory corridor.
7. An epoch rotation execution record (pre-rotation checklist, rotation commands, post-rotation verification).

### 12.2 Re-attestation cadence

Holders complete abbreviated annual re-attestation and full renewal at month 24. Re-attestation requires: role history, recent evidence samples, no unresolved Honour breach, and confirmation the holder can still interpret the track's named subsystem and evidence surfaces without doctrinal drift.

## 13. Epoch Rotation Operational Drill

An epoch rotation is the most operationally significant routine event in the Validator Operations lifecycle. The Practitioner must execute it correctly under time pressure because the epoch boundary has a strict window; a missed rotation triggers `EpochRetroAttestation` and risks a `SlashingLedger` entry if the validator does not attest the boundary block.

### 13.1 Pre-rotation checklist

Before the epoch boundary arrives:

1. Confirm the current epoch number and the scheduled boundary block height from `KoreChain.Validators`.
2. Confirm the `ValidatorKeyHierarchy` has a valid Epoch key for the incoming epoch; if not, initiate HSM key ceremony at least 48 hours before the boundary.
3. Confirm the `BFTQuorum` count for the incoming epoch satisfies the ⌈2N/3⌉+1 threshold.
4. Confirm `ValidatorUptimeSLO` for all active validators in the outgoing epoch is within 5% of the SLO floor.
5. Confirm `DoubleSignGuard` is active and reporting clean for the last 1000 blocks.

### 13.2 Rotation execution

At the epoch boundary:

```
# Confirm epoch boundary block is finalised
korenet-cli validator epoch status --epoch <N>

# Commit the new epoch key from HSM
korenet-cli validator key commit --epoch <N+1> --hsm-slot <slot_id>

# Verify BFTQuorum threshold for new epoch
korenet-cli validator quorum verify --epoch <N+1>

# Submit EpochRetroAttestation if any blocks in epoch N were missed
korenet-cli validator retro-attest --epoch <N> --missed-blocks <csv_list>
```

### 13.3 Post-rotation verification

Within 30 minutes of the epoch boundary:

1. Confirm the `EpochRotation` record for epoch N is in `state_code=1` (ACCEPTED) with `anchor_tx_id` populated.
2. Confirm the `ValidatorKeyHierarchy` record for epoch N+1 is in `state_code=1` with `anchor_tx_id` populated.
3. Confirm `AttestationGossip` is propagating correctly across the mesh.
4. Confirm the first `BFTQuorum` threshold signature in epoch N+1 is present at boundary+1.
5. Write the epoch rotation note to the `ValidatorDossier` with the operator's sovereign persona reference.

## 14. Genesis Pipeline Stage-Gate Reference

| Stage | Gate condition | Validation method | State on pass | State on fail |
|---|---|---|---|---|
| 0 — Application | `ValidatorDossier` submitted and LICK-signed at HMAC-SHA256 floor | Sentinel signature check | PENDING → SUBMITTED | REJECTED (state_code=0) |
| 1 — Identity | Legal-entity record verified against MAS Notice PSN02 register | Academy Registrar review | SUBMITTED → IDENTITY_VERIFIED | REJECTED (state_code=0) |
| 2 — HSM commissioning | HSM slot allocated; root key generated; key attestation produced | HSM attestation report | IDENTITY_VERIFIED → HSM_READY | STUCK (state_code=5) |
| 3 — Epoch key generation | Epoch key for activation epoch generated in HSM; key commitment record written | Key commitment record on KoreChain.Validators | HSM_READY → KEY_COMMITTED | STUCK (state_code=5) |
| 4 — Quorum inclusion | Validator added to `BFTQuorum` for activation epoch; inclusion record written | Quorum manifest on KoreChain | KEY_COMMITTED → QUORUM_INCLUDED | REJECTED (state_code=0) |
| 5 — Activation | Activation record written on KoreChain; `anchor_tx_id` populated; `FinalityCertificate` issued | Finality certificate on KoreChain | QUORUM_INCLUDED → ACTIVE | STUCK (state_code=5) |

## 15. Concept-to-Pillar Knowledge Matrix

| Concept | Module | Sovereign Pillar | Primary Regulatory Anchor |
|---|---|---|---|
| `GenesisPipeline` | KoreChain.Validators | Genesis pipeline — stage-gated validator activation | BIS PFMI |
| `ValidatorKeyHierarchy` | KoreChain | BFT quorum maths and threshold-signature operation | MAS Notice PSN02 |
| `BFTQuorum` | KoreMesh (validator transport) | Epoch rotation and key hygiene | BIS PFMI |
| `EpochRotation` | KoreChain.Validators | Slashing conditions and forfeiture ledger | MAS Notice PSN02 |
| `SlashingLedger` | KoreChain | Validator observability — DriftScore, QuestLedger | ISO/IEC 27035 |
| `DoubleSignGuard` | KoreMesh (validator transport) | Disaster recovery with deterministic replay | ISO/IEC 27035 |
| `SafetyLivenessPair` | KoreChain.Validators | Genesis pipeline — stage-gated validator activation | BIS PFMI |
| `ValidatorDossier` | KoreChain | BFT quorum maths and threshold-signature operation | MAS Notice PSN02 |
| `AttestationGossip` | KoreMesh (validator transport) | Epoch rotation and key hygiene | SOC 2 Type II |
| `ConsensusReplay` | KoreChain.Validators | Slashing conditions and forfeiture ledger | ISO/IEC 27035 |
| `CheckpointManifest` | KoreChain | Validator observability — DriftScore, QuestLedger | SOC 2 Type II |
| `BondSlashSchedule` | KoreMesh (validator transport) | Disaster recovery with deterministic replay | BIS PFMI |
| `FinalityCertificate` | KoreChain.Validators | Genesis pipeline — stage-gated validator activation | IOSCO Principles |
| `ValidatorUptimeSLO` | KoreChain | Validator observability — DriftScore, QuestLedger | SOC 2 Type II |
| `EpochRetroAttestation` | KoreMesh (validator transport) | Epoch rotation and key hygiene | ISO/IEC 27035 |

## 16. Evidence Retention Reference

| Evidence class | Minimum retention | Governing anchor | Extension trigger |
|---|---|---|---|
| `GenesisPipeline` activation record | 7 years | MAS Notice PSN02 | Slashing investigation extends by 5 years |
| `ValidatorKeyHierarchy` key-rotation event | 7 years | MAS Notice PSN02 | HSM audit extends by 5 years |
| `BFTQuorum` threshold-signature record | 7 years | BIS PFMI | Finality dispute extends by 5 years |
| `EpochRotation` epoch-boundary record | 7 years | MAS Notice PSN02 | Regulatory inquiry extends by 5 years |
| `SlashingLedger` forfeiture record | 10 years | ISO/IEC 27035 | Criminal referral: no expiry |
| `DoubleSignGuard` detection event | 10 years | ISO/IEC 27035 | Criminal referral: no expiry |
| `FinalityCertificate` issue record | 7 years | IOSCO Principles | Market dispute extends by 5 years |
| `ValidatorDossier` legal-entity record | 7 years | MAS Notice PSN02 | Regulatory inquiry extends by 5 years |
| `ConsensusReplay` DR activation log | 7 years | ISO/IEC 27035 | Incident inquiry extends by 5 years |
| Sentinel `CASE_ELEVATED` record | 7 years | ISO/IEC 27035 | Board escalation: no expiry |
| Daily health notes | 7 years | SOC 2 Type II | Audit selection extends by 5 years |
| Epoch rotation notes | 7 years | MAS Notice PSN02 | Regulatory inquiry extends by 5 years |

## 17. Distinction Competency Framework

The Practitioner tier requires a pass threshold of 65% and a distinction threshold of 82%. Distinction is awarded for precision, regulatory rigour, and doctrinal depth.

### 17.1 Distinction signals

1. **Naming precision.** Every named concept is cited with its exact canonical name.
2. **Pillar linkage.** Every concept is linked to the sovereign pillar it instantiates without prompting.
3. **Regulatory anchor specificity.** The specific BIS Principle, MAS Notice PSN02 paragraph, or ISO/IEC 27035 clause is named.
4. **State-code literacy.** The candidate names and uses the correct `state_code` enum values (REJECTED=0, ACCEPTED=1, CANCELLED=3, STUCK=5) without hesitation.
5. **Evidence consequence.** The candidate explains the evidence consequence of an absent or malformed record.
6. **Bond of Honour integration.** The candidate closes every substantive answer with a Bond-aware observation.

### 17.2 Fail indicators

A response that does any of the following will be placed below the pass threshold:
- Names a concept incorrectly (wrong module, wrong definition, or phantom concept).
- Describes a regulatory anchor as a best-practice suggestion rather than a binding obligation.
- Omits all `state_code` values in a scenario where state transitions are central.
- Fabricates an escalation path or a subsystem name.

## 18. Pre-Examination Self-Assessment Checklist

Candidates should complete this checklist in writing within 48 hours of the examination sitting.

1. Can you state all seven sovereign pillars from memory, in order, without reference materials?
2. Can you define `GenesisPipeline` in one sentence naming its module and sovereign role?
3. Can you define `ValidatorKeyHierarchy` in one sentence naming its module and sovereign role?
4. Can you define `BFTQuorum` in one sentence naming its module and sovereign role?
5. Can you state the quorum threshold formula (⌈2N/3⌉+1) and explain what happens when it is not met?
6. Can you define `EpochRotation` and explain the pre-rotation checklist steps in §13.1?
7. Can you define `SlashingLedger` and explain the incident response steps in §4.1.5?
8. Can you state the `state_code` enum values (REJECTED=0, ACCEPTED=1, CANCELLED=3, STUCK=5)?
9. Can you name the five regulatory anchors for this track and state the primary obligation of each?
10. Can you explain what `anchor_tx_id=null` means and what the correct escalation path is?
11. Can you trace the genesis pipeline stage-gate table in §14 from Stage 0 to Stage 5 ACTIVE?
12. Can you state the minimum evidence retention period for a `SlashingLedger` entry?
13. Can you explain what `EpochRetroAttestation` is and when it is required?
14. Can you describe the post-rotation verification steps in §13.3 without reference?
15. Can you explain the difference between `state_code=3` (CANCELLED) and `state_code=5` (STUCK)?
16. Can you name the LICK floor (HMAC-SHA256) and explain what `INTEGRITY-FAILURE:BELOW_FLOOR` means?
17. Can you explain the Bond of Honour obligation as it applies to a practitioner-tier validator operator?
18. Can you execute the daily health check from §6.1 from memory, naming all five steps?
19. Can you describe the SLO breach response ladder tiers and their escalation targets?
20. Can you describe the `BondSlashSchedule` penalty tiers from §5.12 and their triggers?

A candidate who cannot answer all 20 items with precision should defer the examination and complete targeted remediation with their faculty supervisor.

*End of handbook.*

## 19. Cross-Module Evidence Dependencies

This section documents the mandatory evidence interdependencies across `KoreChain.Validators`, `KoreChain`, and `KoreMesh (validator transport)`. A gap in any dependency chain produces an evidence-gap finding at the sovereign-audit level.

### 19.1 GenesisPipeline → ValidatorKeyHierarchy → BFTQuorum

The activation chain requires all three surfaces to complete before the validator is admitted to the production quorum.

| Dependency | Source record | Target record | Failure consequence |
|---|---|---|---|
| Stage 3 key commitment in `GenesisPipeline` requires a `ValidatorKeyHierarchy` epoch-key record to exist | `KoreChain.Validators` stage 3 | `KoreChain` epoch-key record | Stage gate stalls; `state_code=5` |
| Stage 4 quorum inclusion in `GenesisPipeline` requires a `BFTQuorum` manifest entry to exist | `KoreChain.Validators` stage 4 | `KoreMesh` quorum manifest | Stage gate stalls; `state_code=5` |
| `BFTQuorum` threshold signature at activation epoch requires the `ValidatorKeyHierarchy` Epoch key to be committed | `KoreMesh` quorum threshold | `KoreChain` epoch-key record | Quorum threshold fails; block-signing suspended |

### 19.2 EpochRotation → ValidatorKeyHierarchy → BFTQuorum

The rotation chain requires all three surfaces to confirm in sequence.

| Dependency | Source record | Target record | Failure consequence |
|---|---|---|---|
| `EpochRotation` record requires a `ValidatorKeyHierarchy` incoming epoch-key record | `KoreChain.Validators` rotation record | `KoreChain` epoch-key record | Rotation stalls; `state_code=5` |
| `ValidatorKeyHierarchy` incoming epoch key requires HSM attestation report | `KoreChain` epoch-key record | HSM attestation artefact | Key ceremony invalid; `CASE_ELEVATED` |
| `BFTQuorum` manifests for the incoming epoch require all `ValidatorKeyHierarchy` epoch keys for included validators | `KoreMesh` quorum manifest | `KoreChain` epoch-key records (all validators) | Quorum manifest incomplete; epoch rotation blocked |

### 19.3 SlashingLedger → BondSlashSchedule → ValidatorDossier

The forfeiture chain requires all three surfaces to confirm in sequence.

| Dependency | Source record | Target record | Failure consequence |
|---|---|---|---|
| `SlashingLedger` entry requires `BondSlashSchedule` penalty tier to be applied | `KoreChain` forfeiture record | `KoreMesh` penalty schedule | Forfeiture record incomplete; `CASE_OPEN` |
| `BondSlashSchedule` Tier 3–5 penalty requires `ValidatorDossier` contact to be notified | `KoreMesh` penalty record | `KoreChain` ValidatorDossier | MAS Notice PSN02 notification gap |
| `ValidatorDossier` weekly note must include all open `SlashingLedger` references | `KoreChain` dossier note | `KoreChain` forfeiture records | SOC 2 Type II control gap |

### 19.4 DoubleSignGuard → SlashingLedger → ConsensusReplay

The double-sign detection chain requires this sequence.

| Dependency | Source record | Target record | Failure consequence |
|---|---|---|---|
| `DoubleSignGuard` detection requires immediate `SlashingLedger` Tier 4 entry | `KoreMesh` detection event | `KoreChain` forfeiture record | Sovereign evidence gap; Board finding |
| `SlashingLedger` Tier 4–5 requires `ConsensusReplay` forensic review authorised by Sovereign Auditor | `KoreChain` forfeiture record | `KoreChain.Validators` replay activation | Replay cannot proceed without `SovereignIntervention` record |
| `ConsensusReplay` result must be written as an evidence record with `anchor_tx_id` | `KoreChain.Validators` replay record | KoreChain anchor | Evidence-gap finding if unanchored |

### 19.5 FinalityCertificate → CheckpointManifest → IOSCO reporting

| Dependency | Source record | Target record | Failure consequence |
|---|---|---|---|
| `FinalityCertificate` must be issued for every block where `BFTQuorum` threshold was met | `KoreChain.Validators` finality record | `KoreMesh` quorum record | IOSCO evidence gap |
| `CheckpointManifest` per epoch requires all `FinalityCertificate` records for the epoch to be anchored | `KoreChain` checkpoint record | `KoreChain.Validators` finality records | Checkpoint invalid; chain progress suspended |
| IOSCO report line items require `CheckpointManifest` anchor references for the reporting period | `KoreChain` checkpoint record | Regulatory report | Non-compliance finding |

## 20. Candidate Preparation Schedule

A recommended 10-week preparation schedule for the Practitioner tier follows. Total contact hours: 150. Total recommended self-study: 210.

| Week | Focus | Contact hours | Self-study hours | Key artefacts |
|---|---|---|---|---|
| 1 | Sovereign doctrine and seven pillars; Bond of Honour; credential architecture | 15 | 20 | 01-syllabus.md; §2–3 of this handbook |
| 2 | `KoreChain.Validators` deep-dive: `GenesisPipeline`, `EpochRotation`, `SafetyLivenessPair` | 15 | 21 | §4.1 of this handbook; concept dictionary §5.1, 5.4, 5.7 |
| 3 | `KoreChain` deep-dive: `ValidatorKeyHierarchy`, `SlashingLedger`, `ValidatorDossier` | 15 | 21 | §4.2 of this handbook; concept dictionary §5.2, 5.5, 5.8 |
| 4 | `KoreMesh (validator transport)` deep-dive: `BFTQuorum`, `DoubleSignGuard`, `AttestationGossip` | 15 | 21 | §4.3 of this handbook; concept dictionary §5.3, 5.6, 5.9 |
| 5 | Operational procedures: daily health check, quorum monitoring, evidence archiving | 15 | 21 | §6.1–6.7 of this handbook; 03-lab-runbook.md |
| 6 | Epoch rotation drill; genesis pipeline stage-gate; post-rotation verification | 15 | 21 | §13, §14 of this handbook; 03-lab-runbook.md L-04, L-05 |
| 7 | Regulatory framework: BIS PFMI, MAS PSN02, ISO/IEC 27035, SOC 2, IOSCO | 15 | 21 | §10, §7 of this handbook |
| 8 | Failure-mode-to-procedure matrix; case scenarios practice | 15 | 21 | §9 of this handbook; 05-case-scenarios.md |
| 9 | Mock examination sitting and review; evidence bundle preparation | 15 | 21 | 04-mock-exam.md; evidence bundle checklist §12.1 |
| 10 | Viva preparation; distinction-level rehearsal; pre-examination checklist | 15 | 21 | §17, §18 of this handbook; 06-instructor-guide.md |

Candidates who fall behind in weeks 1–4 typically present with pillar-linkage gaps and state-code errors in the mock examination. Faculty supervisors should intervene before week 5 for candidates who cannot complete the pre-examination self-assessment in §18.

## 21. Worked Operational Cycle Exemplar

This section traces a complete operational cycle — from session open through to evidence archive submission — for a practitioner managing a single validator across one epoch boundary.

**Session open.**

1. Practitioner opens the sovereign corridor session:
```
korenet-cli session open \
  --corridor corridor:production:validator-operations \
  --persona $OPERATOR_PERSONA \
  --out ./session-$(date +%Y%m%d)-open.json
```
2. Records `session_id` from the response.
3. Executes daily health check (§6.1).
4. Reviews `SlashingLedger` open records.

**Mid-session epoch rotation (where boundary falls within the working session).**

1. Executes pre-rotation checklist (§13.1).
2. Executes rotation commands (§13.2).
3. Executes post-rotation verification (§13.3).
4. Writes epoch rotation note to `ValidatorDossier`.

**Session close.**

1. Collects all `result.json` files, span identifiers, and observability screenshots from the session.
2. Archives the evidence bundle (§6.6).
3. Confirms `anchor_tx_id` for the archive bundle.
4. Records the archive anchor reference in the weekly `ValidatorDossier` note.
5. Closes the session:
```
korenet-cli session close \
  --corridor corridor:production:validator-operations \
  --persona $OPERATOR_PERSONA \
  --session $SESSION_ID \
  --out ./session-$(date +%Y%m%d)-close.json
```

**Session close completion standard.** The session is not considered closed until: (a) the archive bundle has an `anchor_tx_id`; (b) the `ValidatorDossier` weekly note has been updated; (c) all open `SlashingLedger` records have been reviewed.

## 22. Module API Surface Consolidated Reference

### 22.1 KoreChain.Validators — complete API surface

| Endpoint | Method | Description | Required entitlement |
|---|---|---|---|
| `/v1/validator-operations/korechain_validators/status` | GET | Current validator set state | operator:read |
| `/v1/validator-operations/korechain_validators/evidence/{id}` | GET | Signed evidence record by PK | operator:read |
| `/v1/validator-operations/korechain_validators/review` | POST | Submit review assertion | operator:write |
| `/v1/validator-operations/korechain_validators/attest` | POST | Submit attestation | operator:write |
| `/v1/validator-operations/korechain_validators/anchor` | POST | Force anchor re-submission | operator:elevated |
| `/v1/validator-operations/korechain_validators/epoch-rotate` | POST | Initiate epoch rotation | operator:elevated |
| `/v1/validator-operations/korechain_validators/genesis-activate` | POST | Advance GenesisPipeline stage | operator:elevated |
| `/v1/validator-operations/korechain_validators/finality-cert/{block}` | GET | Retrieve FinalityCertificate for block | operator:read |
| `/v1/validator-operations/korechain_validators/replay/initiate` | POST | Initiate ConsensusReplay | sovereign-auditor:write |
| `/v1/validator-operations/korechain_validators/slo-report/{epoch}` | GET | Per-epoch ValidatorUptimeSLO report | operator:read |

### 22.2 KoreChain — complete API surface

| Endpoint | Method | Description | Required entitlement |
|---|---|---|---|
| `/v1/validator-operations/korechain/status` | GET | Chain-head state and anchor queue | operator:read |
| `/v1/validator-operations/korechain/evidence/{id}` | GET | Signed evidence record by PK | operator:read |
| `/v1/validator-operations/korechain/review` | POST | Submit review assertion | operator:write |
| `/v1/validator-operations/korechain/attest` | POST | Submit attestation | operator:write |
| `/v1/validator-operations/korechain/anchor` | POST | Force anchor re-submission | operator:elevated |
| `/v1/validator-operations/korechain/slash-ledger` | GET | Open forfeiture records | operator:read |
| `/v1/validator-operations/korechain/checkpoint/{epoch}` | GET | CheckpointManifest for epoch | operator:read |
| `/v1/validator-operations/korechain/dossier/{validator_id}` | GET | ValidatorDossier record | operator:read |
| `/v1/validator-operations/korechain/dossier/{validator_id}/note` | POST | Write dossier note | operator:write |
| `/v1/validator-operations/korechain/key-hierarchy/{validator_id}/{epoch}` | GET | ValidatorKeyHierarchy record | operator:read |

### 22.3 KoreMesh (validator transport) — complete API surface

| Endpoint | Method | Description | Required entitlement |
|---|---|---|---|
| `/v1/validator-operations/koremesh_validator_transport/status` | GET | Mesh health, quorum, gossip latency | operator:read |
| `/v1/validator-operations/koremesh_validator_transport/evidence/{id}` | GET | Signed evidence record by PK | operator:read |
| `/v1/validator-operations/koremesh_validator_transport/review` | POST | Submit review assertion | operator:write |
| `/v1/validator-operations/koremesh_validator_transport/attest` | POST | Submit attestation | operator:write |
| `/v1/validator-operations/koremesh_validator_transport/anchor` | POST | Force anchor re-submission | operator:elevated |
| `/v1/validator-operations/koremesh_validator_transport/quorum/{epoch}` | GET | BFTQuorum threshold-signature record | operator:read |
| `/v1/validator-operations/koremesh_validator_transport/retro-attest` | POST | Submit EpochRetroAttestation | operator:write |
| `/v1/validator-operations/koremesh_validator_transport/gossip/latency` | GET | Current AttestationGossip latency metrics | operator:read |
| `/v1/validator-operations/koremesh_validator_transport/doublesign/scan` | GET | Latest DoubleSignGuard scan results | operator:read |
| `/v1/validator-operations/koremesh_validator_transport/bond-slash/{entry_id}` | GET | BondSlashSchedule entry by ID | operator:read |

## 23. Practitioner Commands Consolidated Reference

The following `korenet-cli` commands are used in routine practitioner operations. The practitioner is expected to execute any of these without reference to the handbook during an examination.

| Command | Purpose | Section reference |
|---|---|---|
| `korenet-cli validator status` | Query current validator set state and SLO | §6.1 |
| `korenet-cli validator epoch status` | Query epoch boundary and state | §13.2 |
| `korenet-cli validator key commit` | Commit epoch key from HSM | §13.2 |
| `korenet-cli validator quorum verify` | Verify BFTQuorum threshold for epoch | §13.2 |
| `korenet-cli validator retro-attest` | Submit EpochRetroAttestation | §13.2, §4.3.5 |
| `korenet-cli validator retro-attest check` | Check for missed blocks pre-boundary | §4.3.5 |
| `korenet-cli validator slo status` | Query ValidatorUptimeSLO status | §4.1.2 |
| `korenet-cli validator drift-score` | Query DriftScore for validator | §4.1.2 |
| `korenet-cli validator quest-ledger status` | Query QuestLedger for validator | §4.1.2 |
| `korenet-cli validator slash-ledger list` | List open SlashingLedger records | §6.1, §6.2 |
| `korenet-cli validator dossier submit` | Submit ValidatorDossier for registration | §6.2 |
| `korenet-cli validator dossier close` | Close ValidatorDossier at decommission | §6.4 |
| `korenet-cli validator hsm commission` | Commission HSM slot for new validator | §6.2 |
| `korenet-cli validator hsm revoke` | Revoke HSM key slots at decommission | §6.4 |
| `korenet-cli validator quorum manifest` | Retrieve BFTQuorum manifest for epoch | §6.7 |
| `korenet-cli validator quorum remove` | Remove validator from BFTQuorum for next epoch | §6.4 |
| `korenet-cli validator anchor-queue status` | Review anchor queue for pending records | §6.1 |
| `korenet-cli evidence archive create` | Produce signed evidence archive bundle | §6.6 |
| `korenet-cli evidence archive submit` | Submit archive bundle to Academy Corridor | §6.6 |
| `korenet-cli session open` | Open a sovereign corridor session | §21 |
| `korenet-cli session close` | Close a sovereign corridor session | §21 |

## 24. LICK Signature Floor Reference

The Layered Integrity and Custody Kit (LICK) governs all signed envelopes in the Kore Nation sovereign estate.

| Floor level | Algorithm | Applicable to |
|---|---|---|
| Floor 0 — Minimum | HMAC-SHA256 | All API requests requiring `Authorization` header |
| Floor 1 — Standard | HMAC-SHA256 with replay-prevention nonce | All evidence submission POST requests |
| Floor 2 — Elevated | HMAC-SHA256 with persona-scoped nonce + timestamp | All `operator:elevated` requests |
| Floor 3 — HSM-bound | RSA-4096 from HSM slot | All key-ceremony records and activation records |
| Floor 4 — Sovereign | RSA-4096 from HSM slot + dual-person authorisation | All `SovereignIntervention` records |

A request submitted below the applicable floor returns `INTEGRITY-FAILURE:BELOW_FLOOR`. A practitioner who submits an elevated request at Floor 0 will receive this error; the correct response is to re-sign at Floor 2 rather than reducing the request's entitlement scope.

## 25. APO State and Transaction State Reference

### 25.1 APO states for Validator Operations assets

| APO state | Meaning in Validator Operations context |
|---|---|
| VISIBLE | Validator is registered and dossier-complete; not yet admitted to BFTQuorum |
| DEPENDABLE | Validator is in BFTQuorum; `ValidatorUptimeSLO` is within SLO; no open `SlashingLedger` records |
| AVAILABLE | Validator is actively signing blocks; `FinalityCertificate` issued for most recent block |
| SPENDABLE | Validator's bond is available for deployment; no `BondSlashSchedule` holds |

A validator whose APO state regresses from AVAILABLE to VISIBLE is a sovereign incident: the practitioner opens `CASE_ELEVATED` and notifies the Sovereign Auditor within 30 minutes.

### 25.2 TransactionState FROZEN in Validator Operations

`TransactionState FROZEN` (ordinal 12) represents a validator whose bond has been frozen pending a `BondSlashSchedule` Tier 3–5 determination. A FROZEN validator may not:

- Participate in BFTQuorum threshold signatures.
- Receive a new epoch key commitment.
- Have its `ValidatorDossier` dossier closed for decommission.

The practitioner does not have the entitlement to unfreeze a validator. Only the Sovereign Auditor may invoke `SovereignIntervention` to transition a FROZEN validator to either ACTIVE or CANCELLED.

## 26. Bond of Honour Continuous Commitment

The Bond of Honour is the sovereign ethical compact that every practitioner holds continuously. It is not an event; it is a standing state. The practitioner holds the Bond continuously and its obligations apply at all times, including outside formal working sessions.

**Bond obligations for Validator Operations practitioners.**

1. No operation is performed on the production corridor without a documented entitlement and a LICK-signed envelope at the appropriate floor.
2. No stage gate is manually advanced without Sovereign Auditor `SovereignIntervention` authorisation.
3. No `SlashingLedger` entry is contested independently; the practitioner documents the facts and refers to the Sovereign Auditor.
4. No `ConsensusReplay` is initiated without Sovereign Auditor clearance.
5. No evidence record is altered after its `anchor_tx_id` is populated; any required correction is a new record with a cross-reference.
6. No deadline in the role obligations table (§8) is missed without a documented, escalated explanation.
7. The practitioner does not delegate Bond obligations to another person without formal authorisation from the Sovereign Auditor.

A practitioner who breaches the Bond is referred to the Board of Examiners without exception, regardless of seniority or operational circumstances. The Bond is not conditional; it is continuous.

*End of handbook.*

## 27. Cross-Reference: Exam Section Mapping

This section maps examination sections from `04-mock-exam.md` to the handbook sections that provide the governing knowledge.

| Exam section | Question scope | Handbook sections |
|---|---|---|
| Section A — Short answer (20 × 3 marks) | Concept definitions, pillar linkage, state codes, module assignment | §5.1–5.15; §15; §24 |
| Section B — Scenario analysis (3 × varies) | Failure-mode response, escalation paths, regulatory obligation | §9; §6.1–6.7; §10 |
| Section C — Artefact inspection (3 × 10 marks) | Evidence record review, anchor completeness, state-code validity | §4.1–4.3; §22 |
| Section D — Essay (1 × 40 marks) | Doctrinal depth, distinction signals, Bond integration | §2–3; §17; §26 |

## 28. Glossary of Sovereign Terms

| Term | Definition |
|---|---|
| Anchor | A KoreChain transaction record that immutably timestamps and commits a sovereign evidence record |
| Anchor SLO | The maximum permitted latency for obtaining an `anchor_tx_id`: 90 seconds for write operations; 300 seconds for batch compactions |
| Bond of Honour | The continuous sovereign ethical compact held by all practitioners and faculty in the Kore Nation |
| BFT | Byzantine Fault Tolerant — a consensus property requiring ⌈2N/3⌉+1 threshold signatures |
| CASE_OPEN | A Sentinel incident record at the first escalation tier, opened within 30 minutes of a triggering event |
| CASE_ELEVATED | A Sentinel incident record at the second escalation tier, requiring Sovereign Auditor notification within 30 minutes |
| Dossier | The `ValidatorDossier` — the canonical legal-entity record for a managed validator |
| DriftScore | An operational metric quantifying deviation from nominal block-signing behaviour over a sliding window |
| Epoch | A bounded period of consensus operation, terminated by an `EpochRotation` event |
| Evidence bundle | A signed, archived collection of all evidence records, span identifiers, and observability artefacts from a session |
| FinalityCertificate | The quorum-signed artefact confirming a block's irreversible settlement status |
| HSM | Hardware Security Module — the custody boundary for all validator key material |
| LICK | Layered Integrity and Custody Kit — the sovereign signing framework governing all API envelopes |
| QuestLedger | The operational record of the practitioner's assigned monitoring and attestation duties per epoch |
| SLO | Service-Level Objective — the quantified performance target (e.g., 99.95% block-signing availability) |
| Sovereign Auditor | The oversight role authorised to review all evidence, approve `SovereignIntervention`, and issue clearances |
| SovereignIntervention | The formal authorisation record required before a Sovereign Auditor manually advances a stalled stage gate or initiates ConsensusReplay |
| STUCK | `state_code=5` — a record that cannot transition without authorised intervention |
| CANCELLED | `state_code=3` — a record that has been formally voided with a persona reference and intervention anchor |
| ACCEPTED | `state_code=1` — a record that has been processed and is valid sovereign evidence |
| REJECTED | `state_code=0` — a record that was refused at validation time; no evidence record is written |

## 29. Revision Aid: Pillar-Concept-Module Summary

Candidates preparing for the examination may use this summary table as a single-page revision aid.

| Sovereign Pillar | Primary concepts | Primary module |
|---|---|---|
| Genesis pipeline — stage-gated validator activation | `GenesisPipeline`, `SafetyLivenessPair`, `FinalityCertificate` | KoreChain.Validators |
| BFT quorum maths and threshold-signature operation | `ValidatorKeyHierarchy`, `ValidatorDossier` | KoreChain |
| Epoch rotation and key hygiene | `BFTQuorum`, `AttestationGossip`, `EpochRetroAttestation` | KoreMesh (validator transport) |
| Slashing conditions and forfeiture ledger | `EpochRotation`, `ConsensusReplay` | KoreChain.Validators |
| Validator observability — DriftScore, QuestLedger | `SlashingLedger`, `CheckpointManifest`, `ValidatorUptimeSLO` | KoreChain |
| Disaster recovery with deterministic replay | `DoubleSignGuard`, `BondSlashSchedule` | KoreMesh (validator transport) |
| Evidence must survive Board, regulator, and sovereign-auditor scrutiny | All concepts; evidence archiving workflow | All modules |

The seventh pillar is not assigned to a single concept; it is the meta-obligation that spans all other pillars. Every evidence record produced in the Validator Operations corridor must satisfy it.

*— End of handbook, KN-P-DLT-VO, KN-CM-DLT-VO-P-001 —*

## 30. Common Anti-Patterns and Their Doctrinal Corrections

This section catalogues the most frequent anti-patterns observed in candidate examinations and corrects them doctrinally.

### 30.1 Equating `GenesisPipeline` with `EpochRotation`

**Anti-pattern.** A candidate writes that "`GenesisPipeline` handles epoch transitions and key rotation."

**Doctrinal correction.** `GenesisPipeline` is the validator activation pipeline — it runs once, from application to ACTIVE, through six stage gates. `EpochRotation` is the periodic epoch boundary event that recurs throughout the validator's lifecycle. They are distinct subsystems in `KoreChain.Validators` with distinct evidence requirements, distinct commands, and distinct failure modes.

### 30.2 Treating `state_code=5` (STUCK) as a resolved state

**Anti-pattern.** A candidate writes that "the operation completed with STUCK status."

**Doctrinal correction.** `state_code=5` is not a completed state. It indicates a record that cannot transition without authorised intervention. A STUCK record requires immediate escalation to the Sovereign Auditor. No STUCK record is considered sovereign evidence of a completed operation.

### 30.3 Self-remediating a `DoubleSignGuard` detection

**Anti-pattern.** A candidate writes that "I reviewed the detection event and determined it was a false positive, so I cleared the flag manually."

**Doctrinal correction.** A practitioner does not clear `DoubleSignGuard` flags. The correct response is: immediate suspension of the attestation key via HSM revocation; `CASE_ELEVATED` in Sentinel; Sovereign Auditor notification within 30 minutes. Only the Sovereign Auditor, with `SovereignIntervention` clearance, may restore a suspended validator.

### 30.4 Submitting an evidence record without an `anchor_tx_id`

**Anti-pattern.** A candidate submits an evidence bundle with `anchor_tx_id=null` and writes "anchor is pending; bundle is complete."

**Doctrinal correction.** A bundle with `anchor_pending=true` is not complete. It is an in-progress record. The bundle is only sovereign evidence once `anchor_tx_id` is populated. If the anchor SLO is breached, the practitioner escalates — not closes the record.

### 30.5 Describing a regulatory anchor as optional guidance

**Anti-pattern.** A candidate writes "BIS PFMI provides best-practice guidance that we follow where practicable."

**Doctrinal correction.** BIS PFMI, MAS Notice PSN02, ISO/IEC 27035, SOC 2 Type II, and IOSCO Principles are binding obligations for the Kore Nation. They are not guidance; they are mandates. A practitioner who characterises them as optional will be placed below the pass threshold.

### 30.6 Conflating `CASE_OPEN` and `CASE_ELEVATED`

**Anti-pattern.** A candidate writes "I opened a CASE_ELEVATED for the missed anchor and continued operations."

**Doctrinal correction.** `CASE_OPEN` is the first-tier incident record, opened within 30 minutes of the triggering event. `CASE_ELEVATED` is the second-tier record, requiring Sovereign Auditor notification within 30 minutes of elevation. A missed anchor alone does not trigger `CASE_ELEVATED` unless it persists beyond 300 seconds or affects multiple validators. Using `CASE_ELEVATED` for first-tier events wastes escalation capacity and is an examination error.

### 30.7 Omitting the Bond of Honour from a scenario response

**Anti-pattern.** A candidate provides a technically correct escalation path but makes no reference to the Bond of Honour.

**Doctrinal correction.** At the Practitioner tier, every substantive response in a scenario or viva must close with a Bond-aware observation — confirming that the practitioner acted within their entitlement scope, escalated on time, and did not attempt independent remediation beyond their role obligations. A technically correct answer that omits the Bond is marked below distinction and may be marked below pass if the omission is systematic.

### 30.8 Naming a phantom subsystem

**Anti-pattern.** A candidate references `KoreChain.ValidatorSafety` as the governing module for `DoubleSignGuard`.

**Doctrinal correction.** `KoreChain.ValidatorSafety` does not exist in the sovereign codebase. `DoubleSignGuard` is housed in `KoreMesh (validator transport)`. Naming a phantom subsystem is an immediate below-pass indicator in the marking scheme.

## 31. Examination Day Checklist

On the day of the examination sitting, the candidate should confirm the following before entering the examination room.

1. Identity documents and Academy credential card are available for the invigilator.
2. All mandatory evidence artefacts (§12.1) have been submitted to the Academy Corridor before the examination opens.
3. The pre-examination self-assessment (§18) was completed in writing within 48 hours of the sitting.
4. The candidate can state all seven sovereign pillars from memory, in order.
5. The candidate can state all five regulatory anchors and their primary obligations.
6. The candidate can state the `state_code` enum values (REJECTED=0, ACCEPTED=1, CANCELLED=3, STUCK=5) without reference.
7. The candidate can trace the genesis pipeline stage-gate table (§14) from Stage 0 to ACTIVE.
8. The candidate can describe the daily health check (§6.1) in five steps from memory.
9. The candidate can describe the SLO breach response ladder (§6.5) with all five tiers.
10. The candidate understands that the Bond of Honour applies throughout the examination and that fabrication of subsystem names, commands, or regulatory anchors is a Bond breach.

*— End of handbook, KN-P-DLT-VO, KN-CM-DLT-VO-P-001, version 1.0 —*

## 32. Document Authority and Version History

| Version | Date | Author | Change summary |
|---|---|---|---|
| 1.0 | 2025-Q2 | Kore Nation Academy Faculty | Initial sovereign release; all 31 sections; 1400+ lines; KN-CM-DLT-VO-P-001 |

This document is authored under the authority of the Kore Nation Academy Board of Examiners. It is approved for use in the `KN-P-DLT-VO` credential programme as the primary student textbook. Any modification requires a signed change record from the Faculty Lead and Board approval before the next examination cohort.

Candidates are advised that the handbook reflects the production codebase and sovereign doctrine at the time of the version date. Doctrine that has been superseded by a Board resolution since the version date will be notified to the cohort by the Faculty Lead via the Academy Corridor. No doctrinal update takes effect in an examination until a revised handbook version has been formally approved and circulated.

The handbook is retained as a sovereign evidence artefact under the seven-year minimum retention policy. Examination cohorts retain their version for the duration of their credential lifecycle and any re-attestation periods.

**Regulatory notices.**

- This handbook does not constitute legal or regulatory advice.
- Practitioners operating in jurisdictions additional to those named in §10 are responsible for identifying and satisfying additional local obligations.
- The Kore Nation Academy does not warrant that satisfying this credential satisfies any external certification or regulatory licensing requirement.
- Any question regarding regulatory obligations in a specific jurisdiction should be referred to the Sovereign Auditor and the Kore Nation legal desk.

*— Kore Nation Academy, Kore Nation sovereign estate —*

---

### Appendix A — Sovereign SLO Quick Reference

| SLO parameter | Value | Governing section |
|---|---|---|
| Write anchor SLO | 90 seconds | §3.1, §6.1 |
| Batch compaction anchor SLO | 300 seconds | §3.1, §9 |
| Block-signing availability SLO (per epoch) | 99.95% | §5.14, §6.5 |
| `CASE_OPEN` opening deadline | Within 30 minutes of triggering event | §7.3, §8 |
| Sovereign Auditor notification deadline | Within 30 minutes of `CASE_ELEVATED` | §8 |
| `SlashingLedger` contact notification | Within 2 hours of `state_code=1` | §5.5, §8 |
| Dossier update (change of legal entity record) | Within 5 working days | §7.2 |
| Evidence archive submission deadline | Within 24 hours of generating event | §6.6, §8 |
| Epoch rotation pre-checklist completion | Before T-24 hours | §13.1 |
| HSM key ceremony completion | Before T-12 hours | §13.1, §8 |
| KoreChain anchor cadence | Every 15 minutes (maximum) | §3.1 |
| Evidence retention (standard) | 7 years | §16 |
| Evidence retention (`SlashingLedger` Tier 4–5) | 10 years | §16 |

*End of appendix.*
