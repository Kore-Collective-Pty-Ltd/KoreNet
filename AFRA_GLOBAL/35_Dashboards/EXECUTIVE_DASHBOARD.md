# Executive Dashboard

| Field | Value |
|---|---|
| Title | AFRA Global - Executive and Board Dashboard Design |
| Document ID | AFRA-35-EXECUTIVE-DASHBOARD |
| Version | 1.0.0 |
| Status | DRAFT - proposed views; no live data, screenshots or operational claims |
| Prepared | 2026-09-08 |
| Purpose | Support accountable decisions using source-qualified performance, obligations, exceptions and evidence gaps. |
| Scope | Restricted executive/board and domain views; excludes financial execution, assumed board appointments and AI authority changes. |
| Inherits | [Charter](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md), Articles 3, 4.8, 5, 7, 8 and 9.3 |
| Accountable role | Data Director with domain metric owners; assignments require evidence |
| Assurance | Audit Branch independent of delivery and preparation |
| Classification | INTERNAL reporting requirements; ASSUMPTION proposed interface |
| Review | Before adoption/release; board question, source, metric or access-scope change |

## DEPENDENCIES

| Input | Required record | Held use |
|---|---|---|
| Audience authority | Named user, tenant/purpose/role and evidence-access permission | Restricted data/exports |
| Validated metric results | Dictionary and source versions with independent rebuild | Unverified decision statistic |
| Reporting scope | Period, calendar, geography, cohort and source completeness | Unsupported cross-domain comparison |
| Response ownership | Actual human owner, delegation and contact route | Implied staffed decision queue |

## REFERENCES

- [QUALITY_STANDARD.md](QUALITY_STANDARD.md): adverse indicators and missing/stale data visible.
- [Operations manual](../29_Operations/OPERATIONS_MANUAL.md): reporting and operational handoff.
- [Operating model](../02_Strategy/OPERATING_MODEL.md): capability, Finance and independent assurance.
- [Healthcare outcome framework](../10_Healthcare/OUTCOME_FRAMEWORK.md) and [Education outcome framework](../11_Education/OUTCOME_FRAMEWORK.md): outcome interpretation limits.

## APPROVALS

| Decision | Proposed role | Status | Required record |
|---|---|---|---|
| View and decision design | Data Director and domain owners | PENDING | Questions, metrics and source mapping |
| Assurance/access/privacy | Audit and competent reviewers | PENDING | Independent checks and access tests |
| Adoption | Programme Owner | PENDING | Version-specific decision |
| Actual board/report release | Applicable authorised human | Not supplied here | Reviewed source-backed release |

## REVISION HISTORY

| Version | Date | Author | Change |
|---|---|---|---|
| 1.0.0 | 2026-09-08 | GitHub Copilot | Proposed executive views, decision records and verification |

## CROSS REFERENCES

- [DASHBOARD_ARCHITECTURE.md](DASHBOARD_ARCHITECTURE.md): authorised result flow and access.
- [METRIC_DICTIONARY.md](METRIC_DICTIONARY.md): definitions; views never redefine metrics.
- [DATA_FRESHNESS_STANDARD.md](DATA_FRESHNESS_STANDARD.md): source age and incomplete states.
- [PUBLIC_TRANSPARENCY_DASHBOARD.md](PUBLIC_TRANSPARENCY_DASHBOARD.md): separate safe public projection.

## APPENDICES

### A. View Composition and Decision Use

All interface choices are proposed ASSUMPTION. The design neither certifies board governance nor reports programme health. Start with reporting scope, as-of time, source coverage and unresolved validations. Keep evidence gaps and adverse findings visible beside favourable results; never hide them behind a collapsed diagnostics panel.

| View | Dictionary measures/records | Decision supported | Mandatory caveat |
|---|---|---|---|
| Evidence and entry | GOV-CE, GOV-PE, DATA-COVERAGE, DATA-FRESH | Which assessed scopes require evidence before presentation or entry? | Eligible-for-scope is not operating-ready; cases are not countries |
| Obligations and stewardship | FIN-RECEIPTS, FIN-OBLIGATIONS, FIN-RECON, FIN-BREAKS plus Finance-reviewed corpus/yield disclosures | Which obligations or unresolved reconciliations need Finance review? | Receipts, commitments, available yield and balances are distinct; no implied funds from internal records |
| Delivery and access | OPS-DUE, OPS-OPEN, ACCESS-BARRIERS by authorised service/location | Which due tasks, unresolved cases or access barriers need intervention? | Completed tasks are not beneficiary impact; unknown outcomes remain explicit |
| Education and healthcare | EDU-ATT, EDU-FOLLOW, EDU-CHANGE, HLTH-REF, HLTH-ADVERSE | Where do observed service outcomes or coverage need qualified review? | Mixed cohorts/scales/periods are not comparable; clinical decisions stay with practitioners |
| Protection and independent challenge | RIGHTS-CONCERNS and restricted risk/assurance findings | Which protective actions and independent reviews remain unresolved? | Counts are not proof of safety, harm prevented or allegations substantiated |
| Geographic context | ATLAS-COVERAGE and approved source-specific statistics | What context is evidenced for the selected geography/period? | National context is not provincial measurement or programme jurisdiction |

Do not create an overall prosperity, readiness or health score by averaging these measures. They have different units, evidence bases and denominators. A missing control is not compensated by a favourable delivery count.

### B. Interaction and Metric Detail

Global filters: authorised tenant; country/subdivision with boundary source; service; reporting period/calendar; cohort; evidence class; source/result version. Defaults must disclose scope, not silently select only successful sites or the latest available year for each country. A filter that makes periods incomparable disables comparative interpretation and states why.

Each measure displays value/state, unit, numerator and denominator or count frame, covered/expected records, observation period, source time, retrieved time, freshness, completeness, classification and limitations. A detail drawer provides formula, exclusions, source locator, correction history and independent validation scope. Evidence links honour the same access controls as the source; no raw account, medical or identity data appears in board summaries.

Use accessible tables and restrained charts with explicit missing/stale symbols and text. No colour-only status. Align comparison periods and show adverse changes at equal visual prominence. Zero has its own observed state; unavailable data displays a labelled unavailable result. No fictional screenshots, sample countries or example balances appear as if live.

### C. Decision Queue Workflow

1. Domain owner proposes a review item linked to a validated result or an explicit evidence failure. Include the precise decision sought, authority, affected scope and alternatives.
2. Secretariat checks named human authority and conflicts. Evidence-insufficient items request investigation; they do not imply the underlying funds, staffing or institution is absent.
3. Reviewer inspects source lineage, denominators, coverage and opposing evidence. High-impact interpretations receive competent human review before action.
4. Authorised human records request-for-evidence, return-for-rework, prioritisation or other decision within delegation. Actual service changes occur in owning systems with their own controls.
5. Track action owner, due date basis, acknowledgement, independent completion evidence and remaining risks. A closed task is not proof of resolved harm or transaction settlement.

The dashboard offers no pay, approve-transaction, arm-agent or change-governance control. Following a permitted link to a financial source system does not pre-approve its action. Ordinary authenticated human decisions retain RBAC/maker-checker with distinct executor, without an AI gate added by this design.

### D. Board Pack and Exception Form

| Record | Required fields |
|---|---|
| Board/report snapshot | release_id/version, audience authority, period/scope, source cutoffs, metric versions, coverage, adverse findings, limitations, independent reviews and human release |
| Decision item | item_id, metric/result/source refs, decision question, evidence class/confidence, affected scope, alternatives, authority, conflicts, decision/reasons, owner and review date |
| Exception | source/metric failure, first detection, affected results, prior snapshot age, safe interim display, owner, notification receipt, corrective evidence and retest |
| Restatement | prior/new release and value/state, reason, changed source/query, affected period, reviewer and recipient notice |

Monthly operational, quarterly financial and annual audited reporting remain distinct under REP-01. An annual page uses “audited” only with an actual applicable independent audit report. Frequent refresh, internal signatures and internal control tests cannot upgrade that status.

### E. Verification

Test identical metric/filter input across board/domain views for parity; a failed source must remain visibly degraded; an adverse metric cannot disappear under a favourable-only default. Test null/zero, stale last snapshot, unauthorized export/deep link, mixed currencies, mixed academic periods, unresolved health adverse-event coverage, historical correction and unsigned decision. Record scenario, input/release versions, expected/observed display, calculation check, tester/reviewer, defect and retest. Actual data availability, board authority, staffed review and outcome values remain unresolved inputs, not conclusions of this design.