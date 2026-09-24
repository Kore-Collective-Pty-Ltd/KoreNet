# Digital Inclusion

| Field | Value |
|---|---|
| Title | AFRA Global - Digital Inclusion |
| Document ID | AFRA-16-DIGITAL-INCLUSION |
| Version | 1.0.0 |
| Status | DRAFT - proposed rights-preserving service design |
| Prepared | 2026-09-08 |
| Purpose | Make digital and assisted service journeys accessible without changing entitlement or charging for access. |
| Scope | Channel parity, accessibility, language, assistance, complaints and measurement; no assertion of local need or coverage. |
| Inherits | [Charter](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md), Articles 3, 5.1, 6.5 and 9.2-9.3 |
| Accountable role | Chief Technology Officer with proposed inclusion and delivery leads; assignments require evidence |
| Assurance | Security and Audit; participant-protection review |
| Classification | INTERNAL requirements; ASSUMPTION proposed methods |
| Review | Before adoption; channel, eligibility, language, interface or complaint-pattern change |

## DEPENDENCIES

| Input | Required evidence | Unresolved response |
|---|---|---|
| Entitlement and participation rules | Approved objective eligibility and free participation | No channel-specific eligibility invention |
| Local access assessment | Lawfully collected user needs and verified service arrangements | Do not infer disability, language or literacy from identity |
| Assisted service resources | Named trained staff, safe venues, coverage and supervision | Do not advertise unverified assistance |
| Grievance route | Independent reviewer and tested accessible contact channels | Resolve before relying on appeal access |

## REFERENCES

- [QUALITY_STANDARD.md](QUALITY_STANDARD.md): digital access is never a benefit precondition.
- [Digital strategy](DIGITAL_STRATEGY.md): common service journey and activation.
- [Operations manual](../29_Operations/OPERATIONS_MANUAL.md): accessible intake and complaint handling.
- [Education outcome framework](../11_Education/OUTCOME_FRAMEWORK.md): lawful disaggregation and unknown outcomes.

## APPROVALS

| Decision | Proposed role | Status | Evidence |
|---|---|---|---|
| Journey and accessibility design | Inclusion lead and delivery owner | PENDING | User-journey tests and barrier disposition |
| Privacy/security and fairness | Security and Audit | PENDING | Independent review |
| Adoption | Programme Owner | PENDING | Scope, version and effective date |

No support appointment, participant population or delivered adjustment is established here.

## REVISION HISTORY

| Version | Date | Author | Change |
|---|---|---|---|
| 1.0.0 | 2026-09-08 | GitHub Copilot | Proposed channel parity, assistance, barrier record and verification |

## CROSS REFERENCES

- [Digital identity](DIGITAL_IDENTITY.md): evidence alternatives and recovery.
- [Connectivity programme](CONNECTIVITY_PROGRAMME.md): no-device and offline journey.
- [Security standard](SECURITY_STANDARD.md): assistance without sharing credentials.
- [Payment rails](PAYMENT_RAILS.md): participant-controlled account review and human decisions.

## APPENDICES

### A. Equivalent Access Workflow

PROPOSED / ASSUMPTION: one eligibility and case lifecycle across self-service, supported digital and permitted non-digital channels. Basis: Charter P1-P8 and the domain quality rule. Review before adoption. Equivalent access means the same rights, evidence standards and accountable decision, not an unsupported promise of identical delivery times.

1. Ask which safe language, channel and adjustment the person needs, without requiring disclosure of a diagnosis or ownership of a device. Explain free participation and independent complaint access.
2. Offer an available, verified route. A person without email, a smartphone, literacy in the interface language or a stable connection receives an assisted route under the same entitlement policy. Do not redirect indefinitely to an inaccessible application.
3. Staff explain necessary processing and optional choices in understandable language. Check comprehension through explanation in the person's own words where appropriate; a tick or signature alone is not proof of understanding.
4. Assistance records the participant's decision and staff role. Staff must not impersonate the person, request passwords, retain one-time codes or approve financial actions on their behalf without lawful specific authority.
5. Capture the request once, preserve original time, and provide a safe receipt. Channel transfer retains the case ID and owner; it must not restart a queue or erase earlier failures.
6. Communicate result, unresolved evidence, next action, correction, withdrawal and appeal using the agreed channel. No reply is UNKNOWN, not satisfaction or acceptance.
7. Review barriers with service and protection owners. Correct service design with tested changes; complaints cannot reduce entitlement or trigger retaliation.

### B. Journey Requirements and Barrier Form

| Instrument field | Contract | Verification |
|---|---|---|
| journey_id, service_version, channel | Stable journey and case links, channel classification | Compare like stages; avoid double-counting channel transfers |
| need | Requested language, functional adjustment, safe contact or assistance | Minimum necessary; unknown/declined not inferred |
| barrier | Stage, observed problem, reporter type and evidence | Distinguish reported barrier from confirmed cause |
| effect | Unable to start / interrupted / delayed / completed with assistance / unknown | Completion is not entitlement or outcome proof |
| adjustment | Proposed action, lawful basis, owner, resources and participant preference | Do not promise unapproved support |
| consent_and_choice | Notice/version, necessary basis, optional permissions and comprehension record | No bundled marketing, research or compulsory recruitment |
| disposition | Accepted / rework / unresolved; evidence and notification result | Independent appeal reference required for challenged decisions |
| privacy_and_audit | Restricted case locator, retention basis, correlationId, causationId, timestampUtc, eventType | No diagnosis or financial details in broad reports |

### C. Interface and Assisted-Service Acceptance

Test keyboard navigation, visible focus, meaningful labels, logical reading order, text resizing/reflow, error identification, contrast under Charter BR-05, and non-colour status cues. Test forms at low bandwidth, after interruption and on shared devices. Preserve entered information only within the approved privacy/security design; never retain secrets to make recovery easier.

For translated material, record source version, translator/reviewer competence, terminology decisions and comprehension testing. Machine output alone is not a reviewed local-language notice. Accessible financial interfaces expose ordinary authenticated human decisions under delegated RBAC/maker-checker; these designs do not introduce AI gates or alter AI authority.

### D. Exceptions, Measurement and Verification

| Scenario | Required response | Acceptance evidence |
|---|---|---|
| Requested adjustment unavailable | Explain limit; arrange verified alternative and named follow-up | Participant-safe confirmation or unresolved status |
| Interpreter or helper has a conflict | Offer independent assistance; protect private choice | Conflict and replacement record |
| Identity evidence difficult to obtain | Proportionate assisted review under local policy | Reasoned decision and appeal; no invented identity |
| Suspected coercion or harm | Use verified safeguarding route immediately | Restricted referral and acknowledged receipt |
| Channel handoff fails | Retain owner and original receipt; incident/escalation | End-to-end reconciliation of case status |

Measure barriers and assistance using source-system events and a registered metric contract: defined eligible journeys, observed attempts, successful completions, unresolved results, withdrawals and missing returns. Do not equate a higher assistance rate with failure or improved access without context. Compare equivalent service/cohort/period definitions; suppress unsafe small-group outputs and state missingness. Targets and disclosure thresholds require approved basis and review dates.

Verification form: service/channel/version; scenario; recruited test participants or approved test method; lawful consent/basis; expected/observed result; accessibility defect; evidence; independent reviewer; remedy; retest; release decision. Test no-device intake, inaccessible language, shared phone, lost connection, keyboard-only use, independent appeal and withdrawal. These are required scenarios, not reported results. Local needs, staffing, real channel parity and actual beneficiary experience remain unverified inputs.# Digital Inclusion

| Field | Value |
|---|---|
| Title | AFRA Global - Digital Inclusion and Equivalent Access |
| Document ID | AFRA-16-DIGITAL-INCLUSION |
| Version | 1.0.0 |
| Status | DRAFT - proposed service instrument; no coverage or delivery claim |
| Prepared | 2026-09-08 |
| Purpose | Make service access, correction and appeal usable without personal digital access. |
| Scope | Assisted/non-digital journeys, accessibility, training, barrier review and verification; excludes new benefit eligibility rules. |
| Inherits | [Charter](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md), Articles 3, 5.1, 6 and 9.2-9.3 |
| Accountable role | Chief Technology Officer with service and inclusion leads; proposed allocation |
| Assurance | Security and Audit with participant-protection review |
| Classification | INTERNAL rights; ASSUMPTION for proposed delivery design |
| Review trigger | Before adoption; channel, language, access, complaint or service change |

## DEPENDENCIES

| Input | Required evidence | Unknown response |
|---|---|---|
| Service rules and rights | Approved eligibility, consent and appeal procedure in usable language | No invented exclusions or enrolment decision |
| Local access needs | Lawful scoped assessment, participant feedback and limitations | Do not infer traits from geography or identity |
| Assisted capacity | Named authorised staff, safe locations, coverage and resources | Publish only verified availability |
| Secure methods | Accessible verification and representative-authority rules | No credential sharing as an accessibility workaround |

## REFERENCES

- [SCOPE.md](SCOPE.md) and [QUALITY_STANDARD.md](QUALITY_STANDARD.md): digital access is never a benefit precondition.
- [Charter](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md): P1..P8, MEM-01..07 and WCAG 2.2 AA requirement BR-05.
- [Operations manual](../29_Operations/OPERATIONS_MANUAL.md): intake, complaints and actual staffed coverage.
- [Education outcome framework](../11_Education/OUTCOME_FRAMEWORK.md): lawful disaggregation, missingness and no causal inference from access measures.

## APPROVALS

| Review | Proposed role | Status | Required evidence |
|---|---|---|---|
| Equivalent service journey | Service owner and inclusion lead | PENDING | Tested channel matrix and barrier dispositions |
| Privacy, safety and accessibility | Security and Audit with competent reviewers | PENDING | Review observations, not a compliance badge |
| Adoption | Programme Owner | PENDING | Version-specific decision |

## REVISION HISTORY

| Version | Date | Author | Change |
|---|---|---|---|
| 1.0.0 | 2026-09-08 | GitHub Copilot | Proposed inclusive workflows, forms and verification |

## CROSS REFERENCES

- [DIGITAL_IDENTITY.md](DIGITAL_IDENTITY.md): proportionate verification and independent recovery.
- [CONNECTIVITY_PROGRAMME.md](CONNECTIVITY_PROGRAMME.md): site-specific access and continuity.
- [SECURITY_STANDARD.md](SECURITY_STANDARD.md): accessible protections without weakened authorisation.
- [PAYMENT_RAILS.md](PAYMENT_RAILS.md): human financial approvals remain separate from assistance.

## APPENDICES

### A. Equivalent Journey Contract

This proposed instrument sets no new eligibility criteria. No demographic, literacy, connectivity or disability distribution is asserted. Ask about functional needs only where necessary and lawful; allow unknown/declined responses without treating them as absence of need.

| Journey | Digital route | Assisted/non-digital requirement | Equality check |
|---|---|---|---|
| Discover service | Accessible current notice | Local-language explanation in a verified safe channel | Same eligibility, costs and limitations disclosed |
| Request service | Accessible minimal form and receipt | Authorised worker records the person's request and provides safe receipt | Same original receipt time and queue rules |
| Verify identity/eligibility | Approved purpose-specific method | Approved alternative evidence/review route | No automatic rejection for lack of device/email |
| Give consent | Accessible notice with separable choices | Explanation and recorded understanding in chosen language/method | No bundled optional uses or pressure to consent |
| Receive service/status | Authorised account or safe chosen channel | Safe in-person/other approved delivery and communication | No digital-only benefit collection |
| Correct, withdraw or complain | Accessible independent request route | Independent assistance with receipt and reasons | No penalty, recruitment condition or staff retaliation |

Training and equipment access are optional support, not conditions for service. Charter P3/P4 prohibit charging for benefit entry and recruitment-linked rewards. Assistance cannot create a power of attorney or authority to control a participant's account.

### B. Assisted Service Workflow

1. Record the requested task, preferred language/channel and functional adjustment with permission and minimal data. Offer privacy for sensitive requests; do not announce a person's case in a queue.
2. Explain service rules and optional processing separately. Confirm understanding through the participant's chosen communication method; staff record the method, not an unsupported judgement of capacity.
3. Authenticate the worker and verify any representative's lawful authority, scope and validity. The worker never requests or retains private credentials. Unclear representative authority routes to competent review while safe information and complaint access remain available.
4. Enter the request into the authorised source case system and read back or otherwise make the recorded content accessible for confirmation. Retain original request time and consent/basis evidence.
5. Provide an accessible receipt, next step and verified contact route. Do not promise response times not supported by the adopted service agreement.
6. Transfer to the qualified service decision-maker. A helper is not an identity verifier, clinical practitioner or financial approver merely by helping with a form.
7. Confirm the outcome through a safe chosen route. Silence does not establish satisfaction or completion; preserve unresolved contact and independent appeal.

Human financial decisions use authenticated RBAC and separate maker, approver and executor. Assistance neither bypasses these controls nor imposes AI runbook gates on the human. Existing AI governance is unchanged.

### C. Barrier and Adjustment Form

| Field | Type/constraint |
|---|---|
| case_ref, service_version, location_scope | Source-system references; geography and period explicitly defined |
| barrier_category | Device / connectivity / language / literacy / sensory / mobility / authentication / safety / other / declined |
| observed_basis | Participant report or test observation, evidence reference, date and limitations; no inferred diagnosis |
| requested_adjustment | Functional requirement and safe communication preference |
| consent_or_basis_ref | Necessity, retention, access and processing authority |
| proposed_response | Service-equivalent alternative, owner and actual availability evidence |
| decision | ACCEPTED / REVIEW / UNAVAILABLE / DISPUTED with reasons and next action |
| participant_feedback | Received / declined / no response; feedback text restricted where sensitive |
| verification | Outcome evidence, independent reviewer where needed, unresolved issues and review date |
| audit | correlationId, causationId, timestampUtc, eventType and revision |

An UNAVAILABLE adjustment is an unresolved service barrier, not loss of entitlement. Escalate to the service owner for a lawful alternative and record the participant-safe response. Do not collect a medical history to justify an ordinary interface adjustment.

### D. Accessibility and Exception Handling

Apply Charter BR-05's WCAG 2.2 AA requirement as an acceptance target; this draft is not a conformance report. Test keyboard-only operation, readable focus, screen-reader labels, zoom/reflow, error identification, sufficient contrast, alternatives to audio/visual-only information and accessible session recovery. Do not use colour alone to distinguish failed, unknown and successful states. Accessible timeout arrangements must preserve security and entered work without silently extending financial authority.

When a network, device or staffed site fails, offer a verified alternate or record the interruption honestly. Protect original receipts and reconcile offline records under Operations procedures. Where safety is at risk, use verified protection contacts without waiting for a dashboard update. Disputed denial goes to an independent reviewer, not back solely to the worker or provider being challenged.

### E. Verification and Reporting

| Test | Required outcome |
|---|---|
| No device, phone number or email | Complete request and appeal through an approved assisted route |
| Keyboard/screen-reader journey | Complete task with understandable labels, focus and errors |
| Consent to service, decline research | Service access unchanged; optional use not recorded as consented |
| Shared-device session ends | Next user cannot retrieve prior personal content |
| Helper seeks financial approval role | Assistance does not confer authority or enable self-approval |
| Participant contests recorded answer | Correction/appeal available with original history retained |

Test form: service/version; journey/channel; access conditions; consented tester participation; expected/observed result; evidence; barriers; fix owner; retest; independent review; release decision. Use labelled test records outside actual metrics.

Monthly reporting separates received requests, valid completed journeys, known failures, withdrawals and unknown outcomes by channel where privacy permits. Completion ratio uses all in-scope requests due for outcome at the agreed cutoff, with unknown outcomes retained and completeness disclosed; no denominator or unreliable cohort means not calculable. Compare equivalent tasks/periods only. Channel differences do not establish cause; report selection and missingness. Actual barriers, counts, thresholds and capacity require scoped source evidence.