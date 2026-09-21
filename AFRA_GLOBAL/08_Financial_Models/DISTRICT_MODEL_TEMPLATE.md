# District Financial Model Template

| Field | Value |
|---|---|
| Title | District Financial Model Template |
| Document ID | AFRA-08-DISTRICT-MODEL |
| Version | 1.0.0 |
| Status | INTERNAL DRAFT - design only; run BLOCKED |
| Prepared | 2026-09-08 |
| Owner | Finance Director |
| Assurance | Audit Branch; review pending |
| Inherits | [Charter](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md), Articles 3, 4, 6, 7 and 8 |

## PURPOSE

Design the district allocation and referral-cost bridge between local communities and shared service providers. This model inherits the Charter and supplies no financial or delivery authority.

## SCOPE

One sourced district, one effective parent and disjoint community children. `INTERNAL`: INV-01 is UNSET; no runs or results supplied. `ASSUMPTION - PROPOSED DESIGN`: referral accounting and allocation conventions await adoption. District identity, costs, people and financial inputs are UNSET.

## DEPENDENCIES

Inherit [MODEL_GOVERNANCE.md](MODEL_GOVERNANCE.md). Normally consume [CITY_MODEL_TEMPLATE.md](CITY_MODEL_TEMPLATE.md); where an evidenced lawful geography requires it, consume [PROVINCIAL_MODEL_TEMPLATE.md](PROVINCIAL_MODEL_TEMPLATE.md) through a typed bypass edge, never both. Require CE/PE pass evidence, licensed participant data, provider references and yield-origin reservations.

## REFERENCES

[Charter](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md): P5/P6, MEM-03, UBI-07/08, PE-05/06 and ACC-05. [QUALITY_STANDARD.md](QUALITY_STANDARD.md): anti-fabrication and rebuild tests.

## APPROVALS

| Role | Review | Status |
|---|---|---|
| Finance Director | Parent/child and referral cost bridge | PENDING |
| Audit Branch | Independent duplication and reconciliation review | PENDING |
| Programme Owner | Adopt district design assumptions | PENDING |
| Delivery/privacy reviewer | Provider and participant-data basis | PENDING |

## REVISION HISTORY

| Version | Date | Change | Status |
|---|---|---|---|
| 1.0.0 | 2026-09-08 | District referral and community allocation model | Draft |

## CROSS REFERENCES

[MODEL_GOVERNANCE.md](MODEL_GOVERNANCE.md) governs unique economic-event ownership; [CITY_MODEL_TEMPLATE.md](CITY_MODEL_TEMPLATE.md) distinguishes service capacity from demand and finance.

## APPENDICES

### A. Dictionary and Input Extension

| Symbol / ID | Definition / unit | Source |
|---|---|---|
| A(d,t),w(m,t) / MD-ALLOCATION, MD-WEIGHT | District yield envelope and community shares | Single parent approval |
| refs(d,t) / MD-DISTRICT-REFERRALS | Unique referral records | Consent, service, provider and original cost-owner IDs |
| cost(j,t) / MD-DISTRICT-REFERRAL-COST | Cost attributable to referral, local currency | Actual invoice or labelled forecast quote |
| owner(j,t) / MD-COST-OWNER | Single cost-posting node | Adopted ownership convention and source invoice |
| O(d,t) / MD-OWN-COST | District coordination cost | Unique source row |
| Due(d,t),L(d,t) / MD-OBLIGATIONS, MD-LIQUIDITY | Due obligations and available reserved yield | Source schedules and reservation IDs |

Extend common schema with `district_boundary_ref, parent_type, community_owner, referral_id, pseudonymous_person_ref, service_episode_id, invoice_id, referral_status`. No verified input entries supplied. The financial model holds pseudonymous references, not clinical histories.

### B. Equations and Allocation

`ReferralNeed(d,t)=sum_unique_j cost(j,t) where owner(j,t)=d`. A referral recorded by both sending and receiving community is one episode, not two expenses. `OwnNeed=ReferralNeed+O+sum_own_persons b+sum_other_own_services q*u`, with b/q/u inherited from the common contract and no overlapping episode costs.

`CommunityEnvelope(m,t)=A(d,t)*w(m,t)`; `Retained=A-sum_m CommunityEnvelope`. `DistrictNeed=OwnNeed+sum_disjoint_m CommunityNeed`. `CashGap(t)=max(0,Due(d,t)-L(d,t))` within each currency/restriction; cumulative due-date coverage must also pass. Unknown values block output.

### C. Checks and Reconciliation

Match every referral to a service episode, one invoice allocation and one posting owner. Reject multiple effective parents and community overlap. Reconcile community envelopes plus retained to district allocation, and referrals to provider evidence separately from benefit payments. A reconciled invoice is not proof of clinical effectiveness. Count participants separately from repeated service episodes.

### D. Sensitivity and Stress

Vary approved referral volume, unit cost and settlement timing. A provider delay changes availability and cash timing but does not cancel the original obligation. Joint stress combines referrals redirected to an evidenced alternative with constrained yield liquidity. Preserve unmet demand and report first period failing capacity or funding. Without alternative-provider evidence, report unmet service rather than inventing substitution. Scenario magnitudes are UNSET and INV-01 blocks financial runs.

### E. District Review Form

Record parent/boundary version, communities, gate evidence, unique referral/invoice mapping, privacy basis, approved allocations, unmatched episodes, liquidity reservations, scenario changes, independent reconstruction and approvals. Source gaps are BLOCKED_INPUT; missing records are not proof that no referrals or funds exist.