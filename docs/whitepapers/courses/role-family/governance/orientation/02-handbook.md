# Role Family — Governance Family — Orientation (KN-RF-GOV) — Student Handbook

## 1. Abstract

This student handbook is the sovereign institutional textbook for the Role Family Governance Family Orientation credential (`KN-RF-GOV`). It is authored from the production codebase and sovereign operating doctrine of the Kore Nation. The handbook carries candidates from prerequisite literacy to doctrinal and practical competence at the Orientation tier.

The handbook covers the anchor modules — KoreNation (governance fabric), KoreID (governance plane), Sentinel (enforcement lane) — and the sovereign doctrine that binds them. Every concept is anchored to a named subsystem; every claim is referenced to production code or a sovereign standard. The handbook is the examiner's marking reference and the candidate's study text throughout the programme.

The handbook is part of the six-artefact credential pack: `01-syllabus.md`, `02-handbook.md` (this document), `03-lab-runbook.md`, `04-mock-exam.md`, `05-case-scenarios.md`, and `06-instructor-guide.md`. All six artefacts together form the credential pack.

The handbook adopts sovereign institutional prose: third-person, formal present tense, British English. Commands appear in fenced code blocks; state machines and role matrices appear as tables; doctrinal statements appear as numbered lists.

## 2. Sovereign Pillars

1. Sovereign doctrine authoring and ratification.
2. Bond of Honour issuance, retention, and revocation.
3. Quorum maths for sovereign approvals.
4. Appeals and Bond Court procedure.
5. Treaty making with external sovereign partners.
6. Governance transparency and public ledger posture.
7. Evidence must survive Board, regulator, and sovereign-auditor scrutiny.

## 3. Doctrinal Context

### 3.1 Why the handbook is authored

The Kore Nation operates the Governance Family corridor as a sovereign instrument — not a commercial offering, not an experiment, but a fiduciary instrument of sovereign settlement. The sovereign posture requires that operators understand, doctrinally, what they do when they act on this corridor: not merely which commands they execute, but what sovereign obligations those commands discharge.

The handbook exists to inculcate that doctrinal understanding. The Board of Examiners marks candidates against it; faculty calibrate rubric against it; regulators observe its fidelity to the production codebase. No deviation from the handbook's doctrine is acceptable in examination or in production.

### 3.2 The Governance Family track

The Governance Family track: *Sets doctrine, approves sovereign actions, and holds the Bond of Honour.*

Its anchor modules are KoreNation (governance fabric), KoreID (governance plane), Sentinel (enforcement lane). Its governing concepts include `RoleClaim (GOV)`, `DoctrineEnvelope`, `SovereignQuorum`, `BondOfHonour`, `AppealDossier`, `RatificationLedger` and related production surfaces. Its regulatory anchors are: OECD Principles of Corporate Governance; Basel Committee — Corporate governance principles for banks; ISO 37001 (Anti-bribery management); ISO 37301 (Compliance management); UN Convention against Corruption.

The track is one of the four role families in the Role Family programme. Each track has its own credential ladder (`orientation`); the Orientation tier is one step in that ladder.

### 3.3 Failure modes guarded against

The handbook is structured in part defensively — organised around the failure modes the Kore Nation guards against in this track:

- **RoleClaim (GOV) mishandling.** KoreID JSON claim marking a principal as Governance family. Incorrect handling produces evidence gaps that survive as Board findings.
- **DoctrineEnvelope mishandling.** Signed doctrinal document ratified by the governing quorum. Incorrect handling produces evidence gaps that survive as Board findings.
- **SovereignQuorum mishandling.** Quorum definition per approval category. Incorrect handling produces evidence gaps that survive as Board findings.
- **BondOfHonour mishandling.** Sovereign bond document signed by principals. Incorrect handling produces evidence gaps that survive as Board findings.
- **AppealDossier mishandling.** Bond Court appeal dossier with full evidentiary chain. Incorrect handling produces evidence gaps that survive as Board findings.
- **RatificationLedger mishandling.** Append-only ledger of doctrinal ratifications. Incorrect handling produces evidence gaps that survive as Board findings.

Each failure mode has a defending discipline; each discipline has a named subsystem; each subsystem is covered in the module deep-dives below.

### 3.4 Regulatory posture

The track is anchored to the following sovereign standards:

1. OECD Principles of Corporate Governance
2. Basel Committee — Corporate governance principles for banks
3. ISO 37001 (Anti-bribery management)
4. ISO 37301 (Compliance management)
5. UN Convention against Corruption

The Orientation tier requires familiarity with all anchors; higher tiers require the ability to defend compliance posture in writing or viva. No operation on this corridor is exempt from the regulatory framework.

## 4. Module Deep-Dives

### 4.1 KoreNation (governance fabric)

#### 4.1.1 Purpose and charter

`KoreNation (governance fabric)` is the sovereign control surface within the Governance Family track responsible for koreID JSON claim marking a principal as Governance family.  Its charter is to make `RoleClaim (GOV)` and related corridor evidence attributable, reviewable, and governable within the posture:

> "Sovereign doctrine authoring and ratification."

Every production action on `KoreNation (governance fabric)` is LICK-signed, timestamped, and anchored on KoreChain within the sovereign evidence SLO (90 seconds for write operations; 300 seconds for batch compactions). No operation completes without an anchor reference except under a documented sovereign compaction-lag waiver.

#### 4.1.2 Subsystems and named components

- **DoctrineEnvelope service surface.** Signed doctrinal document ratified by the governing quorum.
- **SovereignQuorum service surface.** Quorum definition per approval category.
- **BondOfHonour service surface.** Sovereign bond document signed by principals.
- **AppealDossier service surface.** Bond Court appeal dossier with full evidentiary chain.
- **RatificationLedger service surface.** Append-only ledger of doctrinal ratifications.
- **TreatyInstrument service surface.** External treaty instrument with counterparty state.

#### 4.1.3 Canonical data model

| Field | Type | Meaning | Retention |
|---|---|---|---|
| `korenation_gov_id` | UUIDv4 PK | Primary identifier | 7 years |
| `corridor_ref` | varchar(64) | Corridor or routing reference | 7 years |
| `persona_ref` | varchar(128) | Responsible persona handle | 7 years |
| `state_code` | smallint | Canonical state ordinal | 7 years |
| `evidence_ref` | varchar(256) | Signed artefact or witness record pointer | 7 years |
| `anchor_tx_id` | varchar(128) | KoreChain anchor transaction reference | 7 years |
| `anchor_pending` | boolean | True if anchor SLO not yet met | 7 years |
| `recorded_at` | timestamptz | Timestamp of capture or state change | 7 years |

#### 4.1.4 Sovereign API surfaces

- `GET /v1/governance/korenation_governance_fabric/status`
- `GET /v1/governance/korenation_governance_fabric/evidence/{id}`
- `POST /v1/governance/korenation_governance_fabric/review`
- `POST /v1/governance/korenation_governance_fabric/attest`
- `POST /v1/governance/korenation_governance_fabric/anchor`

All endpoints require a valid LICK-signed `Authorization` header and an `X-Kore-Corridor` header matching the caller's entitlement scope. Requests lacking either header are refused with HTTP 401 and a Sentinel `CASE_OPEN`.

#### 4.1.5 `DoctrineEnvelope` in context

`DoctrineEnvelope` represents: *Signed doctrinal document ratified by the governing quorum.*

Within `KoreNation (governance fabric)`, `DoctrineEnvelope` makes the track's evidence and control surfaces reviewable during a Board or regulator inspection. At the Orientation tier, candidates must be able to:

1. Locate a `DoctrineEnvelope` record in the sovereign audit trail within three minutes of a panel request.
2. Explain which doctrinal pillar the record satisfies.
3. Defend the evidence provenance without reference to a colleague or external notes.

#### 4.1.6 `SovereignQuorum` as governance surface

`SovereignQuorum` represents: *Quorum definition per approval category.*

At the Orientation tier the candidate recognises `SovereignQuorum` when it appears in a viva scenario and can describe its relationship to the broader Governance Family governance surface, including the naming of the relevant module, the state code, and the doctrinal pillar.


### 4.2 KoreID (governance plane)

#### 4.2.1 Purpose and charter

`KoreID (governance plane)` is the sovereign control surface within the Governance Family track responsible for signed doctrinal document ratified by the governing quorum.  Its charter is to make `DoctrineEnvelope` and related corridor evidence attributable, reviewable, and governable within the posture:

> "Bond of Honour issuance, retention, and revocation."

Every production action on `KoreID (governance plane)` is LICK-signed, timestamped, and anchored on KoreChain within the sovereign evidence SLO (90 seconds for write operations; 300 seconds for batch compactions). No operation completes without an anchor reference except under a documented sovereign compaction-lag waiver.

#### 4.2.2 Subsystems and named components

- **SovereignQuorum service surface.** Quorum definition per approval category.
- **BondOfHonour service surface.** Sovereign bond document signed by principals.
- **AppealDossier service surface.** Bond Court appeal dossier with full evidentiary chain.
- **RatificationLedger service surface.** Append-only ledger of doctrinal ratifications.
- **TreatyInstrument service surface.** External treaty instrument with counterparty state.
- **GovernanceBallot service surface.** Ballot record for sovereign votes.

#### 4.2.3 Canonical data model

| Field | Type | Meaning | Retention |
|---|---|---|---|
| `koreid_governa_id` | UUIDv4 PK | Primary identifier | 7 years |
| `corridor_ref` | varchar(64) | Corridor or routing reference | 7 years |
| `persona_ref` | varchar(128) | Responsible persona handle | 7 years |
| `state_code` | smallint | Canonical state ordinal | 7 years |
| `evidence_ref` | varchar(256) | Signed artefact or witness record pointer | 7 years |
| `anchor_tx_id` | varchar(128) | KoreChain anchor transaction reference | 7 years |
| `anchor_pending` | boolean | True if anchor SLO not yet met | 7 years |
| `recorded_at` | timestamptz | Timestamp of capture or state change | 7 years |

#### 4.2.4 Sovereign API surfaces

- `GET /v1/governance/koreid_governance_plane/status`
- `GET /v1/governance/koreid_governance_plane/evidence/{id}`
- `POST /v1/governance/koreid_governance_plane/review`
- `POST /v1/governance/koreid_governance_plane/attest`
- `POST /v1/governance/koreid_governance_plane/anchor`

All endpoints require a valid LICK-signed `Authorization` header and an `X-Kore-Corridor` header matching the caller's entitlement scope. Requests lacking either header are refused with HTTP 401 and a Sentinel `CASE_OPEN`.

#### 4.2.5 `SovereignQuorum` in context

`SovereignQuorum` represents: *Quorum definition per approval category.*

Within `KoreID (governance plane)`, `SovereignQuorum` makes the track's evidence and control surfaces reviewable during a Board or regulator inspection. At the Orientation tier, candidates must be able to:

1. Locate a `SovereignQuorum` record in the sovereign audit trail within three minutes of a panel request.
2. Explain which doctrinal pillar the record satisfies.
3. Defend the evidence provenance without reference to a colleague or external notes.

#### 4.2.6 `BondOfHonour` as governance surface

`BondOfHonour` represents: *Sovereign bond document signed by principals.*

At the Orientation tier the candidate recognises `BondOfHonour` when it appears in a viva scenario and can describe its relationship to the broader Governance Family governance surface, including the naming of the relevant module, the state code, and the doctrinal pillar.


### 4.3 Sentinel (enforcement lane)

#### 4.3.1 Purpose and charter

`Sentinel (enforcement lane)` is the sovereign control surface within the Governance Family track responsible for quorum definition per approval category.  Its charter is to make `SovereignQuorum` and related corridor evidence attributable, reviewable, and governable within the posture:

> "Quorum maths for sovereign approvals."

Every production action on `Sentinel (enforcement lane)` is LICK-signed, timestamped, and anchored on KoreChain within the sovereign evidence SLO (90 seconds for write operations; 300 seconds for batch compactions). No operation completes without an anchor reference except under a documented sovereign compaction-lag waiver.

#### 4.3.2 Subsystems and named components

- **BondOfHonour service surface.** Sovereign bond document signed by principals.
- **AppealDossier service surface.** Bond Court appeal dossier with full evidentiary chain.
- **RatificationLedger service surface.** Append-only ledger of doctrinal ratifications.
- **TreatyInstrument service surface.** External treaty instrument with counterparty state.
- **GovernanceBallot service surface.** Ballot record for sovereign votes.
- **RevocationDecree service surface.** Sovereign revocation decree for a principal.

#### 4.3.3 Canonical data model

| Field | Type | Meaning | Retention |
|---|---|---|---|
| `sentinel_enfor_id` | UUIDv4 PK | Primary identifier | 7 years |
| `corridor_ref` | varchar(64) | Corridor or routing reference | 7 years |
| `persona_ref` | varchar(128) | Responsible persona handle | 7 years |
| `state_code` | smallint | Canonical state ordinal | 7 years |
| `evidence_ref` | varchar(256) | Signed artefact or witness record pointer | 7 years |
| `anchor_tx_id` | varchar(128) | KoreChain anchor transaction reference | 7 years |
| `anchor_pending` | boolean | True if anchor SLO not yet met | 7 years |
| `recorded_at` | timestamptz | Timestamp of capture or state change | 7 years |

#### 4.3.4 Sovereign API surfaces

- `GET /v1/governance/sentinel_enforcement_lane/status`
- `GET /v1/governance/sentinel_enforcement_lane/evidence/{id}`
- `POST /v1/governance/sentinel_enforcement_lane/review`
- `POST /v1/governance/sentinel_enforcement_lane/attest`
- `POST /v1/governance/sentinel_enforcement_lane/anchor`

All endpoints require a valid LICK-signed `Authorization` header and an `X-Kore-Corridor` header matching the caller's entitlement scope. Requests lacking either header are refused with HTTP 401 and a Sentinel `CASE_OPEN`.

#### 4.3.5 `BondOfHonour` in context

`BondOfHonour` represents: *Sovereign bond document signed by principals.*

Within `Sentinel (enforcement lane)`, `BondOfHonour` makes the track's evidence and control surfaces reviewable during a Board or regulator inspection. At the Orientation tier, candidates must be able to:

1. Locate a `BondOfHonour` record in the sovereign audit trail within three minutes of a panel request.
2. Explain which doctrinal pillar the record satisfies.
3. Defend the evidence provenance without reference to a colleague or external notes.

#### 4.3.6 `AppealDossier` as governance surface

`AppealDossier` represents: *Bond Court appeal dossier with full evidentiary chain.*

At the Orientation tier the candidate recognises `AppealDossier` when it appears in a viva scenario and can describe its relationship to the broader Governance Family governance surface, including the naming of the relevant module, the state code, and the doctrinal pillar.



## 5. Concept Dictionary

### 5.1 `RoleClaim (GOV)`

**Definition.** KoreID JSON claim marking a principal as Governance family.

**Doctrinal anchor.** `RoleClaim (GOV)` satisfies the pillar *'Sovereign doctrine authoring and ratification.'*.  At the Orientation tier the candidate understands the sovereign meaning of this concept, locates it in `KoreNation (governance fabric)`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `RoleClaim (GOV)` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `RoleClaim (GOV)` with `DoctrineEnvelope` because both appear in `KoreNation (governance fabric)`. They are distinct: `RoleClaim (GOV)` is koreID JSON claim marking a principal as Governance family while `DoctrineEnvelope` is signed doctrinal document ratified by the governing quorum..


### 5.2 `DoctrineEnvelope`

**Definition.** Signed doctrinal document ratified by the governing quorum.

**Doctrinal anchor.** `DoctrineEnvelope` satisfies the pillar *'Bond of Honour issuance, retention, and revocation.'*.  At the Orientation tier the candidate understands the sovereign meaning of this concept, locates it in `KoreID (governance plane)`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `DoctrineEnvelope` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `DoctrineEnvelope` with `SovereignQuorum` because both appear in `KoreID (governance plane)`. They are distinct: `DoctrineEnvelope` is signed doctrinal document ratified by the governing quorum while `SovereignQuorum` is quorum definition per approval category..


### 5.3 `SovereignQuorum`

**Definition.** Quorum definition per approval category.

**Doctrinal anchor.** `SovereignQuorum` satisfies the pillar *'Quorum maths for sovereign approvals.'*.  At the Orientation tier the candidate understands the sovereign meaning of this concept, locates it in `Sentinel (enforcement lane)`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `SovereignQuorum` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `SovereignQuorum` with `BondOfHonour` because both appear in `Sentinel (enforcement lane)`. They are distinct: `SovereignQuorum` is quorum definition per approval category while `BondOfHonour` is sovereign bond document signed by principals..


### 5.4 `BondOfHonour`

**Definition.** Sovereign bond document signed by principals.

**Doctrinal anchor.** `BondOfHonour` satisfies the pillar *'Appeals and Bond Court procedure.'*.  At the Orientation tier the candidate understands the sovereign meaning of this concept, locates it in `KoreNation (governance fabric)`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `BondOfHonour` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `BondOfHonour` with `AppealDossier` because both appear in `KoreNation (governance fabric)`. They are distinct: `BondOfHonour` is sovereign bond document signed by principals while `AppealDossier` is bond Court appeal dossier with full evidentiary chain..


### 5.5 `AppealDossier`

**Definition.** Bond Court appeal dossier with full evidentiary chain.

**Doctrinal anchor.** `AppealDossier` satisfies the pillar *'Treaty making with external sovereign partners.'*.  At the Orientation tier the candidate understands the sovereign meaning of this concept, locates it in `KoreID (governance plane)`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `AppealDossier` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `AppealDossier` with `RatificationLedger` because both appear in `KoreID (governance plane)`. They are distinct: `AppealDossier` is bond Court appeal dossier with full evidentiary chain while `RatificationLedger` is append-only ledger of doctrinal ratifications..


### 5.6 `RatificationLedger`

**Definition.** Append-only ledger of doctrinal ratifications.

**Doctrinal anchor.** `RatificationLedger` satisfies the pillar *'Governance transparency and public ledger posture.'*.  At the Orientation tier the candidate understands the sovereign meaning of this concept, locates it in `Sentinel (enforcement lane)`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `RatificationLedger` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `RatificationLedger` with `TreatyInstrument` because both appear in `Sentinel (enforcement lane)`. They are distinct: `RatificationLedger` is append-only ledger of doctrinal ratifications while `TreatyInstrument` is external treaty instrument with counterparty state..


### 5.7 `TreatyInstrument`

**Definition.** External treaty instrument with counterparty state.

**Doctrinal anchor.** `TreatyInstrument` satisfies the pillar *'Evidence must survive Board, regulator, and sovereign-auditor scrutiny.'*.  At the Orientation tier the candidate understands the sovereign meaning of this concept, locates it in `KoreNation (governance fabric)`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `TreatyInstrument` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `TreatyInstrument` with `GovernanceBallot` because both appear in `KoreNation (governance fabric)`. They are distinct: `TreatyInstrument` is external treaty instrument with counterparty state while `GovernanceBallot` is ballot record for sovereign votes..


### 5.8 `GovernanceBallot`

**Definition.** Ballot record for sovereign votes.

**Doctrinal anchor.** `GovernanceBallot` satisfies the pillar *'Sovereign doctrine authoring and ratification.'*.  At the Orientation tier the candidate understands the sovereign meaning of this concept, locates it in `KoreID (governance plane)`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `GovernanceBallot` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `GovernanceBallot` with `RevocationDecree` because both appear in `KoreID (governance plane)`. They are distinct: `GovernanceBallot` is ballot record for sovereign votes while `RevocationDecree` is sovereign revocation decree for a principal..


### 5.9 `RevocationDecree`

**Definition.** Sovereign revocation decree for a principal.

**Doctrinal anchor.** `RevocationDecree` satisfies the pillar *'Bond of Honour issuance, retention, and revocation.'*.  At the Orientation tier the candidate understands the sovereign meaning of this concept, locates it in `Sentinel (enforcement lane)`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `RevocationDecree` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `RevocationDecree` with `ConsentOfTheGoverned` because both appear in `Sentinel (enforcement lane)`. They are distinct: `RevocationDecree` is sovereign revocation decree for a principal while `ConsentOfTheGoverned` is recorded consent of the wider sovereign membership..


### 5.10 `ConsentOfTheGoverned`

**Definition.** Recorded consent of the wider sovereign membership.

**Doctrinal anchor.** `ConsentOfTheGoverned` satisfies the pillar *'Quorum maths for sovereign approvals.'*.  At the Orientation tier the candidate understands the sovereign meaning of this concept, locates it in `KoreNation (governance fabric)`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `ConsentOfTheGoverned` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `ConsentOfTheGoverned` with `GovernanceTransparencyReport` because both appear in `KoreNation (governance fabric)`. They are distinct: `ConsentOfTheGoverned` is recorded consent of the wider sovereign membership while `GovernanceTransparencyReport` is quarterly transparency report pack..


### 5.11 `GovernanceTransparencyReport`

**Definition.** Quarterly transparency report pack.

**Doctrinal anchor.** `GovernanceTransparencyReport` satisfies the pillar *'Appeals and Bond Court procedure.'*.  At the Orientation tier the candidate understands the sovereign meaning of this concept, locates it in `KoreID (governance plane)`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `GovernanceTransparencyReport` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `GovernanceTransparencyReport` with `EthicsCommitteeManifest` because both appear in `KoreID (governance plane)`. They are distinct: `GovernanceTransparencyReport` is quarterly transparency report pack while `EthicsCommitteeManifest` is signed manifest of ethics committee membership..


### 5.12 `EthicsCommitteeManifest`

**Definition.** Signed manifest of ethics committee membership.

**Doctrinal anchor.** `EthicsCommitteeManifest` satisfies the pillar *'Treaty making with external sovereign partners.'*.  At the Orientation tier the candidate understands the sovereign meaning of this concept, locates it in `Sentinel (enforcement lane)`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `EthicsCommitteeManifest` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `EthicsCommitteeManifest` with `SanctionedActionsLedger` because both appear in `Sentinel (enforcement lane)`. They are distinct: `EthicsCommitteeManifest` is signed manifest of ethics committee membership while `SanctionedActionsLedger` is ledger of sanctioned actions the governance family takes..



## 6. Regulatory Framework

### 6.1 OECD Principles of Corporate Governance

The Kore Nation is obligated under *OECD Principles of Corporate Governance* to maintain sovereign evidence of every operation performed within the Governance Family corridor. At the Orientation tier, candidates must know which operations require evidence under this standard, what form that evidence must take, and how long it must be retained.

The practical implication for `KoreNation (governance fabric)` operators is that every state transition must produce a signed record satisfying this anchor's requirements before it is considered sovereign evidence. A record with `anchor_pending=true` beyond the SLO triggers automatic escalation to `CASE_ELEVATED`.


### 6.2 Basel Committee — Corporate governance principles for banks

The Kore Nation is obligated under *Basel Committee — Corporate governance principles for banks* to maintain sovereign evidence of every operation performed within the Governance Family corridor. At the Orientation tier, candidates must know which operations require evidence under this standard, what form that evidence must take, and how long it must be retained.

The practical implication for `KoreID (governance plane)` operators is that every state transition must produce a signed record satisfying this anchor's requirements before it is considered sovereign evidence. A record with `anchor_pending=true` beyond the SLO triggers automatic escalation to `CASE_ELEVATED`.


### 6.3 ISO 37001 (Anti-bribery management)

The Kore Nation is obligated under *ISO 37001 (Anti-bribery management)* to maintain sovereign evidence of every operation performed within the Governance Family corridor. At the Orientation tier, candidates must know which operations require evidence under this standard, what form that evidence must take, and how long it must be retained.

The practical implication for `Sentinel (enforcement lane)` operators is that every state transition must produce a signed record satisfying this anchor's requirements before it is considered sovereign evidence. A record with `anchor_pending=true` beyond the SLO triggers automatic escalation to `CASE_ELEVATED`.


### 6.4 ISO 37301 (Compliance management)

The Kore Nation is obligated under *ISO 37301 (Compliance management)* to maintain sovereign evidence of every operation performed within the Governance Family corridor. At the Orientation tier, candidates must know which operations require evidence under this standard, what form that evidence must take, and how long it must be retained.

The practical implication for `KoreNation (governance fabric)` operators is that every state transition must produce a signed record satisfying this anchor's requirements before it is considered sovereign evidence. A record with `anchor_pending=true` beyond the SLO triggers automatic escalation to `CASE_ELEVATED`.


### 6.5 UN Convention against Corruption

The Kore Nation is obligated under *UN Convention against Corruption* to maintain sovereign evidence of every operation performed within the Governance Family corridor. At the Orientation tier, candidates must know which operations require evidence under this standard, what form that evidence must take, and how long it must be retained.

The practical implication for `KoreID (governance plane)` operators is that every state transition must produce a signed record satisfying this anchor's requirements before it is considered sovereign evidence. A record with `anchor_pending=true` beyond the SLO triggers automatic escalation to `CASE_ELEVATED`.



## 7. Worked Exemplars

### 7.1 Normal-path exemplar

**Scenario.** A candidate submits a signed envelope to `KoreNation (governance fabric)` requesting a `RoleClaim (GOV)` operation within corridor `corridor:sandbox:governance-or`.

**Observed path.**

1. Gateway validates the LICK signature; routes to `KoreNation (governance fabric)`.
2. `KoreNation (governance fabric)` validates the corridor entitlement against the persona handle.
3. The operation is accepted; a `RoleClaim (GOV)` record is written with `state_code=1`.
4. A KoreChain anchor is submitted; `anchor_tx_id` is populated within 90 seconds.
5. The caller receives HTTP 201 with the record identifier and anchor reference.

**Doctrinal note.** `RoleClaim (GOV)` (koreID JSON claim marking a principal as Governance family.) produces an evidence record that survives Board, regulator, and sovereign-auditor scrutiny. If step 4 times out, the record remains at `state_code=1` with `anchor_pending=true` until the compaction job resolves it.

---

### 7.2 Failure-mode exemplar

**Scenario.** A candidate submits a `DoctrineEnvelope` envelope to `KoreNation (governance fabric)` but the corridor is not whitelisted for the persona.

**Observed path.**

1. Gateway validates the LICK signature (passes).
2. `KoreNation (governance fabric)` validates corridor entitlement — fails; reason `corridor_not_whitelisted`.
3. HTTP 403 returned with reason body.
4. Sentinel opens `CASE_OPEN` on the persona.
5. The attempt is logged with `state_code=0` (REJECTED); no record written.

**Doctrinal note.** `DoctrineEnvelope` (signed doctrinal document ratified by the governing quorum.) must never transit on an unapproved corridor. The fail-closed posture means the operation is refused, not deferred.

---

### 7.3 Recovery exemplar

**Scenario.** A `SovereignQuorum` record has been written but the KoreChain anchor transaction timed out after 300 seconds.

**Observed path.**

1. `Sentinel (enforcement lane)` detects `anchor_pending=true` on the record during compaction.
2. The compaction job re-submits the anchor payload.
3. On success, `anchor_tx_id` is populated and `anchor_pending` cleared.
4. The compaction event is recorded in the audit log.
5. If re-submission fails three times, the record enters `anchor_failed` state; Sentinel opens `CASE_ELEVATED` for human review.

**Doctrinal note.** `SovereignQuorum` (quorum definition per approval category.) must always reach an anchored state before it is considered sovereign evidence. A `anchor_failed` record is not acceptable as evidence until resolved by a Sovereign Auditor.

---

### 7.4 Cross-module interaction exemplar

**Scenario.** An operation requires `RoleClaim (GOV)` in `KoreNation (governance fabric)` and `DoctrineEnvelope` in `Sentinel (enforcement lane)` to complete atomically. `KoreNation (governance fabric)` succeeds; `Sentinel (enforcement lane)` fails.

**Observed path.**

1. `KoreNation (governance fabric)` writes the `RoleClaim (GOV)` record with `state_code=1`.
2. `Sentinel (enforcement lane)` rejects the `DoctrineEnvelope` operation with `reason=validation_gap`.
3. The composite operation enters `state_code=5` (STUCK).
4. A Sovereign Auditor is notified via `CASE_ELEVATED`.
5. The Auditor reviews both records, confirms the `KoreNation (governance fabric)` operation is valid, and manually invokes the `SovereignIntervention` recovery path to unwind the stuck state.
6. Both records are updated to `state_code=3` (CANCELLED) with the Auditor's persona reference and the intervention anchor on KoreChain.

**Doctrinal note.** Cross-module atomicity is a sovereign obligation. A partially-completed operation is never acceptable as a completed operation, even if one leg was successful.


## 8. Assessment Architecture

| Surface | Weight | Notes |
|---|---:|---|
| Written examination | 50% | Closed-book sovereign written paper |
| Laboratory corridor assessment | 30% | Corridor, case, or workshop evaluation |
| Viva / case defence | 20% | Oral defence anchored to evidence and doctrine |

- Pass threshold: **60%** aggregate.
- Distinction threshold: **80%** aggregate.
- All mandatory evidence artefacts must be submitted before marking is finalised.
- Appeals: Academy Registrar within 10 working days of result issue.

### 8.1 Mandatory evidence artefacts

The following artefacts are mandatory before marking is finalised:

1. Signed extracts demonstrating `RoleClaim (GOV)` and `DoctrineEnvelope` handling.
2. Operational notes tied to `KoreNation (governance fabric)` and `Sentinel (enforcement lane)`.
3. A reviewed evidence bundle showing `SovereignQuorum` and `BondOfHonour` in context.
4. An attributable case note or runbook reference using `AppealDossier` correctly.
5. Viva notes, rubric sheets, and any countersignatures required by the Board.

### 8.2 Re-attestation cadence

Holders complete abbreviated annual re-attestation and full renewal at month 24. Re-attestation requires: role history, recent evidence samples, no unresolved Honour breach, and confirmation the holder can still interpret the track's named subsystem and evidence surfaces without doctrinal drift. A holder who cannot pass re-attestation must surrender the credential and re-sit the full programme.


## 9. Closing Statement

The Governance Family Orientation credential establishes the sovereign floor for correct handling of the track's real subsystems, regulatory anchors, and evidence surfaces. The holder is examined on attributable understanding — not on decorative familiarity — and is expected to preserve that standard in every corridor act for the lifetime of the credential.

The candidate who holds this credential has demonstrated, under sovereign examination conditions, understanding of `RoleClaim (GOV)`, `DoctrineEnvelope`, `SovereignQuorum`, and the full track doctrine as described in this handbook. That understanding is the credential.

*End of handbook.*
