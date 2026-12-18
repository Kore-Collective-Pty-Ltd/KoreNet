# Public Transparency Dashboard

| Field | Value |
|---|---|
| Title | AFRA Global - Public Transparency Dashboard Design |
| Document ID | AFRA-35-PUBLIC-TRANSPARENCY-DASHBOARD |
| Version | 1.0.0 |
| Status | DRAFT - proposed public reporting design; no publication or data disclosure performed |
| Prepared | 2026-09-08 |
| Purpose | Publish understandable, balanced and privacy-preserving evidence of programme activity and limitations. |
| Scope | Public aggregate views, release controls and corrections; excludes participant records, unsupported endorsement and live financial actions. |
| Inherits | [Charter](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md), Articles 2.4, 3, 4.8, 5 and 9 |
| Accountable role | Data Director with proposed authorised publisher |
| Assurance | Audit Branch, competent privacy/legal reviewers and domain owners |
| Classification | INTERNAL transparency requirements; ASSUMPTION proposed publication design |
| Review | Before adoption and every public release; source, licence, audience or disclosure change |

## DEPENDENCIES

| Input | Required evidence | Held publication |
|---|---|---|
| Validated source results | Dictionary, source, calculation and independent review versions | Unvalidated values or claims |
| Public use rights | Dataset redistribution/attribution rights and lawful disclosure | Restricted source details or marks |
| Privacy rules | Approved aggregation, minimum disclosure, complementary suppression and repeated-release review | Unsafe small-group detail |
| Factual/legal review | Source-backed wording and institutional-claim checks | Unsupported recognition, funding, insurance, licence or audit claims |
| Publisher authority | Named human, release scope and correction/contact process | Unauthorised public release |

## REFERENCES

- [Charter](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md): REP-03..07, P5/P6, L1/L4 and BR-04/06.
- [QUALITY_STANDARD.md](QUALITY_STANDARD.md): equal adverse visibility and source-system feeds.
- [Education outcome framework](../11_Education/OUTCOME_FRAMEWORK.md): small-group and successive-release disclosure limits.
- [Atlas data standard](../18_Atlas/ATLAS_DATA_STANDARD.md): attribution, disputed boundaries and no jurisdiction implication.
- [Operations manual](../29_Operations/OPERATIONS_MANUAL.md): transparent corrections and actual reporting scope.

## APPROVALS

| Review/decision | Proposed role | Status | Required record |
|---|---|---|---|
| Meaning and balanced disclosure | Data Director and domain owners | PENDING | Source-linked claim review |
| Independent evidence/privacy/legal | Audit and competent reviewers | PENDING | Calculation and disclosure findings |
| Design adoption | Programme Owner | PENDING | Version-specific decision |
| Actual public release | Evidenced authorised human publisher | Not supplied here | Reviewed immutable public release manifest |

No public access, operational record, consent, permission or publication is established by this draft.

## REVISION HISTORY

| Version | Date | Author | Change |
|---|---|---|---|
| 1.0.0 | 2026-09-08 | GitHub Copilot | Proposed public views, disclosure workflow and verification |

## CROSS REFERENCES

- [DASHBOARD_ARCHITECTURE.md](DASHBOARD_ARCHITECTURE.md): separate public projection and audit history.
- [METRIC_DICTIONARY.md](METRIC_DICTIONARY.md): unchanged definitions across audiences.
- [DATA_FRESHNESS_STANDARD.md](DATA_FRESHNESS_STANDARD.md): as-of/freshness and stale release notices.
- [EXECUTIVE_DASHBOARD.md](EXECUTIVE_DASHBOARD.md): restricted source views are not public APIs.

## APPENDICES

### A. Proposed Public Views

All view choices are ASSUMPTION for adoption review. Public reporting must distinguish designed services, authorised activity and evidenced actual results. No country/province shaded on a map implies programme authority, participation or service coverage without the corresponding scoped records.

| View | Content from approved dictionary/source projection | What it must not imply |
|---|---|---|
| Reporting scope and evidence | Period, geography, services, included sources, DATA-COVERAGE and DATA-FRESH with limitations | Global completeness from a partial extract or non-null-only query |
| Delivery and access | Privacy-cleared OPS-DUE and ACCESS-BARRIERS, with unknown/failed work visible | All residents served, entitlement guaranteed or tasks equalling impact |
| Education and healthcare | Cleared EDU/HLTH measures with cohort/sample, period, attrition and interpretation | Causation, treatment efficacy or accredited awards without corresponding evidence |
| Financial stewardship | Cleared FIN-RECEIPTS, obligations and reconciliation summaries by currency/basis | Pledges as funds, internal ledger assertions as bank balances, or matched records as universal beneficiary credit |
| Accountability | Safe action/disposition summaries, unresolved assurance issues and correction history | Case closure as harm prevented, zero concerns as proof of safety |
| Geographic context | Licensed source-specific statistics and ATLAS-COVERAGE | National values as provincial measurements or political recognition |

Public release of concern/adverse-event detail is conditional on a specific privacy review. When detail must be withheld, retain a meaningful aggregate or a notice of the limitation where safe; do not hide adverse performance selectively. Suppression is a privacy state, not zero.

### B. Safe Data Projection Contract

| Field | Public contract |
|---|---|
| release_id, version, supersedes | Stable release and correction chain |
| metric_id/version, title, unit | Same definition as restricted view; no rebranding a different denominator |
| scope_and_period | Approved geography/cohort level, boundaries, calendar, observation period and exclusions |
| value_or_state | Actual independently validated value or clear unavailable/not-calculable/disputed/suppressed state |
| denominator_and_coverage | Safe numerator/denominator or count frame, sample/coverage and missingness; coarsen/suppress consistently |
| provenance | Public-safe publisher/series/vintage, definition and licence attribution; no protected row locator |
| quality | Freshness, comparability, classification, confidence and plain-language limitations |
| review | Release decision reference and review scope; no implied external certification |
| corrections_and_contact | Change reason, prior release link where lawful, verified accessible feedback route |

Never include names, raw account/identity numbers, credentials, case-level medical/learner details, exact sensitive site coordinates or restricted source URLs. Internal source locators remain in a separately access-controlled manifest. A public-safe download uses precisely the approved projection, not a client-side filtered internal export.

### C. Disclosure and Publication Workflow

1. Publisher proposes a fixed question, scope and metric set with adverse indicators and unavailable states included. Obtain permitted source-use and attribution terms from the approved licence records.
2. Analyst produces the versioned aggregate from source systems using registered definitions. Independent reviewer rebuilds calculations and checks source/cohort/period applicability.
3. Privacy reviewer examines small cells, rare attributes, geographic specificity, intersections, totals and repeated releases. Set suppression/coarsening rules with a justified adopted basis; no universal numeric threshold is invented here.
4. Test whether suppressed values can be recovered by subtraction, filter combinations, downloads or comparing prior releases. Apply complementary suppression or coarser scope; suppress an aggregate too if its disclosure is unsafe.
5. Domain/legal reviewers inspect plain-language wording. Attribute internal evidence as internal, modelled results as assumptions, and unresolved facts as unknown. No marks, endorsement or audit badges without applicable rights/evidence.
6. Authorised human approves the exact release manifest and public artefact. Record actual publication receipt and safe contact availability; a planned release is not published.
7. Monitor source corrections and disclosure issues. Withdraw unsafe content through the authorised process, preserve restricted history, publish a safe correction notice and reissue only after review.

Human financial processes remain in authenticated RBAC/maker-checker systems and are not exposed as public actions. This design changes no AI governance or grants.

### D. Missingness, Accessibility and Exceptions

Display plain-language states: “No usable observation for this scope/period,” “Source update overdue,” “Not calculable: denominator unavailable,” “Conflicting source records,” or “Detail withheld to protect privacy,” as applicable. Do not say “no services” or “no funding” merely because data is unavailable. A known zero requires complete defined-source evidence and independent validation, with scope stated.

Use accessible tables, text alternatives, readable contrast under BR-05, keyboard navigation and non-colour status indicators. Maps cite boundary/version and display disputes. Do not create fake charts or demo financial figures in the public reporting design. An inaccessible feedback channel is an unresolved operational requirement, not a published claim of contact availability.

Correction form: release/metric IDs; affected scope/period; old/new value or state; source correction versus method change; reason; privacy implications; reviewers; human decision; publication/withdrawal receipts; retained history and user notification. A failure to validate blocks the affected numerical finding while a safe limitation notice remains available.

### E. Verification

Test unsafe small cells, subtraction from totals, successive-release differencing, deep-link/export leakage, expired redistribution rights, stale release timestamps, zero with incomplete collection, misleading “audited” wording, national-to-local mapping and adverse-series omission. Verification form records scenario, projection/rule versions, expected/observed result, evidence, independent reviewer, defect, retest and release decision. No actual public figures, approved suppression rules, staffed feedback route or legal permissions are supplied by these design records.