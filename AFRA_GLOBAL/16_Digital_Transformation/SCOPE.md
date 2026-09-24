# Digital Transformation — SCOPE

| Field | Value |
|---|---|
| **Title** | Digital Transformation — SCOPE |
| **Document ID** | AFRA-16-SCOPE |
| **Version** | 1.0.0 |
| **Purpose** | Define precisely what this directory covers and what it excludes. |
| **Scope** | Directory `16_Digital_Transformation` |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 3, 5.1, 5.2, 6.1 |
| **Owner** | Chief Technology Officer |
| **Assurance** | Security and Audit |
| **Generated** | 2026-09-08 |

---

## Scope statement

Provide the digital rails the programme runs on - identity, payments, connectivity and services - securely and inclusively.

## Within scope

- Digital identity and inclusion
- Payment and reconciliation rails
- Connectivity and device access
- Service digitisation
- Security and resilience

## Explicitly out of scope

- Biometric collection beyond minimum necessary
- Vendor lock-in without exit
- Payment execution outside licensed rails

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

Articles 3, 5.1, 5.2, 6.1 bind all work in this directory.

## Related directories

**Upstream (this directory depends on):**

- [`00_Programme_Governance`](../00_Programme_Governance/README.md) — Programme Governance
- [`02_Strategy`](../02_Strategy/README.md) — Strategy
- [`28_AI`](../28_AI/README.md) — AI Operating System
- [`34_Data`](../34_Data/README.md) — Data

**Downstream (depend on this directory):**

- [`12_Economic_Development`](../12_Economic_Development/README.md) — Economic Development
- [`29_Operations`](../29_Operations/README.md) — Operations
- [`32_Compliance`](../32_Compliance/README.md) — Compliance
- [`35_Dashboards`](../35_Dashboards/README.md) — Dashboards
