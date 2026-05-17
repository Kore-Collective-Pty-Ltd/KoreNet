# Role Family — Operative Family — Orientation (KN-RF-OPS) — Student Handbook

## 1. Abstract

This student handbook is the sovereign institutional textbook for the Role Family Operative Family Orientation credential (`KN-RF-OPS`). It is authored from the production codebase and sovereign operating doctrine of the Kore Nation. The handbook carries candidates from prerequisite literacy to doctrinal and practical competence at the Orientation tier.

The handbook covers the anchor modules — KoreNet.API (operations plane), OmniView, KorePulse, KoreCard (teller operations) — and the sovereign doctrine that binds them. Every concept is anchored to a named subsystem; every claim is referenced to production code or a sovereign standard. The handbook is the examiner's marking reference and the candidate's study text throughout the programme.

The handbook is part of the six-artefact credential pack: `01-syllabus.md`, `02-handbook.md` (this document), `03-lab-runbook.md`, `04-mock-exam.md`, `05-case-scenarios.md`, and `06-instructor-guide.md`. All six artefacts together form the credential pack.

The handbook adopts sovereign institutional prose: third-person, formal present tense, British English. Commands appear in fenced code blocks; state machines and role matrices appear as tables; doctrinal statements appear as numbered lists.

## 2. Sovereign Pillars

1. Line-operator entitlement and scope.
2. Shift handover with sovereign witness.
3. Runbook execution under LICK-signed persona.
4. Incident first-responder duties.
5. Teller operations and client-facing conduct.
6. Watch rotation and fatigue management.
7. Evidence must survive Board, regulator, and sovereign-auditor scrutiny.

## 3. Doctrinal Context

### 3.1 Why the handbook is authored

The Kore Nation operates the Operative Family corridor as a sovereign instrument — not a commercial offering, not an experiment, but a fiduciary instrument of sovereign settlement. The sovereign posture requires that operators understand, doctrinally, what they do when they act on this corridor: not merely which commands they execute, but what sovereign obligations those commands discharge.

The handbook exists to inculcate that doctrinal understanding. The Board of Examiners marks candidates against it; faculty calibrate rubric against it; regulators observe its fidelity to the production codebase. No deviation from the handbook's doctrine is acceptable in examination or in production.

### 3.2 The Operative Family track

The Operative Family track: *Runs the Kore Nation day-by-day — operators, tellers, officers of the watch.*

Its anchor modules are KoreNet.API (operations plane), OmniView, KorePulse, KoreCard (teller operations). Its governing concepts include `RoleClaim (OPS)`, `ShiftHandoverEnvelope`, `LineRunbookEnvelope`, `FirstResponderDossier`, `TellerSession`, `WatchRotation` and related production surfaces. Its regulatory anchors are: ISO/IEC 27035 (Incident management); ISO 22301 (Business continuity management); ISO 10002 (Customer complaint handling); FCA / FINRA conduct of business rules; OSH / ILO guidelines on shift work.

The track is one of the four role families in the Role Family programme. Each track has its own credential ladder (`orientation`); the Orientation tier is one step in that ladder.

### 3.3 Failure modes guarded against

The handbook is structured in part defensively — organised around the failure modes the Kore Nation guards against in this track:

- **RoleClaim (OPS) mishandling.** KoreID JSON claim marking a principal as Operative family. Incorrect handling produces evidence gaps that survive as Board findings.
- **ShiftHandoverEnvelope mishandling.** Signed handover record with witness persona. Incorrect handling produces evidence gaps that survive as Board findings.
- **LineRunbookEnvelope mishandling.** Signed runbook envelope tied to a specific operation. Incorrect handling produces evidence gaps that survive as Board findings.
- **FirstResponderDossier mishandling.** Dossier produced by the first responder to an incident. Incorrect handling produces evidence gaps that survive as Board findings.
- **TellerSession mishandling.** Authorised teller session with customer-facing entitlement. Incorrect handling produces evidence gaps that survive as Board findings.
- **WatchRotation mishandling.** Rotation schedule with fatigue and on-call constraints. Incorrect handling produces evidence gaps that survive as Board findings.

Each failure mode has a defending discipline; each discipline has a named subsystem; each subsystem is covered in the module deep-dives below.

### 3.4 Regulatory posture

The track is anchored to the following sovereign standards:

1. ISO/IEC 27035 (Incident management)
2. ISO 22301 (Business continuity management)
3. ISO 10002 (Customer complaint handling)
4. FCA / FINRA conduct of business rules
5. OSH / ILO guidelines on shift work

The Orientation tier requires familiarity with all anchors; higher tiers require the ability to defend compliance posture in writing or viva. No operation on this corridor is exempt from the regulatory framework.

## 4. Module Deep-Dives

### 4.1 KoreNet.API (operations plane)

#### 4.1.1 Purpose and charter

`KoreNet.API (operations plane)` is the sovereign control surface within the Operative Family track responsible for koreID JSON claim marking a principal as Operative family.  Its charter is to make `RoleClaim (OPS)` and related corridor evidence attributable, reviewable, and governable within the posture:

> "Line-operator entitlement and scope."

Every production action on `KoreNet.API (operations plane)` is LICK-signed, timestamped, and anchored on KoreChain within the sovereign evidence SLO (90 seconds for write operations; 300 seconds for batch compactions). No operation completes without an anchor reference except under a documented sovereign compaction-lag waiver.

#### 4.1.2 Subsystems and named components

- **ShiftHandoverEnvelope service surface.** Signed handover record with witness persona.
- **LineRunbookEnvelope service surface.** Signed runbook envelope tied to a specific operation.
- **FirstResponderDossier service surface.** Dossier produced by the first responder to an incident.
- **TellerSession service surface.** Authorised teller session with customer-facing entitlement.
- **WatchRotation service surface.** Rotation schedule with fatigue and on-call constraints.
- **EscalationLadder service surface.** Defined ladder — operator → architect → auditor.

#### 4.1.3 Canonical data model

| Field | Type | Meaning | Retention |
|---|---|---|---|
| `korenet_api_op_id` | UUIDv4 PK | Primary identifier | 7 years |
| `corridor_ref` | varchar(64) | Corridor or routing reference | 7 years |
| `persona_ref` | varchar(128) | Responsible persona handle | 7 years |
| `state_code` | smallint | Canonical state ordinal | 7 years |
| `evidence_ref` | varchar(256) | Signed artefact or witness record pointer | 7 years |
| `anchor_tx_id` | varchar(128) | KoreChain anchor transaction reference | 7 years |
| `anchor_pending` | boolean | True if anchor SLO not yet met | 7 years |
| `recorded_at` | timestamptz | Timestamp of capture or state change | 7 years |

#### 4.1.4 Sovereign API surfaces

- `GET /v1/operative/korenet_api_operations_plane/status`
- `GET /v1/operative/korenet_api_operations_plane/evidence/{id}`
- `POST /v1/operative/korenet_api_operations_plane/review`
- `POST /v1/operative/korenet_api_operations_plane/attest`
- `POST /v1/operative/korenet_api_operations_plane/anchor`

All endpoints require a valid LICK-signed `Authorization` header and an `X-Kore-Corridor` header matching the caller's entitlement scope. Requests lacking either header are refused with HTTP 401 and a Sentinel `CASE_OPEN`.

#### 4.1.5 `ShiftHandoverEnvelope` in context

`ShiftHandoverEnvelope` represents: *Signed handover record with witness persona.*

Within `KoreNet.API (operations plane)`, `ShiftHandoverEnvelope` makes the track's evidence and control surfaces reviewable during a Board or regulator inspection. At the Orientation tier, candidates must be able to:

1. Locate a `ShiftHandoverEnvelope` record in the sovereign audit trail within three minutes of a panel request.
2. Explain which doctrinal pillar the record satisfies.
3. Defend the evidence provenance without reference to a colleague or external notes.

#### 4.1.6 `LineRunbookEnvelope` as governance surface

`LineRunbookEnvelope` represents: *Signed runbook envelope tied to a specific operation.*

At the Orientation tier the candidate recognises `LineRunbookEnvelope` when it appears in a viva scenario and can describe its relationship to the broader Operative Family governance surface, including the naming of the relevant module, the state code, and the doctrinal pillar.


### 4.2 OmniView

#### 4.2.1 Purpose and charter

`OmniView` is the sovereign control surface within the Operative Family track responsible for signed handover record with witness persona.  Its charter is to make `ShiftHandoverEnvelope` and related corridor evidence attributable, reviewable, and governable within the posture:

> "Shift handover with sovereign witness."

Every production action on `OmniView` is LICK-signed, timestamped, and anchored on KoreChain within the sovereign evidence SLO (90 seconds for write operations; 300 seconds for batch compactions). No operation completes without an anchor reference except under a documented sovereign compaction-lag waiver.

#### 4.2.2 Subsystems and named components

- **LineRunbookEnvelope service surface.** Signed runbook envelope tied to a specific operation.
- **FirstResponderDossier service surface.** Dossier produced by the first responder to an incident.
- **TellerSession service surface.** Authorised teller session with customer-facing entitlement.
- **WatchRotation service surface.** Rotation schedule with fatigue and on-call constraints.
- **EscalationLadder service surface.** Defined ladder — operator → architect → auditor.
- **OperativeAttestation service surface.** Weekly attestation of operative scope and training.

#### 4.2.3 Canonical data model

| Field | Type | Meaning | Retention |
|---|---|---|---|
| `omniview_id` | UUIDv4 PK | Primary identifier | 7 years |
| `corridor_ref` | varchar(64) | Corridor or routing reference | 7 years |
| `persona_ref` | varchar(128) | Responsible persona handle | 7 years |
| `state_code` | smallint | Canonical state ordinal | 7 years |
| `evidence_ref` | varchar(256) | Signed artefact or witness record pointer | 7 years |
| `anchor_tx_id` | varchar(128) | KoreChain anchor transaction reference | 7 years |
| `anchor_pending` | boolean | True if anchor SLO not yet met | 7 years |
| `recorded_at` | timestamptz | Timestamp of capture or state change | 7 years |

#### 4.2.4 Sovereign API surfaces

- `GET /v1/operative/omniview/status`
- `GET /v1/operative/omniview/evidence/{id}`
- `POST /v1/operative/omniview/review`
- `POST /v1/operative/omniview/attest`
- `POST /v1/operative/omniview/anchor`

All endpoints require a valid LICK-signed `Authorization` header and an `X-Kore-Corridor` header matching the caller's entitlement scope. Requests lacking either header are refused with HTTP 401 and a Sentinel `CASE_OPEN`.

#### 4.2.5 `LineRunbookEnvelope` in context

`LineRunbookEnvelope` represents: *Signed runbook envelope tied to a specific operation.*

Within `OmniView`, `LineRunbookEnvelope` makes the track's evidence and control surfaces reviewable during a Board or regulator inspection. At the Orientation tier, candidates must be able to:

1. Locate a `LineRunbookEnvelope` record in the sovereign audit trail within three minutes of a panel request.
2. Explain which doctrinal pillar the record satisfies.
3. Defend the evidence provenance without reference to a colleague or external notes.

#### 4.2.6 `FirstResponderDossier` as governance surface

`FirstResponderDossier` represents: *Dossier produced by the first responder to an incident.*

At the Orientation tier the candidate recognises `FirstResponderDossier` when it appears in a viva scenario and can describe its relationship to the broader Operative Family governance surface, including the naming of the relevant module, the state code, and the doctrinal pillar.


### 4.3 KorePulse

#### 4.3.1 Purpose and charter

`KorePulse` is the sovereign control surface within the Operative Family track responsible for signed runbook envelope tied to a specific operation.  Its charter is to make `LineRunbookEnvelope` and related corridor evidence attributable, reviewable, and governable within the posture:

> "Runbook execution under LICK-signed persona."

Every production action on `KorePulse` is LICK-signed, timestamped, and anchored on KoreChain within the sovereign evidence SLO (90 seconds for write operations; 300 seconds for batch compactions). No operation completes without an anchor reference except under a documented sovereign compaction-lag waiver.

#### 4.3.2 Subsystems and named components

- **FirstResponderDossier service surface.** Dossier produced by the first responder to an incident.
- **TellerSession service surface.** Authorised teller session with customer-facing entitlement.
- **WatchRotation service surface.** Rotation schedule with fatigue and on-call constraints.
- **EscalationLadder service surface.** Defined ladder — operator → architect → auditor.
- **OperativeAttestation service surface.** Weekly attestation of operative scope and training.
- **BranchLedger service surface.** Ledger of branch-level operative events.

#### 4.3.3 Canonical data model

| Field | Type | Meaning | Retention |
|---|---|---|---|
| `korepulse_id` | UUIDv4 PK | Primary identifier | 7 years |
| `corridor_ref` | varchar(64) | Corridor or routing reference | 7 years |
| `persona_ref` | varchar(128) | Responsible persona handle | 7 years |
| `state_code` | smallint | Canonical state ordinal | 7 years |
| `evidence_ref` | varchar(256) | Signed artefact or witness record pointer | 7 years |
| `anchor_tx_id` | varchar(128) | KoreChain anchor transaction reference | 7 years |
| `anchor_pending` | boolean | True if anchor SLO not yet met | 7 years |
| `recorded_at` | timestamptz | Timestamp of capture or state change | 7 years |

#### 4.3.4 Sovereign API surfaces

- `GET /v1/operative/korepulse/status`
- `GET /v1/operative/korepulse/evidence/{id}`
- `POST /v1/operative/korepulse/review`
- `POST /v1/operative/korepulse/attest`
- `POST /v1/operative/korepulse/anchor`

All endpoints require a valid LICK-signed `Authorization` header and an `X-Kore-Corridor` header matching the caller's entitlement scope. Requests lacking either header are refused with HTTP 401 and a Sentinel `CASE_OPEN`.

#### 4.3.5 `FirstResponderDossier` in context

`FirstResponderDossier` represents: *Dossier produced by the first responder to an incident.*

Within `KorePulse`, `FirstResponderDossier` makes the track's evidence and control surfaces reviewable during a Board or regulator inspection. At the Orientation tier, candidates must be able to:

1. Locate a `FirstResponderDossier` record in the sovereign audit trail within three minutes of a panel request.
2. Explain which doctrinal pillar the record satisfies.
3. Defend the evidence provenance without reference to a colleague or external notes.

#### 4.3.6 `TellerSession` as governance surface

`TellerSession` represents: *Authorised teller session with customer-facing entitlement.*

At the Orientation tier the candidate recognises `TellerSession` when it appears in a viva scenario and can describe its relationship to the broader Operative Family governance surface, including the naming of the relevant module, the state code, and the doctrinal pillar.


### 4.4 KoreCard (teller operations)

#### 4.4.1 Purpose and charter

`KoreCard (teller operations)` is the sovereign control surface within the Operative Family track responsible for dossier produced by the first responder to an incident.  Its charter is to make `FirstResponderDossier` and related corridor evidence attributable, reviewable, and governable within the posture:

> "Incident first-responder duties."

Every production action on `KoreCard (teller operations)` is LICK-signed, timestamped, and anchored on KoreChain within the sovereign evidence SLO (90 seconds for write operations; 300 seconds for batch compactions). No operation completes without an anchor reference except under a documented sovereign compaction-lag waiver.

#### 4.4.2 Subsystems and named components

- **TellerSession service surface.** Authorised teller session with customer-facing entitlement.
- **WatchRotation service surface.** Rotation schedule with fatigue and on-call constraints.
- **EscalationLadder service surface.** Defined ladder — operator → architect → auditor.
- **OperativeAttestation service surface.** Weekly attestation of operative scope and training.
- **BranchLedger service surface.** Ledger of branch-level operative events.
- **CustomerContactLog service surface.** Signed contact log for every customer interaction.

#### 4.4.3 Canonical data model

| Field | Type | Meaning | Retention |
|---|---|---|---|
| `korecard_telle_id` | UUIDv4 PK | Primary identifier | 7 years |
| `corridor_ref` | varchar(64) | Corridor or routing reference | 7 years |
| `persona_ref` | varchar(128) | Responsible persona handle | 7 years |
| `state_code` | smallint | Canonical state ordinal | 7 years |
| `evidence_ref` | varchar(256) | Signed artefact or witness record pointer | 7 years |
| `anchor_tx_id` | varchar(128) | KoreChain anchor transaction reference | 7 years |
| `anchor_pending` | boolean | True if anchor SLO not yet met | 7 years |
| `recorded_at` | timestamptz | Timestamp of capture or state change | 7 years |

#### 4.4.4 Sovereign API surfaces

- `GET /v1/operative/korecard_teller_operations/status`
- `GET /v1/operative/korecard_teller_operations/evidence/{id}`
- `POST /v1/operative/korecard_teller_operations/review`
- `POST /v1/operative/korecard_teller_operations/attest`
- `POST /v1/operative/korecard_teller_operations/anchor`

All endpoints require a valid LICK-signed `Authorization` header and an `X-Kore-Corridor` header matching the caller's entitlement scope. Requests lacking either header are refused with HTTP 401 and a Sentinel `CASE_OPEN`.

#### 4.4.5 `TellerSession` in context

`TellerSession` represents: *Authorised teller session with customer-facing entitlement.*

Within `KoreCard (teller operations)`, `TellerSession` makes the track's evidence and control surfaces reviewable during a Board or regulator inspection. At the Orientation tier, candidates must be able to:

1. Locate a `TellerSession` record in the sovereign audit trail within three minutes of a panel request.
2. Explain which doctrinal pillar the record satisfies.
3. Defend the evidence provenance without reference to a colleague or external notes.

#### 4.4.6 `WatchRotation` as governance surface

`WatchRotation` represents: *Rotation schedule with fatigue and on-call constraints.*

At the Orientation tier the candidate recognises `WatchRotation` when it appears in a viva scenario and can describe its relationship to the broader Operative Family governance surface, including the naming of the relevant module, the state code, and the doctrinal pillar.



## 5. Concept Dictionary

### 5.1 `RoleClaim (OPS)`

**Definition.** KoreID JSON claim marking a principal as Operative family.

**Doctrinal anchor.** `RoleClaim (OPS)` satisfies the pillar *'Line-operator entitlement and scope.'*.  At the Orientation tier the candidate understands the sovereign meaning of this concept, locates it in `KoreNet.API (operations plane)`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `RoleClaim (OPS)` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `RoleClaim (OPS)` with `ShiftHandoverEnvelope` because both appear in `KoreNet.API (operations plane)`. They are distinct: `RoleClaim (OPS)` is koreID JSON claim marking a principal as Operative family while `ShiftHandoverEnvelope` is signed handover record with witness persona..


### 5.2 `ShiftHandoverEnvelope`

**Definition.** Signed handover record with witness persona.

**Doctrinal anchor.** `ShiftHandoverEnvelope` satisfies the pillar *'Shift handover with sovereign witness.'*.  At the Orientation tier the candidate understands the sovereign meaning of this concept, locates it in `OmniView`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `ShiftHandoverEnvelope` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `ShiftHandoverEnvelope` with `LineRunbookEnvelope` because both appear in `OmniView`. They are distinct: `ShiftHandoverEnvelope` is signed handover record with witness persona while `LineRunbookEnvelope` is signed runbook envelope tied to a specific operation..


### 5.3 `LineRunbookEnvelope`

**Definition.** Signed runbook envelope tied to a specific operation.

**Doctrinal anchor.** `LineRunbookEnvelope` satisfies the pillar *'Runbook execution under LICK-signed persona.'*.  At the Orientation tier the candidate understands the sovereign meaning of this concept, locates it in `KorePulse`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `LineRunbookEnvelope` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `LineRunbookEnvelope` with `FirstResponderDossier` because both appear in `KorePulse`. They are distinct: `LineRunbookEnvelope` is signed runbook envelope tied to a specific operation while `FirstResponderDossier` is dossier produced by the first responder to an incident..


### 5.4 `FirstResponderDossier`

**Definition.** Dossier produced by the first responder to an incident.

**Doctrinal anchor.** `FirstResponderDossier` satisfies the pillar *'Incident first-responder duties.'*.  At the Orientation tier the candidate understands the sovereign meaning of this concept, locates it in `KoreCard (teller operations)`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `FirstResponderDossier` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `FirstResponderDossier` with `TellerSession` because both appear in `KoreCard (teller operations)`. They are distinct: `FirstResponderDossier` is dossier produced by the first responder to an incident while `TellerSession` is authorised teller session with customer-facing entitlement..


### 5.5 `TellerSession`

**Definition.** Authorised teller session with customer-facing entitlement.

**Doctrinal anchor.** `TellerSession` satisfies the pillar *'Teller operations and client-facing conduct.'*.  At the Orientation tier the candidate understands the sovereign meaning of this concept, locates it in `KoreNet.API (operations plane)`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `TellerSession` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `TellerSession` with `WatchRotation` because both appear in `KoreNet.API (operations plane)`. They are distinct: `TellerSession` is authorised teller session with customer-facing entitlement while `WatchRotation` is rotation schedule with fatigue and on-call constraints..


### 5.6 `WatchRotation`

**Definition.** Rotation schedule with fatigue and on-call constraints.

**Doctrinal anchor.** `WatchRotation` satisfies the pillar *'Watch rotation and fatigue management.'*.  At the Orientation tier the candidate understands the sovereign meaning of this concept, locates it in `OmniView`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `WatchRotation` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `WatchRotation` with `EscalationLadder` because both appear in `OmniView`. They are distinct: `WatchRotation` is rotation schedule with fatigue and on-call constraints while `EscalationLadder` is defined ladder — operator → architect → auditor..


### 5.7 `EscalationLadder`

**Definition.** Defined ladder — operator → architect → auditor.

**Doctrinal anchor.** `EscalationLadder` satisfies the pillar *'Evidence must survive Board, regulator, and sovereign-auditor scrutiny.'*.  At the Orientation tier the candidate understands the sovereign meaning of this concept, locates it in `KorePulse`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `EscalationLadder` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `EscalationLadder` with `OperativeAttestation` because both appear in `KorePulse`. They are distinct: `EscalationLadder` is defined ladder — operator → architect → auditor while `OperativeAttestation` is weekly attestation of operative scope and training..


### 5.8 `OperativeAttestation`

**Definition.** Weekly attestation of operative scope and training.

**Doctrinal anchor.** `OperativeAttestation` satisfies the pillar *'Line-operator entitlement and scope.'*.  At the Orientation tier the candidate understands the sovereign meaning of this concept, locates it in `KoreCard (teller operations)`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `OperativeAttestation` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `OperativeAttestation` with `BranchLedger` because both appear in `KoreCard (teller operations)`. They are distinct: `OperativeAttestation` is weekly attestation of operative scope and training while `BranchLedger` is ledger of branch-level operative events..


### 5.9 `BranchLedger`

**Definition.** Ledger of branch-level operative events.

**Doctrinal anchor.** `BranchLedger` satisfies the pillar *'Shift handover with sovereign witness.'*.  At the Orientation tier the candidate understands the sovereign meaning of this concept, locates it in `KoreNet.API (operations plane)`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `BranchLedger` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `BranchLedger` with `CustomerContactLog` because both appear in `KoreNet.API (operations plane)`. They are distinct: `BranchLedger` is ledger of branch-level operative events while `CustomerContactLog` is signed contact log for every customer interaction..


### 5.10 `CustomerContactLog`

**Definition.** Signed contact log for every customer interaction.

**Doctrinal anchor.** `CustomerContactLog` satisfies the pillar *'Runbook execution under LICK-signed persona.'*.  At the Orientation tier the candidate understands the sovereign meaning of this concept, locates it in `OmniView`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `CustomerContactLog` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `CustomerContactLog` with `FloorManagerManifest` because both appear in `OmniView`. They are distinct: `CustomerContactLog` is signed contact log for every customer interaction while `FloorManagerManifest` is manifest of active floor managers on duty..


### 5.11 `FloorManagerManifest`

**Definition.** Manifest of active floor managers on duty.

**Doctrinal anchor.** `FloorManagerManifest` satisfies the pillar *'Incident first-responder duties.'*.  At the Orientation tier the candidate understands the sovereign meaning of this concept, locates it in `KorePulse`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `FloorManagerManifest` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `FloorManagerManifest` with `OpsBreakGlass` because both appear in `KorePulse`. They are distinct: `FloorManagerManifest` is manifest of active floor managers on duty while `OpsBreakGlass` is break-glass procedure scoped to operational crises..


### 5.12 `OpsBreakGlass`

**Definition.** Break-glass procedure scoped to operational crises.

**Doctrinal anchor.** `OpsBreakGlass` satisfies the pillar *'Teller operations and client-facing conduct.'*.  At the Orientation tier the candidate understands the sovereign meaning of this concept, locates it in `KoreCard (teller operations)`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `OpsBreakGlass` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `OpsBreakGlass` with `OpsReattestation` because both appear in `KoreCard (teller operations)`. They are distinct: `OpsBreakGlass` is break-glass procedure scoped to operational crises while `OpsReattestation` is bi-weekly re-attestation cycle for operatives..



## 6. Regulatory Framework

### 6.1 ISO/IEC 27035 (Incident management)

The Kore Nation is obligated under *ISO/IEC 27035 (Incident management)* to maintain sovereign evidence of every operation performed within the Operative Family corridor. At the Orientation tier, candidates must know which operations require evidence under this standard, what form that evidence must take, and how long it must be retained.

The practical implication for `KoreNet.API (operations plane)` operators is that every state transition must produce a signed record satisfying this anchor's requirements before it is considered sovereign evidence. A record with `anchor_pending=true` beyond the SLO triggers automatic escalation to `CASE_ELEVATED`.


### 6.2 ISO 22301 (Business continuity management)

The Kore Nation is obligated under *ISO 22301 (Business continuity management)* to maintain sovereign evidence of every operation performed within the Operative Family corridor. At the Orientation tier, candidates must know which operations require evidence under this standard, what form that evidence must take, and how long it must be retained.

The practical implication for `OmniView` operators is that every state transition must produce a signed record satisfying this anchor's requirements before it is considered sovereign evidence. A record with `anchor_pending=true` beyond the SLO triggers automatic escalation to `CASE_ELEVATED`.


### 6.3 ISO 10002 (Customer complaint handling)

The Kore Nation is obligated under *ISO 10002 (Customer complaint handling)* to maintain sovereign evidence of every operation performed within the Operative Family corridor. At the Orientation tier, candidates must know which operations require evidence under this standard, what form that evidence must take, and how long it must be retained.

The practical implication for `KorePulse` operators is that every state transition must produce a signed record satisfying this anchor's requirements before it is considered sovereign evidence. A record with `anchor_pending=true` beyond the SLO triggers automatic escalation to `CASE_ELEVATED`.


### 6.4 FCA / FINRA conduct of business rules

The Kore Nation is obligated under *FCA / FINRA conduct of business rules* to maintain sovereign evidence of every operation performed within the Operative Family corridor. At the Orientation tier, candidates must know which operations require evidence under this standard, what form that evidence must take, and how long it must be retained.

The practical implication for `KoreCard (teller operations)` operators is that every state transition must produce a signed record satisfying this anchor's requirements before it is considered sovereign evidence. A record with `anchor_pending=true` beyond the SLO triggers automatic escalation to `CASE_ELEVATED`.


### 6.5 OSH / ILO guidelines on shift work

The Kore Nation is obligated under *OSH / ILO guidelines on shift work* to maintain sovereign evidence of every operation performed within the Operative Family corridor. At the Orientation tier, candidates must know which operations require evidence under this standard, what form that evidence must take, and how long it must be retained.

The practical implication for `KoreNet.API (operations plane)` operators is that every state transition must produce a signed record satisfying this anchor's requirements before it is considered sovereign evidence. A record with `anchor_pending=true` beyond the SLO triggers automatic escalation to `CASE_ELEVATED`.



## 7. Worked Exemplars

### 7.1 Normal-path exemplar

**Scenario.** A candidate submits a signed envelope to `KoreNet.API (operations plane)` requesting a `RoleClaim (OPS)` operation within corridor `corridor:sandbox:operative-or`.

**Observed path.**

1. Gateway validates the LICK signature; routes to `KoreNet.API (operations plane)`.
2. `KoreNet.API (operations plane)` validates the corridor entitlement against the persona handle.
3. The operation is accepted; a `RoleClaim (OPS)` record is written with `state_code=1`.
4. A KoreChain anchor is submitted; `anchor_tx_id` is populated within 90 seconds.
5. The caller receives HTTP 201 with the record identifier and anchor reference.

**Doctrinal note.** `RoleClaim (OPS)` (koreID JSON claim marking a principal as Operative family.) produces an evidence record that survives Board, regulator, and sovereign-auditor scrutiny. If step 4 times out, the record remains at `state_code=1` with `anchor_pending=true` until the compaction job resolves it.

---

### 7.2 Failure-mode exemplar

**Scenario.** A candidate submits a `ShiftHandoverEnvelope` envelope to `KoreNet.API (operations plane)` but the corridor is not whitelisted for the persona.

**Observed path.**

1. Gateway validates the LICK signature (passes).
2. `KoreNet.API (operations plane)` validates corridor entitlement — fails; reason `corridor_not_whitelisted`.
3. HTTP 403 returned with reason body.
4. Sentinel opens `CASE_OPEN` on the persona.
5. The attempt is logged with `state_code=0` (REJECTED); no record written.

**Doctrinal note.** `ShiftHandoverEnvelope` (signed handover record with witness persona.) must never transit on an unapproved corridor. The fail-closed posture means the operation is refused, not deferred.

---

### 7.3 Recovery exemplar

**Scenario.** A `LineRunbookEnvelope` record has been written but the KoreChain anchor transaction timed out after 300 seconds.

**Observed path.**

1. `KoreCard (teller operations)` detects `anchor_pending=true` on the record during compaction.
2. The compaction job re-submits the anchor payload.
3. On success, `anchor_tx_id` is populated and `anchor_pending` cleared.
4. The compaction event is recorded in the audit log.
5. If re-submission fails three times, the record enters `anchor_failed` state; Sentinel opens `CASE_ELEVATED` for human review.

**Doctrinal note.** `LineRunbookEnvelope` (signed runbook envelope tied to a specific operation.) must always reach an anchored state before it is considered sovereign evidence. A `anchor_failed` record is not acceptable as evidence until resolved by a Sovereign Auditor.

---

### 7.4 Cross-module interaction exemplar

**Scenario.** An operation requires `RoleClaim (OPS)` in `KoreNet.API (operations plane)` and `ShiftHandoverEnvelope` in `KoreCard (teller operations)` to complete atomically. `KoreNet.API (operations plane)` succeeds; `KoreCard (teller operations)` fails.

**Observed path.**

1. `KoreNet.API (operations plane)` writes the `RoleClaim (OPS)` record with `state_code=1`.
2. `KoreCard (teller operations)` rejects the `ShiftHandoverEnvelope` operation with `reason=validation_gap`.
3. The composite operation enters `state_code=5` (STUCK).
4. A Sovereign Auditor is notified via `CASE_ELEVATED`.
5. The Auditor reviews both records, confirms the `KoreNet.API (operations plane)` operation is valid, and manually invokes the `SovereignIntervention` recovery path to unwind the stuck state.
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

1. Signed extracts demonstrating `RoleClaim (OPS)` and `ShiftHandoverEnvelope` handling.
2. Operational notes tied to `KoreNet.API (operations plane)` and `KoreCard (teller operations)`.
3. A reviewed evidence bundle showing `LineRunbookEnvelope` and `FirstResponderDossier` in context.
4. An attributable case note or runbook reference using `TellerSession` correctly.
5. Viva notes, rubric sheets, and any countersignatures required by the Board.

### 8.2 Re-attestation cadence

Holders complete abbreviated annual re-attestation and full renewal at month 24. Re-attestation requires: role history, recent evidence samples, no unresolved Honour breach, and confirmation the holder can still interpret the track's named subsystem and evidence surfaces without doctrinal drift. A holder who cannot pass re-attestation must surrender the credential and re-sit the full programme.


## 9. Closing Statement

The Operative Family Orientation credential establishes the sovereign floor for correct handling of the track's real subsystems, regulatory anchors, and evidence surfaces. The holder is examined on attributable understanding — not on decorative familiarity — and is expected to preserve that standard in every corridor act for the lifetime of the credential.

The candidate who holds this credential has demonstrated, under sovereign examination conditions, understanding of `RoleClaim (OPS)`, `ShiftHandoverEnvelope`, `LineRunbookEnvelope`, and the full track doctrine as described in this handbook. That understanding is the credential.

*End of handbook.*
