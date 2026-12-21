# Investor and Funder Register Specification

| Field | Value |
|---|---|
| Title | Investor and Funder Register Specification |
| Document ID | AFRA-25-INVESTOR-REGISTER |
| Version | 1.0.0 |
| Status | INTERNAL DRAFT - confidential-register design pending adoption |
| Prepared | 2026-09-08 |
| Owner | Finance Director |
| Assurance | Audit Branch; review pending |
| Inherits | [Charter](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md), Articles 3, 4.1, 4.6, 5 and Appendix B |

## PURPOSE

Specify a controlled register that distinguishes inquiries, executed relationships, commitments, calls and independently received funds. This register inherits the Charter and does not manufacture investors, holdings or rights.

## SCOPE

Schema, entry evidence, correction and reconciliation. **No verified entries supplied.** This statement describes the supplied register evidence, not whether investors or funding relationships exist elsewhere. No personal records, account numbers or invented investor examples appear here. Administrative design is `ASSUMPTION - PROPOSED DESIGN`, pending adoption.

## DEPENDENCIES

Require verified legal identity/capacity, instrument originals, privacy basis, current onboarding review, lawful disclosure rights and receipt evidence. [SUBSCRIPTION_PROCEDURE.md](../07_Prospectus/SUBSCRIPTION_PROCEDURE.md) defines internal review stages; [IR_POLICY.md](IR_POLICY.md) governs communications. No economic rights arise merely from inclusion in this schema.

## REFERENCES

[Charter](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md): FUND-01..05, ACC-05/06 and MEM-07. [DISCLOSURE_STANDARD.md](DISCLOSURE_STANDARD.md): evidence and recipient controls. [QUALITY_STANDARD.md](QUALITY_STANDARD.md): pledges separate from receipts.

## APPROVALS

| Role | Responsibility | Status |
|---|---|---|
| Finance Director | Register owner and reconciliations | PENDING |
| Audit Branch | Independent originals and corrections review | PENDING |
| Legal/privacy reviewer | Rights, access and retention | PENDING |
| Programme Owner | Adopt schema and appointments | PENDING |

## REVISION HISTORY

| Version | Date | Change | Status |
|---|---|---|---|
| 1.0.0 | 2026-09-08 | Register schema, source controls and reconciliation forms | Draft |

## CROSS REFERENCES

[USE_OF_FUNDS.md](../07_Prospectus/USE_OF_FUNDS.md) preserves restrictions; [REPORTING_CALENDAR.md](REPORTING_CALENDAR.md) uses only verified information-entitlement records to build its release audience.

## APPENDICES

### A. Normalised Register Schema

| Record | Required fields and key |
|---|---|
| Party | party_id; controlled legal-name reference; entity/person type; capacity evidence; jurisdiction; verification date; source class; privacy/retention basis |
| Relationship | relationship_id; party_id; inquiry/grant/investment/other reviewed type; legal recipient; status; onboarding decision and expiry; conflict/related-party flag and evidence |
| Instrument | instrument_id/version; executed-original reference; parties; capacity; governing-law review; currency; exact-decimal commitment; restrictions; dates; information/economic rights references |
| Call | call_id; instrument_id; authorised amount/currency; due date; contractual clause; issuance evidence; cancellation/supersession reference |
| Receipt | bank_event_id; source original/field; value date; amount/currency; legal recipient; matching status; unique allocated amount |
| Receipt allocation | allocation_id; bank_event_id; instrument/call ID; exact amount; restriction; preparer/checker; reconciliation date |
| Contact entitlement | recipient_ref; relationship_id; verified authority; information rights; lawful contact basis; channel; effective/expiry dates |
| Revision | immutable revision_id; source record; prior/successor IDs; reason; evidence; preparer/reviewer; timestamps |

Values are null with UNSET reason when absent; zero requires evidence. Store full identity/KYC documents separately with restricted access. No public investor names are derived from this design.

### B. Entry and Review Procedure

Create an inquiry record only from a real received inquiry. Verify duplicates using evidenced legal identifiers, not similar names or addresses. Promote to a relationship only on original instrument and capacity evidence plus required reviews. An incomplete record remains pending; never fill missing jurisdiction, ownership or contact authority from inference.

Record all source classifications and review dates. Expired due diligence stops reliance on affected permissions without erasing history. Changed ownership or authority requires a new effective-dated version. Deletion/retention follows the lawful schedule and litigation holds, not a generic permanent-retention rule.

### C. Exact Reconciliation Controls

For each bank_event_id, `sum_allocated<=bank_confirmed_amount` in the same currency, and `UnmatchedReceipt=bank_confirmed_amount-sum_allocated`. Missing or negative values are exceptions. An unmatched receipt is not a commitment, yield or automatic refundable amount.

Contract-specific `Uncalled=ValidCommitment-NetValidCalls`; `OutstandingCalled=NetValidCalls-AllocatedReceipts` only when source terms support that treatment. Do not subtract refunds or amendments without their own legal/source records. Negative balances require investigation, not silent capping. Totals are grouped by currency, entity and restriction; translated values disclose FX separately. Never sum commitments plus calls plus receipts as total funding.

### D. Access and Independent Review Form

Record register snapshot/version, scope, source completeness, identity/instrument exceptions, due-diligence expiry, duplicate resolution, receipt allocation bridge, rights-to-recipient reconciliation, access changes, related parties, reviewer and approval references. Compare register claims to bank and executed originals, not just to another internal report. No verified entries supplied; no empty-register certification of zero investors is permitted.