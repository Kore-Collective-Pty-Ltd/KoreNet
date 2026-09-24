# Housing — SCOPE

| Field | Value |
|---|---|
| **Title** | Housing — SCOPE |
| **Document ID** | AFRA-14-SCOPE |
| **Version** | 1.0.0 |
| **Purpose** | Define precisely what this directory covers and what it excludes. |
| **Scope** | Directory `14_Housing` |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 3, 6.4, 7 |
| **Owner** | Housing Director |
| **Assurance** | Audit Branch |
| **Generated** | 2026-09-08 |

---

## Scope statement

Provide safe, legal, habitable housing with enforceable tenure and no involuntary displacement.

## Within scope

- Housing design and standards
- Land and title
- Tenure and occupancy terms
- Habitability certification
- Resettlement policy

## Explicitly out of scope

- Involuntary displacement
- Occupation of disputed land
- Informal tenure

Work matching an out-of-scope item belongs to another directory. Producing it
here creates duplicate, divergent sources of truth — which is the failure this
boundary exists to prevent.

## Boundary rules

1. Where scope overlaps another directory, the **upstream** directory owns the
   definition and this directory consumes it.
2. Scope changes require the Owner's agreement and a `GENERATION_LOG.md` entry.
3. Scope may not be widened to cover a gap in another directory. Fix the gap
   where it is.
4. Nothing in this scope authorises money movement. Financial execution is gated
   under Charter Article 2.5 and the runbook gate in `AGENTS.md`.

## Constraints inherited from the Charter

Articles 3, 6.4, 7 bind all work in this directory.

## Related directories

**Upstream (this directory depends on):**

- [`00_Programme_Governance`](../00_Programme_Governance/README.md) — Programme Governance
- [`02_Strategy`](../02_Strategy/README.md) — Strategy
- [`13_Infrastructure`](../13_Infrastructure/README.md) — Infrastructure

**Downstream (depend on this directory):**

- [`26_Country_Proposals`](../26_Country_Proposals/README.md) — Country Proposals
- [`27_Provincial_Models`](../27_Provincial_Models/README.md) — Provincial Models
- [`31_Legal`](../31_Legal/README.md) — Legal
- [`35_Dashboards`](../35_Dashboards/README.md) — Dashboards
