# Amendment Process

| Field | Value |
|---|---|
| **Title** | Amendment Process — Changing the Constitution and What Cannot Be Changed |
| **Document ID** | AFRA-05-AMENDMENT-PROCESS |
| **Version** | 1.0.0 |
| **Status** | DRAFT — pending Owner approval |
| **Purpose** | Operationalise Constitution Articles 28–31: the route to amendment, the entrenchment that resists it, succession and dissolution. |
| **Scope** | Constitutional amendment. Charter amendment is governed by Charter Article 10 and is referenced, not restated. |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 2.5, 5, 10 |
| **Owner** | Programme Owner |
| **Assurance** | The Jurist |
| **Generated** | 2026-09-07 |

---

## 1. WHY AMENDMENT IS DELIBERATELY SLOW

A constitution that is easy to change is not a constraint — it is a description of
current preference. Its whole value is that it binds the programme at the moment
the programme most wants to be unbound: when a rule is inconvenient, when a
deadline is pressing, when a large funder wants something the rules forbid.

Every delay in this process exists to survive one of those moments.

That said, a constitution impossible to change ossifies and is eventually ignored
rather than amended — which is worse, because it converts the whole instrument
into decoration. This process therefore has three tiers: **ordinary**,
**entrenched**, and **unamendable**.

---

## 2. THE THREE TIERS

| Tier | Applies to | Route |
|---|---|---|
| **Ordinary** | Most constitutional provisions | §3 |
| **Entrenched** | Provisions listed in §4.1 | §4 — Owner instruction naming the clause |
| **Unamendable** | Provisions listed in §5 | No route exists |

---

## 3. ORDINARY AMENDMENT

### 3.1 Route

```mermaid
flowchart TD
    A[Proposal] --> B[Publication - 30 days]
    B --> C[Consultation - 60 days]
    C --> D[Legal review]
    D --> E[Assembly ballot - two-thirds, 40% turnout]
    E --> F[Cooling period - 90 days]
    F --> G[Owner decision]
    G --> H[Adoption and version increment]
    G -->|Refuse| I[Recorded with reasons]
```

### 3.2 Who may propose

| Proposer | Requirement |
|---|---|
| Programme Owner | None |
| Global Assembly | Resolution under power A8 |
| Any branch | Formal submission with reasons |
| Members | Petition of 5% of the roll |

### 3.3 Stage requirements

| Stage | Duration | Requirement |
|---|---|---|
| Publication | 30 days | Full text and rationale published to all members |
| Consultation | 60 days | Representations invited; all published |
| Legal review | — | The Jurist or Lex opinion; published |
| Ballot | — | Two-thirds of valid votes, turnout ≥ 40% (VOTING_SYSTEM §3.3) |
| Cooling period | 90 days | No further step; withdrawal permitted |
| Owner decision | — | Adopt or refuse, with reasons recorded |

Total minimum: **180 days**. There is no expedited path. An amendment that cannot
wait 180 days is being driven by circumstance rather than principle, which is
precisely the case this process is designed to resist.

### 3.4 The Owner's decision

The Owner may **refuse** an amendment the Assembly has passed. The Owner may
**not** adopt one the Assembly has rejected. The ballot is therefore a necessary
but not sufficient condition — a genuine check in one direction only.

---

## 4. ENTRENCHED PROVISIONS

### 4.1 What is entrenched

Per Charter Article A5 and Constitution Article 30:

| Ref | Provision | What it protects |
|---|---|---|
| Charter Art. 3 | Evidence standard | Against fabrication |
| Charter UBI-01/02 | Distribution only from yield | Against Ponzi mechanics |
| Charter CAP-01..04 | Corpus permanence, no pledging or borrowing | Against capital erosion |
| Charter S1/S5 | Sovereignty; national law prevails | Against jurisdictional overreach |
| Const. Art. 3 | Entrenched principles | The entrenchment itself |
| Const. Art. 26 | Participant rights | Against benefit-holder coercion |
| Const. Art. 5 | Owner kill switch | Against capture |
| REPRESENTATION §3.2 | 25% country cap | Against domination |
| REPRESENTATION §4 | Assembly powers A1–A8 | Against decorative representation |
| JUDICIAL §1, §3.2 | Not-a-court limit; mandatory refusals | Against unlawful parallel adjudication |

### 4.2 Route

An entrenched provision is amended **only** by explicit Owner instruction naming
the specific clause. It cannot be amended by:

- Assembly ballot at any majority or turnout;
- branch resolution;
- general instruction ("modernise the constitution", "make it more flexible");
- interpretation, guidance note, or implementing document;
- automated agent, under any circumstance.

### 4.3 Additional requirements

| Requirement | Detail |
|---|---|
| Named clause | The instruction must identify the specific provision |
| Written reasons | Recorded in the decision log with the risk being accepted |
| Legal opinion | Obtained and published before the instruction takes effect |
| Assembly notice | 90 days' notice, with the Assembly's opinion published (A7) |
| Audit statement | Audit publishes an independent assessment of the consequence |

### 4.4 On general instructions

§4.2's exclusion of general instructions is the practical safeguard. Entrenched
clauses are rarely removed deliberately; they are removed as collateral in a broad
instruction to simplify or accelerate. Requiring the clause to be named means
removal must be a conscious, recorded act.

---

## 5. UNAMENDABLE PROVISIONS

No route exists to amend these. They are not entrenched — they are structural.

| # | Provision |
|---|---|
| U1 | National law prevails over programme rules (Charter S5) |
| U2 | The programme claims no authority over non-participants (Charter S2) |
| U3 | No participant pays to receive a benefit (Charter P3) |
| U4 | No reward for recruiting participants (Charter P4) |
| U5 | Membership confers no financial return (Charter MEM-07) |
| U6 | The Judicial Panel is not a court and cannot displace one (JUDICIAL §1) |
| U7 | Safeguarding allegations go to national authorities immediately (JUDICIAL K7) |
| U8 | No agent may amend governance or its own authority (`AGENTS.md`) |

### 5.1 Why these and not others

U1, U2 and U6 keep the programme lawful. U3, U4 and U5 are the boundary between a
development programme and a financial scheme — remove any one and what remains has
the mechanics of a pyramid regardless of intent. U7 is the line between an
institution that protects people and one that protects itself. U8 is the line
between governed automation and unaccountable automation.

Each is unamendable because there is no legitimate programme that needs it
removed.

---

## 6. WHAT AN AMENDMENT MUST NOT DO

No amendment, at any tier, may:

1. Reduce a participant right retrospectively.
2. Remove or weaken Audit or Judicial independence.
3. Create a route around the financial gate.
4. Widen agent authority.
5. Convert an unamendable provision into an entrenched or ordinary one.
6. Take effect before publication.
7. Apply to a matter already before the Judicial Panel.

### 6.1 On §6.5

Re-tiering is the most obvious attack on this scheme: rather than amending an
unamendable clause, move it to a lower tier and then amend it. §6.5 closes it.
Tier assignment is itself unamendable in the downward direction.

---

## 7. SUCCESSION

Constitution Article 29. The Owner's role is personal and does not pass
automatically.

| Event | Consequence |
|---|---|
| Owner nominates a successor in writing | Nomination held by the Judicial Panel, unopened |
| Owner incapacitated | Panel opens the nomination; Audit verifies incapacity independently |
| No valid nomination | Panel convenes; Assembly and Audit jointly recommend; Panel appoints an interim Owner for 12 months maximum |
| Interim period | Kill switch active; **no entrenched amendment permitted**; no live-fire arming |

### 7.1 The interim restriction

An interim Owner exercises operational authority but cannot make irreversible
constitutional change. Succession is the moment a programme's constraints are
weakest, and the restriction exists for that window specifically.

---

## 8. DISSOLUTION

Constitution Article 31. If the programme winds up:

| # | Rule |
|---|---|
| D1 | Participant commitments are honoured to the end of their committed horizon before any other claim |
| D2 | Corpus is transferred to a body with materially the same purpose — never distributed to members, staff or funders |
| D3 | Participant data is returned or destroyed per Charter P5/P6 and national law |
| D4 | Records are transferred to an archive and remain accessible for the statutory period |
| D5 | A final audited account is published |
| D6 | Dissolution requires Owner instruction, legal opinion, and 180 days' notice to participants |

### 8.1 On D2

Corpus that could be distributed to members on dissolution would be a financial
interest, making membership a security and contradicting U5. D2 keeps membership
what it claims to be, right through to the end.

---

## DEPENDENCIES

| Dependency | Source |
|---|---|
| Charter Article 10, A1–A5 | `00_Programme_Governance` |
| Constitution Articles 28–31 | [GLOBAL_CONSTITUTION.md](GLOBAL_CONSTITUTION.md) |
| Ballot thresholds | [VOTING_SYSTEM.md](VOTING_SYSTEM.md) §3.3 |
| Assembly power A8 | [REPRESENTATION_MODEL.md](REPRESENTATION_MODEL.md) §4 |
| Legal opinion route | `31_Legal` |

## REFERENCES

1. [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md)
2. [Global Constitution](GLOBAL_CONSTITUTION.md)
3. [Judicial Framework](JUDICIAL_FRAMEWORK.md)
4. `AGENTS.md` — agent authority, unamendable under U8

## APPROVALS

| Role | Name | Status | Date |
|---|---|---|---|
| Programme Owner | Bryan Wayne Maiden | PENDING | — |
| The Jurist | — | NOT YET REQUESTED | — |
| Audit Branch | — | NOT YET CONSTITUTED | — |

## REVISION HISTORY

| Version | Date | Author | Change |
|---|---|---|---|
| 1.0.0 | 2026-09-07 | Benjii Prime | Initial draft operationalising Constitution Articles 28–31 |

## CROSS REFERENCES

| Target | Relationship |
|---|---|
| [GLOBAL_CONSTITUTION.md](GLOBAL_CONSTITUTION.md) | Instrument this process amends |
| [VOTING_SYSTEM.md](VOTING_SYSTEM.md) | Ballot mechanics for §3.3 |
| [REPRESENTATION_MODEL.md](REPRESENTATION_MODEL.md) | Proposer under A8 |
| [JUDICIAL_FRAMEWORK.md](JUDICIAL_FRAMEWORK.md) | Custodian of the succession nomination |
| `../00_Programme_Governance/DECISION_LOG.md` | Records §4.3 reasons |

## APPENDIX A — TIER TEST

To determine which route a proposed change takes:

1. Is it listed in §5? → **Unamendable.** No route. Stop.
2. Is it listed in §4.1? → **Entrenched.** Owner instruction naming the clause.
3. Would it do anything in §6? → **Prohibited.** Stop.
4. Otherwise → **Ordinary.** §3, minimum 180 days.

If a proposal's tier is disputed, the Judicial Panel determines it under J3. The
proposal does not advance while the tier is in dispute.

## APPENDIX B — TIMELINE COMPARISON

| Route | Minimum elapsed | Gates |
|---|---|---|
| Ordinary | 180 days | Publication, consultation, legal review, ballot, cooling, Owner |
| Entrenched | 90 days' notice + no fixed minimum | Named clause, reasons, legal opinion, Assembly opinion, Audit statement |
| Unamendable | — | None exist |
| Dissolution | 180 days | Owner instruction, legal opinion, participant notice |

The entrenched route has no fixed minimum because it is the Owner's reserved
power. Its protection is not delay but **visibility**: naming, reasons, published
opinion, and an independent Audit assessment of what is being given up.
