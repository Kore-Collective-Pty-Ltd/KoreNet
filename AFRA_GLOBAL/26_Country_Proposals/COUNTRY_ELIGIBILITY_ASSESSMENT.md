# Country Eligibility Assessment

| Field | Value |
|---|---|
| Title | AFRA Global - Country Eligibility Assessment Instrument |
| Document ID | AFRA-26-COUNTRY-ELIGIBILITY-ASSESSMENT |
| Version | 1.0.0 |
| Status | DRAFT - unpopulated assessment method; no country eligibility determination |
| Prepared | 2026-09-08 |
| Purpose | Evaluate every CE criterion with scoped, current evidence and independent human review. |
| Scope | CE-01..08 assessment, expiry and challenge; excludes waivers, sanctions determinations from recall and execution. |
| Inherits | [Charter](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md), Articles 3, 5.2, 7.1 and RISK-07 |
| Accountable role | Regional Director; named assessor must be assigned |
| Assurance | The Jurist with qualified domain reviewers and independent Audit |
| Classification | INTERNAL criterion requirements; ASSUMPTION proposed assessment procedure |
| Review | Before presentation/entry; instrument, law, sanctions, channel, partner or safety change |

## DEPENDENCIES

| Input | Required evidence | Effect of uncertainty |
|---|---|---|
| Country/activity scope | Coded country source, services, parties, period and proposed commitments | Assessment cannot apply to an unspecified activity |
| Competent human reviewers | Authority, competence, independence and conflict declarations | No PASS on an unqualified self-review |
| Source access | Lawful access to instruments, permissions and operational evidence | UNKNOWN, not FAIL as a factual claim |
| Decision custody | Versioned evidence register with restricted access and review dates | No untraceable release verdict |

## REFERENCES

- [Charter](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md): exact CE-01..08 definitions.
- [QUALITY_STANDARD.md](QUALITY_STANDARD.md): no presentation before every criterion is evidenced.
- [Country accession template](../06_Treaties/COUNTRY_ACCESSION_TEMPLATE.md): upstream external-use restriction.
- [Operating model](../02_Strategy/OPERATING_MODEL.md): separation and country interface.

## APPROVALS

| Review/decision | Proposed role | Status | Evidence required |
|---|---|---|---|
| Method | Regional Director and The Jurist | PENDING | Criterion mapping and legal/evidence review |
| Independent challenge | Audit Branch | PENDING | Review findings and dispositions |
| Adoption | Programme Owner | PENDING | Approved version and scope |
| Country verdict | Applicable authorised human | Not supplied here | Populated assessment and source evidence |

## REVISION HISTORY

| Version | Date | Author | Change |
|---|---|---|---|
| 1.0.0 | 2026-09-08 | GitHub Copilot | Proposed complete CE evidence matrix and decision form |

## CROSS REFERENCES

- [COUNTRY_PROPOSAL_TEMPLATE.md](COUNTRY_PROPOSAL_TEMPLATE.md): consumes current eligibility snapshot.
- [GOVERNMENT_ENGAGEMENT_PROTOCOL.md](GOVERNMENT_ENGAGEMENT_PROTOCOL.md): evidence enquiry boundary.
- [COUNTRY_PIPELINE.md](COUNTRY_PIPELINE.md): holds and reassessment transitions.
- [COUNTRY_RISK_STANDARD.md](COUNTRY_RISK_STANDARD.md): treatment does not waive mandatory criteria.

## APPENDICES

### A. Criterion Evidence Matrix

The requirements below are INTERNAL, sourced from Charter Article 7.1. Review methods are proposed ASSUMPTION pending adoption. No actual country verdict or current source survey is supplied.

| Criterion | Evidence needed for PASS in the assessed scope | Proposed reviewer | Insufficient substitute |
|---|---|---|---|
| CE-01: executed participation instrument by competent national authority | Executed instrument, signatory capacity, scope, required ratification/effectiveness and counsel interpretation | Competent counsel and country lead | Meeting, letter of intent, programme signature or unused template |
| CE-02: lawful activity and required licence held | Activity-specific legal review, applicable regulator/issuer evidence and valid permissions | Competent counsel/compliance | Claimed internal jurisdiction or generic registration |
| CE-03: no sanctions prohibiting activity | Current authoritative applicable screening/legal assessment, parties/activity coverage and unresolved-match disposition | Qualified sanctions/compliance reviewer | Country reputation, old list or a no-match without source coverage |
| CE-04: lawful regulated transmission | Provider-issued scope/acceptance, lawful channel evidence and exact activity/currency review | Finance and competent counsel | Reachable endpoint, sandbox success or internal payment receipt |
| CE-05: lawful participant data holding | Purpose/lawful basis, local storage and transfer assessment, processor terms and custody controls | Privacy lead and counsel | Consent alone where other requirements apply |
| CE-06: accountable contractible partners | Capacity/due-diligence evidence, enforceable accountability arrangements and delivery scope | Operations, procurement and counsel | Unverified partner list or verbal interest |
| CE-07: possible independent in-country audit | Lawful access, independent reviewer arrangements, records availability and practical verification method | Audit Branch independent of delivery | Delivery self-attestation or a dashboard login |
| CE-08: staff/participant safety reasonably assured | Scoped safety assessment, safeguarding/referral arrangements, mitigation and competent review | Safety/protection leads | National average risk score or unsupported guarantee |

National law governs. Programme instruments do not bind non-participants, create territory or establish sovereign recognition. The external-use restriction on the accession draft remains; counsel must validate the actual legal route without adopting that draft's unsupported absence statements.

### B. Assessment Record Schema

| Field | Required contract |
|---|---|
| assessment_id, version, previous_version | Stable ID and immutable revision chain |
| scope | Country code/source, assessed parties, activities, currencies where relevant, period and exclusions |
| criterion_id | Exactly one row per CE-01..08; duplicates and omissions invalid |
| result | PASS / FAIL / UNKNOWN / DISPUTED; no N/A or waiver |
| finding_classification | VERIFIED / INTERNAL / ASSUMPTION / UNSET / DISPUTED, separate from gate result |
| evidence | Issuer, record/field, date, version/hash, authorised locator, licence/use basis where relevant |
| applicability | Covered party/activity/geography and validity/expiry or review trigger |
| reasoning | How evidence satisfies or fails the exact criterion, limitations and confidence |
| review | Named assessor, competent independent reviewer, conflicts/recusal and review time |
| decision | Authorised human, delegation, scope, verdict, conditions and next review |
| audit | correlationId, causationId, timestampUtc, eventType and source versions |

Null evidence needs a specific request, owner and next review date. UNKNOWN means insufficient evidence for a verdict; it does not mean no licence, no partner or no funds exist. An INTERNAL source cannot alone establish a required counterparty-issued fact.

### C. Decision and Reassessment Workflow

1. Freeze country/activity scope and assign competent, unconflicted reviewers. Obtain approved records only; never infer sanction status, legal effect or partner identity from names.
2. Assess all eight criteria separately; retain contradictory records and mark DISPUTED. Verify originals/issuer authenticity through permitted channels and record limitations.
3. Independently challenge PASS findings, including scope mismatch and expiry. Evidence valid for a different entity, currency or activity is not applicable.
4. Overall verdict is ELIGIBLE_FOR_ASSESSED_SCOPE only if every criterion is PASS and all relied-upon evidence remains valid. Otherwise use HOLD_UNKNOWN, HOLD_DISPUTED or NOT_ELIGIBLE_FOR_ASSESSED_SCOPE for an evidenced failure; preserve all reasons rather than hiding them behind a single status.
5. Human authority records verdict and scope. Neither the verdict nor proposal presentation is financial execution, enrolment or operational launch authority.
6. Recheck before each presentation/entry and on material change. Expired or withdrawn evidence suspends reliance, invalidates dependent presentation readiness and notifies provincial owners. Preserve earlier decisions as historical records.

An unresolved CE-03 or CE-04 cannot be overcome by higher scores elsewhere, urgency, sponsorship or a funding promise. Human financial paths remain authenticated RBAC/maker-checker; no AI governance is altered.

### D. Challenge and Verification Form

Challenge record: assessment/version; contested criterion; source conflict; appellant's safe contact; reviewer independence; interim hold; evidence requested; decision/reasons; notice; appeal; review date. Do not circulate personal screening details in the general pipeline.

Test the method with labelled synthetic cases, not factual country entries: omitted criterion, duplicate criterion, stale sanction assessment, wrong-party licence, unsigned participation instrument, inaccessible audit evidence, self-review and changed currency. Expected result: no eligible verdict. A complete test set with eight supported valid criteria permits a scoped test verdict only. Record expected/observed result, source fixture, reviewer and defects; no real country is certified by a method test.