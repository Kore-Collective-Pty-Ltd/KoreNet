# White Paper Evidence Register

| Field | Value |
|---|---|
| **Title** | White Paper Evidence Register — Every Claim and Its Basis |
| **Document ID** | AFRA-03-WHITEPAPER-EVIDENCE-REGISTER |
| **Version** | 1.1.0 |
| **Status** | DRAFT — pending Owner approval |
| **Purpose** | Register every material claim the White Paper makes, with its source and classification, so a sceptical reader can check it line by line. |
| **Scope** | Claims in `AFRA_GLOBAL_WHITEPAPER.md`. Excludes peer review (`WHITEPAPER_PEER_REVIEW.md`). |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 3, 4, App B |
| **Owner** | Research Lead |
| **Assurance** | Audit Branch |
| **Generated** | 2026-09-07 |
| **Revised** | 2026-09-08 |

---

## 1. WHY THIS REGISTER EXISTS AND COMES FIRST

A white paper is the document most likely to be quoted back at the programme, by
funders, regulators and journalists. Every figure in it must survive being
checked by someone motivated to find it wrong.

This register constrains publication and records corrections as the manuscript
develops. Registration is not verification: a source must support the exact
proposition, scope, period and evidence class used in the manuscript.

**Rule:** a claim not in this register does not appear in the White Paper.

---

## 2. CLASSIFICATION KEY

| Label | Meaning | May be asserted as |
|---|---|---|
| `VERIFIED` | Independent third-party artefact cited | Fact |
| `INTERNAL` | Kore-issued record only | Our record, attributed |
| `ASSUMPTION` | Declared parameter, stated basis, review date | Modelling input |
| `UNSET` | Supporting source or approved parameter is not established for this use | No actual or model result; state the evidence need without asserting worldwide absence |
| `DISPUTED` | Sources conflict | The conflict itself |

---

## 3. REGISTERED CLAIMS

### 3.1 Institutional — Section 2 of the White Paper

| # | Claim | Source | Class |
|---|---|---|---|
| C-01 | AFRA has a recorded charter, `AFRA-CHARTER-001`, dated 11 Jun 2026 | `AFRA.Module/wwwroot/about.html` | `INTERNAL` |
| C-02 | A name revision dated 7 Jul 2026 supersedes the earlier "African Resource Authority" naming | Same | `INTERNAL` |
| C-03 | AFRA's recorded mandate covers six areas of financial regulation | Same | `INTERNAL` |
| C-04 | AFRA is recorded as subordinate to the United African Kingdom | Same | `INTERNAL` |
| C-05 | The African Central Bank is recorded as AFRA's sister institution | Same | `INTERNAL` |
| C-06 | KoreNation is recorded as the UAK's parent governance entity | Same | `INTERNAL` |
| C-07 | The Kore Society Sovereign DAO Cooperative is recorded as a constitutional authority | Same | `INTERNAL` |
| C-08 | The Charter records an AFRA service surface; this paper has not established live availability or legal authority | [Charter](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md), Article 1.2 | `INTERNAL` |
| C-09 | NOMFC is recorded as `#NotOnMyF!@kingContinent`, registered as The 4one7 Movement NPO | `kcsa_treasury_bank_verification_ledger.md`; `create_4one7_vault_and_uganda_transfer.py` | `INTERNAL` |
| C-10 | NOMFC's recorded jurisdiction is the Kingdom of the Philippine Islands | `kcsa_treasury_bank_verification_ledger.md` | `INTERNAL` |
| C-11 | Kore Collective Pty Ltd registration number is `2020/118214/07` | `branding/kore_collective_branding.py` | `INTERNAL` |

**No institutional claim in this register is independently `VERIFIED`.** The cited charters are Kore-issued.
The White Paper must attribute them as the programme's own records.

### 3.2 Technical — Sections 12 and 13

| # | Claim | Source | Class |
|---|---|---|---|
| C-12 | Repository governance documents an agent authority model and confirmation gate; runtime enforcement is not attested here | [Repository governance](../../AGENTS.md) | `INTERNAL` |
| C-13 | Repository governance requires refusal on failed, unreachable or unwired PNR preflight; requirement is not proof of deployment | [Repository governance](../../AGENTS.md), PNR Preflight Gate | `INTERNAL` |
| C-14 | Charter Article 1.5 records Benjii Prime's conditional arming role; this paper grants no authority | [Charter](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) | `INTERNAL` |
| C-15 | Charter Article 1.6 separates MASS observation from Prime's role | [Charter](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) | `INTERNAL` |
| C-16 | Historical estate-size figures are not reproduced as current actuals; no independent survey validation is supplied here | [Data Catalogue](../34_Data/DATA_CATALOGUE.md), section 2 | `INTERNAL`; quantitative claim withdrawn |
| C-17 | A selected-database name-pattern survey cannot establish estate-wide data absence; later catalogue sections record acquisition | [Data Catalogue](../34_Data/DATA_CATALOGUE.md), sections 1, 2, 4 and 4A | `DISPUTED`; blanket absence claim withdrawn |
| C-18 | The existence of a validator does not prove a successful current validation run or factual correctness | [Validator source](../_tooling/validate.py) | `INTERNAL`; estate-wide pass claim withdrawn |

### 3.3 Design — Sections 3 to 11

Claims about what the programme *will do* are design commitments, sourced to the
governing instruments. They are `INTERNAL` — they describe intent, not achievement.

| # | Claim | Source | Class |
|---|---|---|---|
| C-19 | Distributions are paid only from yield, never corpus | Charter UBI-01/02 (entrenched) | `INTERNAL` |
| C-20 | Corpus is permanent and may not be pledged or borrowed against | Charter CAP-01..04 (entrenched) | `INTERNAL` |
| C-21 | P3/P4 prohibit payment for benefits and recruitment-linked reward | Charter Article 5.1; amendment follows Article 10 | `INTERNAL` |
| C-22 | MEM-07 prohibits membership-linked securities, shares, dividend rights and tradable interests | Charter Article 6.5; no universal legal classification inferred | `INTERNAL` |
| C-23 | S5 requires adaptation or withdrawal where national law prevails | Charter Article 5.2; entrenchment follows Article 10 A5 | `INTERNAL` |
| C-24 | Country entry requires all eight CE gates, no waivers | Charter Article 7.1 | `INTERNAL` |
| C-25 | The Assembly holds eight binding powers (A1–A8) | `05_Constitution/REPRESENTATION_MODEL.md` | `INTERNAL` |
| C-26 | The Judicial Panel is not a court and must refuse eight matter classes | `05_Constitution/JUDICIAL_FRAMEWORK.md` | `INTERNAL` |

---

### 3.4 Expanded Argument and Source Crosswalk

PROPOSED is a presentation qualifier, not a sixth Charter classification. The
underlying class for design choices is ASSUMPTION. Their basis is the cited
internal programme design; review is before adoption and upon a material source,
service or Charter change. Any additional assumption requiring programme reliance
follows Charter Articles 4 and 10 first. No numerical parameter is set here.

| ID | Manuscript coverage and bounded proposition | Source and locator | Class and limitation |
|---|---|---|---|
| C-27 | Sections 2/19: risk mechanisms and conditional development theory | [Theory of Change](../02_Strategy/THEORY_OF_CHANGE.md), sections 1-5 | ASSUMPTION reasoning, not measured prevalence or efficacy |
| C-28 | Sections 20/21: separate development remit and accountable decision interfaces | [Delegated Authority Matrix](../09_Governance/DELEGATED_AUTHORITY_MATRIX.md), sections 1-7; Charter L1..L5/2.5 | INTERNAL constraints; ASSUMPTION procedures; no appointments or grants |
| C-29 | Section 22: corpus, yield, liquidity and commitment distinctions | [Model Governance](../08_Financial_Models/MODEL_GOVERNANCE.md), appendices A-D; Charter Articles 4/8 | INTERNAL constraints; ASSUMPTION symbolic analysis; no populated model |
| C-30 | Section 23: consolidation, allocation and elimination | [Global Model](../08_Financial_Models/GLOBAL_MODEL.md), appendices A-E | ASSUMPTION specification; no global financial position |
| C-31 | Sections 24-27: integrated service pathways | [Theory of Change](../02_Strategy/THEORY_OF_CHANGE.md), section 3; Charter Articles 5-8 | ASSUMPTION design; not clinical advice or measured outcomes |
| C-32 | Section 28: data, geography and publication evidence | [Data Catalogue](../34_Data/DATA_CATALOGUE.md), sections 1/4/4A; Charter Article 9.1 | INTERNAL catalogue account; DISPUTED historical absence; ASSUMPTION use controls |
| C-33 | Section 29: AI support and evidence architecture | [Operations Manual](../29_Operations/OPERATIONS_MANUAL.md), sections 2-7; Charter Articles 1.5/1.6/2.5 | INTERNAL authority boundaries; ASSUMPTION architecture; no deployment claim |
| C-34 | Section 30: operational ownership and continuity | [Operations Manual](../29_Operations/OPERATIONS_MANUAL.md), sections 3-7 | ASSUMPTION operating design, not completed exercises |
| C-35 | Section 31: cross-regional adaptation questions | [Country Eligibility Assessment](../26_Country_Proposals/COUNTRY_ELIGIBILITY_ASSESSMENT.md), appendices A-D; Global Model appendix A | ASSUMPTION conditional adaptation, not regional facts or country selection |
| C-36 | Section 32: staged adoption and implementation workstreams | [Strategic Options](../02_Strategy/STRATEGIC_OPTIONS.md), sections 1-5; Operations Manual section 3 | ASSUMPTION sequence, not approved calendar or delivery promise |
| C-37 | Section 33: evaluation and independent reconstruction | [Evaluation Standard](../33_Research/EVALUATION_STANDARD.md), sections 1/3-6; Theory of Change sections 4/5 | INTERNAL draft controls; ASSUMPTION method explanation, not empirical findings |
| C-38 | Section 34: dissent, alternatives and durable institutions | [Strategic Options](../02_Strategy/STRATEGIC_OPTIONS.md), sections 2-6; Charter Articles 5/8/10 | ASSUMPTION appraisal, no transferred authority or selected alternative |

Confidence is HIGH that the examined documents contain the attributed design
requirements, not that those requirements are implemented. Implementation and
effectiveness are NOT ASSESSED. No operational source records or causal study
were examined for this revision. Every chapter carries local source links.
New actuals or legal findings require precise additional record-level entries.

### 3.5 Source Discrepancies and Corrections

The Data Catalogue's early absence conclusion and later acquisition account are
not treated as interchangeable facts. Charter E6 remains an Owner/Data review
matter; this paper amends neither the Charter nor the catalogue. The Research
draft's baseline and enrolment absence statements are not adopted as current
actuals. Its general design hierarchy does not certify causal validity.

Zero adverse reports alone establish neither safety nor reporting failure.
Internal survey notes and governance requirements are not independent verification.
Neither a funding mechanism alone nor a membership label establishes a universal
legal classification. Missing review publication does not prove an unfavourable
review. These earlier overclaims are withdrawn, with source text outside this
directory preserved for its owners to review.

## 4. CLAIMS THE WHITE PAPER MAY NOT MAKE

Registered as **excluded**, so their absence is deliberate and reviewable.

| # | Excluded claim | Reason |
|---|---|---|
| X-01 | Any unsupported population, GDP or development figure | Partial acquisition recorded in the Data Catalogue does not validate a particular observation or authorise use; this revision publishes no such actuals |
| X-02 | Any target or achieved investment return | `INV-01` `UNSET`; Charter Art. 4.2 |
| X-03 | Any endowment, reserve or balance figure | `FUND-*` all `UNSET`; App B item 5 |
| X-04 | Any unsupported participant, cohort or coverage number | Reviewed evidence does not establish enrolment; it does not prove that enrolment is absent |
| X-05 | That the UAK or Kingdom of the Philippine Islands is a recognised sovereign | Gaps E1, E2 |
| X-06 | That NOMFC has confirmed capacity to contract | Gap E3 |
| X-07 | That the programme is licensed, regulated or supervised | App B item 1 |
| X-08 | That any bank, custodian, exchange or insurer holds programme assets | App B item 2; gap E4 |
| X-09 | That any government has recognised or partnered with the programme | App B item 3 |
| X-10 | That the programme has audited financial statements | App B item 4; gap E5 |
| X-11 | Any cost-effectiveness or value-for-money figure | No cost data; no outcomes |
| X-12 | Any causal claim about health, education or income outcomes | No evaluation; `33_Research` |

---

## 5. WHAT THIS LEAVES

The White Paper can argue **design, mechanism and governance** rigorously, because
those are evidenced by instruments that exist.

It cannot establish programme **scale, return or impact** from the evidence
examined here. Relevant evidence may exist outside this review. Statistical
acquisition may support validated contextual claims, but does not establish
programme activity or causal effects.

---

## 6. REGISTER RULES

1. A claim not registered here does not appear in the White Paper.
2. Classification is assigned before drafting, not after.
3. `INTERNAL` is never presented as `VERIFIED`, however formatted.
4. Excluded claims (§4) are re-tested each revision — several unblock when their
   gap closes.
5. Peer reviewers receive this register with the paper.

---

## DEPENDENCIES

| Dependency | Source |
|---|---|
| Evidence standard | Charter Article 3 |
| Prohibited assertions | Charter Appendix B |
| Parameter registers | Charter Article 4 |
| Data coverage | [../34_Data/DATA_CATALOGUE.md](../34_Data/DATA_CATALOGUE.md) |
| Entity evidence | [../31_Legal/ENTITY_REGISTER.md](../31_Legal/ENTITY_REGISTER.md) |

## REFERENCES

1. [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md)
2. [../34_Data/DATA_CATALOGUE.md](../34_Data/DATA_CATALOGUE.md)
3. [../31_Legal/ENTITY_REGISTER.md](../31_Legal/ENTITY_REGISTER.md)
4. [AFRA_GLOBAL_WHITEPAPER.md](AFRA_GLOBAL_WHITEPAPER.md)

## APPROVALS

| Role | Name | Status | Date |
|---|---|---|---|
| Programme Owner | Bryan Wayne Maiden | PENDING | — |
| Research Lead | — | PENDING | — |
| Audit Branch | — | NOT YET CONSTITUTED | — |

## REVISION HISTORY

| Version | Date | Author | Change |
|---|---|---|---|
| 1.0.0 | 2026-09-07 | Benjii Prime | Initial register; 26 claims registered, 12 excluded |
| 1.1.0 | 2026-09-08 | GitHub Copilot, White Paper stream | Correct evidence classes and absence claims; register expanded design arguments and source discrepancies |

## CROSS REFERENCES

| Target | Relationship |
|---|---|
| [AFRA_GLOBAL_WHITEPAPER.md](AFRA_GLOBAL_WHITEPAPER.md) | Governed by this register |
| [WHITEPAPER_PEER_REVIEW.md](WHITEPAPER_PEER_REVIEW.md) | Reviewers receive this |
| [../00_Programme_Governance/MASTER_FINANCIAL_MAP.md](../00_Programme_Governance/MASTER_FINANCIAL_MAP.md) | Source of X-02, X-03 |

## APPENDIX A — WHAT UNBLOCKS EACH EXCLUSION

| Exclusion | Unblocked by |
|---|---|
| X-01 | Licensed population and economic datasets |
| X-02 | Approved Investment Policy Statement setting `INV-01` |
| X-03 | Bank-confirmed receipt of funds |
| X-04 | First cohort enrolled |
| X-05 | Constituting or recognition instruments |
| X-06 | NOMFC registration certificate |
| X-07 | Licence granted, or exemption confirmed |
| X-08 | Counterparty-issued confirmation |
| X-09 | Executed government instrument |
| X-10 | Audit report from a registered auditor |
| X-11 | Cost and outcome data |
| X-12 | Completed evaluation under `33_Research` |
