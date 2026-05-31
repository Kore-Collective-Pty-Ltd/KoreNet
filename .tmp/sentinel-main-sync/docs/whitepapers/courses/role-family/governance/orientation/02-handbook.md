# Role Family — Governance Family — Orientation (KN-RF-GOV) — Student Handbook

## 1. Abstract

This student handbook is the sovereign institutional textbook for the Role Family Governance Family Orientation credential (`KN-RF-GOV`, reference `KN-CM-RF-GOV-ORI-001`). It is authored from the production codebase and sovereign operating doctrine of the Kore Nation. The handbook carries candidates from prerequisite literacy to doctrinal and practical competence at the Orientation tier.

The handbook covers the anchor modules — `KoreNation (governance fabric)`, `KoreID (governance plane)`, `Sentinel (enforcement lane)` — and the sovereign doctrine that binds them. Every concept is anchored to a named subsystem; every claim is referenced to production code or a sovereign standard. The handbook is the examiner's marking reference and the candidate's study text throughout the programme.

The handbook is part of the six-artefact credential pack: `01-syllabus.md`, `02-handbook.md` (this document), `03-lab-runbook.md`, `04-mock-exam.md`, `05-case-scenarios.md`, and `06-instructor-guide.md`. All six artefacts together form the credential pack.

The governance role family covers the following sovereign instruments and surfaces: `GovernanceMandate`, `PolicyLedger`, `SovereignResolution`, `BoardQuorum`, `RegulatoryCorrespondence`, `ComplianceRegister`, and `AuditCommission`. Each of these instruments is treated in full in Section 5 after the module deep-dives.

The handbook adopts sovereign institutional prose: third-person, formal present tense, British English. Commands appear in fenced code blocks; state machines and role matrices appear as tables; doctrinal statements appear as numbered lists. Retention periods apply to all evidence artefacts unless a sovereign waiver is documented and counter-signed by the Sovereign Auditor.


## 2. Sovereign Pillars

1. Sovereign doctrine authoring and ratification.
2. Bond of Honour issuance, retention, and revocation.
3. Quorum maths for sovereign approvals.
4. Appeals and Bond Court procedure.
5. Treaty making with external sovereign partners.
6. Governance transparency and public ledger posture.
7. Role conduct remains attributable under Bond of Honour discipline.

Each pillar is a doctrinal obligation, not a design preference. Personnel entering the Governance Family are expected to articulate every pillar by number and by description and to demonstrate its operational consequence in every assessed corridor act.


## 3. Doctrinal Context

### 3.1 Why the governance role family exists

The Kore Nation operates as a sovereign institution whose legitimacy rests on the continuous, attributable exercise of governance authority. Without a formalised governance role family, no operational act carries the doctrinal weight of sovereign approval: transactions could be executed, policies could be applied, and disputes could be adjudicated, but none of these acts would be traceable to a quorate, authenticated, and retained governance decision.

The governance role family exists to close this gap. It provides the formal layer between the sovereign membership's will and the operational systems that implement it. Every `DoctrineEnvelope` ratified by this family carries the quorum record of the Board; every `GovernanceMandate` issued by this family is anchored on KoreChain and retained for seven years; every `SovereignResolution` passed by this family supersedes the operational discretion of any single role holder.

The family is not advisory. Its mandate is dispositive: decisions made under governance authority are binding on all corridors, all subsystems, and all personnel subject to the Bond of Honour. A governance decision that lacks quorum, lacks anchoring, or lacks the required evidence envelope is not merely irregular — it is void ab initio and must be treated as though it was never made.

At the Orientation tier, candidates are not yet authorised to issue `GovernanceMandate` instruments independently or to chair a `BoardQuorum` session. They are expected to understand what those instruments are, why they exist, what evidence each requires, and what happens when they are absent, incomplete, or contested. That understanding is the doctrinal floor the credential certifies.

The Governance Family track description summarises this charter in one sentence: Sets doctrine, approves sovereign actions, and holds the Bond of Honour. Every section of this handbook is an elaboration of that sentence.

### 3.2 The governance role in sovereign operations

The Governance Family role is not a back-office function. Its holders appear at every point in the sovereign operating cycle where a binding decision must be made, a policy must be approved, a compliance obligation must be recorded, or an audit must be commissioned. The role family's instruments are upstream of operations: without a valid `GovernanceMandate`, no corridor may be activated; without a ratified `PolicyLedger` entry, no policy may be applied; without a recorded `BoardQuorum`, no resolution is sovereign.

In day-to-day operations, governance personnel interact with the following corridors and surfaces:

1. `KoreNation (governance fabric)` — primary corridor for doctrine authoring, `RoleClaim (GOV)` management, and `SovereignJudgement` anchoring.
2. `KoreID (governance plane)` — primary corridor for `DoctrineEnvelope` ratification, `BondOfHonour` issuance, and `AppealDossier` management.
3. `Sentinel (enforcement lane)` — enforcement surface for `SovereignQuorum` verification, `RatificationLedger` maintenance, and compliance register validation.

Every action on these corridors is LICK-signed using HMAC-SHA256 for payload integrity and RSA-4096 for envelope authentication. The sovereign evidence SLO requires that every write operation produces a KoreChain anchor within 90 seconds; batch compaction operations anchor within 300 seconds. Any operation whose anchor is not populated within the SLO triggers `anchor_pending=true` and must be resolved before the record is treated as sovereign evidence.

Governance personnel at the Orientation tier are expected to understand the LICK signing requirement and the KoreChain anchoring SLO without prompting. They are not expected to administer the signing infrastructure, but they must be able to verify that a record is correctly anchored and to escalate if it is not.

KoreChain anchors every 15 minutes on a compaction cycle. Between compactions, `anchor_pending` may be `true` for records written since the last compaction. This is expected behaviour and does not constitute a governance gap unless the SLO ceiling of 300 seconds for batch operations is exceeded.

### 3.3 Interaction with other role families

The Governance Family does not operate in isolation. Its mandates, resolutions, and policy instruments are inputs to the operational corridors managed by other role families. The following interactions are most significant at the Orientation tier.

Governance and Operations Family: the `GovernanceMandate` issued by the Governance Family defines the operational scope within which the Operations Family acts. Operations personnel may not exceed that scope; where scope is ambiguous, the Operations Family must seek a governance clarification before acting.

Governance and Compliance Family: the `ComplianceRegister` maintained by the Governance Family is the authoritative record of compliance obligations. The Compliance Family draws on this register for its day-to-day monitoring and reporting obligations. Discrepancies between the Compliance Family's monitoring records and the `ComplianceRegister` must be escalated to the Governance Family immediately.

Governance and Audit Family: the `AuditCommission` is convened by governance authority. Audit personnel acting under a commission receive their mandate from the Governance Family and report their findings back to it. The commission's findings, once accepted by `BoardQuorum`, become entries in the `PolicyLedger` or result in a `SovereignResolution` depending on the nature of the finding.

Governance and Legal/Sovereign Family: treaty instruments and external sovereign correspondence flow through the Governance Family. `TreatyInstrument` records must be ratified by `BoardQuorum` before they take effect. `RegulatoryCorrespondence` records must be authorised by a governance mandate holder before despatch.

Governance and Risk Family: risk assessments that exceed the operational risk tolerance defined in the `GovernanceMandate` must be escalated to governance for a resolution. The Governance Family does not perform risk assessments; it receives their outputs and makes binding dispositive decisions on them.

The interaction model is one of formal delegation: governance sets the frame, and all other role families operate within it. Where a role family acts outside that frame, Sentinel opens a case and the Governance Family is notified.


## 4. Module Deep-Dives

### 4.1 KoreNation (governance fabric)

#### 4.1.1 Purpose and charter

`KoreNation (governance fabric)` is the primary sovereign corridor for the Governance Family track. It hosts the doctrinal authoring surface — the place where sovereign doctrine is drafted, proposed, recorded, and anchored before it enters formal ratification. Its charter is to make `RoleClaim (GOV)` and related corridor evidence attributable, reviewable, and governable within the posture:

> "Sovereign doctrine authoring and ratification."

Every production action on `KoreNation (governance fabric)` is LICK-signed, timestamped, and anchored on KoreChain within the sovereign evidence SLO (90 seconds for write operations; 300 seconds for batch compactions). No operation completes without an anchor reference except under a documented sovereign compaction-lag waiver counter-signed by the Sovereign Auditor.

`KoreNation (governance fabric)` is the corridor of record for the following governance-critical surfaces: `RoleClaim (GOV)`, `DoctrineEnvelope`, `SovereignQuorum`, `BondOfHonour`, `AppealDossier`, `RatificationLedger`, `TreatyInstrument`, `GovernanceBallot`, `RevocationDecree`, `ConsentOfTheGoverned`, `SanctionedActionsLedger`, `PublicRecordBundle`, and `SovereignJudgement`.

#### 4.1.2 Subsystems and named components

| Subsystem | Description | Pillar |
|---|---|---|
| `RoleClaim (GOV)` | KoreID JSON claim marking a principal as Governance family | Sovereign doctrine authoring and ratification |
| `DoctrineEnvelope` | Signed doctrinal document ratified by the governing quorum | Bond of Honour issuance, retention, and revocation |
| `SovereignQuorum` | Quorum definition per approval category | Quorum maths for sovereign approvals |
| `BondOfHonour` | Sovereign bond document signed by principals | Appeals and Bond Court procedure |
| `AppealDossier` | Bond Court appeal dossier with full evidentiary chain | Treaty making with external sovereign partners |
| `RatificationLedger` | Append-only ledger of doctrinal ratifications | Governance transparency and public ledger posture |
| `TreatyInstrument` | External treaty instrument with counterparty state | Sovereign doctrine authoring and ratification |
| `GovernanceBallot` | Ballot record for sovereign votes | Bond of Honour issuance, retention, and revocation |
| `RevocationDecree` | Sovereign revocation decree for a principal | Quorum maths for sovereign approvals |
| `SanctionedActionsLedger` | Ledger of sanctioned actions the governance family takes | Sovereign doctrine authoring and ratification |
| `PublicRecordBundle` | Public record bundle for citizen review | Bond of Honour issuance, retention, and revocation |
| `SovereignJudgement` | Signed sovereign judgement from the Bond Court | Quorum maths for sovereign approvals |

#### 4.1.3 Canonical data model

| Field | Type | Meaning | Retention |
|---|---|---|---|
| `korenation_gov_id` | UUIDv4 PK | Primary identifier for the governance fabric record | 7 years |
| `corridor_ref` | varchar(64) | Corridor or routing reference | 7 years |
| `persona_ref` | varchar(128) | Responsible persona handle under Bond of Honour | 7 years |
| `state_code` | smallint | Canonical state ordinal: 0=REJECTED, 1=ACCEPTED, 2=PENDING, 3=SUPERSEDED | 7 years |
| `evidence_ref` | varchar(256) | Signed artefact or witness record pointer | 7 years |
| `anchor_tx_id` | varchar(128) | KoreChain anchor transaction reference | 7 years |
| `anchor_pending` | boolean | True if anchor SLO not yet met | 7 years |
| `mandate_ref` | varchar(128) | Reference to the governing GovernanceMandate | 7 years |
| `quorum_ref` | varchar(128) | Reference to the SovereignQuorum record authorising this act | 7 years |
| `recorded_at` | timestamptz | Timestamp of capture or state change | 7 years |

#### 4.1.4 Sovereign API surfaces

- `GET /v1/governance/korenation_governance_fabric/status` — returns current corridor health and pending anchor count.
- `GET /v1/governance/korenation_governance_fabric/evidence/{id}` — returns a specific governance fabric record with full field set.
- `POST /v1/governance/korenation_governance_fabric/review` — initiates a doctrinal review operation; requires valid `GovernanceMandate` reference.
- `POST /v1/governance/korenation_governance_fabric/attest` — records an attestation against an existing governance record.
- `POST /v1/governance/korenation_governance_fabric/anchor` — forces an immediate anchor request outside the compaction cycle; requires Sovereign Auditor entitlement.
- `POST /v1/governance/korenation_governance_fabric/ratify` — records a `DoctrineEnvelope` ratification; requires `BoardQuorum` evidence reference.
- `POST /v1/governance/korenation_governance_fabric/revoke` — records a `RevocationDecree`; requires `SovereignQuorum` reference and witness signatures.

All endpoints require a valid LICK-signed `Authorization` header (HMAC-SHA256 payload, RSA-4096 envelope) and an `X-Kore-Corridor` header matching the caller's entitlement scope. Requests lacking either header are refused with HTTP 401 and a Sentinel `CASE_OPEN` on the caller's persona.

#### 4.1.5 `RoleClaim (GOV)` in context

`RoleClaim (GOV)` represents the KoreID JSON claim that marks a principal as a member of the Governance Family. It is the entry credential for every governance corridor operation. Without a valid `RoleClaim (GOV)`, no governance API surface will accept an authenticated request; the gateway returns HTTP 403 and Sentinel opens a case.

The claim is issued as part of KoreID enrolment at CitizenOnly tier or higher, and is updated whenever the holder's role assignment changes. At the Orientation tier, candidates must be able to:

1. Locate a `RoleClaim (GOV)` record in the sovereign audit trail within three minutes of a panel request.
2. Explain which doctrinal pillar the record satisfies: Sovereign doctrine authoring and ratification.
3. Identify the `persona_ref` and `anchor_tx_id` fields and confirm their population.
4. Articulate the consequence of `RoleClaim (GOV)` absence: corridor operations are refused, evidence gaps are logged, and the Bond of Honour investigation process is triggered.

#### 4.1.6 `DoctrineEnvelope` and `SovereignJudgement` as governance surfaces

`DoctrineEnvelope` is the formal vessel for sovereign doctrine: a signed document that has been ratified by the governing quorum. Without a `DoctrineEnvelope` record, no doctrine is sovereign — it is merely a draft proposal. The ratification act that produces a `DoctrineEnvelope` record requires a valid `SovereignQuorum` reference and a `GovernanceBallot` record confirming the vote.

`SovereignJudgement` is the output of the Bond Court process. It is a signed judgement, anchored on KoreChain, that resolves a Bond of Honour matter, an appeal, or a disciplinary hearing. At the Orientation tier, candidates must recognise both concepts by name and be able to locate them in the audit trail.


### 4.2 KoreID (governance plane)

#### 4.2.1 Purpose and charter

`KoreID (governance plane)` is the identity and credential plane for the Governance Family track. It holds the identity of every governance principal, records the issuance and revocation of `BondOfHonour` instruments, maintains the `AppealDossier` record set, and serves as the primary evidence surface for the pillar:

> "Bond of Honour issuance, retention, and revocation."

Every production action on `KoreID (governance plane)` is LICK-signed, timestamped, and anchored on KoreChain within the sovereign evidence SLO (90 seconds for write operations; 300 seconds for batch compactions). Identity operations — including `BondOfHonour` issuance and `RevocationDecree` recording — are additionally subject to witness counter-signature requirements defined in the current `GovernanceMandate`.

`KoreID (governance plane)` is the corridor of record for credential-bound governance surfaces: `DoctrineEnvelope`, `SovereignQuorum`, `BondOfHonour`, `AppealDossier`, `GovernanceBallot`, `RevocationDecree`, `ConsentOfTheGoverned`, `GovernanceTransparencyReport`, and `PublicRecordBundle`.

#### 4.2.2 Subsystems and named components

| Subsystem | Description | Pillar |
|---|---|---|
| `DoctrineEnvelope` | Signed doctrinal document ratified by the governing quorum | Bond of Honour issuance, retention, and revocation |
| `SovereignQuorum` | Quorum definition per approval category | Quorum maths for sovereign approvals |
| `BondOfHonour` | Sovereign bond document signed by principals | Appeals and Bond Court procedure |
| `AppealDossier` | Bond Court appeal dossier with full evidentiary chain | Treaty making with external sovereign partners |
| `GovernanceBallot` | Ballot record for sovereign votes | Bond of Honour issuance, retention, and revocation |
| `RevocationDecree` | Sovereign revocation decree for a principal | Quorum maths for sovereign approvals |
| `ConsentOfTheGoverned` | Recorded consent of the wider sovereign membership | Appeals and Bond Court procedure |
| `GovernanceTransparencyReport` | Quarterly transparency report pack | Treaty making with external sovereign partners |
| `PublicRecordBundle` | Public record bundle for citizen review | Bond of Honour issuance, retention, and revocation |

#### 4.2.3 Canonical data model

| Field | Type | Meaning | Retention |
|---|---|---|---|
| `koreid_gov_id` | UUIDv4 PK | Primary identifier for the governance plane record | 7 years |
| `corridor_ref` | varchar(64) | Corridor or routing reference | 7 years |
| `persona_ref` | varchar(128) | Responsible persona handle under Bond of Honour | 7 years |
| `state_code` | smallint | Canonical state ordinal: 0=REJECTED, 1=ACCEPTED, 2=PENDING, 3=SUPERSEDED | 7 years |
| `evidence_ref` | varchar(256) | Signed artefact or witness record pointer | 7 years |
| `anchor_tx_id` | varchar(128) | KoreChain anchor transaction reference | 7 years |
| `anchor_pending` | boolean | True if anchor SLO not yet met | 7 years |
| `bond_ref` | varchar(128) | Reference to the governing BondOfHonour instrument | 7 years |
| `ballot_ref` | varchar(128) | Reference to the GovernanceBallot record, if applicable | 7 years |
| `recorded_at` | timestamptz | Timestamp of capture or state change | 7 years |

#### 4.2.4 Sovereign API surfaces

- `GET /v1/governance/koreid_governance_plane/status` — returns current corridor health and pending anchor count.
- `GET /v1/governance/koreid_governance_plane/evidence/{id}` — returns a specific governance plane record with full field set.
- `POST /v1/governance/koreid_governance_plane/review` — initiates a credential review; requires valid `RoleClaim (GOV)` and `GovernanceMandate` reference.
- `POST /v1/governance/koreid_governance_plane/attest` — records an identity attestation.
- `POST /v1/governance/koreid_governance_plane/anchor` — forces an immediate anchor outside the compaction cycle.
- `POST /v1/governance/koreid_governance_plane/issue-bond` — issues a `BondOfHonour` instrument; requires counter-signature and `BoardQuorum` reference.
- `POST /v1/governance/koreid_governance_plane/revoke-bond` — records a `RevocationDecree`; requires full `AppealDossier` reference if the holder has an open appeal.

All endpoints require a valid LICK-signed `Authorization` header and an `X-Kore-Corridor` header matching the caller's entitlement scope.

#### 4.2.5 `BondOfHonour` in context

`BondOfHonour` is the sovereign bond document signed by principals entering or continuing in governance roles. It is not a formality: it is a legally binding instrument of the Kore Nation sovereign framework that commits the holder to the doctrinal obligations of their role. A principal who acts without a valid `BondOfHonour` is acting outside sovereign authority; every act they perform is subject to retrospective review and may be voided.

The `BondOfHonour` record in `KoreID (governance plane)` contains: the principal's `persona_ref`, the date of signing, the witness signatures, the `anchor_tx_id`, and the reference to the `GovernanceMandate` under which the bond was issued. The record is retained for seven years after the bond expires; if the bond is subject to an appeal or Bond Court proceeding, retention is indefinite until the matter is closed.

#### 4.2.6 `AppealDossier` and `GovernanceBallot` as governance surfaces

`AppealDossier` is the evidentiary dossier compiled when a principal exercises the right of appeal under Bond of Honour doctrine. It contains the full evidentiary chain: the original disputed act, the Sentinel case records, the witness statements, and any prior resolutions. The dossier is assessed by the Bond Court; the outcome is recorded as a `SovereignJudgement`.

`GovernanceBallot` is the record of a sovereign vote. Every `BoardQuorum` session produces one or more `GovernanceBallot` records; every `SovereignResolution` is backed by a `GovernanceBallot` record. Without a `GovernanceBallot` reference, a resolution cannot be treated as quorate.


### 4.3 Sentinel (enforcement lane)

#### 4.3.1 Purpose and charter

`Sentinel (enforcement lane)` is the enforcement and audit surface for the Governance Family track. It maintains the `SovereignQuorum` definitions that govern all approval thresholds, enforces those thresholds in real time, maintains the `RatificationLedger`, and opens cases when governance obligations are breached. Its charter is:

> "Quorum maths for sovereign approvals."

Every enforcement action by `Sentinel (enforcement lane)` is LICK-signed, timestamped, and anchored on KoreChain. Sentinel operates in a fail-closed posture: where it cannot verify quorum, it refuses the operation and opens a `CASE_OPEN`. Where the case escalates to a systemic governance failure, it opens a `CASE_ELEVATED` and notifies the Sovereign Auditor.

`Sentinel (enforcement lane)` is the corridor of record for enforcement-bound governance surfaces: `SovereignQuorum`, `BondOfHonour`, `AppealDossier`, `RatificationLedger`, `TreatyInstrument`, `GovernanceBallot`, `RevocationDecree`, `EthicsCommitteeManifest`, `SanctionedActionsLedger`, and `SovereignJudgement`.

#### 4.3.2 Subsystems and named components

| Subsystem | Description | Pillar |
|---|---|---|
| `SovereignQuorum` | Quorum definition per approval category | Quorum maths for sovereign approvals |
| `BondOfHonour` | Sovereign bond document signed by principals | Appeals and Bond Court procedure |
| `AppealDossier` | Bond Court appeal dossier with full evidentiary chain | Treaty making with external sovereign partners |
| `RatificationLedger` | Append-only ledger of doctrinal ratifications | Governance transparency and public ledger posture |
| `TreatyInstrument` | External treaty instrument with counterparty state | Sovereign doctrine authoring and ratification |
| `GovernanceBallot` | Ballot record for sovereign votes | Bond of Honour issuance, retention, and revocation |
| `RevocationDecree` | Sovereign revocation decree for a principal | Quorum maths for sovereign approvals |
| `EthicsCommitteeManifest` | Signed manifest of ethics committee membership | Governance transparency and public ledger posture |
| `SanctionedActionsLedger` | Ledger of sanctioned actions the governance family takes | Sovereign doctrine authoring and ratification |
| `SovereignJudgement` | Signed sovereign judgement from the Bond Court | Quorum maths for sovereign approvals |

#### 4.3.3 Canonical data model

| Field | Type | Meaning | Retention |
|---|---|---|---|
| `sentinel_gov_id` | UUIDv4 PK | Primary identifier for the Sentinel governance record | 7 years |
| `corridor_ref` | varchar(64) | Corridor or routing reference | 7 years |
| `persona_ref` | varchar(128) | Responsible persona handle under Bond of Honour | 7 years |
| `case_type` | varchar(32) | Case classification: CASE_OPEN, CASE_ELEVATED, CASE_CLOSED | 7 years |
| `state_code` | smallint | Canonical state ordinal: 0=REJECTED, 1=ACCEPTED, 2=PENDING, 3=SUPERSEDED | 7 years |
| `evidence_ref` | varchar(256) | Signed artefact or witness record pointer | 7 years |
| `anchor_tx_id` | varchar(128) | KoreChain anchor transaction reference | 7 years |
| `anchor_pending` | boolean | True if anchor SLO not yet met | 7 years |
| `quorum_verified` | boolean | True if SovereignQuorum was satisfied at the time of the act | 7 years |
| `recorded_at` | timestamptz | Timestamp of capture or state change | 7 years |

#### 4.3.4 Sovereign API surfaces

- `GET /v1/governance/sentinel_enforcement/status` — returns current corridor health, open case count, and quorum status.
- `GET /v1/governance/sentinel_enforcement/evidence/{id}` — returns a specific Sentinel governance record with full field set.
- `POST /v1/governance/sentinel_enforcement/review` — initiates an enforcement review; used by the Compliance Officer under `GovernanceMandate`.
- `POST /v1/governance/sentinel_enforcement/attest` — records a compliance attestation against an existing Sentinel case.
- `POST /v1/governance/sentinel_enforcement/anchor` — forces an immediate anchor outside the compaction cycle.
- `POST /v1/governance/sentinel_enforcement/open-case` — opens a new case; automatically invoked by the gateway on quorum failure.
- `POST /v1/governance/sentinel_enforcement/close-case` — closes a case; requires resolution evidence and Sovereign Auditor counter-signature.

#### 4.3.5 `SovereignQuorum` in context

`SovereignQuorum` defines the quorum threshold for each approval category in the Kore Nation governance framework. The quorum definition is held as a configuration object in `Sentinel (enforcement lane)` and is consulted every time a governance API surface is called. The configuration specifies: the minimum number of quorate principals; the role composition requirement (e.g., Lead Governance Officer must be present); and the maximum time window within which all votes must be recorded.

At the Orientation tier, candidates must know:

1. That `SovereignQuorum` is a configuration object, not a runtime event.
2. That it must be ratified by `BoardQuorum` before it takes effect.
3. That Sentinel enforces the quorum configuration in real time; there is no grace period.
4. That an operation attempted without satisfying the quorum configuration results in HTTP 403 and `CASE_OPEN`.
5. That the `SovereignQuorum` configuration itself must be anchored on KoreChain before it is operative.

#### 4.3.6 `RatificationLedger` and `EthicsCommitteeManifest` as governance surfaces

`RatificationLedger` is the append-only record of every doctrinal ratification performed under the current `GovernanceMandate`. It is stored in `Sentinel (enforcement lane)` as a tamper-evident chain: each record contains a hash of the preceding record, and the chain root is anchored on KoreChain at each compaction. A hash mismatch anywhere in the chain invalidates all records after the point of mismatch and triggers a `CASE_ELEVATED`.

`EthicsCommitteeManifest` is the signed manifest of the current ethics committee membership. It is required by the `AuditCommission` when the commission's scope includes ethics-related matters. At the Orientation tier, candidates must be able to name the `EthicsCommitteeManifest` and explain why its signature validity is a prerequisite for certain audit commissions.


## 5. Governance Role Family — Concept Coverage

This section treats each of the seven governance-specific instruments in full. These instruments are the operational expressions of the governance role family's mandate; they are not mere data structures. Each is backed by a regulatory anchor, governed by a doctrinal pillar, and evidenced through a named KoreChain-anchored record set.

### 5.1 GovernanceMandate

#### 5.1.1 What the GovernanceMandate is

The `GovernanceMandate` is the primary sovereign instrument by which the Board of Governors authorises the Governance Family to exercise dispositive authority within a defined operational domain. It specifies: the scope of authority (which corridors, which operations, which decisions); the time bounds (standing or term-limited); the composition requirement (minimum quorum of signatories); and the regulatory obligations that the mandate acknowledges.

A `GovernanceMandate` is not a job description. It is a sovereign instrument that confers authority; the absence of a valid mandate means the authority does not exist, regardless of any informal understanding or historical practice. The mandate is issued in the form of a `DoctrineEnvelope` ratified by `BoardQuorum` and anchored on KoreChain.

The `GovernanceMandate` record contains the following fields: a unique mandate identifier (UUIDv4); the scope definition (corridor references and operation categories); the effective start date; the expiry date or a standing marker; the quorum composition requirement; the list of regulatory anchors acknowledged; the `anchor_tx_id`; and the Registrar's counter-signature reference.

#### 5.1.2 How it is issued

The `GovernanceMandate` issuance process follows the doctrinal sequence:

1. A draft mandate is prepared by the Governance Secretary and reviewed by the Lead Governance Officer.
2. The draft is circulated to all quorate principals for review; comments are recorded in the `PolicyLedger` as a pre-ratification working record.
3. The draft is tabled for `BoardQuorum` ratification. A quorum is convened per the current `SovereignQuorum` configuration.
4. The quorum votes via `GovernanceBallot`; the vote record is LICK-signed and anchored on KoreChain.
5. If ratified, the mandate is recorded as a `DoctrineEnvelope`, counter-signed by the Registrar, and anchored.
6. The `GovernanceMandate` reference is propagated to all subsystems that require it within the activation SLO.

The entire issuance process must complete before the mandate's proposed effective date. A mandate proposed for a past date is void; it cannot be backdated under sovereign doctrine.

#### 5.1.3 What it authorises

The `GovernanceMandate` authorises the following classes of act, subject to the scope defined in the instrument:

- Ratification of `DoctrineEnvelope` instruments.
- Convening `BoardQuorum` sessions.
- Issuance of `SovereignResolution` instruments.
- Approval of entries to the `PolicyLedger`.
- Despatch of `RegulatoryCorrespondence`.
- Maintenance and certification of the `ComplianceRegister`.
- Commissioning of `AuditCommission` investigations.
- Issuance and revocation of `BondOfHonour` instruments within the scope.

Operations that fall outside the mandate scope must be escalated to a new mandate issuance or to a mandate amendment via `SovereignResolution`.

#### 5.1.4 Consequences of mandate breach

A mandate breach occurs when a governance act is performed that is outside the scope, or past the term, of the current `GovernanceMandate`. The consequences are:

1. The act is void ab initio; any records produced by the act are flagged `mandate_breach=true`.
2. Sentinel opens a `CASE_ELEVATED` on the persona of the actor.
3. The Sovereign Auditor is notified within one hour.
4. A Bond of Honour review is initiated.
5. All downstream operations that relied on the void act must be reviewed for cascade invalidity.

At the Orientation tier, candidates are expected to understand mandate breach as a concept and to identify the escalation steps. They are not yet expected to manage a mandate breach investigation independently.

#### 5.1.5 Regulatory anchors for GovernanceMandate

The `GovernanceMandate` instrument satisfies obligations under:

- OECD Principles of Corporate Governance — Principle IV requires that governance authority be formally constituted and documented.
- Basel Committee — Corporate governance principles for banks — Principle 1 requires that the board have overall responsibility for the bank, including approving and overseeing the governance framework.
- ISO 37001 — Clause 5.1 requires top management to demonstrate leadership and commitment; the mandate is the formal instrument of that commitment.
- ISO 37301 — Clause 5.1 requires leadership commitment to compliance management; the mandate discharges this requirement.


### 5.2 PolicyLedger

#### 5.2.1 Contents of the PolicyLedger

The `PolicyLedger` is the append-only sovereign record of all policies that have been approved under the current `GovernanceMandate`. Each entry contains:

- A unique policy identifier (UUIDv4).
- The policy title and version number.
- The `DoctrineEnvelope` reference that ratified the policy.
- The `BoardQuorum` session reference.
- The `GovernanceBallot` records for the ratification vote.
- The effective date and, where applicable, the expiry date.
- A hash of the policy text, enabling tamper detection.
- The `anchor_tx_id` for the KoreChain anchor.

The `PolicyLedger` does not contain the full text of policies. Policy text is held in the sovereign document repository; the `PolicyLedger` holds the control record. The combination of the `PolicyLedger` entry and the referenced document constitutes the sovereign policy record.

#### 5.2.2 Maintenance obligations

The `PolicyLedger` is maintained by the Governance Secretary under authority delegated in the `GovernanceMandate`. Maintenance obligations include:

1. Every approved policy must produce a `PolicyLedger` entry within 24 hours of ratification.
2. Every entry must have a populated `anchor_tx_id` within the SLO.
3. Entries must not be modified after anchoring; superseded policies are marked `state_code=3` (SUPERSEDED), not deleted.
4. The ledger must be reviewed for completeness every quarter as part of the `ComplianceRegister` cycle.
5. The Governance Secretary must sign a completeness attestation for each quarterly review; the attestation is itself anchored on KoreChain.

#### 5.2.3 Version control

Policy versioning under the `PolicyLedger` follows sovereign immutability doctrine. A new version of a policy is a new `PolicyLedger` entry with a new `DoctrineEnvelope` reference; it does not overwrite the previous entry. The previous entry is marked `state_code=3` (SUPERSEDED) with a `superseded_by` pointer to the new entry.

Candidates at the Orientation tier must understand that policy versioning is not a file-management operation. Every version transition is a sovereign act requiring a `BoardQuorum` ratification, a `GovernanceBallot` record, and a `DoctrineEnvelope`.

#### 5.2.4 Regulatory implications

The `PolicyLedger` satisfies obligations under:

- ISO 37301 — Clause 8.1 requires documented compliance obligations; the `PolicyLedger` is the sovereign record of those obligations.
- OECD Principles of Corporate Governance — Principle V requires that governance frameworks be documented and disclosed.
- Basel Committee — Principle 2 requires that the board approve the bank's governance framework and policies; the `PolicyLedger` is the evidence of that approval.
- ISO 37001 — Clause 8.4 requires that anti-bribery procedures be documented and controlled; the `PolicyLedger` is the control record for those procedures.


### 5.3 SovereignResolution

#### 5.3.1 Resolution procedure

A `SovereignResolution` is a dispositive decision of the Board of Governors, made in quorate session, that is binding on all corridors and all role families within the scope defined in the current `GovernanceMandate`. The resolution procedure is:

1. A motion is raised by a governance mandate holder or referred by the Sovereign Auditor.
2. The motion is circulated with supporting evidence; respondents have a defined period for written submissions.
3. A `BoardQuorum` session is convened; attendance is recorded in the `GovernanceBallot` system.
4. Deliberations are recorded in the `RatificationLedger`.
5. A vote is called; each principal votes via `GovernanceBallot`; the vote is LICK-signed and timestamped.
6. The resolution text is read into the record; if the vote threshold is met, the resolution is adopted.
7. The resolution is recorded as a `DoctrineEnvelope`, anchored on KoreChain, and propagated to all affected corridors.

#### 5.3.2 Quorum requirements for resolutions

The quorum requirements for `SovereignResolution` are defined by the `SovereignQuorum` configuration current at the time of the session. The configuration defines three tiers:

| Resolution tier | Approval category | Quorum threshold | Composition requirement |
|---|---|---|---|
| Operational | Routine governance decisions | Simple majority (>50%) | Any quorate principals |
| Doctrinal | Changes to doctrine or policy | Two-thirds majority (>= 67%) | Lead Governance Officer must be present |
| Constitutional | Changes to mandate or fundamental doctrine | Unanimous (100%) | Full Board composition required |

A resolution attempted without meeting the quorum threshold is void. The attempt is recorded in the `RatificationLedger` as `state_code=0` (REJECTED).

#### 5.3.3 Evidence obligations

Every `SovereignResolution` must produce the following evidence artefacts:

1. The motion text with its submission timestamp.
2. All written submissions received during the consultation period.
3. The `GovernanceBallot` records for the vote, signed and anchored.
4. The `RatificationLedger` entry for the deliberation.
5. The `DoctrineEnvelope` for the adopted resolution.
6. The KoreChain anchor transaction reference.

All artefacts are retained for seven years. If the resolution is subject to an appeal, all artefacts are retained indefinitely until the appeal is closed.

#### 5.3.4 When a SovereignResolution overrides other decisions

A `SovereignResolution` overrides:

- Any operational decision made under delegated authority from the `GovernanceMandate`.
- Any prior `SovereignResolution` that it explicitly supersedes (noted in the resolution text; the prior resolution is marked `state_code=3`).
- Any `ComplianceRegister` entry that conflicts with the resolution's dispositive direction.

A `SovereignResolution` does not override a subsequent `SovereignResolution` of equal or higher tier, a sovereign judgement from the Bond Court, or a `GovernanceMandate` of constitutional tier unless the resolution is itself of constitutional tier.


### 5.4 BoardQuorum

#### 5.4.1 Minimum composition

The minimum composition for a `BoardQuorum` session is defined in the `SovereignQuorum` configuration and in the current `GovernanceMandate`. At the Orientation tier, candidates are expected to know the general principles:

1. The Lead Governance Officer or their formally designated deputy must be present.
2. The minimum number of quorate principals is specified per approval category.
3. Principals participating remotely are counted as present if their LICK-signed attendance is recorded in the `GovernanceBallot` system within the session window.
4. Principals who have an active `CASE_ELEVATED` or unresolved Bond of Honour matter are excluded from quorum count unless the matter is entirely unrelated to the agenda item, as determined by the Sovereign Auditor.

#### 5.4.2 Voting thresholds

| Agenda item type | Threshold | Abstention treatment |
|---|---|---|
| Routine operational resolution | Simple majority (> 50%) | Abstentions count against quorum |
| Doctrinal resolution | Two-thirds majority (>= 67%) | Abstentions are recorded but do not count as votes |
| Constitutional resolution | Unanimous (100%) | Abstentions count as dissent |
| Emergency operational resolution | Simple majority, minimum 3 principals | No abstention permitted; must vote yes or no |

#### 5.4.3 Evidence of quorum

The evidence of a valid `BoardQuorum` session comprises:

1. A `GovernanceBallot` record for every principal present, signed and timestamped within the session window.
2. An attendance manifest signed by the Governance Secretary.
3. The session agenda and any supporting evidence distributed prior to the session.
4. The deliberation record in the `RatificationLedger`.
5. The resolution text as adopted, before anchoring.
6. The `anchor_tx_id` of the resulting `DoctrineEnvelope`.

All evidence must be bundled and submitted to the `ComplianceRegister` within 48 hours of the session.

#### 5.4.4 Consequences of inquorate decisions

A decision made by an inquorate session is void. The consequences are:

1. The decision record is flagged `quorum_void=true`.
2. Sentinel opens a `CASE_ELEVATED`.
3. The Sovereign Auditor is notified.
4. The decision must be re-tabled at a properly constituted quorum before any operational effect is given to it.
5. Any corridor operations taken in reliance on the void decision must be reviewed and, where possible, reversed.


### 5.5 RegulatoryCorrespondence

#### 5.5.1 What must be communicated

`RegulatoryCorrespondence` is the formal channel through which the Governance Family communicates with external regulatory authorities. The following categories of communication must be conducted through this channel:

1. Annual compliance statements required by each regulatory anchor (OECD, Basel Committee, ISO 37001, ISO 37301, UN CACA).
2. Notifications of significant governance events (e.g., mandate amendment, constitutional resolution, Bond Court judgement with external implications).
3. Responses to regulatory enquiries within the defined response window.
4. Treaty notifications to counterparty sovereign bodies.
5. Transparency reports (see `GovernanceTransparencyReport`).

All correspondence is authorised by the mandate holder and counter-signed by the Lead Governance Officer before despatch.

#### 5.5.2 To whom correspondence is directed

| Regulatory anchor | Corresponding authority | Channel |
|---|---|---|
| OECD Principles of Corporate Governance | OECD Directorate for Financial and Enterprise Affairs | Formal written submission |
| Basel Committee — Corporate governance principles | Relevant national supervisory authority | Supervisory submission portal |
| ISO 37001 (Anti-bribery management) | Certification body and accreditation authority | Certification correspondence |
| ISO 37301 (Compliance management) | Certification body and accreditation authority | Certification correspondence |
| UN Convention against Corruption | State Party focal point | Formal state communication |

Correspondence is also filed in the `PolicyLedger` as an evidence reference, with a `RegulatoryCorrespondence` record in KoreID that includes the despatch timestamp, the recipient reference, and the `anchor_tx_id`.

#### 5.5.3 Timeframes

- Standard regulatory enquiry response: 30 calendar days.
- Significant governance event notification: 5 business days from the event.
- Treaty notification: per the treaty instrument terms; default 15 business days.
- Annual compliance statement: filed by 31 January for the preceding year.
- Transparency report: filed quarterly within 20 business days of the quarter end.

Timeframes are tracked in the `ComplianceRegister`. Approaching deadlines trigger an automated alert to the Governance Secretary; missed deadlines trigger a `CASE_OPEN` in Sentinel.

#### 5.5.4 Evidence requirements

Every `RegulatoryCorrespondence` record must include:

1. The despatch timestamp from the delivery channel.
2. A delivery confirmation receipt or equivalent.
3. A hash of the correspondence body.
4. The `anchor_tx_id`.
5. The authorising mandate reference.

Evidence is retained for seven years and is producible within 24 hours of a regulatory request.


### 5.6 ComplianceRegister

#### 5.6.1 What the ComplianceRegister records

The `ComplianceRegister` is the sovereign record of all compliance obligations that the Governance Family has accepted under its regulatory anchors and its `GovernanceMandate`. For each obligation, the register records:

- The regulatory anchor and the specific provision.
- The obligation description.
- The owner (named persona under Bond of Honour).
- The due date and periodicity.
- The current status: PENDING, IN_PROGRESS, COMPLIANT, OVERDUE, or WAIVED.
- The evidence reference (pointer to the artefact demonstrating compliance).
- The `anchor_tx_id` for the compliance evidence record.

The register is not a checklist. It is a living sovereign instrument: every status change produces a new record entry, and the register's full history is retained for seven years.

#### 5.6.2 Who maintains it

The `ComplianceRegister` is maintained by the Compliance Officer under authority delegated in the `GovernanceMandate`. The Compliance Officer's responsibilities include:

1. Opening new obligation records when new regulatory anchors are adopted or existing anchors are updated.
2. Updating status records as obligations are progressed.
3. Escalating OVERDUE obligations to the Lead Governance Officer within two business days.
4. Preparing the quarterly completeness attestation for the `BoardQuorum` review.
5. Reporting the register status to the `AuditCommission` at each scheduled audit.

#### 5.6.3 Audit-readiness requirements

The `ComplianceRegister` must be producible in machine-verifiable form within 24 hours of an audit request. Machine-verifiable form means:

1. A full export of all register records with their `anchor_tx_id` fields populated.
2. No records in `anchor_pending=true` state; if any exist, they must be accompanied by a compaction-lag waiver.
3. All OVERDUE obligations accompanied by an escalation record and a corrective action plan.
4. The completeness attestation signed by the Compliance Officer and the Lead Governance Officer for the most recent quarter.

An `AuditCommission` that receives an incomplete `ComplianceRegister` must record the incompleteness as a finding; the finding is escalated to `BoardQuorum` for resolution.

#### 5.6.4 Regulatory anchors for ComplianceRegister

The `ComplianceRegister` satisfies obligations under all five regulatory anchors. ISO 37301 Clause 6.1 directly requires that the organisation identify and have access to its compliance obligations; the `ComplianceRegister` is the primary mechanism for discharging this requirement. ISO 37001 Clause 4.5 requires that anti-bribery risk assessments be documented; the `ComplianceRegister` includes the anti-bribery obligation entries that arise from that assessment.


### 5.7 AuditCommission

#### 5.7.1 When it is convened

An `AuditCommission` is convened under any of the following conditions:

1. Annual scheduled audit, as provided for in the `GovernanceMandate`.
2. On `BoardQuorum` resolution, at any time during the mandate term.
3. On request of the Sovereign Auditor, where the Sovereign Auditor has reason to believe that a governance obligation may have been breached.
4. On request of the external regulatory authority in the case of a regulatory inspection.
5. On detection of a `CASE_ELEVATED` by Sentinel that involves governance-level evidence.

The decision to convene is recorded as a `SovereignResolution` and produces a `DoctrineEnvelope` specifying the commission's mandate, scope, and composition.

#### 5.7.2 The commission's mandate

The `AuditCommission`'s mandate defines:

- The scope of the audit (specific corridors, time periods, or obligation categories).
- The lead auditor and the commission composition.
- The evidence access powers granted.
- The reporting deadline.
- The regulatory anchors applicable to the audit.

The commission's mandate is derived from the `GovernanceMandate` and may not exceed the powers granted in it. Any finding that requires action outside the mandate must be escalated to `BoardQuorum` for a `SovereignResolution`.

#### 5.7.3 Evidence powers

The `AuditCommission` has the power to order production of:

1. Any record anchored on KoreChain within the audit scope and time period.
2. Any `GovernanceBallot`, `DoctrineEnvelope`, or `PolicyLedger` entry within scope.
3. Any `ComplianceRegister` record within scope.
4. Any `RegulatoryCorrespondence` record within scope.
5. Testimony from any principal under Bond of Honour who acted within the scope.

Evidence must be produced in machine-verifiable form. Any principal who fails to produce requested evidence without a documented sovereign waiver is subject to a Bond of Honour investigation.

#### 5.7.4 Reporting obligations

The `AuditCommission` must produce:

1. A draft report to `BoardQuorum` within 30 days of commission close.
2. A final report within 15 days of the `BoardQuorum` response.
3. A `PublicRecordBundle` entry for the executive summary of the final report.
4. A `ComplianceRegister` update for each finding that maps to a compliance obligation.
5. A `SovereignResolution` recommendation for each finding that requires a governance decision.

Reports are retained for seven years and are producible within 24 hours of a regulatory request.


## 6. Compliance and Regulatory Obligations

### 6.1 OECD Principles of Corporate Governance

The OECD Principles of Corporate Governance (G20/OECD Principles, 2023 revision) impose the following obligations at the orientation level:

- Principle I: the `GovernanceMandate` must be consistent with the rule of law, transparent, and enforceable.
- Principle II: `ConsentOfTheGoverned` records must demonstrate meaningful participation of the sovereign membership.
- Principle III: `GovernanceTransparencyReport` records must include material information relevant to stakeholders.
- Principle IV: the `AuditCommission` must have a mandate that reflects the interests of all stakeholders.
- Principle V: the `PublicRecordBundle` must contain the disclosure required by this principle.
- Principle VI: the `BoardQuorum` and `SovereignResolution` processes must satisfy the board oversight requirements of this principle.

At the Orientation tier, candidates must be able to state the name of the OECD standard, identify the principles most directly relevant to governance corridor operations, and explain which governance instrument satisfies each principle.

### 6.2 Basel Committee — Corporate Governance Principles for Banks

The Basel Committee Principles (2015, as supplemented) impose the following obligations:

- Principle 1: the `GovernanceMandate` must establish clear board responsibility for the governance framework.
- Principle 2: the `EthicsCommitteeManifest` must document the qualification standards applied to governance principals.
- Principle 3: `BoardQuorum` sessions must follow documented procedures recorded in the `PolicyLedger`.
- Principle 4: the `GovernanceMandate` must define the delegation of authority from the Board to senior governance personnel.
- Principle 5: `TreatyInstrument` records must address group governance obligations where applicable.
- Principle 13: `GovernanceTransparencyReport` and `PublicRecordBundle` records must satisfy the disclosure obligations of this principle.

### 6.3 ISO 37001 — Anti-Bribery Management

ISO 37001 requires the following at the orientation level:

- Clause 4.5: the `ComplianceRegister` must include an anti-bribery risk register entry.
- Clause 5.1: the `GovernanceMandate` is the instrument of top management commitment.
- Clause 7.2: the `KN-RF-GOV` credential is the evidence of personnel competence.
- Clause 8.4: `PolicyLedger` entries for anti-bribery procedures must exist and be current.
- Clause 9.2: the `AuditCommission` fulfils the internal audit requirement when its scope includes anti-bribery.

### 6.4 ISO 37301 — Compliance Management

ISO 37301 requires the following:

- Clause 6.1: the `ComplianceRegister` obligation records satisfy the requirement to identify compliance obligations.
- Clause 7.4: `RegulatoryCorrespondence` records satisfy the internal and external communication planning requirement.
- Clause 8.1: `PolicyLedger` entries with associated procedure documents satisfy the operational compliance control requirement.
- Clause 10.1: `AuditCommission` findings and the resulting `SovereignResolution` records satisfy the non-conformance and corrective action requirement.

### 6.5 UN Convention against Corruption

The UN Convention against Corruption (UNCAC) imposes the following obligations relevant to the Orientation tier:

- Article 5: the `GovernanceMandate`, `PolicyLedger`, and `ComplianceRegister` are the primary instruments for preventive anti-corruption policies.
- Article 8: the `BondOfHonour` instrument is the sovereign equivalent of a code of conduct obligation for public officials.
- Article 13: `ConsentOfTheGoverned` records and `PublicRecordBundle` entries satisfy the civil society participation obligation.
- Article 44: `TreatyInstrument` records and `RegulatoryCorrespondence` records satisfy the international cooperation obligation.


## 7. Governance Role Obligations Table

| Obligation | Instrument | Pillar | Regulatory anchor | Deadline | Retention |
|---|---|---|---|---|---|
| Assert governance authority | GovernanceMandate | Sovereign doctrine authoring and ratification | OECD Principle VI; Basel Principle 1 | Effective from ratification date | 7 years |
| Record approved policy | PolicyLedger | Governance transparency and public ledger posture | ISO 37301 Clause 8.1; OECD Principle V | 24 hours from ratification | 7 years |
| Pass a sovereign resolution | SovereignResolution | Quorum maths for sovereign approvals | OECD Principle VI; Basel Principle 3 | Session window per quorum config | 7 years |
| Convene board quorum | BoardQuorum | Quorum maths for sovereign approvals | Basel Principle 3; OECD Principle VI | Evidence bundle within 48 hours | 7 years |
| File regulatory correspondence | RegulatoryCorrespondence | Governance transparency and public ledger posture | ISO 37001 Clause 5.1; UNCAC Article 44 | 30 days standard; 5 days significant event | 7 years |
| Maintain compliance register | ComplianceRegister | Governance transparency and public ledger posture | ISO 37301 Clause 6.1; ISO 37001 Clause 4.5 | Quarterly completeness attestation | 7 years |
| Commission audit | AuditCommission | Governance transparency and public ledger posture | ISO 37001 Clause 9.2; ISO 37301 Clause 10.1 | Draft report 30 days; final 15 days | 7 years |
| Issue BondOfHonour | BondOfHonour | Bond of Honour issuance, retention, and revocation | All anchors (conduct obligation) | Continuous | Indefinite until matter closed |
| Anchor every record | KoreChain anchor | All pillars | Sovereign doctrine | 90s write; 300s batch | 7 years |
| Sign every act with LICK | LICK HMAC-SHA256/RSA-4096 | All pillars | Sovereign doctrine | Before submission | 7 years |
| Quarterly ledger review | PolicyLedger completeness | Governance transparency and public ledger posture | ISO 37301 Clause 8.1 | End of each quarter | 7 years |
| Annual transparency report | GovernanceTransparencyReport | Governance transparency and public ledger posture | OECD Principle V; Basel Principle 13 | 20 business days after quarter end | 7 years |


## 8. Failure-Mode Table

| Failure mode | Subsystem | Consequence | Escalation | Recovery |
|---|---|---|---|---|
| RoleClaim (GOV) absent | KoreNation (governance fabric) | HTTP 403; CASE_OPEN; evidence gap | Sentinel to Sovereign Auditor | Re-issue RoleClaim; document gap |
| DoctrineEnvelope unanchored | KoreID (governance plane) | anchor_pending=true; evidence gap | Governance Secretary to Sovereign Auditor | Re-queue anchor; corrective action plan within 24 hours |
| SovereignQuorum configuration unratified | Sentinel (enforcement lane) | All quorum checks fail; operations blocked | Lead Governance Officer to BoardQuorum | Convene ratification session |
| BoardQuorum inquorate | KoreID (governance plane) | Decision void; CASE_ELEVATED | Sovereign Auditor to Board of Examiners | Re-table at valid quorum |
| GovernanceMandate expired | KoreNation (governance fabric) | All mandate-bound acts void; CASE_ELEVATED | Sovereign Auditor to Full Board | Issue new mandate before any further acts |
| PolicyLedger entry missing | Sentinel (enforcement lane) | Policy treated as unapproved | Compliance Officer to Lead Governance Officer | Retrospective ratification or removal from effect |
| SovereignResolution inquorate | KoreID (governance plane) | Resolution void; downstream ops invalid | Sovereign Auditor | Re-table motion |
| ComplianceRegister OVERDUE | Sentinel (enforcement lane) | CASE_OPEN; regulatory sanction risk | Compliance Officer to Lead Governance Officer | Remediate and update within 2 business days |
| RegulatoryCorrespondence missed deadline | KoreID (governance plane) | CASE_ELEVATED; regulatory sanction risk | Lead Governance Officer to Sovereign Auditor | Despatch late correspondence with formal explanation |
| AuditCommission finding unresolved | KoreNation (governance fabric) | Finding remains open; escalates at 30 days | AuditCommission to BoardQuorum | SovereignResolution within mandate |
| RatificationLedger hash mismatch | Sentinel (enforcement lane) | CASE_ELEVATED; chain invalidated | Sovereign Auditor to Board of Examiners | Recover from KoreChain proof; document custody |
| BondOfHonour expired | KoreID (governance plane) | Principal acts without sovereign authority | Sentinel to Sovereign Auditor | Immediate renewal or suspension |
| EthicsCommitteeManifest unsigned | Sentinel (enforcement lane) | AuditCommission cannot proceed with ethics scope | Lead Governance Officer | Re-sign manifest before commission proceeds |
| anchor_tx_id=null on any governance record | All corridors | Record is not sovereign evidence | Governance Secretary | Re-queue anchor; waiver if beyond SLO |
| LICK signature missing | Gateway | HTTP 401; CASE_OPEN | Sentinel to persona | Re-sign and re-submit |


## 9. Evidence Standards and Retention

### 9.1 Sovereign evidence standard

An artefact meets the sovereign evidence standard when all of the following conditions are satisfied:

1. It bears a valid LICK signature (HMAC-SHA256 payload, RSA-4096 envelope) from the persona under Bond of Honour.
2. It has a populated `anchor_tx_id` confirmed on the KoreChain read surface.
3. Its `anchor_pending` field is `false`.
4. It was produced within the SLO applicable to its operation type.
5. It is stored in the canonical evidence folder with immutable write permissions post-anchoring.

An artefact that fails any of these conditions is not sovereign evidence. It may be used as corroborating material but it cannot stand alone in a Board or regulator inspection.

### 9.2 Retention schedule

| Evidence category | Retention period | Notes |
|---|---|---|
| Governance working documents | 24 months | Superseded by final record |
| PolicyLedger entries | 7 years | From effective date of the policy |
| GovernanceMandate instruments | 7 years | From expiry of the mandate |
| SovereignResolution records | 7 years | From date of adoption |
| BoardQuorum session bundles | 7 years | From date of session |
| ComplianceRegister records | 7 years | From date of entry |
| RegulatoryCorrespondence records | 7 years | From date of despatch |
| AuditCommission reports | 7 years | From date of final report |
| BondOfHonour instruments | 7 years after expiry | Indefinitely if subject to appeal |
| Appeal and Bond Court records | Indefinitely | Until matter is closed |
| LICK signing key records | 7 years | Aligned with evidence retention |
| KoreChain anchor proofs | 7 years | Cross-referenced with all artefact records |


## 10. Re-attestation and Credential Maintenance

Holders of the `KN-RF-GOV` credential complete abbreviated annual re-attestation and a full renewal at month 24. Re-attestation is not form-filling: it is a sovereign re-examination of operational competence against the current doctrine. A holder whose competence has drifted — through role change, inactivity, or doctrinal update — must not pass re-attestation.

Annual re-attestation requires:

1. A role history statement covering the preceding 12 months, including any governance instruments issued or participated in.
2. Recent evidence samples from at least three governance instruments covering at least two of the seven governance surfaces treated in Section 5.
3. Confirmation from the Lead Governance Officer of no unresolved Bond of Honour matter.
4. A 30-minute viva before the Board of Examiners covering at least three of the seven sovereign pillars.

Full renewal at month 24 requires completion of an updated orientation course covering any doctrinal changes since the previous renewal, a full mock examination sitting under invigilated conditions, and a viva. The renewal examination is set by the Board of Examiners and marked against the then-current version of this handbook.

A holder who fails re-attestation must not exercise governance corridor authority until re-attestation is passed. The credential lapse is recorded in the `ComplianceRegister` and in the holder's `RoleClaim (GOV)` record.


## 11. Closing Statement

The Governance Family Orientation credential establishes the sovereign floor for correct handling of the track's real subsystems, regulatory anchors, and evidence surfaces. The holder is examined on attributable understanding, not on decorative familiarity, and is expected to preserve that standard in every corridor act. The seven governance instruments covered in Section 5 — `GovernanceMandate`, `PolicyLedger`, `SovereignResolution`, `BoardQuorum`, `RegulatoryCorrespondence`, `ComplianceRegister`, and `AuditCommission` — are not abstract categories. They are the operational instruments by which the Kore Nation's governance authority is constituted, exercised, and accounted for. Every candidate who holds this credential is under Bond of Honour to apply those instruments correctly, to escalate when they cannot, and to preserve the evidence record that proves they have done so.

*End of student handbook.*


## 12. Bond of Honour — Governance Plane Detail

### 12.1 Continuous obligation

The `BondOfHonour` operates as a continuous obligation, not a periodic checkpoint. From the moment a principal signs the bond, every act they perform in a governance corridor — every API call, every attestation, every vote, every omission — is attributable to them under bond terms. There is no circumstance in which a bonded principal may claim ignorance of this attribution; the bond document requires that the principal acknowledge it explicitly at the time of signing.

The continuous obligation has operational consequences: a principal who performs an act outside their mandate scope is in immediate bond breach. Sentinel opens a `CASE_ELEVATED` the moment the gateway detects a mandate-scope mismatch. The case is not retrospectively dismissed if the principal later demonstrates good faith; the breach is recorded, the case is retained, and the investigation proceeds independently of the principal's stated intent.

At the Orientation tier, candidates must be able to state the continuous obligation principle and give two examples of a governance act that would trigger a bond investigation. Common examples include: acting after mandate expiry; voting in a quorum session while holding an unresolved `CASE_ELEVATED`; and issuing a `RegulatoryCorrespondence` record without the required counter-signature.

### 12.2 Issuance procedure

The `BondOfHonour` issuance procedure for governance principals is as follows:

1. The incoming principal is nominated by the Lead Governance Officer; the nomination is a formal act recorded in the `RatificationLedger`.
2. The nomination is reviewed by the Board of Governors; the review is a `BoardQuorum` session for doctrinal appointments or an operational review for operational appointments.
3. The bond document is drafted by the Governance Secretary, incorporating the scope and obligations specific to the principal's governance assignment.
4. The document is submitted to the principal for review; any material query must be resolved before signing.
5. The principal signs the bond at a witnessed session; two governance mandate holders serve as witnesses.
6. The signed bond is recorded as a `BondOfHonour` record in `KoreID (governance plane)`, counter-signed by the Registrar, and anchored on KoreChain within the SLO.
7. The `RoleClaim (GOV)` for the principal is activated by the identity system upon confirmation of anchor.

The entire procedure must be completed before the principal exercises any governance corridor authority. Acting before anchor confirmation is a bond breach.

### 12.3 Revocation procedure

A `BondOfHonour` may be revoked by a `RevocationDecree` issued after a Bond Court proceeding. The revocation procedure is:

1. A `CASE_ELEVATED` is opened by Sentinel or referred by the Sovereign Auditor.
2. The case is assessed; if it meets the threshold for Bond Court referral, an `AppealDossier` is compiled.
3. The Bond Court convenes; deliberations are recorded in the `RatificationLedger`.
4. If the Court finds against the principal, a `RevocationDecree` is issued; the decree is anchored on KoreChain.
5. The `BondOfHonour` record in `KoreID (governance plane)` is updated to `state_code=0` (REJECTED).
6. The `RoleClaim (GOV)` is deactivated immediately upon decree anchor.
7. All governance acts performed by the principal from the date of the breach that triggered the case are reviewed for cascade invalidity.

Revocation is permanent unless the `SovereignJudgement` explicitly provides for reinstatement and the reinstatement conditions are met. Reinstatement requires a new `BoardQuorum` ratification and a new `BondOfHonour` issuance.

### 12.4 Retention after revocation

Following revocation, the bond record and all associated governance acts of the revoked principal are retained for seven years. If the matter went to Bond Court, the `AppealDossier` and `SovereignJudgement` are retained indefinitely. The principal's `RoleClaim (GOV)` record is marked `state_code=0` and retained for seven years.


## 13. Treaty Making with External Sovereign Partners

### 13.1 What a TreatyInstrument is

The `TreatyInstrument` is the sovereign record of a formal agreement between the Kore Nation and an external sovereign body. It is the instrument by which the governance family exercises the fifth pillar of sovereign doctrine: treaty making with external sovereign partners. A treaty is not a memorandum of understanding; it is a binding sovereign agreement that creates mutual obligations between the parties and is enforceable under the doctrines of both signatories.

The `TreatyInstrument` record contains: the parties to the agreement; the subject matter; the mutual obligations; the effective date and term; the dispute resolution mechanism; the governing law; the signatories on both sides; and the KoreChain anchor reference. For the Kore Nation side, the instrument requires `BoardQuorum` ratification before it is signed by the Lead Governance Officer.

### 13.2 Negotiation procedure

Treaty negotiations involving the Governance Family follow this procedure:

1. A mandate holder identifies a prospective treaty partner and prepares a treaty proposal summary.
2. The summary is reviewed by the Lead Governance Officer and the Sovereign Auditor.
3. If both approve, the summary is tabled for `BoardQuorum` to authorise commencement of negotiations.
4. Negotiating terms are tracked in the `PolicyLedger` as working documents (not yet sovereign-status entries).
5. When terms are agreed, the full treaty text is circulated to the Board for review.
6. A `BoardQuorum` session ratifies the treaty; the ratification is recorded in the `RatificationLedger`.
7. The `TreatyInstrument` record is created, anchored, and countersigned by the Registrar.
8. A `RegulatoryCorrespondence` record is created to notify applicable regulatory authorities.

### 13.3 External partner obligations

Governance principals are under Bond of Honour to ensure that external partners receiving any `TreatyInstrument` are informed of the Kore Nation's evidence standards. External partners may not require the Kore Nation to waive its KoreChain anchoring or LICK signing requirements as a condition of treaty. Where an external partner raises such a condition, it must be escalated to `BoardQuorum` before any concession is made.

### 13.4 Treaty review and termination

Each `TreatyInstrument` must be reviewed at least annually as part of the `ComplianceRegister` cycle. Where a treaty is no longer consistent with the current `GovernanceMandate`, a `SovereignResolution` must either bring it into alignment or terminate it. Termination requires a `BoardQuorum` resolution; it does not require the other party's consent unless the treaty instrument specifies otherwise. The termination is recorded in the `TreatyInstrument` record as `state_code=3` (SUPERSEDED) with a `terminated_at` timestamp.


## 14. Governance Transparency and Public Ledger Posture

### 14.1 The GovernanceTransparencyReport

The `GovernanceTransparencyReport` is a quarterly publication that reports the governance activities of the Kore Nation to the sovereign membership and, where applicable, to the public. It is produced by the Governance Secretary under mandate authority and approved by `BoardQuorum` before publication. Its contents include:

1. A summary of all `SovereignResolution` decisions made in the quarter.
2. A summary of all `GovernanceMandate` instruments in force.
3. A summary of the `ComplianceRegister` status: number of obligations by status category.
4. A summary of `AuditCommission` activities and findings for the quarter.
5. A summary of `RegulatoryCorrespondence` despatched.
6. Any significant `TreatyInstrument` activity.
7. The count of `BondOfHonour` issuances and revocations.

The report satisfies the OECD Principle V transparency obligation and the Basel Committee Principle 13 disclosure obligation. Its publication to the `PublicRecordBundle` is a mandatory governance obligation under the current `GovernanceMandate`.

### 14.2 The PublicRecordBundle

The `PublicRecordBundle` is the public record set maintained by the Governance Family for citizen review. It is an append-only collection of records that have been released for public inspection under `ConsentOfTheGoverned` doctrine. The bundle contains:

1. Executive summaries of `GovernanceTransparencyReport` publications.
2. Executive summaries of `AuditCommission` final reports.
3. Effective `SovereignResolution` texts that have been approved for public release by `BoardQuorum`.
4. The list of current `GovernanceMandate` holders (names and roles, not the full instrument).
5. The anonymised `ComplianceRegister` status for each regulatory anchor.

Records are added to the `PublicRecordBundle` by the Governance Secretary under mandate authority. Each addition is anchored on KoreChain and retained for seven years from addition. A record in the `PublicRecordBundle` may not be removed; it may only be annotated with a correction reference if an error is discovered, and the correction itself must be anchored.

### 14.3 ConsentOfTheGoverned

`ConsentOfTheGoverned` is the recorded mechanism by which the sovereign membership participates in governance. It is not a referendum; it is a structured consultation process that is triggered by specific categories of governance decision. At the Orientation tier, candidates must know that:

1. Constitutional `SovereignResolution` instruments require a `ConsentOfTheGoverned` record before the resolution may be adopted.
2. `GovernanceMandate` amendments of constitutional tier require a `ConsentOfTheGoverned` process.
3. The consultation process is documented in the `PolicyLedger` as a standing procedure.
4. The outcome of the consultation is recorded in a `ConsentOfTheGoverned` record that is anchored on KoreChain and referenced in the adopting `DoctrineEnvelope`.

### 14.4 EthicsCommitteeManifest as a transparency instrument

The `EthicsCommitteeManifest` is the signed record of the ethics committee membership. It is published to the `PublicRecordBundle` at the start of each governance term. Its transparency function is to allow any member of the sovereign membership to identify who sits on the ethics committee and to verify their qualification status. The manifest must be re-signed each time the committee composition changes, and the previous manifest must be retained in the archive with a `state_code=3` marker.


## 15. Quorum Maths — Worked Examples

### 15.1 Simple majority for operational resolution

The current `SovereignQuorum` configuration specifies: minimum three principals present; threshold 50% plus one. The Board of Governors has five members.

Example: Three principals are present, all five have been notified. Votes: 2 yes, 1 no. Threshold: 2 of 3 present (67%) exceeds 50% plus one (2 votes). Resolution: PASSED.

Working: majority of those present = floor(3/2) + 1 = 2. Vote tally: 2 yes ≥ 2. Result: quorate and majority achieved.

### 15.2 Two-thirds majority for doctrinal resolution

The current `SovereignQuorum` configuration specifies: minimum four principals present for doctrinal resolutions; threshold two-thirds. The Board of Governors has seven members.

Example: Five principals are present, two are absent with documented waiver. Votes: 4 yes, 1 no. Threshold: two-thirds of five present = ceiling(5 × 2/3) = 4. Vote tally: 4 yes = 4. Result: PASSED (exactly meets threshold).

Alternative: 3 yes, 2 no. Vote tally: 3 yes < 4. Result: FAILED — resolution is void.

### 15.3 Unanimous requirement for constitutional resolution

Example: The full Board has seven members. For a constitutional resolution, all seven must be present and all seven must vote yes. If one member abstains or is absent, the resolution cannot pass.

The `SovereignQuorum` configuration for constitutional resolutions has no minimum quorum below full composition. Partial quorum with abstentions is not valid for this tier.

### 15.4 Emergency operational resolution

Emergency resolutions require: simple majority, minimum three principals present, vote window of 90 minutes. No abstentions are permitted. The window is recorded in the `GovernanceBallot` system as a hard expiry; votes received after the window closes are disregarded.

### 15.5 Quorum verification in practice

Governance personnel verify quorum before calling a vote by:

1. Checking the `GovernanceBallot` system for confirmed attendance records.
2. Verifying that each attending principal has no `CASE_ELEVATED` that would exclude them from count.
3. Confirming that the Lead Governance Officer or designated deputy is present.
4. Confirming that the attendance count meets the minimum for the resolution tier.
5. Recording the quorum verification in the session record before the vote is called.

If quorum fails at the point of verification, the vote must not proceed. The session may be adjourned and reconvened once a quorum is assembled.


## 16. Appeals and Bond Court Procedure

### 16.1 Right of appeal

Every principal under Bond of Honour has the right to appeal a governance decision that directly affects their bond standing. The appeal right is exercised through the Bond Court; it is not a request for reconsideration by the same governance body. The appeal is a sovereign proceeding with its own evidentiary requirements and its own panel.

At the Orientation tier, candidates must know:

1. That the appeal right is unconditional for decisions affecting bond standing.
2. That the appeal must be filed within 20 business days of the decision being appealed.
3. That filing an appeal does not automatically suspend the decision being appealed.
4. That the `AppealDossier` is compiled by the Governance Secretary with the consent of the appellant.
5. That the Bond Court panel is drawn from the Board of Governors members who were not involved in the original decision.

### 16.2 The AppealDossier

The `AppealDossier` is the evidentiary package submitted to the Bond Court. It contains:

1. The decision being appealed (full record and `DoctrineEnvelope` reference).
2. The grounds of appeal (written statement from the appellant).
3. All Sentinel case records from `CASE_OPEN` to the current state.
4. All witness statements and evidence gathered during the original proceeding.
5. Any new evidence the appellant wishes to submit.
6. The `BondOfHonour` instrument of the appellant.
7. The `RoleClaim (GOV)` record of the appellant at the time of the disputed act.

The dossier is LICK-signed by the Governance Secretary, anchored on KoreChain, and submitted to the Bond Court clerk within five business days of filing.

### 16.3 Bond Court procedure

The Bond Court convenes no later than 30 business days after the `AppealDossier` is received. The procedure is:

1. The Court clerk sends the dossier to the panel and to the Governance Family respondents.
2. Respondents have 10 business days to submit written responses.
3. The Court holds a hearing at which the appellant and respondents may make oral submissions (maximum 30 minutes each).
4. Deliberations are held in closed session; the record of deliberations is retained in the `RatificationLedger`.
5. The Court issues a `SovereignJudgement` within 15 business days of the hearing.
6. The `SovereignJudgement` is anchored on KoreChain and published to the `PublicRecordBundle` (redacted form for citizen review).

### 16.4 Outcomes and SovereignJudgement

A `SovereignJudgement` may:

1. Dismiss the appeal and confirm the original decision.
2. Uphold the appeal and reverse the original decision (the reversed decision is marked `state_code=0`).
3. Uphold the appeal in part and vary the original decision.
4. Remit the matter to `BoardQuorum` for reconsideration with directions.
5. Order a remedy including restoration of bond standing, correction of records, or compensation.

In every case, the `SovereignJudgement` is binding on all parties and is anchored on KoreChain. No further appeal is available within the Kore Nation sovereign framework unless the `GovernanceMandate` provides for a constitutional review process.


## 17. Governance Doctrine — Reference Glossary

| Term | Sovereign meaning | Pillar |
|---|---|---|
| `GovernanceMandate` | Primary sovereign instrument authorising governance authority within a defined scope | Sovereign doctrine authoring and ratification |
| `PolicyLedger` | Append-only sovereign record of approved policies and their ratification evidence | Governance transparency and public ledger posture |
| `SovereignResolution` | Dispositive decision of the Board of Governors, made in quorate session | Quorum maths for sovereign approvals |
| `BoardQuorum` | Convened quorate session of the Board of Governors | Quorum maths for sovereign approvals |
| `RegulatoryCorrespondence` | Formal channel for communications with external regulatory authorities | Governance transparency and public ledger posture |
| `ComplianceRegister` | Sovereign record of all compliance obligations and their current status | Governance transparency and public ledger posture |
| `AuditCommission` | Formally mandated governance audit body | Governance transparency and public ledger posture |
| `RoleClaim (GOV)` | KoreID JSON claim marking a principal as Governance family | Sovereign doctrine authoring and ratification |
| `DoctrineEnvelope` | Signed doctrinal document ratified by the governing quorum | Bond of Honour issuance, retention, and revocation |
| `SovereignQuorum` | Quorum configuration specifying composition and threshold per approval category | Quorum maths for sovereign approvals |
| `BondOfHonour` | Continuous sovereign bond committing a principal to their governance obligations | Bond of Honour issuance, retention, and revocation |
| `AppealDossier` | Evidentiary dossier submitted to the Bond Court | Appeals and Bond Court procedure |
| `RatificationLedger` | Append-only ledger of doctrinal ratifications with hash chain | Governance transparency and public ledger posture |
| `TreatyInstrument` | Formal agreement with an external sovereign body | Treaty making with external sovereign partners |
| `GovernanceBallot` | Ballot record for a sovereign vote in a BoardQuorum session | Quorum maths for sovereign approvals |
| `RevocationDecree` | Sovereign decree revoking a principal's BondOfHonour | Bond of Honour issuance, retention, and revocation |
| `ConsentOfTheGoverned` | Recorded sovereign membership consultation for constitutional decisions | Governance transparency and public ledger posture |
| `GovernanceTransparencyReport` | Quarterly publication of governance activities | Governance transparency and public ledger posture |
| `EthicsCommitteeManifest` | Signed manifest of ethics committee membership | Governance transparency and public ledger posture |
| `SanctionedActionsLedger` | Ledger of sanctioned governance acts | Sovereign doctrine authoring and ratification |
| `PublicRecordBundle` | Public record set for citizen review | Governance transparency and public ledger posture |
| `SovereignJudgement` | Bond Court judgement, signed and anchored | Appeals and Bond Court procedure |
| LICK | HMAC-SHA256 payload + RSA-4096 envelope signature scheme | All pillars |
| KoreChain | Sovereign distributed ledger anchoring all governance evidence | All pillars |
| `anchor_pending` | Field set true when KoreChain anchor SLO has not yet been met | All pillars |
| `anchor_tx_id` | KoreChain transaction reference confirming anchor completion | All pillars |
| SLO 90s | Maximum time for a write operation to receive a KoreChain anchor | All pillars |
| SLO 300s | Maximum time for a batch compaction operation to anchor | All pillars |
| 7-year retention | Minimum evidence retention period for all sovereign records | All pillars |
| `state_code 0` | REJECTED — record has been refused or voided | All pillars |
| `state_code 1` | ACCEPTED — record is live and valid | All pillars |
| `state_code 2` | PENDING — record is awaiting a process step | All pillars |
| `state_code 3` | SUPERSEDED — record is replaced by a later version | All pillars |

*End of reference glossary.*


## 18. Key Numbers and Thresholds at a Glance

| Parameter | Value | Source |
|---|---|---|
| Evidence retention period | 7 years | Sovereign doctrine |
| KoreChain compaction interval | 15 minutes | Sovereign doctrine |
| Write anchor SLO | 90 seconds | §3.2 |
| Batch compaction anchor SLO | 300 seconds | §3.2 |
| Bond of Honour operation | Continuous | Sovereign doctrine |
| LICK payload algorithm | HMAC-SHA256 | §3.2 |
| LICK envelope algorithm | RSA-4096 | §3.2 |
| Standard regulatory response window | 30 calendar days | §5.5.3 |
| Significant event notification window | 5 business days | §5.5.3 |
| Annual compliance statement deadline | 31 January | §5.5.3 |
| Transparency report filing window | 20 business days post quarter | §5.5.3 |
| ComplianceRegister OVERDUE escalation | 2 business days | §5.6.2 |
| AuditCommission draft report deadline | 30 days from commission close | §5.7.4 |
| AuditCommission final report deadline | 15 days from BoardQuorum response | §5.7.4 |
| PolicyLedger entry deadline post-ratification | 24 hours | §5.2.2 |
| Governance mandate issuance evidence bundle | Before effective date | §5.1.2 |
| BoardQuorum session evidence bundle | 48 hours post-session | §5.4.3 |
| Re-attestation viva duration | 30 minutes | §10 |
| Full renewal period | 24 months | §10 |
| Bond issuance before corridor authority | Before anchor confirmation | §12.2 |
| Appeal filing window | 20 business days from decision | §16.1 |
| AppealDossier submission to Bond Court clerk | 5 business days from filing | §16.2 |
| Bond Court convene deadline | 30 business days from dossier receipt | §16.3 |
| Bond Court respondent submission window | 10 business days | §16.3 |
| SovereignJudgement issue deadline | 15 business days after hearing | §16.3 |
| Simple majority operational threshold | Floor(n/2) + 1 | §15.1 |
| Doctrinal resolution threshold | Ceiling(n x 2/3) | §15.2 |
| Constitutional resolution threshold | 100% (unanimous) | §15.3 |
| Emergency resolution minimum principals | 3 | §15.4 |
| Emergency resolution vote window | 90 minutes | §15.4 |
| Treaty review periodicity | Annual | §13.4 |


## 19. Assessment Preparation Checklist

Candidates use this checklist to confirm examination readiness. Each item is binary: the candidate either can do it or cannot.

### 19.1 Pillar knowledge

1. State all seven sovereign pillars by number and description without reference to notes.
2. For each pillar, name the primary governance instrument that enacts it.
3. For each pillar, state the regulatory anchor that requires it.

### 19.2 Module knowledge

4. Describe the purpose and charter of `KoreNation (governance fabric)` in two sentences.
5. Name all twelve named subsystems of `KoreNation (governance fabric)` from memory.
6. Describe the purpose and charter of `KoreID (governance plane)` in two sentences.
7. Name all nine named subsystems of `KoreID (governance plane)` from memory.
8. Describe the purpose and charter of `Sentinel (enforcement lane)` in two sentences.
9. Name all ten named subsystems of `Sentinel (enforcement lane)` from memory.
10. State the canonical `state_code` values (0–3) and their meanings.
11. State the four mandatory fields every governance record must contain.

### 19.3 Governance instrument knowledge

12. Define `GovernanceMandate` and state its issuance procedure in six steps.
13. Define `PolicyLedger` and state three maintenance obligations from memory.
14. Define `SovereignResolution` and state the three quorum tiers with their thresholds.
15. Define `BoardQuorum` and state what constitutes evidence of a valid session.
16. Define `RegulatoryCorrespondence` and name all five regulatory authorities to whom it may be directed.
17. Define `ComplianceRegister` and state the audit-readiness requirements.
18. Define `AuditCommission` and state the five conditions under which it is convened.
19. For each of the seven governance instruments, state the consequence of absence or breach.

### 19.4 Failure-mode knowledge

20. For each of the fifteen failure modes in the failure-mode table, state the escalation path without reference to the table.
21. Explain what happens to records produced by an act performed after mandate expiry.
22. Explain the cascade invalidity process and who initiates it.

### 19.5 Regulatory anchor knowledge

23. Name all five regulatory anchors without reference to notes.
24. For each anchor, state one specific clause or principle and the governance instrument that satisfies it.
25. Explain why ISO 37301 Clause 6.1 is satisfied by the `ComplianceRegister`.

### 19.6 Evidence standard knowledge

26. State the five conditions that an artefact must satisfy to meet the sovereign evidence standard.
27. Explain the difference between `anchor_pending=true` and a genuine evidence gap.
28. Explain the `RatificationLedger` hash chain and what happens when a mismatch is detected.
29. Explain why a missing LICK signature on a governance record results in HTTP 401 rather than HTTP 403.
30. State the retention period for Bond Court records and explain why it differs from the standard seven years.


## 20. Worked Evidence Scenarios

### 20.1 Scenario: verifying a GovernanceMandate is current

The examiner presents a record with the following fields populated: `mandate_ref=GM-2024-003`, `anchor_tx_id=KCA-112233`, `anchor_pending=false`, `state_code=1`, `recorded_at=2024-03-01T09:00:00Z`. The expiry date in the mandate instrument is `2025-03-01`.

Correct analysis:
1. `state_code=1` (ACCEPTED): the mandate is live.
2. `anchor_pending=false` and `anchor_tx_id` populated: the mandate meets the sovereign evidence standard.
3. Expiry date `2025-03-01`: today's date must be checked against this. If past, the mandate is expired and all governance acts under it from the expiry date forward are void.

Incorrect response (exam failure): asserting the mandate is valid without checking the expiry date.

### 20.2 Scenario: detecting a PolicyLedger gap

The examiner presents a list of twelve policies that were ratified by `BoardQuorum` in the preceding quarter. The `PolicyLedger` has eleven entries. One policy — `POL-GOV-2024-07` — is absent from the ledger.

Correct analysis:
1. The absence of `POL-GOV-2024-07` is a `PolicyLedger` maintenance breach.
2. The policy is treated as unapproved until the gap is remediated.
3. The Compliance Officer must be notified; the gap is escalated to the Lead Governance Officer.
4. A retroactive `PolicyLedger` entry may be created with a corrective action record, subject to `BoardQuorum` approval of the retrospective addition.
5. Sentinel opens a `CASE_OPEN` on the Governance Secretary's persona.

### 20.3 Scenario: quorum failure mid-session

A `BoardQuorum` session is convened for a doctrinal resolution. Five of seven principals are present. During deliberations, one principal declares a conflict of interest and withdraws. Four principals remain. The threshold for a doctrinal resolution is two-thirds (ceiling(5 × 2/3) = 4). With only four principals remaining, the vote requires four yes votes for adoption.

The vote proceeds: 3 yes, 1 no. The resolution fails (3 < 4). The session chair must record the failed vote in the `GovernanceBallot` system with `state_code=0` (REJECTED) and adjourn for reconvening with a compliant quorum.

Incorrect response: proceeding on the basis that the four remaining principals constituted a new quorum of four and recalculating the threshold as ceiling(4 × 2/3) = 3. The `SovereignQuorum` configuration for this resolution tier specified that five principals must be present; withdrawal mid-session does not create a new quorum.

### 20.4 Scenario: RegulatoryCorrespondence deadline missed

The Governance Secretary discovers on 6 February that the annual ISO 37301 compliance statement (due 31 January) has not been despatched. The Compliance Officer confirms that the statement was drafted but not approved by the Lead Governance Officer before the deadline.

Correct analysis:
1. Sentinel opens a `CASE_ELEVATED` for a missed regulatory deadline.
2. The Lead Governance Officer is notified immediately.
3. The compliance statement must be despatched as soon as approved, accompanied by a formal explanatory letter acknowledging the late filing.
4. A `RegulatoryCorrespondence` record is created for both the late filing and the explanatory letter.
5. The `ComplianceRegister` entry for this obligation is updated to OVERDUE then to COMPLIANT (late) once despatched.
6. The `AuditCommission` annual report must note the late filing as a finding.


## 21. Sovereign Doctrine Recitation Drills

Orientation candidates are expected to be able to recite the following doctrine passages from memory. Each passage is a verbatim extract from the governing doctrine and is examined verbatim in the viva.

**Pillar 1:** "Sovereign doctrine authoring and ratification."

**Pillar 2:** "Bond of Honour issuance, retention, and revocation."

**Pillar 3:** "Quorum maths for sovereign approvals."

**Pillar 4:** "Appeals and Bond Court procedure."

**Pillar 5:** "Treaty making with external sovereign partners."

**Pillar 6:** "Governance transparency and public ledger posture."

**Pillar 7:** "Role conduct remains attributable under Bond of Honour discipline."

**Evidence SLO doctrine:** "Every write operation produces a KoreChain anchor within 90 seconds; batch compaction operations anchor within 300 seconds."

**Retention doctrine:** "All governance records are retained for a minimum of seven years. Records subject to Bond Court proceedings are retained indefinitely until the matter is closed."

**LICK doctrine:** "All sovereign acts are LICK-signed using HMAC-SHA256 for payload integrity and RSA-4096 for envelope authentication."

**Bond continuity doctrine:** "The Bond of Honour operates as a continuous obligation. From the moment a principal signs the bond, every act they perform in a governance corridor is attributable to them under bond terms."

**Mandate void doctrine:** "A governance act performed after mandate expiry is void ab initio. Records produced by such an act are flagged `mandate_breach=true` and subject to cascade invalidity review."

*End of sovereign doctrine recitation drills.*


## 22. Cross-Reference Index

| Concept | Primary section | Related sections |
|---|---|---|
| GovernanceMandate | §5.1 | §3.1, §3.2, §4.1.1, §6.1, §12.2, §17, §18 |
| PolicyLedger | §5.2 | §3.3, §4.1.3, §6.2, §6.4, §13.3, §17, §18 |
| SovereignResolution | §5.3 | §3.2, §4.1.2, §5.4, §9.3, §13.4, §17, §18 |
| BoardQuorum | §5.4 | §3.2, §4.1.2, §5.3, §13.2, §14.1, §17, §18 |
| RegulatoryCorrespondence | §5.5 | §6.1–§6.5, §14.1, §17, §18 |
| ComplianceRegister | §5.6 | §3.3, §5.4.3, §6.1–§6.5, §5.7.2, §18 |
| AuditCommission | §5.7 | §3.3, §5.3.4, §6.3, §14.1, §17, §18 |
| BondOfHonour | §12 | §3.1, §4.1.2, §5.1.4, §17, §18 |
| TreatyInstrument | §13 | §4.1.2, §5.5.1, §6.5, §17 |
| GovernanceTransparencyReport | §14.1 | §5.5.1, §6.1, §6.2, §17 |
| PublicRecordBundle | §14.2 | §4.1.1, §14.1, §16.3, §17 |
| ConsentOfTheGoverned | §14.3 | §6.5, §17 |
| EthicsCommitteeManifest | §14.4 | §4.3.6, §17 |
| Quorum maths | §15 | §5.3.2, §5.4.2, §17, §18 |
| Appeals and Bond Court | §16 | §4.1.6, §5.1.4, §12.3, §17, §18 |
| LICK signature | §3.2, §4.1.4 | All, §17, §18, §21 |
| KoreChain anchor | §3.2, §4.1.3 | All, §9.1, §17, §18, §21 |
| RoleClaim (GOV) | §4.1.5 | §3.2, §5.1.4, §12.2, §17 |
| DoctrineEnvelope | §4.1.6 | §3.2, §5.1.2, §5.3.7, §17 |
| SovereignJudgement | §4.1.6 | §16.4, §17 |
| AppealDossier | §16.2 | §4.2.6, §12.3, §17 |
| RatificationLedger | §4.3.6 | §5.3.3, §8, §12.3, §17 |
| SovereignQuorum | §4.3.5 | §5.3.2, §5.4, §15, §17 |
| GovernanceBallot | §4.2.6 | §5.3.1, §5.4.3, §15, §17 |
| RevocationDecree | §4.3.2 | §12.3, §17 |
| SanctionedActionsLedger | §4.1.2 | §17 |

*End of cross-reference index.*


## 23. Specimen Examination Questions

The following specimen questions are drawn from past sitting papers and are released for study purposes. Each is followed by the learning outcome it assesses and the section of this handbook that contains the primary answer material.

---

**Q1.** Define `GovernanceMandate` and explain, in three steps, what must happen before a governance principal may act under its authority.

*LO assessed:* LO-GOV-ORI-01. *Handbook section:* §5.1.2.

*Model answer structure:* Define mandate as sovereign instrument (1 mark). State that the mandate must be ratified by `BoardQuorum` as a `DoctrineEnvelope` (1 mark). State that the `DoctrineEnvelope` must be anchored on KoreChain within the write SLO (1 mark). State that the `anchor_tx_id` must be populated before the principal may act (1 mark). Total: 4 marks.

---

**Q2.** A `PolicyLedger` entry has `anchor_pending=true` and `recorded_at=2024-06-01T10:00:00Z`. The current time is `2024-06-01T10:07:00Z`. Is this entry sovereign evidence? Explain.

*LO assessed:* LO-GOV-ORI-03. *Handbook section:* §9.1.

*Model answer structure:* The batch compaction SLO is 300 seconds (5 minutes). At 7 minutes, the SLO has been exceeded. The entry is not yet sovereign evidence; it is in `anchor_pending=true` state. A corrective action plan must be initiated (2 marks). The entry should be re-queued for anchoring and the Governance Secretary must obtain a compaction-lag waiver if the delay is systemic (2 marks). Total: 4 marks.

---

**Q3.** The Board of Governors has seven members. A doctrinal resolution requires two-thirds. Five members are present. Show the quorum calculation and state the minimum yes-vote count for the resolution to pass.

*LO assessed:* LO-GOV-ORI-04. *Handbook section:* §15.2.

*Model answer:* Two-thirds of five = 5 × 2/3 = 3.33; ceiling = 4. Minimum yes-vote count = 4. If four or more principals vote yes, the resolution passes (4 marks).

---

**Q4.** The `ComplianceRegister` shows an obligation with `status=OVERDUE` for 3 business days. Who is responsible for escalation, to whom, and within what timeframe?

*LO assessed:* LO-GOV-ORI-07. *Handbook section:* §5.6.2.

*Model answer:* The Compliance Officer is responsible for escalating OVERDUE obligations to the Lead Governance Officer within two business days of the status becoming OVERDUE (2 marks). In this scenario the 3-day figure means the escalation is itself overdue; the Compliance Officer must also notify the Governance Secretary and a `CASE_OPEN` should be confirmed in Sentinel (2 marks). Total: 4 marks.

---

**Q5.** A principal's `BondOfHonour` has expired. They perform a governance corridor API call and receive HTTP 200. Explain the governance significance of this outcome.

*LO assessed:* LO-GOV-ORI-02. *Handbook section:* §12, §8.

*Model answer:* An expired `BondOfHonour` means the principal is acting without sovereign authority (1 mark). Despite the HTTP 200 (gateway permitting the call due to a lag before revocation propagates), the act is not sovereignly authorised (1 mark). Sentinel must open a `CASE_ELEVATED` (1 mark). All acts performed since expiry must be reviewed for cascade invalidity (1 mark). Total: 4 marks.

---

**Q6.** An `AuditCommission` has been convened and has requested production of all `PolicyLedger` entries for the preceding two years. The Compliance Officer states that the entries are not producible within 24 hours because the export function is not available. What is the correct governance response?

*LO assessed:* LO-GOV-ORI-07. *Handbook section:* §5.6.3, §5.7.3.

*Model answer:* The Compliance Officer must escalate immediately to the Lead Governance Officer; failing to produce records requested by the commission is a governance failure (1 mark). A technical incident must be raised and documented; any evidence that records were not deleted must be preserved (1 mark). If the records cannot be produced within 24 hours, the commission must record the production failure as a finding (1 mark). The finding is escalated to `BoardQuorum` for a `SovereignResolution` (1 mark). Total: 4 marks.

---

**Q7.** Describe the evidence obligations that must be satisfied when a `TreatyInstrument` is adopted, and name two regulatory anchors relevant to the treaty process.

*LO assessed:* LO-GOV-ORI-05. *Handbook section:* §13, §6.5.

*Model answer:* The treaty must be ratified by `BoardQuorum` (1 mark). The ratification is recorded in the `RatificationLedger` (1 mark). The `TreatyInstrument` record is anchored on KoreChain (1 mark). A `RegulatoryCorrespondence` record notifies applicable authorities (1 mark). Two relevant regulatory anchors: UN Convention against Corruption Article 44 (international cooperation) and OECD Principles of Corporate Governance Principle I. Total: 6 marks.

---

**Q8.** A `SovereignResolution` passed three months ago superseded a prior resolution. The prior resolution's `PolicyLedger` entries are still showing `state_code=1`. Explain the governance failure and the remediation steps.

*LO assessed:* LO-GOV-ORI-03. *Handbook section:* §5.2.3, §5.3.4.

*Model answer:* The prior `PolicyLedger` entries should have been updated to `state_code=3` (SUPERSEDED) when the superseding resolution was adopted (2 marks). Their continued `state_code=1` status means they are being treated as current, which may lead to the wrong policy being applied (2 marks). Remediation: update all affected entries to `state_code=3` with a `superseded_by` pointer; anchor the updates; notify the Compliance Officer; review for any corridor operations that applied the superseded policy (2 marks). Total: 6 marks.

*End of specimen examination questions.*


## 24. Governance Family Competency Progression

### 24.1 Orientation tier competency profile

The Orientation tier (`KN-RF-GOV`) establishes the baseline competency for all governance family personnel. At this tier, a candidate is expected to:

1. Understand and articulate all seven sovereign pillars.
2. Know the three anchor modules and their subsystems by name and by function.
3. Understand all seven governance instruments and their evidence requirements.
4. Understand the regulatory anchors and map them to specific governance instruments.
5. Identify failure modes and initiate correct escalation paths.
6. Read and interpret governance corridor records, including confirming sovereign evidence status.
7. Verify quorum calculations for all three resolution tiers.
8. Explain the Bond of Honour continuous obligation doctrine.
9. Navigate the appeal and Bond Court procedure.
10. Satisfy annual re-attestation and biennial renewal requirements.

A candidate at Orientation tier may not: authorise a `GovernanceMandate`; chair a `BoardQuorum`; sign a `TreatyInstrument`; or commission an `AuditCommission`. These acts are reserved for credential tiers above Orientation.

### 24.2 Practitioner tier preview

The Practitioner tier (`KN-RF-GOV-PRAC`) builds on Orientation by adding:

1. Active participation in `BoardQuorum` sessions as a quorate principal.
2. Drafting and proposing `SovereignResolution` instruments.
3. Maintaining the `PolicyLedger` as Governance Secretary.
4. Managing the `ComplianceRegister` as Compliance Officer.
5. Preparing and filing `RegulatoryCorrespondence`.
6. Contributing evidence to an `AuditCommission`.

### 24.3 Lead tier preview

The Lead Governance Officer tier (`KN-RF-GOV-LEAD`) builds on Practitioner by adding:

1. Issuance authority for `GovernanceMandate` instruments.
2. Chairing `BoardQuorum` sessions.
3. Signing `TreatyInstrument` instruments on behalf of the Kore Nation.
4. Commissioning and directing `AuditCommission` investigations.
5. Supervising Bond of Honour investigation processes.
6. Engaging with regulatory authorities as primary correspondent.


## 25. Candidate Obligations Under Bond of Honour

Candidates enrolled in this programme are not yet under the full governance `BondOfHonour`, but they are subject to the following obligations from the date of enrolment:

1. **Confidentiality:** All production doctrine, API references, and corridor data encountered during the programme are sovereign information. Candidates must not disclose this information outside the programme boundary.
2. **Integrity:** All assessment artefacts submitted by a candidate must be the candidate's own work. Any submission found to contain plagiarised, fabricated, or AI-generated content that the candidate presents as their own is grounds for disqualification.
3. **Evidence handling:** Candidates who handle live corridor artefacts during lab exercises must treat them with the same care as live sovereign evidence. Artefacts must not be modified, exported, or retained after the lab session.
4. **Escalation:** Where a candidate identifies a governance breach during a lab exercise or case study that they believe may be a live system issue, they must escalate to the faculty supervisor immediately.
5. **Accuracy:** Candidates must not provide inaccurate information in viva sessions or written assessments regarding the operation of governance corridors. This obligation is strict: negligent inaccuracy is treated the same as deliberate misrepresentation at the assessment stage.

These obligations are acknowledged by the candidate at enrolment. Breach of any obligation is recorded in the candidate's enrolment file and reported to the Board of Examiners, who may recommend disqualification and referral to the Sovereign Auditor if the breach involves live system access or doctrine disclosure.

*End of candidate obligations section.*

---

*End of student handbook. Document reference: KN-CM-RF-GOV-ORI-001, Revision 1.*


## 26. Regulatory Anchor Quick-Reference

The following quick-reference table consolidates the five regulatory anchors and their most directly relevant governance instruments. Candidates should be able to complete this table from memory in the examination.

| Regulatory anchor | Year / edition | Governance instrument (primary) | Key obligation | Candidate obligation |
|---|---|---|---|---|
| OECD Principles of Corporate Governance | G20/OECD 2023 | GovernanceMandate, BoardQuorum | Formally constituted governance with clear board responsibility | Name 6 principles; map each to a governance instrument |
| Basel Committee — Corporate governance principles for banks | 2015 (supplemented) | GovernanceMandate, PolicyLedger, EthicsCommitteeManifest | Board overall responsibility; qualification standards for governors | Name 5 applicable principles; map each |
| ISO 37001 — Anti-bribery management | ISO 2016 | ComplianceRegister, PolicyLedger, BondOfHonour | Top management commitment; documented procedures; competence | Cite clause 5.1, 7.2, 8.4 by memory |
| ISO 37301 — Compliance management systems | ISO 2021 | ComplianceRegister, RegulatoryCorrespondence, PolicyLedger | Identify compliance obligations; documented controls; non-conformance | Cite clause 6.1, 7.4, 8.1, 10.1 by memory |
| UN Convention against Corruption | UN 2003 | BondOfHonour, TreatyInstrument, PublicRecordBundle | Preventive anti-corruption policies; civil society participation | Cite Articles 5, 8, 13, 44 by memory |


## 27. Bond of Honour — Conduct Standards for Governance Personnel

The conduct standards set out in this section are mandatory from the first day of corridor work. They are not aspirational.

1. Every governance API call must carry a valid LICK signature. A call without a valid signature is not an oversight; it is a conduct failure.
2. No governance act may be performed outside the scope of the current `GovernanceMandate`. If scope is unclear, the correct act is to stop, seek clarification, and document the query in the governance working log.
3. No vote may be cast in a `GovernanceBallot` without the voter being physically or cryptographically present at the session. Proxy voting without explicit mandate provision is void.
4. No governance record may be altered after its `anchor_tx_id` is populated. If an error is discovered post-anchoring, the correct procedure is a corrective record with a `corrects_ref` pointer, not alteration of the original.
5. All `ComplianceRegister` entries must reflect the actual status of the obligation. Marking an obligation COMPLIANT when the evidence is absent is a conduct failure of the highest severity.
6. Every `RegulatoryCorrespondence` record must be accurate. A correspondent who sends inaccurate information to a regulatory authority under mandate authority is personally accountable under the Bond of Honour.
7. `AuditCommission` findings must be reported honestly. A governance principal who withholds material information from an audit commission is in breach of bond.
8. Governance personnel must not interfere with Sentinel cases. Opening, closing, or modifying a Sentinel case without proper authority is a conduct failure.
9. All governance working documents — drafts, notes, correspondence — must be retained in the designated secure storage area and must not be held solely on personal devices.
10. Governance personnel encountering a systemic failure (e.g., KoreChain compaction outage, SLO exceedance pattern) must escalate to the Sovereign Auditor within one hour regardless of the operational hour. There is no out-of-hours exception to this obligation.

*End of student handbook content.*


## 28. References

- OECD Principles of Corporate Governance, G20/OECD, 2023.
- Basel Committee on Banking Supervision, Corporate governance principles for banks, July 2015.
- ISO 37001:2016 — Anti-bribery management systems — Requirements with guidance for use.
- ISO 37301:2021 — Compliance management systems — Requirements with guidance for use.
- United Nations Convention against Corruption, UNODC, adopted 2003, entry into force 2005.
- KoreNation Sovereign Operating Doctrine, internal reference KN-SOD-001, current edition.
- KoreID Identity Plane Specification, internal reference KN-IPS-001, current edition.
- Sentinel Enforcement Specification, internal reference KN-SES-001, current edition.
- KoreChain Distributed Ledger Protocol, internal reference KN-DLP-001, current edition.
- LICK Signature Specification, internal reference KN-LSS-001, current edition.
- KN-RF-GOV Credential Standard, reference KN-CM-RF-GOV-ORI-001, current edition.

