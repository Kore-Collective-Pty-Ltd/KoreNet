# Policy Register

| Field | Value |
|---|---|
| **Title** | Policy Register — Drafts, Approval Evidence and Review |
| **Document ID** | AFRA-30-POLICY-REGISTER |
| **Version** | 1.0.0 |
| **Status** | DRAFT — pending Owner approval |
| **Purpose** | Hold the single register of programme policies, each with an owner, an approval date and a review date that is honoured. |
| **Scope** | Programme-wide policies. Domain procedures live in their own directories. |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 3, 4.7, 5.1, 6 |
| **Owner** | Company Secretary |
| **Assurance** | Audit Branch |
| **Generated** | 2026-09-07 |

---

## 1. WHY A REGISTER

Policies proliferate, contradict each other, and pass their review dates while
still being relied upon. A register with enforced review dates supports traceable
approval and review; it is not proof that policies are implemented.

A policy past its review date is treated as **lapsed**, not as current
(Charter RISK-07, fail-closed).

---

## 2. REGISTER

| ID | Policy | Owner | Status | Review cycle |
|---|---|---|---|---|
| P-01 | [Risk Register](RISK_REGISTER.md) | Company Secretary | Drafted | Quarterly |
| P-02 | [Code of Conduct](CODE_OF_CONDUCT.md) | Programme Owner | Drafted; approval unverified here | Annual |
| P-03 | [Whistleblowing Policy](WHISTLEBLOWING_POLICY.md) | Compliance Lead | Drafted; approval unverified here | Annual |
| P-04 | [Anti-Fraud Policy](ANTI_FRAUD_POLICY.md) | Finance Director | Drafted; approval unverified here | Annual |
| P-05 | [Anti-Bribery Policy](ANTI_BRIBERY_POLICY.md) | Compliance Lead | Drafted; approval unverified here | Annual |
| P-06 | [Safeguarding Policy](SAFEGUARDING_POLICY.md) | Safeguarding Lead | Drafted; operation requires verification | **Before any beneficiary contact or enrolment** |
| P-07 | [Data Protection Policy](DATA_PROTECTION_POLICY.md) | Data Protection Officer | Drafted; approval unverified here | Annual |

Owners above reproduce draft document roles, not verified appointments or new
delegations. Named accountable individuals, approval records and dated reviews
must be supplied before this register can attest that its lifecycle rules are met.

### 2.1 P-06 is a precondition, not a policy to write later

No child may be enrolled in any education service before the safeguarding policy,
vetting and reporting lines are verified (Charter EDU-04). This is sequencing, not
paperwork: enrolment before safeguarding is how institutional abuse becomes
possible.

### 2.2 P-03 must be genuinely independent

A whistleblowing route that reports into line management fails at exactly the
moment it is needed. P-03 requires independent alternatives to line management.
The constitutional design describes an Audit Branch appointed and paid
by the Owner alone and independent of the Executive
([GOVERNANCE_BRANCHES.md](../05_Constitution/GOVERNANCE_BRANCHES.md) §5.1).
That design is not proof of an appointment or working route; verify the actual
channels required by [WHISTLEBLOWING_POLICY.md](WHISTLEBLOWING_POLICY.md).

---

## 3. POLICY LIFECYCLE

```mermaid
flowchart LR
    D[Draft] --> R[Review] --> A[Approve] --> P[Publish]
    P --> M[In force]
    M --> V{Review date}
    V -->|Reaffirmed| M
    V -->|Passed, no review| L[Lapsed - not relied upon]
    M --> S[Superseded - retained, marked]
```

---

## 4. REGISTER RULES

1. Every policy has a **named individual** owner — never a team.
2. Every policy has an approval date and a review date.
3. A policy past review is lapsed until reaffirmed.
4. Superseded policies are retained and marked, never deleted (DOC-05).
5. Policies are published to those they bind, in a language they read.
6. No policy contradicts the Charter; contradiction is a defect (DOC-04).

---

## 5. CURRENT STATE

Draft documents are present for every policy listed above. Their presence is not
approval or operational evidence. **P-06 requires verified safeguarding before
beneficiary contact**, and P-03 requires verified independent reporting routes.

No verified operative policy set is supplied in this register; whether policies
or approvals exist elsewhere cannot be determined from its contents.

---

## DEPENDENCIES

| Dependency | Source |
|---|---|
| Charter Articles 3, 4.7, 5.1, 6 | `00_Programme_Governance` |
| Branch independence | [../05_Constitution/GOVERNANCE_BRANCHES.md](../05_Constitution/GOVERNANCE_BRANCHES.md) |
| Risk treatments | [RISK_REGISTER.md](RISK_REGISTER.md) |
| Compliance framework | `../32_Compliance/` |

## REFERENCES

1. [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md)
2. [RISK_REGISTER.md](RISK_REGISTER.md)
3. [../05_Constitution/GOVERNANCE_BRANCHES.md](../05_Constitution/GOVERNANCE_BRANCHES.md)
4. [../28_AI/COMPLIANCE_ENGINE.md](../28_AI/COMPLIANCE_ENGINE.md)

Source scope: linked internal drafts establish document availability and proposed
roles only. They do not establish appointments, approvals, legal compliance or
working channels. The lifecycle below is a programme reliance control, not a
legal opinion about policies or rights outside the supplied records.

## APPROVALS

| Role | Name | Status | Date |
|---|---|---|---|
| Programme Owner | Bryan Wayne Maiden | PENDING | — |
| Company Secretary | — | PENDING | — |
| Audit Branch | — | No verified constitution or approval supplied here | — |

## REVISION HISTORY

| Version | Date | Author | Change |
|---|---|---|---|
| 1.0.0 | 2026-09-07 | Benjii Prime | Initial register; 7 policies, 1 drafted |

## CROSS REFERENCES

| Target | Relationship |
|---|---|
| [RISK_REGISTER.md](RISK_REGISTER.md) | Risks these policies treat |
| [../11_Education/README.md](../11_Education/README.md) | Blocked by P-06 |
| [../10_Healthcare/README.md](../10_Healthcare/README.md) | Blocked by P-06 |
| [../32_Compliance/README.md](../32_Compliance/README.md) | Regulatory policies |

## APPENDIX A — LAPSED IS NOT IN FORCE

| Situation | Treated as |
|---|---|
| Review date passed, no review | Lapsed |
| Owner left, unreassigned | Lapsed |
| Approval evidence absent here | Not verified as in force; obtain the approval record before reliance |
| Published in a language the bound party cannot read | Not published |

Each row prevents this register from attesting current policy status. It does
not extinguish statutory protections or establish that no policy governs elsewhere.
