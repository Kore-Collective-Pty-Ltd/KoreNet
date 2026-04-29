$base = 'C:\Code\KoreNet\KoreNet\docs\whitepapers\courses\role-family\governance\orientation'

# --- 02 handbook ---
$f02 = Join-Path $base '02-handbook.md'
$c02 = @'
# Role Family — Governance Family — Orientation (KN-RF-GOV) — Handbook

## 1. Abstract

This handbook provides the foundational doctrinal and operational reference for candidates undertaking the Orientation credential in the Governance role family (`KN-RF-GOV`, reference `KN-CM-RF-GOV-ORI-001`). It covers all 15 named governance concepts, the three named subsystems, all seven sovereign pillars, and the five regulatory anchors to which the corridor's governance practice is aligned. Candidates are expected to read this handbook in full before participating in the laboratory exercises in `03-lab-runbook.md`. The handbook is also the primary study reference for the mock examination in `04-mock-exam.md`.

The credential `KN-RF-GOV` at the Orientation tier confirms that the holder understands the doctrinal foundations of KoreNation (governance fabric), KoreID (governance plane), and Sentinel (enforcement lane) as they apply to the governance role family. It does not confer the entitlement to author sovereign doctrine or convene a Bond Court; those entitlements are conferred at the Senior tier and above. The Orientation tier grants read access to live corridor records and write access to training namespace records under faculty supervision.

All governance acts performed under this credential are attributable to the holder under the Bond of Honour discipline. The Bond of Honour is absolute. Once issued, it binds the holder for the duration of their engagement with the corridor, and all records created under the bond are retained for seven years from their creation date. The Bond of Honour is LICK HMAC-SHA256 signed and RSA-4096 envelope signed. These signatures are posted to KoreChain within 90 seconds of issuance; an anchor failure constitutes a sovereign integrity incident requiring immediate escalation.

The five regulatory anchors framing this credential are: OECD Principles of Corporate Governance; Basel Committee — Corporate governance principles for banks; ISO 37001 (Anti-bribery management); ISO 37301 (Compliance management); and the UN Convention against Corruption. Each anchor imposes specific obligations on governance principals; this handbook identifies those obligations per concept throughout Section 4 and consolidates them in Section 5.

## 2. Sovereign Pillars

The following seven sovereign pillars define the scope of the Governance role family's practice. All 15 named concepts, all laboratory exercises, and all assessment questions are anchored to one or more of these pillars.

1. Sovereign doctrine authoring and ratification.
2. Bond of Honour issuance, retention, and revocation.
3. Quorum maths for sovereign approvals.
4. Appeals and Bond Court procedure.
5. Treaty making with external sovereign partners.
6. Governance transparency and public ledger posture.
7. Role conduct remains attributable under Bond of Honour discipline.

## 3. Doctrinal Context

The KoreNation sovereign governance framework is not an administrative convention; it is a doctrinal architecture grounded in the principle that every act of governance must be visible, verifiable, attributable, and retained. The three subsystems — KoreNation (governance fabric), KoreID (governance plane), and Sentinel (enforcement lane) — each serve a distinct layer of that architecture. KoreNation holds the instruments. KoreID manages the entitlements and disclosures. Sentinel enforces the rules.

### 3.1 Purpose of the Handbook

The handbook is the canonical study reference for the Orientation tier. It is authored by the Academy Governance Lead and ratified by the governance quorum. The ratification record is maintained in the `RatificationLedger`. Any amendment to the handbook must be submitted as a `DoctrineEnvelope` and ratified by a CONSTITUTIONAL quorum before it takes effect. Candidates who receive an amended version mid-programme will be notified; the prior version remains available in the archive.

The handbook does not substitute for the sovereign doctrine itself, which is maintained in the `DoctrineEnvelope` archive within KoreNation (governance fabric). Where the handbook and the live `DoctrineEnvelope` archive differ, the archive is authoritative. Candidates are expected to be able to access the archive using the corridor's governance API as demonstrated in the laboratory exercises. The handbook provides the conceptual framework; the archive provides the current operative doctrine.

### 3.2 The Governance Role Family Track

The Governance role family is responsible for the operation of the sovereign governance layer of the corridor. It is distinct from the operational, technical, and compliance role families. A Governance family principal may not simultaneously hold an Operational family `RoleClaim` in the same corridor without explicit Sovereign Auditor authorisation. This separation of duties is a direct requirement of the Basel Committee — Corporate governance principles for banks, which mandates independence of the governance oversight function from the activities being governed.

At the Orientation tier, a candidate's role is observational and analytical: read live corridor records, understand the governance cycle, submit and review artefacts in the training namespace, and demonstrate knowledge through assessment. The practical entitlements are scoped to the training namespace. Production namespace writes require a Senior tier credential at minimum. Orientation holders may participate in Bond Court proceedings as junior members of the panel: observing and documenting proceedings, not deciding verdicts.

The Governance role family operates across a 10-week structured programme that maps against the seven sovereign pillars, with additional weeks for synthesis and assessment. Each week introduces new concepts and builds on prior material. The evidence bundles submitted during the programme become part of the candidate's governance record and are retained for seven years. This is not an incidental retention policy; it is a sovereign requirement grounded in ISO 37001, ISO 37301, and the Basel Committee's audit trail requirements.

### 3.3 Named Concept Overview

The following 15 named concepts are the conceptual units of the credential. Each concept is associated with one primary subsystem. The deep-dives in Section 4 cover each concept with data model, API example, LICK signing, and failure analysis.

| Concept | Primary Subsystem | Sovereign Pillar Alignment |
|---|---|---|
| `RoleClaim (GOV)` | KoreID (governance plane) | Pillar 7: Role conduct attributable |
| `DoctrineEnvelope` | KoreNation (governance fabric) | Pillar 1: Sovereign doctrine authoring |
| `SovereignQuorum` | Sentinel (enforcement lane) | Pillar 3: Quorum maths |
| `BondOfHonour` | KoreNation (governance fabric) | Pillar 2: Bond issuance and revocation |
| `AppealDossier` | KoreID (governance plane) | Pillar 4: Appeals and Bond Court |
| `RatificationLedger` | KoreID (governance plane) | Pillar 1: Sovereign doctrine authoring |
| `TreatyInstrument` | KoreNation (governance fabric) | Pillar 5: Treaty making |
| `GovernanceBallot` | KoreNation (governance fabric) | Pillar 3: Quorum maths |
| `RevocationDecree` | Sentinel (enforcement lane) | Pillar 2: Bond revocation |
| `ConsentOfTheGoverned` | KoreNation (governance fabric) | Pillar 6: Governance transparency |
| `GovernanceTransparencyReport` | KoreID (governance plane) | Pillar 6: Governance transparency |
| `EthicsCommitteeManifest` | Sentinel (enforcement lane) | Pillar 6: Governance transparency |
| `SanctionedActionsLedger` | KoreNation (governance fabric) | Pillar 1: Sovereign doctrine authoring |
| `PublicRecordBundle` | KoreID (governance plane) | Pillar 6: Governance transparency |
| `SovereignJudgement` | Sentinel (enforcement lane) | Pillar 4: Bond Court procedure |

### 3.4 Regulatory Posture Overview

The governance framework aligns with five external regulatory anchors. Alignment means that the corridor's sovereign doctrine is structured to satisfy the obligations each anchor imposes, and that audit artefacts produced by the corridor can be presented to an external auditor as evidence of compliance. The five anchors are: OECD Principles of Corporate Governance; Basel Committee — Corporate governance principles for banks; ISO 37001 (Anti-bribery management); ISO 37301 (Compliance management); and the UN Convention against Corruption.

No single anchor governs the entire governance framework. Different pillars draw primarily on different anchors. The failure-mode matrix in Section 7 maps each concept to its primary anchor. An Orientation tier candidate is not expected to be a subject-matter expert in any of the five anchors, but must be able to identify which anchor is engaged by a given governance act and cite it correctly in an evidence bundle.

## 4. Module Deep-Dives

This section provides detailed coverage of each named subsystem and all 15 concepts. For each concept, the following elements are provided: definition; sovereign pillar alignment; subsystem role; data model; API example; LICK signing procedure; compliance obligations table; failure mode; and recovery path.

---

### 4.1 KoreNation (governance fabric)

KoreNation is the governance fabric of the corridor. It holds the authoritative records of doctrinal instruments, bonds of honour, sanction ledger entries, treaty instruments, ballot records, consent records, and the sanctioned actions ledger. KoreNation is the ledger of record for sovereign governance. All governance acts that create or modify a governance instrument pass through KoreNation. KoreNation is append-only for all ratified instruments; a ratified record is superseded by a new version, not overwritten.

#### 4.1.1 Purpose and Charter

KoreNation's charter is to provide an immutable, verifiable, and auditable governance record. It is not a transactional system; it records the sovereign instruments that authorise or constrain all other corridor activity. Without a valid `DoctrineEnvelope` or `SanctionedActionsLedger` entry, an operational act has no sovereign authority. KoreNation is the source of that authority.

The governance fabric operates in append-only mode. A `DoctrineEnvelope` at version 2 does not delete version 1; both are retained. The audit trail is permanent. This permanence is required by ISO 37001 for accountability controls, by the Basel Committee for governance audit trail integrity, and by the UN Convention against Corruption for document integrity. The retention obligation is seven years from the creation date of each record.

KoreNation exposes its records through the governance corridor API. All read operations require a valid `RoleClaim (GOV)`. Write operations in the production namespace require Senior tier or above. Training namespace write access is available at Orientation tier under faculty supervision.

#### 4.1.2 KoreNation API Surfaces

| Endpoint | Method | Description | Minimum Tier |
|---|---|---|---|
| `/v1/governance/doctrine-envelopes` | GET | List DoctrineEnvelopes | Orientation |
| `/v1/governance/doctrine-envelopes/{id}` | GET | Retrieve a single DoctrineEnvelope | Orientation |
| `/v1/governance/doctrine-envelopes` | POST | Submit DoctrineEnvelope (training only at Orientation) | Orientation |
| `/v1/governance/bonds-of-honour` | GET | List BondsOfHonour | Orientation |
| `/v1/governance/bonds-of-honour/{id}` | GET | Single BondOfHonour | Orientation |
| `/v1/governance/governance-ballots` | GET | List GovernanceBallots | Orientation |
| `/v1/governance/governance-ballots/{id}` | GET | Single GovernanceBallot | Orientation |
| `/v1/governance/treaty-instruments` | GET | List TreatyInstruments | Orientation |
| `/v1/governance/sanctioned-actions` | GET | Query SanctionedActionsLedger | Orientation |
| `/v1/governance/consent-records` | GET | List ConsentOfTheGoverned records | Orientation |

---

#### 4.1.3 DoctrineEnvelope

The `DoctrineEnvelope` is the primary unit of sovereign doctrine. It encapsulates a ratified governance policy: the policy text, the ratifying quorum record, the LICK HMAC-SHA256 MAC, and the RSA-4096 envelope signature. A `DoctrineEnvelope` at `state_code=2` (RATIFIED) is a binding doctrinal instrument. All corridor operations that require sovereign authority must cite a ratified `DoctrineEnvelope` as their authorising reference.

The `DoctrineEnvelope` lifecycle begins with a DRAFT submitted by a Governance family principal. The DRAFT is reviewed and annotated by peers. It is then submitted to a `GovernanceBallot` for ratification — the ballot category is CONSTITUTIONAL unless the corridor's doctrine specifies otherwise. On achieving quorum, the envelope transitions to `state_code=2` (RATIFIED). The `RatificationLedger` receives a new entry at this point. The envelope is then signed with LICK HMAC-SHA256 and RSA-4096, and the anchor is posted to KoreChain within 90 seconds.

A `DoctrineEnvelope` cannot be altered after ratification. Policy changes require a new version submitted as a new envelope. The `supersedes_ref` field on the new envelope records the prior version it supersedes. Both versions are retained in the archive for seven years.

**Sovereign Pillar Alignment.** The `DoctrineEnvelope` is the primary instrument of Pillar 1 (Sovereign doctrine authoring and ratification). It also engages Pillar 6 (Governance transparency) because ratified envelopes are included in the `GovernanceTransparencyReport` and the `PublicRecordBundle`.

**Subsystem role.** KoreNation (governance fabric) is the authoritative persistence layer. KoreID reads envelope references for claim context and ratification ledger entries. Sentinel monitors for envelopes referenced by corridor operations that have transitioned to DEPRECATED.

**Data Model.**

| Field | Type | Description |
|---|---|---|
| `doctrine_envelope_id` | UUID | Unique identifier for the envelope |
| `corridor_ref` | UUID | Corridor that authored the envelope |
| `title` | string | Short title of the policy |
| `body` | string | Full policy text |
| `version` | integer | Version counter, starting at 1 |
| `authored_by` | UUID | Persona ref of the authoring principal |
| `authored_at` | ISO 8601 datetime | Timestamp of creation |
| `state_code` | integer | 0=DRAFT, 1=SUBMITTED, 2=RATIFIED, 3=DEPRECATED |
| `quorum_ballot_ref` | UUID | Ref to the ratifying GovernanceBallot |
| `supersedes_ref` | UUID or null | Ref to the prior envelope version, if any |
| `lick_mac` | hex string | HMAC-SHA256 MAC of the canonical payload |
| `rsa_envelope_sig` | base64 | RSA-4096 signature of the canonical payload |
| `anchor_tx_id` | UUID or null | KoreChain transaction ID; null while anchor pending |
| `anchor_pending` | boolean | True until KoreChain confirmation received |
| `retained_until` | ISO 8601 date | Retention expiry: 7 years from authored_at |

**API Example.**

```json
GET /v1/governance/doctrine-envelopes/de-abc-001
{
  "doctrine_envelope_id": "de-abc-001",
  "corridor_ref": "corridor-abc",
  "title": "Anti-Bribery Policy v2",
  "state_code": 2,
  "version": 2,
  "supersedes_ref": "de-abc-000",
  "quorum_ballot_ref": "ballot-const-001",
  "anchor_tx_id": "tx-korechain-001",
  "anchor_pending": false,
  "retained_until": "2032-03-15"
}
```

**LICK Signing.** Before posting to KoreChain, the corridor signs the payload with LICK HMAC-SHA256 using the corridor's shared secret key, producing `lick_mac`. The corridor's private key is then used to produce the RSA-4096 `rsa_envelope_sig`. Verification: (1) recompute `hmac-sha256(payload_body, shared_key)` and compare to `lick_mac`; (2) verify `rsa_envelope_sig` against the corridor's public key. A mismatch on either is a sovereign integrity incident.

**Compliance Obligations.**

| Regulatory Anchor | Obligation |
|---|---|
| Basel Committee | Governance decisions must carry a complete, tamper-evident audit trail |
| ISO 37001 | Anti-bribery policy changes must be documented, controlled, and retained |
| ISO 37301 | Systematic policy records are required for compliance monitoring |
| OECD Principles | Members must be informed of all material policy changes |
| UN Convention | Document integrity requires tamper-evident storage and an unbroken audit chain |

**Failure Mode.** A `DoctrineEnvelope` with `anchor_pending=true` for more than 90 seconds indicates a KoreChain connectivity failure. An operation citing the unanchored envelope as its authorising reference is evidentially incomplete.

**Recovery Path.** Escalate the anchor failure to the Governance Lead and the KoreNet infrastructure team. Create a risk register entry for each operation citing the unanchored envelope. Do not authorise additional operations under the unanchored envelope until anchor is confirmed. On confirmation, reconcile all pending operations against the new `anchor_tx_id`.

---

#### 4.1.4 BondOfHonour

The `BondOfHonour` is the sovereign accountability instrument that binds the signing principal to the corridor's governance obligations — truthfulness, non-interference, due process, and adherence to sovereign doctrine — for the duration of their engagement with the corridor. The Bond is absolute. It cannot be suspended or modified. It can only be revoked through a Bond Court proceeding that issues a `RevocationDecree` citing a `SovereignJudgement`. A revoked Bond is retained permanently; revocation does not erase the bond's history.

The bond is issued at the start of the engagement. It is countersigned by a faculty member or Governance Lead. The bond's `issued_at` timestamp is fixed permanently; the bond does not expire by time. The bond lapses only through three events: death of the principal, revocation by Bond Court, or explicit dissolution of the corridor by sovereign decree.

The seven-year retention obligation means the bond record — including its KoreChain anchor — must be preserved until `retained_until`. This is not negotiable. A governance corridor that cannot produce a seven-year-old bond record on demand has failed its retention obligation under all five regulatory anchors.

**Sovereign Pillar Alignment.** The `BondOfHonour` is the primary instrument of Pillar 2 (Bond of Honour issuance, retention, and revocation) and Pillar 7 (Role conduct remains attributable under Bond of Honour discipline).

**Subsystem role.** KoreNation (governance fabric) holds the `BondOfHonour` record. Sentinel monitors for bond violations. KoreID links the `RoleClaim (GOV)` to the bond, making the bond the doctrinal basis for the claim's accountability scope.

**Data Model.**

| Field | Type | Description |
|---|---|---|
| `bond_of_honour_id` | UUID | Unique identifier |
| `persona_ref` | UUID | Persona of the bond holder |
| `corridor_ref` | UUID | Corridor under which the bond is issued |
| `issued_at` | ISO 8601 datetime | Immutable issuance timestamp |
| `valid_until` | null | Always null — the bond does not expire by time |
| `countersignatory_ref` | UUID | Persona of the countersigning authority |
| `state_code` | integer | 0=PENDING, 1=ACTIVE, 2=REVOKED |
| `revocation_decree_ref` | UUID or null | Ref to RevocationDecree if revoked; null otherwise |
| `lick_mac` | hex string | HMAC-SHA256 MAC of the canonical payload |
| `rsa_envelope_sig` | base64 | RSA-4096 signature by the countersignatory |
| `anchor_tx_id` | UUID or null | KoreChain transaction ID |
| `anchor_pending` | boolean | True if anchor not yet confirmed |
| `retained_until` | ISO 8601 date | 7 years from issued_at |

**API Example.**

```json
GET /v1/governance/bonds-of-honour/boh-gv-001
{
  "bond_of_honour_id": "boh-gv-001",
  "persona_ref": "persona-gv-001",
  "corridor_ref": "corridor-abc",
  "issued_at": "2025-01-15T09:00:00Z",
  "valid_until": null,
  "countersignatory_ref": "persona-faculty-01",
  "state_code": 1,
  "revocation_decree_ref": null,
  "anchor_tx_id": "tx-korechain-002",
  "anchor_pending": false,
  "retained_until": "2032-01-15"
}
```

**LICK Signing.** The bond payload (persona_ref, corridor_ref, issued_at, countersignatory_ref) is LICK HMAC-SHA256 signed using the shared corridor key. The countersignatory additionally applies their personal RSA-4096 envelope signature. A bond without both signatures is not sovereign-grade and must not be accepted as a valid accountability instrument.

**Compliance Obligations.**

| Regulatory Anchor | Obligation |
|---|---|
| ISO 37001 | Personal accountability control — each bond is a formal anti-bribery commitment |
| ISO 37301 | Compliance management requires documented personal obligations |
| OECD Principles | Equitable treatment requires all principals to be held to the same standard |
| Basel Committee | Governance accountability requires documented personal commitments for all officers |
| UN Convention | Anti-corruption requires verifiable individual accountability instruments |

**Failure Mode.** A `BondOfHonour` at `anchor_pending=true` after 90 seconds means the bond exists in the persistence layer but is not independently verifiable on KoreChain. The principal remains bound in doctrine, but the bond cannot be presented as independently verifiable evidence in a Bond Court proceeding until anchor is confirmed.

**Recovery Path.** Escalate anchor failure to the infrastructure team. Suspend any Bond Court proceedings that depend on this bond until anchor is confirmed. Do not revoke or reissue the bond; it is already issued and the `issued_at` timestamp is immutable.

---

#### 4.1.5 TreatyInstrument

The `TreatyInstrument` governs the formal relationship between the corridor and an external sovereign partner. It defines the scope of cooperation, the data-sharing obligations, the mutual accountability standards, and the lapse conditions. It must be ratified by a CONSTITUTIONAL `GovernanceBallot` within the corridor and countersigned by the external partner before it enters `state_code=1` (ACTIVE). Without counterpart signature, the instrument remains in `state_code=0` (DRAFT).

The treaty lapses if the counterparty fails to renew their countersignature within the window specified in the instrument (default: 30 days before `lapses_at`). Lapse transitions the instrument to `state_code=2` (LAPSED). A VOID state (`state_code=3`) is reserved for instruments cancelled by sovereign decree. A lapsed treaty cannot be reactivated; a new `TreatyInstrument` must be submitted.

Operations that cite a lapsed treaty as their authorising instrument are in a legally ambiguous state and must be reviewed immediately by the Governance Lead. The `SanctionedActionsLedger` query is the mechanism for identifying affected operations.

**Sovereign Pillar Alignment.** The `TreatyInstrument` is the primary instrument of Pillar 5 (Treaty making with external sovereign partners). Lapsed or voided treaties must be disclosed in the `GovernanceTransparencyReport`, engaging Pillar 6.

**Subsystem role.** KoreNation holds the `TreatyInstrument`. KoreID publishes treaty references in the `PublicRecordBundle`. Sentinel monitors treaty lapse dates and raises `CASE_OPEN` when a treaty lapses without a corresponding `GovernanceTransparencyReport` disclosure.

**Data Model.**

| Field | Type | Description |
|---|---|---|
| `treaty_instrument_id` | UUID | Unique identifier |
| `corridor_ref` | UUID | Originating corridor |
| `counterparty_corridor_ref` | UUID | External partner corridor identifier |
| `title` | string | Treaty title |
| `scope_description` | string | Scope of cooperation |
| `effective_at` | ISO 8601 date | Date the treaty enters effect |
| `lapses_at` | ISO 8601 date | Date after which renewal is required |
| `state_code` | integer | 0=DRAFT, 1=ACTIVE, 2=LAPSED, 3=VOID |
| `ratification_ballot_ref` | UUID | Internal ratifying GovernanceBallot |
| `counterparty_sig` | base64 | RSA-4096 signature from the counterparty |
| `lick_mac` | hex string | HMAC-SHA256 MAC |
| `rsa_envelope_sig` | base64 | Originating corridor RSA-4096 signature |
| `anchor_tx_id` | UUID | KoreChain transaction ID |
| `retained_until` | ISO 8601 date | 7 years from effective_at |

**API Example.**

```json
GET /v1/governance/treaty-instruments/treaty-001
{
  "treaty_instrument_id": "treaty-001",
  "corridor_ref": "corridor-abc",
  "counterparty_corridor_ref": "corridor-ext-007",
  "state_code": 1,
  "effective_at": "2024-06-01",
  "lapses_at": "2025-06-01",
  "counterparty_sig": "BASE64SIGNATUREHERE==",
  "anchor_tx_id": "tx-korechain-003"
}
```

**LICK Signing.** The treaty payload is LICK HMAC-SHA256 signed by the originating corridor. The counterparty corridor applies their own RSA-4096 signature. Both signatures are verified by Sentinel on every treaty status query. A counterparty signature that fails RSA-4096 verification means the treaty was not properly executed by the counterparty.

**Compliance Obligations.**

| Regulatory Anchor | Obligation |
|---|---|
| UN Convention | Treaty instruments must be properly executed, retained, and their status disclosed |
| OECD Principles | Members must be informed of treaty scope, status, and any lapse |
| ISO 37301 | Compliance monitoring must include treaty lapse date tracking |
| Basel Committee | Risk controls require awareness of treaty-dependent operation status |
| ISO 37001 | Treaty partners must meet equivalent anti-bribery standards |

**Failure Mode.** A treaty in `state_code=2` (LAPSED) means any corridor operation that relied on treaty authority is now without sovereign authorisation. This is a compliance finding under ISO 37301 and a disclosure obligation under OECD Principles.

**Recovery Path.** Identify all `SanctionedActionsLedger` entries citing the lapsed treaty. Review each with the Governance Lead. Prepare a transparency disclosure for the `GovernanceTransparencyReport`. Initiate a new `TreatyInstrument` negotiation with the external partner if the cooperation is to continue.

---

#### 4.1.6 GovernanceBallot

The `GovernanceBallot` is the mechanism by which the sovereign governance body formally resolves matters requiring collective approval. It is a sovereign instrument that captures the precise eligible membership count, the quorum threshold, the vote sequence, and the closure reason. A ballot closed below quorum is VOID; it has no sovereign effect. A ballot with vote signatures that fail LICK verification is treated as having those votes excluded; if the remaining valid votes fall below threshold, the ballot is retroactively VOID.

Ballot categories and thresholds are: STANDARD (>50% of eligible, round up); CONSTITUTIONAL (≥67% of eligible, round up); EMERGENCY (≥75% of eligible, round up); BOND_COURT (100% of eligible panel members). The quorum computation must round up. A threshold of 8.71 requires a quorum of 9, not 8. An incorrectly set `quorum_required` field in the ballot record is a SovereignQuorum configuration error.

**Sovereign Pillar Alignment.** The `GovernanceBallot` is the primary instrument of Pillar 3 (Quorum maths for sovereign approvals). It also supports Pillar 1 as the ratifying vote for `DoctrineEnvelope` records.

**Subsystem role.** KoreNation (governance fabric) holds the `GovernanceBallot`. Sentinel validates quorum computations at ballot closure. KoreID's `RatificationLedger` is updated when a CONSTITUTIONAL ballot closes with quorum met.

**Data Model.**

| Field | Type | Description |
|---|---|---|
| `governance_ballot_id` | UUID | Unique identifier |
| `corridor_ref` | UUID | Corridor conducting the ballot |
| `ballot_category` | string | STANDARD, CONSTITUTIONAL, EMERGENCY, BOND_COURT |
| `purpose_ref` | UUID | DoctrineEnvelope or other instrument being ratified |
| `eligible_member_count` | integer | Eligible voters at ballot open |
| `quorum_required` | integer | Computed: ceil(eligible × threshold) |
| `yes_votes` | integer | Count of yes votes |
| `no_votes` | integer | Count of no votes |
| `abstain_votes` | integer | Count of abstentions |
| `state_code` | integer | 0=OPEN, 1=CLOSED, 2=VOID |
| `close_reason` | string | QUORUM_MET, QUORUM_FAILED, TIME_EXPIRED, VOID_SIGNATURE |
| `opened_at` | ISO 8601 datetime | Ballot open timestamp |
| `closed_at` | ISO 8601 datetime | Ballot close timestamp |
| `lick_mac` | hex string | HMAC-SHA256 MAC of the final ballot state |
| `anchor_tx_id` | UUID | KoreChain transaction ID |

**API Example.**

```json
GET /v1/governance/governance-ballots/ballot-const-001
{
  "governance_ballot_id": "ballot-const-001",
  "ballot_category": "CONSTITUTIONAL",
  "eligible_member_count": 13,
  "quorum_required": 9,
  "yes_votes": 10,
  "state_code": 1,
  "close_reason": "QUORUM_MET",
  "anchor_tx_id": "tx-korechain-004"
}
```

**LICK Signing.** Each vote cast in the ballot carries the voter's individual LICK HMAC-SHA256 MAC. The ballot closure record carries an aggregate LICK MAC of the final state. Sentinel verifies all individual vote MACs before accepting the ballot closure. Any vote with an invalid MAC is excluded from the count.

**Compliance Obligations.**

| Regulatory Anchor | Obligation |
|---|---|
| OECD Principles | Equitable member participation requires correct quorum computation |
| Basel Committee | Board decisions must carry complete voting records |
| ISO 37301 | Systematic voting records are required for compliance monitoring |
| UN Convention | Legitimate governance decisions require verifiable records |
| ISO 37001 | Anti-bribery controls include ensuring votes are genuine and not coerced |

**Failure Mode.** A ballot closed at a quorum below the correct threshold is VOID. The sovereign action it was intended to ratify has no doctrinal authority. If the VOID is discovered after the instrument has been put into operation, the operation must be suspended.

**Recovery Path.** Void the affected instrument in the `DoctrineEnvelope` archive. Open a new ballot with the correct threshold. Notify affected principals via the `GovernanceTransparencyReport` feed. Create a risk register entry.

---

#### 4.1.7 ConsentOfTheGoverned

The `ConsentOfTheGoverned` record captures the broader sovereign membership's assent to a governance decision. Where a `GovernanceBallot` records the governing body's formal vote, the `ConsentOfTheGoverned` records the participation rate of the wider membership in consultation. It is used primarily for constitutional-level decisions that affect the membership at large.

The record carries a `participation_pct` field and a `consent_threshold` field. If `participation_pct >= consent_threshold`, the `threshold_met` field is set to true. The default participation threshold is 50%; corridors may set a higher threshold in their sovereign doctrine. If no threshold is documented in the `DoctrineEnvelope` archive, the default applies.

**Sovereign Pillar Alignment.** The `ConsentOfTheGoverned` primarily serves Pillar 6 (Governance transparency). It also engages Pillar 4 (Appeals and Bond Court) when the subject of an appeal is a decision supported by `ConsentOfTheGoverned`.

**Data Model.**

| Field | Type | Description |
|---|---|---|
| `consent_record_id` | UUID | Unique identifier |
| `corridor_ref` | UUID | Corridor |
| `policy_ref` | UUID | Governance decision being consented to |
| `member_eligible_count` | integer | Total eligible members |
| `participation_count` | integer | Members who responded |
| `participation_pct` | decimal | participation_count divided by member_eligible_count |
| `consent_threshold` | decimal | Required participation rate (default 0.50) |
| `threshold_met` | boolean | True if participation_pct >= consent_threshold |
| `issued_at` | ISO 8601 datetime | Record creation timestamp |
| `lick_mac` | hex string | HMAC-SHA256 MAC |
| `anchor_tx_id` | UUID | KoreChain transaction ID |

**API Example.**

```json
GET /v1/governance/consent-records/consent-001
{
  "consent_record_id": "consent-001",
  "policy_ref": "de-abc-002",
  "member_eligible_count": 250,
  "participation_count": 130,
  "participation_pct": 0.52,
  "consent_threshold": 0.50,
  "threshold_met": true,
  "anchor_tx_id": "tx-korechain-005"
}
```

**Compliance Obligations.**

| Regulatory Anchor | Obligation |
|---|---|
| OECD Principles | Equitable treatment requires that member participation is recorded and thresholded |
| UN Convention | Consent instruments must be verifiable and retained |
| ISO 37301 | Participation records for constitutional decisions are required |
| Basel Committee | Member-affecting decisions require documented participation |
| ISO 37001 | Genuine consent protects against coercive governance |

**Failure Mode.** A governance decision executed on the basis of a `ConsentOfTheGoverned` record where `threshold_met=false` is procedurally irregular and may be challenged in Bond Court.

**Recovery Path.** Suspend the decision pending re-consultation with the membership, or obtain a `SovereignJudgement` determining whether the decision stands despite the participation shortfall.

---

#### 4.1.8 SanctionedActionsLedger

The `SanctionedActionsLedger` is the append-only ledger of all governance-authorised actions in the corridor. Every governance act — policy change, treaty execution, bond issuance, revocation — must produce a `SanctionedActionsLedger` entry. The ledger is monotonically sequenced; `sequence_no` increments by 1 for each entry and must never contain a gap. A sequence gap is a sovereign integrity incident requiring immediate Sovereign Auditor escalation.

Each entry must cite its authorising reference: the `DoctrineEnvelope` or `GovernanceBallot` that authorised the act. An entry without an authorising reference is a phantom entry. The ledger is the primary evidence artefact for regulatory audit under the Basel Committee's governance audit trail requirements.

**Sovereign Pillar Alignment.** Primarily Pillar 1 (Sovereign doctrine authoring and ratification) as the audit record of enacted doctrine. Also serves Pillar 6 (Governance transparency) as the underlying data source for the `GovernanceTransparencyReport`.

**Data Model.**

| Field | Type | Description |
|---|---|---|
| `entry_id` | UUID | Unique entry identifier |
| `sequence_no` | integer | Monotonic sequence number; no gaps permitted |
| `corridor_ref` | UUID | Corridor |
| `action_type` | string | DOCTRINE, BOND, TREATY, BALLOT, REVOCATION |
| `performed_by` | UUID | Persona ref of the acting principal |
| `performed_at` | ISO 8601 datetime | Timestamp of the act |
| `authorising_ref` | UUID | DoctrineEnvelope or GovernanceBallot authorising the act |
| `treaty_ref` | UUID or null | Treaty reference if treaty-dependent |
| `lick_mac` | hex string | HMAC-SHA256 MAC of the entry |
| `anchor_tx_id` | UUID | KoreChain transaction ID |
| `retained_until` | ISO 8601 date | 7 years from performed_at |

**API Example.**

```json
GET /v1/governance/sanctioned-actions?corridor_ref=corridor-abc&limit=3
{
  "entries": [
    {
      "sequence_no": 10441,
      "action_type": "DOCTRINE",
      "performed_by": "persona-gv-002",
      "authorising_ref": "de-abc-007",
      "anchor_tx_id": "tx-korechain-010"
    },
    {
      "sequence_no": 10443,
      "action_type": "BALLOT",
      "performed_by": "persona-gv-003",
      "authorising_ref": "ballot-const-003",
      "anchor_tx_id": "tx-korechain-012"
    }
  ]
}
```

The example above shows a sequence gap between entries 10441 and 10443; entry 10442 is missing. This is a sovereign integrity incident.

**LICK Signing.** Each ledger entry is individually LICK HMAC-SHA256 signed at creation. A batch compaction cycle re-verifies all entries in the 24-hour window and creates a batch MAC over the contiguous sequence range. A gap detected during compaction triggers an immediate `CASE_OPEN` on the Governance Lead.

**Compliance Obligations.**

| Regulatory Anchor | Obligation |
|---|---|
| Basel Committee | Complete audit trail of governance decisions is a core regulatory requirement |
| ISO 37001 | All accountability control actions must be documented in a tamper-evident record |
| ISO 37301 | A complete action record is required for systematic compliance monitoring |
| OECD Principles | Accountability requires every governance act to be traceable to its authorising instrument |
| UN Convention | Document integrity: the ledger must be tamper-evident and gap-free |

**Failure Mode.** A sequence gap in the `SanctionedActionsLedger` means at least one governance act was either not recorded or was deleted. Both outcomes are sovereign integrity incidents.

**Recovery Path.** Escalate immediately to the Sovereign Auditor. Freeze the ledger from further writes until the gap is investigated. Identify the governance acts that occurred in the affected window and reconstruct the missing entry if possible. If reconstruction is not possible, the unrecorded acts are evidentially incomplete.

---

### 4.2 KoreID (governance plane)

KoreID is the governance plane of the corridor. It manages the identity and claim lifecycle for governance principals, maintains the ratification ledger, publishes transparency reports and public record bundles, and processes appeal dossiers. KoreID is the authoritative source for questions about entitlement, ratification record, and public disclosure.

#### 4.2.1 Purpose and Charter

KoreID's charter in the governance context is to maintain the sovereignty of the credential — the assurance that a principal's `RoleClaim (GOV)` is current, properly issued, and correctly scoped. KoreID also provides the public-facing disclosure layer: the `GovernanceTransparencyReport`, the `PublicRecordBundle`, and the `RatificationLedger` subscriber feed.

KoreID is not the enforcement layer. It does not suspend credentials unilaterally; that requires a `RevocationDecree` from Sentinel, which requires a `SovereignJudgement`. KoreID enforces the credential lifecycle at the claim level: expiry, re-attestation, and scope changes.

#### 4.2.2 KoreID API Surfaces

| Endpoint | Method | Description | Minimum Tier |
|---|---|---|---|
| `/v1/identity/role-claims/{persona_ref}` | GET | Get claims for a persona | Orientation |
| `/v1/governance/ratification-ledger` | GET | Query the RatificationLedger | Orientation |
| `/v1/governance/appeal-dossiers` | GET | List AppealDossiers | Orientation |
| `/v1/governance/appeal-dossiers/{id}` | GET | Single AppealDossier | Orientation |
| `/v1/governance/transparency-reports` | GET | List GovernanceTransparencyReports | Orientation |
| `/v1/governance/transparency-reports/{id}` | GET | Single report | Orientation |
| `/v1/governance/public-record-bundles` | GET | List PublicRecordBundles | Orientation |
| `/v1/governance/public-record-bundles/{id}` | GET | Single bundle | Orientation |

---

#### 4.2.3 RoleClaim (GOV)

The `RoleClaim (GOV)` is a KoreID identity claim that marks a principal as a member of the Governance role family. It specifies the tier (Orientation, Practitioner, Senior, Instructor, Sovereign Auditor) and the corridor scope. The claim has an expiry date that aligns with the re-attestation cadence; an expired claim must be renewed before it confers any entitlement. The claim is the gateway control for every governance corridor API endpoint.

A claim in `state_code=0` (ACTIVE) and within its expiry window provides full tier-appropriate access. A claim in `state_code=1` (SUSPENDED) provides read-only access at reduced scope. A claim in `state_code=2` (REVOKED) is fully denied at the gateway.

**Sovereign Pillar Alignment.** The `RoleClaim (GOV)` is the primary expression of Pillar 7 (Role conduct remains attributable under Bond of Honour discipline). It links the principal's identity to their Bond of Honour obligations at every API call.

**Data Model.**

| Field | Type | Description |
|---|---|---|
| `claim_id` | UUID | Unique identifier |
| `persona_ref` | UUID | The holding principal |
| `corridor_ref` | UUID | The corridor scope |
| `role_family` | string | Always "GOV" |
| `tier` | string | ORIENTATION, PRACTITIONER, SENIOR, INSTRUCTOR, SOVEREIGN_AUDITOR |
| `issued_at` | ISO 8601 datetime | Issuance timestamp |
| `expires_at` | ISO 8601 datetime | Expiry aligned to re-attestation cadence |
| `state_code` | integer | 0=ACTIVE, 1=SUSPENDED, 2=REVOKED |
| `issuing_authority_ref` | UUID | Persona of the issuing authority |
| `lick_mac` | hex string | HMAC-SHA256 MAC |
| `rsa_envelope_sig` | base64 | RSA-4096 signature |
| `anchor_tx_id` | UUID | KoreChain transaction ID |

**API Example.**

```json
GET /v1/identity/role-claims/persona-gv-001
{
  "claims": [
    {
      "claim_id": "claim-gov-001",
      "role_family": "GOV",
      "tier": "ORIENTATION",
      "state_code": 0,
      "expires_at": "2026-01-15T09:00:00Z",
      "anchor_tx_id": "tx-korechain-011"
    }
  ]
}
```

**LICK Signing.** The claim payload is LICK HMAC-SHA256 signed by KoreID at issuance. The RSA-4096 envelope signature is applied by the issuing authority's personal key. Both are re-verified at every gateway authentication check.

**Compliance Obligations.**

| Regulatory Anchor | Obligation |
|---|---|
| OECD Principles | Transparent role assignment with documented scope |
| Basel Committee | Documented access controls for governance functions |
| ISO 37001 | Role-based separation of duties is an anti-bribery control |
| ISO 37301 | Systematic access management is a compliance obligation |
| UN Convention | Documented authority creates documented accountability |

**Failure Mode.** An expired `RoleClaim (GOV)` means the principal cannot authenticate to any governance corridor endpoint. Operations attempted with an expired claim are logged in Sentinel as `CASE_OPEN`.

**Recovery Path.** The principal must initiate re-attestation through the Academy Mark Registry. Until re-attestation is complete, the principal has no governance corridor access. Escalate if expiry occurs during a Bond Court proceeding.

---

#### 4.2.4 AppealDossier

The `AppealDossier` is the formal evidentiary package submitted by an appellant who challenges a governance decision. It contains a reference to the challenged decision, an evidence chain, a statement of grounds, and the desired remedy. The Bond Court assesses admissibility before hearing the substantive matter.

An `AppealDossier` with `evidence_refs=[]` is procedurally incomplete. The Bond Court is not required to hear an empty dossier. The submitting principal must supplement the dossier before the Bond Court can be convened. An authority that accepts a dossier with `evidence_refs=[]` at `state_code=1` (ACCEPTED) has made a procedural error.

**Sovereign Pillar Alignment.** The `AppealDossier` is the primary instrument of Pillar 4 (Appeals and Bond Court procedure).

**Data Model.**

| Field | Type | Description |
|---|---|---|
| `appeal_dossier_id` | UUID | Unique identifier |
| `corridor_ref` | UUID | Corridor |
| `appellant_persona_ref` | UUID | Appellant's persona ref |
| `challenged_decision_ref` | UUID | Ref to the challenged instrument |
| `grounds_text` | string | Statement of grounds |
| `evidence_refs` | array of UUID | Evidence artefact references |
| `desired_remedy` | string | Desired outcome |
| `state_code` | integer | 0=DRAFT, 1=ACCEPTED, 2=DISMISSED, 3=UPHELD |
| `submitted_at` | ISO 8601 datetime | Submission timestamp |
| `reviewed_at` | ISO 8601 datetime or null | Review timestamp |
| `reviewer_ref` | UUID or null | Reviewing authority |
| `sovereign_judgement_ref` | UUID or null | Resulting SovereignJudgement |
| `lick_mac` | hex string | HMAC-SHA256 MAC |
| `retained_until` | ISO 8601 date | 7 years from submitted_at |

**Compliance Obligations.**

| Regulatory Anchor | Obligation |
|---|---|
| Basel Committee | Appeal processes must be documented and traceable |
| ISO 37001 | Accountability controls include the right of appeal |
| OECD Principles | Equitable treatment requires accessible, documented appeal processes |
| UN Convention | Due process rights require formal appeal mechanisms |
| ISO 37301 | Compliance management includes tracking and resolving challenges |

**Failure Mode.** An `AppealDossier` accepted with `evidence_refs=[]` cannot be heard by the Bond Court without supplementation.

**Recovery Path.** Advise the appellant of the evidence requirements. Set a supplementation deadline. On failure to supplement, transition to `state_code=2` (DISMISSED) for procedural non-compliance.

---

#### 4.2.5 RatificationLedger

The `RatificationLedger` is the append-only record of all doctrinal ratifications in the corridor. Every `DoctrineEnvelope` that reaches `state_code=2` (RATIFIED) generates a `RatificationLedger` entry. The ledger is monotonically sequenced, like the `SanctionedActionsLedger`. A gap in the sequence is a sovereign integrity incident.

The `RatificationLedger` serves two functions: it is the internal audit record of enacted doctrine, and it is the subscriber feed for external parties who need to track policy changes. Both the `GovernanceTransparencyReport` and the `PublicRecordBundle` draw their ratification counts from this ledger.

**Sovereign Pillar Alignment.** Primarily Pillar 1 (Sovereign doctrine authoring and ratification) as the definitive record of enacted doctrine.

**Data Model.**

| Field | Type | Description |
|---|---|---|
| `entry_id` | UUID | Unique entry identifier |
| `sequence_no` | integer | Monotonic sequence number |
| `corridor_ref` | UUID | Corridor |
| `policy_ref` | UUID | The governance policy being ratified |
| `doctrine_envelope_ref` | UUID | The DoctrineEnvelope being ratified |
| `ratification_ballot_ref` | UUID | The ratifying GovernanceBallot |
| `ratified_at` | ISO 8601 datetime | Timestamp of ratification |
| `ratified_by_quorum` | integer | Number of yes votes at ratification |
| `lick_mac` | hex string | HMAC-SHA256 MAC |
| `anchor_tx_id` | UUID | KoreChain transaction ID |
| `retained_until` | ISO 8601 date | 7 years from ratified_at |

**Failure Mode.** A `DoctrineEnvelope` ratified by quorum but with no corresponding `RatificationLedger` entry means the ratification event was not recorded. The policy may be in operation without an audit trail.

**Recovery Path.** Query the `DoctrineEnvelope` record for `state_code=2`. Confirm the `quorum_ballot_ref` is valid. Create a retroactive `RatificationLedger` entry with explicit documentation that it is retroactive. Escalate to the Governance Lead.

---

#### 4.2.6 GovernanceTransparencyReport

The `GovernanceTransparencyReport` is the corridor's quarterly disclosure of its governance activity. It aggregates key counts from the `SanctionedActionsLedger`, the `RatificationLedger`, the `GovernanceBallot` history, and the treaty inventory. It is published to the `PublicRecordBundle` subscriber feed and is available to all corridor members and approved external parties.

The report is due within 15 calendar days after the close of each quarter. A report not submitted by the due date triggers a `CASE_OPEN` on the Governance Lead in Sentinel. A report submitted more than 30 days late is a `CASE_ELEVATED`.

**Sovereign Pillar Alignment.** Primary instrument of Pillar 6 (Governance transparency and public ledger posture).

**Data Model.**

| Field | Type | Description |
|---|---|---|
| `report_id` | UUID | Unique identifier |
| `corridor_ref` | UUID | Corridor |
| `reporting_period` | string | e.g. "Q1-2025" |
| `ratification_count` | integer | DoctrineEnvelopes ratified in period |
| `ballot_count` | integer | GovernanceBallots closed in period |
| `ballot_void_count` | integer | GovernanceBallots voided in period |
| `treaty_active_count` | integer | TreatyInstruments active at period end |
| `treaty_lapsed_count` | integer | TreatyInstruments lapsed in period |
| `bond_active_count` | integer | BondsOfHonour active at period end |
| `revocation_count` | integer | RevocationDecrees executed in period |
| `ethics_manifest_current` | boolean | EthicsCommitteeManifest valid at period end |
| `sanctioned_actions_count` | integer | Total SanctionedActionsLedger entries in period |
| `state_code` | integer | 0=DRAFT, 1=SUBMITTED, 2=PUBLISHED |
| `submitted_at` | ISO 8601 datetime | Submission timestamp |
| `lick_mac` | hex string | HMAC-SHA256 MAC |
| `anchor_tx_id` | UUID | KoreChain transaction ID |

**Compliance Obligations.**

| Regulatory Anchor | Obligation |
|---|---|
| OECD Principles | Timely, complete transparency and disclosure to all members and counterparties |
| ISO 37301 | Systematic reporting is a compliance management obligation |
| Basel Committee | Governance reporting is a regulatory requirement for financial institutions |
| UN Convention | Public record of governance activity is a corruption-prevention control |
| ISO 37001 | Anti-bribery management requires transparent disclosure |

**Failure Mode.** A missing report is a compliance failure. Sentinel raises `CASE_OPEN` at 15 days overdue and `CASE_ELEVATED` at 30 days overdue.

**Recovery Path.** Submit the report immediately with a statement of reason for the delay. Create a risk register entry. Update the governance calendar.

---

#### 4.2.7 PublicRecordBundle

The `PublicRecordBundle` is the compiled set of public-facing governance artefacts made available to corridor members and approved external subscribers. It includes unsealed `SovereignJudgement` references, `DoctrineEnvelope` headlines, `GovernanceBallot` outcomes, and the latest `GovernanceTransparencyReport` reference.

A sealed `SovereignJudgement` — one with `state_code=2` (SEALED) and a non-null `sealed_until` date — must never appear in the `PublicRecordBundle`. The `sealed_refs_excluded` field documents which records were withheld and why. This field is visible to the Sovereign Auditor on audit; its presence confirms that the bundle was compiled with awareness of sealed records.

**Sovereign Pillar Alignment.** Primarily Pillar 6 (Governance transparency and public ledger posture).

**Data Model.**

| Field | Type | Description |
|---|---|---|
| `bundle_id` | UUID | Unique identifier |
| `corridor_ref` | UUID | Corridor |
| `created_at` | ISO 8601 datetime | Bundle creation timestamp |
| `contains_refs` | array of UUID | Public artefact refs included |
| `sealed_refs_excluded` | array of UUID | Sealed artefact refs explicitly excluded |
| `state_code` | integer | 0=DRAFT, 1=PUBLISHED |
| `lick_mac` | hex string | HMAC-SHA256 MAC |
| `anchor_tx_id` | UUID | KoreChain transaction ID |

**Failure Mode.** Including a sealed `SovereignJudgement` reference in the `PublicRecordBundle` is a Bond of Honour breach by the principal who compiled the bundle.

**Recovery Path.** Retract the bundle immediately. Issue a corrected bundle with the sealed reference excluded and documented in `sealed_refs_excluded`. Escalate to the Sovereign Auditor.

---

### 4.3 Sentinel (enforcement lane)

Sentinel is the enforcement lane of the corridor. It monitors all governance artefacts for compliance with sovereign doctrine, quorum requirements, retention obligations, and LICK signature integrity. When a violation is detected, Sentinel raises a `CASE_OPEN` against the responsible principal.

#### 4.3.1 Purpose and Charter

Sentinel does not author governance instruments; it enforces the rules that govern them. Its role is to detect deviations from sovereign doctrine and generate evidential records that the Governance Lead, the Ethics Committee, and the Bond Court can act upon. Sentinel implements the monitoring and measurement controls required by ISO 37301 (Compliance management).

Sentinel also executes the `RevocationDecree` when a Bond Court issues a `SovereignJudgement` requiring revocation. It is Sentinel that removes the `RoleClaim (GOV)` from a principal's KoreID persona when a valid `RevocationDecree` is executed.

#### 4.3.2 Sentinel API Surfaces

| Endpoint | Method | Description | Minimum Tier |
|---|---|---|---|
| `/v1/sentinel/cases` | GET | List Sentinel cases | Orientation |
| `/v1/sentinel/cases/{id}` | GET | Single case | Orientation |
| `/v1/sentinel/sovereign-quorum/{corridor_ref}` | GET | Get SovereignQuorum configuration | Orientation |
| `/v1/sentinel/revocation-decrees` | GET | List RevocationDecrees | Orientation |
| `/v1/sentinel/revocation-decrees/{id}` | GET | Single RevocationDecree | Orientation |
| `/v1/sentinel/ethics-manifests` | GET | List EthicsCommitteeManifests | Orientation |
| `/v1/sentinel/sovereign-judgements` | GET | List SovereignJudgements | Orientation |
| `/v1/sentinel/sovereign-judgements/{id}` | GET | Single SovereignJudgement | Orientation |

---

#### 4.3.3 SovereignQuorum

The `SovereignQuorum` configuration record specifies the thresholds for each ballot category. It is maintained by the Governance Lead and ratified by CONSTITUTIONAL ballot. It is the authoritative source for quorum computations. Sentinel reads this record when validating `GovernanceBallot` closures.

The four categories: STANDARD (threshold 0.50), CONSTITUTIONAL (threshold 0.67), EMERGENCY (threshold 0.75), BOND_COURT (threshold 1.00). All thresholds are applied with the ceiling (round-up) rule on the computed minimum vote count.

**Sovereign Pillar Alignment.** Primary enabler of Pillar 3 (Quorum maths for sovereign approvals).

**Data Model.**

| Field | Type | Description |
|---|---|---|
| `quorum_config_id` | UUID | Unique identifier |
| `corridor_ref` | UUID | Corridor |
| `standard_threshold` | decimal | Default 0.50 |
| `constitutional_threshold` | decimal | Default 0.67 |
| `emergency_threshold` | decimal | Default 0.75 |
| `bond_court_threshold` | decimal | Always 1.00 |
| `last_updated_at` | ISO 8601 datetime | Last update timestamp |
| `updated_by` | UUID | Persona who last updated |
| `lick_mac` | hex string | HMAC-SHA256 MAC |

**Quorum Calculation.**

```
quorum_required = ceil(eligible_member_count * threshold)
Example (CONSTITUTIONAL, 13 eligible):
  ceil(13 * 0.67) = ceil(8.71) = 9
Example (STANDARD, 20 eligible):
  ceil(20 * 0.50) = ceil(10.00) = 10
Example (EMERGENCY, 8 eligible):
  ceil(8 * 0.75) = ceil(6.00) = 6
```

**Failure Mode.** An incorrectly configured threshold means every ballot in the affected category since the misconfiguration may have been closed below the correct threshold.

**Recovery Path.** Correct the configuration. Audit all ballots in the affected category and period. For ballots that met the incorrect threshold but not the correct one, determine whether ratified instruments must be voided.

---

#### 4.3.4 RevocationDecree

The `RevocationDecree` executes the revocation of a principal's `RoleClaim (GOV)` and, where ordered by the Bond Court, their `BondOfHonour`. It requires a `sovereign_judgement_ref` referencing the authorising `SovereignJudgement`. A `RevocationDecree` without a `sovereign_judgement_ref` is invalid; Sentinel must reject it at the gateway level. A decree that bypasses this check is a system validation failure, not a valid revocation.

When Sentinel receives a valid decree, it: (1) marks the `BondOfHonour` as `state_code=2` (REVOKED); (2) marks the `RoleClaim (GOV)` as `state_code=2` (REVOKED); (3) posts the decree to KoreChain; (4) creates a `SanctionedActionsLedger` entry of type REVOCATION.

**Sovereign Pillar Alignment.** Primarily Pillar 2 (Bond of Honour revocation) and Pillar 4 (Bond Court procedure).

**Data Model.**

| Field | Type | Description |
|---|---|---|
| `revocation_decree_id` | UUID | Unique identifier |
| `persona_ref` | UUID | Principal being revoked |
| `corridor_ref` | UUID | Corridor |
| `sovereign_judgement_ref` | UUID | Required — the authorising SovereignJudgement |
| `revocation_effective_at` | ISO 8601 datetime | When revocation takes effect |
| `state_code` | integer | 0=DRAFT, 1=EXECUTED |
| `submitted_by` | UUID | Submitting principal |
| `submitted_at` | ISO 8601 datetime | Submission timestamp |
| `lick_mac` | hex string | HMAC-SHA256 MAC |
| `rsa_envelope_sig` | base64 | RSA-4096 signature |
| `anchor_tx_id` | UUID | KoreChain transaction ID |
| `retained_until` | ISO 8601 date | 7 years from submitted_at |

**Compliance Obligations.**

| Regulatory Anchor | Obligation |
|---|---|
| OECD Principles | Equitable treatment and due process before revocation of rights |
| ISO 37001 | Documented accountability for enforcement actions |
| Basel Committee | Enforcement decisions must have a complete audit trail |
| UN Convention | Revocation instruments must be properly executed |
| ISO 37301 | Compliance enforcement must be systematic and documented |

**Failure Mode.** A `RevocationDecree` submitted without `sovereign_judgement_ref` that is accepted by Sentinel is a system validation failure. The resulting lock-out is unlawful.

**Recovery Path.** Immediately reverse the lock-out. Escalate to the Sovereign Auditor. Create a risk register entry marked as a Sentinel validation defect. Produce an appeal pathway notice for the wrongfully locked-out principal.

---

#### 4.3.5 EthicsCommitteeManifest

The `EthicsCommitteeManifest` is the signed record of the ethics committee's current membership. It must be renewed on the cadence specified in the corridor's sovereign doctrine (typically every 12 months). An expired `EthicsCommitteeManifest` is a compliance finding under ISO 37001 (Anti-bribery management) because the ethics committee is the primary human control against bribery and conflicts of interest.

The manifest carries the full list of committee members, the chair's persona ref, and the quorum required for committee decisions. If the committee loses members during a term, the manifest must be updated and re-ratified. Both old and new manifests are retained.

**Sovereign Pillar Alignment.** Primarily Pillar 6 (Governance transparency) as a disclosure of the governance body's composition and accountability structure.

**Data Model.**

| Field | Type | Description |
|---|---|---|
| `manifest_id` | UUID | Unique identifier |
| `corridor_ref` | UUID | Corridor |
| `members` | array of UUID | Committee member persona refs |
| `quorum_for_decisions` | integer | Members required for committee decisions |
| `valid_from` | ISO 8601 date | Validity start |
| `valid_until` | ISO 8601 date | Validity end — renewal required by this date |
| `state_code` | integer | 0=ACTIVE, 1=EXPIRED |
| `chair_ref` | UUID | Committee chair persona ref |
| `lick_mac` | hex string | HMAC-SHA256 MAC |
| `anchor_tx_id` | UUID | KoreChain transaction ID |
| `retained_until` | ISO 8601 date | 7 years from valid_from |

**LICK Integrity.** The manifest payload is signed with LICK HMAC-SHA256 at issuance. Any modification to the manifest body after signing produces a MAC mismatch on verification. A mismatch on a `state_code=1` (ACCEPTED) manifest is a tampering allegation requiring immediate Sovereign Auditor escalation.

**Compliance Obligations.**

| Regulatory Anchor | Obligation |
|---|---|
| ISO 37001 | Ethics committee membership must be current, documented, and independently verified |
| OECD Principles | Governance body composition must be disclosed |
| Basel Committee | Independent oversight bodies must have documented membership |
| UN Convention | Anti-corruption controls require active, documented oversight bodies |
| ISO 37301 | Systematic renewal of compliance oversight mandates |

**Failure Mode.** An expired `EthicsCommitteeManifest` means the ethics committee has been operating without a current sovereign mandate. Any ethics decision during the expiry period is of uncertain validity.

**Recovery Path.** Renew the manifest immediately. Review all ethics decisions made during the expiry window. Create a risk register entry. Disclose in the next `GovernanceTransparencyReport`.

---

#### 4.3.6 SovereignJudgement

The `SovereignJudgement` is the formal output of a Bond Court proceeding. It records the verdict (DISMISSED, UPHELD, or PARTIAL), the panel composition, the findings, and any orders made including revocation of a `BondOfHonour`. A `SovereignJudgement` can be sealed for a specified period if related proceedings require confidentiality.

The `SovereignJudgement` is the only instrument that can authorise a `RevocationDecree`. Without a `SovereignJudgement` reference, no revocation can proceed. This requirement is the due-process protection that prevents unilateral revocation by any individual governance actor.

**Sovereign Pillar Alignment.** Primary instrument of Pillar 4 (Appeals and Bond Court procedure). Also terminates Pillar 2 when revocation is ordered.

**Data Model.**

| Field | Type | Description |
|---|---|---|
| `sovereign_judgement_id` | UUID | Unique identifier |
| `corridor_ref` | UUID | Corridor |
| `appeal_dossier_ref` | UUID | The AppealDossier that led to the proceeding |
| `panel_refs` | array of UUID | Panel member persona refs |
| `verdict` | string | DISMISSED, UPHELD, PARTIAL |
| `findings_text` | string | Panel findings |
| `revocation_ordered` | boolean | True if the panel ordered revocation |
| `issued_at` | ISO 8601 datetime | Issuance timestamp |
| `sealed_until` | ISO 8601 datetime or null | Seal end date; null if not sealed |
| `state_code` | integer | 0=DRAFT, 1=ISSUED, 2=SEALED |
| `lick_mac` | hex string | HMAC-SHA256 MAC |
| `rsa_envelope_sig` | base64 | RSA-4096 envelope signature |
| `anchor_tx_id` | UUID | KoreChain transaction ID |
| `retained_until` | ISO 8601 date | 7 years from issued_at |

**Compliance Obligations.**

| Regulatory Anchor | Obligation |
|---|---|
| OECD Principles | Due process, independent adjudication, and equitable treatment |
| Basel Committee | Enforcement decisions must have a documented, independent basis |
| ISO 37001 | Independent investigation and adjudication are anti-bribery controls |
| ISO 37301 | Compliance enforcement requires documented, independent rulings |
| UN Convention | Independent tribunals are required for accountability |

**Failure Mode.** A sealed `SovereignJudgement` published in a `PublicRecordBundle` before the `sealed_until` date expires is a Bond of Honour breach.

**Recovery Path.** Retract the bundle. Investigate the breach. Escalate to the Sovereign Auditor for disciplinary review.

---

## 5. Compliance and Regulatory Obligations

The five regulatory anchors impose specific obligations on governance principals. This section summarises the obligations relevant to the Orientation tier.

### 5.1 OECD Principles of Corporate Governance

The OECD Principles establish the global baseline for corporate governance practice. The governance principal obligations under this anchor include: documenting and tracing all governance decisions; ensuring equitable participation by all eligible members; disclosing material governance events in a timely manner; maintaining transparency and integrity of the governance record; and ensuring that escalation paths are accessible to all principals regardless of tier.

For the Orientation tier candidate, the OECD anchor primarily requires: awareness that all governance acts must appear in the `SanctionedActionsLedger`; understanding that the `GovernanceTransparencyReport` is the disclosure mechanism; and knowledge that a `ConsentOfTheGoverned` shortfall is an equity concern under this anchor.

The OECD Principles also require that governance structures prevent the concentration of power in any single individual. The separation between KoreNation (doctrine authoring), KoreID (identity and disclosure), and Sentinel (enforcement) is the structural expression of this requirement in the corridor architecture.

### 5.2 Basel Committee — Corporate Governance Principles for Banks

The Basel Committee principles require that governance structures provide clear accountability, robust oversight, and a complete audit trail for all governance decisions. For the governance corridor, this means: (1) every `DoctrineEnvelope` must be properly ratified and retained; (2) every governance decision must be traceable to its authorising instrument; (3) the `SanctionedActionsLedger` must be gapless and tamper-evident; (4) appeals and enforcement actions must be documented and resolved in a timely manner; and (5) the `BondOfHonour` structure satisfies the personal accountability requirements of Basel governance principles.

For the Orientation tier candidate, the Basel anchor primarily requires: understanding that the corridor is the control environment for the financial institution's sovereign governance layer; and knowledge that any gap in the `SanctionedActionsLedger` or unanchored `DoctrineEnvelope` is a Basel audit trail failure requiring immediate escalation.

### 5.3 ISO 37001 (Anti-Bribery Management)

ISO 37001 requires documented, systematic anti-bribery controls. For the governance corridor, the following controls are implemented: (1) the `BondOfHonour` is a personal anti-bribery commitment; (2) the `EthicsCommitteeManifest` establishes the independent oversight body; (3) the `RoleClaim (GOV)` separation of duties prevents operational principals from controlling their own governance oversight; (4) the `SovereignJudgement` process provides an independent mechanism for investigating potential corruption; and (5) the LICK signing and KoreChain anchoring of all governance artefacts provides tamper-evident storage.

For the Orientation tier candidate, this anchor requires: understanding that the `EthicsCommitteeManifest` must be current; and knowledge that a LICK signature mismatch on any governance artefact is an ISO 37001 integrity incident requiring immediate escalation.

### 5.4 ISO 37301 (Compliance Management)

ISO 37301 requires systematic compliance monitoring, measurement, and reporting. For the governance corridor: (1) Sentinel provides continuous monitoring for doctrinal violations, anchor failures, and quorum errors; (2) the quarterly `GovernanceTransparencyReport` is the systematic reporting mechanism; (3) the `RatificationLedger` is the compliance record of enacted doctrine; (4) the risk register documents compliance findings; and (5) the re-attestation cadence for `RoleClaim (GOV)` holders is a systematic review of entitlement.

For the Orientation tier candidate, ISO 37301 requires: the ability to identify when a compliance finding arises; knowledge of the escalation path; and the ability to create a complete risk register entry with the correct regulatory anchor cited.

### 5.5 UN Convention against Corruption

The UN Convention against Corruption requires verifiable, non-falsified records, whistleblower protection, and embedded anti-corruption controls. For the governance corridor: (1) the LICK signing and KoreChain anchoring provides tamper-evident storage; (2) the formal appeal mechanism provides a protected whistleblower pathway; (3) the `BondOfHonour` is a personal anti-corruption commitment; (4) the `TreatyInstrument` framework provides bilateral anti-corruption obligations; and (5) the `SovereignJudgement` process is the independent adjudication mechanism.

For the Orientation tier candidate, this anchor requires: understanding that document falsification (including LICK bypass) is a UN Convention breach; and knowledge that the Bond Court is the sovereign anti-corruption enforcement mechanism.

---

## 6. Orientation Role Obligations

The following table defines the obligations of an Orientation tier `RoleClaim (GOV)` holder during their credential year.

| Obligation | Frequency | Subsystem | Regulatory Anchor |
|---|---|---|---|
| Review the `RatificationLedger` for new doctrine | Monthly | KoreID | ISO 37301 |
| Confirm own `BondOfHonour` anchor status | Quarterly | KoreNation | UN Convention |
| Submit evidence bundles for all Active Cases | Per programme | KoreNation / KoreID | Basel Committee |
| Escalate any Sentinel `CASE_OPEN` to Governance Lead | Within 2 hours | Sentinel | ISO 37301 |
| Participate in `EthicsCommitteeManifest` renewal review | Annually | Sentinel | ISO 37001 |
| Confirm own `RoleClaim (GOV)` expiry date | Quarterly | KoreID | OECD Principles |
| Report any LICK signature mismatch | Immediately | KoreNation / Sentinel | ISO 37001; UN Convention |
| Complete re-attestation before credential expiry | Per cadence | KoreID | OECD Principles |
| Retain personal governance records | 7 years | All subsystems | All five anchors |
| Participate in Bond Court proceedings when summoned | As directed | KoreNation / Sentinel | Basel Committee |

---

## 7. Governance Failure-Mode Matrix

The following matrix maps each of the 15 named concepts to its most significant failure mode, the primary regulatory anchor engaged, and the minimum escalation required.

| Concept | Failure Mode | Primary Anchor | Minimum Escalation |
|---|---|---|---|
| `DoctrineEnvelope` | Unratified policy in operation | ISO 37301 | Governance Lead + risk register |
| `BondOfHonour` | anchor_pending=true for >90 seconds | UN Convention | Infrastructure team + Governance Lead |
| `TreatyInstrument` | Lapsed without transparency disclosure | UN Convention | GovernanceTransparencyReport entry + Governance Lead |
| `GovernanceBallot` | Closed below correct quorum threshold | OECD Principles | Void the instrument + new ballot |
| `ConsentOfTheGoverned` | Decision executed on threshold_met=false | OECD Principles | Suspend decision + Governance Lead |
| `SanctionedActionsLedger` | Sequence gap detected | Basel Committee | Immediate Sovereign Auditor escalation |
| `RoleClaim (GOV)` | Expired claim used for governance act | Basel Committee | Sentinel CASE_OPEN + Governance Lead |
| `AppealDossier` | Accepted with evidence_refs=[] | Basel Committee | Governance Lead + supplementation deadline |
| `GovernanceTransparencyReport` | Overdue by >15 days | ISO 37301 | Sentinel CASE_OPEN auto-generated + immediate submission |
| `PublicRecordBundle` | Sealed SovereignJudgement included | UN Convention | Immediate retraction + Sovereign Auditor |
| `RatificationLedger` | Missing entry for enacted doctrine | ISO 37301 | Governance Lead + retroactive entry with annotation |
| `SovereignQuorum` | Incorrect threshold configured | OECD Principles | Audit all ballots in affected period |
| `RevocationDecree` | Submitted without sovereign_judgement_ref | OECD Principles | Immediate lock-out reversal + Sovereign Auditor |
| `EthicsCommitteeManifest` | Expired for >12 months | ISO 37001 | Immediate renewal + risk register |
| `SovereignJudgement` | LICK MAC mismatch on record | UN Convention | Immediate Sovereign Auditor escalation + preserve chain of custody |

### 7.1 Critical Failure Analysis

The failure modes that carry the highest sovereign and regulatory risk are identified here for special attention. A sequence gap in the `SanctionedActionsLedger` is a Basel Committee audit trail failure; it means a governance act is not on record, and the corridor cannot produce a complete audit log. A misconfigured `SovereignQuorum` threshold may invalidate multiple instruments ratified under the incorrect threshold, potentially requiring a retroactive re-ratification process for all affected policies. A `RevocationDecree` without a `sovereign_judgement_ref` represents an unlawful lock-out that violates the OECD Principles of equitable treatment and due process; the principal's access must be restored immediately. A sealed `SovereignJudgement` published in a `PublicRecordBundle` before the seal period expires violates Bond Court confidentiality orders and may prejudice related regulatory or criminal proceedings.

All four of these failure modes require immediate Sovereign Auditor escalation. They are not matters for the Governance Lead alone. An Orientation tier candidate who detects one of these failures must create a risk register entry marked `severity=CRITICAL` and escalate to the Sovereign Auditor within one hour.

### 7.2 Monitoring Indicators

To detect failure modes before they become sovereign incidents, Orientation tier candidates should monitor the following indicators during their engagement:

| Indicator | Check | Frequency |
|---|---|---|
| Anchor lag | Any governance record with anchor_pending=true and age >90 seconds | Continuous (Sentinel) |
| Sequence integrity | SanctionedActionsLedger and RatificationLedger for monotonic gaps | Daily (compaction cycle) |
| Treaty lapse calendar | TreatyInstruments with lapses_at within 30 days | Weekly |
| EthicsCommitteeManifest renewal | EthicsCommitteeManifest valid_until within 60 days | Monthly |
| RoleClaim expiry | Own RoleClaim (GOV) expires_at within 60 days | Quarterly |
| GovernanceTransparencyReport schedule | Report due date vs current date | Monthly |
| LICK verification | Spot-check verification of 3 governance records | Monthly |

---

## 8. Assessment Readiness Checklist

Candidates should confirm the following before sitting the credential examination.

1. The candidate can define all 15 named concepts without reference to notes.
2. The candidate can correctly assign each concept to its primary subsystem.
3. The candidate can recite all seven sovereign pillars in order.
4. The candidate can name all five regulatory anchors and state the primary pillar each anchor engages.
5. The candidate can compute a CONSTITUTIONAL quorum for a given eligible member count using the ceiling rule.
6. The candidate can describe the LICK HMAC-SHA256 signing and verification steps.
7. The candidate can describe the BondOfHonour lifecycle from issuance to revocation, naming the required instruments at each stage.
8. The candidate can identify the minimum escalation required for each of the 15 failure modes in Section 7.
9. The candidate can produce a complete evidence bundle outline for an Active Case.
10. The candidate has completed and submitted all 10 Active Case evidence bundles.
11. The candidate has read the mock examination in `04-mock-exam.md` and reviewed the model answers.
12. The candidate has read all 10 Self-Study Cases in `05-case-scenarios.md` and can discuss any of them.
13. The candidate understands that all records created under the Bond of Honour are retained for 7 years.
14. The candidate can distinguish between the production namespace (Senior tier and above for writes) and the training namespace (available at Orientation tier under faculty supervision).
15. The candidate knows the escalation path to the Sovereign Auditor and the two-hour escalation window for CASE_OPEN findings.

---

## 9. References

- `KN-CM-RF-GOV-ORI-001` — Orientation Credential Specification
- `01-syllabus.md` — Sovereign Pillars, Learning Outcomes, Assessment Architecture
- `03-lab-runbook.md` — Pre-flight Checklist, Lab Exercises L-01 through L-10
- `04-mock-exam.md` — Mock Examination Sections A through D with Model Answers
- `05-case-scenarios.md` — Active Cases C-01 through C-10 and Self-Study Cases C-11 through C-20
- OECD Principles of Corporate Governance (latest edition)
- Basel Committee on Banking Supervision — Corporate governance principles for banks (July 2015, revised)
- ISO 37001:2016 — Anti-bribery management systems — Requirements with guidance
- ISO 37301:2021 — Compliance management systems — Requirements with guidance
- United Nations Convention against Corruption (UNCAC, 2003)
'@
Set-Content -Path $f02 -Value $c02 -Encoding UTF8
Write-Host "02: $((Get-Content $f02).Count) lines"
