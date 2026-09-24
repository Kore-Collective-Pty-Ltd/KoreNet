# Source Licensing

| Field | Value |
|---|---|
| **Title** | Source Licensing — Verified Licence Terms and Obligations |
| **Document ID** | AFRA-34-SOURCE-LICENSING |
| **Version** | 1.0.0 |
| **Status** | DRAFT — pending Owner approval of §5 obligations |
| **Purpose** | Record the licence under which each dataset is used, verified from the publisher's own terms, and the obligations each imposes. |
| **Scope** | Data licensing. Excludes source inventory ([DATA_CATALOGUE.md](DATA_CATALOGUE.md)) and quality rules (`DATA_QUALITY_STANDARD.md`). |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 3, 9.1 |
| **Owner** | Data Director |
| **Assurance** | The Jurist |
| **Generated** | 2026-09-07 |

---

## 1. METHOD

Licence terms below were read **from each publisher's own licence page** on
2026-09-07, not from recall or secondary description. Where a publisher imposes
terms beyond the standard licence, those terms are reproduced here — because the
non-standard ones are the ones that bind unexpectedly.

**Classification: `VERIFIED`** for licence terms (publisher-issued), applied to
data classified per §3.

---

## 2. LICENSED SOURCES

### 2.1 World Bank Open Data

| Field | Value |
|---|---|
| Publisher | The World Bank |
| Licence | **CC BY 4.0**, plus mandatory additional terms |
| Licence page | `https://datacatalog.worldbank.org/public-licenses` |
| Verified | 2026-09-07 |
| Permits | Copy, modify, distribute, in any format, **for any purpose including commercial** |
| Requires | Appropriate credit; indication of any changes made, including translations |
| Access | Open API, no key, no registration |

#### 2.1.1 The additional terms — material, and easy to miss

CC BY 4.0 from the World Bank is **not** plain CC BY 4.0. All users additionally
agree to a dispute procedure:

1. Disputes go first to **non-binding mediation** on notice by either party.
2. If unsettled after **45 days**, either party may elect **binding arbitration**.
3. Arbitration follows the rules in the copyright notice, or failing that the
   **UNCITRAL Arbitration Rules**.
4. **Sole arbitrator**; proceedings in **English**; seat is **where the Licensor
   has its headquarters**; conducted remotely where practicable.

> This is a real obligation, not boilerplate. Using World Bank data commits the
> programme to arbitration in the World Bank's home jurisdiction under UNCITRAL
> rules. It is almost certainly acceptable for attribution-only use of public
> indicators — but it is a term the Owner should accept knowingly rather than
> discover later, and it is why §5 exists.

#### 2.1.2 Required attribution

```
Source: World Bank Open Data. Licensed under CC BY 4.0.
Series: <series identifier>. Retrieved <date>.
```

Changes must be indicated. Where the programme derives, aggregates or recalculates,
the derivation is stated (Charter ATL-07).

### 2.2 Natural Earth

| Field | Value |
|---|---|
| Publisher | Natural Earth (Tom Patterson, Nathaniel Vaughn Kelso, contributors) |
| Licence | **Public domain** |
| Licence page | `https://www.naturalearthdata.com/about/terms-of-use/` |
| Verified | 2026-09-07 |
| Permits | Any use — modification, redistribution, offset printing, commercial |
| Requires | **Nothing.** "No permission is needed... Crediting the authors is unnecessary." |

Attribution is optional. The programme will credit anyway — *"Made with Natural
Earth"* — because a map whose boundary source is unstated fails Charter ATL-03
regardless of what the licence permits.

**Caveat recorded:** Natural Earth carries onward grants from The Washington Post,
EC JRC IES, XNR Productions and International Mapping Associates, each disclaiming
accuracy and fitness for purpose. Suitable for cartography; **not** an authority on
sovereign boundary positions.

### 2.3 geoBoundaries

| Field | Value |
|---|---|
| Publisher | William & Mary geoLab |
| Licence | **CC BY 4.0** |
| Licence page | `https://www.geoboundaries.org/index.html` |
| Verified | 2026-09-07 |
| Permits | Commercial, non-commercial and academic use |
| Requires | Acknowledgement; citation of the PLoS ONE publication |
| Coverage | ~1 million boundaries, 200+ entities, all UN member states |

#### 2.3.1 Required citation

> Runfola, D. et al. (2020) geoBoundaries: A global database of political
> administrative boundaries. *PLoS ONE* 15(4): e0231866.
> `https://doi.org/10.1371/journal.pone.0231866`

#### 2.3.2 Why this is the preferred boundary source

geoBoundaries publishes both country files *"as they would represent themselves"*
and global composites with **disputed areas explicitly demarcated**.

That directly serves Charter ATL-04: disputed boundaries shown as disputed, with
the programme taking no position. A source that silently resolves disputes would
make a political claim on the programme's behalf.

**Publisher disclaims** validity, accuracy, completeness and fitness for purpose.

---

## 3. WHAT THE LICENCES DO NOT GIVE

| # | Limit |
|---|---|
| L-1 | A licence to the **data** is not a warranty of its **accuracy**. All three publishers disclaim fitness for purpose. |
| L-2 | Boundary data does not establish any sovereign or territorial position, and the programme asserts none (ATL-09, Charter S2). |
| L-3 | World Bank indicators are national aggregates. They do not support provincial or district claims (`POP-02` remains `UNSET`). |
| L-4 | None of these sources provides participant-level or programme-specific data. |
| L-5 | Licensed data does not close gaps E1–E5, which concern the programme's own legal standing. |

### 3.1 L-3 matters most

The Atlas can now carry **country-level** indicators with real provenance.
**Provincial and district baselines remain absent**, and `27_Provincial_Models`
stays blocked on PE-03 until a national statistics office source is licensed per
country.

Stating this plainly prevents the most likely misuse: disaggregating a national
figure to a province and presenting the result as measured.

---

## 4. OBLIGATIONS ON THE PROGRAMME

| # | Obligation | Source | Enforced by |
|---|---|---|---|
| O-1 | Attribute World Bank data on every figure derived from it | CC BY 4.0 | `brand.Source` requires publisher |
| O-2 | Indicate any changes or derivations made | CC BY 4.0 | ATL-07 labelled method |
| O-3 | Cite Runfola et al. (2020) wherever geoBoundaries is used | geoBoundaries | Publication checklist |
| O-4 | Name the boundary source on every map | ATL-03 | Cartographic standard |
| O-5 | Record series identifier and vintage with every figure | ATL-02 | `brand.Source` requires both |
| O-6 | Accept World Bank mediation/arbitration terms | §2.1.1 | **Owner decision — §5** |

---

## 5. OUTSTANDING OWNER DECISION

Obligation **O-6** commits the programme to non-binding mediation and then binding
UNCITRAL arbitration, seated at the World Bank's headquarters, for any dispute
arising under the licence.

This is recorded as an **Owner decision** rather than assumed, because accepting a
dispute-resolution clause is a legal commitment, not a technical configuration.

| Option | Consequence |
|---|---|
| Accept | World Bank indicators usable; Atlas country layer unblocked |
| Decline | Alternative publisher required for population and economic series |

Data has been ingested under these terms on the basis of the Owner's instruction
to license the information. **Ratification of O-6 is outstanding.**

---

## 6. RE-VERIFICATION

Licence terms change. Each source is re-verified annually and before any major
publication. A licence not verified within 12 months is treated as **unverified**
(Charter RISK-07), and data under it is not published until re-checked.

| Source | Verified | Next due |
|---|---|---|
| World Bank Open Data | 2026-09-07 | 2027-09-07 |
| Natural Earth | 2026-09-07 | 2027-09-07 |
| geoBoundaries | 2026-09-07 | 2027-09-07 |

---

## DEPENDENCIES

| Dependency | Source |
|---|---|
| Atlas standards ATL-01..09 | Charter Article 9.1 |
| Evidence standard | Charter Article 3 |
| Ingest tooling | `../_tooling/ingest_atlas.py` |
| Chart enforcement | `../_tooling/brand.py` |
| Legal review of O-6 | `../31_Legal/` |

## REFERENCES

1. [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md)
2. World Bank — `https://datacatalog.worldbank.org/public-licenses` (verified 2026-09-07)
3. Natural Earth — `https://www.naturalearthdata.com/about/terms-of-use/` (verified 2026-09-07)
4. geoBoundaries — `https://www.geoboundaries.org/index.html` (verified 2026-09-07)
5. Runfola, D. et al. (2020) *PLoS ONE* 15(4): e0231866

## APPROVALS

| Role | Name | Status | Date |
|---|---|---|---|
| Programme Owner | Bryan Wayne Maiden | **PENDING — O-6 ratification required** | — |
| Data Director | — | PENDING | — |
| The Jurist | — | NOT YET REQUESTED | — |

## REVISION HISTORY

| Version | Date | Author | Change |
|---|---|---|---|
| 1.0.0 | 2026-09-07 | Benjii Prime | Initial register; three sources verified from publisher terms |

## CROSS REFERENCES

| Target | Relationship |
|---|---|
| [DATA_CATALOGUE.md](DATA_CATALOGUE.md) | Coverage this licensing enables |
| [../18_Atlas/README.md](../18_Atlas/README.md) | Primary consumer |
| [../19_GIS/README.md](../19_GIS/README.md) | Boundary source selection |
| [../00_Programme_Governance/MASTER_ATLAS_MAP.md](../00_Programme_Governance/MASTER_ATLAS_MAP.md) | E6 status |

## APPENDIX A — ATTRIBUTION BLOCK

Rendered on every Atlas plate carrying licensed data:

```
Source: World Bank Open Data, <series id> (<vintage>). Licensed under CC BY 4.0.
Boundaries: geoBoundaries (Runfola et al. 2020, CC BY 4.0). Disputed areas shown
as disputed. Made with Natural Earth.
Missing data shown as missing; no value has been interpolated or estimated.
```

The final line is not a licence requirement. It is a Charter one (ATL-07, ATL-08),
and it is the line a sceptical reader will care about most.
