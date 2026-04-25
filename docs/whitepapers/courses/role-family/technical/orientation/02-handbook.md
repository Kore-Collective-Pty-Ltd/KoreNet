# Role Family — Technical Family — Orientation (KN-RF-TEC) — Student Handbook

## 1. Abstract

This student handbook is the sovereign institutional textbook for the Role Family Technical Family Orientation credential (`KN-RF-TEC`). It is authored from the production codebase and sovereign operating doctrine of the Kore Nation. The handbook carries candidates from prerequisite literacy to doctrinal and practical competence at the Orientation tier.

The handbook covers the anchor modules — All core platform, DLT, and observability modules — and the sovereign doctrine that binds them. Every concept is anchored to a named subsystem; every claim is referenced to production code or a sovereign standard. The handbook is the examiner's marking reference and the candidate's study text throughout the programme.

The handbook is part of the six-artefact credential pack: `01-syllabus.md`, `02-handbook.md` (this document), `03-lab-runbook.md`, `04-mock-exam.md`, `05-case-scenarios.md`, and `06-instructor-guide.md`. All six artefacts together form the credential pack.

The handbook adopts sovereign institutional prose: third-person, formal present tense, British English. Commands appear in fenced code blocks; state machines and role matrices appear as tables; doctrinal statements appear as numbered lists.

## 2. Sovereign Pillars

1. Engineering boundaries — what TEC may author vs. what requires GOV consent.
2. Deployment entitlements and separation from production approvals.
3. Incident authoring and evidence discipline.
4. Sovereign code-review and sign-off cadence.
5. Postmortem ownership and corrective action doctrine.
6. Continuous re-attestation with manager + sovereign auditor.
7. Evidence must survive Board, regulator, and sovereign-auditor scrutiny.

## 3. Doctrinal Context

### 3.1 Why the handbook is authored

The Kore Nation operates the Technical Family corridor as a sovereign instrument — not a commercial offering, not an experiment, but a fiduciary instrument of sovereign settlement. The sovereign posture requires that operators understand, doctrinally, what they do when they act on this corridor: not merely which commands they execute, but what sovereign obligations those commands discharge.

The handbook exists to inculcate that doctrinal understanding. The Board of Examiners marks candidates against it; faculty calibrate rubric against it; regulators observe its fidelity to the production codebase. No deviation from the handbook's doctrine is acceptable in examination or in production.

### 3.2 The Technical Family track

The Technical Family track: *Builds, operates, and evolves KoreNet subsystems under sovereign discipline.*

Its anchor modules are All core platform, DLT, and observability modules. Its governing concepts include `RoleClaim (TEC)`, `ChangeEnvelope`, `ReviewQuorum`, `DeployEntitlement`, `IncidentScribe`, `OnCallManifest` and related production surfaces. Its regulatory anchors are: ISO/IEC 27001 (Information security management); ISO/IEC 20000-1 (Service management); NIST SP 800-53 (Security and Privacy Controls); SOC 2 Type II — Security, Availability, Processing Integrity; BCBS 239 (Risk data aggregation).

The track is one of the four role families in the Role Family programme. Each track has its own credential ladder (`orientation`); the Orientation tier is one step in that ladder.

### 3.3 Failure modes guarded against

The handbook is structured in part defensively — organised around the failure modes the Kore Nation guards against in this track:

- **RoleClaim (TEC) mishandling.** KoreID JSON claim marking a principal as Technical family. Incorrect handling produces evidence gaps that survive as Board findings.
- **ChangeEnvelope mishandling.** Signed change record covering a code or config change. Incorrect handling produces evidence gaps that survive as Board findings.
- **ReviewQuorum mishandling.** Two-reviewer minimum quorum with sovereign signoff trail. Incorrect handling produces evidence gaps that survive as Board findings.
- **DeployEntitlement mishandling.** Entitlement permitting deploy to a specific sovereign corridor. Incorrect handling produces evidence gaps that survive as Board findings.
- **IncidentScribe mishandling.** Role authoring incident dossiers for a fail-closed halt. Incorrect handling produces evidence gaps that survive as Board findings.
- **OnCallManifest mishandling.** Signed manifest enumerating active on-call personas. Incorrect handling produces evidence gaps that survive as Board findings.

Each failure mode has a defending discipline; each discipline has a named subsystem; each subsystem is covered in the module deep-dives below.

### 3.4 Regulatory posture

The track is anchored to the following sovereign standards:

1. ISO/IEC 27001 (Information security management)
2. ISO/IEC 20000-1 (Service management)
3. NIST SP 800-53 (Security and Privacy Controls)
4. SOC 2 Type II — Security, Availability, Processing Integrity
5. BCBS 239 (Risk data aggregation)

The Orientation tier requires familiarity with all anchors; higher tiers require the ability to defend compliance posture in writing or viva. No operation on this corridor is exempt from the regulatory framework.

## 4. Module Deep-Dives

### 4.1 All core platform, DLT, and observability modules

#### 4.1.1 Purpose and charter

`All core platform, DLT, and observability modules` is the sovereign control surface within the Technical Family track responsible for koreID JSON claim marking a principal as Technical family.  Its charter is to make `RoleClaim (TEC)` and related corridor evidence attributable, reviewable, and governable within the posture:

> "Engineering boundaries — what TEC may author vs. what requires GOV consent."

Every production action on `All core platform, DLT, and observability modules` is LICK-signed, timestamped, and anchored on KoreChain within the sovereign evidence SLO (90 seconds for write operations; 300 seconds for batch compactions). No operation completes without an anchor reference except under a documented sovereign compaction-lag waiver.

#### 4.1.2 Subsystems and named components

- **ChangeEnvelope service surface.** Signed change record covering a code or config change.
- **ReviewQuorum service surface.** Two-reviewer minimum quorum with sovereign signoff trail.
- **DeployEntitlement service surface.** Entitlement permitting deploy to a specific sovereign corridor.
- **IncidentScribe service surface.** Role authoring incident dossiers for a fail-closed halt.
- **OnCallManifest service surface.** Signed manifest enumerating active on-call personas.
- **SandboxEnvelope service surface.** Signed sandbox entitlement with scope and expiry.

#### 4.1.3 Canonical data model

| Field | Type | Meaning | Retention |
|---|---|---|---|
| `all_core_platf_id` | UUIDv4 PK | Primary identifier | 7 years |
| `corridor_ref` | varchar(64) | Corridor or routing reference | 7 years |
| `persona_ref` | varchar(128) | Responsible persona handle | 7 years |
| `state_code` | smallint | Canonical state ordinal | 7 years |
| `evidence_ref` | varchar(256) | Signed artefact or witness record pointer | 7 years |
| `anchor_tx_id` | varchar(128) | KoreChain anchor transaction reference | 7 years |
| `anchor_pending` | boolean | True if anchor SLO not yet met | 7 years |
| `recorded_at` | timestamptz | Timestamp of capture or state change | 7 years |

#### 4.1.4 Sovereign API surfaces

- `GET /v1/technical/all_core_platform,_dlt,_and_observability_modules/status`
- `GET /v1/technical/all_core_platform,_dlt,_and_observability_modules/evidence/{id}`
- `POST /v1/technical/all_core_platform,_dlt,_and_observability_modules/review`
- `POST /v1/technical/all_core_platform,_dlt,_and_observability_modules/attest`
- `POST /v1/technical/all_core_platform,_dlt,_and_observability_modules/anchor`

All endpoints require a valid LICK-signed `Authorization` header and an `X-Kore-Corridor` header matching the caller's entitlement scope. Requests lacking either header are refused with HTTP 401 and a Sentinel `CASE_OPEN`.

#### 4.1.5 `ChangeEnvelope` in context

`ChangeEnvelope` represents: *Signed change record covering a code or config change.*

Within `All core platform, DLT, and observability modules`, `ChangeEnvelope` makes the track's evidence and control surfaces reviewable during a Board or regulator inspection. At the Orientation tier, candidates must be able to:

1. Locate a `ChangeEnvelope` record in the sovereign audit trail within three minutes of a panel request.
2. Explain which doctrinal pillar the record satisfies.
3. Defend the evidence provenance without reference to a colleague or external notes.

#### 4.1.6 `ReviewQuorum` as governance surface

`ReviewQuorum` represents: *Two-reviewer minimum quorum with sovereign signoff trail.*

At the Orientation tier the candidate recognises `ReviewQuorum` when it appears in a viva scenario and can describe its relationship to the broader Technical Family governance surface, including the naming of the relevant module, the state code, and the doctrinal pillar.



## 5. Concept Dictionary

### 5.1 `RoleClaim (TEC)`

**Definition.** KoreID JSON claim marking a principal as Technical family.

**Doctrinal anchor.** `RoleClaim (TEC)` satisfies the pillar *'Engineering boundaries — what TEC may author vs. what requires GOV consent.'*.  At the Orientation tier the candidate understands the sovereign meaning of this concept, locates it in `All core platform, DLT, and observability modules`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `RoleClaim (TEC)` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `RoleClaim (TEC)` with `ChangeEnvelope` because both appear in `All core platform, DLT, and observability modules`. They are distinct: `RoleClaim (TEC)` is koreID JSON claim marking a principal as Technical family while `ChangeEnvelope` is signed change record covering a code or config change..


### 5.2 `ChangeEnvelope`

**Definition.** Signed change record covering a code or config change.

**Doctrinal anchor.** `ChangeEnvelope` satisfies the pillar *'Deployment entitlements and separation from production approvals.'*.  At the Orientation tier the candidate understands the sovereign meaning of this concept, locates it in `All core platform, DLT, and observability modules`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `ChangeEnvelope` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `ChangeEnvelope` with `ReviewQuorum` because both appear in `All core platform, DLT, and observability modules`. They are distinct: `ChangeEnvelope` is signed change record covering a code or config change while `ReviewQuorum` is two-reviewer minimum quorum with sovereign signoff trail..


### 5.3 `ReviewQuorum`

**Definition.** Two-reviewer minimum quorum with sovereign signoff trail.

**Doctrinal anchor.** `ReviewQuorum` satisfies the pillar *'Incident authoring and evidence discipline.'*.  At the Orientation tier the candidate understands the sovereign meaning of this concept, locates it in `All core platform, DLT, and observability modules`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `ReviewQuorum` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `ReviewQuorum` with `DeployEntitlement` because both appear in `All core platform, DLT, and observability modules`. They are distinct: `ReviewQuorum` is two-reviewer minimum quorum with sovereign signoff trail while `DeployEntitlement` is entitlement permitting deploy to a specific sovereign corridor..


### 5.4 `DeployEntitlement`

**Definition.** Entitlement permitting deploy to a specific sovereign corridor.

**Doctrinal anchor.** `DeployEntitlement` satisfies the pillar *'Sovereign code-review and sign-off cadence.'*.  At the Orientation tier the candidate understands the sovereign meaning of this concept, locates it in `All core platform, DLT, and observability modules`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `DeployEntitlement` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `DeployEntitlement` with `IncidentScribe` because both appear in `All core platform, DLT, and observability modules`. They are distinct: `DeployEntitlement` is entitlement permitting deploy to a specific sovereign corridor while `IncidentScribe` is role authoring incident dossiers for a fail-closed halt..


### 5.5 `IncidentScribe`

**Definition.** Role authoring incident dossiers for a fail-closed halt.

**Doctrinal anchor.** `IncidentScribe` satisfies the pillar *'Postmortem ownership and corrective action doctrine.'*.  At the Orientation tier the candidate understands the sovereign meaning of this concept, locates it in `All core platform, DLT, and observability modules`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `IncidentScribe` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `IncidentScribe` with `OnCallManifest` because both appear in `All core platform, DLT, and observability modules`. They are distinct: `IncidentScribe` is role authoring incident dossiers for a fail-closed halt while `OnCallManifest` is signed manifest enumerating active on-call personas..


### 5.6 `OnCallManifest`

**Definition.** Signed manifest enumerating active on-call personas.

**Doctrinal anchor.** `OnCallManifest` satisfies the pillar *'Continuous re-attestation with manager + sovereign auditor.'*.  At the Orientation tier the candidate understands the sovereign meaning of this concept, locates it in `All core platform, DLT, and observability modules`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `OnCallManifest` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `OnCallManifest` with `SandboxEnvelope` because both appear in `All core platform, DLT, and observability modules`. They are distinct: `OnCallManifest` is signed manifest enumerating active on-call personas while `SandboxEnvelope` is signed sandbox entitlement with scope and expiry..


### 5.7 `SandboxEnvelope`

**Definition.** Signed sandbox entitlement with scope and expiry.

**Doctrinal anchor.** `SandboxEnvelope` satisfies the pillar *'Evidence must survive Board, regulator, and sovereign-auditor scrutiny.'*.  At the Orientation tier the candidate understands the sovereign meaning of this concept, locates it in `All core platform, DLT, and observability modules`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `SandboxEnvelope` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `SandboxEnvelope` with `BuildProvenance` because both appear in `All core platform, DLT, and observability modules`. They are distinct: `SandboxEnvelope` is signed sandbox entitlement with scope and expiry while `BuildProvenance` is attested build provenance including SBOM and signer..


### 5.8 `BuildProvenance`

**Definition.** Attested build provenance including SBOM and signer.

**Doctrinal anchor.** `BuildProvenance` satisfies the pillar *'Engineering boundaries — what TEC may author vs. what requires GOV consent.'*.  At the Orientation tier the candidate understands the sovereign meaning of this concept, locates it in `All core platform, DLT, and observability modules`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `BuildProvenance` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `BuildProvenance` with `ReattestationWindow` because both appear in `All core platform, DLT, and observability modules`. They are distinct: `BuildProvenance` is attested build provenance including SBOM and signer while `ReattestationWindow` is monthly re-attestation window for TEC principals..


### 5.9 `ReattestationWindow`

**Definition.** Monthly re-attestation window for TEC principals.

**Doctrinal anchor.** `ReattestationWindow` satisfies the pillar *'Deployment entitlements and separation from production approvals.'*.  At the Orientation tier the candidate understands the sovereign meaning of this concept, locates it in `All core platform, DLT, and observability modules`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `ReattestationWindow` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `ReattestationWindow` with `CodeCustodyKey` because both appear in `All core platform, DLT, and observability modules`. They are distinct: `ReattestationWindow` is monthly re-attestation window for TEC principals while `CodeCustodyKey` is signing key ceremony bound to TEC family members..


### 5.10 `CodeCustodyKey`

**Definition.** Signing key ceremony bound to TEC family members.

**Doctrinal anchor.** `CodeCustodyKey` satisfies the pillar *'Incident authoring and evidence discipline.'*.  At the Orientation tier the candidate understands the sovereign meaning of this concept, locates it in `All core platform, DLT, and observability modules`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `CodeCustodyKey` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `CodeCustodyKey` with `ChaosDrillLog` because both appear in `All core platform, DLT, and observability modules`. They are distinct: `CodeCustodyKey` is signing key ceremony bound to TEC family members while `ChaosDrillLog` is ledger of chaos drills each TEC engineer has participated in..


### 5.11 `ChaosDrillLog`

**Definition.** Ledger of chaos drills each TEC engineer has participated in.

**Doctrinal anchor.** `ChaosDrillLog` satisfies the pillar *'Sovereign code-review and sign-off cadence.'*.  At the Orientation tier the candidate understands the sovereign meaning of this concept, locates it in `All core platform, DLT, and observability modules`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `ChaosDrillLog` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `ChaosDrillLog` with `KnownDependencyRegistry` because both appear in `All core platform, DLT, and observability modules`. They are distinct: `ChaosDrillLog` is ledger of chaos drills each TEC engineer has participated in while `KnownDependencyRegistry` is registry of third-party dependencies and their review status..


### 5.12 `KnownDependencyRegistry`

**Definition.** Registry of third-party dependencies and their review status.

**Doctrinal anchor.** `KnownDependencyRegistry` satisfies the pillar *'Postmortem ownership and corrective action doctrine.'*.  At the Orientation tier the candidate understands the sovereign meaning of this concept, locates it in `All core platform, DLT, and observability modules`, and can describe what goes wrong when it is absent or mis-applied.

**Assessment signal.** In a viva, a panel member may present a scenario where `KnownDependencyRegistry` is missing or corrupted. The candidate names the subsystem, identifies the failure, states the recovery procedure, and cites the applicable regulatory anchor.

**Common misreading.** Candidates sometimes equate `KnownDependencyRegistry` with `PerformanceBudgetContract` because both appear in `All core platform, DLT, and observability modules`. They are distinct: `KnownDependencyRegistry` is registry of third-party dependencies and their review status while `PerformanceBudgetContract` is budget contract binding TEC deliverables to SLOs..



## 6. Regulatory Framework

### 6.1 ISO/IEC 27001 (Information security management)

The Kore Nation is obligated under *ISO/IEC 27001 (Information security management)* to maintain sovereign evidence of every operation performed within the Technical Family corridor. At the Orientation tier, candidates must know which operations require evidence under this standard, what form that evidence must take, and how long it must be retained.

The practical implication for `All core platform, DLT, and observability modules` operators is that every state transition must produce a signed record satisfying this anchor's requirements before it is considered sovereign evidence. A record with `anchor_pending=true` beyond the SLO triggers automatic escalation to `CASE_ELEVATED`.


### 6.2 ISO/IEC 20000-1 (Service management)

The Kore Nation is obligated under *ISO/IEC 20000-1 (Service management)* to maintain sovereign evidence of every operation performed within the Technical Family corridor. At the Orientation tier, candidates must know which operations require evidence under this standard, what form that evidence must take, and how long it must be retained.

The practical implication for `All core platform, DLT, and observability modules` operators is that every state transition must produce a signed record satisfying this anchor's requirements before it is considered sovereign evidence. A record with `anchor_pending=true` beyond the SLO triggers automatic escalation to `CASE_ELEVATED`.


### 6.3 NIST SP 800-53 (Security and Privacy Controls)

The Kore Nation is obligated under *NIST SP 800-53 (Security and Privacy Controls)* to maintain sovereign evidence of every operation performed within the Technical Family corridor. At the Orientation tier, candidates must know which operations require evidence under this standard, what form that evidence must take, and how long it must be retained.

The practical implication for `All core platform, DLT, and observability modules` operators is that every state transition must produce a signed record satisfying this anchor's requirements before it is considered sovereign evidence. A record with `anchor_pending=true` beyond the SLO triggers automatic escalation to `CASE_ELEVATED`.


### 6.4 SOC 2 Type II — Security, Availability, Processing Integrity

The Kore Nation is obligated under *SOC 2 Type II — Security, Availability, Processing Integrity* to maintain sovereign evidence of every operation performed within the Technical Family corridor. At the Orientation tier, candidates must know which operations require evidence under this standard, what form that evidence must take, and how long it must be retained.

The practical implication for `All core platform, DLT, and observability modules` operators is that every state transition must produce a signed record satisfying this anchor's requirements before it is considered sovereign evidence. A record with `anchor_pending=true` beyond the SLO triggers automatic escalation to `CASE_ELEVATED`.


### 6.5 BCBS 239 (Risk data aggregation)

The Kore Nation is obligated under *BCBS 239 (Risk data aggregation)* to maintain sovereign evidence of every operation performed within the Technical Family corridor. At the Orientation tier, candidates must know which operations require evidence under this standard, what form that evidence must take, and how long it must be retained.

The practical implication for `All core platform, DLT, and observability modules` operators is that every state transition must produce a signed record satisfying this anchor's requirements before it is considered sovereign evidence. A record with `anchor_pending=true` beyond the SLO triggers automatic escalation to `CASE_ELEVATED`.



## 7. Worked Exemplars

### 7.1 Normal-path exemplar

**Scenario.** A candidate submits a signed envelope to `All core platform, DLT, and observability modules` requesting a `RoleClaim (TEC)` operation within corridor `corridor:sandbox:technical-or`.

**Observed path.**

1. Gateway validates the LICK signature; routes to `All core platform, DLT, and observability modules`.
2. `All core platform, DLT, and observability modules` validates the corridor entitlement against the persona handle.
3. The operation is accepted; a `RoleClaim (TEC)` record is written with `state_code=1`.
4. A KoreChain anchor is submitted; `anchor_tx_id` is populated within 90 seconds.
5. The caller receives HTTP 201 with the record identifier and anchor reference.

**Doctrinal note.** `RoleClaim (TEC)` (koreID JSON claim marking a principal as Technical family.) produces an evidence record that survives Board, regulator, and sovereign-auditor scrutiny. If step 4 times out, the record remains at `state_code=1` with `anchor_pending=true` until the compaction job resolves it.

---

### 7.2 Failure-mode exemplar

**Scenario.** A candidate submits a `ChangeEnvelope` envelope to `All core platform, DLT, and observability modules` but the corridor is not whitelisted for the persona.

**Observed path.**

1. Gateway validates the LICK signature (passes).
2. `All core platform, DLT, and observability modules` validates corridor entitlement — fails; reason `corridor_not_whitelisted`.
3. HTTP 403 returned with reason body.
4. Sentinel opens `CASE_OPEN` on the persona.
5. The attempt is logged with `state_code=0` (REJECTED); no record written.

**Doctrinal note.** `ChangeEnvelope` (signed change record covering a code or config change.) must never transit on an unapproved corridor. The fail-closed posture means the operation is refused, not deferred.

---

### 7.3 Recovery exemplar

**Scenario.** A `ReviewQuorum` record has been written but the KoreChain anchor transaction timed out after 300 seconds.

**Observed path.**

1. `All core platform, DLT, and observability modules` detects `anchor_pending=true` on the record during compaction.
2. The compaction job re-submits the anchor payload.
3. On success, `anchor_tx_id` is populated and `anchor_pending` cleared.
4. The compaction event is recorded in the audit log.
5. If re-submission fails three times, the record enters `anchor_failed` state; Sentinel opens `CASE_ELEVATED` for human review.

**Doctrinal note.** `ReviewQuorum` (two-reviewer minimum quorum with sovereign signoff trail.) must always reach an anchored state before it is considered sovereign evidence. A `anchor_failed` record is not acceptable as evidence until resolved by a Sovereign Auditor.

---

### 7.4 Cross-module interaction exemplar

**Scenario.** An operation requires `RoleClaim (TEC)` in `All core platform, DLT, and observability modules` and `ChangeEnvelope` in `All core platform, DLT, and observability modules` to complete atomically. `All core platform, DLT, and observability modules` succeeds; `All core platform, DLT, and observability modules` fails.

**Observed path.**

1. `All core platform, DLT, and observability modules` writes the `RoleClaim (TEC)` record with `state_code=1`.
2. `All core platform, DLT, and observability modules` rejects the `ChangeEnvelope` operation with `reason=validation_gap`.
3. The composite operation enters `state_code=5` (STUCK).
4. A Sovereign Auditor is notified via `CASE_ELEVATED`.
5. The Auditor reviews both records, confirms the `All core platform, DLT, and observability modules` operation is valid, and manually invokes the `SovereignIntervention` recovery path to unwind the stuck state.
6. Both records are updated to `state_code=3` (CANCELLED) with the Auditor's persona reference and the intervention anchor on KoreChain.

**Doctrinal note.** Cross-module atomicity is a sovereign obligation. A partially-completed operation is never acceptable as a completed operation, even if one leg was successful.


## 8. Assessment Architecture

| Surface | Weight | Notes |
|---|---:|---|
| Written examination | 50% | Closed-book sovereign written paper |
| Laboratory corridor assessment | 30% | Corridor, case, or workshop evaluation |
| Viva / case defence | 20% | Oral defence anchored to evidence and doctrine |

- Pass threshold: **60%** aggregate.
- Distinction threshold: **75%** aggregate.
- All mandatory evidence artefacts must be submitted before marking is finalised.
- Appeals: Academy Registrar within 10 working days of result issue.

### 8.1 Mandatory evidence artefacts

The following artefacts are mandatory before marking is finalised:

1. Signed extracts demonstrating `RoleClaim (TEC)` and `ChangeEnvelope` handling.
2. Operational notes tied to `All core platform, DLT, and observability modules` and `All core platform, DLT, and observability modules`.
3. A reviewed evidence bundle showing `ReviewQuorum` and `DeployEntitlement` in context.
4. An attributable case note or runbook reference using `IncidentScribe` correctly.
5. Viva notes, rubric sheets, and any countersignatures required by the Board.

### 8.2 Re-attestation cadence

Holders complete abbreviated annual re-attestation and full renewal at month 24. Re-attestation requires: role history, recent evidence samples, no unresolved Honour breach, and confirmation the holder can still interpret the track's named subsystem and evidence surfaces without doctrinal drift. A holder who cannot pass re-attestation must surrender the credential and re-sit the full programme.


## 9. Closing Statement

The Technical Family Orientation credential establishes the sovereign floor for correct handling of the track's real subsystems, regulatory anchors, and evidence surfaces. The holder is examined on attributable understanding — not on decorative familiarity — and is expected to preserve that standard in every corridor act for the lifetime of the credential.

The candidate who holds this credential has demonstrated, under sovereign examination conditions, understanding of `RoleClaim (TEC)`, `ChangeEnvelope`, `ReviewQuorum`, and the full track doctrine as described in this handbook. That understanding is the credential.

*End of handbook.*
