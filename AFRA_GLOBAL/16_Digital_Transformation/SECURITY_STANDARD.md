# Security Standard

| Field | Value |
|---|---|
| Title | AFRA Global - Digital Security Standard |
| Document ID | AFRA-16-SECURITY-STANDARD |
| Version | 1.0.0 |
| Status | DRAFT - proposed controls, not a security certification |
| Prepared | 2026-09-08 |
| Purpose | Specify verifiable protection, detection, incident and recovery controls for digital services. |
| Scope | Digital service security and privacy interfaces; excludes changing AI governance or asserting deployed controls. |
| Inherits | [Charter](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md), Articles 2.5, 3, 5, 4.7 and 9.3 |
| Accountable role | Chief Technology Officer; service/control owners must be appointed |
| Assurance | Independent Security and Audit reviewers |
| Classification | INTERNAL requirements; ASSUMPTION proposed implementation controls |
| Review | Before adoption and release; incident, threat, dependency or data-use change |

## DEPENDENCIES

| Input | Evidence needed | Failure response |
|---|---|---|
| Service and data inventory | Purpose, owner, criticality, recipients, residency and retention | Do not process on an assumed legal basis |
| Human access authority | Named role grants, delegation, conflicts and revocation route | Deny protected actions with unknown authority |
| Incident and recovery arrangements | Verified contacts, permitted containment and independently tested recovery | Hold reliance on untested recovery |
| Supplier assurance | Scope-specific evidence and contract rights | Record supplier claim separately from verification |

## REFERENCES

- [Digital strategy](DIGITAL_STRATEGY.md): service boundaries and acceptance.
- [Incident management](../29_Operations/INCIDENT_MANAGEMENT.md): operational incident coordination.
- [Business continuity](../29_Operations/BUSINESS_CONTINUITY.md): recovery and acceptance evidence.
- [QUALITY_STANDARD.md](QUALITY_STANDARD.md): fail-closed security and residency.

## APPROVALS

| Decision | Proposed role | Status | Evidence |
|---|---|---|---|
| Control design | Chief Technology Officer and privacy reviewer | PENDING | Threat/data-flow review |
| Independent assurance | Security and Audit | PENDING | Test scope, findings and disposition |
| Adoption | Programme Owner | PENDING | Version-specific decision |

This draft neither appoints security officers nor attests credentials, certificates, regulatory compliance or operating readiness.

## REVISION HISTORY

| Version | Date | Author | Change |
|---|---|---|---|
| 1.0.0 | 2026-09-08 | GitHub Copilot | Proposed control matrix, incident interface and security verification form |

## CROSS REFERENCES

- [Digital identity](DIGITAL_IDENTITY.md): verification and recovery.
- [Payment rails](PAYMENT_RAILS.md): human financial separation and uncertain outcomes.
- [Connectivity programme](CONNECTIVITY_PROGRAMME.md): shared devices and offline custody.
- [Digital inclusion](DIGITAL_INCLUSION.md): accessible security alternatives.

## APPENDICES

### A. Threat Review and Control Matrix

PROPOSED / ASSUMPTION: assess participant harm, confidentiality, integrity, availability and misleading evidence at each trust boundary. Basis: Charter P5/P6, S4 and RISK-07. Review these control choices before adoption. Use actual service data-flow diagrams, not an assumed technology deployment.

| Control | Required design behaviour | Verification evidence |
|---|---|---|
| Least privilege | Authorise server-side by tenant, purpose, role, record and action; deny unknown scope | Cross-tenant, expired grant and unauthorised-action negative tests |
| Human financial separation | Bind distinct maker, approver and executor to valid delegation and payload | Self-approval, changed payload and role-conflict tests |
| Authentication and recovery | Approved strong methods with accessible assisted alternatives; recovery no weaker than necessary identity assurance | Lost-factor and shared-device tests; no passwords in case notes |
| Data minimisation | Field-level purpose, lawful basis, residency and retention; restrict sensitive evidence | Approved inventory and attempted prohibited transfer test |
| Secure transport and storage | Approved cryptographic configuration, protected key custody and access-managed records | Configuration review and independent verification; no secrets in documentation |
| Input and interface integrity | Typed schemas, bounded inputs, authenticated callbacks and replay handling | Malformed, duplicate, out-of-order and tampered-message tests |
| Audit | Versioned decisions, actors and correlation; detect missing/altered records | Trace a journey and a failed decision; test evidence access boundaries |
| Dependency/change control | Reviewed provenance, supported components, rollback and exit | Change manifest, test report and restoration evidence |
| Detection and continuity | Monitor failed access, integrity faults and missing telemetry; preserve safe service access | Detection exercise and independently checked recovery |

Do not assign a certification label based on this matrix. A control can be DESIGNED, TESTED_FOR_SCOPE, FAILED, UNKNOWN or EXPIRED; those states do not imply an external audit opinion. Exceptions cannot waive mandatory Charter protections or change AI permissions. Ordinary authenticated human workflows are not subject to newly invented AI gates.

### B. Release and Access Workflow

1. Service owner submits version, trust boundaries, data inventory, dependencies and intended users.
2. Security reviewer records threats, mitigations, test scope and residual risks; privacy/counsel reviews jurisdiction-specific obligations and transfers.
3. Access custodian assigns named human roles only on evidenced authority, with expiry/review and a tested revocation route. Grant review is independent where duties conflict.
4. Test both permitted and prohibited actions, including dependency failure and unavailable authority. Unknown mandatory control state holds the affected protected action.
5. Independent assurance reviewer records findings and retests fixes. The applicable human authority decides release within evidenced scope, not by counting green boxes.
6. Reassess after material change; revoke obsolete access and reconcile grants against actual role needs. Never infer lawful permissions from a successful login.

### C. Incident and Exception Instrument

Record incident_id, correlationId, causationId, eventType, timestampUtc, discovered_at with source zone, service/version, affected data category/scope, reporter role, observed evidence, uncertainty, severity basis, containment authority, actions, decision times, notification-law assessment, recovery tests and independent closure. General alerts contain only safe references, not personal or credential content.

On suspected compromise, preserve evidence, restrict the affected operation through authorised operational controls, and route to verified incident contacts. Assess required external notifications with competent human counsel/incident authority using applicable deadlines; no universal deadline is invented here. Urgent protection does not wait for a dashboard update. Failed notification remains open with an alternate verified route and acknowledgement requirement.

If audit persistence fails, do not falsely certify a protected decision as recorded or successful. Hold new affected protected actions under the adopted service design, preserve a controlled incident receipt where lawful, reconcile externally uncertain outcomes and restore evidence before declaring recovery. This is not a new AI authority rule. Keep safe assisted intake available without bypassing access controls.

### D. Verification Form and Limits

One test record contains control_id, service/version, test-data classification, preconditions, expected result, observed result, evidence locator/hash, tester, independent reviewer, defect, remediation owner, retest date and disposition. Negative tests include access to another tenant, revoked account, replayed callback, malicious input, unlawful export, lost shared device and tampered audit record. Recovery tests prove restored data, permissions and unresolved-case accounting, not merely process uptime.

Acceptance requires complete mandatory evidence, reviewed residual risks, successful scoped tests and a human adoption/release decision. Actual key custody, authentication provider, notification rules, retention periods, incident staffing, threat inventory and certification status cannot be determined from this design. Request their records before operational reliance.# Security Standard

| Field | Value |
|---|---|
| Title | AFRA Global - Digital Service Security Standard |
| Document ID | AFRA-16-SECURITY-STANDARD |
| Version | 1.0.0 |
| Status | DRAFT - proposed technical assurance instrument; not a certification |
| Prepared | 2026-09-08 |
| Purpose | Specify testable protections for programme digital services and their evidence. |
| Scope | Access, data, interfaces, supply chain, incident response and recovery; excludes AI authority changes, live configuration changes and financial execution. |
| Inherits | [Charter](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md), Articles 2.5, 3, 5, RISK-07 and 9.3 |
| Accountable role | Chief Technology Officer; proposed responsibility |
| Assurance | Security and Audit independent of implementation |
| Classification | INTERNAL protections; ASSUMPTION for proposed technical controls |
| Review trigger | Before adoption/release; threat, dependency, data-use or jurisdiction change |

## DEPENDENCIES

| Input | Required evidence | Hold condition |
|---|---|---|
| Service and data inventory | Purpose, assets, trust boundaries, lawful basis, residency and owners | Unmapped sensitive processing cannot be accepted |
| Human roles | Authenticated identity, scoped delegation, conflicts and independent cover | Unknown authority denies the affected protected operation |
| Supplier/system interfaces | Accepted contract, support and security evidence | No reliance on unverified control claims |
| Response and recovery | Verified contacts, lawful record custody, tested restore and continuity | No assertion of resilience from a backup setting alone |

## REFERENCES

- [Charter](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md): privacy, separation, national law and fail-closed controls.
- [SCOPE.md](SCOPE.md) and [QUALITY_STANDARD.md](QUALITY_STANDARD.md): security and resilience acceptance.
- [Operations manual](../29_Operations/OPERATIONS_MANUAL.md): activation and operational evidence.
- [Incident management](../29_Operations/INCIDENT_MANAGEMENT.md) and [Business continuity](../29_Operations/BUSINESS_CONTINUITY.md): response ownership.

## APPROVALS

| Review | Proposed role | Status | Required evidence |
|---|---|---|---|
| Technical control design | Chief Technology Officer | PENDING | Threat model and control tests |
| Independent security/privacy assurance | Security and Audit with privacy/legal review | PENDING | Findings and accepted disposition |
| Adoption | Programme Owner | PENDING | Version-specific decision |

No security certificate, deployed control, secret store or staffed response function is evidenced by this draft.

## REVISION HISTORY

| Version | Date | Author | Change |
|---|---|---|---|
| 1.0.0 | 2026-09-08 | GitHub Copilot | Proposed control matrix, exceptions and assurance forms |

## CROSS REFERENCES

- [DIGITAL_IDENTITY.md](DIGITAL_IDENTITY.md): identity scope and recovery.
- [PAYMENT_RAILS.md](PAYMENT_RAILS.md): human approval binding and reconciliation.
- [CONNECTIVITY_PROGRAMME.md](CONNECTIVITY_PROGRAMME.md): shared devices and offline queues.
- [DIGITAL_INCLUSION.md](DIGITAL_INCLUSION.md): accessible authentication alternatives.

## APPENDICES

### A. Threat and Control Matrix

Treat this matrix as proposed acceptance criteria, not evidence that controls exist. Implement through separately authorised engineering procedures. It leaves existing AI governance unchanged and does not impose AI gates on authenticated human workflows.

| Threat/boundary | Required design behaviour | Verification evidence |
|---|---|---|
| Impersonation or stolen session | Approved strong authentication for risk-sensitive actions; accessible recovery; expiry and revocation | Invalid, expired and revoked-session tests; recovery abuse tests |
| Cross-tenant disclosure | Server-side tenant, purpose and object authorisation on every protected request | Negative tests for read, search, export, attachment and indirect-reference paths |
| Conflicted human financial decision | Authenticated RBAC/delegations and distinct maker, approver and executor; version-bound approval | Self-approval, executor conflict, expired delegation and changed-payload tests |
| Data exposure | Minimum fields; protected transport/storage; lawful residency including backups, logs and suppliers | Data-flow review and export/access test |
| Secret exposure | Approved managed secret references, rotation and revocation; no secret values in documents, clients or logs | Scan and rotation/revocation test; record references only |
| Forged/replayed integration event | Authenticate origin; validate schema, freshness and event identity; idempotent processing | Forged, duplicated, out-of-order and malformed event tests |
| Unsafe input | Structured parsers, bounded input and parameterised queries; no dynamic execution of user text | Invalid encoding, oversized payload and schema rejection tests |
| Supplier compromise | Versioned dependencies, provenance, vulnerability review, least privilege and tested exit | Component inventory, review findings and rollback/exit test |
| Silent failure or lost audit | Structured error evidence with correlation and protected durable delivery | Simulated audit/notification outage and recovery reconciliation |
| Recovery failure | Protected, residency-compliant backups and tested recovery with business acceptance | Restore exercise with source comparison and unresolved defects |

No universal timeout, retention duration, algorithm choice, availability target or numeric risk threshold is adopted by this document. Record the applicable approved configuration and its basis. Where a required security control cannot be evaluated, fail the affected protected action under RISK-07; keep lawful support and incident routes available.

### B. Release Assurance Workflow

1. Service owner identifies assets, users, adversarial misuse cases, data flows, dependencies and human decisions. Include logs, exports, cached content and assisted devices in the boundary map.
2. Privacy/legal reviewer confirms purpose, lawful basis, residence and transfer constraints. Authentication does not authorise new data use.
3. Implementer maps each threat to a control, configuration reference, owner and failure behaviour. No credential values enter the review pack.
4. Tester exercises successful and negative paths in an isolated authorised environment. Use labelled fixtures, not live participant data unless specifically lawful and approved.
5. Independent reviewer examines observations, not only test pass summaries. Unresolved mandatory failures hold the affected release. A risk acceptance cannot waive a Charter requirement.
6. Human release authority records the exact version, scope and conditions. Deployment and AI governance remain outside this document. A changed boundary reopens affected assurance checks.

### C. Audit and Exception Contract

| Field | Validation/use |
|---|---|
| event_id, eventType | Unique event reference and controlled type |
| correlationId, causationId | Trace the user case/change and triggering event; null causation only for a recorded root event |
| timestampUtc, source_time | Preserve event/receipt distinction and source zone |
| actor_ref, actor_kind, authority_ref | Restricted identity reference; distinguish human, service and AI/automation |
| scope, operation, object_ref | Tenant/purpose and protected target without direct personal identifiers |
| decision, reason_code | ALLOWED / DENIED / ERROR / UNKNOWN with specific control reason |
| evidence_ref, record_version | Immutable source/version reference; integrity alone does not prove external truth |
| delivery_state | Pending/acknowledged/error routing receipts; no fictitious notification success |

Caught errors require structured logs and mapped error/audit routing with correlation and severity; sensitive incident details stay in the restricted case store. If the event or notification path fails, retain a durable protected pending record, invoke the verified alternate contact and reconcile acknowledgements later. Where required financial approval/audit evidence cannot be recorded, hold that affected action; do not silently proceed or fabricate a receipt.

Exception form: control ID; asset/version; observed failure; evidence; affected users/actions; containment; lawful fallback; responsible human; escalation/contact receipt; next review; corrective change; independent retest; closure authority. UNKNOWN is not an exception approval. No exception grants broader agent tools or weakens existing AI gates.

### D. Incident and Recovery Handoff

Use the adopted Operations incident procedure and verified local protection routes. Preserve evidence, contain affected access through authorised operators, assess participant harm and legal notification requirements with competent reviewers, and record actual notifications. A suspected data incident does not establish a breach or identity compromise without evidence; document confidence and alternatives.

Restore in an isolated controlled environment. Compare record identities, versions, audit continuity, access restrictions and pending operations. Reconcile any uncertain payment state through Finance before resuming the affected workflow. Record actual recovery observations against the adopted target, with targets remaining UNSET where not approved.

### E. Acceptance Form

Required fields: service/version; threat model reference; control/configuration references; lawful data boundary; test environment; scenario and expected result; observed result/evidence; tester; independent reviewer; findings; corrections/retests; release decision; effective scope; review trigger. Exercise denied access without revealing object existence, stale permissions, unavailable policy store, offline device loss, duplicate messages, log redaction and full restoration. A test not executed is NOT TESTED, never PASS. Actual security posture cannot be determined from this standard alone.