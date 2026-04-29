$base = 'C:\Code\KoreNet\KoreNet\docs\whitepapers\courses\role-family\administrative\orientation'
Set-Content -Path "$base\02-handbook.md" -Encoding UTF8 -Value @'
# Role Family — Administrative Family — Orientation (KN-RF-ADM) — Student Handbook

## 1. Abstract

This student handbook is the sovereign institutional textbook for the Role Family Administrative Family Orientation credential (`KN-RF-ADM`, reference `KN-CM-RF-ADM-ORI-001`). It is authored from the production codebase and sovereign operating doctrine of the Kore Nation. The handbook carries candidates from prerequisite literacy to doctrinal and practical competence at the Orientation tier.

The handbook covers the anchor modules — KoreID (admin plane), KoreNation (administrative fabric), KoreVault (records) — and the sovereign doctrine that binds them. Every concept is anchored to a named subsystem; every claim is referenced to production code or a sovereign standard. The handbook is the examiner's marking reference and the candidate's study text throughout the programme. Faculty calibrate all rubric instruments against this document. No deviation from the doctrine contained herein is acceptable in examination or in production.

The six primary governance concepts examined at this tier are: `RoleClaim(ADM)`, `CounterpartyRegistry`, `TreatyManifest`, `VendorOnboardingDossier`, `RecordsLedger`, and `AdministrativeReviewQuorum`. These concepts are examined under the regulatory anchors ISO 9001, ISO 30301, GDPR/POPIA, ISO 27005, and BCBS 230. Candidates must demonstrate Understand-to-Evaluate Bloom competence across all six concepts before the credential is awarded.

The handbook adopts sovereign institutional prose: third-person, formal present tense, British English. Commands appear in fenced code blocks; state machines and role matrices appear as tables; doctrinal statements appear as numbered lists. The Orientation credential carries a validity window of 24 months from issue, with annual abbreviated re-attestation and full renewal at month 24.

The handbook is part of the six-artefact credential pack: `01-syllabus.md`, `02-handbook.md` (this document), `03-lab-runbook.md`, `04-mock-exam.md`, `05-case-scenarios.md`, and `06-instructor-guide.md`. All six artefacts together constitute the credential pack. Candidates are examined on the full corpus; faculty are responsible for the full corpus.

## 2. Sovereign Pillars

1. Records discipline and cryptographic archival.
2. Vendor onboarding with sovereign entitlement binding.
3. Treaty administration and counterparty registry.
4. Separation of duties between ADM and TEC/GOV.
5. Administrative reporting cadence and audit trail.
6. Escalation paths to Sovereign Auditor / Bond Court.
7. Role conduct remains attributable under Bond of Honour discipline.

## 3. Doctrinal Context

### 3.1 Why This Handbook Is Authored

The Kore Nation operates the Administrative Family corridor as a sovereign instrument — not a commercial offering, not an experiment, but a fiduciary instrument of sovereign settlement and institutional governance. The sovereign posture requires that operators understand, doctrinally, what they do when they act on this corridor: not merely which commands they execute, but what sovereign obligations those commands discharge, which regulatory anchor those obligations satisfy, and what evidentiary consequence flows from their fulfilment or failure.

The handbook exists to inculcate that doctrinal understanding. The Board of Examiners marks candidates against it; faculty calibrate rubric against it; regulators and sovereign auditors observe its fidelity to the production codebase at every inspection window. No perceived gap between this handbook and the production corridor is acceptable without a documented variance record approved by the Lead Faculty and filed with the Academy Registrar.

The handbook is also authored to prevent the substitution of institutional memory for documented process. Many Administrative Family failures in comparable sovereign institutions arise not from technical incompetence but from undocumented practice: operators who know what to do but cannot explain why, who produce no artefact that survives the operator's departure from the institution. The Kore Nation does not accept this posture. Every action is documented; every document is signed; every signature is anchored to KoreChain within the evidence SLO.

The Bond of Honour absolute discipline reinforces this posture. Under Bond of Honour absolute, every operator is personally accountable for the doctrinal fidelity of their actions. No delegation removes personal attribution; no instruction from a superior relieves the operator of the obligation to decline a doctrinally deficient instruction and escalate through the Sovereign Auditor path. This handbook is one of the instruments through which that accountability is discharged at the Orientation tier.

The credential `KN-RF-ADM` is the formal evidence that a candidate has demonstrated doctrinal literacy to the Board of Examiners' satisfaction. The credential is not a certificate of attendance. It is a production admission document: holding it means the holder is trusted, within the Orientation scope, to act on the Administrative Family corridor without causing evidentiary harm.

Candidates who approach this handbook as an exam-passing instrument rather than a doctrinal study will produce hollow answers in Section B and Section D of the mock examination and will fail panel viva on case defence. The handbook is the doctrine; the examination tests internalisation of the doctrine; and production deployment tests the fidelity of that internalisation under live conditions.

### 3.2 The Administrative Role Family: Overview and Charter

The Administrative Family track charter is: *Runs the sovereign institution — accounts, vendors, treaties, records.* This charter encompasses the full lifecycle of institutional administration within the Kore Nation: from the moment a counterparty is registered in the `CounterpartyRegistry`, through the execution of vendor onboarding via the `VendorOnboardingDossier` workflow, through treaty binding via the `TreatyManifest`, to the long-term archival of records in the `RecordsLedger` under a sovereign `RetentionSchedule`.

The three anchor modules of the Administrative Family are:

1. **KoreID (admin plane).** The sovereign identity plane for administrative principals. KoreID issues and manages `RoleClaim(ADM)` claims, manages the `ConsentRegister`, processes `PrivacyImpactAssessment` artefacts, and maintains the `AdminBreakGlass` primitive. Every administrative principal must hold a valid `RoleClaim(ADM)` claim before acting on any corridor surface. Claims are LICK-signed, time-bounded, and anchored in KoreChain. Expired claims are not honoured; revoked claims are immediately blacklisted at every gateway.

2. **KoreNation (administrative fabric).** The operational fabric for the administrative corridor. KoreNation hosts the `CounterpartyRegistry`, manages `VendorOnboardingDossier` workflows, maintains the `AdminAttestation` cycle, hosts the `VendorRiskScoring` engine, and manages the `RegulatorRegistry`. Every counterparty relationship and vendor engagement flows through KoreNation's state machine. KoreNation does not permit corridor access to counterparties not registered in the `CounterpartyRegistry`; any attempt to route an unregistered counterparty results in a gateway rejection and a Sentinel `CASE_OPEN`.

3. **KoreVault (records).** The long-term cryptographic archive for sovereign records. KoreVault maintains the `TreatyManifest`, the `RecordsLedger`, the `RetentionSchedule`, the `AdministrativeReviewQuorum`, and the `BondCourtDossier` preparation surface. Every sovereign record that must survive a Board or regulator inspection ultimately rests in KoreVault, anchored to KoreChain, and governed by the `RetentionSchedule`. KoreVault enforces the seven-year minimum retention obligation for all record classes on this corridor.

The role family is positioned within the Role Family programme as one of four tracks. The Orientation tier is the entry point of the Administrative Family ladder. It qualifies the holder for supervised work with the named modules and concepts of the track. It does not qualify the holder to ratify treaty instruments, chair the `AdministrativeReviewQuorum`, or issue sovereign escalation orders — those powers are reserved for higher tiers.

The Orientation tier covers the Bloom ceiling of Understand / Apply. Candidates must understand what each named concept does, apply the correct procedure to a given scenario, and evaluate the regulatory consequence of a failure. The evaluation dimension is tested in Section C (artefact inspection) and Section D (doctrinal essay) of the mock examination and in the case defence viva.

The separation of duties between ADM, TEC (Technical), and GOV (Governance) is a structural feature of the corridor that candidates must internalise early. ADM principals operate on records, counterparties, vendors, and treaties. They do not hold TEC entitlements (infrastructure, code deployment, protocol configuration) or GOV entitlements (policy ratification, sovereign law amendment, Bond Court panel membership). Cross-tier entitlement holding is a red flag that Sentinel monitors and Sovereign Auditor investigates.

### 3.3 Failure Modes and Defending Disciplines

The handbook is structured in part defensively — organised around the six primary failure modes the Kore Nation guards against in the Administrative Family track. Each failure mode is paired with its defending discipline, the subsystem that implements that discipline, and the regulatory anchor that the failure violates.

**Failure Mode 1: RoleClaim(ADM) Mishandling**

A principal acts on the administrative corridor without a valid `RoleClaim(ADM)` claim, or with a claim that has expired, or with a claim whose scope does not cover the intended operation. The consequence is a gap in attribution: the record of the action has no valid sovereign identity attached to it. This gap survives as a Board finding and constitutes a breach of ISO 9001 quality process requirements. The defending discipline is identity verification at every gateway ingress, automatic claim expiry enforcement, and Sentinel `CASE_OPEN` on any action lacking a valid claim.

**Failure Mode 2: CounterpartyRegistry Mishandling**

A counterparty relationship is established on the corridor without a corresponding entry in the `CounterpartyRegistry`, or with an entry whose sovereign entitlements are incomplete or inaccurate. The consequence is an unregistered counterparty operating with implicit rather than explicit entitlements. This is a ISO 30301 records management violation and may constitute a GDPR/POPIA data processing agreement failure. The defending discipline is gateway admission control that refuses corridor access to counterparties not registered in the `CounterpartyRegistry`, and KoreNation's state machine that enforces counterparty state before entitlement issuance.

**Failure Mode 3: TreatyManifest Mishandling**

A treaty binding is executed without a corresponding `TreatyManifest` in KoreVault, or with a TreatyManifest that has not been ratified by the Corridor Chamber. The consequence is an unratified legal instrument that cannot be enforced and that may constitute a breach of the counterparty's rights under GDPR/POPIA. The defending discipline is KoreVault's admission control requiring a ratified `TreatyManifest` before treaty-related operations are processed, and quorum requirements for TreatyManifest ratification that prevent unilateral treaty binding.

**Failure Mode 4: VendorOnboardingDossier Mishandling**

A vendor is onboarded without a complete `VendorOnboardingDossier`, or with missing KYC/AML documentation, or without the required sovereign attestations. The consequence is a vendor relationship whose provenance cannot be demonstrated to regulators. This failure violates BCBS 230 operational risk management requirements and may violate POPIA data subject rights. The defending discipline is KoreNation's onboarding workflow that enforces completeness of the `VendorOnboardingDossier` before vendor activation, and `VendorRiskScoring` that blocks high-risk vendor activation without Sovereign Auditor review.

**Failure Mode 5: RecordsLedger Mishandling**

Records are not filed in the `RecordsLedger`, or are filed without a KoreChain anchor, or are filed under an incorrect retention class, or are deleted before their retention obligation expires. The consequence is records that cannot be produced on regulator demand, or that are destroyed before their retention obligation expires. This failure violates ISO 30301, ISO 27005, and the Kore Nation's seven-year retention mandate. The defending discipline is automated KoreChain anchoring within the 90-second SLO and `RetentionSchedule` enforcement that prevents deletion of records before their class-based retention period expires.

**Failure Mode 6: AdministrativeReviewQuorum Mishandling**

A record action — an amendment, deletion, or reclassification — is executed without convening the required `AdministrativeReviewQuorum`. The consequence is a unilateral record action that carries the personal authority of one operator rather than the collective authority of the quorum. Such actions do not survive Board inspection and constitute a separation-of-duties failure under BCBS 230. The defending discipline is KoreVault's quorum enforcement that blocks record-mutating operations without a valid quorum signature, and the escalation path to Sovereign Auditor / Bond Court when quorum cannot be convened within the required window.

### 3.4 Regulatory Posture

The Administrative Family track is anchored to five sovereign regulatory standards. These standards are not optional: every operation on the corridor is subject to their requirements, and every candidate is examined on their obligations under each standard at the tier-appropriate level.

1. **ISO 9001 (Quality management).** Requires documented quality processes, measurable process controls, and evidence of continual improvement. On the Administrative Family corridor, ISO 9001 governs the quality of records management processes, vendor onboarding workflows, and counterparty registration procedures. Orientation candidates must recognise ISO 9001 clauses relevant to process documentation and corrective action.

2. **ISO 30301 (Records management).** Requires that records management systems are governed, documented, and auditable. On this corridor, ISO 30301 governs the `RecordsLedger`, the `RetentionSchedule`, and all KoreVault operations. Orientation candidates must know the seven-year minimum retention period and the anchoring obligation.

3. **GDPR / POPIA (Data protection).** Requires lawful, fair, and transparent processing of personal data; data minimisation; purpose limitation; and data subject rights including the right of access, rectification, and erasure. On this corridor, GDPR/POPIA governs the `ConsentRegister`, the `PrivacyImpactAssessment`, and any cross-border data flows involving counterparty personal data. Orientation candidates must know how to handle a data-subject request and what the `ConsentRegister` must record.

4. **ISO 27005 (Risk management).** Requires documented information security risk assessment and treatment. On this corridor, ISO 27005 governs the `VendorRiskScoring` engine, the `AdminBreakGlass` procedure, and any escalation involving a suspected data security incident. Orientation candidates must recognise when a `VendorRiskScoring` result triggers escalation.

5. **BCBS 230 (Operational risk management).** Requires sound operational risk management frameworks for financial institutions. On this corridor, BCBS 230 governs the `AdminAttestation` cycle, the `AdministrativeReviewQuorum`, and all vendor onboarding risk controls. Orientation candidates must know the attestation cadence and the quorum composition requirements.

## 4. Module Deep-Dives

### 4.1 RoleClaim(ADM)

#### 4.1.1 Purpose and Charter

`RoleClaim(ADM)` is the KoreID JSON claim that marks a principal as a member of the Administrative Family. It is the sovereign identity credential for corridor access. Without a valid, unexpired, and scope-appropriate `RoleClaim(ADM)`, no principal may invoke any endpoint on the administrative corridor. The claim is issued by the KoreID (admin plane), signed with the LICK HMAC-SHA256 floor key, and optionally co-signed at the RSA-4096 HSM ceiling when the operation scope demands it.

The `RoleClaim(ADM)` satisfies the first sovereign pillar: *Records discipline and cryptographic archival.* It does so by ensuring that every record produced on the corridor carries an attributable sovereign identity. A record without attribution is, under sovereign doctrine, not a record — it is an assertion. Assertions do not survive Board, regulator, or sovereign-auditor scrutiny.

The claim payload includes: the principal's KoreID persona reference, the claim tier (`ADM:ORIENTATION`), the scope array listing permitted operations, the issuance timestamp, the expiry timestamp, the LICK signature, and the KoreChain anchor reference. A claim with `anchor_tx_id=null` is treated as unverifiable and is rejected at gateway ingress.

At the Orientation tier, the candidate's `RoleClaim(ADM)` carries the scope array `["read", "attest", "submit", "query"]`. Write-level operations that mutate production records require the Practitioner or Engineer tier scope. The Orientation tier cannot ratify treaty instruments, chair quorum sessions, or invoke `AdminBreakGlass`.

The `RoleClaim(ADM)` is renewed on the sovereign re-attestation cadence: annually for abbreviated re-attestation and fully at month 24. A principal whose claim lapses is automatically suspended from corridor access. The reinstatement procedure requires a new attestation cycle and a sign-off from the Lead Faculty or, in production, the Entitlement Registry.

#### 4.1.2 Canonical Data Model

| Field | Type | Constraint | Meaning | Retention |
|---|---|---|---|---|
| `roleclaim_id` | UUIDv4 PK | NOT NULL | Primary identifier for the claim record | 7 years |
| `persona_ref` | varchar(128) | NOT NULL FK | KoreID persona handle of the principal | 7 years |
| `claim_tier` | varchar(64) | NOT NULL | Claim tier string (`ADM:ORIENTATION`) | 7 years |
| `scope_array` | jsonb | NOT NULL | JSON array of permitted operation scopes | 7 years |
| `issued_at` | timestamptz | NOT NULL | Timestamp of claim issuance | 7 years |
| `expires_at` | timestamptz | NOT NULL | Timestamp of claim expiry | 7 years |
| `lick_signature` | varchar(512) | NOT NULL | LICK HMAC-SHA256 or RSA-4096 signature over payload | 7 years |
| `anchor_tx_id` | varchar(128) | NULLABLE | KoreChain anchor transaction reference | 7 years |
| `anchor_pending` | boolean | DEFAULT true | True if KoreChain anchor SLO not yet met | 7 years |
| `revoked_at` | timestamptz | NULLABLE | Timestamp of revocation, if any | 7 years |
| `revocation_reason` | varchar(256) | NULLABLE | Sovereign revocation reason code | 7 years |
| `recorded_at` | timestamptz | NOT NULL | Timestamp of database capture | 7 years |

#### 4.1.3 Sovereign API Surfaces

The following endpoints are exposed by KoreID (admin plane) for `RoleClaim(ADM)` operations. All endpoints require a valid LICK-signed `Authorization` header bearing an unexpired `RoleClaim(ADM)` token and an `X-Kore-Corridor` header matching the caller's entitlement scope. Requests lacking either header are refused with HTTP 401 and a Sentinel `CASE_OPEN` record on the requesting persona.

```
GET  /v1/administrative/roleclaim/status
     Returns: claim status for the calling persona; fields include claim_tier, scope_array, expires_at, anchor_tx_id.

GET  /v1/administrative/roleclaim/{claim_id}/evidence
     Returns: full claim evidence record including LICK signature, anchor reference, and audit chain.

POST /v1/administrative/roleclaim/renew
     Body: { "persona_ref": "<handle>", "attestation_ref": "<artefact>" }
     Returns: renewed claim record with new expiry and fresh LICK signature.

POST /v1/administrative/roleclaim/attest
     Body: { "persona_ref": "<handle>", "scope_array": [...], "attestor_ref": "<lead>" }
     Returns: newly issued claim record; triggers KoreChain anchor within 90-second SLO.

POST /v1/administrative/roleclaim/revoke
     Body: { "claim_id": "<uuid>", "reason": "<code>", "authorising_ref": "<sovereign>" }
     Returns: revocation confirmation; claim blacklisted at all gateways within 30 seconds.

GET  /v1/administrative/roleclaim/audit-trail/{persona_ref}
     Returns: paginated list of all claim lifecycle events for the persona, in anchor order.

POST /v1/administrative/roleclaim/query
     Body: { "filters": { "tier": "ADM:ORIENTATION", "status": "ACTIVE" } }
     Returns: filtered list of active claims matching query parameters.
```

#### 4.1.4 Concept Coverage with Worked Examples

**What an Orientation Candidate Does with RoleClaim(ADM)**

The Orientation candidate's primary interaction with `RoleClaim(ADM)` is threefold: provisioning their own claim in the sandbox, verifying the claim before each corridor operation, and producing a claim evidence artefact in response to a panel request.

*Provisioning the sandbox claim.* At cohort opening, the invigilator issues the candidate's LICK key family handle. The candidate uses the following command to attest their claim and receive a provisioned `RoleClaim(ADM)`:

```bash
korecli roleclaim attest \
  --persona persona:kn:sandbox:administrative:or:candidate-042 \
  --tier ADM:ORIENTATION \
  --scope read,attest,submit,query \
  --attested-by faculty:lead:sandbox \
  --out ./evidence/roleclaim/claim.json
```

The returned `claim.json` contains the `roleclaim_id`, the `lick_signature`, and the `anchor_tx_id`. The candidate verifies the anchor within 90 seconds using:

```bash
korecli chain verify-anchor \
  --tx-id $(jq -r .anchor_tx_id ./evidence/roleclaim/claim.json) \
  --corridor corridor:sandbox:administrative-or
```

If the anchor does not appear within 90 seconds, the candidate records `anchor_pending=true` in their evidence bundle and continues. The anchor resolves during the next compaction cycle; the candidate documents the delay in their session log.

*Pre-operation verification.* Before each corridor operation, the candidate verifies that their `RoleClaim(ADM)` remains valid and unexpired:

```bash
korecli roleclaim status \
  --persona persona:kn:sandbox:administrative:or:candidate-042 \
  --corridor corridor:sandbox:administrative-or
```

Expected output includes `"status": "ACTIVE"`, `"expires_at": "<timestamp>"`, and `"scope_array": ["read", "attest", "submit", "query"]`. If the output shows `"status": "EXPIRED"` or `"status": "REVOKED"`, the candidate halts all operations and contacts the invigilator.

*Producing a claim evidence artefact.* When a panel requests evidence of the candidate's `RoleClaim(ADM)`, the candidate retrieves the full evidence record:

```bash
korecli roleclaim evidence \
  --claim-id $(jq -r .roleclaim_id ./evidence/roleclaim/claim.json) \
  --corridor corridor:sandbox:administrative-or \
  --out ./evidence/roleclaim/full-evidence.json
```

The candidate then narrates three things to the panel: (1) the persona to which the claim is issued, (2) the sovereign pillar the claim satisfies (*Records discipline and cryptographic archival.*), and (3) the KoreChain anchor reference that makes the claim verifiable.

**Panel Defence Pattern**

When asked to defend a `RoleClaim(ADM)` operation in viva, the Orientation candidate uses the following three-part structure:

1. *What it is:* "The `RoleClaim(ADM)` is the KoreID JSON claim that marks a principal as a member of the Administrative Family and grants corridor access within the scope defined in the claim payload."

2. *What sovereign obligation it satisfies:* "It satisfies the first sovereign pillar — Records discipline and cryptographic archival — by making every record produced on the corridor attributable to a named, anchored sovereign identity."

3. *What happens if it is absent:* "Without a valid `RoleClaim(ADM)`, the gateway refuses admission with HTTP 401, opens a Sentinel `CASE_OPEN` on the requesting persona, and logs the attempt at `state_code=0` (REJECTED). The operator cannot proceed until a valid claim is provisioned."

**Failure Branches at Orientation Tier**

| Failure condition | Gateway response | Candidate action |
|---|---|---|
| Claim expired | HTTP 401, `reason=claim_expired` | Invoke `POST /v1/administrative/roleclaim/renew` |
| Claim revoked | HTTP 401, `reason=claim_revoked` | Contact invigilator; do not attempt re-use |
| Scope insufficient | HTTP 403, `reason=scope_insufficient` | Request scope extension from Lead Faculty |
| Anchor missing | Claim accepted; audit flag raised | Document anchor lag; await compaction |
| LICK signature invalid | HTTP 401, `reason=lick_invalid` | Re-sign claim payload with current key family |


### 4.2 CounterpartyRegistry

#### 4.2.1 Purpose and Charter

The `CounterpartyRegistry` is the canonical registry of counterparties with sovereign entitlements on the administrative corridor. It is hosted in KoreNation (administrative fabric). Every counterparty — whether a financial institution, a vendor, a regulatory body, or a correspondent — must be registered in the `CounterpartyRegistry` before any corridor operation involving that counterparty may proceed. The registry is the single source of truth for counterparty identity, entitlements, risk score, and sovereign standing.

The `CounterpartyRegistry` satisfies the second sovereign pillar: *Vendor onboarding with sovereign entitlement binding.* It does so by ensuring that no counterparty operates with implicit entitlements. Every entitlement is explicit, documented, signed, and anchored. A counterparty without a registry entry has no entitlements — not even read access.

Registration in the `CounterpartyRegistry` is a multi-step process requiring: counterparty identity documentation, KYC/AML clearance, sovereign entitlement specification, risk scoring via `VendorRiskScoring`, and Lead Faculty (or, in production, Entitlement Authority) approval. The registration record is LICK-signed at issuance and re-signed at every subsequent entitlement change.

At the Orientation tier, candidates learn to register test counterparties in the sandbox, query the registry for existing entries, update entitlement records (within scope), and produce registry evidence artefacts in response to panel requests. They do not hold the authority to approve new registrations or modify risk scores — those powers are reserved for the Practitioner tier.

#### 4.2.2 Canonical Data Model

| Field | Type | Constraint | Meaning | Retention |
|---|---|---|---|---|
| `counterparty_id` | UUIDv4 PK | NOT NULL | Primary identifier for the counterparty record | 7 years |
| `counterparty_name` | varchar(256) | NOT NULL | Legal name of the counterparty | 7 years |
| `counterparty_type` | varchar(64) | NOT NULL | Type code: `INSTITUTION`, `VENDOR`, `REGULATOR`, `CORRESPONDENT` | 7 years |
| `lei_code` | varchar(20) | NULLABLE | Legal Entity Identifier, where applicable | 7 years |
| `jurisdiction` | varchar(64) | NOT NULL | Primary jurisdiction of the counterparty | 7 years |
| `entitlement_array` | jsonb | NOT NULL | JSON array of sovereign entitlements granted | 7 years |
| `risk_score` | smallint | NOT NULL | VendorRiskScoring result (0–100) | 7 years |
| `kyc_aml_ref` | varchar(256) | NOT NULL | Reference to KYC/AML clearance artefact | 7 years |
| `registration_status` | varchar(32) | NOT NULL | `PENDING`, `ACTIVE`, `SUSPENDED`, `DEREGISTERED` | 7 years |
| `anchor_tx_id` | varchar(128) | NULLABLE | KoreChain anchor transaction reference | 7 years |
| `anchor_pending` | boolean | DEFAULT true | True if KoreChain anchor SLO not yet met | 7 years |
| `registered_at` | timestamptz | NOT NULL | Timestamp of initial registration | 7 years |
| `last_reviewed_at` | timestamptz | NULLABLE | Timestamp of most recent entitlement review | 7 years |

#### 4.2.3 Sovereign API Surfaces

```
GET  /v1/administrative/counterparty-registry/status
     Returns: registry health and last-compaction timestamp.

GET  /v1/administrative/counterparty-registry/{counterparty_id}/record
     Returns: full counterparty record including entitlements, risk score, and anchor reference.

POST /v1/administrative/counterparty-registry/register
     Body: { "counterparty_name": "...", "counterparty_type": "VENDOR", "jurisdiction": "ZA", "kyc_aml_ref": "..." }
     Returns: pending registration record; triggers KYC/AML workflow and VendorRiskScoring.

POST /v1/administrative/counterparty-registry/{counterparty_id}/update-entitlements
     Body: { "entitlement_array": [...], "authorising_ref": "..." }
     Returns: updated record; triggers re-signing and KoreChain anchor update.

POST /v1/administrative/counterparty-registry/{counterparty_id}/suspend
     Body: { "reason": "...", "authorising_ref": "..." }
     Returns: suspension confirmation; corridor access revoked within 30 seconds.

GET  /v1/administrative/counterparty-registry/query
     Params: ?type=VENDOR&status=ACTIVE&jurisdiction=ZA
     Returns: filtered list of counterparty records matching query.

GET  /v1/administrative/counterparty-registry/{counterparty_id}/audit-trail
     Returns: paginated list of all lifecycle events for the counterparty, in anchor order.
```

#### 4.2.4 Concept Coverage with Worked Examples

**What an Orientation Candidate Does with CounterpartyRegistry**

The Orientation candidate's primary interaction with the `CounterpartyRegistry` is: registering a sandbox test counterparty, querying the registry to locate an existing record, updating an entitlement array within scope, and producing a registry evidence artefact in response to a panel request.

*Registering a sandbox counterparty.* The candidate submits a registration request for a test vendor in the sandbox corridor:

```bash
korecli counterparty register \
  --corridor corridor:sandbox:administrative-or \
  --name "Sovereign Test Vendor Pty Ltd" \
  --type VENDOR \
  --jurisdiction ZA \
  --kyc-aml-ref kyc:sandbox:svtp:20260429 \
  --attested-by persona:kn:sandbox:administrative:or:candidate-042 \
  --out ./evidence/counterparty/registration.json
```

The returned record will have `registration_status=PENDING` until the KYC/AML workflow completes and the VendorRiskScoring engine assigns a score. The candidate monitors progress:

```bash
korecli counterparty status \
  --counterparty-id $(jq -r .counterparty_id ./evidence/counterparty/registration.json) \
  --corridor corridor:sandbox:administrative-or
```

Once `registration_status=ACTIVE`, the candidate verifies the KoreChain anchor and files the `anchor_tx_id` in the evidence bundle.

*Querying the registry.* When a panel asks the candidate to locate a specific counterparty record, the candidate uses:

```bash
korecli counterparty query \
  --corridor corridor:sandbox:administrative-or \
  --filters '{"counterparty_type":"VENDOR","registration_status":"ACTIVE"}' \
  --out ./evidence/counterparty/query-result.json
```

The candidate then identifies the target counterparty in the result set and retrieves its full record.

*Panel Defence Pattern for CounterpartyRegistry*

When asked to defend a `CounterpartyRegistry` operation, the candidate states: "The `CounterpartyRegistry` is the canonical registry of counterparties with sovereign entitlements. Its function is to ensure that no counterparty operates on the administrative corridor with implicit entitlements. Every entitlement is explicit, documented, LICK-signed, and anchored to KoreChain. The failure mode it guards against is unregistered counterparty access — a violation of ISO 30301 and, where personal data is involved, of GDPR/POPIA."


### 4.3 TreatyManifest

#### 4.3.1 Purpose and Charter

The `TreatyManifest` is the signed treaty document that binds a counterparty to the Kore Nation. It is hosted in KoreVault (records). A `TreatyManifest` is the formal sovereign instrument by which a treaty relationship is created, recorded, and archived. Without a ratified `TreatyManifest`, no treaty-derived rights or obligations are enforceable on the administrative corridor.

The `TreatyManifest` satisfies the third sovereign pillar: *Treaty administration and counterparty registry.* It does so by creating a single, immutable, cryptographically verifiable record of the treaty terms, the signing parties, and the effective dates. The `TreatyManifest` is signed by both the Kore Nation's Administrative Secretary (at minimum Practitioner tier) and the counterparty's authorised representative, and co-signed by the Corridor Chamber before it takes effect.

At the Orientation tier, candidates learn to locate an existing `TreatyManifest` in the KoreVault record set, to explain its structure and legal standing, and to identify a `TreatyManifest` that requires attention (e.g., one that is approaching expiry or whose counterparty has been suspended). They do not hold the authority to create or ratify `TreatyManifest` records at this tier.

The LICK signing floor for `TreatyManifest` records is HMAC-SHA256. For treaties involving cross-border obligations or personal data transfers, the sovereign ceiling is RSA-4096 under HSM control. The candidate must know which signing tier applies to which treaty class.

#### 4.3.2 Canonical Data Model

| Field | Type | Constraint | Meaning | Retention |
|---|---|---|---|---|
| `treaty_id` | UUIDv4 PK | NOT NULL | Primary identifier for the treaty record | 7 years |
| `treaty_title` | varchar(256) | NOT NULL | Human-readable title of the treaty instrument | 7 years |
| `treaty_class` | varchar(64) | NOT NULL | Class code: `BILATERAL`, `MULTILATERAL`, `DATA_TRANSFER`, `CORRESPONDENT` | 7 years |
| `counterparty_id` | UUIDv4 FK | NOT NULL | Reference to `CounterpartyRegistry` entry | 7 years |
| `effective_from` | date | NOT NULL | Treaty effective date | 7 years |
| `effective_to` | date | NULLABLE | Treaty expiry date; NULL for open-ended treaties | 7 years |
| `kn_signatory_ref` | varchar(128) | NOT NULL | KoreID persona reference of Kore Nation signatory | 7 years |
| `counterparty_signatory_ref` | varchar(128) | NOT NULL | Reference to counterparty's authorised signatory | 7 years |
| `chamber_ratification_ref` | varchar(256) | NULLABLE | Corridor Chamber ratification artefact reference | 7 years |
| `ratification_status` | varchar(32) | NOT NULL | `DRAFT`, `PENDING_CHAMBER`, `RATIFIED`, `EXPIRED`, `REVOKED` | 7 years |
| `lick_signature` | varchar(512) | NOT NULL | LICK signature over treaty payload | 7 years |
| `anchor_tx_id` | varchar(128) | NULLABLE | KoreChain anchor transaction reference | 7 years |
| `anchor_pending` | boolean | DEFAULT true | True if KoreChain anchor SLO not yet met | 7 years |
| `recorded_at` | timestamptz | NOT NULL | Timestamp of database capture | 7 years |

#### 4.3.3 Sovereign API Surfaces

```
GET  /v1/administrative/treaty-manifest/status
     Returns: KoreVault TreatyManifest service health and compaction status.

GET  /v1/administrative/treaty-manifest/{treaty_id}/record
     Returns: full TreatyManifest record including ratification status and anchor reference.

GET  /v1/administrative/treaty-manifest/query
     Params: ?counterparty_id=<uuid>&status=RATIFIED&class=BILATERAL
     Returns: filtered list of TreatyManifest records matching query.

POST /v1/administrative/treaty-manifest/create
     Body: { "treaty_title": "...", "treaty_class": "BILATERAL", "counterparty_id": "...", ... }
     Returns: draft TreatyManifest record; requires Chamber ratification before effect.

POST /v1/administrative/treaty-manifest/{treaty_id}/submit-for-ratification
     Body: { "submitting_ref": "...", "kn_signatory_ref": "..." }
     Returns: updated record with ratification_status=PENDING_CHAMBER.

GET  /v1/administrative/treaty-manifest/{treaty_id}/audit-trail
     Returns: paginated list of all lifecycle events for the treaty, in anchor order.
```

#### 4.3.4 Concept Coverage with Worked Examples

**What an Orientation Candidate Does with TreatyManifest**

The Orientation candidate locates, inspects, and reports on existing `TreatyManifest` records. The candidate does not create or ratify treaties. The primary skills examined are: locating a treaty by counterparty or class, reading its ratification status and expiry, and producing an evidence artefact.

*Locating a treaty for a known counterparty:*

```bash
korecli treaty-manifest query \
  --corridor corridor:sandbox:administrative-or \
  --counterparty-id $(jq -r .counterparty_id ./evidence/counterparty/registration.json) \
  --status RATIFIED \
  --out ./evidence/treaty/query-result.json
```

*Reading treaty detail and checking expiry:*

```bash
korecli treaty-manifest record \
  --treaty-id $(jq -r '.[0].treaty_id' ./evidence/treaty/query-result.json) \
  --corridor corridor:sandbox:administrative-or \
  --out ./evidence/treaty/treaty-record.json
```

The candidate then reports: `effective_to` date, `ratification_status`, `chamber_ratification_ref`, and `anchor_tx_id`. Any treaty with `effective_to` within 30 days is flagged for renewal. Any treaty with `ratification_status` other than `RATIFIED` is flagged for immediate attention.

**Panel Defence Pattern for TreatyManifest**

"The `TreatyManifest` is the signed treaty document that binds a counterparty to the Kore Nation. It is ratified by the Corridor Chamber and anchored to KoreChain. Its purpose is to make treaty obligations enforceable and verifiable. Without a ratified `TreatyManifest`, no treaty-derived entitlements are valid. GDPR/POPIA governs this instrument where personal data processing rights are conferred by the treaty. An expired or unratified treaty manifests as a GDPR/POPIA processing authority gap."


### 4.4 VendorOnboardingDossier

#### 4.4.1 Purpose and Charter

The `VendorOnboardingDossier` is the complete onboarding dossier for a vendor, containing KYC/AML clearance evidence, attestations, risk assessments, and the signed onboarding agreement. It is managed across KoreID (admin plane) and KoreNation (administrative fabric). The `VendorOnboardingDossier` is the evidentiary artefact that proves a vendor's onboarding was conducted with due diligence, regulatory compliance, and sovereign discipline.

The `VendorOnboardingDossier` satisfies the fourth sovereign pillar: *Separation of duties between ADM and TEC/GOV.* It does so by establishing a documented, reviewable audit trail for every vendor onboarding decision that is entirely within the ADM domain — separate from any TEC infrastructure provisioning or GOV policy decision. The ADM operator who assembles the dossier is personally accountable, under Bond of Honour, for its completeness and accuracy.

A complete `VendorOnboardingDossier` contains: vendor identity documentation, KYC clearance from an approved provider, AML screening record, `VendorRiskScoring` result with narrative, sovereign onboarding agreement (signed by both parties), data processing agreement where applicable, and the Kore Nation Administrative Secretary's sign-off. Incomplete dossiers are rejected by KoreNation's onboarding workflow and returned to the submitting ADM operator with a deficiency notice.

The minimum retention period for a `VendorOnboardingDossier` is seven years from the vendor's deregistration date — not from the onboarding date. This is because regulatory bodies and Bond Court may require the complete dossier at any point during the vendor relationship and for seven years thereafter.

#### 4.4.2 Canonical Data Model

| Field | Type | Constraint | Meaning | Retention |
|---|---|---|---|---|
| `dossier_id` | UUIDv4 PK | NOT NULL | Primary identifier for the dossier | 7 years post-deregistration |
| `vendor_counterparty_id` | UUIDv4 FK | NOT NULL | Reference to `CounterpartyRegistry` vendor entry | 7 years post-deregistration |
| `kyc_clearance_ref` | varchar(256) | NOT NULL | KYC clearance artefact reference | 7 years post-deregistration |
| `aml_screening_ref` | varchar(256) | NOT NULL | AML screening result reference | 7 years post-deregistration |
| `vendor_risk_score` | smallint | NOT NULL | VendorRiskScoring result (0–100) | 7 years post-deregistration |
| `risk_narrative` | text | NOT NULL | Narrative explanation of risk score and controls | 7 years post-deregistration |
| `onboarding_agreement_ref` | varchar(256) | NOT NULL | Signed onboarding agreement artefact reference | 7 years post-deregistration |
| `data_processing_agreement_ref` | varchar(256) | NULLABLE | Signed DPA reference, required where personal data processed | 7 years post-deregistration |
| `admin_secretary_sign_ref` | varchar(256) | NOT NULL | Administrative Secretary sign-off artefact | 7 years post-deregistration |
| `dossier_status` | varchar(32) | NOT NULL | `DRAFT`, `SUBMITTED`, `DEFICIENCY_NOTICE`, `APPROVED`, `REJECTED` | 7 years post-deregistration |
| `deficiency_notes` | text | NULLABLE | Deficiency notice content, if applicable | 7 years post-deregistration |
| `lick_signature` | varchar(512) | NOT NULL | LICK signature over complete dossier hash | 7 years post-deregistration |
| `anchor_tx_id` | varchar(128) | NULLABLE | KoreChain anchor transaction reference | 7 years post-deregistration |
| `submitted_at` | timestamptz | NULLABLE | Timestamp of submission for review | 7 years post-deregistration |
| `approved_at` | timestamptz | NULLABLE | Timestamp of approval | 7 years post-deregistration |

#### 4.4.3 Sovereign API Surfaces

```
GET  /v1/administrative/vendor-onboarding/status
     Returns: onboarding workflow service health and queue depth.

POST /v1/administrative/vendor-onboarding/initiate
     Body: { "vendor_counterparty_id": "...", "initiating_ref": "..." }
     Returns: new VendorOnboardingDossier record in DRAFT status.

POST /v1/administrative/vendor-onboarding/{dossier_id}/upload-document
     Body: { "document_class": "KYC_CLEARANCE", "document_ref": "..." }
     Returns: updated dossier with document reference recorded.

POST /v1/administrative/vendor-onboarding/{dossier_id}/submit
     Body: { "submitting_ref": "...", "attestation": "..." }
     Returns: dossier with status=SUBMITTED; triggers review workflow.

GET  /v1/administrative/vendor-onboarding/{dossier_id}/record
     Returns: full dossier record including all document references, status, and deficiency notes.

GET  /v1/administrative/vendor-onboarding/{dossier_id}/audit-trail
     Returns: paginated list of all lifecycle events for the dossier, in anchor order.

POST /v1/administrative/vendor-onboarding/{dossier_id}/respond-to-deficiency
     Body: { "remediation_ref": "...", "responding_ref": "..." }
     Returns: updated dossier with remediation record and re-submission status.
```

#### 4.4.4 Concept Coverage with Worked Examples

**What an Orientation Candidate Does with VendorOnboardingDossier**

The Orientation candidate's interaction with the `VendorOnboardingDossier` focuses on initiating a dossier, uploading required documents, submitting for review, and responding to a simulated deficiency notice.

*Initiating a dossier for the sandbox test vendor:*

```bash
korecli vendor-onboarding initiate \
  --corridor corridor:sandbox:administrative-or \
  --vendor-counterparty-id $(jq -r .counterparty_id ./evidence/counterparty/registration.json) \
  --initiating-ref persona:kn:sandbox:administrative:or:candidate-042 \
  --out ./evidence/dossier/dossier-init.json
```

*Uploading documents:*

```bash
korecli vendor-onboarding upload-document \
  --dossier-id $(jq -r .dossier_id ./evidence/dossier/dossier-init.json) \
  --corridor corridor:sandbox:administrative-or \
  --document-class KYC_CLEARANCE \
  --document-ref kyc:sandbox:svtp:20260429:clearance \
  --out ./evidence/dossier/kyc-upload.json
```

The candidate repeats the upload for `AML_SCREENING`, `ONBOARDING_AGREEMENT`, and where a data processing agreement is required, `DATA_PROCESSING_AGREEMENT`. A dossier missing any required document class cannot be submitted.

*Responding to a deficiency notice:* If the review workflow returns `dossier_status=DEFICIENCY_NOTICE`, the candidate reads the `deficiency_notes` field, rectifies the identified gap, and responds:

```bash
korecli vendor-onboarding respond-to-deficiency \
  --dossier-id $(jq -r .dossier_id ./evidence/dossier/dossier-init.json) \
  --corridor corridor:sandbox:administrative-or \
  --remediation-ref "remediation:sandbox:svtp:20260429:aml-update" \
  --responding-ref persona:kn:sandbox:administrative:or:candidate-042 \
  --out ./evidence/dossier/deficiency-response.json
```

**Panel Defence Pattern for VendorOnboardingDossier**

"The `VendorOnboardingDossier` is the complete onboarding record for a vendor, containing KYC/AML clearance, risk assessment, attestations, and the signed onboarding agreement. It satisfies the separation-of-duties pillar by keeping all vendor onboarding evidence within the ADM domain, separate from TEC and GOV operations. BCBS 230 requires that every vendor relationship be supported by documented risk assessment. A missing or incomplete dossier is a BCBS 230 finding and a potential POPIA violation if a data processing agreement was not obtained."


### 4.5 RecordsLedger

#### 4.5.1 Purpose and Charter

The `RecordsLedger` is the long-term cryptographic archive of sovereign records on the administrative corridor. It is hosted in KoreNation (administrative fabric) and KoreVault (records). The `RecordsLedger` is the definitive repository for all sovereign administrative records: correspondence, decisions, attestations, escalation records, Board filings, and any other document whose sovereign standing depends on its archive fidelity.

The `RecordsLedger` satisfies the fifth sovereign pillar: *Administrative reporting cadence and audit trail.* It does so by maintaining an immutable, anchored, and retention-managed sequence of records. Every record in the `RecordsLedger` is LICK-signed at entry and anchored to KoreChain within the 90-second SLO. No record may be deleted before its retention class obligation expires. No record may be amended without `AdministrativeReviewQuorum` sign-off.

The `RecordsLedger` enforces the `RetentionSchedule` — a document class-based table that specifies the minimum retention period for each record type. The minimum retention period for all administrative records is seven years. Certain record classes (treaty instruments, Bond Court filings, GDPR data-subject request records) carry extended retention obligations of up to 30 years.

At the Orientation tier, candidates learn to file records in the ledger, query records by class and date, verify anchor status, and produce a retention compliance evidence artefact. They do not hold the authority to amend or delete records — those operations require Practitioner tier with `AdministrativeReviewQuorum` sign-off.

#### 4.5.2 Canonical Data Model

| Field | Type | Constraint | Meaning | Retention |
|---|---|---|---|---|
| `record_id` | UUIDv4 PK | NOT NULL | Primary identifier for the record | Per RetentionSchedule |
| `record_class` | varchar(64) | NOT NULL | Class code from RetentionSchedule (e.g., `CORRESPONDENCE`, `DECISION`, `ATTESTATION`, `BOND_COURT_FILING`) | Per RetentionSchedule |
| `record_title` | varchar(256) | NOT NULL | Human-readable record title | Per RetentionSchedule |
| `record_body_ref` | varchar(512) | NOT NULL | Reference to signed record body artefact | Per RetentionSchedule |
| `filing_persona_ref` | varchar(128) | NOT NULL | KoreID persona reference of filing ADM operator | Per RetentionSchedule |
| `corridor_ref` | varchar(64) | NOT NULL | Corridor for which the record is filed | Per RetentionSchedule |
| `retention_class` | varchar(32) | NOT NULL | Retention class from RetentionSchedule (`STANDARD_7Y`, `EXTENDED_30Y`, `PERMANENT`) | Per RetentionSchedule |
| `expires_at` | date | NULLABLE | Earliest date on which the record may be disposed | Per RetentionSchedule |
| `lick_signature` | varchar(512) | NOT NULL | LICK signature over record payload hash | Per RetentionSchedule |
| `anchor_tx_id` | varchar(128) | NULLABLE | KoreChain anchor transaction reference | Per RetentionSchedule |
| `anchor_pending` | boolean | DEFAULT true | True if KoreChain anchor SLO not yet met | Per RetentionSchedule |
| `filed_at` | timestamptz | NOT NULL | Timestamp of filing | Per RetentionSchedule |
| `amendment_log` | jsonb | NOT NULL DEFAULT '[]' | Array of amendment event references with quorum sign-offs | Per RetentionSchedule |

#### 4.5.3 Sovereign API Surfaces

```
GET  /v1/administrative/records-ledger/status
     Returns: ledger health, last compaction timestamp, and pending-anchor count.

POST /v1/administrative/records-ledger/file
     Body: { "record_class": "CORRESPONDENCE", "record_title": "...", "record_body_ref": "...", "retention_class": "STANDARD_7Y" }
     Returns: filed record with record_id, lick_signature, and anchor_tx_id once SLO met.

GET  /v1/administrative/records-ledger/{record_id}/record
     Returns: full record detail including retention class, anchor status, and amendment log.

GET  /v1/administrative/records-ledger/query
     Params: ?record_class=CORRESPONDENCE&corridor_ref=corridor:sandbox:administrative-or&filed_after=2026-01-01
     Returns: filtered list of records matching query, in anchor order.

GET  /v1/administrative/records-ledger/{record_id}/retention-status
     Returns: retention class, expires_at, and whether the record is within the retention window.

GET  /v1/administrative/records-ledger/retention-compliance-report
     Params: ?corridor_ref=corridor:sandbox:administrative-or&as_of=2026-04-29
     Returns: retention compliance summary including counts by class and any records approaching expiry.

POST /v1/administrative/records-ledger/{record_id}/flag-for-review
     Body: { "reason": "...", "flagging_ref": "..." }
     Returns: flag acknowledgement; triggers AdministrativeReviewQuorum workflow.
```

#### 4.5.4 Concept Coverage with Worked Examples

**What an Orientation Candidate Does with RecordsLedger**

The Orientation candidate files records, queries the ledger, checks retention status, and produces compliance evidence.

*Filing a record:*

```bash
korecli records-ledger file \
  --corridor corridor:sandbox:administrative-or \
  --record-class CORRESPONDENCE \
  --record-title "Onboarding Confirmation: Sovereign Test Vendor Pty Ltd" \
  --record-body-ref "correspondence:sandbox:svtp:20260429:onboarding-conf" \
  --retention-class STANDARD_7Y \
  --filing-persona persona:kn:sandbox:administrative:or:candidate-042 \
  --out ./evidence/records/filing-result.json
```

The candidate verifies the anchor within 90 seconds and records the `anchor_tx_id` in the evidence bundle.

*Querying the ledger:*

```bash
korecli records-ledger query \
  --corridor corridor:sandbox:administrative-or \
  --record-class CORRESPONDENCE \
  --filed-after 2026-04-01 \
  --out ./evidence/records/query-result.json
```

*Checking retention status for a specific record:*

```bash
korecli records-ledger retention-status \
  --record-id $(jq -r .record_id ./evidence/records/filing-result.json) \
  --corridor corridor:sandbox:administrative-or \
  --out ./evidence/records/retention-status.json
```

The output shows `retention_class=STANDARD_7Y`, `expires_at=2033-04-29`, and `anchor_tx_id` confirmed. The candidate includes this output in the evidence bundle as proof of ISO 30301 compliance.

**Panel Defence Pattern for RecordsLedger**

"The `RecordsLedger` is the long-term cryptographic archive of sovereign administrative records. Every record filed in the ledger is LICK-signed and anchored to KoreChain within 90 seconds of filing. The retention class governs the minimum period for which the record must be preserved — at minimum seven years for all administrative records. ISO 30301 requires that records management systems be governed and auditable. The `RecordsLedger` satisfies this by providing an anchor trail that allows any record to be verified as to its filing time, filing persona, and unchanged content."


### 4.6 AdministrativeReviewQuorum

#### 4.6.1 Purpose and Charter

The `AdministrativeReviewQuorum` is the collective of ADM signatories whose agreement is required before certain record actions may proceed. It is hosted in KoreVault (records). The quorum model enforces the separation-of-duties principle for high-consequence actions: no single ADM operator may unilaterally amend, delete, reclassify, or restrict access to a sovereign record. Such actions require the sign-off of a minimum number of qualified ADM signatories, recorded as a quorum event in KoreVault.

The `AdministrativeReviewQuorum` satisfies the sixth sovereign pillar: *Escalation paths to Sovereign Auditor / Bond Court.* It does so by providing a formal collective decision-making structure that stands between the corridor and its records. When a quorum cannot be convened — for example, because too few qualified signatories are available, or because a conflict of interest disqualifies members — the matter escalates automatically to the Sovereign Auditor, and if not resolved there, to Bond Court.

The quorum composition requirements at the Orientation tier are: minimum three ADM principals at Practitioner tier or above, of whom at least one holds the `entitlement:administrative:quorum:chair` entitlement. Orientation candidates may observe quorum sessions and may produce evidentiary artefacts, but they do not vote and do not sign quorum records.

The quorum decision is LICK-signed by each participating signatory and anchored to KoreChain as a collective artefact. The quorum record includes: the matter being decided, the list of signatories with their individual LICK signatures, the quorum outcome, and the KoreChain anchor reference.

#### 4.6.2 Canonical Data Model

| Field | Type | Constraint | Meaning | Retention |
|---|---|---|---|---|
| `quorum_id` | UUIDv4 PK | NOT NULL | Primary identifier for the quorum event | 7 years |
| `matter_ref` | varchar(256) | NOT NULL | Reference to the record or matter under review | 7 years |
| `matter_class` | varchar(64) | NOT NULL | `AMENDMENT`, `DELETION`, `RECLASSIFICATION`, `ACCESS_RESTRICTION` | 7 years |
| `quorum_threshold` | smallint | NOT NULL | Minimum number of signatories required | 7 years |
| `signatory_array` | jsonb | NOT NULL | JSON array of signatory objects with persona_ref and lick_signature | 7 years |
| `quorum_outcome` | varchar(32) | NOT NULL | `APPROVED`, `REJECTED`, `DEFERRED`, `ESCALATED` | 7 years |
| `outcome_reason` | text | NULLABLE | Narrative outcome reason | 7 years |
| `chair_ref` | varchar(128) | NOT NULL | KoreID persona reference of quorum chair | 7 years |
| `convened_at` | timestamptz | NOT NULL | Timestamp of quorum convening | 7 years |
| `resolved_at` | timestamptz | NULLABLE | Timestamp of quorum resolution | 7 years |
| `escalation_ref` | varchar(256) | NULLABLE | Sovereign Auditor or Bond Court escalation reference, if escalated | 7 years |
| `anchor_tx_id` | varchar(128) | NULLABLE | KoreChain anchor transaction reference | 7 years |
| `anchor_pending` | boolean | DEFAULT true | True if KoreChain anchor SLO not yet met | 7 years |

#### 4.6.3 Sovereign API Surfaces

```
GET  /v1/administrative/review-quorum/status
     Returns: quorum service health and pending-quorum count.

POST /v1/administrative/review-quorum/convene
     Body: { "matter_ref": "...", "matter_class": "AMENDMENT", "quorum_threshold": 3, "chair_ref": "..." }
     Returns: new quorum record in PENDING status with quorum_id.

POST /v1/administrative/review-quorum/{quorum_id}/sign
     Body: { "signatory_ref": "...", "lick_signature": "...", "vote": "APPROVE" }
     Returns: updated quorum record with signatory added; resolves automatically when threshold met.

GET  /v1/administrative/review-quorum/{quorum_id}/record
     Returns: full quorum record including signatory array, outcome, and anchor reference.

POST /v1/administrative/review-quorum/{quorum_id}/escalate
     Body: { "escalation_reason": "...", "escalating_ref": "..." }
     Returns: quorum record with outcome=ESCALATED and escalation_ref populated.

GET  /v1/administrative/review-quorum/query
     Params: ?matter_class=AMENDMENT&outcome=APPROVED&corridor_ref=corridor:sandbox:administrative-or
     Returns: filtered list of resolved quorum records matching query.

GET  /v1/administrative/review-quorum/{quorum_id}/audit-trail
     Returns: paginated list of all lifecycle events for the quorum, in anchor order.
```

#### 4.6.4 Concept Coverage with Worked Examples

**What an Orientation Candidate Does with AdministrativeReviewQuorum**

At the Orientation tier, the candidate's interaction with the `AdministrativeReviewQuorum` is observational and evidentiary: the candidate observes a quorum session, records the quorum evidence artefacts, and can query completed quorum records to produce evidence for a panel.

*Querying completed quorum records:*

```bash
korecli review-quorum query \
  --corridor corridor:sandbox:administrative-or \
  --matter-class AMENDMENT \
  --outcome APPROVED \
  --out ./evidence/quorum/query-result.json
```

*Retrieving a specific quorum record:*

```bash
korecli review-quorum record \
  --quorum-id $(jq -r '.[0].quorum_id' ./evidence/quorum/query-result.json) \
  --corridor corridor:sandbox:administrative-or \
  --out ./evidence/quorum/quorum-record.json
```

The candidate then identifies: the `matter_ref` (what was decided), the `signatory_array` (who signed and in what capacity), the `quorum_outcome`, and the `anchor_tx_id`. All four elements are required for a complete quorum evidence artefact.

*Identifying a quorum shortfall scenario:* In a simulated scenario where `quorum_threshold=3` but only two signatories are available, the candidate observes that the quorum cannot resolve and must be escalated. The candidate describes the escalation path: Sovereign Auditor review, and if unresolved within the time-bound, Bond Court referral.

**Panel Defence Pattern for AdministrativeReviewQuorum**

"The `AdministrativeReviewQuorum` is the collective of ADM signatories whose agreement is required for high-consequence record actions such as amendment, deletion, or reclassification. It enforces the separation-of-duties pillar by preventing any single operator from unilaterally altering sovereign records. BCBS 230 requires collective oversight of operational risk decisions. A quorum shortfall — where threshold cannot be met — triggers automatic escalation to the Sovereign Auditor and, if unresolved, to Bond Court."

## 5. Compliance and Regulatory Framework

### 5.1 ISO 9001 — Quality Management System Obligations

ISO 9001 establishes requirements for a quality management system (QMS) in which an organisation demonstrates its ability to consistently provide services that meet customer and applicable statutory and regulatory requirements. On the Administrative Family corridor, ISO 9001 manifests in documented process controls, measurable process performance, evidence of continual improvement, and corrective action management.

**Clause 4 — Context of the Organisation.** The Administrative Family corridor operator must understand the internal and external issues relevant to its purpose and how they affect its ability to achieve the intended outcomes of the QMS. At the Orientation tier, this means understanding the sovereign purpose of the corridor (fiduciary administration) and the external regulatory context (GDPR/POPIA, ISO 30301, BCBS 230).

**Clause 7 — Support.** ISO 9001 Clause 7 requires that the organisation determine and provide the resources needed to establish, implement, maintain, and continually improve the QMS. On this corridor, the primary resources are: qualified ADM principals with valid `RoleClaim(ADM)` claims, documented procedures (this handbook and the runbook), and the KoreNation / KoreVault infrastructure. An operator who acts without a valid claim or without following documented procedures is in breach of Clause 7.

**Clause 8 — Operation.** ISO 9001 Clause 8 requires planning and control of the processes needed to meet requirements. On this corridor, this means following the documented procedures for counterparty registration, vendor onboarding, treaty administration, and records filing. The candidate must recognise that deviation from documented procedure is a ISO 9001 finding, not merely an operational preference.

**Clause 9 — Performance Evaluation.** ISO 9001 Clause 9 requires monitoring, measurement, analysis, and evaluation of the QMS. On this corridor, this is implemented by the `RecordsLedger` audit trail, the `AdminAttestation` cycle, and the quarterly quality review conducted by the Administrative Secretary. Orientation candidates must know how to retrieve performance evidence from the ledger.

**Clause 10 — Improvement.** ISO 9001 Clause 10 requires that the organisation improve the QMS continually. On this corridor, improvement evidence is the corrective action log — a structured record of process failures, root cause analyses, and controls improvements. Orientation candidates may be asked in examination to describe how a specific corridor failure would be captured as a corrective action record.

**Orientation obligations under ISO 9001.**

1. Follow all documented procedures as written; escalate deviations rather than improvising.
2. Produce machine-verifiable evidence artefacts for every process step.
3. Know the corrective action escalation path: corridor operator → Lead Faculty → Administrative Secretary → Board of Examiners.
4. Recognise ISO 9001 clause references in examination questions and match them to corridor obligations.

### 5.2 ISO 30301 — Records Management System Obligations

ISO 30301 establishes requirements for a management system for records (MSR). It specifies what an organisation must do to create and maintain records that constitute reliable and authoritative evidence of its activities. On the Administrative Family corridor, ISO 30301 governs every record filed in the `RecordsLedger`, the `RetentionSchedule`, and the KoreVault archival infrastructure.

**Requirement 4 — Context of the Organisation.** ISO 30301 requires that the organisation understand its records management context, including regulatory and legal requirements. On this corridor, the context includes: seven-year minimum retention (sovereign mandate), extended retention for treaty and Bond Court records, and data protection obligations for records containing personal data.

**Requirement 6 — Planning.** ISO 30301 requires that the organisation plan for records creation, capture, and management across all processes. The `RecordsLedger` implements this requirement through its document class taxonomy and `RetentionSchedule`. Every record entered in the ledger is assigned a class that determines its retention period and disposal authority.

**Requirement 7 — Support.** ISO 30301 requires personnel competency for records management. At the Orientation tier, this competency is demonstrated by passing the credential examination. The `RoleClaim(ADM)` claim at the correct tier is the production equivalent of this competency attestation.

**Requirement 8 — Operation.** ISO 30301 requires that records processes be planned, implemented, and controlled. On this corridor, the operational controls are: LICK signing at filing, KoreChain anchoring within 90 seconds, retention class assignment, and `AdministrativeReviewQuorum` for record mutation. An Orientation candidate who files a record without a LICK signature is in breach of ISO 30301 Requirement 8.

**Requirement 9 — Performance Evaluation.** ISO 30301 requires monitoring of the records management system. On this corridor, this is implemented by the `RecordsLedger` retention compliance report and the periodic records management audit conducted by the Sovereign Auditor.

**Retention schedule — document class reference.**

| Document Class | Retention Period | Disposal Authority |
|---|---|---|
| `CORRESPONDENCE` | 7 years | Administrative Secretary |
| `DECISION` | 7 years | AdministrativeReviewQuorum |
| `ATTESTATION` | 7 years | Administrative Secretary |
| `VENDOR_ONBOARDING` | 7 years post-deregistration | AdministrativeReviewQuorum |
| `TREATY_INSTRUMENT` | 30 years | Bond Court |
| `BOND_COURT_FILING` | 30 years | Bond Court |
| `GDPR_DSAR_RECORD` | 30 years | Administrative Secretary + DPO |
| `POPIA_COMPLIANCE` | 30 years | Administrative Secretary + DPO |
| `INCIDENT_RECORD` | 10 years | Sovereign Auditor |

**Orientation obligations under ISO 30301.**

1. Assign the correct document class and retention class to every record filed.
2. Verify KoreChain anchor status after every filing operation.
3. Never delete or amend a record without `AdministrativeReviewQuorum` sign-off.
4. Report any record with `anchor_pending=true` beyond the compaction window to the invigilator.

### 5.3 GDPR and POPIA — Data Protection Obligations

The General Data Protection Regulation (GDPR) and the Protection of Personal Information Act (POPIA) are the primary data protection frameworks applicable to the Administrative Family corridor. GDPR applies to processing activities involving data subjects in the European Economic Area; POPIA applies to processing activities involving data subjects in South Africa. The Kore Nation treats both as co-applicable by default because the corridor operates across both jurisdictions.

**Lawful basis for processing.** Before processing any personal data on the corridor, the ADM operator must identify and record the lawful basis. On the Administrative Family corridor, the primary lawful bases are: contractual necessity (counterparty onboarding, vendor agreements), legal obligation (KYC/AML, record retention), and legitimate interest (fraud prevention, operational risk management). Personal data processed without a documented lawful basis is a GDPR/POPIA breach.

**Data subject rights.** GDPR Article 15–22 and POPIA Section 23 confer rights on data subjects including: the right of access (to a copy of their personal data), the right to rectification (correction of inaccurate data), the right to erasure (where applicable), the right to restriction of processing, the right to data portability, and the right to object. On the Administrative Family corridor, the `ConsentRegister` records consent events; the `PrivacyImpactAssessment` records PIAs for new datasets; and the `RecordsLedger` records data-subject request (DSAR) handling.

**Handling a data-subject request at Orientation tier.** When a data subject submits a request for access to their personal data, the Orientation candidate's role is to:

1. Log the DSAR in the `RecordsLedger` as a record of class `GDPR_DSAR_RECORD`.
2. Notify the Administrative Secretary and the Data Protection Officer (DPO) within 24 hours.
3. Do not release any personal data to any party before the DPO has confirmed the request's validity and the data subject's identity.
4. File all communications related to the DSAR in the `RecordsLedger` with a 30-year retention class.
5. Produce a DSAR handling evidence artefact for the panel.

**Data processing agreement obligations.** Where the corridor processes personal data on behalf of a counterparty (as data processor), a data processing agreement (DPA) must be in place before processing commences. The DPA is recorded in the `VendorOnboardingDossier` as `data_processing_agreement_ref`. A missing DPA is a GDPR Article 28 / POPIA Section 20 breach.

**Cross-border data transfers.** Any transfer of personal data to a third country or territory must be covered by an appropriate transfer mechanism (e.g., standard contractual clauses under GDPR, or a binding corporate rule under POPIA). The `TreatyManifest` may incorporate transfer mechanism references where treaty obligations involve cross-border data exchange. Orientation candidates must recognise when a treaty involves a cross-border data transfer and flag it for DPO review.

**Orientation obligations under GDPR/POPIA.**

1. Identify and record the lawful basis before processing personal data.
2. Log all data-subject requests in the `RecordsLedger` within 24 hours of receipt.
3. Notify the DPO of all DSARs and data incidents immediately.
4. Verify DPA presence in the `VendorOnboardingDossier` before vendor activation where personal data will be processed.
5. Flag any treaty involving cross-border personal data transfer for DPO review.
6. Never release personal data without DPO sign-off.

### 5.4 ISO 27005 — Information Security Risk Management Obligations

ISO 27005 provides guidelines for information security risk management in support of the requirements in ISO 27001. On the Administrative Family corridor, ISO 27005 governs vendor risk assessment, break-glass risk controls, and the handling of security incidents involving administrative records.

**Risk assessment process.** ISO 27005 requires a structured risk assessment process: context establishment, risk identification, risk analysis, risk evaluation, and risk treatment. On this corridor, the `VendorRiskScoring` engine implements risk identification and analysis for vendor onboarding decisions. The candidate must understand that a `VendorRiskScoring` result above the HIGH threshold (score ≥ 70) triggers mandatory escalation to the Sovereign Auditor before the `VendorOnboardingDossier` can be approved.

**Risk treatment options.** ISO 27005 recognises four risk treatment options: risk modification (controls), risk retention (acceptance), risk avoidance (ceasing the activity), and risk sharing (insurance, contractual transfer). On this corridor, the primary treatment for vendor-related risks is risk modification through the control framework described in the `VendorOnboardingDossier`. Risk avoidance is applicable when a vendor's risk score is above the CRITICAL threshold (score ≥ 90) — in this case, the onboarding is halted and the vendor is not activated.

**AdminBreakGlass.** The `AdminBreakGlass` primitive is an ISO 27005 risk control of last resort. It grants temporary elevated access to the administrative corridor in circumstances where normal access controls cannot accommodate an urgent administrative necessity. Every `AdminBreakGlass` invocation is logged, anchored, and reviewed by the Sovereign Auditor within 24 hours. Orientation candidates must know the `AdminBreakGlass` exists, when it is applicable, and why they are not authorised to invoke it. Unauthorised `AdminBreakGlass` invocation is a Bond of Honour breach.

**Orientation obligations under ISO 27005.**

1. Recognise when a `VendorRiskScoring` result requires escalation (score ≥ 70).
2. Know the `AdminBreakGlass` exists and understand the escalation path required before it may be invoked.
3. Report any suspected information security incident involving administrative records to the Lead Faculty immediately.
4. Understand that risk acceptance without documentation is not acceptable — every risk decision must produce a signed risk record.

### 5.5 BCBS 230 — Operational Risk Management Obligations

BCBS 230 provides principles for sound operational risk management in financial institutions. On the Administrative Family corridor, BCBS 230 governs the `AdminAttestation` cycle, the `AdministrativeReviewQuorum` composition, and all vendor onboarding risk controls.

**Principle 1 — Governance.** BCBS 230 Principle 1 requires that the board of directors and senior management establish an effective governance structure for operational risk. On the Administrative Family corridor, governance is provided by the Bond Court (supreme authority), the Sovereign Auditor (independent oversight), and the `AdministrativeReviewQuorum` (operational decision-making). Orientation candidates must understand how governance authority flows through these structures.

**Principle 2 — Risk management environment.** BCBS 230 Principle 2 requires a sound risk management environment including policies, procedures, and controls. On this corridor, the risk management environment is defined by the sovereign pillars, the `RetentionSchedule`, the `VendorRiskScoring` framework, and the documented procedures in this handbook and the runbook. A candidate who deviates from documented procedure is undermining the risk management environment.

**Principle 6 — Operational risk identification and assessment.** BCBS 230 Principle 6 requires that institutions identify and assess operational risks across all material business activities. On this corridor, the primary identification mechanism is the `VendorRiskScoring` engine; the primary assessment mechanism is the `VendorOnboardingDossier` review; and the primary aggregation mechanism is the quarterly operational risk report produced by the Administrative Secretary.

**Principle 7 — Operational risk monitoring.** BCBS 230 Principle 7 requires regular monitoring of operational risk profiles using management information systems. On this corridor, monitoring is implemented by the `RecordsLedger` audit trail, the Sentinel case monitoring system, and the `AdminAttestation` cycle.

**AdminAttestation cycle.** The `AdminAttestation` is a periodic attestation of ADM principal status and scope, required by BCBS 230 Principle 7 and the Kore Nation's internal governance framework. The attestation cycle is quarterly for active ADM principals. Each attestation must be signed by the attesting principal and countersigned by the Lead Faculty. An ADM principal whose attestation has lapsed is suspended from corridor access pending re-attestation. Orientation candidates complete their first attestation at credential issuance and annually thereafter.

**Orientation obligations under BCBS 230.**

1. Complete the `AdminAttestation` cycle on schedule; do not allow attestation to lapse.
2. Understand the governance hierarchy: Bond Court → Sovereign Auditor → AdministrativeReviewQuorum → ADM principal.
3. Know that quorum-based decisions are the BCBS 230 control for high-consequence record actions.
4. Recognise when a vendor risk assessment requires escalation and act accordingly.

## 6. Orientation Role Obligations

The following table defines the specific obligations of a candidate holding the `KN-RF-ADM` Orientation credential. These obligations are binding under Bond of Honour from the moment of credential issuance.

| Obligation code | Domain | Obligation statement | Regulatory anchor | Consequence of failure |
|---|---|---|---|---|
| ADM-ORI-OBL-01 | Identity | Hold a valid, unexpired `RoleClaim(ADM)` claim at all times when acting on the corridor. | ISO 9001 Clause 7 | Sentinel `CASE_OPEN`; corridor access suspended |
| ADM-ORI-OBL-02 | Records | File every record in the `RecordsLedger` with the correct document class and retention class. | ISO 30301 Requirement 8 | Retention compliance gap; ISO 30301 finding |
| ADM-ORI-OBL-03 | Records | Verify KoreChain anchor status after every filing operation; document anchor lag. | ISO 30301 Requirement 8 | Un-anchored record; evidentiary gap |
| ADM-ORI-OBL-04 | Records | Never amend or delete a ledger record without `AdministrativeReviewQuorum` sign-off. | BCBS 230 Principle 6 | Unilateral record action; Bond Court finding |
| ADM-ORI-OBL-05 | Counterparty | Register every counterparty in the `CounterpartyRegistry` before initiating any corridor operation involving that counterparty. | ISO 30301 Requirement 6 | Unregistered counterparty; GDPR/POPIA breach |
| ADM-ORI-OBL-06 | Vendor | Assemble a complete `VendorOnboardingDossier` — including KYC, AML, and DPA — before submitting for vendor activation. | BCBS 230 Principle 6 | Incomplete dossier; BCBS 230 finding |
| ADM-ORI-OBL-07 | Vendor | Escalate any `VendorRiskScoring` result ≥ 70 to the Lead Faculty before proceeding. | ISO 27005 risk assessment | Unauthorised high-risk activation; ISO 27005 finding |
| ADM-ORI-OBL-08 | Treaty | Confirm `TreatyManifest` ratification status before referencing a treaty in any corridor operation. | GDPR/POPIA Article 28 | Unratified treaty; GDPR/POPIA processing authority gap |
| ADM-ORI-OBL-09 | Data protection | Log every DSAR in the `RecordsLedger` within 24 hours of receipt and notify the DPO. | GDPR Article 12; POPIA Section 23 | GDPR/POPIA breach; regulator notification obligation |
| ADM-ORI-OBL-10 | Data protection | Verify DPA presence in `VendorOnboardingDossier` before vendor activation where personal data will be processed. | GDPR Article 28; POPIA Section 20 | Missing DPA; data protection breach |
| ADM-ORI-OBL-11 | Attestation | Complete the `AdminAttestation` cycle on the sovereign cadence; do not allow attestation to lapse. | BCBS 230 Principle 7 | Attestation lapse; corridor access suspended |
| ADM-ORI-OBL-12 | Quorum | Observe `AdministrativeReviewQuorum` sessions when designated; produce evidence artefacts as directed. | BCBS 230 Principle 1 | Incomplete quorum record; governance finding |
| ADM-ORI-OBL-13 | Escalation | Escalate any corridor anomaly, Sentinel `CASE_ELEVATED`, or suspected breach to the Lead Faculty immediately. | ISO 27005 risk treatment | Unreported incident; Bond of Honour breach |
| ADM-ORI-OBL-14 | Bond | Conduct all corridor operations under Bond of Honour absolute; personal accountability is not delegable. | Bond of Honour doctrine | Bond Court referral |
| ADM-ORI-OBL-15 | Evidence | Produce machine-verifiable evidence artefacts for every significant corridor action; assertion without artefact does not pass examination. | ISO 30301; ISO 9001 | Failed examination; production suspension |
| ADM-ORI-OBL-16 | LICK | Sign all submissions with the LICK HMAC-SHA256 floor key or higher; never use an unregistered key path. | Sovereign doctrine | Admission refusal; key revocation |
| ADM-ORI-OBL-17 | Retention | Apply the seven-year minimum retention period to all standard administrative records; apply extended periods per `RetentionSchedule` where applicable. | ISO 30301; sovereign mandate | Premature disposal; regulatory breach |
| ADM-ORI-OBL-18 | Separation | Do not seek or hold TEC or GOV entitlements concurrently with the `RoleClaim(ADM)` without documented Sovereign Auditor approval. | ADM pillar 4 | Separation of duties failure |
| ADM-ORI-OBL-19 | Re-attestation | Submit to the annual abbreviated re-attestation and the 24-month full renewal on schedule. | Credential policy | Credential lapse; corridor suspension |
| ADM-ORI-OBL-20 | Incident | Treat any `AdminBreakGlass` invocation as an immediate Sovereign Auditor notification event; never invoke without chain-of-command authorisation. | ISO 27005 | Unauthorised break-glass; Bond Court referral |

## 7. Failure-Mode Matrix

The following matrix provides a complete reference of failure modes, their defending disciplines, their regulatory anchors, and the expected candidate response at the Orientation tier.

| Failure Mode | Subsystem | Trigger | Immediate Consequence | Regulatory Anchor | Orientation Response |
|---|---|---|---|---|---|
| `RoleClaim(ADM)` expired | KoreID (admin plane) | Claim expiry timestamp passed | HTTP 401 at gateway; Sentinel `CASE_OPEN` | ISO 9001 Clause 7 | Invoke `POST /v1/administrative/roleclaim/renew`; notify invigilator |
| `RoleClaim(ADM)` revoked | KoreID (admin plane) | Revocation event recorded | HTTP 401 at gateway; blacklisted | ISO 9001 Clause 7 | Contact Lead Faculty; do not re-attempt |
| `RoleClaim(ADM)` scope insufficient | KoreID (admin plane) | Scope array does not cover requested operation | HTTP 403; Sentinel `CASE_OPEN` | ISO 9001 Clause 8 | Request scope extension; do not improvise workaround |
| `CounterpartyRegistry` entry missing | KoreNation | Counterparty not found in registry | Gateway admission refused | ISO 30301; GDPR/POPIA | Register counterparty before proceeding |
| `CounterpartyRegistry` entitlements incomplete | KoreNation | Entitlement array insufficient for operation | HTTP 403; Sentinel log | ISO 30301 | Update entitlements via Practitioner-tier operator |
| `CounterpartyRegistry` anchor gap | KoreNation | `anchor_tx_id=null` after SLO elapsed | Audit flag; compaction queue | ISO 30301 Requirement 8 | Document gap; trigger re-anchor via Lead Faculty |
| `TreatyManifest` unratified | KoreVault | `ratification_status ≠ RATIFIED` | Treaty-derived operations refused | GDPR/POPIA Article 28 | Halt operations; escalate to Administrative Secretary |
| `TreatyManifest` expired | KoreVault | `effective_to` date passed | Treaty-derived operations refused | GDPR/POPIA | Flag for renewal; halt dependent operations |
| `VendorOnboardingDossier` incomplete | KoreNation | Missing required document class | Submission rejected with deficiency notice | BCBS 230 Principle 6 | Obtain missing documents; respond to deficiency notice |
| `VendorOnboardingDossier` high risk score | KoreNation | `vendor_risk_score ≥ 70` | Activation blocked pending Sovereign Auditor review | ISO 27005 | Escalate to Lead Faculty; do not activate vendor |
| `VendorOnboardingDossier` missing DPA | KoreNation | `data_processing_agreement_ref=null` | Activation blocked | GDPR Article 28 | Obtain signed DPA before re-submission |
| `RecordsLedger` filing without anchor | KoreVault | `anchor_tx_id=null` after 90s | `anchor_pending=true`; audit flag | ISO 30301 Requirement 8 | Document delay; await compaction; escalate if > 5 minutes |
| `RecordsLedger` incorrect retention class | KoreVault | Class-retention mismatch | Retention compliance gap | ISO 30301 Requirement 6 | Raise quorum action to reclassify |
| `RecordsLedger` premature deletion attempt | KoreVault | Deletion before `expires_at` | Refused by KoreVault enforcer | ISO 30301 sovereign mandate | Halt; retain record; document the attempt |
| `AdministrativeReviewQuorum` shortfall | KoreVault | Fewer than `quorum_threshold` signatories | Quorum cannot resolve; action deferred | BCBS 230 Principle 1 | Escalate to Sovereign Auditor per quorum escalation path |
| `AdministrativeReviewQuorum` conflict of interest | KoreVault | Disqualified signatory in quorum panel | Quorum validity contested | BCBS 230 Principle 1 | Reconvene with unaffected signatories; document conflict |
| `AdminAttestation` lapse | KoreNation | Quarterly attestation not completed | Corridor access suspended | BCBS 230 Principle 7 | Complete attestation immediately; notify Lead Faculty |
| DSAR not logged within 24 hours | RecordsLedger | DSAR received but not filed within window | GDPR/POPIA response SLA breach | GDPR Article 12; POPIA Section 23 | Log immediately; notify DPO; document late filing |
| LICK signature below floor | KoreID | HMAC-SHA256 floor not met | Admission refused; Sentinel `CASE_OPEN` | Sovereign doctrine | Re-sign with current LICK key family; investigate key issue |
| Bond of Honour infraction | All | Observed misconduct or attribution gap | Immediate escalation to Board of Examiners | Bond of Honour absolute | Halt all operations; await Board direction |
'@

Write-Host "02-handbook.md written."
