# Extended Source Register

| Field | Value |
|---|---|
| **Title** | Extended Source Register — Verified Availability and Licence Position |
| **Document ID** | AFRA-34-EXTENDED-SOURCE-REGISTER |
| **Version** | 1.0.0 |
| **Status** | DRAFT — pending Owner approval; several items require a decision |
| **Purpose** | Record which requested data sources are actually reachable, on what terms, and which are not — established by direct testing, not assumption. |
| **Scope** | Sources requested beyond the initial three. Excludes ingested series ([DATA_CATALOGUE.md](DATA_CATALOGUE.md)) and core licence terms ([SOURCE_LICENSING.md](SOURCE_LICENSING.md)). |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 3, 9.1, 9.2 |
| **Owner** | Data Director |
| **Assurance** | The Jurist |
| **Generated** | 2026-09-07 |

---

## 1. METHOD

Every endpoint below was **called directly** on 2026-09-07 and its HTTP status
recorded. Where a source returned data, a sample was parsed to confirm the payload
is real rather than an error page returning 200.

A page-fetch failure alone was **not** treated as evidence a source is gone — a
JavaScript-heavy site can fail extraction while being perfectly healthy. Direct
status codes distinguish the two, and that distinction changed the conclusion for
USAID.

**Classification: `VERIFIED`** — direct observation.

---

## 2. AVAILABILITY — TESTED

| Source | Endpoint tested | Result |
|---|---|---|
| **DHS Program** (USAID-funded) | `api.dhsprogram.com/rest/dhs/countries` | **HTTP 200**, real data |
| **PEPFAR** | `data.pepfar.gov/datasets` | **HTTP 200** |
| **WHO GHO** | `ghoapi.azureedge.net/api` | **HTTP 200**, real data |
| **UN SDG** | `unstats.un.org/sdgapi/v1/sdg/Goal/List` | **HTTP 200**, 17 goals |
| **UN World Population Prospects** | `population.un.org/dataportalapi/api/v1` | **HTTP 200**, real data |
| **Stats SA** | `statssa.gov.za` | **HTTP 200** |
| **IEC South Africa** | `results.elections.org.za` | **HTTP 200** |
| **IFRC GO** | `goadmin.ifrc.org/api/v2/country` | **HTTP 200**, 281 countries |
| **ICRC** | `icrc.org` | **HTTP 200** |
| **Gift of the Givers** | `giftofthegivers.org` | **HTTP 200** |
| **Gates Foundation** | `gatesfoundation.org` | **HTTP 200** |
| **African Union** | `au.int` | **HTTP 200** |
| **Pan-African Parliament** | `pap.au.int` | **HTTP 200** |
| **UNECA** | `uneca.org` | **HTTP 200** |
| **USAID open data portal** | `data.usaid.gov` | **UNREACHABLE — no DNS record** |
| **USAID main site** | `usaid.gov` | **HTTP 403** |
| **ForeignAssistance.gov** | `foreignassistance.gov` | **UNREACHABLE — SSL failure** |
| **AU STATAFRIC** | `au.int/en/statafric` | **HTTP 404** |
| **AfDB Data Portal** | `dataportal.opendataforafrica.org` | **HTTP 403** |
| **IATI Datastore** | `api.iatistandard.org` | **HTTP 401 — API key required** |
| **IATI Registry** | `iatiregistry.org` | **HTTP 404** |

---

## 3. USAID — THE MATERIAL FINDING

> **USAID's own open data portal no longer resolves.** `data.usaid.gov` has no DNS
> record. `usaid.gov` returns 403. `foreignassistance.gov` fails TLS.

This was tested three ways before being recorded, because "the site didn't load"
is a weak basis for a conclusion this consequential.

### 3.1 What survives, and it is the part that matters

The **DHS Program** — the Demographic and Health Surveys programme USAID funds —
is **live and its API works**. For a development programme this is by some margin
the more valuable asset: DHS provides household-level survey data including
household size, health, education and nutrition, disaggregated **below national
level**.

That is precisely the gap `POP-04` (household size) and `PE-03` (provincial
baselines) sit in.

### 3.2 Consequence

| Requested | Position |
|---|---|
| USAID open data portal | **Not available.** Do not cite; do not plan around it. |
| USAID as a data source generally | Route through DHS Program instead |
| ForeignAssistance.gov | Not currently reachable; re-test before relying on it |

No document may state that the programme draws on USAID data. It may state that
it draws on **DHS Program** data, which is true and checkable.

---

## 4. LICENCE POSITION BY SOURCE

### 4.1 PEPFAR — CC0 1.0, verified

Public domain dedication under **CC0 1.0 Universal**, licence-free per US Code
Title 17 §105. Copy, modify, distribute, commercial use — all without permission.
Citation appreciated but not required.

**Two caveats the publisher states explicitly**, and both must travel with any use:

1. PEPFAR data **do not represent national HIV programme results**. They cover
   only PEPFAR-funded partners. Presenting them as country totals would misstate
   them by construction.
2. Following the transition of global health programmes to the Department of
   State, **earlier FY25 quarters had reporting and implementation challenges that
   limit interpretability**. Q4 has greater confidence than Q1–Q3.

A programme citing PEPFAR numbers as national coverage would be wrong on the
publisher's own terms.

### 4.2 WHO and UN — licences NOW VERIFIED, and both are restrictive

These were previously recorded as `UNSET`. Their terms have now been read from the
publishers' own pages (2026-09-08), and **neither is the permissive open licence
that "UN data" and "WHO data" are commonly assumed to be.**

#### 4.2.1 WHO — CC BY-NC-SA 3.0 IGO

Source: `who.int/about/policies/publishing/copyright`, verified 2026-09-08.

| Term | Effect |
|---|---|
| Licence | **CC BY-NC-SA 3.0 IGO** |
| **NonCommercial** | Free use for **non-commercial purposes only**. Commercial use **requires written permission** via WHO's permissions form. |
| **ShareAlike** | Adaptations and translations must be licensed under the same or similar terms — **copyleft**. |
| No endorsement | *"WHO publications cannot be used to promote or endorse products, services or any specific organization."* |
| WHO logo | **Cannot be used without written authorization.** |
| Warranty | None. WHO not liable for damages arising from use. |
| ICD/ICF/ICHI classifications | Separate licence — CC BY-ND 3.0 IGO, no adaptation of codes permitted |

**Three consequences for this programme:**

1. **The NonCommercial clause is a live question.** AFRA Global has an endowment,
   a prospectus and funder relationships. Whether its use of WHO data counts as
   "in the context of a commercial activity" is a judgement for counsel, not for
   this register. Until answered, WHO data must not appear in any funder-facing
   or promotional document.
2. **The no-endorsement clause bites directly.** Using WHO figures in a prospectus
   or launch deck could be read as using WHO material to promote the programme —
   which the licence forbids outright.
3. **ShareAlike is copyleft**, exactly as with Wikipedia (§4.4). An adaptation of
   WHO material forces the derivative under the same terms.

#### 4.2.2 UN — website terms are restrictive; per-portal terms must be checked

Source: `un.org/en/about-us/terms-of-use`, verified 2026-09-08. The operative text:

> The United Nations grants permission to Users to visit the Site and to download
> and copy the information, documents and materials from the Site for the User's
> **personal, non-commercial use, without any right to resell or redistribute
> them or to compile or create derivative works therefrom**.

| Restriction | Effect |
|---|---|
| Personal use only | Institutional publication not covered |
| Non-commercial | Same exposure as WHO |
| **No redistribution** | Republishing UN figures in an Atlas is not covered |
| **No derivative works** | Charts derived from UN data are not covered |

> **On its face this prohibits the intended Atlas use.** A published atlas that
> reproduces UN figures is redistribution and a derivative work.

**Important qualification, recorded to avoid over-reading.** These are the terms
of the **un.org website**. The **UN SDG API** (`unstats.un.org`) and **World
Population Prospects data portal** (`population.un.org`) are separate services and
may carry their own, more permissive data licences — many UN statistical products
do. Those specific terms have **not** yet been read.

**Position:** UN data is **not usable** until the terms of the specific data
portal are verified. The general website terms do not permit it, and assuming a
portal is more permissive without checking is precisely the error this register
exists to prevent.

#### 4.2.3 Sources still `UNSET`

| Source | Availability | Licence | Usable |
|---|---|---|---|
| Stats SA | `VERIFIED` | **`UNSET`** — terms page not located (404 on guessed path) | **No** |
| IEC South Africa | `VERIFIED` | **`UNSET`** — 404 on guessed path | **No** |
| IFRC GO / ICRC | `VERIFIED` | **`UNSET`** | **No** |
| African Union / PAP | `VERIFIED` | **`UNSET`** | **No** |
| Gift of the Givers | `VERIFIED` | **`UNSET`** | **No** |
| Gates Foundation | `VERIFIED` | **`UNSET`** | **No** |
| DHS Program | `VERIFIED` | **`UNSET`** — registration required | **No** |
| BIS, SARS, SARB, Fed, ECB, BoE, PBoC, NBS, SAFE | `VERIFIED` | **`UNSET`** | **No** |

Charter ATL-01 requires every dataset to be licensed **for the use made of it**.
`brand.Source` refuses a missing `licence` field, so none of these can reach a
plate even by accident.

### 4.3 DHS Program requires registration

DHS data access requires a registered account and an approved data request stating
the research purpose. It is **not** an open download, and the terms restrict
redistribution. This is a procurement step, not a technical one.

### 4.4 Wikipedia — CC BY-SA 4.0, and the ShareAlike problem

| Field | Value |
|---|---|
| Endpoints tested | REST, MediaWiki API, Wikidata API, Wikidata SPARQL — **all HTTP 200** |
| Licence | **CC BY-SA 4.0** — read from the MediaWiki API's own `rightsinfo` response |
| Wikidata | **CC0 1.0** — different licence, no ShareAlike |

> **ShareAlike is copyleft, and it travels.** Any work incorporating CC BY-SA text
> must itself be licensed CC BY-SA 4.0. If AFRA Global documents include Wikipedia
> prose, **those documents inherit the obligation** — the programme would be
> required to release them under CC BY-SA, including for commercial reuse by
> anyone.

That is a decision about the programme's own licensing posture, not a data
sourcing detail. It is the reason CC BY-SA cannot be treated as interchangeable
with the CC BY and CC0 sources elsewhere in this register.

| Use | Position |
|---|---|
| Quoting Wikipedia text in a programme document | **Triggers ShareAlike** — Owner decision required |
| Using Wikipedia to *find* primary sources | **Permitted** — no licence implication |
| Citing Wikipedia as evidence for a claim | **Prohibited** — see below |
| Using **Wikidata** (CC0) | Permitted, attribution optional |

#### 4.4.1 Wikipedia cannot be a `VERIFIED` source

Wikipedia is a **tertiary** source. It summarises other publications and is
editable by anyone. Under Charter Article 3.3 it does not meet the standard for
`VERIFIED`, which requires an artefact issued by an independent party responsible
for the underlying fact.

Its legitimate role in this programme is **navigational**: use it to locate the
primary source, then cite the primary source. A figure whose provenance chain ends
at Wikipedia has not been verified, however plausible it is.

**Wikidata is treated the same way for facts**, despite its more permissive
licence — CC0 governs *reuse rights*, not *reliability*.

---

## 4A. FINANCIAL, TAX, TRADE AND MAPPING SOURCES

Tested 2026-09-07.

| Source | Endpoint | Result | Position |
|---|---|---|---|
| **BIS statistics** | `stats.bis.org/api/v1/dataflow/BIS` | **HTTP 200**, SDMX | Reachable; licence `UNSET` |
| **SARS** | `sars.gov.za` + tax statistics | **HTTP 200** | Reports, not an API; licence `UNSET` |
| **SARB** | `resbank.co.za` | **HTTP 200** | Site live; **API path not yet identified** (guessed path 404) |
| **WTO** | `api.wto.org/timeseries/v1` | **HTTP 401** | **API key required** |
| **FRED (US Federal Reserve)** | `api.stlouisfed.org/fred` | **HTTP 400** | **API key required** — 400 is a missing-key error, not unavailability |
| **Fed Data Download** | `federalreserve.gov/datadownload` | **HTTP 200** | Reachable; licence `UNSET` |
| **IMF** | `imf.org/en/Data`, SDMX service | **HTTP 403 / unreachable** | Blocked or moved — needs investigation |
| **BRICS** | `infobrics.org` | **HTTP 200** | Informational; not a statistical publisher |
| **New Development Bank** | `ndb.int` | **HTTP 200** | Institutional site; no open data API found |
| **Google Maps Platform** | `developers.google.com/maps` | **HTTP 200** | **See §4C — not usable for the Atlas** |

### 4A.1 Distinguishing "needs a key" from "gone"

FRED returned **400** and WTO returned **401**. Neither is unavailability — both are
authentication errors from healthy services. IMF's **403** is different again and
may be geo-blocking, agent-blocking, or a moved endpoint.

Recording the status code rather than a verdict matters: "IMF unavailable" and
"IMF returned 403 to an unauthenticated automated request" support very different
next actions.

---

## 4B. CENTRAL BANKS, STANDARDS BODIES AND COURTS

Tested 2026-09-07.

| Source | Result | Position |
|---|---|---|
| **ECB Data Portal / SDMX API** | **HTTP 200, real data** | **Working** — see §4B.1 |
| **ICC** (International Criminal Court) | HTTP 200 | Legal reference, not a data source |
| **ICJ** (International Court of Justice) | HTTP 200 | Legal reference — see §4B.3 |
| **ICC Legal Tools Database** | HTTP 200 | Legal reference |
| **WEF** (World Economic Forum) | **HTTP 403** | Blocked to automated request |
| **ISO** (all pages tested) | **HTTP 403** | Blocked — see §4B.2 |
| **CCB** | **NOT TESTED** | **Ambiguous — see §4B.4** |

### 4B.1 ECB — verified working

`data-api.ecb.europa.eu` returns valid SDMX-JSON. Confirmed with a live daily FX
observation:

| Field | Value |
|---|---|
| Series | `EXR/D.ZAR.EUR.SP00.A` |
| Period | 2026-09-07 |
| EUR/ZAR | 18.5856 |

> **A correction worth recording.** My first two attempts reported this endpoint as
> failing. The endpoint was fine — my parser was wrong. The response was always
> 3,101 bytes of valid JSON; the PowerShell object traversal was at fault, and
> Python parsed it without difficulty on the first try.
>
> Had I stopped at the second attempt, this register would state that the ECB API
> does not work. **A tooling failure and a source failure look identical from the
> outside**, and only inspecting the raw payload distinguishes them.

This gives the programme a genuine daily FX source, which is directly relevant to
Charter `CUR-03` (FX rates must cite source, rate type and timestamp).

### 4B.2 ISO — the standards the Charter mandates are sold, not free

Every ISO endpoint tested returned **403**. The block prevents verification, so
nothing is asserted about their current terms.

What matters regardless: **ISO standards are copyrighted works sold by ISO and its
national member bodies.** The Charter mandates ISO 3166 (countries), ISO 4217
(currencies) and ISO 8601 (dates) throughout — `DOC-03`, `CUR-01`, `ATL-05`.

| Item | Position |
|---|---|
| Using ISO **codes** as identifiers (`ZAF`, `ZAR`, `2026-09-07`) | Codes are facts; using them is normal practice |
| Redistributing an ISO **code list** as a dataset | May require a licence from ISO |
| Reproducing ISO **standard text** | **Copyright-protected; requires purchase or licence** |
| Claiming conformance to an ISO standard | Requires holding and following the standard |

**Action recorded:** confirm the licence position before publishing any ISO code
list as programme data, and do not claim conformance to a standard the programme
has not obtained. Free code-list sources exist and should be used instead of
scraping ISO.

### 4B.3 ICC and ICJ — jurisdictional, not statistical

Both are reachable, and both matter to this programme — but as **jurisdictions,
not data sources**.

[JUDICIAL_FRAMEWORK.md](../05_Constitution/JUDICIAL_FRAMEWORK.md) §1 states the
programme's Panel is **not a court** and cannot displace one. §3.2 requires it to
refuse any matter before, or properly before, another forum. The ICC and ICJ are
exactly such forums.

| Rule | Effect |
|---|---|
| The programme claims no international judicial authority | Charter S2 |
| The Panel refuses matters within ICC or ICJ jurisdiction | JUDICIAL K1, K2 |
| No programme document may imply standing before either court | Charter Appendix B |

Their case databases are useful **legal reference material** for `31_Legal`. They
are not a source of programme statistics, and nothing here should be read as
suggesting the programme has any standing before either.

### 4B.4 CCB — People's Bank of China

Owner confirmed CCB denotes the **Chinese central bank**. Tested 2026-09-07:

| Endpoint | Result |
|---|---|
| PBoC (Chinese) `pbc.gov.cn` | **HTTP 200** |
| PBoC English | **HTTP 200** |
| PBoC statistics sub-page | HTTP 404 — path changed |
| China National Bureau of Statistics | **HTTP 200** |
| NBS English | **HTTP 200** |
| SAFE (State Administration of Foreign Exchange) | **HTTP 200** |

All reachable. **No machine-readable API endpoint identified** — these are
publication sites rather than data services, so ingest would mean parsing
published releases. Licence `UNSET` for all four.

### 4B.5 Bank of England — verified working, with real data

| Field | Value |
|---|---|
| Endpoint | `bankofengland.co.uk/boeapps/iadb` (Interactive Database) |
| Format | CSV over HTTP, no key required |
| Series tested | `IUDSOIA` — SONIA sterling overnight index average |
| Rows returned | 24 daily observations, Aug–Sep 2026 |
| Latest | **3.7301% on 3 Sep 2026** |

Alongside ECB, this gives the programme two verified central-bank rate sources.
ONS (`api.beta.ons.gov.uk`) also returned HTTP 200 and is a candidate for UK
statistical series.

### 4B.6 The same parsing trap, twice

The BoE CSV initially appeared to return nonsense — rows reading `68`, `65`, `10`.
Those are **byte values**, not data: PowerShell had handed back a byte array and
the split ran over individual bytes. Decoded properly in Python, the same 472-byte
response is a clean CSV with 24 observations.

This is the **second** time in this session a working endpoint looked broken
because of client-side parsing — the ECB SDMX response failed the same way twice
before being inspected properly.

> **Standing rule adopted:** an endpoint is not recorded as failing until its
> **raw payload** has been examined. A status code plus a parser error is not
> evidence about the source. Both times, the naive reading would have written a
> false "does not work" into this register.

---

---

## 4C. GOOGLE MAPS — REACHABLE, BUT PROHIBITED FOR THIS PURPOSE
Google Maps Platform is a **commercial, licensed service**, and its terms are the
constraint rather than its availability.

| Intended use | Position |
|---|---|
| Bulk extraction of boundary or place data | **Prohibited by the Maps ToS** |
| Caching or storing map content | **Restricted** — narrow, time-limited exceptions only |
| Building a derivative or competing map product | **Prohibited** |
| Printing map tiles into a coffee-table Atlas | **Prohibited without separate licensing** |
| Embedding an interactive map in a live web surface | **Permitted under licence, with a paid API key** |

> **The Atlas cannot be built on Google Maps.** Not because it is unreachable, but
> because extracting its data to produce a printed cartographic work is precisely
> what its licence forbids. This is why geoBoundaries (CC BY 4.0) and Natural Earth
> (public domain) were selected — they are licensed *for* that use.

Google Maps remains appropriate for an **interactive locator** on a website, under
a paid key, with attribution. That is a different product decision with a
recurring cost, and is recorded as such rather than assumed.

---

## 5. RED CROSS EMBLEM — LEGAL RESTRICTION

> This is a legal exposure, not a branding preference, and it is easy to walk into.

The **red cross, red crescent and red crystal emblems are protected under the
Geneva Conventions** and their Additional Protocols, and by national implementing
legislation. In South Africa this is given effect by the Implementation of the
Geneva Conventions Act.

| Rule | Effect |
|---|---|
| Use of the emblem is restricted to authorised bodies | The programme is not one |
| Unauthorised use is an **offence** in most jurisdictions | Not merely a trademark matter |
| Restriction covers imitations and confusingly similar designs | A red cross on white is not available as a design element |

**Binding on this programme:**

1. No AFRA Global document, plate, deck or asset may display the red cross, red
   crescent or red crystal emblem, or any imitation.
2. Citing IFRC or ICRC **data** is permissible if licensed. Displaying their
   **emblem** is a separate matter and is prohibited without authorisation.
3. Charter BR-04 already forbids third-party marks without written permission;
   this is stricter, because the emblem is protected by treaty rather than by
   trademark.

Recorded here because a designer laying out a humanitarian-partners page would
reach for that emblem without hesitation.

---

## 6. WHAT WOULD CLOSE THE REMAINING GAPS

| # | Action | Unblocks | Nature |
|---|---|---|---|
| 1 | Read and record WHO GHO terms | Health indicators | Verification |
| 2 | Read and record UN data terms | Population projections, SDG | Verification |
| 3 | Read and record Stats SA terms | **`POP-02` provincial SA data** | Verification |
| 4 | Register with DHS Program and obtain approval | **`POP-04` household size** | Procurement |
| 5 | Read and record IEC terms | Ward-level electoral data | Verification |
| 6 | Read and record IFRC GO terms | Humanitarian response data | Verification |
| 7 | Obtain an IATI API key | Aid flow data | Procurement |
| 8 | Confirm AfDB access (currently 403) | African economic data | Investigation |

Items 1–3 and 5–6 are reading exercises and could be done quickly. Item 4 is the
highest-value one, because DHS is what reaches below national level.

---

## 7. WHAT MAY BE SAID TODAY

| May say | May not say |
|---|---|
| These sources were tested and are reachable | That the programme uses them |
| PEPFAR data is CC0 and usable | That PEPFAR figures are national totals |
| DHS Program is the viable USAID-related route | That the programme draws on USAID data |
| Licences are being obtained | That data is licensed |

---

## DEPENDENCIES

| Dependency | Source |
|---|---|
| Atlas standards | Charter Article 9.1 |
| Brand restrictions | Charter Article 9.2, BR-04 |
| Core licences | [SOURCE_LICENSING.md](SOURCE_LICENSING.md) |
| Ingested data | [DATA_CATALOGUE.md](DATA_CATALOGUE.md) |
| Chart enforcement | `../_tooling/brand.py` |

## REFERENCES

1. [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md)
2. [SOURCE_LICENSING.md](SOURCE_LICENSING.md)
3. PEPFAR terms — `data.pepfar.gov` (verified 2026-09-07)
4. Direct endpoint testing, 2026-09-07

## APPROVALS

| Role | Name | Status | Date |
|---|---|---|---|
| Programme Owner | Bryan Wayne Maiden | PENDING | — |
| Data Director | — | PENDING | — |
| The Jurist | — | **REQUIRED for §5 emblem restriction** | — |

## REVISION HISTORY

| Version | Date | Author | Change |
|---|---|---|---|
| 1.0.0 | 2026-09-07 | Benjii Prime | Initial register; 21 endpoints tested, USAID portal found unreachable |

## CROSS REFERENCES

| Target | Relationship |
|---|---|
| [SOURCE_LICENSING.md](SOURCE_LICENSING.md) | Licensed sources |
| [DATA_CATALOGUE.md](DATA_CATALOGUE.md) | Coverage position |
| [../20_Brand/README.md](../20_Brand/README.md) | §5 emblem restriction |
| [../30_Policies/RISK_REGISTER.md](../30_Policies/RISK_REGISTER.md) | R-12 third-party marks |

## APPENDIX A — WHY REACHABILITY IS NOT PERMISSION

An HTTP 200 establishes that a server responded. It establishes nothing about:

- whether the data may be copied;
- whether it may be redistributed;
- whether commercial use is permitted;
- what attribution is required;
- whether onward licensing is restricted.

Treating availability as permission is the most common way an organisation ends
up publishing data it had no right to publish. Every source in §4.2 is therefore
recorded as `UNSET` on licence despite being fully reachable today.
