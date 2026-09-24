# Programme Governance — SCOPE

| Field | Value |
|---|---|
| **Title** | Programme Governance — SCOPE |
| **Document ID** | AFRA-00-SCOPE |
| **Version** | 1.0.0 |
| **Purpose** | Define precisely what this directory covers and what it excludes. |
| **Scope** | Directory `00_Programme_Governance` |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles All |
| **Owner** | Programme Owner |
| **Assurance** | Audit Branch |
| **Generated** | 2026-09-08 |

---

## Scope statement

Hold the programme's assumptions, decision rights and amendment process in one place, so no downstream document has to invent them.

## Within scope

- Charter of Assumptions
- Decision rights and delegated authority
- Amendment and version control
- Master indexes and registers
- Evidence classification standard
- Programme-level escalation

## Explicitly out of scope

- Domain delivery
- Money movement
- Legal opinions (see 31_Legal)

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

Articles All bind all work in this directory.

## Related directories

**Upstream (this directory depends on):**

_None._

**Downstream (depend on this directory):**

All programme directories.
