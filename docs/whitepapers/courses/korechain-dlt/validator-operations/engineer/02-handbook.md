# KoreChain-DLT — Validator Operations — Engineer (KN-E-DLT-VO) — Student Handbook

## 1. Abstract

This student handbook is the sovereign institutional textbook for the KoreChain-DLT Validator Operations Engineer credential (`KN-E-DLT-VO`). It is authored from the production codebase and sovereign operating doctrine of the Kore Nation. The handbook carries candidates from prerequisite literacy to doctrinal and practical competence at the Engineer tier.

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

The track is one of the five KoreChain-DLT tracks in the KoreChain-DLT programme. Each track has its own credential ladder (`associate`, `practitioner`, `engineer`, `architect`, `sovereign-auditor`); the Engineer tier is one step in that ladder.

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

The Engineer tier requires familiarity with all anchors; higher tiers require the ability to defend compliance posture in writing or viva. No operation on this corridor is exempt from the regulatory framework.

## 4. Module Deep-Dives

### 4.1 KoreChain.Validators

#### 4.1.1 Purpose and charter

`KoreChain.Validators` is the sovereign control surface within the Validator Operations track responsible for validator activation pipeline with cryptographic stage gates.  Its charter is to make `GenesisPipeline` and related corridor evidence attributable, reviewable, and governable within the posture:

> "Genesis pipeline — stage-gated validator activation."

Every production action on `KoreChain.Validators` is LICK-signed, timestamped, and anchored on KoreChain within the sovereign evidence SLO (90 seconds for write operations; 300 seconds for batch compactions). No operation completes without an anchor reference except under a documented sovereign compaction-lag waiver.

#### 4.1.2 Subsystems and named components

- **GenesisPipeline service surface.** Validator activation pipeline with cryptographic stage gates.
- **EpochRotation service surface.** Periodic epoch boundary with validator set commitment.
- **SafetyLivenessPair service surface.** Invariant pair observed on every block proposal.
- **ConsensusReplay service surface.** Deterministic replay tool for post-incident forensics.
- **FinalityCertificate service surface.** Quorum-signed finality artefact for external consumers.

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

#### 4.1.4 Sovereign API surfaces

- `GET /v1/validator-operations/korechain_validators/status`
- `GET /v1/validator-operations/korechain_validators/evidence/{id}`
- `POST /v1/validator-operations/korechain_validators/review`
- `POST /v1/validator-operations/korechain_validators/attest`
- `POST /v1/validator-operations/korechain_validators/anchor`

All endpoints require a valid LICK-signed `Authorization` header and an `X-Kore-Corridor` header matching the caller's entitlement scope. Requests lacking either header are refused with HTTP 401 and a Sentinel `CASE_OPEN`.

#### 4.1.5 `EpochRotation` in context

`EpochRotation` represents: *Periodic epoch boundary with validator set commitment.*

Within `KoreChain.Validators`, `EpochRotation` makes the track's evidence and control surfaces reviewable during a Board or regulator inspection. At the Engineer tier, candidates must be able to:

1. Locate a `EpochRotation` record in the sovereign audit trail within three minutes of a panel request.
2. Explain which doctrinal pillar the record satisfies.
3. Defend the evidence provenance without reference to a colleague or external notes.

#### 4.1.6 `SafetyLivenessPair` as governance surface

`SafetyLivenessPair` represents: *Invariant pair observed on every block proposal.*

At the Engineer tier the candidate recognises `SafetyLivenessPair` when it appears in a viva scenario and can describe its relationship to the broader Validator Operations governance surface, including the naming of the relevant module, the state code, and the doctrinal pillar.


### 4.2 KoreChain

#### 4.2.1 Purpose and charter

`KoreChain` is the sovereign control surface within the Validator Operations track responsible for root/Epoch/Operational key tree with HSM custody.  Its charter is to make `ValidatorKeyHierarchy` and related corridor evidence attributable, reviewable, and governable within the posture:

> "BFT quorum maths and threshold-signature operation."

Every production action on `KoreChain` is LICK-signed, timestamped, and anchored on KoreChain within the sovereign evidence SLO (90 seconds for write operations; 300 seconds for batch compactions). No operation completes without an anchor reference except under a documented sovereign compaction-lag waiver.

#### 4.2.2 Subsystems and named components

- **ValidatorKeyHierarchy service surface.** Root/Epoch/Operational key tree with HSM custody.
- **SlashingLedger service surface.** Forfeiture record for validator misbehaviour.
- **ValidatorDossier service surface.** Canonical dossier covering legal entity, custody, insurance.
- **CheckpointManifest service surface.** Committed checkpoint block enforced every N epochs.
- **ValidatorUptimeSLO service surface.** 99.95 % block-signing availability SLO per epoch.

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

- `GET /v1/validator-operations/korechain/status`
- `GET /v1/validator-operations/korechain/evidence/{id}`
- `POST /v1/validator-operations/korechain/review`
- `POST /v1/validator-operations/korechain/attest`
- `POST /v1/validator-operations/korechain/anchor`

All endpoints require a valid LICK-signed `Authorization` header and an `X-Kore-Corridor` header matching the caller's entitlement scope. Requests lacking either header are refused with HTTP 401 and a Sentinel `CASE_OPEN`.

#### 4.2.5 `SlashingLedger` in context

`SlashingLedger` represents: *Forfeiture record for validator misbehaviour.*

Within `KoreChain`, `SlashingLedger` makes the track's evidence and control surfaces reviewable during a Board or regulator inspection. At the Engineer tier, candidates must be able to:

1. Locate a `SlashingLedger` record in the sovereign audit trail within three minutes of a panel request.
2. Explain which doctrinal pillar the record satisfies.
3. Defend the evidence provenance without reference to a colleague or external notes.

#### 4.2.6 `ValidatorDossier` as governance surface

`ValidatorDossier` represents: *Canonical dossier covering legal entity, custody, insurance.*

At the Engineer tier the candidate recognises `ValidatorDossier` when it appears in a viva scenario and can describe its relationship to the broader Validator Operations governance surface, including the naming of the relevant module, the state code, and the doctrinal pillar.


### 4.3 KoreMesh (validator transport)

#### 4.3.1 Purpose and charter

`KoreMesh (validator transport)` is the sovereign control surface within the Validator Operations track responsible for ⌈2N/3⌉+1 threshold signature rule enforced per epoch.  Its charter is to make `BFTQuorum` and related corridor evidence attributable, reviewable, and governable within the posture:

> "Epoch rotation and key hygiene."

Every production action on `KoreMesh (validator transport)` is LICK-signed, timestamped, and anchored on KoreChain within the sovereign evidence SLO (90 seconds for write operations; 300 seconds for batch compactions). No operation completes without an anchor reference except under a documented sovereign compaction-lag waiver.

#### 4.3.2 Subsystems and named components

- **BFTQuorum service surface.** ⌈2N/3⌉+1 threshold signature rule enforced per epoch.
- **DoubleSignGuard service surface.** Detector preventing double-signing across forks.
- **AttestationGossip service surface.** Peer gossip channel carrying attestations across mesh.
- **BondSlashSchedule service surface.** Economic penalty schedule tied to offence severity.
- **EpochRetroAttestation service surface.** End-of-epoch retrospective attestation of duties performed.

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

- `GET /v1/validator-operations/koremesh_validator_transport/status`
- `GET /v1/validator-operations/koremesh_validator_transport/evidence/{id}`
- `POST /v1/validator-operations/koremesh_validator_transport/review`
- `POST /v1/validator-operations/koremesh_validator_transport/attest`
- `POST /v1/validator-operations/koremesh_validator_transport/anchor`

All endpoints require a valid LICK-signed `Authorization` header and an `X-Kore-Corridor` header matching the caller's entitlement scope. Requests lacking either header are refused with HTTP 401 and a Sentinel `CASE_OPEN`.

#### 4.3.5 `DoubleSignGuard` in context

`DoubleSignGuard` represents: *Detector preventing double-signing across forks.*

Within `KoreMesh (validator transport)`, `DoubleSignGuard` makes the track's evidence and control surfaces reviewable during a Board or regulator inspection. At the Engineer tier, candidates must be able to:

1. Locate a `DoubleSignGuard` record in the sovereign audit trail within three minutes of a panel request.
2. Explain which doctrinal pillar the record satisfies.
3. Defend the evidence provenance without reference to a colleague or external notes.

#### 4.3.6 `AttestationGossip` as governance surface

`AttestationGossip` represents: *Peer gossip channel carrying attestations across mesh.*

At the Engineer tier the candidate recognises `AttestationGossip` when it appears in a viva scenario and can describe its relationship to the broader Validator Operations governance surface, including the naming of the relevant module, the state code, and the doctrinal pillar.



## 5. Concept Dictionary

### 5.1 `GenesisPipeline`

**Definition.** Validator activation pipeline with cryptographic stage gates.

**Doctrinal anchor.** `GenesisPipeline` satisfies the pillar *'Genesis pipeline — stage-gated validator activation.'*.  At the Engineer tier the candidate analyses the sovereign meaning of this concept, locates it in `KoreChain.Validators`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `GenesisPipeline` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `GenesisPipeline` with `EpochRotation` because both appear in `KoreChain.Validators`. They are distinct: `GenesisPipeline` is validator activation pipeline with cryptographic stage gates while `EpochRotation` is periodic epoch boundary with validator set commitment..


### 5.2 `ValidatorKeyHierarchy`

**Definition.** Root/Epoch/Operational key tree with HSM custody.

**Doctrinal anchor.** `ValidatorKeyHierarchy` satisfies the pillar *'BFT quorum maths and threshold-signature operation.'*.  At the Engineer tier the candidate analyses the sovereign meaning of this concept, locates it in `KoreChain`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `ValidatorKeyHierarchy` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `ValidatorKeyHierarchy` with `SlashingLedger` because both appear in `KoreChain`. They are distinct: `ValidatorKeyHierarchy` is root/Epoch/Operational key tree with HSM custody while `SlashingLedger` is forfeiture record for validator misbehaviour..


### 5.3 `BFTQuorum`

**Definition.** ⌈2N/3⌉+1 threshold signature rule enforced per epoch.

**Doctrinal anchor.** `BFTQuorum` satisfies the pillar *'Epoch rotation and key hygiene.'*.  At the Engineer tier the candidate analyses the sovereign meaning of this concept, locates it in `KoreMesh (validator transport)`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `BFTQuorum` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `BFTQuorum` with `DoubleSignGuard` because both appear in `KoreMesh (validator transport)`. They are distinct: `BFTQuorum` is ⌈2N/3⌉+1 threshold signature rule enforced per epoch while `DoubleSignGuard` is detector preventing double-signing across forks..


### 5.4 `EpochRotation`

**Definition.** Periodic epoch boundary with validator set commitment.

**Doctrinal anchor.** `EpochRotation` satisfies the pillar *'Slashing conditions and forfeiture ledger.'*.  At the Engineer tier the candidate analyses the sovereign meaning of this concept, locates it in `KoreChain.Validators`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `EpochRotation` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `EpochRotation` with `SafetyLivenessPair` because both appear in `KoreChain.Validators`. They are distinct: `EpochRotation` is periodic epoch boundary with validator set commitment while `SafetyLivenessPair` is invariant pair observed on every block proposal..


### 5.5 `SlashingLedger`

**Definition.** Forfeiture record for validator misbehaviour.

**Doctrinal anchor.** `SlashingLedger` satisfies the pillar *'Validator observability — DriftScore, QuestLedger.'*.  At the Engineer tier the candidate analyses the sovereign meaning of this concept, locates it in `KoreChain`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `SlashingLedger` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `SlashingLedger` with `ValidatorDossier` because both appear in `KoreChain`. They are distinct: `SlashingLedger` is forfeiture record for validator misbehaviour while `ValidatorDossier` is canonical dossier covering legal entity, custody, insurance..


### 5.6 `DoubleSignGuard`

**Definition.** Detector preventing double-signing across forks.

**Doctrinal anchor.** `DoubleSignGuard` satisfies the pillar *'Disaster recovery with deterministic replay.'*.  At the Engineer tier the candidate analyses the sovereign meaning of this concept, locates it in `KoreMesh (validator transport)`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `DoubleSignGuard` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `DoubleSignGuard` with `AttestationGossip` because both appear in `KoreMesh (validator transport)`. They are distinct: `DoubleSignGuard` is detector preventing double-signing across forks while `AttestationGossip` is peer gossip channel carrying attestations across mesh..


### 5.7 `SafetyLivenessPair`

**Definition.** Invariant pair observed on every block proposal.

**Doctrinal anchor.** `SafetyLivenessPair` satisfies the pillar *'Genesis pipeline — stage-gated validator activation.'*.  At the Engineer tier the candidate analyses the sovereign meaning of this concept, locates it in `KoreChain.Validators`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `SafetyLivenessPair` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `SafetyLivenessPair` with `ConsensusReplay` because both appear in `KoreChain.Validators`. They are distinct: `SafetyLivenessPair` is invariant pair observed on every block proposal while `ConsensusReplay` is deterministic replay tool for post-incident forensics..


### 5.8 `ValidatorDossier`

**Definition.** Canonical dossier covering legal entity, custody, insurance.

**Doctrinal anchor.** `ValidatorDossier` satisfies the pillar *'BFT quorum maths and threshold-signature operation.'*.  At the Engineer tier the candidate analyses the sovereign meaning of this concept, locates it in `KoreChain`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `ValidatorDossier` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `ValidatorDossier` with `CheckpointManifest` because both appear in `KoreChain`. They are distinct: `ValidatorDossier` is canonical dossier covering legal entity, custody, insurance while `CheckpointManifest` is committed checkpoint block enforced every N epochs..


### 5.9 `AttestationGossip`

**Definition.** Peer gossip channel carrying attestations across mesh.

**Doctrinal anchor.** `AttestationGossip` satisfies the pillar *'Epoch rotation and key hygiene.'*.  At the Engineer tier the candidate analyses the sovereign meaning of this concept, locates it in `KoreMesh (validator transport)`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `AttestationGossip` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `AttestationGossip` with `BondSlashSchedule` because both appear in `KoreMesh (validator transport)`. They are distinct: `AttestationGossip` is peer gossip channel carrying attestations across mesh while `BondSlashSchedule` is economic penalty schedule tied to offence severity..


### 5.10 `ConsensusReplay`

**Definition.** Deterministic replay tool for post-incident forensics.

**Doctrinal anchor.** `ConsensusReplay` satisfies the pillar *'Slashing conditions and forfeiture ledger.'*.  At the Engineer tier the candidate analyses the sovereign meaning of this concept, locates it in `KoreChain.Validators`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `ConsensusReplay` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `ConsensusReplay` with `FinalityCertificate` because both appear in `KoreChain.Validators`. They are distinct: `ConsensusReplay` is deterministic replay tool for post-incident forensics while `FinalityCertificate` is quorum-signed finality artefact for external consumers..


### 5.11 `CheckpointManifest`

**Definition.** Committed checkpoint block enforced every N epochs.

**Doctrinal anchor.** `CheckpointManifest` satisfies the pillar *'Validator observability — DriftScore, QuestLedger.'*.  At the Engineer tier the candidate analyses the sovereign meaning of this concept, locates it in `KoreChain`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `CheckpointManifest` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `CheckpointManifest` with `ValidatorUptimeSLO` because both appear in `KoreChain`. They are distinct: `CheckpointManifest` is committed checkpoint block enforced every N epochs while `ValidatorUptimeSLO` is 99.95 % block-signing availability SLO per epoch..


### 5.12 `BondSlashSchedule`

**Definition.** Economic penalty schedule tied to offence severity.

**Doctrinal anchor.** `BondSlashSchedule` satisfies the pillar *'Disaster recovery with deterministic replay.'*.  At the Engineer tier the candidate analyses the sovereign meaning of this concept, locates it in `KoreMesh (validator transport)`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `BondSlashSchedule` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `BondSlashSchedule` with `EpochRetroAttestation` because both appear in `KoreMesh (validator transport)`. They are distinct: `BondSlashSchedule` is economic penalty schedule tied to offence severity while `EpochRetroAttestation` is end-of-epoch retrospective attestation of duties performed..



## 6. Regulatory Framework

### 6.1 BIS Principles for Financial Market Infrastructures

The Kore Nation is obligated under *BIS Principles for Financial Market Infrastructures* to maintain sovereign evidence of every operation performed within the Validator Operations corridor. At the Engineer tier, candidates must know which operations require evidence under this standard, what form that evidence must take, and how long it must be retained.

The practical implication for `KoreChain.Validators` operators is that every state transition must produce a signed record satisfying this anchor's requirements before it is considered sovereign evidence. A record with `anchor_pending=true` beyond the SLO triggers automatic escalation to `CASE_ELEVATED`.


### 6.2 MAS Notice PSN02 (PT & DPT operators)

The Kore Nation is obligated under *MAS Notice PSN02 (PT & DPT operators)* to maintain sovereign evidence of every operation performed within the Validator Operations corridor. At the Engineer tier, candidates must know which operations require evidence under this standard, what form that evidence must take, and how long it must be retained.

The practical implication for `KoreChain` operators is that every state transition must produce a signed record satisfying this anchor's requirements before it is considered sovereign evidence. A record with `anchor_pending=true` beyond the SLO triggers automatic escalation to `CASE_ELEVATED`.


### 6.3 ISO/IEC 27035 (Incident management)

The Kore Nation is obligated under *ISO/IEC 27035 (Incident management)* to maintain sovereign evidence of every operation performed within the Validator Operations corridor. At the Engineer tier, candidates must know which operations require evidence under this standard, what form that evidence must take, and how long it must be retained.

The practical implication for `KoreMesh (validator transport)` operators is that every state transition must produce a signed record satisfying this anchor's requirements before it is considered sovereign evidence. A record with `anchor_pending=true` beyond the SLO triggers automatic escalation to `CASE_ELEVATED`.


### 6.4 SOC 2 Type II

The Kore Nation is obligated under *SOC 2 Type II* to maintain sovereign evidence of every operation performed within the Validator Operations corridor. At the Engineer tier, candidates must know which operations require evidence under this standard, what form that evidence must take, and how long it must be retained.

The practical implication for `KoreChain.Validators` operators is that every state transition must produce a signed record satisfying this anchor's requirements before it is considered sovereign evidence. A record with `anchor_pending=true` beyond the SLO triggers automatic escalation to `CASE_ELEVATED`.


### 6.5 IOSCO Principles for the oversight of ETN/ETP markets

The Kore Nation is obligated under *IOSCO Principles for the oversight of ETN/ETP markets* to maintain sovereign evidence of every operation performed within the Validator Operations corridor. At the Engineer tier, candidates must know which operations require evidence under this standard, what form that evidence must take, and how long it must be retained.

The practical implication for `KoreChain` operators is that every state transition must produce a signed record satisfying this anchor's requirements before it is considered sovereign evidence. A record with `anchor_pending=true` beyond the SLO triggers automatic escalation to `CASE_ELEVATED`.



## 7. Worked Exemplars

### 7.1 Normal-path exemplar

**Scenario.** A candidate submits a signed envelope to `KoreChain.Validators` requesting a `GenesisPipeline` operation within corridor `corridor:sandbox:validator-operations-e`.

**Observed path.**

1. Gateway validates the LICK signature; routes to `KoreChain.Validators`.
2. `KoreChain.Validators` validates the corridor entitlement against the persona handle.
3. The operation is accepted; a `GenesisPipeline` record is written with `state_code=1`.
4. A KoreChain anchor is submitted; `anchor_tx_id` is populated within 90 seconds.
5. The caller receives HTTP 201 with the record identifier and anchor reference.

**Doctrinal note.** `GenesisPipeline` (validator activation pipeline with cryptographic stage gates.) produces an evidence record that survives Board, regulator, and sovereign-auditor scrutiny. If step 4 times out, the record remains at `state_code=1` with `anchor_pending=true` until the compaction job resolves it.

---

### 7.2 Failure-mode exemplar

**Scenario.** A candidate submits a `ValidatorKeyHierarchy` envelope to `KoreChain.Validators` but the corridor is not whitelisted for the persona.

**Observed path.**

1. Gateway validates the LICK signature (passes).
2. `KoreChain.Validators` validates corridor entitlement — fails; reason `corridor_not_whitelisted`.
3. HTTP 403 returned with reason body.
4. Sentinel opens `CASE_OPEN` on the persona.
5. The attempt is logged with `state_code=0` (REJECTED); no record written.

**Doctrinal note.** `ValidatorKeyHierarchy` (root/Epoch/Operational key tree with HSM custody.) must never transit on an unapproved corridor. The fail-closed posture means the operation is refused, not deferred.

---

### 7.3 Recovery exemplar

**Scenario.** A `BFTQuorum` record has been written but the KoreChain anchor transaction timed out after 300 seconds.

**Observed path.**

1. `KoreMesh (validator transport)` detects `anchor_pending=true` on the record during compaction.
2. The compaction job re-submits the anchor payload.
3. On success, `anchor_tx_id` is populated and `anchor_pending` cleared.
4. The compaction event is recorded in the audit log.
5. If re-submission fails three times, the record enters `anchor_failed` state; Sentinel opens `CASE_ELEVATED` for human review.

**Doctrinal note.** `BFTQuorum` (⌈2N/3⌉+1 threshold signature rule enforced per epoch.) must always reach an anchored state before it is considered sovereign evidence. A `anchor_failed` record is not acceptable as evidence until resolved by a Sovereign Auditor.

---

### 7.4 Cross-module interaction exemplar

**Scenario.** An operation requires `GenesisPipeline` in `KoreChain.Validators` and `ValidatorKeyHierarchy` in `KoreChain` to complete atomically. `KoreChain.Validators` succeeds; `KoreMesh (validator transport)` fails.

**Observed path.**

1. `KoreChain.Validators` writes the `GenesisPipeline` record with `state_code=1`.
2. `KoreMesh (validator transport)` rejects the `ValidatorKeyHierarchy` operation with `reason=validation_gap`.
3. The composite operation enters `state_code=5` (STUCK).
4. A Sovereign Auditor is notified via `CASE_ELEVATED`.
5. The Auditor reviews both records, confirms the `KoreChain.Validators` operation is valid, and manually invokes the `SovereignIntervention` recovery path to unwind the stuck state.
6. Both records are updated to `state_code=3` (CANCELLED) with the Auditor's persona reference and the intervention anchor on KoreChain.

**Doctrinal note.** Cross-module atomicity is a sovereign obligation. A partially-completed operation is never acceptable as a completed operation, even if one leg was successful.


## 8. Assessment Architecture

| Surface | Weight | Notes |
|---|---:|---|
| Written examination | 35% | Closed-book sovereign written paper |
| Laboratory corridor assessment | 45% | Corridor, case, or workshop evaluation |
| Viva / case defence | 20% | Oral defence anchored to evidence and doctrine |

- Pass threshold: **70%** aggregate.
- Distinction threshold: **85%** aggregate.
- All mandatory evidence artefacts must be submitted before marking is finalised.
- Appeals: Academy Registrar within 10 working days of result issue.

### 8.1 Mandatory evidence artefacts

The following artefacts are mandatory before marking is finalised:

1. Signed extracts demonstrating `GenesisPipeline` and `ValidatorKeyHierarchy` handling.
2. Operational notes tied to `KoreChain.Validators` and `KoreMesh (validator transport)`.
3. A reviewed evidence bundle showing `BFTQuorum` and `EpochRotation` in context.
4. An attributable case note or runbook reference using `SlashingLedger` correctly.
5. Viva notes, rubric sheets, and any countersignatures required by the Board.

### 8.2 Re-attestation cadence

Holders complete abbreviated annual re-attestation and full renewal at month 24. Re-attestation requires: role history, recent evidence samples, no unresolved Honour breach, and confirmation the holder can still interpret the track's named subsystem and evidence surfaces without doctrinal drift. A holder who cannot pass re-attestation must surrender the credential and re-sit the full programme.


## 9. Closing Statement

The Validator Operations Engineer credential establishes the sovereign floor for correct handling of the track's real subsystems, regulatory anchors, and evidence surfaces. The holder is examined on attributable understanding — not on decorative familiarity — and is expected to preserve that standard in every corridor act for the lifetime of the credential.

The candidate who holds this credential has demonstrated, under sovereign examination conditions, understanding of `GenesisPipeline`, `ValidatorKeyHierarchy`, `BFTQuorum`, and the full track doctrine as described in this handbook. That understanding is the credential.

---

## 10. Concept-to-Pillar Knowledge Matrix

At the Engineer tier, every named concept must be mapped to its module, sovereign pillar, regulatory anchor, and the evidence record it produces. The engineer is accountable for the integrity of that evidence under SOC 2 Type II and ISO/IEC 27035 in production.

| Concept | Module | Sovereign Pillar | Primary Regulatory Anchor | Evidence record produced |
|---|---|---|---|---|
| `GenesisPipeline` | KoreChain.Validators | Genesis pipeline — stage-gated validator activation | BIS PFMI | Activation record; `anchor_tx_id` |
| `ValidatorKeyHierarchy` | KoreChain.Validators | Epoch rotation and key hygiene | MAS Notice PSN02 | Key-commitment record per tier |
| `BFTQuorum` | KoreChain.Validators | BFT quorum maths and threshold-signature operation | BIS PFMI | Threshold-signature record per block |
| `EpochRotation` | KoreChain.Validators | Epoch rotation and key hygiene | MAS Notice PSN02 | Epoch-boundary record; validator set hash |
| `SlashingLedger` | KoreChain.Validators | Slashing conditions and forfeiture ledger | ISO/IEC 27035 | Forfeiture record; `CASE_ELEVATED` |
| `DoubleSignGuard` | KoreChain.Validators | Slashing conditions and forfeiture ledger | BIS PFMI | Detection event; `CASE_OPEN` |
| `SafetyLivenessPair` | KoreChain | BFT quorum maths and threshold-signature operation | BIS PFMI | Invariant-check log per block |
| `ValidatorDossier` | KoreChain | Evidence must survive Board, regulator, and sovereign-auditor scrutiny | MAS Notice PSN02 | Legal-entity record; operational notes |
| `AttestationGossip` | KoreMesh (validator transport) | BFT quorum maths and threshold-signature operation | SOC 2 Type II | Gossip propagation log |
| `ConsensusReplay` | KoreChain | Disaster recovery with deterministic replay | ISO/IEC 27035 | Replay activation log; replay result |
| `CheckpointManifest` | KoreChain | Disaster recovery with deterministic replay | SOC 2 Type II | Checkpoint record per epoch |
| `BondSlashSchedule` | KoreChain.Validators | Slashing conditions and forfeiture ledger | BIS PFMI | Slash schedule manifest |
| `FinalityCertificate` | KoreChain | Evidence must survive Board, regulator, and sovereign-auditor scrutiny | IOSCO Principles | Finality certificate per block |
| `ValidatorUptimeSLO` | KoreChain.Validators | Validator observability — DriftScore, QuestLedger | SOC 2 Type II | SLO compliance record per epoch |
| `EpochRetroAttestation` | KoreChain.Validators | Epoch rotation and key hygiene | ISO/IEC 27035 | Retroactive attestation record |

Engineers who cannot reproduce the "Evidence record produced" column have not reached the Engineer tier.


## 11. Evidence Retention and Integrity Reference

At the Engineer tier, evidence retention is an active engineering obligation — the engineer designs, implements, and verifies the retention pipeline. The following table is the engineer's reference.

| Evidence class | Minimum retention | Governing anchor | Integrity requirement | Extension trigger |
|---|---|---|---|---|
| `GenesisPipeline` activation record | 2555 days (7 years) | MAS Notice PSN02 | LICK-signed at or above HMAC-SHA256 floor | Slashing investigation: +1825 days |
| `ValidatorKeyHierarchy` key-rotation event | 2555 days (7 years) | MAS Notice PSN02 | HSM attestation record co-located | HSM audit: +1825 days |
| `BFTQuorum` threshold-signature record | 2555 days (7 years) | BIS PFMI | Aggregate signature verifiable against validator set | Finality dispute: +1825 days |
| `EpochRotation` epoch-boundary record | 2555 days (7 years) | MAS Notice PSN02 | Validator set hash matches KoreChain state | Regulatory inquiry: +1825 days |
| `SlashingLedger` forfeiture record | 3650 days (10 years) | ISO/IEC 27035 | Signed by Sovereign Auditor on close | Criminal referral: no expiry |
| `DoubleSignGuard` detection event | 3650 days (10 years) | ISO/IEC 27035 | Detection evidence co-located | Criminal referral: no expiry |
| `FinalityCertificate` issue record | 2555 days (7 years) | IOSCO Principles | Certificate hash matches KoreChain anchor | Market dispute: +1825 days |
| `ValidatorDossier` legal-entity record | 2555 days (7 years) | MAS Notice PSN02 | Legal-entity reference verifiable | Regulatory inquiry: +1825 days |
| `ConsensusReplay` DR activation log | 2555 days (7 years) | ISO/IEC 27035 | Pre-authorisation record co-located | Incident inquiry: +1825 days |
| Sentinel `CASE_ELEVATED` record | 2555 days (7 years) | ISO/IEC 27035 | Signed by Sovereign Auditor on resolution | Board escalation: no expiry |

An engineer who builds a retention pipeline that fails any of the integrity requirements in the third column has produced a non-compliant pipeline. The pipeline is verified annually by the Sovereign Auditor.


## 12. Epoch Rotation Engineering Reference

At the Engineer tier, epoch rotation is not merely an operational drill — it is an engineering specification. The engineer owns the rotation pipeline, the HSM integration, and the `EpochRetroAttestation` fallback path.

### 12.1 Rotation pipeline architecture

The epoch rotation pipeline has four engineering components:

1. **Key ceremony automation.** HSM key generation for epoch N+1 must be fully automated with a cryptographic gate: the new epoch key is not released to the validator node until the key-commitment record achieves `state_code=1` on KoreChain.Validators.
2. **Boundary detection.** The validator node must detect the epoch boundary block height deterministically from the KoreChain block feed — not from a timer. Off-by-one errors in boundary detection produce missed attestations and `EpochRetroAttestation` obligations.
3. **Attestation injection.** The first attestation in epoch N+1 must be injected within one block slot of the boundary using the epoch N+1 key. An attestation using the expired epoch N key is rejected and triggers a `DoubleSignGuard` false positive if the validator continues to use the old key.
4. **Retroattestation fallback.** If the boundary attestation is missed, the `EpochRetroAttestation` record must be generated within 12 hours and anchored on KoreChain within 90 seconds.

### 12.2 Pre-rotation checklist (engineer edition)

Forty-eight hours before epoch boundary:

1. Confirm HSM firmware version is within the approved version range in the `ValidatorKeyHierarchy` policy.
2. Confirm the epoch N+1 key slot is unoccupied in the HSM.
3. Run the key ceremony dry-run in the sandbox corridor and verify the commitment record.
4. Confirm `DoubleSignGuard` is reporting clean for the last 5000 blocks.
5. Confirm `ValidatorUptimeSLO` for all validators is above 99.5% for the last seven days.
6. Alert the on-call Sovereign Auditor and confirm the rotation is scheduled.

### 12.3 Post-rotation engineering verification

Within 30 minutes of the epoch boundary:

```
# Verify epoch rotation record
korenet-cli validator epoch verify --epoch <N> --check-state ACCEPTED

# Verify new epoch key commitment
korenet-cli validator key verify --epoch <N+1> --check-anchor populated

# Verify first attestation in new epoch
korenet-cli validator attestation verify --epoch <N+1> --block <boundary+1>

# Verify BFTQuorum for first block of new epoch
korenet-cli validator quorum verify --epoch <N+1> --block <boundary+1>

# Verify no EpochRetroAttestation is outstanding
korenet-cli validator retro-attest status --epoch <N+1>
```

Each command output must be preserved in the `ValidatorDossier` operational note for the epoch rotation.


## 13. Genesis Pipeline Engineering Reference

At the Engineer tier, the genesis pipeline is an engineering surface — the engineer implements and maintains the stage-gate automation, the HSM integration, and the recovery path for stuck activations.

### 13.1 Stage-gate automation

Each stage gate in the genesis pipeline is a state-machine transition. The engineer implements the transition logic in the KoreChain.Validators service surface.

| Stage | Trigger event | Automation component | Failure recovery |
|---|---|---|---|
| 0 → 1 | `ValidatorDossier` submitted | Gateway LICK-signature validator | Re-submission with corrected LICK level |
| 1 → 2 | Identity record verified | Academy Registrar API callback | Manual Registrar re-verification |
| 2 → 3 | HSM attestation produced | HSM attestation API integration | HSM re-commissioning |
| 3 → 4 | Key commitment confirmed | KoreChain.Validators key-commitment handler | Key ceremony re-run in sandbox |
| 4 → 5 | Quorum inclusion confirmed | BFTQuorum manifest updater | Quorum re-verification; `SovereignIntervention` |
| 5 | Activation anchor confirmed | KoreChain anchor pipeline | `SovereignIntervention` if anchor times out |

A stage that fails three times must be escalated to `CASE_ELEVATED` in Sentinel. The engineer must not attempt a fourth automation retry without `SovereignIntervention` clearance.

### 13.2 State machine reference

| State | `state_code` | Meaning | Next valid state(s) |
|---|---|---|---|
| SUBMITTED | 1 | Application accepted; awaiting identity verification | IDENTITY_VERIFIED or REJECTED (0) |
| IDENTITY_VERIFIED | 1 | Identity confirmed; awaiting HSM commissioning | HSM_READY or STUCK (5) |
| HSM_READY | 1 | HSM slot allocated; awaiting epoch key generation | KEY_COMMITTED or STUCK (5) |
| KEY_COMMITTED | 1 | Epoch key committed; awaiting quorum inclusion | QUORUM_INCLUDED or REJECTED (0) |
| QUORUM_INCLUDED | 1 | Validator in BFTQuorum; awaiting activation anchor | ACTIVE or STUCK (5) |
| ACTIVE | 1 | Fully activated; bound by all seven pillars | SUSPENDED (via SlashingLedger) |
| REJECTED | 0 | Application or stage-gate rejection; terminal | None |
| STUCK | 5 | Automation failure; `SovereignIntervention` required | Any valid next state (post-intervention) |


## 14. Worked Engineering Exemplar — SlashingLedger Investigation

This exemplar walks through a full engineering response to a `DoubleSignGuard` detection event.

### 14.1 Alert receipt

At block height 88500, `DoubleSignGuard` detects that validator node `V-007` signed two conflicting blocks at the same height. Sentinel opens `CASE_OPEN` for `V-007` within 60 seconds.

### 14.2 Immediate response

The engineer on call:
1. Receives the Sentinel alert and acknowledges within 5 minutes.
2. Executes the HSM emergency revocation for `V-007`'s operational key:
```
korenet-cli validator key revoke --validator V-007 --emergency
```
3. Confirms the revocation with a key-revocation record on KoreChain.Validators (`state_code=1`, `anchor_tx_id` populated within 90 seconds).
4. Opens a sovereign incident record and notifies the on-call Sovereign Auditor within 30 minutes.

### 14.3 SlashingLedger entry

The `SlashingLedger` entry for `V-007` is written automatically by `KoreChain.Validators` upon `DoubleSignGuard` confirmation:

```json
{
  "record_type": "SlashingLedger",
  "validator_id": "V-007",
  "epoch": 220,
  "block_height": 88500,
  "slash_reason": "DOUBLE_SIGN",
  "bond_slash_pct": 5.0,
  "state_code": 1,
  "anchor_tx_id": "0xabc...def",
  "sovereign_auditor_ref": null
}
```

`sovereign_auditor_ref` is `null` until the Sovereign Auditor closes the investigation. The engineer must not attempt any restoration until this field is populated.

### 14.4 Evidence preservation

The engineer preserves the following evidence in the `ValidatorDossier`:
1. `DoubleSignGuard` detection record with the two conflicting block signatures.
2. HSM key-revocation record.
3. `SlashingLedger` entry with `anchor_tx_id`.
4. Sentinel `CASE_OPEN` record.
5. Incident timeline log signed with the engineer's sovereign persona key.

### 14.5 Restoration

After the Sovereign Auditor issues a `SovereignIntervention` clearance:
1. A new HSM key ceremony is conducted for `V-007` for the current epoch.
2. The genesis pipeline is re-entered at Stage 3 (epoch key generation).
3. The `ValidatorDossier` is updated with the restoration event.
4. The Sentinel case is closed by the Sovereign Auditor.


## 15. Engineer-Tier Distinction Competency Framework

The Engineer tier requires a pass threshold of 65% and a distinction threshold of 82%. Distinction at the Engineer tier requires not only precise naming and regulatory anchor citation, but the ability to design, specify, and reason about the engineering pipeline behind each concept.

### 15.1 Distinction signals

1. **Pipeline reasoning.** The candidate explains the automated component behind each concept, not just the concept itself.
2. **State-machine precision.** The candidate uses `state_code` values without hesitation and explains what each transition means for the engineering pipeline.
3. **Failure mode depth.** The candidate names the specific engineering failure mode (not just the concept failure) and the recovery path.
4. **Evidence integrity.** The candidate explains the integrity requirement for each evidence class (LICK level, co-located records, anchor confirmation).
5. **Bond of Honour engineering dimension.** The candidate explains that fabricating or omitting evidence in an engineered pipeline is a Bond infraction of the same severity as a practitioner's direct fabrication.

### 15.2 Common engineer-tier fail patterns

1. Treating `ConsensusReplay` as a manual recovery tool rather than an engineered DR pipeline.
2. Describing `BFTQuorum` as a count of validators rather than a threshold signature over a block.
3. Implementing epoch rotation with timer-based boundary detection rather than block-height detection.
4. Failing to co-locate the HSM attestation record with the `ValidatorKeyHierarchy` commitment record.
5. Attempting a fourth automation retry of a stuck genesis pipeline stage without `SovereignIntervention` clearance.


## 16. Candidate Preparation Schedule (Engineer Tier)

| Week | Handbook focus | Lab exercise | Case study | Exam element |
|---|---|---|---|---|
| 1 | §1–3 Doctrine and doctrinal posture | L-01 GenesisPipeline stage-gate drill | C-01 | Part A Q.01–Q.05 |
| 2 | §4.1 KoreChain.Validators engineering surfaces | L-02 ValidatorKeyHierarchy HSM integration | C-02 | Part A Q.06–Q.10 |
| 3 | §4.2 KoreChain surfaces | L-03 BFTQuorum threshold drill | C-03 | Part A Q.11–Q.15 |
| 4 | §4.3 KoreMesh (validator transport) | L-04 AttestationGossip pipeline inspection | C-04 | Part A Q.16–Q.20 |
| 5 | §5 Concepts (all 15) — engineering dimension | L-05 Full-concept engineering drill | C-05 | Part B scenario 1 |
| 6 | §6 Regulatory standards — engineering obligations | L-06 SOC 2 evidence pipeline design | C-06 | Part B scenario 2 |
| 7 | §12 Epoch rotation engineering reference | L-07 Rotation pipeline implementation | C-07 | Part B scenario 3 |
| 8 | §13 Genesis pipeline engineering reference | L-08 Stage-gate automation drill | C-08 | Part C artefact 1 |
| 9 | §11 Evidence retention and integrity | L-09 Retention pipeline verification | C-09 | Part C artefact 2 |
| 10 | §14 Worked engineering exemplar | L-10 SlashingLedger incident drill | C-10 | Part C artefact 3 |
| 11 | §10 Knowledge matrix (full) | L-11 Matrix production drill | C-11 | Part D essay draft |
| 12 | §17 Cross-module evidence dependencies | L-12 Cross-module evidence assembly | C-12, C-13 | Part A revision |
| 13 | §15 Distinction framework | L-13 Distinction-level response practice | C-14, C-15 | Part B revision |
| 14 | Full pillar and state-machine re-drill | L-14 State-machine drill | C-16, C-17 | Part D essay refinement |
| 15 | §18 Self-assessment | Remediation from mock sitting | C-18, C-19 | Mock Paper 1 |
| 16 | Cross-module engineering case revision | Evidence bundle completion | C-20 | Mock Paper 2 |
| 17 | Adversarial viva practice | Final evidence bundle review | Viva cases | Mock viva |
| 18 | Final revision | — | — | Live examination |


## 17. Cross-Module Evidence Dependencies (Engineer Edition)

At the Engineer tier, cross-module evidence dependencies are an engineering requirement — the pipeline must produce all cross-module records, not just the primary record.

| Finding type | Primary evidence | Required cross-module evidence | Engineering obligation |
|---|---|---|---|
| GenesisPipeline stuck at stage 5 | KoreChain.Validators activation record | KoreChain: anchor record | Anchor pipeline must populate `anchor_tx_id` within 90 seconds |
| ValidatorKeyHierarchy HSM slot conflict | KoreChain.Validators key-commitment record | HSM attestation log | HSM integration must produce co-located attestation |
| BFTQuorum below-threshold block finalised | KoreChain.Validators quorum record | KoreChain: FinalityCertificate | Pipeline must gate finality on quorum threshold; never issue certificate without threshold |
| EpochRotation boundary attestation missed | KoreChain.Validators epoch-boundary record | KoreChain: block 1 of new epoch | Block-height boundary detection must be deterministic |
| SlashingLedger double-sign entry | KoreChain.Validators forfeiture record | KoreMesh: gossip propagation log; KoreChain: detection evidence | Pipeline must co-locate DoubleSignGuard detection evidence |
| ConsensusReplay activated without pre-auth | KoreChain replay activation log | KoreChain.Validators: SovereignIntervention pre-auth record | DR pipeline must gate replay on pre-auth record |


## 18. Pre-Examination Self-Assessment Checklist (Engineer Tier)

1. Can you state all seven sovereign pillars plus the eighth architectural ADR obligation from memory?
2. Can you map all fifteen named concepts to their modules, pillars, regulatory anchors, and evidence records?
3. Can you describe the four engineering components of the epoch rotation pipeline in §12.1?
4. Can you state the `state_code` values for all genesis pipeline states in §13.2?
5. Can you describe the six-step engineering response to a `DoubleSignGuard` detection event in §14?
6. Can you state the HSM integrity requirement for `ValidatorKeyHierarchy` evidence?
7. Can you explain what happens when an epoch rotation uses timer-based rather than block-height boundary detection?
8. Can you state the minimum retention period and integrity requirement for `BFTQuorum` threshold-signature records?
9. Can you explain the three-retry rule for genesis pipeline stage automation and what happens on the fourth failure?
10. Can you describe the `EpochRetroAttestation` engineering fallback path?
11. Can you explain the `FinalityCertificate` gating logic — what inputs does it require from `BFTQuorum`?
12. Can you state which regulatory anchor governs `ConsensusReplay` and what pre-authorisation is required?
13. Can you describe the engineering pipeline that populates `anchor_tx_id` within 90 seconds?
14. Can you explain the Bond of Honour obligation for an engineer who discovers a pipeline integrity gap?
15. Can you describe the full evidence preservation set required for a `SlashingLedger` investigation?
16. Can you explain the difference between an operational-key revocation and an epoch-key revocation in `ValidatorKeyHierarchy`?
17. Can you describe the post-rotation verification commands from §12.3?
18. Can you name three engineer-tier fail patterns from §15.2 that would result in a fail grade?

*End of handbook.*
