# Compliance — SCOPE

| Field | Value |
|---|---|
| **Title** | Compliance — SCOPE |
| **Document ID** | AFRA-32-SCOPE |
| **Version** | 1.0.0 |
| **Purpose** | Define precisely what this directory covers and what it excludes. |
| **Scope** | Directory `32_Compliance` |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 2.4, 3, 5.2, 7.1, App B |
| **Owner** | Chief Compliance Officer |
| **Assurance** | Audit Branch |
| **Generated** | 2026-09-08 |

---

## Scope statement

Keep the programme lawful and licensed everywhere it operates, and prove it.

## Within scope

- Regulatory mapping by jurisdiction
- Licensing and permissions
- AML, CFT, KYC and sanctions
- Data protection compliance
- Regulatory reporting and inspection

## Explicitly out of scope

- Operating without required licence
- Sanctions-exposed activity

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

Articles 2.4, 3, 5.2, 7.1, App B bind all work in this directory.

## Related directories

**Upstream (this directory depends on):**

- [`00_Programme_Governance`](../00_Programme_Governance/README.md) — Programme Governance
- [`30_Policies`](../30_Policies/README.md) — Policies
- [`31_Legal`](../31_Legal/README.md) — Legal

**Downstream (depend on this directory):**

- [`07_Prospectus`](../07_Prospectus/README.md) — Prospectus
- [`12_Economic_Development`](../12_Economic_Development/README.md) — Economic Development
- [`16_Digital_Transformation`](../16_Digital_Transformation/README.md) — Digital Transformation
- [`25_Investor_Relations`](../25_Investor_Relations/README.md) — Investor Relations
- [`26_Country_Proposals`](../26_Country_Proposals/README.md) — Country Proposals
