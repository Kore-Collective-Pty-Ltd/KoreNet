# Middle East Regional Financial Model

| Field | Value |
|---|---|
| Title | Middle East Regional Financial Model |
| Document ID | AFRA-08-MIDDLE-EAST-MODEL |
| Version | 1.0.0 |
| Status | INTERNAL DRAFT - design only; run BLOCKED |
| Prepared | 2026-09-08 |
| Owner | Finance Director |
| Assurance | Audit Branch; review pending |
| Inherits | [Charter](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md), Articles 3, 4, 5.2, 7 and 8 |

## PURPOSE

Specify an exclusive Middle East reporting bucket and permission-sensitive allocation model. This document inherits the Charter; its regional label does not define territory, nationality, sanctions status or regulatory jurisdiction.

## SCOPE

Country mapping and scenarios are `ASSUMPTION - PROPOSED DESIGN`, pending adoption. `INTERNAL`: INV-01 is UNSET and no model runs or outputs are supplied. No country is presumed eligible or prohibited. No funding source, sovereign guarantee, religious-finance certification or counterparty relationship is asserted.

## DEPENDENCIES

[MODEL_GOVERNANCE.md](MODEL_GOVERNANCE.md) governs schema, precision and hierarchy; [GLOBAL_MODEL.md](GLOBAL_MODEL.md) provides the parent envelope. Require explicit primary-region mapping resolving Africa/Asia overlap, all CE-01..08 evidence, country INFL/POP data, CUR-03 and restriction-compatible yield provenance. Compliance determinations require qualified review, not regional inference.

## REFERENCES

[Charter](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md): L4, S1/S5/S6, CE-03/04, RISK-07 and Appendix B. [QUALITY_STANDARD.md](QUALITY_STANDARD.md): model control requirements.

## APPROVALS

| Role | Review | Status |
|---|---|---|
| Finance Director | Source and allocation validation | PENDING |
| Audit Branch | Independent rebuild and overlap check | PENDING |
| Programme Owner | Adopt reporting partition and assumptions | PENDING |
| Legal/compliance reviewer | Country permissions and restrictions | PENDING |

## REVISION HISTORY

| Version | Date | Change | Status |
|---|---|---|---|
| 1.0.0 | 2026-09-08 | Middle East exclusive mapping and allocation specification | Draft |

## CROSS REFERENCES

[AFRICA_MODEL.md](AFRICA_MODEL.md) and [ASIA_MODEL.md](ASIA_MODEL.md) must exclude countries primarily assigned here from their additive totals. [GLOBAL_MODEL.md](GLOBAL_MODEL.md) checks the partition union.

## APPENDICES

### A. Variables and Schema

| Symbol / ID | Definition / unit | Required evidence |
|---|---|---|
| C_Me / MD-MIDDLE-EAST-MAP | Dated exclusive country set | Adopted mapping, not a recalled country list |
| P_Me,w_Me / MD-ALLOCATION, MD-WEIGHT | Parent yield envelope and child shares | Approved purpose restrictions |
| X,f / MD-ATOMIC-FLOW, CUR-03 | Local external amount and USD/local FX | Unique source and dated rate |
| gate(c,t) / MD-ELIGIBILITY | PASS / FAIL / UNKNOWN | Individual CE-01..08 decisions and expiry |
| restriction(c,lot) / MD-PURPOSE | Whether yield lot may fund stated use | Executed fund terms and reviewed legal basis |
| review_delay(c) / MD-ME-REVIEW-DELAY | Periods to regain evidenced permission in a scenario | Approved assumption; not an automatic renewal |

Extend common schema with `primary_region, secondary_tags, country_gate_refs, restriction_opinion_ref, decision_valid_until, blocked_reason`. No verified input entries supplied. UNKNOWN is not numerically converted to a passing boolean.

### B. Equations and Exclusion Controls

`A(c,t)=P_Me(t)*w_Me(c,t)` is a proposed budget only. Usability requires PASS and a compatible restriction decision; otherwise `usable_status=BLOCKED` and the proposed amount remains separately reserved/unassigned. Do not multiply an unknown gate by an amount to produce a misleading zero output.

`RegionalUSD=sum_unique_external_j X(j,t)*f(j,t)+OwnRegionalUSD`, net of paired internal transfers. Region membership indicator sums to exactly one across all six primary buckets per country. Secondary geographic tags never affect that equation. `Retained=P_Me-sum_c A(c,t)`; no automatic reallocation after a failed gate.

### C. Checks and Reconciliation

Reject overlapping primary assignments, expired country decisions, conflicting restriction opinions and missing FX or price series. Reconcile parent budget to child envelopes plus retained, and yield-lot reservations across every country. A compliance block does not erase existing assets or obligations; disclose them separately without authorising activity. Preserve counterparty exposure and funded-horizon shortfall by legal owner.

### D. Sensitivity and Stress

Sensitivity compares approved mapping alternatives using identical source events; the global total must stay invariant while regional composition changes. Permission-loss stress blocks future proposed activity while preserving outstanding obligations and asset records. Review-delay shocks cannot assume approval will occur at their end; a resumption scenario requires an explicit assumed decision labelled ASSUMPTION and still cannot authorise operations. Joint stress adds sourced liquidity delay and return shocks. No magnitudes or results are supplied.

### E. Partition and Permission Review Form

Capture country mapping/version, overlap resolutions, legal/compliance evidence and validity, source classifications, restricted-lot lineage, preserved blocked obligations, scenario assumptions, independent mapping-invariance check, reviewer and approvals. INV-01 and all controlling inputs must pass before a populated model can run.