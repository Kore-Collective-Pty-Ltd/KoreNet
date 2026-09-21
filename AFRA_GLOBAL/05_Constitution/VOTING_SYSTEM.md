# Voting System

| Field | Value |
|---|---|
| **Title** | Voting System — Franchise, Method and Integrity |
| **Document ID** | AFRA-05-VOTING-SYSTEM |
| **Version** | 1.0.0 |
| **Status** | DRAFT — pending Owner approval |
| **Purpose** | Operationalise Constitution Articles 12–14: who votes, how votes are cast and counted, and how the count is made verifiable. |
| **Scope** | Assembly elections, referenda and constitutional ballots. Excludes committee voting (`09_Governance`) and national elections, which are not the programme's business. |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 3, 5.1, 5.2, 10 |
| **Owner** | Company Secretary |
| **Assurance** | Audit Branch |
| **Generated** | 2026-09-07 |

---

## 1. WHAT THIS SYSTEM IS AND IS NOT

This governs **internal programme representation** — how participants select the
Assembly that holds the branches to account.

It is **not** a national election, it confers **no** civic or political rights, and
it does **not** operate in parallel to any state's electoral system. Charter S1 and
S2 bind absolutely: the programme claims no political authority and no jurisdiction
over anyone who is not a participant.

> A development programme running something that resembles a parallel election in
> a sovereign state is a serious political and legal exposure. §1 is written to
> foreclose that reading, and every ballot communication must repeat it.

---

## 2. FRANCHISE

### 2.1 Who may vote

| Criterion | Requirement |
|---|---|
| Membership | Enrolled member in good standing (Charter MEM-01..07) |
| Duration | Enrolled for at least one full reporting period before the ballot |
| Age | Age of majority in the member's own jurisdiction |
| Constituency | Registered to exactly one constituency |
| Capacity | Not subject to a current suspension under MEM-05 |

### 2.2 One person, one vote

| Rule | Basis |
|---|---|
| Each member has exactly one vote | Charter MEM-03 |
| Votes are **not** weighted by contribution, tenure, benefit received or any other factor | Charter P8, MEM-07 |
| No member may hold or cast another's vote | §2.2 |
| Proxy voting is **prohibited** | §2.2 |

Weighting a vote by money contributed converts membership into a financial
interest, which Charter MEM-07 forbids and which would likely make membership a
security. The prohibition is structural, not stylistic.

### 2.3 Who may not vote

- Staff, contractors and delivery partners **in their programme capacity**. A
  member of staff who is independently an eligible participant votes as a
  participant, once, in their own constituency.
- Audit and Judicial officers, for the duration of their appointment.
- Funders, in respect of their funding. Capital confers no franchise.

### 2.4 Registration integrity

Duplicate detection must be **auditable and explainable** (Charter MEM-03). A
member rejected as a duplicate has a right to see the reason and to appeal to the
Judicial Branch.

Biometric registration is **not** permitted where a lower-intrusion method
suffices (Charter P5, minimum necessary). Where it is used, it requires a
documented necessity case, a national-law basis, and Audit sign-off.

---

## 3. VOTING METHOD

### 3.1 Assembly seats — Single Transferable Vote

Multi-member constituencies elect by **Single Transferable Vote (STV)**.

| Property | Consequence |
|---|---|
| Voters rank candidates | Preference is expressed, not compressed to one name |
| Surplus and eliminated votes transfer | Fewer wasted votes than first-past-the-post |
| Multi-member constituencies | Minority views represented rather than erased |
| Droop quota | `floor(valid votes / (seats + 1)) + 1` |

STV is chosen because a programme serving diverse communities cannot afford a
system in which a 51% bloc takes 100% of the representation. The predictable
result of that is a permanently unrepresented minority, and the predictable
consequence of *that* is that delivery quietly stops reaching them.

### 3.2 Single-position elections — ranked runoff

Where one position is elected, an **instant-runoff** ballot is used: lowest-ranked
candidate eliminated, preferences redistributed, until one candidate holds an
absolute majority.

### 3.3 Referenda and constitutional ballots

| Ballot type | Threshold | Additional requirement |
|---|---|---|
| Ordinary referendum | Simple majority of valid votes | Turnout ≥ 25% of the roll |
| Constitutional amendment | Two-thirds of valid votes | Turnout ≥ 40%; cooling period observed |
| Entrenched clause | Not amendable by ballot | Owner instruction naming the clause (Charter A5) |

A low-turnout ballot binding the whole membership is not a mandate. The turnout
floors exist so that apathy cannot be mistaken for consent.

---

## 4. BALLOT INTEGRITY

### 4.1 Non-negotiable properties

| Property | Requirement |
|---|---|
| **Secret** | No one can link a cast vote to the member who cast it |
| **Verifiable** | Each voter can confirm their vote was included, without revealing its content |
| **Auditable** | The count can be independently reproduced from the record |
| **Accessible** | Non-digital voting is always available (Charter 16, digital inclusion) |
| **Observed** | Independent observers admitted to every count |
| **Fail-closed** | Where integrity is unknown, the ballot is void, not assumed valid (RISK-07) |

### 4.2 Secrecy and verifiability together

These pull against each other, and pretending otherwise produces systems that
deliver neither. The resolution:

- The **roll** records who voted. It never records how.
- The **ballot record** records votes. It never records identity.
- The two stores are separated by design and by access control, and are never
  joined — technically or administratively.
- Each voter receives a receipt confirming **inclusion**, not **content**. A
  receipt showing content would enable vote-buying and coercion, which is why
  it is prohibited outright.

### 4.3 Accessibility

Digital-only voting disenfranchises exactly the participants the programme exists
to serve. Therefore:

- Paper voting is available in every constituency, always.
- Assisted voting is available, with the assistant recorded and the choice the
  voter's own.
- Ballots are provided in the languages of the constituency.
- No participant is required to own a device, hold an account or have
  connectivity in order to vote.

### 4.4 Observation and challenge

| Right | Held by |
|---|---|
| Observe the count | Any member; accredited external observers; Audit |
| Challenge a ruling on a ballot | Any candidate or member, to the Judicial Branch |
| Require a recount | Any candidate, where the margin is under 1% |
| Refer suspected interference | Any person, direct to Audit — no Executive clearance |

### 4.5 Void conditions

A ballot is **void** — not merely questioned — where:

1. The roll cannot be reconciled to the count.
2. Secrecy has been compromised for any voter.
3. Turnout floors are not met (for the ballot types in §3.3).
4. Observation was refused or obstructed.
5. The count cannot be independently reproduced.

Void means re-run. It does not mean "proceed while noting a concern".

---

## 5. TERMS AND RENEWAL

| Attribute | Rule |
|---|---|
| Assembly term | Three reporting years |
| Staggering | One third of seats renewed annually, so no total turnover |
| Term limit | Two consecutive full terms; eligible again after one term out |
| Casual vacancy | Filled by countback from the original ballot where possible; by-election otherwise |
| Recall | Petition of 20% of the constituency roll triggers a recall ballot |

Staggered renewal protects institutional memory. Term limits prevent the slow
conversion of a representative body into a permanent one.

---

## 6. WHAT VOTING CANNOT DECIDE

No ballot, at any turnout or margin, may:

1. Amend an entrenched Charter provision — Articles 3, UBI-01/02, CAP-01..04,
   S1/S5 (Charter A5).
2. Authorise a distribution from corpus (Charter CAP-01).
3. Override national law (Charter S5).
4. Direct the Audit or Judicial branches.
5. Remove a participant right under Constitution Article 26.
6. Authorise an irreversible or financial action. That path is the gate, and a
   vote is not a substitute for it.

> **§6 is the point of the whole document.** A majority is not a licence. The
> clauses above are entrenched precisely because they are the ones a determined
> majority — or a pressured Assembly — would otherwise be able to erode.

---

## DEPENDENCIES

| Dependency | Source |
|---|---|
| Charter Articles 3, 5.1, 5.2, 10 | `00_Programme_Governance` |
| Constitution Articles 12–14 | [GLOBAL_CONSTITUTION.md](GLOBAL_CONSTITUTION.md) |
| Membership rules MEM-01..07 | Charter Article 6.5 |
| Constituency structure | [REPRESENTATION_MODEL.md](REPRESENTATION_MODEL.md) |
| Digital inclusion standard | `16_Digital_Transformation` |

## REFERENCES

1. [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md)
2. [Global Constitution](GLOBAL_CONSTITUTION.md)
3. [Representation Model](REPRESENTATION_MODEL.md)
4. [Judicial Framework](JUDICIAL_FRAMEWORK.md)

## APPROVALS

| Role | Name | Status | Date |
|---|---|---|---|
| Programme Owner | Bryan Wayne Maiden | PENDING | — |
| Company Secretary | — | PENDING | — |
| The Jurist | — | NOT YET REQUESTED | — |

## REVISION HISTORY

| Version | Date | Author | Change |
|---|---|---|---|
| 1.0.0 | 2026-09-07 | Benjii Prime | Initial draft operationalising Constitution Articles 12–14 |

## CROSS REFERENCES

| Target | Relationship |
|---|---|
| [REPRESENTATION_MODEL.md](REPRESENTATION_MODEL.md) | Defines the constituencies this system elects |
| [GOVERNANCE_BRANCHES.md](GOVERNANCE_BRANCHES.md) | The bodies the Assembly holds to account |
| [AMENDMENT_PROCESS.md](AMENDMENT_PROCESS.md) | Constitutional ballot thresholds |
| `../30_Policies/WHISTLEBLOWING_POLICY.md` | Route for reporting interference |

## APPENDIX A — DROOP QUOTA WORKED EXAMPLE

For a 3-seat constituency with 1,000 valid votes:

```
quota = floor(1000 / (3 + 1)) + 1 = floor(250) + 1 = 251
```

A candidate reaching 251 first preferences is elected. Their surplus above 251
transfers to next preferences at a fraction equal to `surplus / total`. Where no
candidate reaches quota, the lowest is eliminated and their votes transfer at full
value. This repeats until three candidates hold quota.

Worked counts are published in full for every ballot so any member can reproduce
the result — this is the concrete meaning of "auditable" in §4.1.

## APPENDIX B — PROHIBITED PRACTICES

| # | Practice | Why prohibited |
|---|---|---|
| 1 | Weighting votes by contribution | Converts membership to a financial interest (MEM-07) |
| 2 | Proxy voting | Enables vote aggregation and coercion |
| 3 | Receipts showing vote content | Enables vote-buying |
| 4 | Digital-only ballots | Disenfranchises the least connected |
| 5 | Joining the roll to the ballot record | Destroys secrecy |
| 6 | Rewarding turnout or a particular vote | Charter P4, P8 |
| 7 | Executive clearance for interference reports | Defeats the escalation route |
| 8 | Proceeding on a void ballot | §4.5 — void means re-run |
