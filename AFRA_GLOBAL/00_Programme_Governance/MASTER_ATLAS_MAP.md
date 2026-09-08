# Master Atlas Map

| Field | Value |
|---|---|
| **Title** | Master Atlas Map |
| **Document ID** | AFRA-00-MASTER-ATLAS-MAP |
| **Version** | 1.0.0 |
| **Status** | GENERATED — reflects the tree at generation time |
| **Purpose** | Geographic and statistical coverage, and its honest limits. |
| **Scope** | All 36 programme directories |
| **Inherits** | [Charter of Assumptions](CHARTER_OF_ASSUMPTIONS.md) |
| **Owner** | Data Director |
| **Generated** | 2026-09-08 |
| **Generator** | `_tooling/generate_masters.py` |

> Generated from the domain table and the state of the tree on disk.
> Hand-edits are overwritten. To change it, change the source and re-run.

---

## Directories

| Dir | Title | Role |
|---|---|---|
| [`18`](../18_Atlas/README.md) | Atlas | Hold the programme's geographic and statistical picture of the world - sourced, licensed, and honest about what is missing. |
| [`19`](../19_GIS/README.md) | Geographic Information Systems | Provide the spatial data infrastructure, projections and cartographic standards the Atlas and delivery domains depend on. |
| [`34`](../34_Data/README.md) | Data | Govern the programme's data - its sources, licences, quality, protection and lineage. |

## Atlas deliverables

| Atlas | Status |
|---|---|
| `GLOBAL_ATLAS.md` | Drafted |
| `AFRICA_ATLAS.md` | Drafted |
| `ASIA_ATLAS.md` | Drafted |
| `EUROPE_ATLAS.md` | Drafted |
| `AMERICAS_ATLAS.md` | Drafted |
| `OCEANIA_ATLAS.md` | Drafted |
| `MIDDLE_EAST_ATLAS.md` | Drafted |
| `ATLAS_DATA_STANDARD.md` | Not started |
| `SOURCE_LICENCE_REGISTER.md` | Not started |

## Binding data constraint

Gap **E6** is open: no population, economic or development dataset has been
licensed and ingested.

Until it closes, atlas indicators **cannot be populated**. Charter ATL-02 requires
every figure to cite publisher, series and vintage; Article 3.1 forbids supplying
figures from recall. Structure, standards and the source-licence register can be
built now — the numbers cannot.

## Standards

| ID | Standard |
|---|---|
| ATL-02 | Every figure cites publisher, series identifier and vintage |
| ATL-03 | One declared authoritative boundary source, named on every map |
| ATL-04 | Disputed boundaries shown as disputed; no position taken |
| ATL-06 | WGS 84 (EPSG:4326) unless a national grid is declared |
| ATL-07 | No interpolation across countries without a labelled method |
| ATL-08 | Missing data shown as missing, never rendered as zero |
| ATL-09 | No map implies programme jurisdiction over territory |

ATL-04 and ATL-08 are the two that matter most. Silently resolving a disputed
border makes a political claim the programme has no standing to make; rendering
missing data as zero produces confident, false maps.

## APPROVALS

| Role | Name | Status | Date |
|---|---|---|---|
| Programme Owner | Bryan Wayne Maiden | PENDING | — |
| Audit Branch | — | NOT YET CONSTITUTED | — |

## REVISION HISTORY

| Version | Date | Author | Change |
|---|---|---|---|
| 1.0.0 | 2026-09-08 | Benjii Prime (generated) | Regenerated from tree state |

## CROSS REFERENCES

| Target | Relationship |
|---|---|
| [Charter of Assumptions](CHARTER_OF_ASSUMPTIONS.md) | Superior instrument |
| [MASTER_INDEX.md](MASTER_INDEX.md) | Directory index |
| [MASTER_DOCUMENT_REGISTER.md](MASTER_DOCUMENT_REGISTER.md) | Document-level register |
