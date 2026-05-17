# KoreChain-DLT — Validator Operations — Associate (KN-A-DLT-VO) — Student Handbook

## 1. Abstract

This student handbook is the sovereign institutional textbook for the KoreChain-DLT Validator Operations Associate credential (`KN-A-DLT-VO`). It is authored from the production codebase and sovereign operating doctrine of the Kore Nation. The handbook carries candidates from prerequisite literacy to doctrinal and practical competence at the Associate tier.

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

The track is one of the five KoreChain-DLT tracks in the KoreChain-DLT programme. Each track has its own credential ladder (`associate`, `practitioner`, `engineer`, `architect`, `sovereign-auditor`); the Associate tier is one step in that ladder.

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

The Associate tier requires familiarity with all anchors; higher tiers require the ability to defend compliance posture in writing or viva. No operation on this corridor is exempt from the regulatory framework.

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

#### 4.1.5 `GenesisPipeline` in context

`GenesisPipeline` represents: *Validator activation pipeline with cryptographic stage gates.*

Within `KoreChain.Validators`, `GenesisPipeline` makes the track's evidence and control surfaces reviewable during a Board or regulator inspection. At the Associate tier, candidates must be able to:

1. Locate a `GenesisPipeline` record in the sovereign audit trail within three minutes of a panel request.
2. Explain which doctrinal pillar the record satisfies.
3. Defend the evidence provenance without reference to a colleague or external notes.

#### 4.1.6 `EpochRotation` as governance surface

`EpochRotation` represents: *Periodic epoch boundary with validator set commitment.*

At the Associate tier the candidate recognises `EpochRotation` when it appears in a viva scenario and can describe its relationship to the broader Validator Operations governance surface, including the naming of the relevant module, the state code, and the doctrinal pillar.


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

#### 4.2.5 `ValidatorKeyHierarchy` in context

`ValidatorKeyHierarchy` represents: *Root/Epoch/Operational key tree with HSM custody.*

Within `KoreChain`, `ValidatorKeyHierarchy` makes the track's evidence and control surfaces reviewable during a Board or regulator inspection. At the Associate tier, candidates must be able to:

1. Locate a `ValidatorKeyHierarchy` record in the sovereign audit trail within three minutes of a panel request.
2. Explain which doctrinal pillar the record satisfies.
3. Defend the evidence provenance without reference to a colleague or external notes.

#### 4.2.6 `SlashingLedger` as governance surface

`SlashingLedger` represents: *Forfeiture record for validator misbehaviour.*

At the Associate tier the candidate recognises `SlashingLedger` when it appears in a viva scenario and can describe its relationship to the broader Validator Operations governance surface, including the naming of the relevant module, the state code, and the doctrinal pillar.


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

#### 4.3.5 `BFTQuorum` in context

`BFTQuorum` represents: *⌈2N/3⌉+1 threshold signature rule enforced per epoch.*

Within `KoreMesh (validator transport)`, `BFTQuorum` makes the track's evidence and control surfaces reviewable during a Board or regulator inspection. At the Associate tier, candidates must be able to:

1. Locate a `BFTQuorum` record in the sovereign audit trail within three minutes of a panel request.
2. Explain which doctrinal pillar the record satisfies.
3. Defend the evidence provenance without reference to a colleague or external notes.

#### 4.3.6 `DoubleSignGuard` as governance surface

`DoubleSignGuard` represents: *Detector preventing double-signing across forks.*

At the Associate tier the candidate recognises `DoubleSignGuard` when it appears in a viva scenario and can describe its relationship to the broader Validator Operations governance surface, including the naming of the relevant module, the state code, and the doctrinal pillar.



## 5. Concept Dictionary

### 5.1 `GenesisPipeline`

**Definition.** Validator activation pipeline with cryptographic stage gates.

**Doctrinal anchor.** `GenesisPipeline` satisfies the pillar *'Genesis pipeline — stage-gated validator activation.'*.  At the Associate tier the candidate understands the sovereign meaning of this concept, locates it in `KoreChain.Validators`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `GenesisPipeline` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `GenesisPipeline` with `EpochRotation` because both appear in `KoreChain.Validators`. They are distinct: `GenesisPipeline` is validator activation pipeline with cryptographic stage gates while `EpochRotation` is periodic epoch boundary with validator set commitment.


### 5.2 `ValidatorKeyHierarchy`

**Definition.** Root/Epoch/Operational key tree with HSM custody.

**Doctrinal anchor.** `ValidatorKeyHierarchy` satisfies the pillar *'BFT quorum maths and threshold-signature operation.'*.  At the Associate tier the candidate understands the sovereign meaning of this concept, locates it in `KoreChain`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `ValidatorKeyHierarchy` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `ValidatorKeyHierarchy` with `SlashingLedger` because both appear in `KoreChain`. They are distinct: `ValidatorKeyHierarchy` is root/Epoch/Operational key tree with HSM custody while `SlashingLedger` is forfeiture record for validator misbehaviour.


### 5.3 `BFTQuorum`

**Definition.** ⌈2N/3⌉+1 threshold signature rule enforced per epoch.

**Doctrinal anchor.** `BFTQuorum` satisfies the pillar *'Epoch rotation and key hygiene.'*.  At the Associate tier the candidate understands the sovereign meaning of this concept, locates it in `KoreMesh (validator transport)`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `BFTQuorum` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `BFTQuorum` with `DoubleSignGuard` because both appear in `KoreMesh (validator transport)`. They are distinct: `BFTQuorum` is ⌈2N/3⌉+1 threshold signature rule enforced per epoch while `DoubleSignGuard` is detector preventing double-signing across forks.


### 5.4 `EpochRotation`

**Definition.** Periodic epoch boundary with validator set commitment.

**Doctrinal anchor.** `EpochRotation` satisfies the pillar *'Slashing conditions and forfeiture ledger.'*.  At the Associate tier the candidate understands the sovereign meaning of this concept, locates it in `KoreChain.Validators`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `EpochRotation` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `EpochRotation` with `SafetyLivenessPair` because both appear in `KoreChain.Validators`. They are distinct: `EpochRotation` is periodic epoch boundary with validator set commitment while `SafetyLivenessPair` is invariant pair observed on every block proposal.


### 5.5 `SlashingLedger`

**Definition.** Forfeiture record for validator misbehaviour.

**Doctrinal anchor.** `SlashingLedger` satisfies the pillar *'Validator observability — DriftScore, QuestLedger.'*.  At the Associate tier the candidate understands the sovereign meaning of this concept, locates it in `KoreChain`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `SlashingLedger` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `SlashingLedger` with `ValidatorDossier` because both appear in `KoreChain`. They are distinct: `SlashingLedger` is forfeiture record for validator misbehaviour while `ValidatorDossier` is canonical dossier covering legal entity, custody, insurance.


### 5.6 `DoubleSignGuard`

**Definition.** Detector preventing double-signing across forks.

**Doctrinal anchor.** `DoubleSignGuard` satisfies the pillar *'Disaster recovery with deterministic replay.'*.  At the Associate tier the candidate understands the sovereign meaning of this concept, locates it in `KoreMesh (validator transport)`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `DoubleSignGuard` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `DoubleSignGuard` with `AttestationGossip` because both appear in `KoreMesh (validator transport)`. They are distinct: `DoubleSignGuard` is detector preventing double-signing across forks while `AttestationGossip` is peer gossip channel carrying attestations across mesh.


### 5.7 `SafetyLivenessPair`

**Definition.** Invariant pair observed on every block proposal.

**Doctrinal anchor.** `SafetyLivenessPair` satisfies the pillar *'Genesis pipeline — stage-gated validator activation.'*.  At the Associate tier the candidate understands the sovereign meaning of this concept, locates it in `KoreChain.Validators`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `SafetyLivenessPair` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `SafetyLivenessPair` with `ConsensusReplay` because both appear in `KoreChain.Validators`. They are distinct: `SafetyLivenessPair` is invariant pair observed on every block proposal while `ConsensusReplay` is deterministic replay tool for post-incident forensics.


### 5.8 `ValidatorDossier`

**Definition.** Canonical dossier covering legal entity, custody, insurance.

**Doctrinal anchor.** `ValidatorDossier` satisfies the pillar *'BFT quorum maths and threshold-signature operation.'*.  At the Associate tier the candidate understands the sovereign meaning of this concept, locates it in `KoreChain`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `ValidatorDossier` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `ValidatorDossier` with `CheckpointManifest` because both appear in `KoreChain`. They are distinct: `ValidatorDossier` is canonical dossier covering legal entity, custody, insurance while `CheckpointManifest` is committed checkpoint block enforced every N epochs.


### 5.9 `AttestationGossip`

**Definition.** Peer gossip channel carrying attestations across mesh.

**Doctrinal anchor.** `AttestationGossip` satisfies the pillar *'Epoch rotation and key hygiene.'*.  At the Associate tier the candidate understands the sovereign meaning of this concept, locates it in `KoreMesh (validator transport)`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `AttestationGossip` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `AttestationGossip` with `BondSlashSchedule` because both appear in `KoreMesh (validator transport)`. They are distinct: `AttestationGossip` is peer gossip channel carrying attestations across mesh while `BondSlashSchedule` is economic penalty schedule tied to offence severity.


### 5.10 `ConsensusReplay`

**Definition.** Deterministic replay tool for post-incident forensics.

**Doctrinal anchor.** `ConsensusReplay` satisfies the pillar *'Slashing conditions and forfeiture ledger.'*.  At the Associate tier the candidate understands the sovereign meaning of this concept, locates it in `KoreChain.Validators`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `ConsensusReplay` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `ConsensusReplay` with `FinalityCertificate` because both appear in `KoreChain.Validators`. They are distinct: `ConsensusReplay` is deterministic replay tool for post-incident forensics while `FinalityCertificate` is quorum-signed finality artefact for external consumers.


### 5.11 `CheckpointManifest`

**Definition.** Committed checkpoint block enforced every N epochs.

**Doctrinal anchor.** `CheckpointManifest` satisfies the pillar *'Validator observability — DriftScore, QuestLedger.'*.  At the Associate tier the candidate understands the sovereign meaning of this concept, locates it in `KoreChain`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `CheckpointManifest` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `CheckpointManifest` with `ValidatorUptimeSLO` because both appear in `KoreChain`. They are distinct: `CheckpointManifest` is committed checkpoint block enforced every N epochs while `ValidatorUptimeSLO` is 99.95 % block-signing availability SLO per epoch.


### 5.12 `BondSlashSchedule`

**Definition.** Economic penalty schedule tied to offence severity.

**Doctrinal anchor.** `BondSlashSchedule` satisfies the pillar *'Disaster recovery with deterministic replay.'*.  At the Associate tier the candidate understands the sovereign meaning of this concept, locates it in `KoreMesh (validator transport)`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `BondSlashSchedule` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `BondSlashSchedule` with `EpochRetroAttestation` because both appear in `KoreMesh (validator transport)`. They are distinct: `BondSlashSchedule` is economic penalty schedule tied to offence severity while `EpochRetroAttestation` is end-of-epoch retrospective attestation of duties performed.



## 6. Regulatory Framework

### 6.1 BIS Principles for Financial Market Infrastructures

The Kore Nation is obligated under *BIS Principles for Financial Market Infrastructures* to maintain sovereign evidence of every operation performed within the Validator Operations corridor. At the Associate tier, candidates must know which operations require evidence under this standard, what form that evidence must take, and how long it must be retained.

The practical implication for `KoreChain.Validators` operators is that every state transition must produce a signed record satisfying this anchor's requirements before it is considered sovereign evidence. A record with `anchor_pending=true` beyond the SLO triggers automatic escalation to `CASE_ELEVATED`.


### 6.2 MAS Notice PSN02 (PT & DPT operators)

The Kore Nation is obligated under *MAS Notice PSN02 (PT & DPT operators)* to maintain sovereign evidence of every operation performed within the Validator Operations corridor. At the Associate tier, candidates must know which operations require evidence under this standard, what form that evidence must take, and how long it must be retained.

The practical implication for `KoreChain` operators is that every state transition must produce a signed record satisfying this anchor's requirements before it is considered sovereign evidence. A record with `anchor_pending=true` beyond the SLO triggers automatic escalation to `CASE_ELEVATED`.


### 6.3 ISO/IEC 27035 (Incident management)

The Kore Nation is obligated under *ISO/IEC 27035 (Incident management)* to maintain sovereign evidence of every operation performed within the Validator Operations corridor. At the Associate tier, candidates must know which operations require evidence under this standard, what form that evidence must take, and how long it must be retained.

The practical implication for `KoreMesh (validator transport)` operators is that every state transition must produce a signed record satisfying this anchor's requirements before it is considered sovereign evidence. A record with `anchor_pending=true` beyond the SLO triggers automatic escalation to `CASE_ELEVATED`.


### 6.4 SOC 2 Type II

The Kore Nation is obligated under *SOC 2 Type II* to maintain sovereign evidence of every operation performed within the Validator Operations corridor. At the Associate tier, candidates must know which operations require evidence under this standard, what form that evidence must take, and how long it must be retained.

The practical implication for `KoreChain.Validators` operators is that every state transition must produce a signed record satisfying this anchor's requirements before it is considered sovereign evidence. A record with `anchor_pending=true` beyond the SLO triggers automatic escalation to `CASE_ELEVATED`.


### 6.5 IOSCO Principles for the oversight of ETN/ETP markets

The Kore Nation is obligated under *IOSCO Principles for the oversight of ETN/ETP markets* to maintain sovereign evidence of every operation performed within the Validator Operations corridor. At the Associate tier, candidates must know which operations require evidence under this standard, what form that evidence must take, and how long it must be retained.

The practical implication for `KoreChain` operators is that every state transition must produce a signed record satisfying this anchor's requirements before it is considered sovereign evidence. A record with `anchor_pending=true` beyond the SLO triggers automatic escalation to `CASE_ELEVATED`.



## 7. Worked Exemplars

### 7.1 Normal-path exemplar

**Scenario.** A candidate submits a signed envelope to `KoreChain.Validators` requesting a `GenesisPipeline` operation within corridor `corridor:sandbox:validator-operations-a`.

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

**Scenario.** An operation requires `GenesisPipeline` in `KoreChain.Validators` and `BFTQuorum` in `KoreMesh (validator transport)` to complete atomically. `KoreChain.Validators` succeeds; `KoreMesh (validator transport)` fails.

**Observed path.**

1. `KoreChain.Validators` writes the `GenesisPipeline` record with `state_code=1`.
2. `KoreMesh (validator transport)` rejects the `BFTQuorum` operation with `reason=validation_gap`.
3. The composite operation enters `state_code=5` (STUCK).
4. A Sovereign Auditor is notified via `CASE_ELEVATED`.
5. The Auditor reviews both records, confirms the `KoreChain.Validators` operation is valid, and manually invokes the `SovereignIntervention` recovery path to unwind the stuck state.
6. Both records are updated to `state_code=3` (CANCELLED) with the Auditor's persona reference and the intervention anchor on KoreChain.

**Doctrinal note.** Cross-module atomicity is a sovereign obligation. A partially-completed operation is never acceptable as a completed operation, even if one leg was successful.


## 8. Assessment Architecture

| Surface | Weight | Notes |
|---|---:|---|
| Written examination | 60% | Closed-book sovereign written paper |
| Laboratory corridor assessment | 30% | Corridor, case, or workshop evaluation |
| Viva / case defence | 10% | Oral defence anchored to evidence and doctrine |

- Pass threshold: **60%** aggregate.
- Distinction threshold: **80%** aggregate.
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

The Validator Operations Associate credential establishes the sovereign floor for correct handling of the track's real subsystems, regulatory anchors, and evidence surfaces. The holder is examined on attributable understanding — not on decorative familiarity — and is expected to preserve that standard in every corridor act for the lifetime of the credential.

The candidate who holds this credential has demonstrated, under sovereign examination conditions, understanding of `GenesisPipeline`, `ValidatorKeyHierarchy`, `BFTQuorum`, and the full track doctrine as described in this handbook. That understanding is the credential.

---

## 10. Concept-to-Pillar Knowledge Matrix

The following matrix maps every named concept in the Validator Operations track to its anchor module, sovereign pillar, and primary regulatory anchor. At the Associate tier, candidates must be able to match each concept to its module and pillar; the regulatory anchor mapping is examinable at recognition level.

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

Associates who can reproduce this matrix accurately under timed conditions are well-positioned for the examination Part A short-answer questions.


## 11. Evidence Retention Reference

All sovereign evidence in the Validator Operations corridor has a minimum retention period. Associates must know the retention period and governing anchor for each evidence class at recognition level.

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

The minimum retention period of 2555 days (7 years) is the sovereign floor. Retention past this minimum is required when an extension trigger is active.


## 12. Epoch Rotation — Introductory Reference

An epoch rotation marks the boundary between two consecutive epochs on KoreChain. At each epoch boundary, the validator set may change, validator keys are rotated, and all attestations for the new epoch must be produced with the new epoch key. Associates must understand what an epoch rotation is and what evidence it produces; the operational drill is covered at the Practitioner tier.

### 12.1 What happens at an epoch boundary

At epoch boundary block height B:
1. `KoreChain.Validators` writes an `EpochRotation` record for the completed epoch with the epoch number, the validator set hash, and the aggregate BFTQuorum signature.
2. The new epoch key (from `ValidatorKeyHierarchy`) becomes active; the old epoch key is retired.
3. All validators in the new epoch must attest the boundary block using the new epoch key.
4. If a validator misses the boundary attestation, an `EpochRetroAttestation` record is required within 12 hours.
5. The `EpochRotation` record is anchored on KoreChain within 90 seconds.

### 12.2 Evidence produced

Each epoch rotation produces the following evidence records:

| Record | Module | Minimum retention |
|---|---|---|
| `EpochRotation` boundary record | KoreChain.Validators | 2555 days |
| `ValidatorKeyHierarchy` key-commitment record | KoreChain.Validators | 2555 days |
| `BFTQuorum` boundary signature record | KoreChain.Validators | 2555 days |
| `EpochRetroAttestation` (if applicable) | KoreChain.Validators | 2555 days |

A missing `EpochRotation` record is an evidence gap and is classified as a finding by the Sovereign Auditor. Associates who encounter a missing record must escalate to the on-call practitioner-tier operator without delay.


## 13. Genesis Pipeline — Stage-Gate Overview

The `GenesisPipeline` activates a new validator through a sequence of mandatory stage gates. Associates must recognise the stages and understand why each exists; the detailed operational drill is covered at higher tiers.

| Stage | Name | Purpose |
|---|---|---|
| 0 | Application | Operator submits `ValidatorDossier`; gateway validates LICK signature |
| 1 | Identity | Academy Registrar verifies legal-entity record against MAS Notice PSN02 register |
| 2 | HSM commissioning | HSM slot allocated; root key generated; key attestation produced |
| 3 | Epoch key generation | Epoch key generated in HSM; key commitment record written |
| 4 | Quorum inclusion | Validator added to `BFTQuorum` for activation epoch |
| 5 | Activation | Activation record written; `FinalityCertificate` issued; validator transitions to ACTIVE |

Each stage produces a signed record on KoreChain.Validators. A validator cannot proceed past a stage without the previous stage's record being in `state_code=1` (ACCEPTED). A validator stranded at `state_code=5` (STUCK) requires `SovereignIntervention`.


## 14. Worked Conceptual Exemplar

This section presents a short worked exemplar to illustrate how named concepts interact in a production-equivalent scenario.

**Scenario.** A new validator completes the genesis pipeline and attests its first block in epoch 42.

1. Stage 5 of the `GenesisPipeline` writes an activation record on KoreChain.Validators with `state_code=1`.
2. The `ValidatorKeyHierarchy` epoch-42 key is committed to HSM; the commitment record is written with `anchor_tx_id` populated.
3. The validator attests block height 42001 (the first block of epoch 42); its attestation is propagated via `AttestationGossip` across KoreMesh.
4. `BFTQuorum` verifies the aggregate signature for block 42001; the signature record is written with `state_code=1`.
5. `KoreChain` issues a `FinalityCertificate` for block 42001; the certificate is anchored with `anchor_tx_id` populated.
6. The validator's `ValidatorDossier` is updated with the activation epoch and the first-attestation evidence reference.

The `DriftScore` for this validator starts at its baseline in epoch 42. If the validator misses any block attestation, the `DriftScore` decays; if it falls below the `ValidatorUptimeSLO` floor, a Sentinel alert is raised.


## 15. Associate-Tier Competency Framework

The Associate tier requires a pass threshold of 65% and a distinction threshold of 82%. At the Associate tier, distinction is awarded for accurate recognition and precise naming across all fifteen concepts, combined with the ability to explain the sovereign consequence of each concept's absence.

### 15.1 Distinction indicators

1. All fifteen concepts named correctly with module and pillar linkage.
2. At least one regulatory anchor cited correctly per examination answer.
3. `state_code` values used correctly in scenario answers.
4. Escalation path named correctly for each failure-mode scenario.
5. Bond of Honour obligation referenced in at least one substantive answer.

### 15.2 Pass indicators

1. At least twelve of fifteen concepts named correctly.
2. Module linkage correct for all named concepts.
3. At least one regulatory anchor per answer where anchors are relevant.
4. `state_code` values referenced without error in at least 60% of scenario answers.

### 15.3 Common fail patterns

1. Confusing `EpochRotation` (periodic epoch boundary) with `GenesisPipeline` (validator activation).
2. Treating `SlashingLedger` entries as reversible without `SovereignIntervention`.
3. Describing the BFTQuorum threshold as a simple majority (50%+1) rather than ⌈2N/3⌉+1.
4. Omitting the `anchor_tx_id` consequence when discussing evidence completeness.


## 16. Candidate Preparation Schedule

The following schedule guides Associate-tier candidates through the 14-week programme.

| Week | Handbook focus | Lab exercise | Case study | Exam element |
|---|---|---|---|---|
| 1 | §1–3 (Abstract, Pillars, Doctrine) | L-01 GenesisPipeline activation | C-01 | Part A Q.01–Q.05 |
| 2 | §4.1 KoreChain.Validators | L-02 ValidatorKeyHierarchy | C-02 | Part A Q.06–Q.10 |
| 3 | §4.2 KoreChain | L-03 BFTQuorum threshold test | C-03 | Part A Q.11–Q.15 |
| 4 | §4.3 KoreMesh (validator transport) | L-04 AttestationGossip inspection | C-04 | Part A Q.16–Q.20 |
| 5 | §5 (Concepts: SlashingLedger, DoubleSignGuard) | L-05 SlashingLedger recognition | C-05 | Part B scenario 1 |
| 6 | §6 Regulatory standards (BIS, MAS PSN02) | L-06 ValidatorDossier exercise | C-06 | Part B scenario 2 |
| 7 | §6 Regulatory standards (ISO 27035, SOC 2, IOSCO) | L-07 Evidence escalation drill | C-07 | Part B scenario 3 |
| 8 | §7 Worked exemplars | L-08 Cross-module recognition | C-08 | Part C artefact 1 |
| 9 | §10 Knowledge matrix | L-09 Matrix recall drill | C-09 | Part C artefact 2 |
| 10 | §11 Evidence retention | L-10 Retention recognition | C-10 | Part C artefact 3 |
| 11 | §12 Epoch rotation overview | L-11 Epoch rotation recognition | C-11 | Part D essay draft |
| 12 | §13 Genesis pipeline overview | L-12 Stage-gate identification | C-12 | Part A revision |
| 13 | §14–15 Exemplar and competency | L-13 Evidence bundle assembly | C-13, C-14 | Part B revision |
| 14 | §17–18 Cross-module / self-assessment | Final revision | C-15 | Mock examination |


## 17. Cross-Module Evidence Dependencies

Associates must recognise that some findings require evidence from more than one module. The following table is examinable at recognition level.

| Finding type | Primary evidence module | Supporting evidence module |
|---|---|---|
| GenesisPipeline stage-gate failure | KoreChain.Validators | KoreChain (activation anchor) |
| BFTQuorum below-threshold block | KoreChain.Validators | KoreChain (finality question) |
| EpochRotation key commitment missing | KoreChain.Validators | KoreChain (epoch block evidence) |
| SlashingLedger double-sign entry | KoreChain.Validators | KoreMesh (attestation gossip logs) |
| FinalityCertificate missing | KoreChain | KoreChain.Validators (BFTQuorum record) |
| ValidatorUptimeSLO breach | KoreChain.Validators | KoreMesh (mesh connectivity logs) |


## 18. Pre-Examination Self-Assessment Checklist

Complete this checklist in writing before the examination sitting. Each unanswered item is a preparation gap.

1. Can you state the seven sovereign pillars from memory, in order?
2. Can you match each of the fifteen named concepts to its module?
3. Can you define `GenesisPipeline` in one sentence?
4. Can you define `BFTQuorum` and state the quorum formula (⌈2N/3⌉+1)?
5. Can you describe the five epoch-boundary events in §12.1 in order?
6. Can you state the six stage-gate stages in §13 in order?
7. Can you state the five regulatory anchors for this track?
8. Can you state the `state_code` enum values (REJECTED=0, ACCEPTED=1, CANCELLED=3, STUCK=5)?
9. Can you explain what `anchor_tx_id=null` means for evidence admissibility?
10. Can you explain the difference between `DriftScore` and `ValidatorUptimeSLO`?
11. Can you name the minimum retention period for a `SlashingLedger` entry?
12. Can you explain what `EpochRetroAttestation` is and when it is required?
13. Can you define `DoubleSignGuard` and explain its sovereign role?
14. Can you describe the escalation path when `CASE_ELEVATED` is opened in Sentinel?
15. Can you explain what the Bond of Honour requires of an Associate-tier operator?
16. Can you state which concept governs disaster recovery (ConsensusReplay and CheckpointManifest)?
17. Can you define `ValidatorDossier` and explain its MAS Notice PSN02 obligation?
18. Can you name three fail patterns from §15.3 that will place a response below the pass threshold?

*End of handbook.*
