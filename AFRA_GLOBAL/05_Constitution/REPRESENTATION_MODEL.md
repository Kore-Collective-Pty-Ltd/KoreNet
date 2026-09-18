# Representation Model

| Field | Value |
|---|---|
| **Title** | Representation Model — Assembly, Constituencies and Tiers |
| **Document ID** | AFRA-05-REPRESENTATION-MODEL |
| **Version** | 1.0.0 |
| **Status** | DRAFT — pending Owner approval |
| **Purpose** | Operationalise Constitution Articles 10–11 and 15–19: who is represented, at what tier, and with what actual power. |
| **Scope** | Assembly composition, constituency design, and the regional/country/provincial tiers. Excludes ballot mechanics ([VOTING_SYSTEM.md](VOTING_SYSTEM.md)). |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 2.5, 5.1, 5.2, 7 |
| **Owner** | Company Secretary |
| **Assurance** | Audit Branch |
| **Generated** | 2026-09-07 |

---

## 1. THE PROBLEM THIS SOLVES

Development programmes routinely create participant councils that meet, are
photographed, and decide nothing. The council exists so the programme can say it
consults. Participants learn within two cycles that attendance changes nothing,
and stop attending — which is then reported as low engagement rather than as the
predictable response to a body without power.

This model is built so that the Assembly has **specific, enumerated powers that
bind**, listed in §4. If those powers were removed, the Assembly would be
decoration and this document would be dishonest.

---

## 2. TIERS

```mermaid
flowchart TD
    G[Global Assembly] --- R[Regional Assemblies]
    R --- C[Country Assemblies]
    C --- P[Provincial Assemblies]
    P --- L[Local Participant Forums]
    L -.->|elect| P
    P -.->|elect| C
    C -.->|elect| R
    R -.->|elect| G
```

| Tier | Exists where | Elected by | Primary concern |
|---|---|---|---|
| Local Forum | Each delivery community | Direct, all members | Service reality on the ground |
| Provincial | Each active province (PE-01..07 passed) | Local Forums | Provincial delivery and priorities |
| Country | Each active country (CE-01..08 passed) | Provincial Assemblies | Country strategy, national law interface |
| Regional | Each active region | Country Assemblies | Cross-border coordination |
| Global | Programme-wide | Regional Assemblies + direct seats | Programme accountability |

### 2.1 Subsidiarity

Constitution Article 19 governs: **a decision is taken at the lowest tier capable
of taking it.** A higher tier may only take a decision if it can state why the
lower tier cannot.

This is enforced, not aspirational. Any member may challenge a decision to the
Judicial Branch on the ground that it was taken at the wrong tier, and the
challenged body carries the burden of justifying escalation.

---

## 3. GLOBAL ASSEMBLY COMPOSITION

| Seat class | Seats | Selected by | Rationale |
|---|---|---|---|
| Regional representatives | Proportional to enrolled membership | Regional Assemblies | Delivery voice |
| Direct participant seats | Minimum 20% of total | Direct ballot of all members | Guards against tier capture |
| Reserved — under-served | Minimum 10% | Direct ballot within designated cohorts | See §3.1 |
| Independent members | Maximum 15% | Owner appointment | External expertise |

**Constraints.** Elected seats must exceed appointed seats at all times. No single
country may hold more than 25% of seats regardless of membership share.

### 3.1 Reserved seats

Reserved seats exist for cohorts that structurally lose in open ballots — commonly
including people with disabilities, displaced people, and remote rural
populations. Designation is made by the Owner on Audit's recommendation, reviewed
each term, and published with reasons.

> Reserved seats are a blunt instrument and are deliberately time-limited. They
> are reviewed every term and removed when the cohort achieves representation
> without them. A permanent reservation is an admission that the open system was
> never fixed.

### 3.2 The 25% country cap

Without it, the largest participating country's delegation could dominate a
programme operating in many others. The cap is a stability mechanism, and it is
entrenched against ordinary amendment for that reason.

---

## 4. ASSEMBLY POWERS — WHAT ACTUALLY BINDS

These are the enumerated powers referred to in §1. Each is binding, not advisory.

| # | Power | Effect |
|---|---|---|
| A1 | **Question** any branch officer on the record | Officer must answer in writing within 30 days |
| A2 | **Require production** of any non-personal programme record | Refusal is referable to Audit |
| A3 | **Veto** a service change materially reducing participant benefit | Suspends the change pending Owner review |
| A4 | **Trigger** an Audit investigation by resolution | Audit must investigate and report |
| A5 | **Refer** a constitutional question to the Judicial Branch | Judicial must hear it |
| A6 | **Recall** its own members by constituency petition | Per VOTING_SYSTEM §5 |
| A7 | **Publish** a dissenting opinion alongside any programme report | Published unedited, with equal prominence |
| A8 | **Propose** a constitutional amendment | Enters the process in AMENDMENT_PROCESS.md |

### 4.1 What the Assembly cannot do

| # | Limit | Reason |
|---|---|---|
| B1 | Move, approve or direct money | Charter 2.5 separation |
| B2 | Direct the Executive's day-to-day operations | Would collapse accountability |
| B3 | Direct the Audit or Judicial branches (beyond A4's trigger) | Independence |
| B4 | Amend an entrenched provision | Charter A5 |
| B5 | Override national law | Charter S5 |
| B6 | Authorise an irreversible or financial action | That path is the gate |

### 4.2 On A3, the veto

A3 is the Assembly's sharpest power and is deliberately narrow. It suspends —
it does not cancel. A suspended change goes to the Owner, who decides. This gives
participants a genuine brake on benefit reduction without giving them
operational control they are not accountable for.

### 4.3 On A7, dissent

A programme that publishes only its own account of itself is not transparent. A7
guarantees that a participant body which disagrees can say so **in the same
document**, unedited. It is the cheapest and most reliable transparency mechanism
in this model.

---

## 5. CONSTITUENCY DESIGN

| Rule | Requirement |
|---|---|
| Boundaries | Follow existing administrative boundaries wherever possible |
| Source | Single declared authoritative boundary source (Charter ATL-03) |
| Disputed areas | Shown as disputed; constituency drawn to avoid taking a position (ATL-04) |
| Size tolerance | ±15% of mean membership per seat |
| Review | Every term, against enrolled membership |
| Redistribution | By independent commission, never by a branch |

### 5.1 Why an independent commission

Boundaries drawn by anyone with an interest in the result is the textbook route to
gerrymandering. The commission is appointed by the Owner, contains no serving
branch officer or Assembly member, and publishes its method and workings in full.

### 5.2 Boundaries and sovereignty

Constituency boundaries are **internal programme administrative units only**. They
carry no territorial claim, do not imply jurisdiction, and are never rendered in a
way that could be read as a border assertion (Charter ATL-04, ATL-09, S2).

---

## 6. TIER RESPONSIBILITIES

### 6.1 Local Participant Forum

- Direct membership of all participants in the community.
- Meets at least quarterly, in the community, at a time participants can attend.
- Raises service issues directly to the Provincial Assembly and to Audit.
- Elects provincial representatives.

The Forum is where the programme finds out whether what it designed actually
works. A directorate that never receives a Forum minute is not being told the
truth about its own service.

### 6.2 Provincial Assembly

- Oversees provincial delivery against the provincial model (`27_Provincial_Models`).
- Confirms that PE-01..07 remain satisfied; escalates where one lapses.
- Holds the Regional Director to account for the province.

### 6.3 Country Assembly

- Oversees country-level delivery and the national law interface.
- Confirms CE-01..08 remain satisfied; escalates immediately where CE-03
  (sanctions) or CE-04 (lawful transmission) is in doubt.
- Is the formal counterpart for government engagement alongside the Executive.

### 6.4 Regional Assembly

- Coordinates cross-border matters and shared services.
- Elects representatives to the Global Assembly.

### 6.5 Global Assembly

- Exercises A1–A8 programme-wide.
- Receives the annual audited report and publishes its own opinion on it (A7).

---

## 7. STANDING DUTY — ELIGIBILITY LAPSE

Any Assembly at any tier that becomes aware that an eligibility gate has lapsed —
a licence expired, a sanctions designation made, a lawful payment channel closed —
**must** report it to Audit immediately, without routing through the Executive.

Continuing to deliver in a country whose CE gates have lapsed is a Charter breach
regardless of how much delivery is in flight.

---

## DEPENDENCIES

| Dependency | Source |
|---|---|
| Charter Articles 2.5, 5.1, 5.2, 7 | `00_Programme_Governance` |
| Constitution Articles 10–11, 15–19 | [GLOBAL_CONSTITUTION.md](GLOBAL_CONSTITUTION.md) |
| Country eligibility CE-01..08 | Charter Article 7.1 |
| Provincial eligibility PE-01..07 | Charter Article 7.2 |
| Boundary source | `19_GIS` |

## REFERENCES

1. [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md)
2. [Global Constitution](GLOBAL_CONSTITUTION.md)
3. [Voting System](VOTING_SYSTEM.md)
4. [Governance Branches](GOVERNANCE_BRANCHES.md)

## APPROVALS

| Role | Name | Status | Date |
|---|---|---|---|
| Programme Owner | Bryan Wayne Maiden | PENDING | — |
| Company Secretary | — | PENDING | — |
| Audit Branch | — | NOT YET CONSTITUTED | — |

## REVISION HISTORY

| Version | Date | Author | Change |
|---|---|---|---|
| 1.0.0 | 2026-09-07 | Benjii Prime | Initial draft operationalising Constitution Articles 10–11, 15–19 |

## CROSS REFERENCES

| Target | Relationship |
|---|---|
| [VOTING_SYSTEM.md](VOTING_SYSTEM.md) | How these seats are filled |
| [GOVERNANCE_BRANCHES.md](GOVERNANCE_BRANCHES.md) | Bodies held to account under A1–A4 |
| [JUDICIAL_FRAMEWORK.md](JUDICIAL_FRAMEWORK.md) | Forum for A5 references and subsidiarity challenges |
| `../27_Provincial_Models/` | Provincial tier delivery |
| `../26_Country_Proposals/` | Country tier eligibility |

## APPENDIX A — SEAT ALLOCATION WORKED EXAMPLE

Illustrative only. Classified `ASSUMPTION` under Charter 3.3 — no membership
figures exist yet (Charter parameter POP-05 is `UNSET`).

For a Global Assembly of 60 seats:

| Class | Calculation | Seats |
|---|---|---|
| Direct participant | 20% minimum | 12 |
| Reserved — under-served | 10% minimum | 6 |
| Independent | 15% maximum | 9 |
| Regional representatives | Remainder | 33 |
| **Elected total** | 12 + 6 + 33 | **51** |
| **Appointed total** | 9 | **9** |

Elected (51) exceeds appointed (9), satisfying §3. No country may hold more than
15 of the 60 seats (25% cap).

## APPENDIX B — TESTS FOR A REAL ASSEMBLY

If any answer is "no", the Assembly is decoration:

1. Can it compel a written answer from an officer? — Yes, A1.
2. Can it see the records? — Yes, A2.
3. Can it stop a benefit cut, even temporarily? — Yes, A3.
4. Can it start an investigation it did not need permission for? — Yes, A4.
5. Can it publish disagreement in the programme's own report? — Yes, A7.
6. Can members remove their own representatives? — Yes, A6.
7. Is it protected from having its powers quietly reduced? — Yes, entrenchment.
