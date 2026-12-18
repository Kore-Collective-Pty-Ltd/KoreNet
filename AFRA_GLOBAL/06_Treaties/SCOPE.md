# Treaties and Instruments — SCOPE

| Field | Value |
|---|---|
| **Title** | Treaties and Instruments — SCOPE |
| **Document ID** | AFRA-06-SCOPE |
| **Version** | 1.0.0 |
| **Purpose** | Define precisely what this directory covers and what it excludes. |
| **Scope** | Directory `06_Treaties` |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 2.4, 5.2, 7 |
| **Owner** | The Jurist |
| **Assurance** | Programme Owner |
| **Generated** | 2026-09-08 |

---

## Scope statement

Provide the executable instruments through which states, provinces and institutions join the programme.

## Within scope

- Country accession instruments
- Provincial participation agreements
- Institutional memoranda
- Ratification and depositary process

## Explicitly out of scope

- Unilateral declarations
- Commercial contracts (see 31)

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

Articles 2.4, 5.2, 7 bind all work in this directory.

## Related directories

**Upstream (this directory depends on):**

- [`00_Programme_Governance`](../00_Programme_Governance/README.md) — Programme Governance
- [`05_Constitution`](../05_Constitution/README.md) — Global Constitution
- [`31_Legal`](../31_Legal/README.md) — Legal

**Downstream (depend on this directory):**

- [`26_Country_Proposals`](../26_Country_Proposals/README.md) — Country Proposals
- [`27_Provincial_Models`](../27_Provincial_Models/README.md) — Provincial Models
- [`32_Compliance`](../32_Compliance/README.md) — Compliance
