# AFRA FOUNDATION DOCUMENT

| Field | Value |
|---|---|
| **Title** | AFRA — Foundation Document |
| **Document ID** | AFRA-01-AFRA_FOUNDATION_DOCUMENT |
| **Version** | 1.0.0 |
| **Status** | DRAFT |
| **Purpose** | Record AFRA's charter, mandate and institutional position exactly as evidenced, and resolve the divergence between that mandate and the AFRA Global programme's scope. |
| **Scope** | AFRA as an institution, and its relationship to AFRA Global. |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 1.2, 2.4, 3 |
| **Owner** | Programme Owner |
| **Assurance** | The Jurist |
| **Date** | 2026-09-07 |

---

## 1. AFRA AS RECORDED

**AFRA** is the **African Financial Regulatory Authority**.

| Field | Value | Classification |
|---|---|---|
| Charter reference | `AFRA-CHARTER-001` | `INTERNAL` |
| Charter date | 11 June 2026 | `INTERNAL` |
| Name revision | 7 July 2026 | `INTERNAL` |
| Entity type | Financial regulatory authority | `INTERNAL` |
| Jurisdiction | Pan-African | `INTERNAL` |
| Parent | United African Kingdom | `INTERNAL` |
| Sister institution | African Central Bank | `INTERNAL` |
| Public surface | `afra.korenet.cloud` | `VERIFIED` — service exists in this repository |

**Naming.** The 7 July 2026 revision supersedes the earlier *"African Resource
Authority"* naming, which still appears in the 11 June UAK charter. Where the two
disagree, **7 July governs**.

**Evidence basis.** [`AFRA.Module/wwwroot/about.html`](../../AFRA.Module/wwwroot/about.html);
the [`AFRA.Module`](../../AFRA.Module/) service.

---

## 2. THE RECORDED MANDATE

AFRA's charter records six areas of responsibility:

| # | Area | As recorded |
|---|---|---|
| 01 | Financial regulation | Maintain a clear public reference for recorded authority and mandate |
| 02 | Market supervision | Support transparent supervisory records and accountable review |
| 03 | Institution licensing | Index licence and accreditation records with their evidence status |
| 04 | Prudential oversight | Frame oversight around stated standards and traceable source records |
| 05 | Conduct supervision | Present institutional obligations and public-facing governance clearly |
| 06 | Compliance enforcement | Separate verified evidence, internal records, and unresolved claims |

Read carefully, the recorded mandate is notable for what it emphasises:
**records, evidence status, traceability, and the separation of verified evidence
from unresolved claims.** AFRA's own charter is already written in the evidence
register that Charter Article 3 generalises across the programme.

---

## 3. THE INSTITUTIONAL CHAIN

```mermaid
flowchart TD
    A["KoreNation + Kore Society Sovereign DAO Cooperative<br/><i>platform and constitutional governance</i>"]
    B["United African Kingdom<br/><i>sovereign institution</i>"]
    C["AFRA<br/><i>financial regulation</i>"]
    D["African Central Bank<br/><i>monetary policy, issuance, reserves</i>"]
    A --> B
    B --> C
    B --> D
```

The **African Central Bank** is AFRA's sister institution, recorded as
responsible for monetary policy, currency issuance, banking regulation, reserve
management and lender-of-last-resort functions under the UAK.

AFRA and the ACB are **peers**, not superior and subordinate. Neither directs the
other.

---

## 4. THE MANDATE DIVERGENCE — AND ITS RESOLUTION

This is the substantive issue this document exists to settle.

### 4.1 The problem

AFRA's recorded charter is a **financial regulatory** mandate — supervising,
licensing and enforcing against financial institutions.

The AFRA Global programme is a **development and prosperity** programme —
holding an endowment and disbursing benefits into health, education, housing,
food security and income support.

These are different functions. A body that both supervises financial institutions
and disburses funds to them, or that regulates a sector in which it is itself an
economic actor, holds a structural conflict of interest. In most jurisdictions
this arrangement is a governance defect regardless of how well-intentioned the
parties are.

### 4.2 The resolution

**The two functions are separated.** AFRA Global operates under the joint AFRA
and KoreNation identity, applying the KoreNation brand system, but the regulatory
and development functions are constituted, governed and staffed separately.

| | AFRA (regulatory) | AFRA Global (development) |
|---|---|---|
| Function | Regulation, supervision, licensing, enforcement | Endowment, disbursement, service delivery |
| Charter | `AFRA-CHARTER-001` | [FOUNDERS_CHARTER.md](FOUNDERS_CHARTER.md) |
| Governs | Financial institutions within its jurisdiction | Its own programme delivery |
| May disburse benefits | **No** | Yes |
| May supervise institutions | Yes | **No** |
| Shared | Identity and brand only | Identity and brand only |

**Binding rules.** Charter `L2` applies:

1. No document may present the regulator and the disburser as one body.
2. AFRA Global may not exercise, or appear to exercise, supervisory authority
   over any party.
3. AFRA may not disburse programme benefits.
4. Where AFRA Global engages with an entity AFRA supervises, the relationship is
   disclosed and the AFRA-side decision is taken by parties with no AFRA Global
   role.

### 4.3 Why this is recorded rather than smoothed over

The simplest path would have been to describe AFRA Global as an extension of
AFRA's mandate and move on. That would have created a document set in which a
regulator disburses funds to its own regulated population, and the conflict would
have surfaced later — most likely at the point where it caused damage.

Recording the divergence costs a section of text now. Not recording it costs the
programme's credibility later.

---

## 5. WHAT AFRA'S STATUS IS — AND IS NOT

| Claim | Position |
|---|---|
| AFRA has a recorded charter | **Yes** — `AFRA-CHARTER-001`, `INTERNAL` |
| AFRA has a public service surface | **Yes** — `VERIFIED`, in this repository |
| AFRA is recognised by any state as a regulator | **Not evidenced** — gap E1 |
| AFRA supervises any actual institution today | **Not evidenced** |
| AFRA has issued any licence | **Not evidenced** |
| AFRA has enforcement powers recognised in law | **Not evidenced** |

Under Charter `L1`, claimed status is not recognised status. AFRA Global may
describe AFRA's charter and mandate as recorded. It may **not** assert that AFRA
holds regulatory authority over any third party as an accomplished fact.

Charter Appendix B item 1 and item 9 apply directly.

---

## 6. AFRA'S CONTRIBUTION TO THE PROGRAMME

What AFRA genuinely contributes to AFRA Global, on the evidence available:

1. **An evidence discipline.** AFRA's recorded mandate already distinguishes
   verified evidence, internal records and unresolved claims. That distinction is
   the origin of Charter Article 3.3.
2. **A public directory pattern.** The existing AFRA service indexes records with
   their evidence status — the model AFRA Global's transparency reporting follows.
3. **Institutional identity.** Under the UAK and KoreNation chain.
4. **A domain of expertise.** Financial regulation knowledge informs the
   programme's compliance posture in [`32_Compliance`](../32_Compliance/README.md).

What it does not contribute: authority, recognition, licensing capacity, or any
power the programme could not otherwise hold.

---

## 7. DEPENDENCIES

| Dependency | Status |
|---|---|
| `AFRA-CHARTER-001` original instrument | Not held in full — summary only |
| UAK charter (11 Jun 2026) | Not held in full — summary only |
| Gap E1 (UAK recognition) | Open |
| [`31_Legal`](../31_Legal/README.md) entity register | Not established |

## 8. REFERENCES

| Reference | Type |
|---|---|
| [`AFRA.Module/wwwroot/about.html`](../../AFRA.Module/wwwroot/about.html) | Primary source for §1, §2, §3 |
| [`AFRA.Module`](../../AFRA.Module/) | Service evidencing the public surface |
| Charter of Assumptions, Article 1.2 | Canonical AFRA definition |
| Charter of Assumptions, Article 2.4 `L1`, `L2` | Source of §4, §5 |

## 9. APPROVALS

| Role | Status |
|---|---|
| Programme Owner | PENDING |
| The Jurist | NOT REQUESTED — §4 requires legal review |
| AFRA (institution) | NOT CONSULTED |

## 10. REVISION HISTORY

| Version | Date | Author | Change |
|---|---|---|---|
| 1.0.0 | 2026-09-07 | Benjii Prime | Initial draft. Mandate divergence recorded and resolved by functional separation per Charter `L2`. |

## 11. CROSS REFERENCES

| Document | Relationship |
|---|---|
| [FOUNDERS_CHARTER.md](FOUNDERS_CHARTER.md) | Constitutes AFRA Global |
| [KORENATION_MANIFESTO.md](KORENATION_MANIFESTO.md) | Identity and brand authority |
| [UNITED_AFRICAN_KINGDOM_ROLE.md](UNITED_AFRICAN_KINGDOM_ROLE.md) | Parent institution |
| [`32_Compliance`](../32_Compliance/README.md) | Inherits §4.2 separation rules |
| [`31_Legal`](../31_Legal/README.md) | Must close gap E1 |

---

## APPENDIX A — NAMING HISTORY

| Date | Name | Instrument | Status |
|---|---|---|---|
| 11 June 2026 | African Resource Authority | UAK charter | Superseded |
| 7 July 2026 | African Financial Regulatory Authority | AFRA charter revision | **Current** |

Documents citing the 11 June UAK charter will encounter the superseded name. The
7 July revision governs; the older name is not to be used.

## APPENDIX B — SEPARATION TEST

Before any AFRA Global document is published, it is checked against these:

1. Does it present AFRA Global as exercising regulatory authority? → Defect.
2. Does it present AFRA as disbursing programme benefits? → Defect.
3. Does it merge the two bodies into one actor? → Defect.
4. Does it assert AFRA holds recognised regulatory power over a third party? → Defect.
5. Does it disclose the relationship where AFRA Global engages an AFRA-supervised entity? → Required.
