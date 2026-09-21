# Delegated Authority Matrix

| Field | Value |
|---|---|
| **Title** | Delegated Authority Matrix |
| **Document ID** | AFRA-09-DELEGATED-AUTHORITY-MATRIX |
| **Version** | 1.0.1 |
| **Status** | **DRAFT — PROPOSED MATRIX; ALL THRESHOLDS NOT SET** |
| **Purpose** | Define proposed operational decision rights and the evidence required before a delegation can be used. |
| **Scope** | All decision rights contemplated for AFRA Global. |
| **Owner** | Company Secretary |
| **Generated** | 2026-09-08 |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md), Articles 2.5, 3, 5, 8 and 10 |
| **Evidence basis** | `INTERNAL`: Charter requirements and Owner role. `ASSUMPTION`: proposed bands, reservations and workflow, pending adoption; review before adoption and annually thereafter. `UNSET`: live delegations, appointments, balances and implementation. |

---

## 1. THE CENTRAL CONSTRAINT

**This draft is not a delegation instrument.**

No adopted delegation or constituting record is cited here. Actual entity
capacity, Board status and officers cannot be determined from the available data.
Charter Articles 0, 2.5 and 10 retain the Programme Owner's authority, including
Charter amendment. This matrix cannot transfer or restrict that authority.

Every monetary threshold in this draft is **NOT SET**, not zero. A Board with
evidenced authority is the proposed adopter of operational limits, subject to
Charter precedence and applicable entity instruments. Questions of legal capacity
route to counsel; no legal power is asserted by this proposal.

| Question | Answer |
|---|---|
| Proposed adopter of operational thresholds | A Board acting within evidenced authority, by recorded decision |
| Is a Board constituted? | Not verified by records cited here |
| Does this matrix override the Programme Owner? | **No** — Charter precedence and reserved Owner decisions remain unchanged |
| May a threshold be inferred from the financial models? | **No** — a model is not an authority |
| Are any funds under management? | Cannot be determined here; obtain the required source records |

---

## 2. WHY AN UNSET MATRIX IS STILL WORTH DRAFTING

| Reason | Effect |
|---|---|
| The **shape** of authority is decidable now | Who decides what is separable from how much |
| Reservations are decidable now | Some powers should never be delegated at any value |
| Segregation of duties is decidable now | Initiator, approver and payer are different people regardless of amount |
| Publishing limits as unset is honest | It distinguishes proposed design from an adopted delegation |

All roles, reservations and thresholds need adoption and evidence before use.
Filling currency cells alone does not activate the matrix.

---

## 3. RESERVED DECISIONS — PROPOSED ROUTING

R-1 remains an Owner decision under the Charter. The other rows are proposed
Board reservations for programme operations only, within evidenced authority and
without overriding any Owner reservation or entity instrument. They are not
assertions of legal powers or amendments to AI governance.

| # | Reserved power |
|---|---|
| R-1 | Charter amendment or change to mandate assumptions: Owner only; Board may recommend, never amend |
| R-2 | Choice of legal structure and jurisdiction |
| R-3 | Approval of the annual budget |
| R-4 | Appointment or removal of any officer or committee member |
| R-5 | Setting or amending **this matrix**, including every threshold |
| R-6 | Acceptance of any external funding |
| R-7 | Execution of any binding instrument |
| R-8 | Approval of an Investment Policy Statement as the source for `INV-01`; no return invented in this matrix |
| R-9 | Any commitment of the programme's name to a third party |
| R-10 | Any decision creating a contingent liability |

R-5 requires an adoption record and authority evidence. A document edit is not
evidence that a delegation has been granted.

---

## 4. THE MATRIX — FINANCIAL

Legend: **A** = approves · **R** = recommends · **I** = informed · **—** = no role

| Decision | Threshold | Board | Audit & Risk | Investment | Programme Owner | Finance |
|---|---|---|---|---|---|---|
| Operating expenditure — Tier 1 | **NOT SET** | I | — | — | A | R |
| Operating expenditure — Tier 2 | **NOT SET** | A | I | — | R | R |
| Operating expenditure — Tier 3 | **NOT SET** | A | R | — | R | R |
| Capital commitment | **NOT SET** | A | R | — | R | R |
| Grant or disbursement — Tier 1 | **NOT SET** | I | — | — | A | R |
| Grant or disbursement — Tier 2 | **NOT SET** | A | I | — | R | R |
| Investment allocation | **NOT SET** | A | I | R | — | I |
| Write-off | **NOT SET** | A | R | — | R | R |
| Acceptance of donation | **NOT SET** | A | R | — | R | R |
| Payment release | Approved commitment plus evidenced release mandate required | I | I | — | — | Separate named release officer; not the maker or approver |

**Every monetary band is unset.** The proposed approval cells do not evidence
constituted bodies or operating authority. Payment release is a separate step,
not an additional commitment approval or permission conferred by this draft.

### 4.1 Band specification and enforcement proposal

Before adopting any band, record its ID, currency, inclusive/exclusive boundaries,
effective and expiry dates, aggregate exposure period, permitted decision types,
budget source, named approvers, release mandate and source decision reference.
Tier boundaries must be non-overlapping, cover the intended range and route
exceedances to the evidenced higher authority. No numerical limit is proposed here.

Evaluate total commitment, including taxes, fees, amendments and related
commitments, against both the remaining budget and delegation. Define the
aggregation rule before use; transaction splitting must not avoid review.
Cross-currency cases require an adopted conversion rule with source, rate type
and timestamp under `CUR-03`; preserve native amounts and use exact decimals.
Unknown limits, currency rules, budget availability or authority block approval
under this matrix, not an unrelated authenticated human workflow.

Bind the adopted version to named identities and tenant-scoped RBAC. At approval
and release, check identity, current delegation, expiry/revocation, band, budget,
conflict restrictions and maker-checker separation. Material changes to amount,
beneficiary, scope or source evidence require renewed approval. Record the
decision ID, correlation ID, input version, rationale, dissent, actor, timestamp,
outcome and subsequent reconciliation evidence. Repeated requests must reference
the original decision rather than create duplicate approvals or releases.

Charter Article 2.5 separates authenticated human RBAC/maker-checker approvals
from AI/automation runbook controls. Neither substitutes for the other. This
document designs the human operational process and neither changes nor satisfies
the existing AI execution gate. No software implementation is claimed here.

---

## 5. THE MATRIX — NON-FINANCIAL

These rows do not require monetary bands, but still require evidenced authority,
adoption and named roles. Incorporation alone does not activate them.

| Decision | Board | Ethics & Safeguarding | Programme Owner | Company Secretary |
|---|---|---|---|---|
| Publish a document externally | A | I | R | R |
| Amend the Charter (Article 10) | R | I | A | I |
| Open a legal opinion instruction | A | — | R | I |
| Receive a conflict disclosure | I | I | I | Receives through restricted intake; does not approve the interest |
| Determine conflict mitigation or review a challenge | Unconflicted reviewer if authorised | R, without conflicted members | No self-review | Restricted custody |
| Convene an extraordinary meeting | A | — | R | R |
| Escalate under [ESCALATION_PROCEDURE.md](ESCALATION_PROCEDURE.md) | I | I | R | R |
| Approve a country or provincial engagement | A | I | R | I |

The Charter-amendment row records the existing Charter rule, not a new grant.
Other rows are proposals only. Receiving a concern or disclosure must not wait
for committee approval; assessment and closure require an independent, authorised
reviewer. Routine Owner-directed drafting remains distinct from external release
or a claim of Board approval.

---

## 6. SEGREGATION OF DUTIES

The following would hold at every value, including the smallest.

| Rule | Statement |
|---|---|
| S-1 | The person who **initiates** a payment does not approve it |
| S-2 | The person who **approves** a payment does not execute it |
| S-3 | The person who **executes** a payment does not reconcile it |
| S-4 | No person approves a payment in which they hold a declared interest |
| S-5 | No person approves their own expenses |
| S-6 | Every approval names a person, never a role alone |

S-6 exists because "approved by the Finance function" identifies nobody. An
approval that cannot be attributed to a named human is not an approval.

---

## 7. DELEGATION MECHANICS THAT WOULD APPLY

| # | Rule |
|---|---|
| D-1 | Delegation is **written**, dated and Board-minuted |
| D-2 | Delegation is to a **named person**, not a title |
| D-3 | Delegation carries an **expiry**; no standing authority is perpetual |
| D-4 | A delegate may not sub-delegate unless expressly permitted |
| D-5 | Delegation lapses immediately on the delegate's departure |
| D-6 | An attempted exceedance is rejected under this workflow, logged and escalated; legal consequences are referred to counsel |
| D-7 | Every exercise of delegated authority is reported to the next Board meeting |
| D-8 | Suspected splitting triggers a hold and independent review; any suspension or revocation is recorded by the authorised decision-maker |

Revocation and absence cover require dated records and prompt RBAC updates.
An alternate needs a separate evidenced grant with the same separation controls;
an unavailable approver never creates implied authority. D-8 is a design control,
not a claim about observed transaction behaviour.

---

## 8. WHAT WOULD BREACH THIS DOCUMENT

| # | Breach |
|---|---|
| B-1 | Representing a monetary limit as adopted without the competent authority's recorded decision |
| B-2 | Exercising authority solely on the basis of this unadopted draft |
| B-3 | Describing this matrix externally as an operating control framework |
| B-4 | Self-delegation — a person granting themselves authority |
| B-5 | Splitting a commitment to fall under a threshold |
| B-6 | Approving a matter in which the approver holds an undeclared interest |
| B-7 | Treating a financial model figure as an authority limit |
| B-8 | Committing the programme to a third party without a reserved-power resolution |

---

## 9. WHAT IS BLOCKED, AND WHY

| Blocked | Blocking condition |
|---|---|
| Reliance on monetary bands | No adopted values evidenced in this draft (**R-5**) |
| Reliance on proposed approval cells | Authority, adoption and role records required |
| Reliance on payment release row | Account, funding, mandate and release-control evidence required |
| Investment allocation | Investment mandate and asset evidence required; Charter records `INV-01` as **UNSET** |
| Grant and disbursement activation | Separate programme delivery function required by Article 2.4 L2 |
| Claim of operating segregation | Named actors and tested RBAC/maker-checker evidence required |

The grant rows apply only to the separately governed development function. They
must never be represented as powers of the AFRA regulator. This matrix does not
choose a legal structure or resolve institutional recognition.

---

## DEPENDENCIES

| Dependency | Status |
|---|---|
| Constituted Board and delegation mandate | `UNSET` — evidence required for proposed Board decisions |
| Applicable entity capacity | `UNSET` — source records and counsel confirmation required |
| Charter Article 2.4 L2 | `INTERNAL` requirement; separate delivery implementation evidence required |
| Assumption `INV-01` | **UNSET** |
| Approved annual budget | Approval not verified here |
| Bank account | Account and mandate evidence not verified here |
| Appointed Finance function | Appointment and separation evidence not verified here |

## REFERENCES

1. [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 2.4, 5, 8
2. [Committee Structure](COMMITTEE_STRUCTURE.md)
3. [Legal Structure](../31_Legal/LEGAL_STRUCTURE.md)
4. [Contract Standard](../31_Legal/CONTRACT_STANDARD.md)
5. [Anti-Fraud Policy](../30_Policies/ANTI_FRAUD_POLICY.md)
6. [Anti-Bribery Policy](../30_Policies/ANTI_BRIBERY_POLICY.md)
7. [08_Financial_Models](../08_Financial_Models/README.md)

## APPROVALS

| Role | Name | Status | Date |
|---|---|---|---|
| Programme Owner | Bryan Wayne Maiden | PENDING | — |
| Board Chair | — | Appointment and approval evidence required | — |
| Audit and Risk Committee | — | Constitution and review evidence required | — |
| Investment Committee | — | Constitution and review evidence required | — |
| Finance Lead | — | Appointment and review evidence required | — |

## REVISION HISTORY

| Version | Date | Author | Change |
|---|---|---|---|
| 1.0.0 | 2026-09-08 | Benjii Prime | Initial structure; all thresholds recorded NOT SET |
| 1.0.1 | 2026-09-08 | Benjii Prime | Corrected Charter decision routing and unsupported absence claims; specified proposed band, RBAC and release controls. |

## CROSS REFERENCES

| Target | Relationship |
|---|---|
| [COMMITTEE_STRUCTURE.md](COMMITTEE_STRUCTURE.md) | Defines the bodies that would hold this authority |
| [ESCALATION_PROCEDURE.md](ESCALATION_PROCEDURE.md) | Triggers on any exceedance of a delegated limit |
| [CONFLICT_OF_INTEREST_REGISTER.md](CONFLICT_OF_INTEREST_REGISTER.md) | Governs who may exercise an authority |
| [MEETING_STANDARD.md](MEETING_STANDARD.md) | Records the resolutions that would grant authority |
| [../31_Legal/CONTRACT_STANDARD.md](../31_Legal/CONTRACT_STANDARD.md) | Depends on execution authority defined here |
| [../08_Financial_Models/README.md](../08_Financial_Models/README.md) | Supplies context, never authority |

## APPENDICES

### Proposed acceptance tests before operational adoption

Evidence tests for a within-band approval, exact boundary, above-band request,
expired/revoked grant, wrong tenant or role, unknown currency rule, related
commitment aggregation, changed request, duplicate request, conflicted approver
and maker/approver/releaser identity collision. Expected results must reference
the adopted rules; missing control state must reject rather than imply authority.
Require an independent reviewer to attest the results and link the adoption
record before presenting this matrix as enforced in systems. These tests have
not been executed by this document review.
