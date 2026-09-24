# Dashboard Architecture

| Field | Value |
|---|---|
| Title | AFRA Global - Dashboard Architecture |
| Document ID | AFRA-35-DASHBOARD-ARCHITECTURE |
| Version | 1.0.0 |
| Status | DRAFT - proposed architecture, not a deployed dashboard or readiness claim |
| Prepared | 2026-09-08 |
| Purpose | Define source-fed, evidence-qualified operational and public reporting with reproducible metrics. |
| Scope | Dashboard data flow, contracts, views, access, corrections and acceptance; excludes live implementation, fake data and financial execution. |
| Inherits | [Charter](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md), Articles 3, 4.8, 5, 9.1-9.3 |
| Accountable role | Data Director; source and metric owners require named assignment |
| Assurance | Audit Branch independent of data preparation and delivery |
| Classification | INTERNAL documentary requirements; ASSUMPTION proposed architecture |
| Review | Before adoption/release; source, metric, privacy, geographic or audience change |

## DEPENDENCIES

| Input | Required evidence | Unknown response |
|---|---|---|
| Source-system contracts | Named authoritative source, lawful access, schema, owner, scope and history | No automatic assumption of data availability |
| Metric dictionary | Versioned definitions and approved applicability | No independently defined view KPI |
| Freshness and completeness | Source calendar, watermark, expected frame and agreed freshness budget | Visible UNKNOWN, not current/complete |
| Review and disclosure | Independent calculation review, privacy and audience authority | Hold affected publication |
| Operational response | Verified metric/source owners and incident routes | Do not imply staffed monitoring from a display |

## REFERENCES

- [SCOPE.md](SCOPE.md) and [QUALITY_STANDARD.md](QUALITY_STANDARD.md): source-system feeds, adverse visibility and missing-data controls.
- [Operations manual](../29_Operations/OPERATIONS_MANUAL.md): reporting cadence and independent recalculation.
- [Data catalogue](../34_Data/DATA_CATALOGUE.md): dated source inventory and non-null-query limitations.
- [Atlas data standard](../18_Atlas/ATLAS_DATA_STANDARD.md): country coverage, observation years and boundary provenance.
- [Operating model](../02_Strategy/OPERATING_MODEL.md): source ownership and independent assurance.

## APPROVALS

| Review/decision | Proposed role | Status | Required evidence |
|---|---|---|---|
| Architecture and source contracts | Data Director and source owners | PENDING | Reviewed mappings and lawful access |
| Calculation and privacy assurance | Audit Branch and competent privacy reviewer | PENDING | Rebuild and disclosure findings |
| Adoption | Programme Owner | PENDING | Version-specific decision |
| Actual dashboard release | Applicable human authority | Not granted here | Accepted source-backed release manifest |

No source connection, identity, credentials, operational results or deployed service is established by this draft.

## REVISION HISTORY

| Version | Date | Author | Change |
|---|---|---|---|
| 1.0.0 | 2026-09-08 | GitHub Copilot | Proposed dashboard data architecture, contracts and acceptance checks |

## CROSS REFERENCES

- [METRIC_DICTIONARY.md](METRIC_DICTIONARY.md): single definition registry.
- [DATA_FRESHNESS_STANDARD.md](DATA_FRESHNESS_STANDARD.md): source-time and completeness semantics.
- [EXECUTIVE_DASHBOARD.md](EXECUTIVE_DASHBOARD.md): decision-focused restricted views.
- [PUBLIC_TRANSPARENCY_DASHBOARD.md](PUBLIC_TRANSPARENCY_DASHBOARD.md): disclosure-reviewed public releases.
- [Provincial monitoring](../27_Provincial_Models/PROVINCIAL_MONITORING.md): local source contracts and independent verification.

## APPENDICES

### A. Proposed Data Flow

All architecture choices are ASSUMPTION, proposed for adoption with the review triggers above. Charter obligations are INTERNAL requirements. The design reads approved source systems, not manually re-keyed spreadsheets. A completed document or a responding API is not evidence of programme operation.

| Stage | Input | Output | Accountable function |
|---|---|---|---|
| Source registration | Purpose, authoritative system/owner, schema, licence, lawful basis and expected reporting frame | Accepted source contract or evidence gap | Data steward and source owner |
| Read-only extraction | Authorised scoped source records and retrieval parameters | Versioned extract, watermark, source errors and provenance | Data engineering function |
| Validation/quarantine | Schema, keys, period, geography, units and expected frame | Accepted rows and explicit rejected/missing/disputed records | Data steward |
| Metric computation | Frozen extract and dictionary/query version | Values, numerator/denominator, coverage, state and lineage | Metric owner and analyst |
| Independent validation | Same source plus independently reproduced calculation/checks | Signed review record or hold | Audit/reviewer independent of preparation |
| Audience projection | Validated result, role/purpose filters and disclosure rules | Restricted operational view or approved public snapshot | Service/data and privacy owners |
| Release and correction | Exact manifest, human decision and history | Versioned release, notice or restatement | Authorised publisher |

Event-fed sources preserve event time, receipt time, duplicate identities, corrections and sequence rules. Batch sources carry a reporting calendar and expected unit set. Do not promote raw events into a completed service, cleared gate or settled transaction. A quarantine error can reduce completeness; it cannot disappear from quality reporting.

### B. Source and Result Contracts

| Record | Required fields and constraints |
|---|---|
| SourceContract | source_id/version, owner, system/record locator, schema, primary keys, scope/tenant, geography version, period/calendar, licence/use basis, lawful data flow, retention and freshness contract |
| ExtractManifest | extract_id, source version, query/parameters, observation period, source publication time, watermark, retrieved_at, received coverage, expected frame reference, errors and hash |
| MetricResult | metric_id/version, release_id, source extract IDs, exact filter/cohort, unit, value or null, numerator/denominator where relevant, value_state, completeness, freshness, comparability, disclosure state and limitations |
| ReviewRecord | result hash, independent method/rebuild reference, reviewer identity/authority, conflicts, findings, disposition and reviewed_at |
| ReleaseManifest | audience, report/metric versions, source cutoffs, extraction/calculation hashes, validation/privacy approvals, release time, superseded version and correction reason |
| AuditEvent | correlationId, causationId, timestampUtc, eventType, human/service actor, scoped decision, source/release references and delivery status |

Keep data quality dimensions separate: an observed zero may be stale, incomplete or disclosure-restricted. `value_state` distinguishes OBSERVED, NOT_CALCULABLE, UNAVAILABLE, INVALID and DISPUTED; suppression is a separate disclosure state. Do not put zero into `value` for an unavailable result. An empty successful query proves zero only when the source contract and complete expected scope establish that interpretation.

### C. Access and Interaction Design

Use a restrained work-focused layout: scope/time filters at the top; evidence/freshness strip; exception and decision queue; domain measures with source detail; immutable release history. A metric detail view exposes definition, denominator, inclusions, exclusions, missingness, observation period, extraction time, classification, confidence and limits. No decorative map implies programme jurisdiction, and no mock screenshot stands in for measured data.

Restricted viewers authenticate under role, tenant, purpose and record-level controls. Apply checks on server-side queries, exports, deep links, cached results and subscriptions, not only visible controls. The public view consumes a separately approved minimal aggregate projection, never the internal API with hidden columns. Logs and evidence links exclude credentials and direct personal identifiers.

Actions are view, filter, compare valid periods, inspect authorised evidence, download approved aggregate, raise a review task and follow a permitted source-system link. The dashboard does not execute payments or issue credentials. Ordinary human financial actions in their owning system retain authenticated RBAC/maker-checker with distinct executor; no AI gate is imposed here and AI governance is unchanged.

### D. Exceptions, Corrections and Operations

Source failure retains the prior snapshot with explicit as-of age and degraded status; it does not replace the view with zeros. A schema change, unmapped provider status or conflicting source quarantines affected metrics and opens a source-owner task. A failed independent rebuild blocks publication of the affected result; do not silently carry a PASS from an earlier version.

Late corrections create a new result/release referencing the original. Show old/new value or state, source revision, affected period, calculation version and reason. Reassess derived results and notify affected report owners. A previously public disclosure requires controlled withdrawal where necessary while preserving restricted audit history.

At each reporting release, reconcile source manifests, expected returns, validation outcomes and displayed metric set. Monthly operations, quarterly financial and annual audited reporting follow REP-01; a frequent technical refresh never upgrades an annual audit claim. Exception routing requires structured records, safe references, correlation and acknowledged follow-up; no monitoring duty or escalation response is assumed without a verified service arrangement.

### E. Verification Form

Form fields: architecture/metric/source versions; audience/tenant; scenario; frozen input; expected result/state; observed result; independent calculation; privacy decision; tester/reviewer; defect; retest; human release decision.

Test source outage, empty incomplete extract, duplicate event, late correction, stale watermark with fresh retrieval, zero denominator, unknown expected frame, mixed boundaries, forged role scope, unauthorised export, suppressed small group and adverse indicator omission. Verify identical metric IDs/versions produce identical values across views for identical inputs and filters. Test fixtures remain labelled and outside operational/public aggregates. No actual measurements, availability targets or deployment result is asserted here.