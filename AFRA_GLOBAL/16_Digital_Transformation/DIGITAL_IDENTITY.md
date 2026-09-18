# Digital Identity

| Field | Value |
|---|---|
| Title | AFRA Global - Digital Identity |
| Document ID | AFRA-16-DIGITAL-IDENTITY |
| Version | 1.0.0 |
| Status | DRAFT - proposed design, not an identity issuance or operational attestation |
| Prepared | 2026-09-08 |
| Purpose | Define proportionate verification, duplicate review, account recovery and participant correction. |
| Scope | Programme membership and service access; excludes nationality determination, sovereign status, biometric expansion and financial approval. |
| Inherits | [Charter](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md), Articles 3, 5, 6.5 and 9.3 |
| Accountable role | Chief Technology Officer, with proposed local identity steward; appointments require evidence |
| Assurance | Security and Audit and competent privacy/legal reviewers |
| Classification | INTERNAL Charter requirements; ASSUMPTION proposed procedures |
| Review | Before adoption; changes to lawful basis, verification method, recovery or residency |

## DEPENDENCIES

| Input | Required evidence | Held activity |
|---|---|---|
| Local verification policy | Lawful purpose, acceptable evidence, proportionality and appeal process | Verification decisions under an unapproved rule |
| Access and custody | Named record owner, role assignments, retention and residency decision | Protected processing or disclosure |
| Service entitlement rules | Approved version independent of digital channel | Automated entitlement inference |
| Recovery arrangement | Tested assisted recovery and separate reviewer | Account control transfer without proof |

## REFERENCES

- [Digital strategy](DIGITAL_STRATEGY.md): service architecture and no-device journey.
- [Operations manual](../29_Operations/OPERATIONS_MANUAL.md): case ownership, correction and escalation.
- [Education outcome framework](../11_Education/OUTCOME_FRAMEWORK.md): minimum necessary data and disclosure controls.
- [SCOPE.md](SCOPE.md) and [QUALITY_STANDARD.md](QUALITY_STANDARD.md): inclusion and residency requirements.

## APPROVALS

| Decision | Proposed role | Status | Evidence required |
|---|---|---|---|
| Verification and recovery design | Identity steward and privacy reviewer | PENDING | Local policy and rights assessment |
| Independent security review | Security and Audit | PENDING | Test findings and disposition |
| Adoption | Programme Owner | PENDING | Version-specific decision and effective date |

Identity records, appointments and control implementation are not evidenced by this draft.

## REVISION HISTORY

| Version | Date | Author | Change |
|---|---|---|---|
| 1.0.0 | 2026-09-08 | GitHub Copilot | Proposed identity lifecycle, case schema and test instrument |

## CROSS REFERENCES

- [Digital inclusion](DIGITAL_INCLUSION.md): accessible verification and independent appeal.
- [Security standard](SECURITY_STANDARD.md): protected sessions and access review.
- [Payment rails](PAYMENT_RAILS.md): membership never proves control of a receiving account.

## APPENDICES

### A. Workflow and Decision States

PROPOSED / ASSUMPTION: use locally scoped participant references with a restricted evidence store. Basis: Charter P5/P6, S4 and MEM-02/03 require minimisation, correction, lawful residency and auditable duplicate detection. Review before adoption; no actual identity, citizenship or cross-border recognition is asserted.

1. Receive a digital or assisted request. Explain purpose, data use, rights, retention and appeal in an understood language. Separate necessary lawful processing from optional consent; do not use a compulsory consent box as a substitute for legal review.
2. Create RECEIVED case with minimal reference and original time. Check against the locally approved evidence policy. Missing documents produce EVIDENCE_REQUIRED and an assisted review, not automatic exclusion from benefits.
3. An authorised verifier examines permitted evidence and records provenance, method and outcome. Do not retain document copies when a verified reference suffices. Biometrics are not a default requirement; any proposed use requires necessity, lawful basis and specific review before collection.
4. Potential duplicates enter DUPLICATE_REVIEW. Names, addresses, devices and telephone numbers alone cannot establish that two records describe one person. Restrict possible-match details to reviewers; never disclose another applicant's record.
5. An independent reviewer confirms link, distinct identity, or unresolved match with rationale. Retain the original records and linkage history. Do not silently merge, delete or deny on a similarity score.
6. Record VERIFIED_FOR_SCOPE, DECLINED_WITH_APPEAL or UNRESOLVED, with evidence and policy version. Verification is for a named programme purpose and validity period, not proof of nationality, universal identity or financial eligibility.
7. Explain the decision and correction/appeal routes through the participant's safe chosen channel. A separate service decision establishes entitlement. Membership is free and confers no investment or tradable interest under MEM-01/07.

### B. Identity Case and Recovery Form

| Field | Contract | Control |
|---|---|---|
| case_id, participant_ref, jurisdiction_ref | Unique case; opaque local participant reference; sourced jurisdiction identifier | No identity inferred from the identifier |
| purpose, policy_version, lawful_basis_ref | Nonempty, scoped processing basis and applicable rule | Unresolved basis holds processing |
| access_needs | Necessary language/channel/adjustment requirements only | Do not infer disability or ethnicity |
| evidence_items | Issuer/source, type, validity, verification method, restricted evidence locator | No credentials, raw documents or biometrics in general logs |
| match_review | Candidate references, evidence, decision, independent reviewer and rationale | Unresolved is not a confirmed duplicate |
| decision | State, scope, actor, delegation, timestamp and next review | Every transition audited |
| recovery_request | Safe contact method, suspected compromise, lost factor, evidence method | Contact number possession alone cannot transfer control |
| rights_request | Access/correction/withdrawal, received time, safe response channel, disposition | Preserve original values and lawful retention holds |
| audit | correlationId, causationId, timestampUtc, eventType, prior/new version | General events exclude direct identifiers |

### C. Recovery, Withdrawal and Exceptions

Authenticate recovery through an approved alternate method; an agent or service desk must not ask a participant to disclose passwords or one-time codes. On suspected compromise, restrict the affected session/action, preserve evidence and use a safe independently verified contact route. Separate the recovery requester, reviewer and privileged operator where roles conflict. Revoke compromised access and notify safely after the authorised decision; record unresolved delivery of that notification.

Withdrawal stops optional participation and data uses as applicable. Apply a counsel-reviewed retention schedule and legitimate holds; erasure is not assumed immediate or indefinite. Correct records through versioned amendments and notify authorised downstream recipients. A failed identity service offers assisted intake; it does not certify an identity or quietly bypass protected access. Human financial authority remains authenticated RBAC/maker-checker; AI governance is unchanged.

### D. Verification Instrument

Record scenario, rule version, test environment, expected and observed result, evidence locator, tester, independent reviewer, defect and retest date. Test shared phones with distinct people (no merge), changed name (no silent second membership), ambiguous duplicate (review), expired evidence (scope recheck), lost device (assisted recovery), unauthorised staff lookup (deny/audit), withdrawal under a lawful hold (restricted retention with explanation), and replayed recovery request (one disposition). PASS requires recorded observations. Actual method approval, country law, retention duration and participant records remain inputs to establish, not assumptions of availability or absence.# Digital Identity

| Field | Value |
|---|---|
| Title | AFRA Global - Digital Identity |
| Document ID | AFRA-16-DIGITAL-IDENTITY |
| Version | 1.0.0 |
| Status | DRAFT - proposed instrument, not an issued identity or operational certification |
| Prepared | 2026-09-08 |
| Purpose | Define proportionate membership verification, access, correction and recovery without exclusion. |
| Scope | Programme identity lifecycle and service-specific references; excludes sovereign/citizenship status, credential issuance and changes to AI governance. |
| Inherits | [Charter](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md), Articles 2.4, 2.5, 3, 5, MEM-01..07 and 9.3 |
| Accountable role | Chief Technology Officer; proposed assignment |
| Assurance | Security and Audit, with privacy and competent legal review |
| Classification | INTERNAL requirements; ASSUMPTION for proposed implementation design |
| Review trigger | Before adoption; verification method, legal basis, access risk or supplier change |

## DEPENDENCIES

| Input | Required evidence | Hold condition |
|---|---|---|
| Membership rules and operating authority | Approved rules, authorised local operator and delegated roles | No assumed entitlement or identity approval |
| Lawful processing | Necessity, legal basis, residency, retention and recipient assessment | Hold unapproved collection or disclosure |
| Verification methods | Jurisdiction-specific accepted evidence, alternatives and trained reviewers | Missing documents route to review, not invented identity |
| Participant protection | Accessible notice, correction, appeal and assisted-channel arrangements | No digital-only enrolment |

## REFERENCES

- [SCOPE.md](SCOPE.md) and [QUALITY_STANDARD.md](QUALITY_STANDARD.md): minimal identity data and inclusion.
- [DIGITAL_STRATEGY.md](DIGITAL_STRATEGY.md): shared contracts and local records.
- [Operations manual](../29_Operations/OPERATIONS_MANUAL.md): intake, evidence-qualified decisions and restricted records.
- [Operating model](../02_Strategy/OPERATING_MODEL.md): accountable human functions.

## APPROVALS

| Review | Proposed role | Status | Required record |
|---|---|---|---|
| Method and assisted access | Identity steward and inclusion lead | PENDING | Accepted methods and tested alternatives |
| Privacy/security/legal suitability | Security and Audit with competent counsel | PENDING | Assessment, conditions and resolved findings |
| Adoption | Programme Owner | PENDING | Version-specific decision |

Named role holders, credentials and actual identity records are not established here.

## REVISION HISTORY

| Version | Date | Author | Change |
|---|---|---|---|
| 1.0.0 | 2026-09-08 | GitHub Copilot | Proposed identity lifecycle, minimisation and review forms |

## CROSS REFERENCES

- [DIGITAL_INCLUSION.md](DIGITAL_INCLUSION.md): equivalent access and assisted recovery.
- [SECURITY_STANDARD.md](SECURITY_STANDARD.md): authentication, authorisation and audit controls.
- [PAYMENT_RAILS.md](PAYMENT_RAILS.md): separate verification of participant-controlled destination.

## APPENDICES

### A. Boundary and Record Contract

This is a proposed design, not proof of registration, citizenship, legal personality or service readiness. A programme identifier denotes only a local record within its authorised purpose. It confers no security, tradable interest or government recognition. A verified identity does not by itself establish benefit eligibility, consent to unrelated processing, or ownership of a bank account.

| Field | Type and validation | Purpose/access |
|---|---|---|
| participant_ref | Opaque, stable, locally scoped identifier | Case linkage; no embedded name or national number |
| jurisdiction_ref, operator_ref | Coded geography with source and authorised party reference | Residency and authority; not territorial jurisdiction claimed by the programme |
| verification_state | RECEIVED / UNDER_REVIEW / VERIFIED_FOR_PURPOSE / INSUFFICIENT / DISPUTED / SUSPENDED / CLOSED | Status is purpose- and method-specific |
| method_ref, method_version | Approved method and rule version | No biometric method presumed necessary |
| evidence_refs | Restricted artefact references, issuer, issue/expiry date where applicable, authenticity check | Keep originals locally; downstream services receive only necessary decision claims |
| processing_basis_ref | Purpose, lawful basis, notice version, rights route | Consent is recorded separately when the applicable basis requires it |
| consent_record | Purpose, language, notice version, decision, received time, representative authority if relevant | No bundled research/marketing consent |
| access_needs | Optional, necessary channel/language adjustment and permission to retain | Do not infer disability or sensitive attributes |
| decision_record | Human reviewer, authority, reasons, date, permitted scope, review trigger | Separate applicant from deciding official |
| duplicate_links | Candidate references, comparison basis, reviewed disposition | Never merge from name similarity alone |
| audit | correlationId, causationId, timestampUtc, eventType, version | Exclude raw documents, biometrics and secrets from general logs |

Unknown evidence remains null with a reason; it never becomes a fictitious document number. Retention duration is UNSET until applicable law, purpose and schedule are reviewed. Record provenance and permitted recipients for any cross-system linkage. Pseudonymisation is not permission to export.

### B. Intake and Decision Workflow

1. Offer accessible digital or assisted intake free of membership charges. Explain purpose, necessary evidence, alternatives, rights and expected next contact using the adopted service agreement, not an invented timing promise.
2. Create a minimal receipt. A participant need not own a phone or email account. Authenticate the assisting worker and record assistance without letting the worker impersonate the participant.
3. Check the approved method, document authenticity and evidence sufficiency. Collect the minimum attributes required; do not retain copies merely because a supplier supports upload. Exceptional collection requires a necessity and lawful-basis review.
4. Compare potential duplicates using authorised evidence. An uncertain match enters DISPUTED review with both records preserved; no automated denial, merge or reassignment of benefits.
5. An authorised human records the scoped decision and evidence. A technically valid token means authenticated access, not VERIFIED identity. Provider self-assertion retains its source classification.
6. Notify the participant through the chosen safe channel, with reasons, correction and independent appeal. Do not disclose another person's record when explaining a duplicate concern.
7. Share only the minimum purpose-bound result with authorised services. Changed evidence, expired method scope or suspected compromise triggers reassessment, not silent continued reliance.

### C. Recovery, Correction and Withdrawal

Lost access starts a recovery case, not a new membership. Verify through an approved alternative independent of the lost factor, revoke compromised sessions through authorised security procedures, and notify via a safe channel. A shared device is not proof of duplicate membership. An unavailable identity service prevents protected access but does not remove assisted support or appeal.

Corrections preserve original evidence, disputed values and reasons in restricted history. An independent reviewer resolves contested changes; identity correction never silently changes a payment destination. Finance separately verifies destination control and obtains fresh human approvals for changed instructions.

Withdrawal stops optional processing and future use within the participant's rights. Record the request time, scope, legal holds, lawful retention decision and disposal verification. Do not promise deletion where a documented legal hold applies; explain the limit. Closing membership must not destroy evidence needed for an unresolved complaint.

### D. Review and Verification Forms

Identity decision form: case reference; purpose; approved method/version; evidence references; authenticity and sufficiency results; duplicate review; necessary-data justification; reviewer and delegation; decision/reasons; notification route; appeal reference; review trigger. Required checks use PASS / FAIL / UNKNOWN / DISPUTED; unknown is not a negative fact about a person.

Recovery/correction form: original reference; requester authentication method; requested change; old/new restricted values; supporting evidence; independent reviewer; affected services; revocation/notification receipts; lawful retention decision; closure proof.

| Test | Expected observation |
|---|---|
| Same name, different evidenced people | No automatic merge; review preserves both records |
| No smartphone or conventional evidence | Assisted alternative and reasoned review remain available |
| Expired or unverifiable source | No VERIFIED decision; case retained with next action |
| Cross-tenant lookup | Denied without leaking whether another person's record exists |
| Recovery request changes destination | Identity workflow cannot approve payment change |
| Withdrawal with legal hold | Optional use stops; narrowly retained evidence and explanation recorded |

Record tester, environment, expected/observed result, evidence, defect owner and independent retest. Actual identities, approved methods, retention periods and operating capacity cannot be determined from these design sources.