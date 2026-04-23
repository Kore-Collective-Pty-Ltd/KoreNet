# KoreNet Certification Pathway Employer Matrix

**Publication.** KN-WP-101 · Certification · Employer Matrix
**Publisher.** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Framework.** Sovereign employer and registrar guidance — Kore Nation
**Status.** Production guidance for staffing, vacancy design, and pathway interpretation.

> *A credential proves what the candidate holds. The employer matrix clarifies what duty the institution may confidently assign.*

## 1. Abstract

The Kore Nation certification corpus already publishes the constitutional facts
of competence through level, track, role family, and named pathway doctrine.
Employers, registrars, and staffing planners still need one additional view:
an employer-readable quick-reference matrix that maps a public-facing role label
to the minimum sovereign credential combination required for safe production
assignment.

This paper provides that view. It does not create new credentials and it does
not weaken the fail-closed posture of the underlying doctrine. Instead, it
expresses the already-ratified pathway catalogue in staffing language that can
be used in vacancy notices, operator rosters, shift planning, corridor access
reviews, and registrar adjudication. Where the pathway paper defines what a
named pathway means, this employer matrix defines how an institution should use
that pathway when matching people to duty.

## 2. Scope & Positioning

This paper is the employer-facing companion to [certification-pathways.md](./certification-pathways.md).

| Dimension | Statement |
|---|---|
| Owned surface | Hiring matrix, staffing interpretation, duty-to-pathway quick mapping |
| Primary audience | Employers, registrars, staffing planners, corridor owners, operations leads |
| Authoritative inputs | KN-WP-022, KN-WP-023, KN-WP-024, KN-WP-100 |
| Non-goals | New credential creation, new role-family doctrine, public marketing badges |

## 3. Pathway Families

For employer use, the 42 published pathways group into five staffing families.

| Family | Included pathways | Staffing lens |
|---|---|---|
| Treasury & Settlement Operations | Treasury Operator; Correspondent Settlement Operator; Card Operations Specialist; Settlement Reconciliation Analyst; Corridor Onboarding Officer; Liquidity Coverage Controller; Correspondent Exception Manager; Treasury Release Governor | Live rails, balancing, treasury control, and counterparty intake |
| Identity, Access & Recovery | Identity & Signing Administrator; Access Recovery Officer; Sovereign Entitlement Architect; Signing Ceremony Officer; Corridor Entitlement Administrator; Persona Governance Auditor; Key Rotation Architect; Identity Revocation Officer; Access Certification Analyst | Registry discipline, signer recovery, persona authority, least-privilege design |
| Operations, Resilience & Security | Incident Commander; Corridor Recovery Engineer; Corridor Security Architect; Cross-Border Release Controller; Evidence Escalation Officer; Corridor Continuity Planner; Control Room Duty Officer | Control-room leadership, break-glass recovery, hardening, secure rollout |
| Governance, Assurance & Control | Compliance Enforcement Officer; Treasury Auditor; Corridor Evidence Analyst; Ledger Assurance Auditor; Sanctions Review Analyst; Settlement Assurance Auditor; Sovereign Release Auditor; Validator Evidence Reviewer | Evidence review, challenge, adjudication, assurance |
| DLT, Bridge & Sovereign Architecture | Validator Operator; Validator Incident Responder; Bridge Custodian; Bridge Policy Architect; Sovereign Solution Architect; Bridge Incident Commander; Validator Charter Analyst; DLT Recovery Architect; Bridge Settlement Analyst; Bridge Continuity Architect | Validator continuity, bridge doctrine, anchor integrity, cross-track design |

## 4. Visual Pathway Maps

The current PDF pipeline does not render Mermaid or other browser-side diagram
engines. The family maps below therefore use fixed-layout sovereign pathway
blocks that remain stable in both markdown and branded PDF output.

### 4.1 Treasury & Settlement Operations

```text
Treasury & Settlement Operations

CT + OPS  -> Treasury Operator                -> SCR preferred
SCR + OPS -> Correspondent Settlement Operator -> CES preferred
SCR + OPS -> Card Operations Specialist       -> OPS preferred
SCR + ADM -> Settlement Reconciliation Analyst -> CT preferred
SCR + ADM/GOV -> Corridor Onboarding Officer  -> CES preferred
CT + ADM/OPS -> Liquidity Coverage Controller -> SCR preferred
SCR + ADM/OPS -> Correspondent Exception Manager -> CES preferred
CT Architect+ + GOV -> Treasury Release Governor -> CES preferred
```

### 4.2 Identity, Access & Recovery

```text
Identity, Access & Recovery

IAS + ADM         -> Identity & Signing Administrator -> TEC optional
IAS + ADM/OPS     -> Access Recovery Officer         -> CP preferred
IAS Architect+ + TEC/GOV -> Sovereign Entitlement Architect -> CP preferred
IAS + ADM/GOV     -> Signing Ceremony Officer        -> CP preferred
IAS + ADM         -> Corridor Entitlement Administrator -> CES preferred
IAS Architect+ + GOV -> Persona Governance Auditor   -> CES preferred
IAS Engineer+ + TEC -> Key Rotation Architect        -> CP preferred
IAS + ADM/GOV     -> Identity Revocation Officer     -> CES preferred
IAS + ADM         -> Access Certification Analyst    -> CP preferred
```

### 4.3 Operations, Resilience & Security

```text
Operations, Resilience & Security

OPS + CES + OPS -> Incident Commander          -> CP optional
OPS + TEC       -> Corridor Recovery Engineer  -> CP preferred
CP Architect+ + TEC -> Corridor Security Architect -> IAS preferred
SCR + OPS/GOV   -> Cross-Border Release Controller -> CT preferred
CES + ADM/OPS   -> Evidence Escalation Officer -> OPS preferred
OPS Architect+ + TEC/GOV -> Corridor Continuity Planner -> CP preferred
OPS + OPS       -> Control Room Duty Officer    -> SCR preferred
```

### 4.4 Governance, Assurance & Control

```text
Governance, Assurance & Control

CES + GOV/OPS -> Compliance Enforcement Officer -> SCR preferred
CT Architect+ + GOV -> Treasury Auditor         -> CES preferred
CES + ADM/GOV -> Corridor Evidence Analyst      -> SCR preferred
VO Architect+ + GOV -> Ledger Assurance Auditor -> BAS preferred
CES + ADM/GOV -> Sanctions Review Analyst       -> SCR preferred
SCR Architect+ + GOV -> Settlement Assurance Auditor -> CES preferred
CT Architect+ + GOV -> Sovereign Release Auditor -> SCR preferred
VO Architect+ + GOV/ADM -> Validator Evidence Reviewer -> LCB preferred
```

### 4.5 DLT, Bridge & Sovereign Architecture

```text
DLT, Bridge & Sovereign Architecture

LCB + VO + TEC        -> Validator Operator           -> GOV optional
VO + OPS/TEC          -> Validator Incident Responder -> LCB preferred
BAS + CT              -> Bridge Custodian             -> OPS preferred
BAS Architect+ + GOV  -> Bridge Policy Architect      -> CT preferred
CP Architect + adjacent track -> Sovereign Solution Architect -> GOV optional
BAS + OPS/TEC         -> Bridge Incident Commander    -> OPS preferred
VO Architect+ + GOV   -> Validator Charter Analyst    -> LCB preferred
VO Architect+ + TEC/GOV -> DLT Recovery Architect     -> BAS preferred
BAS + ADM/OPS         -> Bridge Settlement Analyst    -> CT preferred
BAS Architect+ + TEC/GOV -> Bridge Continuity Architect -> VO preferred
```

## 5. Employer Quick-Reference Matrix

| Employer-facing role label | Canonical pathway | Minimum bundle for production staffing | Preferred strengthening bundle | Typical environment |
|---|---|---|---|---|
| Treasury desk operator | `Treasury Operator` | `CT` + `OPS role family` | `SCR` | Treasury desk, liquidity control |
| Correspondent settlement operator | `Correspondent Settlement Operator` | `SCR` + `OPS role family` | `CES` | SWIFT and rail operations |
| Identity and signing administrator | `Identity & Signing Administrator` | `IAS` + `ADM role family` | `TEC` | KoreID registry, signing floor |
| Validator operator | `Validator Operator` | `LCB` + `VO` + `TEC role family` | `GOV` | Validator mesh, anchor services |
| Bridge custodian | `Bridge Custodian` | `BAS` + `CT` | `OPS role family` | Bridge release, custody evidence |
| Incident commander | `Incident Commander` | `OPS` + `CES` + `OPS role family` | `CP` | Control room, live-fire response |
| Compliance enforcement officer | `Compliance Enforcement Officer` | `CES` + `GOV or OPS role family` | `SCR` | Review lanes, sanctions control |
| Sovereign solution architect | `Sovereign Solution Architect` | `CP Architect` + one adjacent Practitioner+ track | `GOV role family` | Cross-track design authority |
| Treasury auditor | `Treasury Auditor` | `CT Architect+` + `GOV role family` | `CES` | Treasury assurance, release challenge |
| Corridor onboarding officer | `Corridor Onboarding Officer` | `SCR` + `ADM or GOV role family` | `CES` | Counterparty intake, go-live packs |
| Corridor recovery engineer | `Corridor Recovery Engineer` | `OPS` + `TEC role family` | `CP` | Break-glass recovery, rollback |
| Ledger assurance auditor | `Ledger Assurance Auditor` | `VO Architect+` + `GOV role family` | `BAS` | DLT assurance, anchor review |
| Card operations specialist | `Card Operations Specialist` | `SCR` + `OPS role family` | `OPS` | Scheme windows, card exceptions |
| Access recovery officer | `Access Recovery Officer` | `IAS` + `ADM or OPS role family` | `CP` | Signer reset, identity recovery |
| Bridge policy architect | `Bridge Policy Architect` | `BAS Architect+` + `GOV role family` | `CT` | Bridge governance, release design |
| Corridor security architect | `Corridor Security Architect` | `CP Architect+` + `TEC role family` | `IAS` | Control-plane hardening |
| Settlement reconciliation analyst | `Settlement Reconciliation Analyst` | `SCR` + `ADM role family` | `CT` | End-of-day balancing, exceptions |
| Validator incident responder | `Validator Incident Responder` | `VO` + `OPS or TEC role family` | `LCB` | Validator fault response |
| Sovereign entitlement architect | `Sovereign Entitlement Architect` | `IAS Architect+` + `TEC or GOV role family` | `CP` | Least-privilege and role-claim design |
| Corridor evidence analyst | `Corridor Evidence Analyst` | `CES` + `ADM or GOV role family` | `SCR` | Evidence-pack review, case support |
| Liquidity coverage controller | `Liquidity Coverage Controller` | `CT` + `ADM or OPS role family` | `SCR` | Coverage windows, funding sufficiency |
| Sanctions review analyst | `Sanctions Review Analyst` | `CES` + `ADM or GOV role family` | `SCR` | Sanctions-case prep, hit triage |
| Bridge incident commander | `Bridge Incident Commander` | `BAS` + `OPS or TEC role family` | `OPS` | Bridge incident command, failure containment |
| Validator charter analyst | `Validator Charter Analyst` | `VO Architect+` + `GOV role family` | `LCB` | Charter review, quorum support |
| Cross-border release controller | `Cross-Border Release Controller` | `SCR` + `OPS or GOV role family` | `CT` | Release control, dispatch handoff |
| Signing ceremony officer | `Signing Ceremony Officer` | `IAS` + `ADM or GOV role family` | `CP` | Signer ceremonies, witness discipline |
| Corridor entitlement administrator | `Corridor Entitlement Administrator` | `IAS` + `ADM role family` | `CES` | Role claims, access-change hygiene |
| Settlement assurance auditor | `Settlement Assurance Auditor` | `SCR Architect+` + `GOV role family` | `CES` | Finality assurance, exception closure |
| DLT recovery architect | `DLT Recovery Architect` | `VO Architect+` + `TEC or GOV role family` | `BAS` | Replay planning, degraded-state recovery |
| Evidence escalation officer | `Evidence Escalation Officer` | `CES` + `ADM or OPS role family` | `OPS` | Escalation framing, control-lane handoff |
| Correspondent exception manager | `Correspondent Exception Manager` | `SCR` + `ADM or OPS role family` | `CES` | Exception remediation, counterparty follow-up |
| Persona governance auditor | `Persona Governance Auditor` | `IAS Architect+` + `GOV role family` | `CES` | Persona assurance, entitlement lineage |
| Key rotation architect | `Key Rotation Architect` | `IAS Engineer+` + `TEC role family` | `CP` | Rotation design, crypto transition |
| Corridor continuity planner | `Corridor Continuity Planner` | `OPS Architect+` + `TEC or GOV role family` | `CP` | Continuity playbooks, fallback planning |
| Bridge settlement analyst | `Bridge Settlement Analyst` | `BAS` + `ADM or OPS role family` | `CT` | Bridge-linked settlement support |
| Sovereign release auditor | `Sovereign Release Auditor` | `CT Architect+` + `GOV role family` | `SCR` | Release authority review, evidence sufficiency |
| Treasury release governor | `Treasury Release Governor` | `CT Architect+` + `GOV role family` | `CES` | Treasury release authority, quorum challenge |
| Identity revocation officer | `Identity Revocation Officer` | `IAS` + `ADM or GOV role family` | `CES` | Revocation events, authority withdrawal |
| Access certification analyst | `Access Certification Analyst` | `IAS` + `ADM role family` | `CP` | Access review, claim certification |
| Control room duty officer | `Control Room Duty Officer` | `OPS` + `OPS role family` | `SCR` | Live duty coverage, alert triage |
| Validator evidence reviewer | `Validator Evidence Reviewer` | `VO Architect+` + `GOV or ADM role family` | `LCB` | Validator proof review, evidence sufficiency |
| Bridge continuity architect | `Bridge Continuity Architect` | `BAS Architect+` + `TEC or GOV role family` | `VO` | Bridge resilience design, fallback architecture |

## 6. Vacancy Design Rules

1. Vacancy notices may use the employer-facing role label, but they must retain the canonical pathway name in the requirements block.
2. Minimum bundles are fail-closed. A missing role-family claim or expired prerequisite credential means the candidate is not staffing-ready for the listed duty.
3. Preferred strengthening bundles should be listed as `preferred` or `advantageous`, not silently converted into hard prerequisites.
4. If the role will hold approval authority, the vacancy must explicitly require the relevant Governance (`GOV`) role-family claim where the matrix says so.
5. Corridor-specific access still requires local entitlement checks in KoreID and does not flow automatically from pathway possession alone.

## 7. Registrar Usage Rules

Registrars may use this matrix when interpreting staffing requests, but the
legal instrument remains the credential envelope and Board-signed attestation.

- A matrix row may support hiring and staffing decisions.
- A matrix row may not override revocation, suspension, or expired re-attestation.
- A matrix row may not convert a preferred bundle into an issued credential.
- A matrix row may not be treated as a standalone award or badge.

## 8. Registrar Adjudication Appendix

This appendix is for registrar and Board-of-Examiners use. It gives the default
adjudication posture for common edge cases.

| Edge case | Default disposition | Registrar action |
|---|---|---|
| Required bundle current; preferred bundle missing | `Pass with preferred bundle absent` | Issue staffing confirmation for the core pathway only |
| Preferred bundle expired | `Pass with preferred bundle absent` | Remove preferred-bundle language from the staffing confirmation |
| Required role-family claim missing | `Fail closed` | Deny pathway confirmation until the live family claim is restored |
| Required credential expired or lapsed re-attestation | `Fail closed` | Deny staffing confirmation; require re-attestation first |
| Credential suspended or revoked | `Fail closed` | Deny and flag for Board review if a roster already relied on the pathway |
| Candidate holds a stronger level in the same primary track | `Pass` | Confirm the pathway at or above the minimum bundle |
| Candidate holds stronger adjacent bundle but not the primary track | `Fail closed` | Do not substitute the adjacent track for the primary track |
| Candidate requests cross-programme substitution | `Conditional review only` | Escalate to registrar review under the cross-walk and mobility rules; never auto-approve |
| GOV approval authority required but candidate holds OPS only | `Fail closed for approval duties` | Offer staffing only into non-approval execution duties, if any |
| Candidate holds the track but changed role family and has not re-sat orientation | `Fail closed` | Require the current role-family orientation before confirmation |
| Candidate meets minimum bundle but corridor-specific entitlements are missing | `Pass pathway / deny corridor assignment` | Confirm pathway readiness but deny live corridor access until KoreID entitlements are granted |
| Candidate has all credentials but preferred bundle is from an unrelated track | `Pass without preference credit` | Ignore the unrelated bundle for pathway-strengthening purposes |

### 8.1 Registrar Decision Notes

1. The pathway confirmation is always subordinate to the credential envelope.
2. Preferred bundles strengthen staffing confidence but never cure a missing required component.
3. Cross-programme substitutions require named registrar reasoning and must cite the governing mobility rule.
4. Registrar confirmations should state whether the outcome is `full pathway`, `core pathway only`, or `not confirmed`.

## 9. Vacancy Template Library

The following templates give HR and corridor owners consistent wording for the
42 currently published pathways. Each template assumes the hiring team will add
local employment terms, reporting line, location, and compensation language.

### 9.1 Treasury & Settlement Operations

#### Treasury Operator

**Template language.** We are hiring a Treasury Operator responsible for
sovereign custody posture, liquidity planning, release-desk discipline, and
treasury-linked settlement readiness. Candidates must hold the Kore Nation
pathway `Treasury Operator` with a live `CT` credential and Operative role
family claim. `SCR` strengthening is preferred.

#### Correspondent Settlement Operator

**Template language.** We are hiring a Correspondent Settlement Operator to run
SWIFT and ISO 20022 corridor dispatch, cut-off execution, and settlement
control. Candidates must hold the Kore Nation pathway
`Correspondent Settlement Operator` with a live `SCR` credential and Operative
role family claim. `CES` strengthening is preferred.

#### Card Operations Specialist

**Template language.** We are hiring a Card Operations Specialist to manage
scheme windows, card-rail dispatch, settlement exceptions, and daily card
corridor continuity. Candidates must hold the Kore Nation pathway
`Card Operations Specialist` with a live `SCR` credential and Operative role
family claim. Additional `OPS` strengthening is preferred.

#### Settlement Reconciliation Analyst

**Template language.** We are hiring a Settlement Reconciliation Analyst to run
end-of-day balancing, exception review, and evidence-bound settlement close.
Candidates must hold the Kore Nation pathway
`Settlement Reconciliation Analyst` with a live `SCR` credential and
Administrative role family claim. `CT` strengthening is preferred.

#### Corridor Onboarding Officer

**Template language.** We are hiring a Corridor Onboarding Officer to prepare
counterparty intake packs, confirm policy fit, and coordinate corridor go-live
readiness. Candidates must hold the Kore Nation pathway
`Corridor Onboarding Officer` with a live `SCR` credential and Administrative
or Governance role family claim. `CES` strengthening is preferred.

#### Liquidity Coverage Controller

**Template language.** We are hiring a Liquidity Coverage Controller to confirm
funding sufficiency, coverage windows, and release readiness before corridor
dispatch. Candidates must hold the Kore Nation pathway
`Liquidity Coverage Controller` with a live `CT` credential and Administrative
or Operative role family claim. `SCR` strengthening is preferred.

#### Correspondent Exception Manager

**Template language.** We are hiring a Correspondent Exception Manager to own
failed or delayed correspondent-payment exceptions, manage remediation, and
drive evidence-complete closure across counterparties and rail operators.
Candidates must hold the Kore Nation pathway
`Correspondent Exception Manager` with a live `SCR` credential and
Administrative or Operative role family claim. `CES` strengthening is preferred.

#### Treasury Release Governor

**Template language.** We are hiring a Treasury Release Governor to exercise
governance-bound approval over high-value treasury releases, challenge quorum
sufficiency, and confirm release posture before execution. Candidates must hold
the Kore Nation pathway `Treasury Release Governor` with a live `CT Architect+`
credential and Governance role family claim. `CES` strengthening is preferred.

### 9.2 Identity, Access & Recovery

#### Identity & Signing Administrator

**Template language.** We are hiring an Identity & Signing Administrator to
operate KoreID issuance, revocation, signer hygiene, and entitlement-bound
registry controls. Candidates must hold the Kore Nation pathway
`Identity & Signing Administrator` with a live `IAS` credential and
Administrative role family claim. Technical strengthening is advantageous.

#### Access Recovery Officer

**Template language.** We are hiring an Access Recovery Officer to manage
identity recovery ceremonies, signer reset control, and break-glass access
restoration. Candidates must hold the Kore Nation pathway
`Access Recovery Officer` with a live `IAS` credential and Administrative or
Operative role family claim. `CP` strengthening is preferred.

#### Sovereign Entitlement Architect

**Template language.** We are hiring a Sovereign Entitlement Architect to
design least-privilege topology, role-claim composition, and signer policy for
production corridors. Candidates must hold the Kore Nation pathway
`Sovereign Entitlement Architect` with a live `IAS Architect+` credential and
Technical or Governance role family claim. `CP` strengthening is preferred.

#### Signing Ceremony Officer

**Template language.** We are hiring a Signing Ceremony Officer to conduct
formal signer ceremonies, manage key-material control, and maintain witness and
evidence discipline on the sovereign signing floor. Candidates must hold the
Kore Nation pathway `Signing Ceremony Officer` with a live `IAS` credential and
Administrative or Governance role family claim. `CP` strengthening is preferred.

#### Corridor Entitlement Administrator

**Template language.** We are hiring a Corridor Entitlement Administrator to
administer role claims, access changes, and controlled activation of corridor
entitlements. Candidates must hold the Kore Nation pathway
`Corridor Entitlement Administrator` with a live `IAS` credential and
Administrative role family claim. `CES` strengthening is preferred.

#### Persona Governance Auditor

**Template language.** We are hiring a Persona Governance Auditor to conduct
independent review of persona authority, entitlement lineage, and role-claim
correctness across the KoreID estate. Candidates must hold the Kore Nation
pathway `Persona Governance Auditor` with a live `IAS Architect+` credential
and Governance role family claim. `CES` strengthening is preferred.

#### Key Rotation Architect

**Template language.** We are hiring a Key Rotation Architect to design signer
and certificate rotation, harden key-lifecycle transitions, and preserve
evidence quality during cryptographic change events. Candidates must hold the
Kore Nation pathway `Key Rotation Architect` with a live `IAS Engineer+`
credential and Technical role family claim. `CP` strengthening is preferred.

#### Identity Revocation Officer

**Template language.** We are hiring an Identity Revocation Officer to manage
revocation events, signer authority withdrawal, and downstream impact review
across the identity estate. Candidates must hold the Kore Nation pathway
`Identity Revocation Officer` with a live `IAS` credential and Administrative
or Governance role family claim. `CES` strengthening is preferred.

#### Access Certification Analyst

**Template language.** We are hiring an Access Certification Analyst to review
access requests, verify claim completeness, and certify corridor access changes
before activation. Candidates must hold the Kore Nation pathway
`Access Certification Analyst` with a live `IAS` credential and Administrative
role family claim. `CP` strengthening is preferred.

### 9.3 Operations, Resilience & Security

#### Incident Commander

**Template language.** We are hiring an Incident Commander to lead live-fire
response, paging, observability-led coordination, and post-incident
attestation. Candidates must hold the Kore Nation pathway
`Incident Commander` with live `OPS`, `CES`, and Operative family components.
`CP` strengthening is preferred.

#### Corridor Recovery Engineer

**Template language.** We are hiring a Corridor Recovery Engineer to execute
break-glass restoration, rollback discipline, resilience hardening, and
post-incident remediation. Candidates must hold the Kore Nation pathway
`Corridor Recovery Engineer` with a live `OPS` credential and Technical role
family claim. `CP` strengthening is preferred.

#### Corridor Security Architect

**Template language.** We are hiring a Corridor Security Architect to design
control-plane hardening, segmentation, signer policy, and secure go-live
boundaries. Candidates must hold the Kore Nation pathway
`Corridor Security Architect` with a live `CP Architect+` credential and
Technical role family claim. `IAS` strengthening is preferred.

#### Cross-Border Release Controller

**Template language.** We are hiring a Cross-Border Release Controller to
manage evidence-complete release handoff, cross-border dispatch readiness, and
quorum-safe progression from approval to execution. Candidates must hold the
Kore Nation pathway `Cross-Border Release Controller` with a live `SCR`
credential and Operative or Governance role family claim. `CT` strengthening is
preferred.

#### Evidence Escalation Officer

**Template language.** We are hiring an Evidence Escalation Officer to frame
case packs, route escalations, and move corridor issues into formal
decision-making channels. Candidates must hold the Kore Nation pathway
`Evidence Escalation Officer` with a live `CES` credential and Administrative
or Operative role family claim. `OPS` strengthening is preferred.

#### Corridor Continuity Planner

**Template language.** We are hiring a Corridor Continuity Planner to design
continuity playbooks, fallback strategy, and preparedness for control-room and
service disruption across sovereign corridors. Candidates must hold the Kore
Nation pathway `Corridor Continuity Planner` with a live `OPS Architect+`
credential and Technical or Governance role family claim. `CP` strengthening is
preferred.

#### Control Room Duty Officer

**Template language.** We are hiring a Control Room Duty Officer to maintain
live duty coverage, triage alerts, coordinate status, and execute evidence-safe
handoff between response lanes and operating shifts. Candidates must hold the
Kore Nation pathway `Control Room Duty Officer` with a live `OPS` credential
and Operative role family claim. `SCR` strengthening is preferred.

### 9.4 Governance, Assurance & Control

#### Compliance Enforcement Officer

**Template language.** We are hiring a Compliance Enforcement Officer to review
evidence packs, operate sanctions and enforcement controls, and support
sovereign release doctrine. Candidates must hold the Kore Nation pathway
`Compliance Enforcement Officer` with a live `CES` credential and Governance
or Operative role family claim. `SCR` strengthening is preferred.

#### Treasury Auditor

**Template language.** We are hiring a Treasury Auditor to conduct independent
treasury review, release-evidence challenge, and periodic corridor assurance.
Candidates must hold the Kore Nation pathway `Treasury Auditor` with a live
`CT Architect+` credential and Governance role family claim. `CES`
strengthening is preferred.

#### Corridor Evidence Analyst

**Template language.** We are hiring a Corridor Evidence Analyst to review
message and receipt completeness, prepare exception files, and support
evidence-led decisioning. Candidates must hold the Kore Nation pathway
`Corridor Evidence Analyst` with a live `CES` credential and Administrative or
Governance role family claim. `SCR` strengthening is preferred.

#### Ledger Assurance Auditor

**Template language.** We are hiring a Ledger Assurance Auditor to conduct
independent review of validator evidence, bridge continuity, and anchor
integrity claims. Candidates must hold the Kore Nation pathway
`Ledger Assurance Auditor` with a live `VO Architect+` credential and
Governance role family claim. `BAS` strengthening is preferred.

#### Sanctions Review Analyst

**Template language.** We are hiring a Sanctions Review Analyst to prepare case
files, support hit triage, and assemble evidence for review-lane and
jurisdictional decisions. Candidates must hold the Kore Nation pathway
`Sanctions Review Analyst` with a live `CES` credential and Administrative or
Governance role family claim. `SCR` strengthening is preferred.

#### Settlement Assurance Auditor

**Template language.** We are hiring a Settlement Assurance Auditor to conduct
independent review of settlement evidence, finality claims, and exception-close
quality across production rails. Candidates must hold the Kore Nation pathway
`Settlement Assurance Auditor` with a live `SCR Architect+` credential and
Governance role family claim. `CES` strengthening is preferred.

#### Sovereign Release Auditor

**Template language.** We are hiring a Sovereign Release Auditor to conduct
independent review of release authority, quorum correctness, and evidence
sufficiency for high-value production releases. Candidates must hold the Kore
Nation pathway `Sovereign Release Auditor` with a live `CT Architect+`
credential and Governance role family claim. `SCR` strengthening is preferred.

#### Validator Evidence Reviewer

**Template language.** We are hiring a Validator Evidence Reviewer to assess
validator proof packs, attestation completeness, and evidence sufficiency ahead
of governance, charter, and recovery decisions. Candidates must hold the Kore
Nation pathway `Validator Evidence Reviewer` with a live `VO Architect+`
credential and Governance or Administrative role family claim. `LCB`
strengthening is preferred.

### 9.5 DLT, Bridge & Sovereign Architecture

#### Validator Operator

**Template language.** We are hiring a Validator Operator to manage validator
lifecycles, epoch rotation, slashing-risk controls, and production evidence
survival. Candidates must hold the Kore Nation pathway `Validator Operator`
with live `LCB`, `VO`, and Technical role family components. Governance
strengthening is advantageous.

#### Validator Incident Responder

**Template language.** We are hiring a Validator Incident Responder to triage
DLT degradation, coordinate anchor recovery, and contain validator faults in
production. Candidates must hold the Kore Nation pathway
`Validator Incident Responder` with a live `VO` credential and Operative or
Technical role family claim. `LCB` strengthening is preferred.

#### Bridge Custodian

**Template language.** We are hiring a Bridge Custodian to manage atomic-swap
discipline, bridge release control, and custody evidence continuity. Candidates
must hold the Kore Nation pathway `Bridge Custodian` with live `BAS` and `CT`
components. Operative-family strengthening is preferred.

#### Bridge Policy Architect

**Template language.** We are hiring a Bridge Policy Architect to define bridge
release doctrine, cross-ledger governance, and double-anchor policy for
production corridors. Candidates must hold the Kore Nation pathway
`Bridge Policy Architect` with a live `BAS Architect+` credential and
Governance role family claim. `CT` strengthening is preferred.

#### Bridge Incident Commander

**Template language.** We are hiring a Bridge Incident Commander to coordinate
cross-ledger failure response, bridge recovery, and custody-exception control
in live production incidents. Candidates must hold the Kore Nation pathway
`Bridge Incident Commander` with a live `BAS` credential and Operative or
Technical role family claim. `OPS` strengthening is preferred.

#### Validator Charter Analyst

**Template language.** We are hiring a Validator Charter Analyst to prepare
charter evidence packs, support quorum review, and assess validator
re-attestation and ratification materials. Candidates must hold the Kore Nation
pathway `Validator Charter Analyst` with a live `VO Architect+` credential and
Governance role family claim. `LCB` strengthening is preferred.

#### DLT Recovery Architect

**Template language.** We are hiring a DLT Recovery Architect to define replay
and reconstitution doctrine, lead degraded-state recovery planning, and protect
anchor continuity for sovereign validator and bridge estates. Candidates must
hold the Kore Nation pathway `DLT Recovery Architect` with a live `VO
Architect+` credential and Technical or Governance role family claim. `BAS`
strengthening is preferred.

#### Bridge Settlement Analyst

**Template language.** We are hiring a Bridge Settlement Analyst to support
bridge-linked settlement evidence review, release-condition analysis, and daily
atomic-settlement corridor operations. Candidates must hold the Kore Nation
pathway `Bridge Settlement Analyst` with a live `BAS` credential and
Administrative or Operative role family claim. `CT` strengthening is preferred.

#### Bridge Continuity Architect

**Template language.** We are hiring a Bridge Continuity Architect to design
bridge resilience, cross-ledger fallback posture, and safe continuity patterns
for sovereign bridge corridors. Candidates must hold the Kore Nation pathway
`Bridge Continuity Architect` with a live `BAS Architect+` credential and
Technical or Governance role family claim. `VO` strengthening is preferred.

#### Sovereign Solution Architect

**Template language.** We are hiring a Sovereign Solution Architect to lead
cross-track design, KORS.GoLive gating, control-plane architecture, and
constitutional deployment review. Candidates must hold the Kore Nation pathway
`Sovereign Solution Architect` with a live `CP Architect` credential plus at
least one adjacent Practitioner+ track. Governance strengthening is preferred.

## 10. Interview Guidance

Interview panels should test the doctrinal surface implied by the selected row.

| Pathway family | Interview emphasis |
|---|---|
| Treasury & Settlement Operations | Cut-off windows, release evidence, balancing exceptions, dispatch discipline |
| Identity, Access & Recovery | Persona binding, revocation, signer reset ceremony, entitlement safety |
| Operations, Resilience & Security | Incident flow, rollback posture, hardening, secure rollout controls |
| Governance, Assurance & Control | Evidence challenge, sanctions reasoning, case framing, independence |
| DLT, Bridge & Sovereign Architecture | Quorum, anchor continuity, bridge invariants, cross-track reasoning |

## 11. Conclusion

The employer matrix is the staffing translation layer for the Kore Nation
certification system. It preserves the constitutional rigour of the underlying
credentials while making the pathway catalogue legible to employers,
registrars, and corridor owners who must decide who is ready to carry a named
duty in production.
