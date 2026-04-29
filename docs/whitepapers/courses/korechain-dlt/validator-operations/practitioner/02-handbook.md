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

Within `KoreChain.Validators`, `EpochRotation` makes the track's evidence and control surfaces reviewable during a Board or regulator inspection. At the Practitioner tier, candidates must be able to:

1. Locate a `EpochRotation` record in the sovereign audit trail within three minutes of a panel request.
2. Explain which doctrinal pillar the record satisfies.
3. Defend the evidence provenance without reference to a colleague or external notes.

#### 4.1.6 `SafetyLivenessPair` as governance surface

`SafetyLivenessPair` represents: *Invariant pair observed on every block proposal.*

At the Practitioner tier the candidate recognises `SafetyLivenessPair` when it appears in a viva scenario and can describe its relationship to the broader Validator Operations governance surface, including the naming of the relevant module, the state code, and the doctrinal pillar.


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

Within `KoreChain`, `SlashingLedger` makes the track's evidence and control surfaces reviewable during a Board or regulator inspection. At the Practitioner tier, candidates must be able to:

1. Locate a `SlashingLedger` record in the sovereign audit trail within three minutes of a panel request.
2. Explain which doctrinal pillar the record satisfies.
3. Defend the evidence provenance without reference to a colleague or external notes.

#### 4.2.6 `ValidatorDossier` as governance surface

`ValidatorDossier` represents: *Canonical dossier covering legal entity, custody, insurance.*

At the Practitioner tier the candidate recognises `ValidatorDossier` when it appears in a viva scenario and can describe its relationship to the broader Validator Operations governance surface, including the naming of the relevant module, the state code, and the doctrinal pillar.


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

Within `KoreMesh (validator transport)`, `DoubleSignGuard` makes the track's evidence and control surfaces reviewable during a Board or regulator inspection. At the Practitioner tier, candidates must be able to:

1. Locate a `DoubleSignGuard` record in the sovereign audit trail within three minutes of a panel request.
2. Explain which doctrinal pillar the record satisfies.
3. Defend the evidence provenance without reference to a colleague or external notes.

#### 4.3.6 `AttestationGossip` as governance surface

`AttestationGossip` represents: *Peer gossip channel carrying attestations across mesh.*

At the Practitioner tier the candidate recognises `AttestationGossip` when it appears in a viva scenario and can describe its relationship to the broader Validator Operations governance surface, including the naming of the relevant module, the state code, and the doctrinal pillar.



## 5. Concept Dictionary

### 5.1 `GenesisPipeline`

**Definition.** Validator activation pipeline with cryptographic stage gates.

**Doctrinal anchor.** `GenesisPipeline` satisfies the pillar *'Genesis pipeline — stage-gated validator activation.'*.  At the Practitioner tier the candidate applys the sovereign meaning of this concept, locates it in `KoreChain.Validators`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `GenesisPipeline` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `GenesisPipeline` with `EpochRotation` because both appear in `KoreChain.Validators`. They are distinct: `GenesisPipeline` is validator activation pipeline with cryptographic stage gates while `EpochRotation` is periodic epoch boundary with validator set commitment.


### 5.2 `ValidatorKeyHierarchy`

**Definition.** Root/Epoch/Operational key tree with HSM custody.

**Doctrinal anchor.** `ValidatorKeyHierarchy` satisfies the pillar *'BFT quorum maths and threshold-signature operation.'*.  At the Practitioner tier the candidate applys the sovereign meaning of this concept, locates it in `KoreChain`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `ValidatorKeyHierarchy` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `ValidatorKeyHierarchy` with `SlashingLedger` because both appear in `KoreChain`. They are distinct: `ValidatorKeyHierarchy` is root/Epoch/Operational key tree with HSM custody while `SlashingLedger` is forfeiture record for validator misbehaviour.


### 5.3 `BFTQuorum`

**Definition.** ⌈2N/3⌉+1 threshold signature rule enforced per epoch.

**Doctrinal anchor.** `BFTQuorum` satisfies the pillar *'Epoch rotation and key hygiene.'*.  At the Practitioner tier the candidate applys the sovereign meaning of this concept, locates it in `KoreMesh (validator transport)`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `BFTQuorum` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `BFTQuorum` with `DoubleSignGuard` because both appear in `KoreMesh (validator transport)`. They are distinct: `BFTQuorum` is ⌈2N/3⌉+1 threshold signature rule enforced per epoch while `DoubleSignGuard` is detector preventing double-signing across forks.


### 5.4 `EpochRotation`

**Definition.** Periodic epoch boundary with validator set commitment.

**Doctrinal anchor.** `EpochRotation` satisfies the pillar *'Slashing conditions and forfeiture ledger.'*.  At the Practitioner tier the candidate applys the sovereign meaning of this concept, locates it in `KoreChain.Validators`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `EpochRotation` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `EpochRotation` with `SafetyLivenessPair` because both appear in `KoreChain.Validators`. They are distinct: `EpochRotation` is periodic epoch boundary with validator set commitment while `SafetyLivenessPair` is invariant pair observed on every block proposal.


### 5.5 `SlashingLedger`

**Definition.** Forfeiture record for validator misbehaviour.

**Doctrinal anchor.** `SlashingLedger` satisfies the pillar *'Validator observability — DriftScore, QuestLedger.'*.  At the Practitioner tier the candidate applys the sovereign meaning of this concept, locates it in `KoreChain`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `SlashingLedger` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `SlashingLedger` with `ValidatorDossier` because both appear in `KoreChain`. They are distinct: `SlashingLedger` is forfeiture record for validator misbehaviour while `ValidatorDossier` is canonical dossier covering legal entity, custody, insurance.


### 5.6 `DoubleSignGuard`

**Definition.** Detector preventing double-signing across forks.

**Doctrinal anchor.** `DoubleSignGuard` satisfies the pillar *'Disaster recovery with deterministic replay.'*.  At the Practitioner tier the candidate applys the sovereign meaning of this concept, locates it in `KoreMesh (validator transport)`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `DoubleSignGuard` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `DoubleSignGuard` with `AttestationGossip` because both appear in `KoreMesh (validator transport)`. They are distinct: `DoubleSignGuard` is detector preventing double-signing across forks while `AttestationGossip` is peer gossip channel carrying attestations across mesh.


### 5.7 `SafetyLivenessPair`

**Definition.** Invariant pair observed on every block proposal.

**Doctrinal anchor.** `SafetyLivenessPair` satisfies the pillar *'Genesis pipeline — stage-gated validator activation.'*.  At the Practitioner tier the candidate applys the sovereign meaning of this concept, locates it in `KoreChain.Validators`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `SafetyLivenessPair` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `SafetyLivenessPair` with `ConsensusReplay` because both appear in `KoreChain.Validators`. They are distinct: `SafetyLivenessPair` is invariant pair observed on every block proposal while `ConsensusReplay` is deterministic replay tool for post-incident forensics.


### 5.8 `ValidatorDossier`

**Definition.** Canonical dossier covering legal entity, custody, insurance.

**Doctrinal anchor.** `ValidatorDossier` satisfies the pillar *'BFT quorum maths and threshold-signature operation.'*.  At the Practitioner tier the candidate applys the sovereign meaning of this concept, locates it in `KoreChain`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `ValidatorDossier` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `ValidatorDossier` with `CheckpointManifest` because both appear in `KoreChain`. They are distinct: `ValidatorDossier` is canonical dossier covering legal entity, custody, insurance while `CheckpointManifest` is committed checkpoint block enforced every N epochs.


### 5.9 `AttestationGossip`

**Definition.** Peer gossip channel carrying attestations across mesh.

**Doctrinal anchor.** `AttestationGossip` satisfies the pillar *'Epoch rotation and key hygiene.'*.  At the Practitioner tier the candidate applys the sovereign meaning of this concept, locates it in `KoreMesh (validator transport)`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `AttestationGossip` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `AttestationGossip` with `BondSlashSchedule` because both appear in `KoreMesh (validator transport)`. They are distinct: `AttestationGossip` is peer gossip channel carrying attestations across mesh while `BondSlashSchedule` is economic penalty schedule tied to offence severity.


### 5.10 `ConsensusReplay`

**Definition.** Deterministic replay tool for post-incident forensics.

**Doctrinal anchor.** `ConsensusReplay` satisfies the pillar *'Slashing conditions and forfeiture ledger.'*.  At the Practitioner tier the candidate applys the sovereign meaning of this concept, locates it in `KoreChain.Validators`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `ConsensusReplay` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `ConsensusReplay` with `FinalityCertificate` because both appear in `KoreChain.Validators`. They are distinct: `ConsensusReplay` is deterministic replay tool for post-incident forensics while `FinalityCertificate` is quorum-signed finality artefact for external consumers.


### 5.11 `CheckpointManifest`

**Definition.** Committed checkpoint block enforced every N epochs.

**Doctrinal anchor.** `CheckpointManifest` satisfies the pillar *'Validator observability — DriftScore, QuestLedger.'*.  At the Practitioner tier the candidate applys the sovereign meaning of this concept, locates it in `KoreChain`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `CheckpointManifest` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `CheckpointManifest` with `ValidatorUptimeSLO` because both appear in `KoreChain`. They are distinct: `CheckpointManifest` is committed checkpoint block enforced every N epochs while `ValidatorUptimeSLO` is 99.95 % block-signing availability SLO per epoch.


### 5.12 `BondSlashSchedule`

**Definition.** Economic penalty schedule tied to offence severity.

**Doctrinal anchor.** `BondSlashSchedule` satisfies the pillar *'Disaster recovery with deterministic replay.'*.  At the Practitioner tier the candidate applys the sovereign meaning of this concept, locates it in `KoreMesh (validator transport)`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `BondSlashSchedule` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `BondSlashSchedule` with `EpochRetroAttestation` because both appear in `KoreMesh (validator transport)`. They are distinct: `BondSlashSchedule` is economic penalty schedule tied to offence severity while `EpochRetroAttestation` is end-of-epoch retrospective attestation of duties performed.



## 6. Regulatory Framework

### 6.1 BIS Principles for Financial Market Infrastructures

The Kore Nation is obligated under *BIS Principles for Financial Market Infrastructures* to maintain sovereign evidence of every operation performed within the Validator Operations corridor. At the Practitioner tier, candidates must know which operations require evidence under this standard, what form that evidence must take, and how long it must be retained.

The practical implication for `KoreChain.Validators` operators is that every state transition must produce a signed record satisfying this anchor's requirements before it is considered sovereign evidence. A record with `anchor_pending=true` beyond the SLO triggers automatic escalation to `CASE_ELEVATED`.


### 6.2 MAS Notice PSN02 (PT & DPT operators)

The Kore Nation is obligated under *MAS Notice PSN02 (PT & DPT operators)* to maintain sovereign evidence of every operation performed within the Validator Operations corridor. At the Practitioner tier, candidates must know which operations require evidence under this standard, what form that evidence must take, and how long it must be retained.

The practical implication for `KoreChain` operators is that every state transition must produce a signed record satisfying this anchor's requirements before it is considered sovereign evidence. A record with `anchor_pending=true` beyond the SLO triggers automatic escalation to `CASE_ELEVATED`.


### 6.3 ISO/IEC 27035 (Incident management)

The Kore Nation is obligated under *ISO/IEC 27035 (Incident management)* to maintain sovereign evidence of every operation performed within the Validator Operations corridor. At the Practitioner tier, candidates must know which operations require evidence under this standard, what form that evidence must take, and how long it must be retained.

The practical implication for `KoreMesh (validator transport)` operators is that every state transition must produce a signed record satisfying this anchor's requirements before it is considered sovereign evidence. A record with `anchor_pending=true` beyond the SLO triggers automatic escalation to `CASE_ELEVATED`.


### 6.4 SOC 2 Type II

The Kore Nation is obligated under *SOC 2 Type II* to maintain sovereign evidence of every operation performed within the Validator Operations corridor. At the Practitioner tier, candidates must know which operations require evidence under this standard, what form that evidence must take, and how long it must be retained.

The practical implication for `KoreChain.Validators` operators is that every state transition must produce a signed record satisfying this anchor's requirements before it is considered sovereign evidence. A record with `anchor_pending=true` beyond the SLO triggers automatic escalation to `CASE_ELEVATED`.


### 6.5 IOSCO Principles for the oversight of ETN/ETP markets

The Kore Nation is obligated under *IOSCO Principles for the oversight of ETN/ETP markets* to maintain sovereign evidence of every operation performed within the Validator Operations corridor. At the Practitioner tier, candidates must know which operations require evidence under this standard, what form that evidence must take, and how long it must be retained.

The practical implication for `KoreChain` operators is that every state transition must produce a signed record satisfying this anchor's requirements before it is considered sovereign evidence. A record with `anchor_pending=true` beyond the SLO triggers automatic escalation to `CASE_ELEVATED`.



## 7. Worked Exemplars

### 7.1 Normal-path exemplar

**Scenario.** A candidate submits a signed envelope to `KoreChain.Validators` requesting a `GenesisPipeline` operation within corridor `corridor:sandbox:validator-operations-p`.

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

**Scenario.** An operation requires `GenesisPipeline` in `KoreChain.Validators` and `ValidatorKeyHierarchy` in `KoreChain` to complete atomically. `KoreChain.Validators` succeeds; `KoreChain` fails.

**Observed path.**

1. `KoreChain.Validators` writes the `GenesisPipeline` record with `state_code=1`.
2. `KoreChain` rejects the `ValidatorKeyHierarchy` operation with `reason=validation_gap`.
3. The composite operation enters `state_code=5` (STUCK).
4. A Sovereign Auditor is notified via `CASE_ELEVATED`.
5. The Auditor reviews both records, confirms the `KoreChain.Validators` operation is valid, and manually invokes the `SovereignIntervention` recovery path to unwind the stuck state.
6. Both records are updated to `state_code=3` (CANCELLED) with the Auditor's persona reference and the intervention anchor on KoreChain.

**Doctrinal note.** Cross-module atomicity is a sovereign obligation. A partially-completed operation is never acceptable as a completed operation, even if one leg was successful.


## 8. Assessment Architecture

| Surface | Weight | Notes |
|---|---:|---|
| Written examination | 45% | Closed-book sovereign written paper |
| Laboratory corridor assessment | 40% | Corridor, case, or workshop evaluation |
| Viva / case defence | 15% | Oral defence anchored to evidence and doctrine |

- Pass threshold: **65%** aggregate.
- Distinction threshold: **82%** aggregate.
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

The Validator Operations Practitioner credential establishes the sovereign floor for correct handling of the track's real subsystems, regulatory anchors, and evidence surfaces. The holder is examined on attributable understanding — not on decorative familiarity — and is expected to preserve that standard in every corridor act for the lifetime of the credential.

The candidate who holds this credential has demonstrated, under sovereign examination conditions, understanding of `GenesisPipeline`, `ValidatorKeyHierarchy`, `BFTQuorum`, and the full track doctrine as described in this handbook. That understanding is the credential.

---

## 10. Concept-to-Pillar Knowledge Matrix

The following matrix maps every named concept in the Validator Operations track to its anchor module, sovereign pillar, and primary regulatory anchor. Candidates must be able to reproduce this mapping without reference materials in the examination.

| Concept | Module | Sovereign Pillar | Primary Regulatory Anchor |
|---|---|---|---|
| `GenesisPipeline` | KoreChain.Validators | Genesis pipeline — stage-gated validator activation | BIS PFMI |
| `ValidatorKeyHierarchy` | KoreChain.Validators | Epoch rotation and key hygiene | MAS Notice PSN02 |
| `BFTQuorum` | KoreChain.Validators | BFT quorum maths and threshold-signature operation | BIS PFMI |
| `EpochRotation` | KoreChain.Validators | Epoch rotation and key hygiene | MAS Notice PSN02 |
| `SlashingLedger` | KoreChain.Validators | Slashing conditions and forfeiture ledger | ISO/IEC 27035 |
| `DoubleSignGuard` | KoreChain.Validators | Slashing conditions and forfeiture ledger | BIS PFMI |
| `SafetyLivenessPair` | KoreChain | BFT quorum maths and threshold-signature operation | BIS PFMI |
| `ValidatorDossier` | KoreChain | Evidence must survive Board, regulator, and sovereign-auditor scrutiny | MAS Notice PSN02 |
| `AttestationGossip` | KoreMesh (validator transport) | BFT quorum maths and threshold-signature operation | SOC 2 Type II |
| `ConsensusReplay` | KoreChain | Disaster recovery with deterministic replay | ISO/IEC 27035 |
| `CheckpointManifest` | KoreChain | Disaster recovery with deterministic replay | SOC 2 Type II |
| `BondSlashSchedule` | KoreChain.Validators | Slashing conditions and forfeiture ledger | BIS PFMI |
| `FinalityCertificate` | KoreChain | Evidence must survive Board, regulator, and sovereign-auditor scrutiny | IOSCO Principles |
| `ValidatorUptimeSLO` | KoreChain.Validators | Validator observability — DriftScore, QuestLedger | SOC 2 Type II |
| `EpochRetroAttestation` | KoreChain.Validators | Epoch rotation and key hygiene | ISO/IEC 27035 |

Concepts not in the above table are supporting structures; they may appear in examination questions but are not independently examinable as named subsystems.


## 11. Evidence Retention Reference

All evidence produced in the Validator Operations corridor is subject to the retention requirements of the regulatory framework. Candidates at the Practitioner tier must know which retention period applies to each evidence class.

| Evidence class | Minimum retention | Governing anchor | Extension trigger |
|---|---|---|---|
| `GenesisPipeline` activation record | 2555 days (7 years) | MAS Notice PSN02 | Slashing investigation extends by 1825 days |
| `ValidatorKeyHierarchy` key-rotation event | 2555 days (7 years) | MAS Notice PSN02 | HSM audit extends by 1825 days |
| `BFTQuorum` threshold-signature record | 2555 days (7 years) | BIS PFMI | Finality dispute extends by 1825 days |
| `EpochRotation` epoch-boundary record | 2555 days (7 years) | MAS Notice PSN02 | Regulatory inquiry extends by 1825 days |
| `SlashingLedger` forfeiture record | 3650 days (10 years) | ISO/IEC 27035 | Criminal referral: no expiry |
| `DoubleSignGuard` detection event | 3650 days (10 years) | ISO/IEC 27035 | Criminal referral: no expiry |
| `FinalityCertificate` issue record | 2555 days (7 years) | IOSCO Principles | Market dispute extends by 1825 days |
| `ValidatorDossier` legal-entity record | 2555 days (7 years) | MAS Notice PSN02 | Regulatory inquiry extends by 1825 days |
| `ConsensusReplay` DR activation log | 2555 days (7 years) | ISO/IEC 27035 | Incident inquiry extends by 1825 days |
| Sentinel `CASE_ELEVATED` record | 2555 days (7 years) | ISO/IEC 27035 | Board escalation: no expiry |

A record whose retention period has not elapsed must not be deleted or overwritten. Any deletion of a record within its retention window is a sovereign evidence infraction and is escalated to the Sovereign Auditor without delay.


## 12. Epoch Rotation Operational Drill

An epoch rotation is the most operationally significant routine event in the Validator Operations lifecycle. The Practitioner must execute it correctly under time pressure because the epoch boundary has a strict window; a missed rotation triggers `EpochRetroAttestation` and risks a `SlashingLedger` entry if the validator does not attest the boundary block.

### 12.1 Pre-rotation checklist

Before the epoch boundary arrives:

1. Confirm the current epoch number and the scheduled boundary block height from `KoreChain.Validators`.
2. Confirm the `ValidatorKeyHierarchy` has a valid Epoch key for the incoming epoch; if not, initiate HSM key ceremony at least 48 hours before the boundary.
3. Confirm the `BFTQuorum` count for the incoming epoch satisfies the ⌈2N/3⌉+1 threshold.
4. Confirm `ValidatorUptimeSLO` for all active validators in the outgoing epoch is within 5% of the SLO floor (99.5% for production corridors).
5. Confirm `DoubleSignGuard` is active and reporting clean for the last 1000 blocks.

### 12.2 Rotation execution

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

Each command produces a signed record on `KoreChain.Validators`. The `anchor_tx_id` must be populated within 90 seconds. If it is not, check the KoreChain anchor queue and escalate to `CASE_ELEVATED` if the delay exceeds 300 seconds.

### 12.3 Post-rotation verification

Within 30 minutes of the epoch boundary:

1. Confirm the `EpochRotation` record for epoch N is in `state_code=1` (ACCEPTED) with `anchor_tx_id` populated.
2. Confirm the `ValidatorKeyHierarchy` record for epoch N+1 is in `state_code=1` with `anchor_tx_id` populated.
3. Confirm `AttestationGossip` is propagating correctly across the mesh (check KoreMesh monitoring).
4. Confirm the first `BFTQuorum` threshold signature in epoch N+1 is present in the block at height boundary+1.
5. Write the epoch rotation note to the `ValidatorDossier` with the operator's sovereign persona reference.

A failure at any step must be treated as a sovereign incident. Open `CASE_OPEN` in Sentinel, preserve all records, and notify the on-call Sovereign Auditor.


## 13. Genesis Pipeline Stage-Gate Reference

The `GenesisPipeline` governs validator activation through a sequence of stage gates. Each stage must pass before the next begins. A failure at any stage halts activation and requires `SovereignIntervention` to resume.

| Stage | Gate condition | Validation method | State on pass | State on fail |
|---|---|---|---|---|
| 0 — Application | `ValidatorDossier` submitted and LICK-signed at or above HMAC-SHA256 floor | Sentinel signature check | PENDING → SUBMITTED | REJECTED (state_code=0) |
| 1 — Identity | Legal-entity record verified against MAS Notice PSN02 register | Academy Registrar review | SUBMITTED → IDENTITY_VERIFIED | REJECTED (state_code=0) |
| 2 — HSM commissioning | HSM slot allocated; root key generated; key attestation produced | HSM attestation report | IDENTITY_VERIFIED → HSM_READY | STUCK (state_code=5) |
| 3 — Epoch key generation | Epoch key for the activation epoch generated within HSM; key commitment record written | Key commitment record on KoreChain.Validators | HSM_READY → KEY_COMMITTED | STUCK (state_code=5) |
| 4 — Quorum inclusion | Validator added to the `BFTQuorum` for the activation epoch; inclusion record written | Quorum manifest on KoreChain | KEY_COMMITTED → QUORUM_INCLUDED | REJECTED (state_code=0) |
| 5 — Activation | Activation record written on KoreChain; `anchor_tx_id` populated; `FinalityCertificate` issued | Finality certificate on KoreChain | QUORUM_INCLUDED → ACTIVE | STUCK (state_code=5) |

A validator that reaches stage 5 ACTIVE is bound by all seven sovereign pillars from that moment. Any subsequent `SlashingLedger` entry causes a transition back to a suspended state; resumption requires `SovereignIntervention`.


## 14. Worked Operational Cycle Exemplar

This section presents a worked exemplar of a full operational week for a practitioner-tier validator operator. The exemplar uses production-equivalent data structures and sovereign-standard evidence formats.

### 14.1 Week opening

On the first working day of each week, the operator:

1. Queries `ValidatorUptimeSLO` for all validators under management:
```
korenet-cli validator slo status --week <current>
```
2. Reviews `DriftScore` for any validator with an uptime below 99.5%:
```
korenet-cli validator drift-score --threshold 99.5
```
3. Reviews `QuestLedger` for any outstanding quest completions that have not been attested:
```
korenet-cli validator quest-ledger status --unattested
```
4. Reviews the `SlashingLedger` for any open forfeiture records from the prior week:
```
korenet-cli validator slash-ledger status --open
```

If any item requires immediate action (DriftScore below 99.0%, open SlashingLedger entry, `CASE_OPEN` in Sentinel), the operator escalates per the §11 escalation table before proceeding with routine work.

### 14.2 Mid-week routine

On the third working day, the operator:

1. Reviews `AttestationGossip` propagation metrics from KoreMesh — confirms all validators attested within 2 blocks of the target.
2. Reviews `CheckpointManifest` for the current epoch — confirms the checkpoint is current and anchored.
3. Reviews `BFTQuorum` threshold signature records for the last 500 blocks — confirms all signatures are above-threshold.
4. Writes a weekly `ValidatorDossier` operational note with: epoch number, DriftScore for each validator, any incidents, and confirmation of Bond of Honour compliance.

### 14.3 Pre-epoch-boundary preparation

On the day before the epoch boundary, the operator:

1. Executes the pre-rotation checklist from §12.1.
2. Confirms HSM slot availability for the incoming epoch key.
3. Reviews `DoubleSignGuard` status for the last 1000 blocks.
4. Alerts the on-call Sovereign Auditor that an epoch rotation is scheduled for the next day.

### 14.4 Incident response drill

**Scenario.** `DoubleSignGuard` reports a double-sign detection event at block height B.

1. `KoreChain.Validators` writes a `SlashingLedger` entry for the offending validator with `state_code=1` (ACCEPTED) and opens `CASE_OPEN` in Sentinel.
2. The operator receives the Sentinel alert within 5 minutes.
3. The operator immediately suspends the offending validator's attestation key via the HSM emergency revocation command.
4. The operator opens a sovereign incident record and notifies the on-call Sovereign Auditor within 30 minutes.
5. The operator preserves all `DoubleSignGuard` detection records, the `SlashingLedger` entry, and the Sentinel case record.
6. No restoration of the validator is attempted until the Sovereign Auditor issues a `SovereignIntervention` clearance.

A practitioner who takes any remediation action before notifying the Sovereign Auditor has breached the incident escalation protocol under §11 and potentially the Bond of Honour.


## 15. Distinction Competency Framework

The Practitioner tier requires a pass threshold of 65% and a distinction threshold of 82%. Distinction is not awarded for greater volume of output — it is awarded for greater precision, regulatory rigour, and doctrinal depth.

### 15.1 Distinction signals

A distinction-grade response at the Practitioner tier exhibits the following properties:

1. **Naming precision.** Every named concept is cited with its exact canonical name, not a variant. `BFTQuorum` not "the quorum mechanism"; `SlashingLedger` not "the slash record."
2. **Pillar linkage.** Every concept is linked to the sovereign pillar it instantiates — without prompting.
3. **Regulatory anchor specificity.** The specific BIS Principle, MAS Notice PSN02 paragraph, ISO/IEC 27035 clause, SOC 2 criterion, or IOSCO Principle is named — not just the top-level standard.
4. **State-code literacy.** The candidate names and uses the correct `state_code` enum values (REJECTED=0, ACCEPTED=1, CANCELLED=3, STUCK=5) in context, without hesitation.
5. **Evidence consequence.** The candidate explains the evidence consequence of an absent or malformed record — not just what the record is.
6. **Bond of Honour integration.** The candidate closes every substantive answer with a Bond-aware observation: what the operator's sovereign obligation is and what happens if it is breached.

### 15.2 Pass-grade characteristics

A pass-grade response:
- Names concepts correctly in at least 80% of answers.
- Links each concept to its module.
- Names at least one regulatory anchor per answer.
- Uses `state_code` values in at least 60% of answers where they are relevant.
- Does not fabricate concepts or sub-systems.

### 15.3 Fail indicators

A response that does any of the following will be placed below the pass threshold:
- Names a concept incorrectly (wrong module, wrong definition, or phantom concept).
- Describes a regulatory anchor as a best-practice suggestion rather than a binding obligation.
- Omits all `state_code` values in a scenario where state transitions are central.
- Fabricates an escalation path or a subsystem name.


## 16. Candidate Preparation Schedule

The following schedule guides candidates through the 18-week programme. Column headings: handbook section(s) covered; lab exercise; case study; practice examination element.

| Week | Handbook focus | Lab exercise | Case study | Exam element |
|---|---|---|---|---|
| 1 | §1–3 (Abstract, Pillars, Doctrine) | L-01 GenesisPipeline activation | C-01 | Part A Q.01–Q.05 |
| 2 | §4.1 KoreChain.Validators | L-02 ValidatorKeyHierarchy | C-02 | Part A Q.06–Q.10 |
| 3 | §4.2 KoreChain | L-03 BFTQuorum threshold test | C-03 | Part A Q.11–Q.15 |
| 4 | §4.3 KoreMesh (validator transport) | L-04 AttestationGossip inspection | C-04 | Part A Q.16–Q.20 |
| 5 | §5 (Concepts deep-dive: SlashingLedger, DoubleSignGuard) | L-05 SlashingLedger entry drill | C-05 | Part B scenario 1 |
| 6 | §6 Regulatory standards (BIS, MAS PSN02) | L-06 ValidatorDossier MAS compliance | C-06 | Part B scenario 2 |
| 7 | §6 Regulatory standards (ISO 27035, SOC 2, IOSCO) | L-07 Incident escalation drill | C-07 | Part B scenario 3 |
| 8 | §7 Worked exemplars | L-08 Cross-module interaction drill | C-08 | Part C artefact 1 |
| 9 | §12 Epoch rotation drill | L-09 Epoch rotation rehearsal | C-09 | Part C artefact 2 |
| 10 | §13 Genesis pipeline stage gates | L-10 Stage-gate verification | C-10 | Part C artefact 3 |
| 11 | §10 Knowledge matrix revision | L-11 Matrix recall drill | C-11 | Part D essay draft |
| 12 | §11 Evidence retention | L-12 Retention policy verification | C-12 | Part A revision |
| 13 | §14 Worked operational cycle | L-13 Full operational cycle simulation | C-13 | Part B revision |
| 14 | §15 Distinction framework | L-14 Distinction-level response practice | C-14 | Part D essay refinement |
| 15 | Full pillar re-drill | L-15 All-pillar evidence bundle | C-15 | Mock sitting Paper 1 |
| 16 | §17 Cross-module dependencies | Revision only | C-16, C-17 | Mock sitting Paper 2 |
| 17 | §18 Self-assessment checklist | Remediation from mock | C-18, C-19 | Mock viva practice |
| 18 | Final revision — all sections | Evidence bundle completion | C-20 | Live examination |


## 17. Cross-Module Evidence Dependencies

A finding raised against the Validator Operations corridor may require evidence from more than one module to close. The following table maps each primary finding type to its required cross-module evidence.

| Finding type | Primary evidence module | Supporting evidence module | What the supporting evidence proves |
|---|---|---|---|
| GenesisPipeline stage-gate failure | KoreChain.Validators | KoreChain | That the activation anchor exists and is signed |
| ValidatorKeyHierarchy HSM gap | KoreChain.Validators | MAS Notice PSN02 register (external) | Legal-entity binding to the HSM slot |
| BFTQuorum below-threshold block | KoreChain.Validators | KoreChain | That the block was nonetheless accepted (finality question) |
| EpochRotation key commitment missing | KoreChain.Validators | KoreChain | That no blocks were signed in epoch N+1 before commitment |
| SlashingLedger double-sign entry | KoreChain.Validators | KoreMesh (validator transport) | That the double-sign was from the same validator node identity |
| DoubleSignGuard inactive during detection window | KoreChain.Validators | KoreMesh (validator transport) | Attestation gossip logs confirming the validator was active |
| FinalityCertificate missing for settled block | KoreChain | KoreChain.Validators | BFTQuorum record confirming threshold was met |
| ConsensusReplay activated without Sovereign Auditor clearance | KoreChain | KoreChain.Validators | That no `SovereignIntervention` record pre-authorised the replay |
| ValidatorUptimeSLO breach | KoreChain.Validators | KoreMesh (validator transport) | Mesh connectivity logs confirming root cause |


## 18. Pre-Examination Self-Assessment Checklist

Candidates should complete this checklist in writing within 48 hours of the examination sitting. Unanswered items indicate preparation gaps requiring immediate remediation.

1. Can you state all seven sovereign pillars from memory, in order, without reference materials?
2. Can you define `GenesisPipeline` in one sentence naming its module and sovereign role?
3. Can you define `ValidatorKeyHierarchy` in one sentence naming its module and sovereign role?
4. Can you define `BFTQuorum` in one sentence naming its module and sovereign role?
5. Can you state the quorum threshold formula (⌈2N/3⌉+1) and explain what happens when it is not met?
6. Can you define `EpochRotation` and explain the pre-rotation checklist steps in §12.1?
7. Can you define `SlashingLedger` and explain the incident response steps in §14.4?
8. Can you state the `state_code` enum values (REJECTED=0, ACCEPTED=1, CANCELLED=3, STUCK=5) without reference?
9. Can you name the five regulatory anchors for this track and state the primary obligation of each?
10. Can you explain what `anchor_tx_id=null` means and what the correct escalation path is?
11. Can you trace the genesis pipeline stage-gate table in §13 from Stage 0 to Stage 5 ACTIVE?
12. Can you state the minimum evidence retention period for a `SlashingLedger` entry and cite the governing anchor?
13. Can you explain what `EpochRetroAttestation` is and when it is required?
14. Can you describe the post-rotation verification steps in §12.3 without reference?
15. Can you explain the difference between `state_code=3` (CANCELLED) and `state_code=5` (STUCK)?
16. Can you name the LICK floor (HMAC-SHA256) and explain what `INTEGRITY-FAILURE:BELOW_FLOOR` means for a validator record?
17. Can you explain the Bond of Honour obligation as it applies to a practitioner-tier validator operator?
18. Can you name three anti-patterns that would cause a distinction-level examiner to award a fail grade?

A candidate who cannot answer all 18 items with precision should defer the examination and complete targeted remediation with their faculty supervisor.

*End of handbook.*
