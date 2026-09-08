# Policy Register

| Field | Value |
|---|---|
| **Title** | Policy Register — The Binding Policy Set |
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
still being relied upon. A single register with enforced review dates is the only
thing that prevents an organisation from being governed by documents nobody has
read since they were written.

A policy past its review date is treated as **lapsed**, not as current
(Charter RISK-07, fail-closed).

---

## 2. REGISTER

| ID | Policy | Owner | Status | Review cycle |
|---|---|---|---|---|
| P-01 | [Risk Register](RISK_REGISTER.md) | Company Secretary | Drafted | Quarterly |
| P-02 | Code of Conduct | Company Secretary | Not started | Annual |
| P-03 | Whistleblowing Policy | Audit Branch | Not started | Annual |
| P-04 | Anti-Fraud Policy | Chief Compliance Officer | Not started | Annual |
| P-05 | Anti-Bribery Policy | Chief Compliance Officer | Not started | Annual |
| P-06 | Safeguarding Policy | Education / Health Directors | Not started | **Before any enrolment** |
| P-07 | Data Protection Policy | Data Director | Not started | Annual |

### 2.1 P-06 is a precondition, not a policy to write later

No child may be enrolled in any education service before the safeguarding policy,
vetting and reporting lines exist (Charter EDU-04). This is sequencing, not
paperwork: enrolment before safeguarding is how institutional abuse becomes
possible.

### 2.2 P-03 must be genuinely independent

A whistleblowing route that reports into line management fails at exactly the
moment it is needed. P-03 routes to the Audit Branch, which is appointed and paid
by the Owner alone and cannot be directed by the Executive
([GOVERNANCE_BRANCHES.md](../05_Constitution/GOVERNANCE_BRANCHES.md) §5.1).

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

One of seven policies drafted. Six outstanding, of which **P-06 blocks education
and healthcare delivery entirely** and P-03 blocks any credible speak-up route.

Recorded plainly: the programme does not currently have an operative policy set.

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

## APPROVALS

| Role | Name | Status | Date |
|---|---|---|---|
| Programme Owner | Bryan Wayne Maiden | PENDING | — |
| Company Secretary | — | PENDING | — |
| Audit Branch | — | NOT YET CONSTITUTED | — |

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
| Approval date absent | Never in force |
| Published in a language the bound party cannot read | Not published |

Each row is a case where a policy exists on paper and governs nothing.
