# Role Family — Administrative Family — Orientation (KN-RF-ADM) — Student Handbook

## 1. Abstract

This student handbook is the sovereign institutional textbook for the Role Family Administrative Family Orientation credential (`KN-RF-ADM`). It is authored from the production codebase and sovereign operating doctrine of the Kore Nation. The handbook carries candidates from prerequisite literacy to doctrinal and practical competence at the Orientation tier.

The handbook covers the anchor modules — KoreID (admin plane), KoreNation (administrative fabric), KoreVault (records) — and the sovereign doctrine that binds them. Every concept is anchored to a named subsystem; every claim is referenced to production code or a sovereign standard. The handbook is the examiner's marking reference and the candidate's study text throughout the programme.

The handbook is part of the six-artefact credential pack: `01-syllabus.md`, `02-handbook.md` (this document), `03-lab-runbook.md`, `04-mock-exam.md`, `05-case-scenarios.md`, and `06-instructor-guide.md`. All six artefacts together form the credential pack.

The handbook adopts sovereign institutional prose: third-person, formal present tense, British English. Commands appear in fenced code blocks; state machines and role matrices appear as tables; doctrinal statements appear as numbered lists.

## 2. Sovereign Pillars

1. Records discipline and cryptographic archival.
2. Vendor onboarding with sovereign entitlement binding.
3. Treaty administration and counterparty registry.
4. Separation of duties between ADM and TEC/GOV.
5. Administrative reporting cadence and audit trail.
6. Escalation paths to Sovereign Auditor / Bond Court.
7. Evidence must survive Board, regulator, and sovereign-auditor scrutiny.

## 3. Doctrinal Context

### 3.1 Why the handbook is authored

The Kore Nation operates the Administrative Family corridor as a sovereign instrument — not a commercial offering, not an experiment, but a fiduciary instrument of sovereign settlement. The sovereign posture requires that operators understand, doctrinally, what they do when they act on this corridor: not merely which commands they execute, but what sovereign obligations those commands discharge.

The handbook exists to inculcate that doctrinal understanding. The Board of Examiners marks candidates against it; faculty calibrate rubric against it; regulators observe its fidelity to the production codebase. No deviation from the handbook's doctrine is acceptable in examination or in production.

### 3.2 The Administrative Family track

The Administrative Family track: *Runs the sovereign institution — accounts, vendors, treaties, records.*

Its anchor modules are KoreID (admin plane), KoreNation (administrative fabric), KoreVault (records). Its governing concepts include `RoleClaim (ADM)`, `CounterpartyRegistry`, `TreatyManifest`, `VendorOnboardingDossier`, `RecordsLedger`, `AdministrativeReviewQuorum` and related production surfaces. Its regulatory anchors are: ISO 9001 (Quality management); ISO 30301 (Records management); GDPR / POPIA (data protection); ISO 27005 (Risk management); BCBS 230 (Operational risk management).

The track is one of the four role families in the Role Family programme. Each track has its own credential ladder (`orientation`); the Orientation tier is one step in that ladder.

### 3.3 Failure modes guarded against

The handbook is structured in part defensively — organised around the failure modes the Kore Nation guards against in this track:

- **RoleClaim (ADM) mishandling.** KoreID JSON claim marking a principal as Administrative family. Incorrect handling produces evidence gaps that survive as Board findings.
- **CounterpartyRegistry mishandling.** Canonical registry of counterparties with sovereign entitlements. Incorrect handling produces evidence gaps that survive as Board findings.
- **TreatyManifest mishandling.** Signed treaty doc binding a counterparty to the Kore Nation. Incorrect handling produces evidence gaps that survive as Board findings.
- **VendorOnboardingDossier mishandling.** Complete onboarding dossier with KYC/AML, attestations. Incorrect handling produces evidence gaps that survive as Board findings.
- **RecordsLedger mishandling.** Long-term cryptographic archive of sovereign records. Incorrect handling produces evidence gaps that survive as Board findings.
- **AdministrativeReviewQuorum mishandling.** Quorum of ADM signatories for record actions. Incorrect handling produces evidence gaps that survive as Board findings.

Each failure mode has a defending discipline; each discipline has a named subsystem; each subsystem is covered in the module deep-dives below.

### 3.4 Regulatory posture

The track is anchored to the following sovereign standards:

1. ISO 9001 (Quality management)
2. ISO 30301 (Records management)
3. GDPR / POPIA (data protection)
4. ISO 27005 (Risk management)
5. BCBS 230 (Operational risk management)

The Orientation tier requires familiarity with all anchors; higher tiers require the ability to defend compliance posture in writing or viva. No operation on this corridor is exempt from the regulatory framework.

## 4. Module Deep-Dives

### 4.1 KoreID (admin plane)

#### 4.1.1 Purpose and charter

`KoreID (admin plane)` is the sovereign control surface within the Administrative Family track responsible for koreID JSON claim marking a principal as Administrative family.  Its charter is to make `RoleClaim (ADM)` and related corridor evidence attributable, reviewable, and governable within the posture:

> "Records discipline and cryptographic archival."

Every production action on `KoreID (admin plane)` is LICK-signed, timestamped, and anchored on KoreChain within the sovereign evidence SLO (90 seconds for write operations; 300 seconds for batch compactions). No operation completes without an anchor reference except under a documented sovereign compaction-lag waiver.

#### 4.1.2 Subsystems and named components

- **CounterpartyRegistry service surface.** Canonical registry of counterparties with sovereign entitlements.
- **TreatyManifest service surface.** Signed treaty doc binding a counterparty to the Kore Nation.
- **VendorOnboardingDossier service surface.** Complete onboarding dossier with KYC/AML, attestations.
- **RecordsLedger service surface.** Long-term cryptographic archive of sovereign records.
- **AdministrativeReviewQuorum service surface.** Quorum of ADM signatories for record actions.
- **ConsentRegister service surface.** Register of consent events and counterparty signed bonds.

#### 4.1.3 Canonical data model

| Field | Type | Meaning | Retention |
|---|---|---|---|
| `koreid_admin_p_id` | UUIDv4 PK | Primary identifier | 7 years |
| `corridor_ref` | varchar(64) | Corridor or routing reference | 7 years |
| `persona_ref` | varchar(128) | Responsible persona handle | 7 years |
| `state_code` | smallint | Canonical state ordinal | 7 years |
| `evidence_ref` | varchar(256) | Signed artefact or witness record pointer | 7 years |
| `anchor_tx_id` | varchar(128) | KoreChain anchor transaction reference | 7 years |
| `anchor_pending` | boolean | True if anchor SLO not yet met | 7 years |
| `recorded_at` | timestamptz | Timestamp of capture or state change | 7 years |

#### 4.1.4 Sovereign API surfaces

- `GET /v1/administrative/koreid_admin_plane/status`
- `GET /v1/administrative/koreid_admin_plane/evidence/{id}`
- `POST /v1/administrative/koreid_admin_plane/review`
- `POST /v1/administrative/koreid_admin_plane/attest`
- `POST /v1/administrative/koreid_admin_plane/anchor`

All endpoints require a valid LICK-signed `Authorization` header and an `X-Kore-Corridor` header matching the caller's entitlement scope. Requests lacking either header are refused with HTTP 401 and a Sentinel `CASE_OPEN`.

#### 4.1.5 `CounterpartyRegistry` in context

`CounterpartyRegistry` represents: *Canonical registry of counterparties with sovereign entitlements.*

Within `KoreID (admin plane)`, `CounterpartyRegistry` makes the track's evidence and control surfaces reviewable during a Board or regulator inspection. At the Orientation tier, candidates must be able to:

1. Locate a `CounterpartyRegistry` record in the sovereign audit trail within three minutes of a panel request.
2. Explain which doctrinal pillar the record satisfies.
3. Defend the evidence provenance without reference to a colleague or external notes.

#### 4.1.6 `TreatyManifest` as governance surface

`TreatyManifest` represents: *Signed treaty doc binding a counterparty to the Kore Nation.*

At the Orientation tier the candidate recognises `TreatyManifest` when it appears in a viva scenario and can describe its relationship to the broader Administrative Family governance surface, including the naming of the relevant module, the state code, and the doctrinal pillar.


### 4.2 KoreNation (administrative fabric)

#### 4.2.1 Purpose and charter

`KoreNation (administrative fabric)` is the sovereign control surface within the Administrative Family track responsible for canonical registry of counterparties with sovereign entitlements.  Its charter is to make `CounterpartyRegistry` and related corridor evidence attributable, reviewable, and governable within the posture:

> "Vendor onboarding with sovereign entitlement binding."

Every production action on `KoreNation (administrative fabric)` is LICK-signed, timestamped, and anchored on KoreChain within the sovereign evidence SLO (90 seconds for write operations; 300 seconds for batch compactions). No operation completes without an anchor reference except under a documented sovereign compaction-lag waiver.

#### 4.2.2 Subsystems and named components

- **TreatyManifest service surface.** Signed treaty doc binding a counterparty to the Kore Nation.
- **VendorOnboardingDossier service surface.** Complete onboarding dossier with KYC/AML, attestations.
- **RecordsLedger service surface.** Long-term cryptographic archive of sovereign records.
- **AdministrativeReviewQuorum service surface.** Quorum of ADM signatories for record actions.
- **ConsentRegister service surface.** Register of consent events and counterparty signed bonds.
- **AdminAttestation service surface.** Periodic attestation of ADM principal status and scope.

#### 4.2.3 Canonical data model

| Field | Type | Meaning | Retention |
|---|---|---|---|
| `korenation_adm_id` | UUIDv4 PK | Primary identifier | 7 years |
| `corridor_ref` | varchar(64) | Corridor or routing reference | 7 years |
| `persona_ref` | varchar(128) | Responsible persona handle | 7 years |
| `state_code` | smallint | Canonical state ordinal | 7 years |
| `evidence_ref` | varchar(256) | Signed artefact or witness record pointer | 7 years |
| `anchor_tx_id` | varchar(128) | KoreChain anchor transaction reference | 7 years |
| `anchor_pending` | boolean | True if anchor SLO not yet met | 7 years |
| `recorded_at` | timestamptz | Timestamp of capture or state change | 7 years |

#### 4.2.4 Sovereign API surfaces

- `GET /v1/administrative/korenation_administrative_fabric/status`
- `GET /v1/administrative/korenation_administrative_fabric/evidence/{id}`
- `POST /v1/administrative/korenation_administrative_fabric/review`
- `POST /v1/administrative/korenation_administrative_fabric/attest`
- `POST /v1/administrative/korenation_administrative_fabric/anchor`

All endpoints require a valid LICK-signed `Authorization` header and an `X-Kore-Corridor` header matching the caller's entitlement scope. Requests lacking either header are refused with HTTP 401 and a Sentinel `CASE_OPEN`.

#### 4.2.5 `TreatyManifest` in context

`TreatyManifest` represents: *Signed treaty doc binding a counterparty to the Kore Nation.*

Within `KoreNation (administrative fabric)`, `TreatyManifest` makes the track's evidence and control surfaces reviewable during a Board or regulator inspection. At the Orientation tier, candidates must be able to:

1. Locate a `TreatyManifest` record in the sovereign audit trail within three minutes of a panel request.
2. Explain which doctrinal pillar the record satisfies.
3. Defend the evidence provenance without reference to a colleague or external notes.

#### 4.2.6 `VendorOnboardingDossier` as governance surface

`VendorOnboardingDossier` represents: *Complete onboarding dossier with KYC/AML, attestations.*

At the Orientation tier the candidate recognises `VendorOnboardingDossier` when it appears in a viva scenario and can describe its relationship to the broader Administrative Family governance surface, including the naming of the relevant module, the state code, and the doctrinal pillar.


### 4.3 KoreVault (records)

#### 4.3.1 Purpose and charter

`KoreVault (records)` is the sovereign control surface within the Administrative Family track responsible for signed treaty doc binding a counterparty to the Kore Nation.  Its charter is to make `TreatyManifest` and related corridor evidence attributable, reviewable, and governable within the posture:

> "Treaty administration and counterparty registry."

Every production action on `KoreVault (records)` is LICK-signed, timestamped, and anchored on KoreChain within the sovereign evidence SLO (90 seconds for write operations; 300 seconds for batch compactions). No operation completes without an anchor reference except under a documented sovereign compaction-lag waiver.

#### 4.3.2 Subsystems and named components

- **VendorOnboardingDossier service surface.** Complete onboarding dossier with KYC/AML, attestations.
- **RecordsLedger service surface.** Long-term cryptographic archive of sovereign records.
- **AdministrativeReviewQuorum service surface.** Quorum of ADM signatories for record actions.
- **ConsentRegister service surface.** Register of consent events and counterparty signed bonds.
- **AdminAttestation service surface.** Periodic attestation of ADM principal status and scope.
- **RetentionSchedule service surface.** Records retention schedule by document class.

#### 4.3.3 Canonical data model

| Field | Type | Meaning | Retention |
|---|---|---|---|
| `korevault_reco_id` | UUIDv4 PK | Primary identifier | 7 years |
| `corridor_ref` | varchar(64) | Corridor or routing reference | 7 years |
| `persona_ref` | varchar(128) | Responsible persona handle | 7 years |
| `state_code` | smallint | Canonical state ordinal | 7 years |
| `evidence_ref` | varchar(256) | Signed artefact or witness record pointer | 7 years |
| `anchor_tx_id` | varchar(128) | KoreChain anchor transaction reference | 7 years |
| `anchor_pending` | boolean | True if anchor SLO not yet met | 7 years |
| `recorded_at` | timestamptz | Timestamp of capture or state change | 7 years |

#### 4.3.4 Sovereign API surfaces

- `GET /v1/administrative/korevault_records/status`
- `GET /v1/administrative/korevault_records/evidence/{id}`
- `POST /v1/administrative/korevault_records/review`
- `POST /v1/administrative/korevault_records/attest`
- `POST /v1/administrative/korevault_records/anchor`

All endpoints require a valid LICK-signed `Authorization` header and an `X-Kore-Corridor` header matching the caller's entitlement scope. Requests lacking either header are refused with HTTP 401 and a Sentinel `CASE_OPEN`.

#### 4.3.5 `VendorOnboardingDossier` in context

`VendorOnboardingDossier` represents: *Complete onboarding dossier with KYC/AML, attestations.*

Within `KoreVault (records)`, `VendorOnboardingDossier` makes the track's evidence and control surfaces reviewable during a Board or regulator inspection. At the Orientation tier, candidates must be able to:

1. Locate a `VendorOnboardingDossier` record in the sovereign audit trail within three minutes of a panel request.
2. Explain which doctrinal pillar the record satisfies.
3. Defend the evidence provenance without reference to a colleague or external notes.

#### 4.3.6 `RecordsLedger` as governance surface

`RecordsLedger` represents: *Long-term cryptographic archive of sovereign records.*

At the Orientation tier the candidate recognises `RecordsLedger` when it appears in a viva scenario and can describe its relationship to the broader Administrative Family governance surface, including the naming of the relevant module, the state code, and the doctrinal pillar.



## 5. Concept Dictionary

### 5.1 `RoleClaim (ADM)`

**Definition.** KoreID JSON claim marking a principal as Administrative family.

**Doctrinal anchor.** `RoleClaim (ADM)` satisfies the pillar *'Records discipline and cryptographic archival.'*.  At the Orientation tier the candidate understands the sovereign meaning of this concept, locates it in `KoreID (admin plane)`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `RoleClaim (ADM)` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `RoleClaim (ADM)` with `CounterpartyRegistry` because both appear in `KoreID (admin plane)`. They are distinct: `RoleClaim (ADM)` is koreID JSON claim marking a principal as Administrative family while `CounterpartyRegistry` is canonical registry of counterparties with sovereign entitlements..


### 5.2 `CounterpartyRegistry`

**Definition.** Canonical registry of counterparties with sovereign entitlements.

**Doctrinal anchor.** `CounterpartyRegistry` satisfies the pillar *'Vendor onboarding with sovereign entitlement binding.'*.  At the Orientation tier the candidate understands the sovereign meaning of this concept, locates it in `KoreNation (administrative fabric)`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `CounterpartyRegistry` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `CounterpartyRegistry` with `TreatyManifest` because both appear in `KoreNation (administrative fabric)`. They are distinct: `CounterpartyRegistry` is canonical registry of counterparties with sovereign entitlements while `TreatyManifest` is signed treaty doc binding a counterparty to the Kore Nation..


### 5.3 `TreatyManifest`

**Definition.** Signed treaty doc binding a counterparty to the Kore Nation.

**Doctrinal anchor.** `TreatyManifest` satisfies the pillar *'Treaty administration and counterparty registry.'*.  At the Orientation tier the candidate understands the sovereign meaning of this concept, locates it in `KoreVault (records)`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `TreatyManifest` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `TreatyManifest` with `VendorOnboardingDossier` because both appear in `KoreVault (records)`. They are distinct: `TreatyManifest` is signed treaty doc binding a counterparty to the Kore Nation while `VendorOnboardingDossier` is complete onboarding dossier with KYC/AML, attestations..


### 5.4 `VendorOnboardingDossier`

**Definition.** Complete onboarding dossier with KYC/AML, attestations.

**Doctrinal anchor.** `VendorOnboardingDossier` satisfies the pillar *'Separation of duties between ADM and TEC/GOV.'*.  At the Orientation tier the candidate understands the sovereign meaning of this concept, locates it in `KoreID (admin plane)`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `VendorOnboardingDossier` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `VendorOnboardingDossier` with `RecordsLedger` because both appear in `KoreID (admin plane)`. They are distinct: `VendorOnboardingDossier` is complete onboarding dossier with KYC/AML, attestations while `RecordsLedger` is long-term cryptographic archive of sovereign records..


### 5.5 `RecordsLedger`

**Definition.** Long-term cryptographic archive of sovereign records.

**Doctrinal anchor.** `RecordsLedger` satisfies the pillar *'Administrative reporting cadence and audit trail.'*.  At the Orientation tier the candidate understands the sovereign meaning of this concept, locates it in `KoreNation (administrative fabric)`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `RecordsLedger` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `RecordsLedger` with `AdministrativeReviewQuorum` because both appear in `KoreNation (administrative fabric)`. They are distinct: `RecordsLedger` is long-term cryptographic archive of sovereign records while `AdministrativeReviewQuorum` is quorum of ADM signatories for record actions..


### 5.6 `AdministrativeReviewQuorum`

**Definition.** Quorum of ADM signatories for record actions.

**Doctrinal anchor.** `AdministrativeReviewQuorum` satisfies the pillar *'Escalation paths to Sovereign Auditor / Bond Court.'*.  At the Orientation tier the candidate understands the sovereign meaning of this concept, locates it in `KoreVault (records)`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `AdministrativeReviewQuorum` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `AdministrativeReviewQuorum` with `ConsentRegister` because both appear in `KoreVault (records)`. They are distinct: `AdministrativeReviewQuorum` is quorum of ADM signatories for record actions while `ConsentRegister` is register of consent events and counterparty signed bonds..


### 5.7 `ConsentRegister`

**Definition.** Register of consent events and counterparty signed bonds.

**Doctrinal anchor.** `ConsentRegister` satisfies the pillar *'Evidence must survive Board, regulator, and sovereign-auditor scrutiny.'*.  At the Orientation tier the candidate understands the sovereign meaning of this concept, locates it in `KoreID (admin plane)`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `ConsentRegister` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `ConsentRegister` with `AdminAttestation` because both appear in `KoreID (admin plane)`. They are distinct: `ConsentRegister` is register of consent events and counterparty signed bonds while `AdminAttestation` is periodic attestation of ADM principal status and scope..


### 5.8 `AdminAttestation`

**Definition.** Periodic attestation of ADM principal status and scope.

**Doctrinal anchor.** `AdminAttestation` satisfies the pillar *'Records discipline and cryptographic archival.'*.  At the Orientation tier the candidate understands the sovereign meaning of this concept, locates it in `KoreNation (administrative fabric)`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `AdminAttestation` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `AdminAttestation` with `RetentionSchedule` because both appear in `KoreNation (administrative fabric)`. They are distinct: `AdminAttestation` is periodic attestation of ADM principal status and scope while `RetentionSchedule` is records retention schedule by document class..


### 5.9 `RetentionSchedule`

**Definition.** Records retention schedule by document class.

**Doctrinal anchor.** `RetentionSchedule` satisfies the pillar *'Vendor onboarding with sovereign entitlement binding.'*.  At the Orientation tier the candidate understands the sovereign meaning of this concept, locates it in `KoreVault (records)`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `RetentionSchedule` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `RetentionSchedule` with `PrivacyImpactAssessment` because both appear in `KoreVault (records)`. They are distinct: `RetentionSchedule` is records retention schedule by document class while `PrivacyImpactAssessment` is pIA attached to any new cross-border dataset..


### 5.10 `PrivacyImpactAssessment`

**Definition.** PIA attached to any new cross-border dataset.

**Doctrinal anchor.** `PrivacyImpactAssessment` satisfies the pillar *'Treaty administration and counterparty registry.'*.  At the Orientation tier the candidate understands the sovereign meaning of this concept, locates it in `KoreID (admin plane)`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `PrivacyImpactAssessment` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `PrivacyImpactAssessment` with `VendorRiskScoring` because both appear in `KoreID (admin plane)`. They are distinct: `PrivacyImpactAssessment` is pIA attached to any new cross-border dataset while `VendorRiskScoring` is scoring rubric applied to every vendor..


### 5.11 `VendorRiskScoring`

**Definition.** Scoring rubric applied to every vendor.

**Doctrinal anchor.** `VendorRiskScoring` satisfies the pillar *'Separation of duties between ADM and TEC/GOV.'*.  At the Orientation tier the candidate understands the sovereign meaning of this concept, locates it in `KoreNation (administrative fabric)`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `VendorRiskScoring` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `VendorRiskScoring` with `AdminBreakGlass` because both appear in `KoreNation (administrative fabric)`. They are distinct: `VendorRiskScoring` is scoring rubric applied to every vendor while `AdminBreakGlass` is break-glass primitive reserved for administrative crises..


### 5.12 `AdminBreakGlass`

**Definition.** Break-glass primitive reserved for administrative crises.

**Doctrinal anchor.** `AdminBreakGlass` satisfies the pillar *'Administrative reporting cadence and audit trail.'*.  At the Orientation tier the candidate understands the sovereign meaning of this concept, locates it in `KoreVault (records)`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `AdminBreakGlass` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `AdminBreakGlass` with `RegulatorRegistry` because both appear in `KoreVault (records)`. They are distinct: `AdminBreakGlass` is break-glass primitive reserved for administrative crises while `RegulatorRegistry` is registry of regulators, mandates, and contact personas..



## 6. Regulatory Framework

### 6.1 ISO 9001 (Quality management)

The Kore Nation is obligated under *ISO 9001 (Quality management)* to maintain sovereign evidence of every operation performed within the Administrative Family corridor. At the Orientation tier, candidates must know which operations require evidence under this standard, what form that evidence must take, and how long it must be retained.

The practical implication for `KoreID (admin plane)` operators is that every state transition must produce a signed record satisfying this anchor's requirements before it is considered sovereign evidence. A record with `anchor_pending=true` beyond the SLO triggers automatic escalation to `CASE_ELEVATED`.


### 6.2 ISO 30301 (Records management)

The Kore Nation is obligated under *ISO 30301 (Records management)* to maintain sovereign evidence of every operation performed within the Administrative Family corridor. At the Orientation tier, candidates must know which operations require evidence under this standard, what form that evidence must take, and how long it must be retained.

The practical implication for `KoreNation (administrative fabric)` operators is that every state transition must produce a signed record satisfying this anchor's requirements before it is considered sovereign evidence. A record with `anchor_pending=true` beyond the SLO triggers automatic escalation to `CASE_ELEVATED`.


### 6.3 GDPR / POPIA (data protection)

The Kore Nation is obligated under *GDPR / POPIA (data protection)* to maintain sovereign evidence of every operation performed within the Administrative Family corridor. At the Orientation tier, candidates must know which operations require evidence under this standard, what form that evidence must take, and how long it must be retained.

The practical implication for `KoreVault (records)` operators is that every state transition must produce a signed record satisfying this anchor's requirements before it is considered sovereign evidence. A record with `anchor_pending=true` beyond the SLO triggers automatic escalation to `CASE_ELEVATED`.


### 6.4 ISO 27005 (Risk management)

The Kore Nation is obligated under *ISO 27005 (Risk management)* to maintain sovereign evidence of every operation performed within the Administrative Family corridor. At the Orientation tier, candidates must know which operations require evidence under this standard, what form that evidence must take, and how long it must be retained.

The practical implication for `KoreID (admin plane)` operators is that every state transition must produce a signed record satisfying this anchor's requirements before it is considered sovereign evidence. A record with `anchor_pending=true` beyond the SLO triggers automatic escalation to `CASE_ELEVATED`.


### 6.5 BCBS 230 (Operational risk management)

The Kore Nation is obligated under *BCBS 230 (Operational risk management)* to maintain sovereign evidence of every operation performed within the Administrative Family corridor. At the Orientation tier, candidates must know which operations require evidence under this standard, what form that evidence must take, and how long it must be retained.

The practical implication for `KoreNation (administrative fabric)` operators is that every state transition must produce a signed record satisfying this anchor's requirements before it is considered sovereign evidence. A record with `anchor_pending=true` beyond the SLO triggers automatic escalation to `CASE_ELEVATED`.



## 7. Worked Exemplars

### 7.1 Normal-path exemplar

**Scenario.** A candidate submits a signed envelope to `KoreID (admin plane)` requesting a `RoleClaim (ADM)` operation within corridor `corridor:sandbox:administrative-or`.

**Observed path.**

1. Gateway validates the LICK signature; routes to `KoreID (admin plane)`.
2. `KoreID (admin plane)` validates the corridor entitlement against the persona handle.
3. The operation is accepted; a `RoleClaim (ADM)` record is written with `state_code=1`.
4. A KoreChain anchor is submitted; `anchor_tx_id` is populated within 90 seconds.
5. The caller receives HTTP 201 with the record identifier and anchor reference.

**Doctrinal note.** `RoleClaim (ADM)` (koreID JSON claim marking a principal as Administrative family.) produces an evidence record that survives Board, regulator, and sovereign-auditor scrutiny. If step 4 times out, the record remains at `state_code=1` with `anchor_pending=true` until the compaction job resolves it.

---

### 7.2 Failure-mode exemplar

**Scenario.** A candidate submits a `CounterpartyRegistry` envelope to `KoreID (admin plane)` but the corridor is not whitelisted for the persona.

**Observed path.**

1. Gateway validates the LICK signature (passes).
2. `KoreID (admin plane)` validates corridor entitlement — fails; reason `corridor_not_whitelisted`.
3. HTTP 403 returned with reason body.
4. Sentinel opens `CASE_OPEN` on the persona.
5. The attempt is logged with `state_code=0` (REJECTED); no record written.

**Doctrinal note.** `CounterpartyRegistry` (canonical registry of counterparties with sovereign entitlements.) must never transit on an unapproved corridor. The fail-closed posture means the operation is refused, not deferred.

---

### 7.3 Recovery exemplar

**Scenario.** A `TreatyManifest` record has been written but the KoreChain anchor transaction timed out after 300 seconds.

**Observed path.**

1. `KoreVault (records)` detects `anchor_pending=true` on the record during compaction.
2. The compaction job re-submits the anchor payload.
3. On success, `anchor_tx_id` is populated and `anchor_pending` cleared.
4. The compaction event is recorded in the audit log.
5. If re-submission fails three times, the record enters `anchor_failed` state; Sentinel opens `CASE_ELEVATED` for human review.

**Doctrinal note.** `TreatyManifest` (signed treaty doc binding a counterparty to the Kore Nation.) must always reach an anchored state before it is considered sovereign evidence. A `anchor_failed` record is not acceptable as evidence until resolved by a Sovereign Auditor.

---

### 7.4 Cross-module interaction exemplar

**Scenario.** An operation requires `RoleClaim (ADM)` in `KoreID (admin plane)` and `CounterpartyRegistry` in `KoreVault (records)` to complete atomically. `KoreID (admin plane)` succeeds; `KoreVault (records)` fails.

**Observed path.**

1. `KoreID (admin plane)` writes the `RoleClaim (ADM)` record with `state_code=1`.
2. `KoreVault (records)` rejects the `CounterpartyRegistry` operation with `reason=validation_gap`.
3. The composite operation enters `state_code=5` (STUCK).
4. A Sovereign Auditor is notified via `CASE_ELEVATED`.
5. The Auditor reviews both records, confirms the `KoreID (admin plane)` operation is valid, and manually invokes the `SovereignIntervention` recovery path to unwind the stuck state.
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

1. Signed extracts demonstrating `RoleClaim (ADM)` and `CounterpartyRegistry` handling.
2. Operational notes tied to `KoreID (admin plane)` and `KoreVault (records)`.
3. A reviewed evidence bundle showing `TreatyManifest` and `VendorOnboardingDossier` in context.
4. An attributable case note or runbook reference using `RecordsLedger` correctly.
5. Viva notes, rubric sheets, and any countersignatures required by the Board.

### 8.2 Re-attestation cadence

Holders complete abbreviated annual re-attestation and full renewal at month 24. Re-attestation requires: role history, recent evidence samples, no unresolved Honour breach, and confirmation the holder can still interpret the track's named subsystem and evidence surfaces without doctrinal drift. A holder who cannot pass re-attestation must surrender the credential and re-sit the full programme.


## 9. Closing Statement

The Administrative Family Orientation credential establishes the sovereign floor for correct handling of the track's real subsystems, regulatory anchors, and evidence surfaces. The holder is examined on attributable understanding — not on decorative familiarity — and is expected to preserve that standard in every corridor act for the lifetime of the credential.

The candidate who holds this credential has demonstrated, under sovereign examination conditions, understanding of `RoleClaim (ADM)`, `CounterpartyRegistry`, `TreatyManifest`, and the full track doctrine as described in this handbook. That understanding is the credential.

*End of handbook.*
