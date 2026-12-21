# Digital Strategy

| Field | Value |
|---|---|
| Title | AFRA Global - Digital Strategy |
| Document ID | AFRA-16-DIGITAL-STRATEGY |
| Version | 1.0.0 |
| Status | DRAFT - proposed design; adoption and implementation not established |
| Prepared | 2026-09-08 |
| Purpose | Specify inclusive digital service capabilities and the evidence required to accept them. |
| Scope | Identity, service digitisation, connectivity, payment interfaces, security and exit; excludes financial execution and AI governance changes. |
| Inherits | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md), Articles 2.4-2.5, 3, 5, 6.1, 7, 8 and 9.3 |
| Accountable role | Chief Technology Officer; proposed responsibility, not an appointment |
| Assurance | Security and Audit; independent review required |
| Classification | INTERNAL documentary requirements; ASSUMPTION for proposed design choices |
| Review trigger | Before adoption; material service, supplier, jurisdiction, data-use or security change |

## DEPENDENCIES

| Input | Acceptance evidence | Unresolved response |
|---|---|---|
| Development service mandate | Approved service scope, competent operating body and named human authority | Hold affected activation, not evidence gathering |
| Country/provincial eligibility | Current criterion-level CE/PE dossier and sector safeguards | No entry or enrolment on a technical test alone |
| Data authority | Purpose, lawful basis, residency, retention and source-use permission | Hold affected collection, transfer or publication |
| Resources and partners | Finance-reviewed funded horizon, contracts, staffing and fallback capacity | Do not promise service coverage |
| Operational acceptance | Tested support, incident, recovery and independent assurance records | Keep design distinct from operational release |

## REFERENCES

- [SCOPE.md](SCOPE.md) and [QUALITY_STANDARD.md](QUALITY_STANDARD.md): domain boundary and acceptance rules.
- [Operating model](../02_Strategy/OPERATING_MODEL.md): shared core, local interfaces and separate human responsibilities.
- [Operations manual](../29_Operations/OPERATIONS_MANUAL.md): activation, intake, handover and source-system reporting.
- [Data catalogue](../34_Data/DATA_CATALOGUE.md): dated source inventory, not proof of universal coverage.
- [Atlas data standard](../18_Atlas/ATLAS_DATA_STANDARD.md): provenance, geographic scope and missing-data treatment.

## APPROVALS

| Decision | Proposed reviewer/authority | Status | Record needed |
|---|---|---|---|
| Architecture and inclusive access | Chief Technology Officer and Operations lead | PENDING | Version-specific review and unresolved issues |
| Security, privacy and evidence | Security and Audit; competent privacy/legal reviewers | PENDING | Independent assessment and disposition |
| Adoption | Programme Owner | PENDING | Recorded decision, scope and effective date |
| Service activation | Applicable authenticated human authority | Not granted here | Separate accepted readiness dossier |

No reviewer appointment, financial resource, identity service, credential or live capability is established by this document.

## REVISION HISTORY

| Version | Date | Author | Change |
|---|---|---|---|
| 1.0.0 | 2026-09-08 | GitHub Copilot | Initial proposed capability design and acceptance instruments |

## CROSS REFERENCES

| Document | Interface |
|---|---|
| [Service levels](../29_Operations/SERVICE_LEVELS.md) | Owns approved service timings and coverage agreements |
| [Business continuity](../29_Operations/BUSINESS_CONTINUITY.md) | Owns exercises and safe restoration |
| [Supplier management](../29_Operations/SUPPLIER_MANAGEMENT.md) | Owns procurement, acceptance and exit procedures |
| [Healthcare outcome framework](../10_Healthcare/OUTCOME_FRAMEWORK.md) | Health measures require source-specific validation |
| [Education outcome framework](../11_Education/OUTCOME_FRAMEWORK.md) | Separates access, attendance and learning |

## APPENDICES

### A. Interpretation and Architecture Decision

All design choices below are ASSUMPTION, proposed for adoption and review on the trigger above. Charter protections are INTERNAL requirements. No measured performance, jurisdictional permission or completed deployment is claimed. The catalogue's acquisition entries do not themselves amend Charter parameters or prove coverage of a requested place, period or cohort. Older source tables describing absence are dated records, not a current inventory. Obtain scoped evidence before any factual release.

Use a shared service contract with locally governed implementations. Keep identifiable membership, consent and case data within the approved jurisdiction and purpose boundary. Exchange the minimum case reference and status necessary; a common user interface must not imply a global identity database. Maintain non-digital intake and benefit access without a smartphone, email address or paid connection. The service owner remains responsible for the same entitlement and appeal route across channels.

| Capability | Input | Output | Acceptance owner |
|---|---|---|---|
| Identity and access | Approved verification method, minimal evidence and local authority | Scoped participant reference and verification decision with appeal route | Identity steward and privacy reviewer |
| Service case management | Request, consent/basis and eligibility rule version | Assigned case, referral, accepted result or reasoned hold | Delivery service owner |
| Payment interface | Finance-reviewed obligation and separately authenticated human decisions | Traceable handoff and evidence-qualified reconciliation state | Finance; technical team cannot approve value |
| Connectivity and assistance | Site assessment and participant access needs | Tested channel, assisted service and continuity arrangement | Operations and inclusion lead |
| Reporting | Source-system events, metric contract and release approval | Scoped aggregates with freshness, limitations and audit trail | Data Director and independent reviewer |

AFRA's regulatory role is not merged with the development operator. Human financial paths retain authenticated RBAC, delegated authority, distinct maker, approver and executor, and reconciliation. AI/automation controls remain separately governed by existing instruments; this strategy changes no agent grants or gates and imposes no AI confirmation phrase on ordinary human actions.

### B. Service Digitisation Workflow

1. Operations registers a service journey, geography, accountable body and purpose. Record the current lawful manual process and its evidence, or mark it unverified; do not invent an existing service.
2. Map request, identity, consent, eligibility, referral, delivery, feedback, correction and appeal. Identify who decides each step and what evidence is required. Preserve a participant's original request time across channel changes.
3. Privacy/security reviewers assess data fields, residency, accessible authentication, abuse paths and supplier dependencies. Remove unjustified fields before prototyping. A missing lawful basis holds the affected processing.
4. The service owner defines a contract version and acceptance scenarios. Record language, literacy, disability, low-bandwidth, shared-device and loss-of-connectivity needs based on lawful assessment, not presumed population characteristics.
5. Test the digital and assisted journeys against identical decision rules. Use isolated, clearly labelled test records; test records never enter beneficiary totals or financial reporting.
6. Independent reviewers check access isolation, privacy, recovery, source lineage and exclusion risks. Record defects with owner, severity, affected action and retest evidence.
7. Applicable human authority accepts a bounded release using Operations' activation process. Documentation completion does not trigger activation. Communicate only verified service coverage.
8. Review actual requests, failed journeys, unresolved cases, complaints and channel disparities at the monthly operational review. Obtain evidence before interpreting a difference as causal or discriminatory.

### C. Service Contract Form

One record per service version and jurisdiction. Required fields cannot be replaced by prose assurances.

| Field | Type/constraint | Validation and use |
|---|---|---|
| service_id, version, change_id | Stable identifier, semantic version, unique change reference | Link revisions; do not overwrite earlier acceptance |
| scope | Service, local geographic code/source, population definition, exclusions | Must agree with mandate and eligibility evidence |
| accountable_party_ref, delegation_ref | Restricted evidence references | Resolve competent authority and validity before release |
| journey_steps | Ordered records of actor, action, input, output, decision rule and exception | Each step has an accountable human function |
| data_contract | Field name, type, necessity, lawful basis, recipient, residency, retention reference | Reject unknown processing basis; never embed credentials |
| channel_matrix | Channel, hours basis, languages, access adjustments, fallback and test reference | No digital-only benefit requirement |
| dependency_manifest | Provider/system, contract version, owner, failure behaviour, exit method | Test dependency loss, not only successful responses |
| acceptance_results | Scenario, expected result, observed result, evidence, reviewer, date | PASS requires observations, not a checked box |
| decision | APPROVED / RETURNED / HELD, actor, authority, scope, conditions, effective date | Approval is version-bound; changed scope reopens review |
| audit | correlationId, causationId, timestampUtc, eventType, record version | No participant secrets or direct identifiers in general logs |

### D. Failure, Continuity and Exit

Unknown authentication, authority or residency prevents the affected protected action. It does not erase a request or remove access to independent support. Record a minimal receipt and offer a lawful assisted route. An uncertain external payment outcome is reconciled by Finance, never automatically resent. Duplicate offline submissions link to a canonical case after human review where identity is ambiguous.

For supplier exit, obtain a documented export schema, lawful record-transfer basis, ownership of identifiers, retention/disposal duties and a tested recovery route before relying on the supplier. A contract promise alone is not portability evidence. Record a restoration test comparing source and exported record counts, versions, access permissions and unresolved items; do not expose personal records in the test report.

### E. Verification and Release Instrument

| Scenario | Required observed result | Evidence retained |
|---|---|---|
| Applicant has no personal device | Same eligibility and appeal route through assisted channel | Journey observations and participant-safe feedback |
| Network fails after request receipt | Receipt preserved; replay creates no duplicate case or instruction | Recovery trace and case reconciliation |
| User crosses tenant/site boundary | Protected record access rejected and safely audited | Negative authorisation test |
| Privileged human attempts own approval | Maker/approver/executor separation enforced | Role test and independent review |
| Upstream data becomes unavailable | View shows unavailable/stale, not zero or green | Source-failure test and release evidence |
| Supplier export/restoration exercised | Authorised records and restrictions survive transfer | Independent comparison and defect disposition |

Acceptance form: service/version; scenario IDs; tester; independent reviewer; source/test environment; expected/observed outcomes; evidence references; defects and closure; release authority; decision scope; expiry/review date. Unexecuted tests remain NOT TESTED. Budget, service targets, staffing, local law, source coverage and actual readiness require separate evidence; their values cannot be determined here.