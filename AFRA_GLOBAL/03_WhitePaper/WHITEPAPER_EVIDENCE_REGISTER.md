# White Paper Evidence Register

| Field | Value |
|---|---|
| **Title** | White Paper Evidence Register — Every Claim and Its Basis |
| **Document ID** | AFRA-03-WHITEPAPER-EVIDENCE-REGISTER |
| **Version** | 1.0.0 |
| **Status** | DRAFT — pending Owner approval |
| **Purpose** | Register every material claim the White Paper makes, with its source and classification, so a sceptical reader can check it line by line. |
| **Scope** | Claims in `AFRA_GLOBAL_WHITEPAPER.md`. Excludes peer review (`WHITEPAPER_PEER_REVIEW.md`). |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 3, 4, App B |
| **Owner** | Research Lead |
| **Assurance** | Audit Branch |
| **Generated** | 2026-09-07 |

---

## 1. WHY THIS REGISTER EXISTS AND COMES FIRST

A white paper is the document most likely to be quoted back at the programme, by
funders, regulators and journalists. Every figure in it must survive being
checked by someone motivated to find it wrong.

This register is written **before** the White Paper, not after, because a claim
register compiled retrospectively documents what was already asserted rather than
constraining what may be. The register is the gate; the paper is what passes
through it.

**Rule:** a claim not in this register does not appear in the White Paper.

---

## 2. CLASSIFICATION KEY

| Label | Meaning | May be asserted as |
|---|---|---|
| `VERIFIED` | Independent third-party artefact cited | Fact |
| `INTERNAL` | Kore-issued record only | Our record, attributed |
| `ASSUMPTION` | Declared parameter, stated basis, review date | Modelling input |
| `UNSET` | No source exists | **Nothing** |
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
| C-08 | AFRA operates a public service surface at `afra.korenet.cloud` | `AFRA.Module/` in this repository | `VERIFIED` |
| C-09 | NOMFC is recorded as `#NotOnMyF!@kingContinent`, registered as The 4one7 Movement NPO | `kcsa_treasury_bank_verification_ledger.md`; `create_4one7_vault_and_uganda_transfer.py` | `INTERNAL` |
| C-10 | NOMFC's recorded jurisdiction is the Kingdom of the Philippine Islands | `kcsa_treasury_bank_verification_ledger.md` | `INTERNAL` |
| C-11 | Kore Collective Pty Ltd registration number is `2020/118214/07` | `branding/kore_collective_branding.py` | `INTERNAL` |

**No institutional claim is `VERIFIED` except C-08.** Every charter is Kore-issued.
The White Paper must attribute them as the programme's own records.

### 3.2 Technical — Sections 12 and 13

| # | Claim | Source | Class |
|---|---|---|---|
| C-12 | The agent fleet operates under a documented authority model with a confirmation-phrase gate | `AGENTS.md` | `VERIFIED` |
| C-13 | Execution is refused when PNR preflight fails, is unreachable, or is unwired | `AGENTS.md` §PNR Preflight Gate | `VERIFIED` |
| C-14 | Benjii Prime holds arming authority and cannot self-arm | `.github/agents/benjii-prime.agent.md` | `VERIFIED` |
| C-15 | MASS observes and correlates; it holds no decision or arming authority | `.github/agents/mass.agent.md` | `VERIFIED` |
| C-16 | The KoreNet PostgreSQL estate comprises 51 databases; largest ≈355 GB | Direct read-only survey, 2026-09-07 | `VERIFIED` |
| C-17 | That estate holds no tables of country, population, GDP, census or development indicators with rows, across its 18 largest databases | Same survey | `VERIFIED` |
| C-18 | The programme's document estate validates clean on drift, links, structure and prohibited assertions | `_tooling/validate.py` | `VERIFIED` |

### 3.3 Design — Sections 3 to 11

Claims about what the programme *will do* are design commitments, sourced to the
governing instruments. They are `INTERNAL` — they describe intent, not achievement.

| # | Claim | Source | Class |
|---|---|---|---|
| C-19 | Distributions are paid only from yield, never corpus | Charter UBI-01/02 (entrenched) | `INTERNAL` |
| C-20 | Corpus is permanent and may not be pledged or borrowed against | Charter CAP-01..04 (entrenched) | `INTERNAL` |
| C-21 | No participant pays to receive a benefit; none is rewarded for recruiting | Charter P3, P4 (unamendable) | `INTERNAL` |
| C-22 | Membership confers no financial return | Charter MEM-07 (unamendable) | `INTERNAL` |
| C-23 | National law prevails over programme rules | Charter S5 (unamendable) | `INTERNAL` |
| C-24 | Country entry requires all eight CE gates, no waivers | Charter Article 7.1 | `INTERNAL` |
| C-25 | The Assembly holds eight binding powers (A1–A8) | `05_Constitution/REPRESENTATION_MODEL.md` | `INTERNAL` |
| C-26 | The Judicial Panel is not a court and must refuse eight matter classes | `05_Constitution/JUDICIAL_FRAMEWORK.md` | `INTERNAL` |

---

## 4. CLAIMS THE WHITE PAPER MAY NOT MAKE

Registered as **excluded**, so their absence is deliberate and reviewable.

| # | Excluded claim | Reason |
|---|---|---|
| X-01 | Any population, GDP or development figure | Gap E6 — no licensed dataset |
| X-02 | Any target or achieved investment return | `INV-01` `UNSET`; Charter Art. 4.2 |
| X-03 | Any endowment, reserve or balance figure | `FUND-*` all `UNSET`; App B item 5 |
| X-04 | Any participant, cohort or coverage number | No participants enrolled |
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

It cannot argue **scale, return or impact**, because no data supports them.

That is an honest white paper for a programme at this stage. A paper claiming
impact before a participant has been served would be a prospectus for something
that does not yet exist.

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
