# Data Governance

| Field | Value |
|---|---|
| Title | AFRA Global Data Accountability and Use Decisions |
| Document ID | AFRA-34-DATA-GOVERNANCE |
| Version | 1.0.0 |
| Status | DRAFT - proposed controls; no data use approved here |
| Purpose | Assign accountable decisions throughout a dataset's lifecycle. |
| Scope | Ownership, acquisition, processing, use, access, retention and incident decisions. |
| Inherits | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md), Articles 3, 4.3 through 4.5, 5.1 and 9.1 |
| Owner | Data Director |
| Assurance | Chief Compliance Officer |
| Prepared | 2026-09-08 |

## PURPOSE

Separate source discovery from authority to acquire, process and publish. A
licence field, a successful parser or an internal signature cannot substitute
for the relevant human decision and supporting evidence.

## SCOPE

### Decision responsibilities

| Role | Responsibility | Cannot substitute for |
|---|---|---|
| Data Director | Purpose, accountable steward, lifecycle and source selection | Independent evidence review |
| Dataset steward | Metadata, quality, source updates, access requests and incidents | Rights-holder permission |
| Research Lead | Fitness for the question and independent analytical checks | Ethics approval or legal transfer basis |
| Chief Compliance Officer | Privacy, residency and control evidence | A jurisdiction-specific legal opinion |
| The Jurist / Lex | Advisory review of terms, lawful basis and external use | Programme execution or publication decision |
| Programme Owner | Required programme acceptance and publication decisions | Missing source evidence |

These are proposed responsibilities for the declared roles, not evidence of
appointments or operational permissions. Ordinary human data work uses its
appropriate authorised workflow; this document grants no AI tools or live access.

### Dataset state model

| State | Entry evidence | Permitted next step |
|---|---|---|
| Discovered | Source identity and dated observation | Assess purpose and terms |
| Acquisition approved | Purpose, owner, rights and privacy decision for acquisition | Receive through approved route |
| Archived | Original payload, metadata, checksum and retrieval scope | Inspect in controlled environment |
| Validated candidate | Schema/quality/lineage reports and intended-use assessment | Independent review |
| Use approved | Rights, ethics/privacy and evidence decisions for exact use | Prepare bounded product |
| Publication approved | Human approval of exact output and distribution | Release that version only |
| Quarantined/withdrawn | Defect or restriction with reason | Investigate; no silent reuse |
| Retired | Retention/disposal decision and downstream assessment | Retain or dispose under approved rules |

A dataset can be valid for one purpose and blocked for another. Track permission
by asset, version, use, audience, geography and time, rather than a global "licensed"
boolean. Personal information and a public source joined together inherit the
restrictions needed for the resulting product; public inputs do not erase privacy.

### Catalogue and existing-record stewardship

Keep [DATA_CATALOGUE.md](DATA_CATALOGUE.md), [SOURCE_LICENSING.md](SOURCE_LICENSING.md)
and [EXTENDED_SOURCE_REGISTER.md](EXTENDED_SOURCE_REGISTER.md) as retained records.
This draft does not revise them. `INTERNAL` documentary observation: acquisition
and partial E6-closure statements coexist with Charter gaps and pending O-6
ratification. Record a reconciliation request and require actual asset/use evidence
before reliance. Do not declare all data absent, all uses cleared or the Charter
amended from those records alone.

### Access, retention and review

Record minimum-necessary fields, named access roles, purpose, residency and
retention basis before personal data use. Separate identifiers from analytical
attributes where appropriate and log authorised access without copying sensitive
values into logs. Participants' access/correction requests follow verified identity
and lawful retention processes; never disclose another person's data in response.

Set retention from the applicable purpose and legal requirements, with owner,
review trigger and disposal method. Do not invent a universal retention period.
Legal holds are specific, documented and reviewed. Derived outputs, backups,
extracts and caches belong in the retention inventory, not just the primary store.

### Incidents and release

For quality, rights, privacy or provenance failure, quarantine the candidate and
record dataset/version, correlation ID, stage, sanitised error, affected products
and accountable reviewer. Stop new affected use; independently assess whether
existing products need correction or withdrawal. Recovery requires new evidence,
retest and renewed approval where scope changed. Report adverse findings and
unresolved issues without turning an unavailable record into zero or a clearance.

## DEPENDENCIES

- [SCOPE.md](SCOPE.md) and [QUALITY_STANDARD.md](QUALITY_STANDARD.md): declared remit and acceptance.
- [../33_Research/RESEARCH_ETHICS.md](../33_Research/RESEARCH_ETHICS.md): research-specific approval and consent.

## REFERENCES

- [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md), Article 3, P5/P6, S4 and ATL-01/08: `INTERNAL` controls.
- [SOURCE_LICENSING.md](SOURCE_LICENSING.md), section 5: retained acceptance decision, not inferred approval.

## APPROVALS

| Role | Decision | Evidence/date |
|---|---|---|
| Data Director | PENDING governance procedure | Not recorded in this draft |
| Chief Compliance Officer | PENDING controls review | Not recorded in this draft |
| The Jurist / Lex | PENDING legal/external-use review | Not recorded in this draft |
| Programme Owner | PENDING publication | Not recorded in this draft |

## REVISION HISTORY

| Version | Date | Author | Change |
|---|---|---|---|
| 1.0.0 | 2026-09-08 | GitHub Copilot | Dataset lifecycle and separate evidence, rights and publication decisions. |

## CROSS REFERENCES

- [../33_Research/EVIDENCE_BASE.md](../33_Research/EVIDENCE_BASE.md): documentary conflicts and claim appraisal.
- [../19_GIS/GIS_ARCHITECTURE.md](../19_GIS/GIS_ARCHITECTURE.md): spatial data handoff.

## APPENDICES

### Appendix A - Dataset decision form

Record ID/version, publisher, custodian, owner, purpose, population/geography/period,
source/hash, fields, classification, acquisition decision, licence evidence,
use-specific rights decision, privacy/ethics basis, residency, retention, quality,
lineage, access scope, release approval, review triggers and withdrawal process.

### Appendix B - Decision conflict record

Record competing document/version/section, exact assertions, affected use, evidence
needed, accountable decision maker and disposition. Preserve the old record; only
its authorised owner may amend it. Until resolved, withhold dependent conclusions.