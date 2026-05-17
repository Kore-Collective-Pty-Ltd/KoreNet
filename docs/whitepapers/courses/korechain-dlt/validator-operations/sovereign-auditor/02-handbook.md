# KoreChain-DLT — Validator Operations — Sovereign Auditor (KN-SA-DLT-VO) — Student Handbook

## 1. Abstract

This student handbook is the sovereign institutional textbook for the KoreChain-DLT Validator Operations Sovereign Auditor credential (`KN-SA-DLT-VO`, reference `KN-CM-DLT-VO-SA-001`). It is authored from the production codebase and sovereign operating doctrine of the Kore Nation. The handbook carries candidates from prerequisite literacy to doctrinal and practical audit competence at the Sovereign Auditor tier within the Validator Operations track.

The handbook covers the anchor modules — KoreChain.Validators, KoreChain, and KoreMesh (validator transport) — and the sovereign audit doctrine that binds them. Every concept is anchored to a named subsystem; every claim is referenced to production code or a sovereign standard. The handbook functions simultaneously as the examiner's marking reference and the candidate's study text throughout the programme.

The Sovereign Auditor tier within the Validator Operations track prepares candidates to audit the production surfaces of `GenesisPipeline`, `ValidatorKeyHierarchy`, `BFTQuorum`, `EpochRotation`, `SlashingLedger`, `DoubleSignGuard`, `SafetyLivenessPair`, `ValidatorDossier`, `AttestationGossip`, `ConsensusReplay`, `CheckpointManifest`, `BondSlashSchedule`, `FinalityCertificate`, `ValidatorUptimeSLO`, and `EpochRetroAttestation`. Audit work at this tier is evidence-driven, doctrine-anchored, and Board-reportable.

The handbook is part of the six-artefact credential pack: `01-syllabus.md`, `02-handbook.md` (this document), `03-lab-runbook.md`, `04-mock-exam.md`, `05-case-scenarios.md`, and `06-instructor-guide.md`. All six artefacts together constitute the credential pack for `KN-SA-DLT-VO`.

The handbook adopts sovereign institutional prose: third-person, formal present tense, British English. Commands appear in fenced code blocks; state machines and role matrices appear as tables; doctrinal statements appear as numbered lists. The Sovereign Auditor is expected to reproduce this register in all examination deliverables, Board reports, and viva responses.

## 2. Sovereign Pillars

1. Genesis pipeline — stage-gated validator activation.
2. BFT quorum maths and threshold-signature operation.
3. Epoch rotation and key hygiene.
4. Slashing conditions and forfeiture ledger.
5. Validator observability — DriftScore, QuestLedger.
6. Disaster recovery with deterministic replay.
7. Evidence must survive Board, regulator, and sovereign-auditor scrutiny.

The Sovereign Auditor does not merely know these pillars; the Sovereign Auditor is responsible for certifying that every pillar is evidenced in the AuditBundle, that deficiencies against any pillar trigger a formal finding, and that the Board receives a written audit opinion referencing each pillar by number.

## 3. Doctrinal Context

### 3.1 Why the Sovereign Auditor exists in the Validator Operations track

The Kore Nation operates the Validator Operations corridor as a sovereign instrument of distributed trust. Validators are not commodity infrastructure; they are signatories to the Kore Nation's consensus mechanism and, through that mechanism, to every settlement decision the network makes. The integrity of the validator set is the integrity of sovereign settlement.

The Sovereign Auditor role exists because no operational team — however technically proficient — can self-certify its own compliance posture to the standard required by the Board of Examiners, the regulator, or the Bond Court. The Sovereign Auditor is the independent assurance function that bridges operational output and doctrinal accountability.

At the Sovereign Auditor tier, the candidate does not operate the validator; the candidate reviews and opines upon the evidence that the operator has produced. The audit function encompasses evidence completeness review for validator events (votes, state transitions, slashing records), quorum verification (minimum signatures met, key provenance), AuditBundle assembly for validator operations, Board-level reporting on consensus compliance, issuance of audit opinions on validator integrity, SovereignIntervention triggers for quorum failures, review of slashing-record legitimacy, Bond Court escalation for validator misconduct, and deficiency remediation oversight.

The Sovereign Auditor is bound by the Bond of Honour in a manner that is absolute and unconditional. Any audit finding suppressed, any evidence withheld, or any opinion issued under external pressure must be escalated to the Board of Examiners immediately. The Bond Court may convene on the Sovereign Auditor if the auditor is found to have compromised audit integrity.

### 3.2 The Validator Operations track from the audit perspective

The Validator Operations track is chartered to: *Operate a production KoreChain validator under sovereign discipline.* From the audit perspective, this charter translates into a set of auditable obligations:

1. Every validator activation must pass through `GenesisPipeline` with cryptographic stage gates; evidence of every gate must exist in the evidence store, LICK-signed, KoreChain-anchored within the 90-second SLO.
2. The `ValidatorKeyHierarchy` (root, epoch, and operational keys) must be held in HSM custody; the audit record must confirm custody at every epoch boundary.
3. `BFTQuorum` must be satisfied at every block proposal; the ⌈2N/3⌉+1 threshold must be documented with named validator signatures; any shortfall triggers a SovereignIntervention.
4. `EpochRotation` must produce a committed validator-set commitment at each epoch boundary; the commitment record must be anchored within 15 minutes of the boundary event.
5. `SlashingLedger` entries must be complete, attributable, and reviewed by the Sovereign Auditor before any penalty is enforced; incomplete or unsubstantiated slashing records are a Critical finding.
6. `DoubleSignGuard` must be active at all times; any deactivation window must be documented with a sovereign waiver signed by two authorised officers.
7. `ConsensusReplay` evidence must be available for every incident retrospective; the Sovereign Auditor uses it to verify that the incident timeline is internally consistent.

The track's regulatory anchors are: BIS Principles for Financial Market Infrastructures; MAS Notice PSN02 (PT & DPT operators); ISO/IEC 27035 (Incident management); SOC 2 Type II; IOSCO Principles for the oversight of ETN/ETP markets. The Sovereign Auditor must be able to map every audit finding to at least one regulatory anchor.

### 3.3 Failure modes and audit exposure

The handbook is structured in part defensively, organised around the failure modes the Kore Nation guards against in this track. The Sovereign Auditor must be able to recognise each failure mode in live evidence, classify it using the severity matrix in §8, and escalate appropriately.

**GenesisPipeline failure.** The activation pipeline fails to complete a cryptographic stage gate, leaving the validator in an intermediate state. The evidence artefact shows `anchor_pending=true` beyond the SLO. The Sovereign Auditor raises a Critical finding: evidence completeness failure at the activation stage.

**ValidatorKeyHierarchy failure.** The operational key is not derived from the epoch key, or the epoch key is not in HSM custody. The custody attestation is absent from the AuditBundle. The Sovereign Auditor raises a Critical finding: key provenance gap.

**BFTQuorum shortfall.** A block is proposed without the required ⌈2N/3⌉+1 signatures. The `FinalityCertificate` is signed by fewer validators than the threshold. The Sovereign Auditor triggers a SovereignIntervention and raises a Critical finding: consensus integrity breach.

**EpochRotation gap.** The validator set commitment at an epoch boundary is not anchored within 15 minutes of the boundary event. The `CheckpointManifest` is missing or late. The Sovereign Auditor raises a Major finding: epoch evidence gap.

**SlashingLedger incompleteness.** A slashing event is recorded without a full offence record: no witness attestation, no `BondSlashSchedule` reference, no correlation to a `DoubleSignGuard` trigger. The Sovereign Auditor raises a Critical finding: slashing-record integrity failure.

**DoubleSignGuard deactivation.** The detector is found to be inactive during a block production window without a sovereign waiver. The Sovereign Auditor raises a Critical finding and initiates Bond Court escalation.

**SafetyLivenessPair violation.** The safety invariant (no two conflicting blocks finalised) or the liveness invariant (the chain makes progress) is violated. Evidence of the violation exists in `ConsensusReplay` output. The Sovereign Auditor raises a Critical finding and triggers SovereignIntervention.

**AttestationGossip gap.** Peer gossip records are missing for an epoch, leaving attestation provenance unverifiable. The Sovereign Auditor raises a Major finding: evidence completeness failure in the transport layer.

**CheckpointManifest absence.** No committed checkpoint exists for a multi-epoch window. The Sovereign Auditor raises a Major finding and requests `ConsensusReplay` evidence to confirm state continuity.

**BondSlashSchedule non-application.** A slashing event occurred but the economic penalty schedule was not applied. The Sovereign Auditor raises a Critical finding: forfeiture doctrine breach.

Each failure mode has a defending discipline; each discipline has a named subsystem; each subsystem is covered in the module deep-dives below.

### 3.4 Regulatory posture

The track is anchored to the following sovereign standards. The Sovereign Auditor must hold working familiarity with each standard and must be able to map audit findings to specific requirements within each standard.

1. **BIS Principles for Financial Market Infrastructures.** Principle 17 (Operational risk) requires that financial market infrastructures identify, monitor, and manage operational risks. The Sovereign Auditor applies this principle when reviewing validator uptime evidence, quorum records, and incident retrospectives. Any finding that exposes a gap in operational risk management is reported against this anchor.

2. **MAS Notice PSN02 (PT & DPT operators).** MAS Notice PSN02 imposes specific requirements on payment token and digital payment token operators, including requirements for governance, risk management, and incident reporting. The Sovereign Auditor applies this notice when reviewing validator governance records, key custody attestations, and incident dossiers.

3. **ISO/IEC 27035 (Incident management).** The standard defines a five-phase incident management process: plan and prepare, detect and report, assess and decide, respond, and learn. The Sovereign Auditor maps every validator incident retrospective to these phases and raises findings where phases are skipped or inadequately documented.

4. **SOC 2 Type II.** The trust services criteria require continuous controls operation and evidence over the audit period. The Sovereign Auditor reviews the operator's SOC 2 evidence portfolio as part of the AuditBundle review and raises findings where evidence gaps create coverage failures.

5. **IOSCO Principles for the oversight of ETN/ETP markets.** The principles address governance, transparency, and market integrity. The Sovereign Auditor applies them when reviewing validator dossiers, governance records, and Board-level disclosures.

### 3.5 Bond of Honour and audit integrity

The Bond of Honour is the foundational covenant of the Kore Nation. At the Sovereign Auditor tier, the Bond imposes the following obligations on the auditor:

- The auditor must issue audit opinions that reflect the evidence, regardless of operational pressure, seniority of the auditee, or commercial implications.
- The auditor must not suppress, delay, or qualify findings in a manner that misrepresents the evidence.
- The auditor must recuse themselves from any audit engagement where a conflict of interest exists and must disclose that conflict to the Board of Examiners within 24 hours.
- The auditor must maintain the confidentiality of all audit evidence and opinions except as required by the Board of Examiners, the regulator, or the Bond Court.
- The auditor must co-operate fully with any Bond Court proceeding involving the track, including the production of all evidence, correspondence, and working papers.

Any violation of these Bond obligations is a ground for credential revocation without notice, independent of any other proceeding.

## 4. Module Deep-Dives — Auditor Perspective

### 4.1 KoreChain.Validators — Audit Perspective

#### 4.1.1 What to audit in KoreChain.Validators

The Sovereign Auditor reviews the following surfaces in `KoreChain.Validators`:

1. **Activation records.** Every `GenesisPipeline` activation event must have a complete evidence record: stage-gate attestation, LICK signature, KoreChain anchor reference, and a final `state_code` indicating successful activation.
2. **Epoch commitment records.** Every `EpochRotation` event must produce a validator-set commitment with a KoreChain anchor within 15 minutes of the epoch boundary.
3. **Safety and liveness logs.** The `SafetyLivenessPair` invariant must be documented per block proposal; any exception must be escalated and annotated.
4. **Replay artefacts.** Post-incident `ConsensusReplay` output must be complete, covering the full incident window, and must reconcile with the live event log.
5. **Finality certificates.** Every `FinalityCertificate` must carry the required quorum of validator signatures; the auditor verifies the signature count against the ⌈2N/3⌉+1 threshold.
6. **ValidatorUptimeSLO compliance.** The 99.95% block-signing availability SLO must be evidenced per epoch; any epoch below threshold must have an incident dossier.

#### 4.1.2 Completeness criteria for KoreChain.Validators evidence

An evidence record for `KoreChain.Validators` is complete if and only if all of the following fields are populated and verifiable:

| Field | Completeness requirement |
|---|---|
| `korechain_vali_id` | UUIDv4, unique, not null |
| `corridor_ref` | Non-null; matches the registered corridor for the epoch |
| `persona_ref` | Non-null; matches the LICK-signing persona |
| `state_code` | Non-null; terminal state for the operation type |
| `evidence_ref` | Non-null; LICK-signed artefact verifiable at review time |
| `anchor_tx_id` | Non-null; KoreChain anchor within the applicable SLO |
| `anchor_pending` | False at the time of AuditBundle assembly |
| `recorded_at` | Non-null; within the epoch boundary window |

Any record failing one or more completeness criteria is flagged as an evidence gap. The severity of the finding depends on the operation type and the regulatory anchor implicated.

#### 4.1.3 Red flags in KoreChain.Validators evidence

The Sovereign Auditor must treat the following as red flags requiring immediate investigation and documented resolution:

- Any `GenesisPipeline` record with `anchor_pending=true` beyond 300 seconds.
- Any `FinalityCertificate` record where the embedded signature count is below ⌈2N/3⌉+1.
- Any `EpochRotation` record without a corresponding `CheckpointManifest` anchor.
- Any `ConsensusReplay` artefact that does not reconcile with the incident timeline in the dossier.
- Any `SafetyLivenessPair` log entry showing a violation without a corresponding incident dossier.
- Any `ValidatorUptimeSLO` epoch record below 99.95% without an approved incident dossier.
- Any evidence record with a `recorded_at` timestamp more than 5 minutes outside the expected window.
- Any batch of records where more than 5% have `anchor_tx_id=null`.

#### 4.1.4 Audit procedures for KoreChain.Validators

The Sovereign Auditor applies the following procedures when auditing `KoreChain.Validators`:

**Procedure VO-SA-KCV-01: Activation evidence review.**
The auditor queries the `KoreChain.Validators` evidence store for all `GenesisPipeline` records in the audit scope window. For each record, the auditor verifies: LICK signature, anchor reference, and terminal state code. Completeness failures are recorded in the AuditBundle findings register.

```bash
korecli validator-operations query \
  --module korechain-validators \
  --concept genesispipeline \
  --from $AUDIT_START \
  --to $AUDIT_END \
  --corridor $AUDIT_CORRIDOR \
  --format json \
  --out ./auditbundle/kcv-activation-records.json
```

**Procedure VO-SA-KCV-02: Epoch commitment review.**
The auditor queries all `EpochRotation` records and verifies that each has a corresponding `CheckpointManifest` anchor within 15 minutes of the epoch boundary. Any gap is a Major finding.

```bash
korecli validator-operations query \
  --module korechain-validators \
  --concept epochrotation \
  --from $AUDIT_START \
  --to $AUDIT_END \
  --corridor $AUDIT_CORRIDOR \
  --format json \
  --out ./auditbundle/kcv-epoch-records.json
```

**Procedure VO-SA-KCV-03: Finality certificate quorum verification.**
The auditor extracts all `FinalityCertificate` records and, for each, counts the embedded validator signatures. Any certificate below the ⌈2N/3⌉+1 threshold is a Critical finding triggering SovereignIntervention.

```bash
korecli validator-operations query \
  --module korechain-validators \
  --concept finalitycertificate \
  --from $AUDIT_START \
  --to $AUDIT_END \
  --corridor $AUDIT_CORRIDOR \
  --verify-quorum \
  --quorum-threshold $QUORUM_THRESHOLD \
  --format json \
  --out ./auditbundle/kcv-finality-records.json
```

**Procedure VO-SA-KCV-04: Uptime SLO review.**
The auditor extracts the `ValidatorUptimeSLO` metric per epoch. Any epoch below 99.95% is flagged; the auditor retrieves the associated incident dossier and verifies its completeness per ISO/IEC 27035.

```bash
korecli validator-operations query \
  --module korechain-validators \
  --concept validatoruptimeslo \
  --from $AUDIT_START \
  --to $AUDIT_END \
  --corridor $AUDIT_CORRIDOR \
  --slo-threshold 99.95 \
  --format json \
  --out ./auditbundle/kcv-uptime-records.json
```

#### 4.1.5 GenesisPipeline audit surface

`GenesisPipeline` represents: *Validator activation pipeline with cryptographic stage gates.*

The Sovereign Auditor treats `GenesisPipeline` as the foundational evidence surface of the validator lifecycle. A validator that has not passed through all stage gates of `GenesisPipeline` is not a legitimate participant in consensus. The auditor must be able to reconstruct the full activation chain for any validator in the audit scope from the evidence store.

The stage-gate evidence must include: the initiating persona, the sovereign officer countersigning each gate, the cryptographic proof of gate completion, and the KoreChain anchor for each gate event. Missing stage-gate evidence is a Critical finding regardless of whether the validator subsequently operated correctly.

The Sovereign Auditor notes that `GenesisPipeline` satisfies doctrinal pillar 1: *Genesis pipeline — stage-gated validator activation.* Any audit finding against `GenesisPipeline` is reported against this pillar in the Board opinion.

#### 4.1.6 EpochRotation audit surface

`EpochRotation` represents: *Periodic epoch boundary with validator set commitment.*

The Sovereign Auditor reviews every epoch boundary event to confirm that the validator set commitment is cryptographically complete, KoreChain-anchored, and signed by the required quorum of validators. The commitment must be published before the first block of the new epoch is proposed.

The auditor verifies the `EpochRetroAttestation` artefact that must accompany each epoch rotation. This retrospective attestation confirms that the validators performed their duties during the completed epoch. Missing or unsigned `EpochRetroAttestation` records are a Major finding.

`EpochRotation` satisfies doctrinal pillar 4: *Slashing conditions and forfeiture ledger.* Epoch boundary gaps that expose slashing events to procedural challenge are treated as amplifying factors in the severity assessment.

#### 4.1.7 SafetyLivenessPair audit surface

`SafetyLivenessPair` represents: *Invariant pair observed on every block proposal.*

The Sovereign Auditor reviews the safety and liveness monitoring logs for the audit period. The safety invariant requires that no two conflicting blocks be finalised; the liveness invariant requires that the chain continues to make progress. Violations of either invariant are Critical findings.

The auditor cross-references safety and liveness exceptions against the incident dossier register. Any exception without a corresponding dossier is a documentation finding (Moderate) compounding the underlying invariant finding.

#### 4.1.8 ConsensusReplay audit surface

`ConsensusReplay` represents: *Deterministic replay tool for post-incident forensics.*

The Sovereign Auditor uses `ConsensusReplay` output as the primary evidentiary source for reconstructing validator behaviour during incidents. The auditor verifies that `ConsensusReplay` artefacts exist for every incident in the audit scope and that the replay is internally consistent with the live event log.

Inconsistencies between `ConsensusReplay` output and the live event log suggest either evidence tampering or replay tool failure. Either scenario is a Critical finding. The auditor preserves a copy of both the replay artefact and the live log in the AuditBundle under chain-of-custody controls.

#### 4.1.9 FinalityCertificate audit surface

`FinalityCertificate` represents: *Quorum-signed finality artefact for external consumers.*

The `FinalityCertificate` is the public-facing evidence of consensus completion. The Sovereign Auditor treats every certificate as a signed representation to external parties that consensus was validly achieved. A certificate below the quorum threshold is a fraudulent representation and is treated accordingly as a Critical finding with Bond Court escalation.

The auditor verifies: the signature count, the identity of each signing validator, the correspondence between signatories and the registered validator set for the epoch, and the KoreChain anchor of the certificate. Any discrepancy in the signatory set is a Key Provenance finding.

### 4.2 KoreChain — Audit Perspective

#### 4.2.1 What to audit in KoreChain

The Sovereign Auditor reviews the following surfaces in `KoreChain`:

1. **Key hierarchy records.** Every `ValidatorKeyHierarchy` record must confirm HSM custody of the root, epoch, and operational keys. The derivation chain must be documented and verifiable.
2. **Slashing ledger entries.** Every `SlashingLedger` entry must be complete: offence description, witness attestations, `BondSlashSchedule` reference, enforcement decision, and KoreChain anchor.
3. **Validator dossiers.** Every `ValidatorDossier` must cover the legal entity, custody arrangement, and insurance position of the validator operator. Outdated or incomplete dossiers are a Moderate finding.
4. **Checkpoint manifests.** Every `CheckpointManifest` must exist at the committed interval; gaps in the manifest sequence are a Major finding.
5. **Uptime SLO compliance evidence.** The 99.95% uptime SLO is documented per epoch in the `ValidatorUptimeSLO` record; the auditor cross-references this with the `FinalityCertificate` signing record.

#### 4.2.2 Completeness criteria for KoreChain evidence

An evidence record for `KoreChain` is complete if and only if all of the following fields are populated and verifiable:

| Field | Completeness requirement |
|---|---|
| `korechain_id` | UUIDv4, unique, not null |
| `corridor_ref` | Non-null; matches the registered corridor for the epoch |
| `persona_ref` | Non-null; matches the LICK-signing persona |
| `state_code` | Non-null; terminal state for the operation type |
| `evidence_ref` | Non-null; LICK-signed artefact verifiable at review time |
| `anchor_tx_id` | Non-null; KoreChain anchor within the applicable SLO |
| `anchor_pending` | False at the time of AuditBundle assembly |
| `recorded_at` | Non-null; within the epoch boundary window |

#### 4.2.3 Red flags in KoreChain evidence

- Any `ValidatorKeyHierarchy` record without HSM custody attestation.
- Any `SlashingLedger` entry without witness attestations or without a `BondSlashSchedule` reference.
- Any `CheckpointManifest` gap exceeding one committed interval.
- Any `ValidatorDossier` with an expired legal entity certification.
- Any `ValidatorUptimeSLO` epoch record below threshold without a documented incident dossier.
- Any `ValidatorKeyHierarchy` where the derivation chain is documented but the intermediate key custodian is unidentified.

#### 4.2.4 Audit procedures for KoreChain

**Procedure VO-SA-KC-01: Key hierarchy custody review.**
The auditor queries all `ValidatorKeyHierarchy` records in the audit scope and verifies HSM custody attestation for each key at each level (root, epoch, operational). Missing attestations are Critical findings.

```bash
korecli validator-operations query \
  --module korechain \
  --concept validatorkeyhierarchy \
  --from $AUDIT_START \
  --to $AUDIT_END \
  --corridor $AUDIT_CORRIDOR \
  --verify-custody \
  --format json \
  --out ./auditbundle/kc-keyhierarchy-records.json
```

**Procedure VO-SA-KC-02: Slashing ledger completeness review.**
The auditor queries all `SlashingLedger` entries in the audit scope. For each entry, the auditor verifies: offence description, two witness attestations minimum, `BondSlashSchedule` reference, enforcement decision, and KoreChain anchor. Any incompleteness is a Critical finding.

```bash
korecli validator-operations query \
  --module korechain \
  --concept slashingledger \
  --from $AUDIT_START \
  --to $AUDIT_END \
  --corridor $AUDIT_CORRIDOR \
  --verify-completeness \
  --format json \
  --out ./auditbundle/kc-slashing-records.json
```

**Procedure VO-SA-KC-03: Checkpoint manifest sequence review.**
The auditor extracts all `CheckpointManifest` records and verifies that the sequence is gapless for the audit period. Any gap triggers a Major finding and a `ConsensusReplay` request.

```bash
korecli validator-operations query \
  --module korechain \
  --concept checkpointmanifest \
  --from $AUDIT_START \
  --to $AUDIT_END \
  --corridor $AUDIT_CORRIDOR \
  --verify-sequence \
  --format json \
  --out ./auditbundle/kc-checkpoint-records.json
```

**Procedure VO-SA-KC-04: Validator dossier currency review.**
The auditor retrieves all `ValidatorDossier` records and verifies that legal entity certifications, custody arrangement attestations, and insurance position records are current. Expired records are Moderate findings; absent records are Major findings.

```bash
korecli validator-operations query \
  --module korechain \
  --concept validatordossier \
  --from $AUDIT_START \
  --to $AUDIT_END \
  --corridor $AUDIT_CORRIDOR \
  --check-currency \
  --format json \
  --out ./auditbundle/kc-dossier-records.json
```

#### 4.2.5 ValidatorKeyHierarchy audit surface

`ValidatorKeyHierarchy` represents: *Root/Epoch/Operational key tree with HSM custody.*

The Sovereign Auditor treats the key hierarchy as the primary provenance chain for every signing operation performed by a validator. The audit of `ValidatorKeyHierarchy` establishes whether any signature in the evidence bundle can be traced to a legitimate, HSM-held key. A signature that cannot be so traced is an unsigned assertion — not evidence — and is treated as an evidence gap.

The auditor verifies three levels of the hierarchy. The root key must be held in sovereign HSM custody with access restricted to named officers under Bond. The epoch key must be derived from the root key at the epoch boundary and attested by two officers. The operational key must be derived from the epoch key for the current epoch and renewed at each rotation. Any derivation step without a documented attestation is a Critical finding.

`ValidatorKeyHierarchy` satisfies doctrinal pillar 2: *BFT quorum maths and threshold-signature operation.* The integrity of threshold signatures depends on the integrity of the key hierarchy.

#### 4.2.6 SlashingLedger audit surface

`SlashingLedger` represents: *Forfeiture record for validator misbehaviour.*

The `SlashingLedger` is the forensic record of validator misconduct. The Sovereign Auditor reviews every entry to establish: (1) that the offence was validly identified and documented; (2) that the evidence supporting the slashing decision is complete and attributable; (3) that the `BondSlashSchedule` was correctly applied; and (4) that the enforcement decision was made by an authorised officer under Bond.

The auditor must also assess the legitimacy of slashing records: a slashing that cannot be substantiated by the evidence is as problematic as an unrecorded one. An unjustified slashing creates regulatory exposure under MAS Notice PSN02 and may constitute a breach of the Bond of Honour by the officer who authorised it.

`SlashingLedger` satisfies doctrinal pillar 4: *Slashing conditions and forfeiture ledger.* The auditor reports every incomplete or unjustified slashing record against this pillar in the Board opinion.

#### 4.2.7 ValidatorDossier audit surface

`ValidatorDossier` represents: *Canonical dossier covering legal entity, custody, insurance.*

The `ValidatorDossier` is the governance record of the validator operator. The Sovereign Auditor verifies that every active validator has a current, complete, and accurate dossier. The dossier must include: the legal entity name and registration, the custody arrangement for private keys, the insurance policy details with coverage limits, and the Bond of Honour signature of the operator's authorised officer.

Outdated dossiers create governance exposure and are treated as Moderate findings. Absent dossiers are Major findings. A dossier with material inaccuracies — identified through cross-reference with other evidence sources — is a Critical finding.

#### 4.2.8 CheckpointManifest audit surface

`CheckpointManifest` represents: *Committed checkpoint block enforced every N epochs.*

The Sovereign Auditor verifies that `CheckpointManifest` records exist at the committed interval and that each manifest is signed by a quorum of validators. The checkpoint manifests serve as deterministic anchors for `ConsensusReplay`; a gap in the manifest sequence renders replay evidence for the gap window unverifiable.

The auditor records the committed interval (expressed as a number of epochs) and verifies that no gap exceeds this interval. Any gap is a Major finding. A gap spanning more than three committed intervals is a Critical finding.

#### 4.2.9 ValidatorUptimeSLO audit surface

`ValidatorUptimeSLO` represents: *99.95% block-signing availability SLO per epoch.*

The Sovereign Auditor reviews the uptime metric for each epoch in the audit scope. The 99.95% SLO corresponds to a maximum downtime of approximately 22 minutes per epoch, assuming a standard epoch duration. The auditor verifies that: the metric is calculated from the same signing record used to produce `FinalityCertificate` artefacts; the downtime windows are accounted for in incident dossiers; and the aggregate uptime over the audit period is within the SLO tolerance.

Any epoch below 99.95% without an approved incident dossier is a Major finding. Any aggregate period in material breach of the SLO is a Critical finding and is reported to the Board with a recommendation for a regulated operator review.

### 4.3 KoreMesh (validator transport) — Audit Perspective

#### 4.3.1 What to audit in KoreMesh (validator transport)

The Sovereign Auditor reviews the following surfaces in `KoreMesh (validator transport)`:

1. **Quorum signature records.** Every `BFTQuorum` record must document the required ⌈2N/3⌉+1 threshold signature set for each block proposal, including the identity of each signing validator and the KoreChain anchor of the aggregate signature.
2. **Double-signing prevention logs.** `DoubleSignGuard` activation and any trigger events must be logged; any period without `DoubleSignGuard` coverage requires a sovereign waiver.
3. **Attestation gossip completeness.** `AttestationGossip` records must be complete for each epoch; missing gossip records create provenance gaps.
4. **Bond slash schedule application.** Every `BondSlashSchedule` application must be documented with the triggering offence, the schedule entry applied, the penalty amount, and the enforcement decision.
5. **Retrospective attestations.** Every completed epoch must have an `EpochRetroAttestation` from each validator, confirming duties performed.

#### 4.3.2 Completeness criteria for KoreMesh evidence

An evidence record for `KoreMesh (validator transport)` is complete if and only if all of the following fields are populated and verifiable:

| Field | Completeness requirement |
|---|---|
| `koremesh_id` | UUIDv4, unique, not null |
| `corridor_ref` | Non-null; matches the registered corridor for the epoch |
| `persona_ref` | Non-null; matches the LICK-signing persona |
| `state_code` | Non-null; terminal state for the operation type |
| `evidence_ref` | Non-null; LICK-signed artefact verifiable at review time |
| `anchor_tx_id` | Non-null; KoreChain anchor within the applicable SLO |
| `anchor_pending` | False at the time of AuditBundle assembly |
| `recorded_at` | Non-null; within the epoch boundary window |

#### 4.3.3 Red flags in KoreMesh evidence

- Any `BFTQuorum` record where the documented signature count is below the ⌈2N/3⌉+1 threshold.
- Any block production window without `DoubleSignGuard` coverage and without a sovereign waiver.
- Any epoch with missing `AttestationGossip` records for more than one validator.
- Any `BondSlashSchedule` application without a documented triggering offence.
- Any `EpochRetroAttestation` missing for one or more validators at the end of an epoch.
- Any `BFTQuorum` record where a signing validator's key provenance cannot be traced to the registered `ValidatorKeyHierarchy`.

#### 4.3.4 Audit procedures for KoreMesh

**Procedure VO-SA-KM-01: Quorum signature verification.**
The auditor extracts all `BFTQuorum` records for block proposals in the audit scope. For each record, the auditor counts the embedded signatures and verifies each signatory's membership in the registered validator set. Signature count shortfalls are Critical findings; unrecognised signatories are Critical findings triggering Key Provenance review.

```bash
korecli validator-operations query \
  --module koremesh \
  --concept bftquorum \
  --from $AUDIT_START \
  --to $AUDIT_END \
  --corridor $AUDIT_CORRIDOR \
  --verify-quorum \
  --quorum-threshold $QUORUM_THRESHOLD \
  --verify-key-provenance \
  --format json \
  --out ./auditbundle/km-quorum-records.json
```

**Procedure VO-SA-KM-02: DoubleSignGuard coverage review.**
The auditor queries the `DoubleSignGuard` activation log for the audit period. Any gap in coverage — where the guard was inactive — must be cross-referenced against the sovereign waiver register. Uncovered gaps are Critical findings.

```bash
korecli validator-operations query \
  --module koremesh \
  --concept doublesignguard \
  --from $AUDIT_START \
  --to $AUDIT_END \
  --corridor $AUDIT_CORRIDOR \
  --check-coverage \
  --format json \
  --out ./auditbundle/km-doublesign-records.json
```

**Procedure VO-SA-KM-03: Attestation gossip completeness review.**
The auditor extracts `AttestationGossip` records per epoch and verifies that every registered validator has a gossip record for each epoch. Missing records are Major findings; missing records for a quorum-sized subset of validators are Critical findings.

```bash
korecli validator-operations query \
  --module koremesh \
  --concept attestationgossip \
  --from $AUDIT_START \
  --to $AUDIT_END \
  --corridor $AUDIT_CORRIDOR \
  --group-by epoch \
  --group-by validator \
  --format json \
  --out ./auditbundle/km-attestation-records.json
```

**Procedure VO-SA-KM-04: BondSlashSchedule application review.**
The auditor extracts all `BondSlashSchedule` application records and cross-references each with the corresponding `SlashingLedger` entry in `KoreChain`. Any application without a corresponding ledger entry, or any ledger entry without a corresponding schedule application, is a Critical finding.

```bash
korecli validator-operations query \
  --module koremesh \
  --concept bondslashschedule \
  --from $AUDIT_START \
  --to $AUDIT_END \
  --corridor $AUDIT_CORRIDOR \
  --cross-reference slashingledger \
  --format json \
  --out ./auditbundle/km-slash-schedule-records.json
```

#### 4.3.5 BFTQuorum audit surface

`BFTQuorum` represents: *⌈2N/3⌉+1 threshold signature rule enforced per epoch.*

The Sovereign Auditor treats `BFTQuorum` as the operational expression of Byzantine fault tolerance. The threshold ⌈2N/3⌉+1 ensures that the network can tolerate up to ⌊(N-1)/3⌋ Byzantine validators. The auditor must verify that this threshold was met for every block proposal in the audit scope.

The auditor is responsible for knowing the value of N (the total validator count) for each epoch in the audit scope. This value is drawn from the `EpochRotation` records in `KoreChain.Validators`. The auditor then computes the required threshold for each epoch and verifies that the documented signature count meets or exceeds it.

`BFTQuorum` satisfies doctrinal pillar 2: *BFT quorum maths and threshold-signature operation.* Any quorum shortfall is a Critical finding regardless of whether the block was finalised.

#### 4.3.6 DoubleSignGuard audit surface

`DoubleSignGuard` represents: *Detector preventing double-signing across forks.*

The `DoubleSignGuard` is the first line of defence against a validator signing conflicting blocks — a slashable offence under sovereign doctrine and a catastrophic failure for network safety. The Sovereign Auditor verifies that `DoubleSignGuard` was continuously active throughout the audit period and that every trigger event was investigated and documented.

A `DoubleSignGuard` trigger that was not investigated within the SLO is a Major finding. A trigger that resulted in a double-signing event is a Critical finding requiring Bond Court escalation. A trigger that was silenced or overridden without a sovereign waiver is a Critical finding.

`DoubleSignGuard` satisfies doctrinal pillar 6: *Disaster recovery with deterministic replay.* The detector's logs are essential inputs to `ConsensusReplay` retrospectives.

#### 4.3.7 AttestationGossip audit surface

`AttestationGossip` represents: *Peer gossip channel carrying attestations across mesh.*

The `AttestationGossip` mechanism is the transport layer for validator attestations. The Sovereign Auditor uses `AttestationGossip` records to verify that attestations from all registered validators reached their destinations within each epoch. Absent gossip records create provenance gaps: the auditor cannot confirm that an attestation was made if there is no gossip record of its propagation.

The auditor notes that `AttestationGossip` records do not confirm the content of attestations; they confirm propagation. Provenance of attestation content is confirmed through `EpochRetroAttestation` artefacts, which must be reviewed in conjunction with gossip records.

#### 4.3.8 BondSlashSchedule audit surface

`BondSlashSchedule` represents: *Economic penalty schedule tied to offence severity.*

The Sovereign Auditor reviews the `BondSlashSchedule` to verify that penalties applied to validators are consistent with the documented offence severity and the schedule in force at the time of the offence. Penalties in excess of the schedule are as problematic as penalties below it; both create regulatory exposure and potential Bond of Honour violations.

The auditor verifies: that the schedule in force at the time of each offence is the approved schedule; that the penalty applied matches the schedule entry for the offence type; that the penalty was applied to the correct validator; and that the penalty enforcement is documented with an authorised officer signature.

`BondSlashSchedule` satisfies doctrinal pillar 4: *Slashing conditions and forfeiture ledger.* Bond Court escalation is required when penalties are found to have been applied inconsistently or without documented authorisation.

#### 4.3.9 EpochRetroAttestation audit surface

`EpochRetroAttestation` represents: *End-of-epoch retrospective attestation of duties performed.*

The `EpochRetroAttestation` is the closing evidence artefact for each epoch. It is a signed statement from each validator confirming the duties it performed during the epoch, cross-referenced against the `AttestationGossip` and `BFTQuorum` records. The Sovereign Auditor treats the `EpochRetroAttestation` as the validator's own attestation of its compliance with the `ValidatorUptimeSLO` for the epoch.

The auditor verifies that every registered validator has submitted an `EpochRetroAttestation` for every completed epoch in the audit scope. Missing retrospective attestations are Major findings. An attestation that contradicts the gossip or quorum records is a Critical finding.

## 5. Audit Methodology

### 5.1 Validator Evidence Envelope

The Validator Evidence Envelope is the complete set of evidence artefacts that must exist in the audit store for any given audit scope. The scope is defined by: corridor, epoch range, and module set. The envelope has three layers:

**Layer 1 — Operational evidence.** The direct output of validator operations: `GenesisPipeline` activation records, `BFTQuorum` signature records, `EpochRotation` commitments, `SlashingLedger` entries, `FinalityCertificate` artefacts, `CheckpointManifest` records, and `ValidatorUptimeSLO` metrics. Every item in Layer 1 must be LICK-signed and KoreChain-anchored within the applicable SLO.

**Layer 2 — Custody and governance evidence.** The supporting evidence confirming the legitimacy of Layer 1: `ValidatorKeyHierarchy` custody attestations, `ValidatorDossier` records, `DoubleSignGuard` activation logs, `BondSlashSchedule` applications, and `EpochRetroAttestation` artefacts. Layer 2 evidence contextualises Layer 1 and enables key provenance verification.

**Layer 3 — Regulatory and Board evidence.** The meta-evidence required for regulatory and Board review: regulatory mapping documents, SOC 2 evidence portfolios, incident dossiers with ISO/IEC 27035 phase documentation, `ConsensusReplay` output for all incidents, and prior audit opinions. Layer 3 evidence demonstrates continuous compliance posture.

The Sovereign Auditor assembles the Validator Evidence Envelope as the first step in every audit engagement. A gap in any layer is documented in the pre-audit deficiency register before fieldwork proceeds.

### 5.2 AuditBundle Completeness Checklist

The AuditBundle is the authoritative collection of evidence assembled by the Sovereign Auditor for the audit scope. The following checklist must be completed before the Board opinion is issued. The Sovereign Auditor counter-signs this checklist under Bond.

| Item | Reference | Status |
|---|---|---|
| Audit scope defined: corridor, epoch range, module set | VO-SA-SCOPE | |
| Pre-audit deficiency register opened | VO-SA-DEF-REG | |
| `GenesisPipeline` records extracted and completeness verified | VO-SA-KCV-01 | |
| `FinalityCertificate` records extracted and quorum verified | VO-SA-KCV-03 | |
| `EpochRotation` records extracted and commitment anchors verified | VO-SA-KCV-02 | |
| `SafetyLivenessPair` logs reviewed; exceptions documented | VO-SA-KCV-SLP | |
| `ConsensusReplay` artefacts collected for all incidents | VO-SA-KCV-04 | |
| `ValidatorKeyHierarchy` records extracted and custody verified | VO-SA-KC-01 | |
| `SlashingLedger` entries extracted and completeness verified | VO-SA-KC-02 | |
| `ValidatorDossier` records reviewed for currency | VO-SA-KC-04 | |
| `CheckpointManifest` sequence verified; gaps documented | VO-SA-KC-03 | |
| `ValidatorUptimeSLO` metrics reviewed per epoch | VO-SA-KCV-04 | |
| `BFTQuorum` records extracted and threshold verified | VO-SA-KM-01 | |
| `DoubleSignGuard` coverage verified; gaps and waivers documented | VO-SA-KM-02 | |
| `AttestationGossip` records verified per epoch per validator | VO-SA-KM-03 | |
| `BondSlashSchedule` applications cross-referenced with ledger | VO-SA-KM-04 | |
| `EpochRetroAttestation` artefacts collected per epoch per validator | VO-SA-KM-ERA | |
| Regulatory mapping completed: BIS Principles | VO-SA-REG-BIS | |
| Regulatory mapping completed: MAS Notice PSN02 | VO-SA-REG-MAS | |
| Regulatory mapping completed: ISO/IEC 27035 | VO-SA-REG-ISO | |
| Regulatory mapping completed: SOC 2 Type II | VO-SA-REG-SOC | |
| Regulatory mapping completed: IOSCO Principles | VO-SA-REG-IOSCO | |
| Findings register completed; severity classifications applied | VO-SA-FINDINGS | |
| Draft Board opinion prepared | VO-SA-OPINION-DRAFT | |
| Peer-reviewed by second Sovereign Auditor (where required) | VO-SA-PEER | |
| Final audit opinion signed under Bond | VO-SA-OPINION-FINAL | |
| AuditBundle transmitted to Board of Examiners | VO-SA-TX-BOARD | |
| AuditBundle archived under 7-year retention policy | VO-SA-ARCHIVE | |

### 5.3 Quorum-Verification Procedures

Quorum verification is the process by which the Sovereign Auditor confirms that every block proposal in the audit scope was signed by the required threshold of validators. The procedure is as follows:

**Step QV-1: Determine N for each epoch.**
Extract the `EpochRotation` commitment record for each epoch in the audit scope. The commitment record contains the registered validator set, from which N (the total number of registered validators) is derived.

```bash
korecli validator-operations get-epoch-validator-count \
  --corridor $AUDIT_CORRIDOR \
  --epoch $EPOCH_ID \
  --format json
```

**Step QV-2: Compute the threshold.**
For each epoch, compute the required threshold: `threshold = ceil(2 * N / 3) + 1`. Record the threshold in the AuditBundle for each epoch.

**Step QV-3: Extract signature counts.**
For each block proposal in the audit scope, extract the `BFTQuorum` record and count the embedded validator signatures.

```bash
korecli validator-operations query \
  --module koremesh \
  --concept bftquorum \
  --epoch $EPOCH_ID \
  --corridor $AUDIT_CORRIDOR \
  --extract-signature-counts \
  --format json \
  --out ./auditbundle/km-quorum-counts-$EPOCH_ID.json
```

**Step QV-4: Compare counts against thresholds.**
For each block proposal, compare the signature count against the epoch threshold. Any proposal with a count below the threshold is flagged. The auditor records: the block height, the epoch, the threshold, the actual count, and the shortfall.

**Step QV-5: Verify key provenance for each signatory.**
For each block proposal that meets the threshold, verify that every signatory's key can be traced to the registered `ValidatorKeyHierarchy` for the epoch. Any signatory whose key cannot be so traced is flagged as an unrecognised signatory.

```bash
korecli validator-operations verify-key-provenance \
  --quorum-record $BLOCK_HEIGHT \
  --epoch $EPOCH_ID \
  --corridor $AUDIT_CORRIDOR \
  --format json \
  --out ./auditbundle/km-key-provenance-$BLOCK_HEIGHT.json
```

**Step QV-6: Classify and record findings.**
All quorum shortfalls and unrecognised signatories are recorded in the findings register with the appropriate severity classification (Critical in all cases). The Sovereign Auditor triggers SovereignIntervention for any quorum shortfall.

### 5.4 Slashing-Record Review

The slashing-record review is the process by which the Sovereign Auditor assesses the legitimacy and completeness of every `SlashingLedger` entry in the audit scope. The legitimacy review is as important as the completeness review: an unjustified slashing is as serious as an unrecorded one.

**Step SR-1: Extract all slashing records.**
Extract every `SlashingLedger` entry for the audit scope from `KoreChain`.

```bash
korecli validator-operations query \
  --module korechain \
  --concept slashingledger \
  --from $AUDIT_START \
  --to $AUDIT_END \
  --corridor $AUDIT_CORRIDOR \
  --format json \
  --out ./auditbundle/kc-slashing-full.json
```

**Step SR-2: Completeness check for each entry.**
For each entry, verify: offence description (specific, not generic), minimum two witness attestations, `BondSlashSchedule` reference with schedule entry ID, enforcement decision with authorised officer signature, and KoreChain anchor. Any incomplete field is documented.

**Step SR-3: Legitimacy check — evidence corroboration.**
For each entry, cross-reference the offence description against the `DoubleSignGuard` trigger log, the `SafetyLivenessPair` violation log, and the `AttestationGossip` records for the relevant epoch. An offence description that cannot be corroborated by at least one of these logs is flagged as potentially unsubstantiated.

**Step SR-4: Legitimacy check — penalty consistency.**
For each entry, verify that the penalty applied matches the `BondSlashSchedule` entry for the offence type and severity. Any penalty exceeding the schedule is as significant a finding as any penalty below it.

**Step SR-5: Legitimacy check — authorisation chain.**
For each entry, verify that the enforcement decision was made by an officer with the appropriate entitlement. The enforcement entitlement for slashing decisions is `entitlement:validator-operations:slash:enforce`. Any decision made by a persona without this entitlement is a Critical finding.

**Step SR-6: Bond Court referral assessment.**
For each entry that passes the completeness and legitimacy checks, the Sovereign Auditor assesses whether the underlying conduct warrants Bond Court referral — that is, whether it goes beyond the scope of the administrative penalty schedule into territory requiring judicial or quasi-judicial review. Repeated offences, coordinated misbehaviour among validators, and offences suggesting deliberate harm to the network are grounds for Bond Court referral.

### 5.5 Board Reporting Format

The Board opinion is the formal written output of the audit engagement. It is addressed to the Board of Examiners (or, for production audits, to the Kore Nation Board) and is signed by the Sovereign Auditor under Bond. The following format must be used:

**Section 1 — Audit identity.** Audit reference number, corridor, epoch range, audit date, and Sovereign Auditor persona.

**Section 2 — Scope and limitations.** A statement of the audit scope, the procedures applied, and any material limitations on the scope (e.g., restricted access to evidence, incomplete records pre-engagement).

**Section 3 — Findings summary.** A table of all findings by severity (Critical, Major, Moderate, Minor, Informational), the pillar implicated, and the regulatory anchor referenced.

**Section 4 — Findings narrative.** For each Critical and Major finding, a narrative description covering: the finding, the evidence base, the regulatory anchor, the recommended remediation, and the remediation SLA.

**Section 5 — Pillar compliance assessment.** A statement for each of the seven sovereign pillars confirming whether the pillar was evidenced in the audit scope, and if not, identifying the gap.

**Section 6 — Regulatory anchor compliance assessment.** A statement for each regulatory anchor confirming the compliance posture observed during the audit scope.

**Section 7 — Quorum compliance.** A specific statement confirming whether all block proposals in the audit scope met the ⌈2N/3⌉+1 threshold requirement. If any shortfall was identified, this section details the shortfall, the trigger of SovereignIntervention, and the outcome.

**Section 8 — Slashing-record integrity.** A specific statement confirming whether all `SlashingLedger` entries in the audit scope are complete and substantiated. If any entry was found to be incomplete or unjustified, this section details the finding and any Bond Court referral.

**Section 9 — Audit opinion.** One of four opinions: Unqualified (no material issues); Qualified (material issues but the overall position is acceptable with remediation); Adverse (material issues that render the overall position unacceptable); Disclaimer (insufficient evidence to form an opinion).

**Section 10 — Management response.** Reserved for the operator's response to the findings, to be appended within the management response SLA.

**Section 11 — Auditor's declaration.** The Sovereign Auditor's Bond of Honour declaration and signature.

### 5.6 Audit Opinion Issuance

The Sovereign Auditor issues audit opinions on the following basis:

**Unqualified opinion.** All pillars are evidenced; no Critical or Major findings exist; all Moderate findings have agreed remediation plans; the regulatory compliance posture is satisfactory. This opinion confirms that the validator operations for the audit scope meet the sovereign audit standard.

**Qualified opinion.** One or more Major findings exist, or one Critical finding with an agreed remediation plan and timeline. The opinion identifies the qualified areas explicitly and states the conditions under which the qualification would be removed. A Qualified opinion does not confirm satisfactory compliance for the qualified areas.

**Adverse opinion.** Two or more Critical findings exist without agreed remediation plans, or the quorum threshold was not met for a material portion of the audit scope, or the slashing ledger is found to contain unjustified entries. An Adverse opinion triggers mandatory escalation to the Board of Examiners, the regulatory authority under MAS Notice PSN02, and Bond Court referral where applicable.

**Disclaimer of opinion.** The evidence available is insufficient to support any opinion. This arises where records are missing for a material portion of the scope, or where `ConsensusReplay` artefacts are absent for incidents in the scope. A Disclaimer triggers the same escalation path as an Adverse opinion.

The audit opinion is a legal-quality document under the Kore Nation's sovereign doctrine. It is retained for seven years and may be introduced as evidence in Bond Court proceedings.

### 5.7 SovereignIntervention Triggers for Quorum Failures

SovereignIntervention is a formal escalation mechanism that halts or constraints validator operations pending review by the Sovereign Auditor and Board of Examiners. The Sovereign Auditor must trigger SovereignIntervention in the following circumstances:

1. Any `BFTQuorum` record showing a signature count below the ⌈2N/3⌉+1 threshold for the epoch.
2. Any `FinalityCertificate` with fewer signatures than the threshold, where the certificate has already been published to external consumers.
3. Any epoch in which `DoubleSignGuard` was inactive without a sovereign waiver.
4. Any `SafetyLivenessPair` violation where the safety invariant (no two conflicting blocks finalised) was breached.
5. Any discovery of unrecognised signatories in `BFTQuorum` records.
6. Any `GenesisPipeline` activation where the stage-gate evidence is incomplete and the validator is already participating in consensus.

The trigger procedure is as follows:

```bash
korecli sovereign-intervention trigger \
  --corridor $AUDIT_CORRIDOR \
  --reason $TRIGGER_REASON \
  --finding-ref $FINDING_ID \
  --auditor-persona $AUDITOR_PERSONA \
  --evidence-ref $EVIDENCE_FILE \
  --notify board,registrar,operator \
  --format json \
  --out ./auditbundle/sovereign-intervention-$FINDING_ID.json
```

The SovereignIntervention record is immediately anchored on KoreChain and cannot be retracted without a Board resolution. The operator under intervention must respond within the SLA defined in the intervention notice.

### 5.8 Bond Court Escalation Procedures

Bond Court is the Kore Nation's highest-level adjudication body for sovereign covenant breaches. The Sovereign Auditor escalates to Bond Court in the following circumstances:

1. **Deliberate evidence suppression.** Where the operator or an officer is found to have suppressed, altered, or destroyed audit evidence.
2. **Unjustified slashing.** Where a `SlashingLedger` entry is found to have been created without substantiating evidence, particularly where the slashing was of significant economic value.
3. **Repeated quorum failures.** Where the same validator has been the subject of two or more quorum shortfalls within a rolling 90-day period.
4. **DoubleSignGuard circumvention.** Where evidence suggests that the `DoubleSignGuard` was deliberately deactivated or bypassed.
5. **Bond of Honour violation by an authorised officer.** Where an officer under Bond is found to have acted in breach of the Bond, particularly in the context of slashing authorisation or evidence handling.

The Bond Court escalation procedure requires the Sovereign Auditor to submit: the escalation notice (citing the specific finding and the Bond provision breached), the complete AuditBundle for the relevant scope, and a declaration under Bond that the submitted evidence is complete and accurate to the best of the auditor's knowledge.

```bash
korecli bond-court escalate \
  --corridor $AUDIT_CORRIDOR \
  --finding-ref $FINDING_ID \
  --evidence-bundle ./auditbundle/ \
  --auditor-persona $AUDITOR_PERSONA \
  --breach-provision $BOND_PROVISION \
  --format json \
  --out ./auditbundle/bond-court-escalation-$FINDING_ID.json
```

Bond Court proceedings are conducted under full Bond obligations. All parties — including the Sovereign Auditor — are bound by the Bond of Honour in their conduct before the Court.

### 5.9 Deficiency Remediation Oversight

Following the issuance of an audit opinion, the Sovereign Auditor is responsible for overseeing the remediation of all Critical and Major findings within the agreed timelines. This oversight function encompasses:

1. **Remediation plan review.** The operator must submit a written remediation plan for each Critical and Major finding within the management response SLA. The Sovereign Auditor reviews the plan for adequacy: does it address the root cause, not merely the symptom? Does it include a testing protocol to verify closure?

2. **Evidence of remediation.** For each finding, the operator must produce evidence of closure: a new evidence record showing the correct state, a KoreChain anchor confirming the correction, and an officer attestation under Bond confirming the control change.

3. **Closure testing.** The Sovereign Auditor conducts closure testing by re-running the relevant audit procedure against the post-remediation evidence. Closure is confirmed only if the procedure produces a clean result.

4. **Follow-up opinion.** For Qualified and Adverse opinions, the Sovereign Auditor issues a follow-up opinion after the remediation window confirming whether the findings have been closed. If findings remain open at the end of the remediation window, the follow-up opinion is Qualified or Adverse as appropriate.

5. **Escalation for non-remediation.** If the operator fails to submit a remediation plan, fails to remediate within the agreed timeline, or submits inadequate remediation evidence, the Sovereign Auditor escalates to the Board of Examiners and, where warranted, to Bond Court.

The Sovereign Auditor maintains a remediation tracker in the AuditBundle for the duration of the remediation period. The tracker is retained as part of the 7-year archive.

### 5.10 Evidence Retention and Chain of Custody

All evidence collected during an audit engagement is subject to the sovereign 7-year retention policy. The Sovereign Auditor is responsible for ensuring that:

1. Evidence is collected in tamper-evident form: LICK-signed at collection time, with the collection timestamp recorded.
2. Evidence is stored in a location inaccessible to the auditee during the engagement.
3. Evidence is transmitted to the AuditBundle repository over a mutually-authenticated channel.
4. Evidence is KoreChain-anchored within 90 seconds of collection.
5. The chain of custody from collection to archival is documented and unbroken.
6. Evidence is retained for 7 years from the date of the audit opinion, not from the date of the underlying event.

Any break in the chain of custody is documented as an evidence integrity finding and disclosed in the Board opinion. A break that materially affects the opinion results in a Disclaimer.

```bash
korecli evidence-store archive \
  --bundle ./auditbundle/ \
  --audit-ref $AUDIT_REF \
  --auditor-persona $AUDITOR_PERSONA \
  --retention-years 7 \
  --anchor-on-chain \
  --format json \
  --out ./auditbundle/archive-receipt.json
```

## 6. Regulatory Certification per Anchor

### 6.1 BIS Principles for Financial Market Infrastructures

The Sovereign Auditor certifies compliance with the BIS Principles by mapping each finding to the relevant principle. The primary principles applicable to the Validator Operations track are:

- **Principle 17 (Operational risk).** Requires the FMI to identify, monitor, and manage operational risks. The Sovereign Auditor maps `ValidatorUptimeSLO` gaps, `DoubleSignGuard` failures, and `GenesisPipeline` incompleteness against this principle.
- **Principle 13 (Participant default rules and procedures).** Requires the FMI to have effective and clearly defined rules and procedures to manage a participant default. The Sovereign Auditor maps `SlashingLedger` completeness and `BondSlashSchedule` application against this principle.
- **Principle 15 (General business risk).** Requires the FMI to identify, monitor, and manage its general business risk. The Sovereign Auditor maps `ValidatorDossier` currency and `ValidatorKeyHierarchy` custody against this principle.

The certification statement for BIS Principles is included in Section 6 of the Board opinion and reads: "Based on the evidence reviewed, the validator operations for the audit scope are [compliant / non-compliant / qualified] with BIS Principles 13, 15, and 17. The following specific findings are noted: [reference to findings register]."

### 6.2 MAS Notice PSN02 (PT & DPT operators)

MAS Notice PSN02 requires payment token and digital payment token operators to implement governance, risk management, and incident reporting frameworks. The Sovereign Auditor maps:

- **Governance.** `ValidatorDossier` completeness, `ValidatorKeyHierarchy` custody, and officer entitlement verification against the governance requirements.
- **Risk management.** `BFTQuorum` compliance, `DoubleSignGuard` coverage, and `ValidatorUptimeSLO` adherence against the risk management requirements.
- **Incident reporting.** `ConsensusReplay` availability, incident dossier completeness, and ISO/IEC 27035 phase documentation against the incident reporting requirements.

The certification statement for MAS Notice PSN02 is included in Section 6 of the Board opinion and reads: "Based on the evidence reviewed, the validator operations for the audit scope are [compliant / non-compliant / qualified] with MAS Notice PSN02 (governance, risk management, and incident reporting). The following specific findings are noted: [reference to findings register]."

### 6.3 ISO/IEC 27035 (Incident Management)

ISO/IEC 27035 requires a five-phase incident management process. The Sovereign Auditor verifies each incident dossier in the audit scope against the five phases:

| Phase | Evidence required | Audit check |
|---|---|---|
| Plan and prepare | Incident response plan; assigned roles | Plan document current; roles assigned |
| Detect and report | Detection log; notification record | Detection within SLO; notification within SLO |
| Assess and decide | Impact assessment; response decision | Assessment documented; decision by authorised officer |
| Respond | Response actions log; `ConsensusReplay` output | Actions documented; replay artefact exists |
| Learn | Post-incident review; remediation plan | Review conducted within 30 days; plan submitted |

The certification statement for ISO/IEC 27035 is included in Section 6 of the Board opinion.

### 6.4 SOC 2 Type II

The Sovereign Auditor reviews the operator's SOC 2 Type II report as part of the AuditBundle. The review focuses on: availability (validator uptime controls), processing integrity (quorum and signing controls), and confidentiality (key hierarchy controls). Gaps between the SOC 2 report period and the audit scope are documented.

The certification statement for SOC 2 Type II is included in Section 6 of the Board opinion and reads: "The operator's most recent SOC 2 Type II report covers [period]. The audit scope period is [period]. The overlap / gap is [overlap or gap duration]. SOC 2 findings relevant to this audit are: [list or 'none noted']."

### 6.5 IOSCO Principles for the Oversight of ETN/ETP Markets

The IOSCO Principles address governance, transparency, and market integrity. The Sovereign Auditor maps:

- **Governance.** `ValidatorDossier` completeness and officer accountability structures against governance principles.
- **Transparency.** `FinalityCertificate` publication, `CheckpointManifest` public availability, and Board disclosure practices against transparency principles.
- **Market integrity.** `SlashingLedger` completeness, `DoubleSignGuard` operation, and `BondSlashSchedule` application against market integrity principles.

The certification statement for IOSCO Principles is included in Section 6 of the Board opinion.

## 7. Sovereign Auditor Role Obligations

The Sovereign Auditor of the Validator Operations track holds the following role obligations under the credential `KN-SA-DLT-VO`. These obligations are in force for the 24-month validity window of the credential and may be activated at any time by the Board of Examiners.

| Obligation | Trigger | Response SLA | Escalation if unmet |
|---|---|---|---|
| Audit scope acceptance | Board instruction or regulatory direction | 48 hours to accept or recuse | Board of Examiners escalation |
| Pre-audit deficiency register | Before fieldwork commences | Before first evidence collection | Audit suspended |
| AuditBundle assembly | During fieldwork | Before opinion issuance | Audit suspended |
| Quorum verification | For every audit engagement | Before opinion issuance | SovereignIntervention triggered |
| Slashing-record review | For every audit engagement | Before opinion issuance | Adverse opinion default |
| Board opinion issuance | After fieldwork complete | Within 10 working days of fieldwork close | Board of Examiners escalation |
| Management response review | After management response received | Within 5 working days of receipt | Escalation noted in follow-up opinion |
| Follow-up opinion issuance | After remediation window | Within 5 working days of window close | Bond Court referral |
| SovereignIntervention trigger | On quorum shortfall or safety violation | Immediate; within 15 minutes | Bond of Honour review |
| Bond Court escalation | On Bond violation evidence | Within 24 hours of discovery | Board of Examiners escalation |
| Recusal disclosure | On conflict of interest | Within 24 hours of identification | Credential review |
| Re-attestation | Annual | Annual; mandatory | Credential suspension |
| Evidence retention | After audit opinion | 7-year retention; mandatory | Regulatory reporting |
| Conflict declaration | Before accepting any engagement | Before pre-audit stage | Automatic recusal |
| Deficiency remediation oversight | After Qualified or Adverse opinion | Throughout remediation period | Bond Court referral |

## 8. Audit-Finding Severity Matrix

The Sovereign Auditor classifies every finding using the following severity matrix. The classification is based on the regulatory exposure created by the finding, the doctrinal pillar implicated, and the operational impact.

| Severity | Definition | Doctrinal exposure | Regulatory exposure | Response SLA | Board reporting |
|---|---|---|---|---|---|
| Critical | A finding that creates an immediate threat to consensus integrity, key provenance, or evidence completeness | Pillar 1, 2, 4, or 7 breached | Material breach of BIS, MAS PSN02, or IOSCO | Immediate; SovereignIntervention within 15 minutes | Mandatory; Adverse opinion default unless remediated |
| Major | A finding that creates a material gap in evidence completeness, epoch governance, or regulatory compliance | Pillar 3, 5, or 6 implicated | Material exposure under ISO/IEC 27035 or SOC 2 | 24 hours to remediation plan; 10 days to resolution | Mandatory; Qualified opinion default unless remediated |
| Moderate | A finding that creates a documentation gap or procedural deviation without immediate operational impact | Pillar 5 or 7 implicated | Minor exposure under SOC 2 or IOSCO | 5 working days to remediation plan | Required; noted in Unqualified opinion with remediation plan |
| Minor | A finding that identifies a best-practice deviation without regulatory exposure | No pillar breach | No material regulatory exposure | 10 working days to remediation plan | Recommended; noted in management letter |
| Informational | An observation that does not constitute a finding but is noted for management awareness | No pillar breach | No regulatory exposure | At management's discretion | Optional; included in management letter |

The following finding type codes are used in the AuditBundle findings register:

| Code | Finding type | Default severity |
|---|---|---|
| KP | Key provenance gap | Critical |
| QS | Quorum shortfall | Critical |
| SL | Slashing-record incompleteness | Critical |
| SLJ | Slashing-record unjustified | Critical |
| DSG | DoubleSignGuard gap without waiver | Critical |
| SLP | SafetyLivenessPair violation | Critical |
| GP | GenesisPipeline stage-gate gap | Critical |
| FC | FinalityCertificate quorum shortfall | Critical |
| ER | EpochRotation commitment gap | Major |
| CM | CheckpointManifest gap | Major |
| AG | AttestationGossip gap | Major |
| DR | ValidatorDossier currency gap | Major |
| USG | ValidatorUptimeSLO breach without dossier | Major |
| ERA | EpochRetroAttestation missing | Major |
| PR | Procedural deviation | Moderate |
| DC | Documentation completeness gap | Moderate |
| BP | Best-practice deviation | Minor |
| OBS | Observation | Informational |

## 9. References

1. KoreChain-DLT Validator Operations Sovereign Auditor Syllabus (`01-syllabus.md`), credential reference `KN-CM-DLT-VO-SA-001`.
2. KoreChain-DLT Validator Operations Sovereign Auditor Laboratory Runbook (`03-lab-runbook.md`).
3. KoreChain-DLT Validator Operations Sovereign Auditor Mock Examination (`04-mock-exam.md`).
4. KoreChain-DLT Validator Operations Sovereign Auditor Case Defence Scenarios (`05-case-scenarios.md`).
5. KoreChain-DLT Validator Operations Sovereign Auditor Instructor Facilitator Guide (`06-instructor-guide.md`).
6. Kore Nation Bond of Honour, sovereign covenant documentation.
7. BIS Principles for Financial Market Infrastructures, Committee on Payment and Settlement Systems, 2012.
8. MAS Notice PSN02 on Prevention of Money Laundering and Countering the Financing of Terrorism — Holders of Payment Service Licence for Digital Payment Token Services.
9. ISO/IEC 27035:2016 Information technology — Security techniques — Information security incident management.
10. SOC 2 Trust Services Criteria, American Institute of CPAs.
11. IOSCO Principles for the Oversight of Screen-Based Trading Systems for Derivative Products.
12. Kore Nation Sovereign Evidence Standard KN-SES-001 (LICK HMAC-SHA256/RSA-4096, SLO 90s/300s, retention 7 years).
13. Kore Nation Bond Court Rules of Procedure, KN-BC-PROC-001.
14. KoreChain Anchoring Standard KN-CA-001 (anchor cadence 15 minutes, batch compaction SLO 300 seconds).

## 10. Audit Programme Design

### 10.1 Scope definition principles

The Sovereign Auditor defines the audit scope before any fieldwork begins. The scope document is signed by the Sovereign Auditor under Bond and transmitted to the Board of Examiners before the engagement opens. The scope specifies: the corridor or corridors under audit, the epoch range (expressed as explicit epoch identifiers, not calendar dates), the module set (which of KoreChain.Validators, KoreChain, and KoreMesh (validator transport) are in scope), and the specific concepts within each module that will be reviewed.

Narrowing the scope below the full module set is permitted only with Board of Examiners approval and must be documented with a written rationale. Scope narrowing that appears designed to avoid examination of a known problem area is a Bond of Honour concern and must be disclosed to the Board.

The Sovereign Auditor also defines the sampling methodology before fieldwork. For routine engagements, the auditor applies a risk-based approach: every Critical-risk concept (`GenesisPipeline`, `BFTQuorum`, `SlashingLedger`, `DoubleSignGuard`) is reviewed 100%; higher-volume lower-risk concepts (`AttestationGossip`, `EpochRetroAttestation`) are reviewed at a statistically representative sample. For investigative engagements triggered by a SovereignIntervention or Board instruction, 100% coverage of all in-scope records is required.

### 10.2 Engagement timeline

A standard Validator Operations audit engagement follows this timeline:

| Phase | Duration | Key activities |
|---|---|---|
| Scoping and planning | Days 1–3 | Scope document; pre-audit deficiency register; evidence access confirmation |
| Fieldwork — Layer 1 | Days 4–8 | Operational evidence collection: quorum, activation, epoch, finality |
| Fieldwork — Layer 2 | Days 9–12 | Custody and governance evidence: key hierarchy, dossiers, slashing records |
| Fieldwork — Layer 3 | Days 13–15 | Regulatory and Board evidence: SOC 2, incident dossiers, ConsensusReplay |
| Analysis and findings | Days 16–19 | Findings classification; AuditBundle review; draft opinion preparation |
| Draft opinion | Day 20 | Draft opinion transmitted to management for response |
| Management response | Days 21–25 | Management response received and reviewed |
| Final opinion | Day 26 | Final opinion issued; AuditBundle archived |
| Remediation monitoring | Days 27–60 | Deficiency remediation oversight; closure testing |
| Follow-up opinion | Day 61 | Follow-up opinion issued confirming remediation status |

Deviations from this timeline must be documented with a written rationale and notified to the Board of Examiners within one working day of the deviation.

### 10.3 Evidence access protocols

The Sovereign Auditor requires read-only access to the evidence store for the audit scope. This access is provisioned through the registrar before fieldwork begins and is revoked at the close of the engagement. The auditor's access is logged; any access outside the declared fieldwork window is an anomaly that must be explained.

The Sovereign Auditor does not request write access to the evidence store at any point during the engagement. Any attempt by a third party to grant write access to the auditor's persona is a potential evidence integrity threat and must be reported to the Board of Examiners immediately.

Evidence is extracted using the `korecli` commands specified in the audit procedures (§4). All extraction commands produce signed, timestamped output that is immediately KoreChain-anchored as part of the AuditBundle. The auditor does not rely on evidence provided in non-anchored form by the auditee.

### 10.4 Independence and objectivity standards

The Sovereign Auditor must maintain independence from the auditee throughout the engagement. Independence is compromised in the following circumstances:

1. The auditor holds a financial interest in the auditee entity.
2. The auditor has a personal relationship with an officer of the auditee who is a subject of the audit.
3. The auditor has previously performed an operational role in the system under audit within the preceding 24 months.
4. The auditor has provided advisory services to the auditee on the systems under audit within the preceding 24 months.
5. The auditor has a pending Bond Court proceeding as a respondent.

Any of these circumstances requires recusal. The recusal must be disclosed to the Board of Examiners within 24 hours of the auditor becoming aware of the circumstance. Failure to disclose is a Bond of Honour violation.

## 11. Continuous Audit Monitoring

### 11.1 Continuous monitoring principles

The Sovereign Auditor maintains continuous monitoring capability for the Validator Operations corridor as a supplement to periodic audit engagements. Continuous monitoring does not replace the periodic engagement but provides early-warning signals that may trigger out-of-cycle engagements or SovereignIntervention.

The continuous monitoring programme covers the following automated checks:

1. **Quorum threshold monitoring.** An automated check verifies that every `BFTQuorum` record meets the ⌈2N/3⌉+1 threshold within 5 minutes of the record being written. Failures trigger an automated alert to the Sovereign Auditor.
2. **Anchor SLO monitoring.** An automated check verifies that no `anchor_pending=true` flag persists beyond 300 seconds. Failures trigger an automated alert.
3. **DoubleSignGuard coverage monitoring.** An automated check verifies that `DoubleSignGuard` is continuously active. Any coverage gap triggers an immediate alert.
4. **Slashing record age monitoring.** An automated check flags any `SlashingLedger` entry that has been in an incomplete state for more than 48 hours.
5. **Checkpoint manifest sequence monitoring.** An automated check verifies that `CheckpointManifest` records are appearing at the committed interval. Any gap triggers an alert.

### 11.2 Alert response protocols

When an automated monitoring alert fires, the Sovereign Auditor follows this response protocol:

**Within 15 minutes:** Acknowledge the alert and assess severity. If the alert corresponds to a Critical finding type (quorum shortfall, `DoubleSignGuard` gap, safety invariant violation), trigger SovereignIntervention immediately.

**Within 1 hour:** Document the alert in the monitoring log with: alert type, trigger time, initial assessment, and action taken. If SovereignIntervention was triggered, include the intervention reference.

**Within 24 hours:** Complete the investigation of the alert and determine whether it constitutes a finding that should be carried into the next periodic engagement or whether it warrants an out-of-cycle engagement.

**Within 48 hours:** If the alert constituted a Critical finding, issue an interim assessment to the Board of Examiners. The interim assessment is not a full audit opinion; it is a factual record of the finding, the trigger, the intervention status, and the remediation plan received or expected.

### 11.3 Out-of-cycle engagement triggers

An out-of-cycle audit engagement is triggered by:

1. A SovereignIntervention involving a quorum failure or safety invariant violation.
2. A Board of Examiners instruction following a regulatory inquiry or complaint.
3. Discovery of two or more Critical-level monitoring alerts within a 30-day rolling window.
4. A Bond Court proceeding referencing the corridor.
5. A request from the MAS or another competent regulatory authority under MAS Notice PSN02.

Out-of-cycle engagements follow the same methodology as periodic engagements but with a scope limited to the circumstances that triggered them. The Sovereign Auditor may expand the scope if fieldwork reveals issues beyond the triggering circumstances.

## 12. AuditBundle Assembly Walkthrough

### 12.1 Folder structure

The AuditBundle is organised as follows:

```
auditbundle/
  scope.json                        # Audit scope document
  preflight-deficiency-register.json
  kcv/
    kcv-activation-records.json
    kcv-epoch-records.json
    kcv-finality-records.json
    kcv-uptime-records.json
    kcv-safety-liveness-log.json
    kcv-consensus-replay/
      replay-<incident-id>.json
  kc/
    kc-keyhierarchy-records.json
    kc-slashing-records.json
    kc-dossier-records.json
    kc-checkpoint-records.json
  km/
    km-quorum-records.json
    km-quorum-counts/
      km-quorum-counts-<epoch-id>.json
    km-key-provenance/
      km-key-provenance-<block-height>.json
    km-doublesign-records.json
    km-attestation-records.json
    km-slash-schedule-records.json
    km-era-records.json
  regulatory/
    reg-bis-mapping.json
    reg-mas-mapping.json
    reg-iso-mapping.json
    reg-soc2-report-reference.json
    reg-iosco-mapping.json
  findings/
    findings-register.json
    sovereign-intervention/
      sovereign-intervention-<finding-id>.json
    bond-court-escalation/
      bond-court-escalation-<finding-id>.json
  opinion/
    draft-opinion.md
    management-response.md
    final-opinion.md
    follow-up-opinion.md
  archive/
    archive-receipt.json
```

### 12.2 Anchoring the AuditBundle

The AuditBundle root hash is anchored on KoreChain at the close of fieldwork and again at the time of final opinion issuance. This dual-anchoring creates a chain of custody record on the public ledger that is immutable and independently verifiable.

```bash
korecli evidence-store hash-bundle \
  --bundle ./auditbundle/ \
  --algorithm sha256 \
  --format json \
  --out ./auditbundle/bundle-hash.json

korecli korechain anchor \
  --artefact ./auditbundle/bundle-hash.json \
  --purpose audit-bundle-fieldwork-close \
  --auditor-persona $AUDITOR_PERSONA \
  --format json \
  --out ./auditbundle/anchor-fieldwork-close.json
```

### 12.3 Transmitting the AuditBundle to the Board

The AuditBundle is transmitted to the Board of Examiners over a mutually-authenticated channel using the Board's registered public key for encryption. The transmission includes: the bundle root hash, the anchor reference, the final opinion, and a table of contents.

```bash
korecli board-transmission send \
  --bundle ./auditbundle/ \
  --recipient board-of-examiners \
  --audit-ref $AUDIT_REF \
  --auditor-persona $AUDITOR_PERSONA \
  --sign-with-lick \
  --format json \
  --out ./auditbundle/transmission-receipt.json
```

The transmission receipt is KoreChain-anchored and retained as part of the 7-year archive.

## 13. Worked Examples of Findings

### 13.1 Worked example — Critical finding: Quorum shortfall

**Finding reference.** FINDING-QS-2026-001

**Finding type.** QS — Quorum shortfall.

**Severity.** Critical.

**Evidence base.** `BFTQuorum` record for block height 4,827,614 in epoch E-2026-0083 shows 14 validator signatures. The registered validator count for epoch E-2026-0083 is 22 (N=22). The required threshold is ⌈2×22/3⌉+1 = 16. The actual count of 14 is 2 below the threshold.

**Pillar implicated.** Pillar 2: *BFT quorum maths and threshold-signature operation.*

**Regulatory anchor.** BIS Principles for Financial Market Infrastructures, Principle 17 (Operational risk).

**SovereignIntervention triggered.** Yes; intervention reference SI-2026-047.

**Recommended remediation.** (1) Identify the two validators that did not sign the block proposal. (2) Review their `ValidatorUptimeSLO` records and `AttestationGossip` records for epoch E-2026-0083. (3) Determine whether their non-participation was a technical failure or a deliberate abstention. (4) If deliberate: initiate `SlashingLedger` process. (5) If technical: update incident dossier per ISO/IEC 27035. (6) Implement controls to alert operators before quorum is threatened in future.

**Management response SLA.** 24 hours from finding notification.

**Opinion impact.** Adverse opinion unless remediation plan received within 24 hours and remediation evidence received within 10 working days.

### 13.2 Worked example — Critical finding: Slashing-record unjustified

**Finding reference.** FINDING-SLJ-2026-002

**Finding type.** SLJ — Slashing-record unjustified.

**Severity.** Critical.

**Evidence base.** `SlashingLedger` entry SL-2026-0091 records a double-signing offence against validator V-047 in epoch E-2026-0079. Cross-reference against the `DoubleSignGuard` trigger log for epoch E-2026-0079 shows no trigger events for validator V-047. Cross-reference against the `SafetyLivenessPair` violation log for epoch E-2026-0079 shows no violations. Cross-reference against the `AttestationGossip` records for validator V-047 in epoch E-2026-0079 shows complete and consistent attestations. There is no corroborating evidence in any of the standard corroboration sources for the double-signing allegation.

**Pillar implicated.** Pillar 4: *Slashing conditions and forfeiture ledger.*

**Regulatory anchor.** MAS Notice PSN02 (governance requirements); BIS Principles, Principle 13 (Participant default rules).

**SovereignIntervention triggered.** No (operational impact is on the validator, not on the network). Bond Court escalation initiated: BC-2026-012.

**Recommended remediation.** (1) Suspend enforcement of penalty under SL-2026-0091 pending Bond Court review. (2) Provide complete investigation record to Bond Court. (3) Review all other `SlashingLedger` entries by the same authorising officer for corroboration completeness. (4) Implement a peer-review requirement for all slashing authorisations before enforcement.

**Management response SLA.** 24 hours from finding notification.

**Opinion impact.** Adverse opinion with Bond Court referral noted.

### 13.3 Worked example — Major finding: CheckpointManifest gap

**Finding reference.** FINDING-CM-2026-003

**Finding type.** CM — CheckpointManifest gap.

**Severity.** Major.

**Evidence base.** `CheckpointManifest` records for epochs E-2026-0091 through E-2026-0094 are absent. The committed interval for this corridor is every 3 epochs. The gap of 4 epochs constitutes 1.3 committed intervals, exceeding the permitted gap. `ConsensusReplay` for this window was requested; the replay output covers the window but cannot be anchored to any checkpoint manifest for epoch E-2026-0090 or earlier within the gap.

**Pillar implicated.** Pillar 5: *Validator observability — DriftScore, QuestLedger.*

**Regulatory anchor.** ISO/IEC 27035, phase 2 (Detect and report) — failure to detect and report a checkpoint gap within the committed interval.

**SovereignIntervention triggered.** No.

**Recommended remediation.** (1) Investigate root cause of checkpoint manifest failure for epochs E-2026-0091 through E-2026-0094. (2) Confirm via `ConsensusReplay` that no safety or liveness violations occurred during the gap window. (3) Implement automated alerting for checkpoint manifest gaps at 0.5× the committed interval. (4) Review the checkpoint manifest generation service for the failure mode.

**Management response SLA.** 24 hours from finding notification.

**Opinion impact.** Qualified opinion unless remediation plan received and closure evidence provided.

## 14. Viva Preparation for Sovereign Auditor Candidates

### 14.1 Viva expectations at the Sovereign Auditor tier

The viva examination for the Sovereign Auditor credential tests the candidate's ability to defend audit opinions, justify finding classifications, and articulate the regulatory basis for escalation decisions under real-time panel questioning. The panel expects:

1. **Doctrinal fluency.** The candidate must cite pillar numbers, concept names, and module names from memory without reference to notes.
2. **Evidence precision.** The candidate must be able to specify which fields constitute completeness evidence for each concept and explain the consequence of each field's absence.
3. **Regulatory anchoring.** The candidate must map every finding type to at least one regulatory anchor without hesitation.
4. **Opinion construction.** The candidate must be able to construct a draft opinion narrative in real time from a scenario described by the panel.
5. **Escalation judgement.** The candidate must be able to articulate when SovereignIntervention is required versus when a finding is managed through the remediation process.
6. **Bond of Honour.** The candidate must be able to articulate the Bond obligations that apply to the Sovereign Auditor and the consequences of their breach.

### 14.2 Common viva failure patterns

Candidates who fail the Sovereign Auditor viva typically exhibit one or more of the following patterns:

- **Confusion between operational and audit roles.** The candidate describes what the operator does, not what the auditor does. The auditor reviews evidence; the auditor does not operate the system.
- **Regulatory anchor evasion.** The candidate uses generic governance language rather than citing the specific anchor (e.g., "BIS Principles, Principle 17" rather than "international standards").
- **Severity misclassification.** The candidate underclassifies Critical findings (e.g., classifying a quorum shortfall as Major rather than Critical).
- **Escalation reluctance.** The candidate is reluctant to trigger SovereignIntervention or Bond Court escalation when the evidence clearly warrants it. The panel treats this as a Bond of Honour concern.
- **Evidence field ignorance.** The candidate cannot specify the `anchor_tx_id`, `anchor_pending`, or `evidence_ref` fields as completeness criteria.
- **Opinion format ignorance.** The candidate cannot describe the four opinion types (Unqualified, Qualified, Adverse, Disclaimer) or the conditions for each.

### 14.3 Revision checklist for Sovereign Auditor candidates

Before the viva, candidates must be able to:

1. Name all 15 concepts in the Validator Operations track (`GenesisPipeline`, `ValidatorKeyHierarchy`, `BFTQuorum`, `EpochRotation`, `SlashingLedger`, `DoubleSignGuard`, `SafetyLivenessPair`, `ValidatorDossier`, `AttestationGossip`, `ConsensusReplay`, `CheckpointManifest`, `BondSlashSchedule`, `FinalityCertificate`, `ValidatorUptimeSLO`, `EpochRetroAttestation`) and state the module each belongs to.
2. State the ⌈2N/3⌉+1 formula and compute the threshold for N=22, N=15, and N=31 without a calculator.
3. List the seven sovereign pillars from memory and map each to at least one concept.
4. Name all five regulatory anchors and state one specific audit check each anchor requires.
5. Describe the four audit opinion types and the conditions for each.
6. List the six circumstances in which SovereignIntervention must be triggered.
7. List the five circumstances in which Bond Court escalation is required.
8. State the evidence SLO for write operations (90 seconds) and batch compaction (300 seconds).
9. State the retention period for all audit evidence (7 years).
10. State the Bond of Honour obligations specific to the Sovereign Auditor role.



## 15. Sovereign Competence Certification

### 15.1 What the credential certifies

The credential `KN-SA-DLT-VO` certifies that the holder has demonstrated, under examination conditions and Bond of Honour, the sovereign competence to:

1. Audit every evidence surface of the Validator Operations track across all three modules — `KoreChain.Validators`, `KoreChain`, and `KoreMesh (validator transport)`.
2. Classify every finding using the severity matrix in §8.
3. Issue a Board opinion in one of the four opinion forms prescribed in §5.6.
4. Trigger SovereignIntervention and Bond Court escalation when the evidence warrants it.
5. Oversee deficiency remediation and issue follow-up opinions.
6. Maintain the evidence chain of custody through the 7-year retention period.
7. Operate under the Bond of Honour with full awareness of the personal obligations and the consequences of their breach.

The credential is not a general financial audit qualification. It is a sovereign institutional credential issued by the Kore Nation Academy, limited in scope to the Validator Operations track of the KoreChain-DLT system. Holders must not represent their credential as a general information-technology audit, information-security audit, or financial audit qualification unless they hold separate credentials in those domains.

### 15.2 Credential validity and renewal

The credential is valid for 24 calendar months from the date of issuance. Renewal requires the holder to:

1. Complete and pass the annual re-attestation module (online, proctored, 90 minutes) within the 24-month window.
2. Submit evidence of at least one completed audit engagement in the Validator Operations track during the validity window.
3. Obtain endorsement from a Board-registered Lead Faculty member confirming continued competence.
4. Recite the Bond of Honour before the Academy Registrar at the time of renewal.

Failure to renew within the 24-month window results in automatic suspension of the credential. A suspended credential may not be exercised. Reinstatement requires re-sitting the full credential examination, not merely the re-attestation module.

The credential registration number (`KN-CM-DLT-VO-SA-001` for the first cohort) is issued by the Academy Registrar at the time of first issuance and is retained throughout all renewals. A lapsed credential that is subsequently reinstated is assigned a new registration number in the cohort sequence.

### 15.3 Credential suspension and revocation

The Board of Examiners may suspend or revoke the credential in the following circumstances:

1. **Failure to maintain independence.** A holder who conducts or continues an audit engagement while subject to a disqualifying independence circumstance (see §10.4) and fails to disclose this to the Board.
2. **Evidence fabrication or suppression.** A holder who fabricates audit evidence, suppresses findings, or alters an AuditBundle without documenting the alteration.
3. **Bond of Honour violation.** A holder who acts in breach of the Bond of Honour in any context — not merely in the context of a formal audit engagement.
4. **Adverse Bond Court finding.** A Bond Court finding against the holder on any matter that the Court finds to be inconsistent with the standard required of a Sovereign Auditor.
5. **Non-renewal.** As described in §15.2.

Suspension is immediate upon the Board's determination. The holder is notified within 24 hours. A suspension that is not contested within 30 days becomes permanent revocation. A contested suspension is resolved by the Board of Examiners acting as the appellate body; the holder may present written representations.

A revoked credential is published in the Kore Nation credential revocation register, which is publicly accessible. Any audit opinion issued by a holder after revocation is void and must be retracted.

## 16. Interaction with Other Track Roles

### 16.1 Sovereign Auditor and Validator Operator

The Sovereign Auditor and the Validator Operator are distinct roles with complementary responsibilities. The Validator Operator is responsible for performing validator operations — activating validators, signing blocks, maintaining uptime, and reporting incidents. The Sovereign Auditor is responsible for reviewing the evidence of those operations and forming an opinion on compliance.

The Sovereign Auditor does not direct the Validator Operator's operational decisions. Any instruction that the Sovereign Auditor gives to the Operator in the context of a remediation plan is advisory; the enforcement mechanism is the audit opinion and, where necessary, SovereignIntervention or Bond Court escalation. A Sovereign Auditor who gives operational directives during an engagement compromises independence and must disclose this to the Board of Examiners.

Conversely, a Validator Operator who attempts to influence the audit opinion — by restricting evidence access, providing misleading information, or engaging in any other form of audit interference — is in breach of the Bond of Honour and is a candidate for Bond Court escalation regardless of the substantive audit findings.

### 16.2 Sovereign Auditor and Compliance Officer

Where the Corridor has a designated Compliance Officer, the Sovereign Auditor and the Compliance Officer must coordinate their roles without conflating them. The Compliance Officer maintains the day-to-day regulatory monitoring programme; the Sovereign Auditor conducts periodic and out-of-cycle audit engagements.

The Sovereign Auditor may rely on the Compliance Officer's monitoring output as a contextual input to the audit but must independently verify all evidence through the `korecli` extraction procedures in §4. Reliance on the Compliance Officer's assertions without independent verification is not an acceptable audit approach.

Where the Compliance Officer's monitoring programme has identified findings that overlap with the audit scope, the Sovereign Auditor cross-references these findings and ensures they are reflected in the AuditBundle. A compliance-monitoring finding that is absent from the audit opinion without explanation is a quality-assurance concern.

### 16.3 Sovereign Auditor and the Board of Examiners

The Board of Examiners is the Sovereign Auditor's principal. The Sovereign Auditor accepts audit instructions from the Board, reports findings to the Board, and is accountable to the Board for the quality and timeliness of audit opinions. The Board of Examiners may direct out-of-cycle engagements, require supplementary scope, and review draft opinions before issuance.

The Sovereign Auditor is not subordinate to the operator, the Compliance Officer, or any other role in the Corridor hierarchy. Independence from the auditee is a defining characteristic of the role. However, the Sovereign Auditor is not independent from the Board of Examiners; the Board is the oversight body that reviews and may challenge the Sovereign Auditor's work.

The Board of Examiners' review of an audit opinion does not constitute endorsement of its conclusions. The opinion remains the Sovereign Auditor's professional output under Bond. The Board may note disagreements with an opinion in its minutes but may not compel the Sovereign Auditor to alter a concluded opinion.

## 17. Special Audit Situations

### 17.1 Cross-corridor investigations

Where a finding in one corridor implicates evidence in a second corridor — for example, where a `BFTQuorum` record in corridor A references validators also registered in corridor B — the Sovereign Auditor may need to extend the scope to the second corridor. Cross-corridor scope extension requires Board of Examiners approval and a supplementary scope document signed under Bond.

The evidence collected from the second corridor is stored in a separate folder within the AuditBundle (`auditbundle/cross-corridor/<corridor-id>/`) and clearly labelled as supplementary. The audit opinion notes the cross-corridor extension and its outcome.

### 17.2 Multi-epoch investigations

Where a finding spans multiple epochs — for example, a pattern of `CheckpointManifest` gaps that recurs across three epoch cycles — the Sovereign Auditor treats the pattern as a single compound finding with a severity classification that reflects the aggregate impact. The first epoch of the pattern establishes the finding type; subsequent occurrences of the same gap type within the same engagement are documented as repeat instances in the findings register.

A repeat Critical finding within the same engagement is an immediate Bond Court referral trigger. Repetition implies that the operator is aware of the deficiency and has not corrected it within the engagement window.

### 17.3 Auditee under Bond Court proceedings

Where the auditee entity or any of its officers is subject to ongoing Bond Court proceedings at the time the Sovereign Auditor accepts an engagement, the Sovereign Auditor must disclose this to the Board of Examiners before accepting. The Board determines whether the audit should proceed, be deferred, or be assigned to a different Sovereign Auditor to avoid any appearance of audit influence on the proceedings.

Evidence collected during an audit engagement while Bond Court proceedings are ongoing is subject to potential production orders. The Sovereign Auditor must ensure that the AuditBundle is preserved in a form that meets the Bond Court's evidence standards and that no evidence is disposed of while proceedings are active.


### 17.4 Successor Sovereign Auditor handover

When a Sovereign Auditor transfers responsibility for an ongoing engagement or an open remediation cycle, a formal handover document is required. The handover document must contain: the audit reference, the scope, the findings register, the current opinion status, the remediation tracker, and the incoming auditor's acknowledgement under Bond that they accept responsibility from the point of handover.

The outgoing auditor retains personal responsibility for all opinions issued before the handover date. The incoming auditor is responsible for all opinions issued from the handover date forward. The AuditBundle, including all evidence collected by the outgoing auditor, transfers to the incoming auditor's custody with chain-of-custody documentation.

A handover that is not documented under Bond is not a valid handover. The outgoing auditor retains full responsibility until a documented handover is completed.

### 17.5 Emergency engagements

An emergency audit engagement may be triggered by the Board of Examiners when a Critical monitoring alert or SovereignIntervention suggests that the integrity of the validator operations is at material risk. Emergency engagements have a compressed timeline: scoping and planning are completed within 24 hours, fieldwork within 48 hours, and a preliminary opinion within 72 hours of instruction.

The preliminary opinion issued at the end of an emergency engagement is not a substitute for a full audit opinion. It is a risk assessment that identifies the immediate threat and recommends protective action. The full opinion follows the standard timeline beginning from the close of the emergency phase.

During an emergency engagement, the Board of Examiners may instruct the Sovereign Auditor to impose temporary operational restrictions on the auditee pending the preliminary opinion. The Sovereign Auditor does not impose such restrictions on their own authority; they are implemented by the Board acting on the Sovereign Auditor's recommendation.

## 18. Closing Statement

The Sovereign Auditor of the Validator Operations track occupies a position of sovereign trust. Every opinion issued is a statement under Bond to the Board, to the regulator, and to the Kore Nation itself. The standard required is not merely technical competence — it is the full integration of doctrinal understanding, regulatory awareness, evidence discipline, and personal honour.

The holder of the credential `KN-SA-DLT-VO` is not simply a qualified examiner. The holder is a guarantor of the integrity of the sovereign consensus mechanism that underpins the Kore Nation's financial infrastructure. This handbook establishes the knowledge base and the procedures. The Bond of Honour binds the holder to apply them fully, consistently, and without compromise.

*End of handbook.*


## 19. Quick Reference — Sovereign Auditor Field Guide

The following condensed reference is intended for use during active audit engagements.

| Concept | Module | Threshold / SLO | Default finding on absence |
|---|---|---|---|
| `GenesisPipeline` | KoreChain.Validators | Stage-gate evidence complete | Critical (GP) |
| `ValidatorKeyHierarchy` | KoreChain | HSM custody attestation at all 3 levels | Critical (KP) |
| `BFTQuorum` | KoreMesh | ⌈2N/3⌉+1 per epoch | Critical (QS) |
| `EpochRotation` | KoreChain.Validators | CheckpointManifest within 15 min | Major (ER) |
| `SlashingLedger` | KoreChain | 2 witnesses; BondSlashSchedule ref; anchor | Critical (SL) |
| `DoubleSignGuard` | KoreMesh | Continuous coverage; waiver if gap | Critical (DSG) |
| `SafetyLivenessPair` | KoreChain.Validators | Zero safety violations | Critical (SLP) |
| `ValidatorDossier` | KoreChain | Current; all fields populated | Major (DR) |
| `AttestationGossip` | KoreMesh | Every validator per epoch | Major (AG) |
| `ConsensusReplay` | KoreChain.Validators | For every incident in scope | Critical if absent for incident |
| `CheckpointManifest` | KoreChain | At committed interval; gapless | Major (CM) |
| `BondSlashSchedule` | KoreMesh | Cross-ref with SlashingLedger | Critical if orphaned |
| `FinalityCertificate` | KoreChain.Validators | ⌈2N/3⌉+1 signatories | Critical (FC) |
| `ValidatorUptimeSLO` | KoreChain | 99.95% per epoch; dossier if below | Major (USG) |
| `EpochRetroAttestation` | KoreMesh | Every validator per epoch | Major (ERA) |

**SLOs at a glance.**
- Write operation anchor: 90 seconds
- Batch compaction anchor: 300 seconds
- KoreChain anchor cadence: 15 minutes
- Retention: 7 years from audit opinion date

**Opinion trigger thresholds.**
- Unqualified: 0 Critical; 0 Major (or Major with agreed remediation plan)
- Qualified: 1 Critical with agreed plan, or 1+ Major without plan
- Adverse: 2+ Critical without plans, or quorum shortfall material, or unjustified slashing
- Disclaimer: Material evidence gaps prevent opinion formation

*End of quick-reference field guide.*
