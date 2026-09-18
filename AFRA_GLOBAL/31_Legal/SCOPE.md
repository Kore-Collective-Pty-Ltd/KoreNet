# Legal — SCOPE

| Field | Value |
|---|---|
| **Title** | Legal — SCOPE |
| **Document ID** | AFRA-31-SCOPE |
| **Version** | 1.0.0 |
| **Purpose** | Define precisely what this directory covers and what it excludes. |
| **Scope** | Directory `31_Legal` |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 1, 2.4, 3.5, 5.2, App B |
| **Owner** | The Jurist |
| **Assurance** | Programme Owner |
| **Generated** | 2026-09-08 |

---

## Scope statement

Provide the legal foundation, instruments and opinions the programme runs on.

## Within scope

- Entity structure and registrations
- Contracts and instruments
- Intellectual property
- Litigation and dispute management
- Legal opinions under the Quantum-Law gate

## Explicitly out of scope

- Regulatory filing (see 32)
- Acting without instruction from the Owner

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

Articles 1, 2.4, 3.5, 5.2, App B bind all work in this directory.

## Related directories

**Upstream (this directory depends on):**

- [`00_Programme_Governance`](../00_Programme_Governance/README.md) — Programme Governance
- [`01_Founding_Documents`](../01_Founding_Documents/README.md) — Founding Documents
- [`05_Constitution`](../05_Constitution/README.md) — Global Constitution

**Downstream (depend on this directory):**

- [`06_Treaties`](../06_Treaties/README.md) — Treaties and Instruments
- [`07_Prospectus`](../07_Prospectus/README.md) — Prospectus
- [`26_Country_Proposals`](../26_Country_Proposals/README.md) — Country Proposals
- [`32_Compliance`](../32_Compliance/README.md) — Compliance
