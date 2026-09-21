# CHARTER OF ASSUMPTIONS

| Field | Value |
|---|---|
| **Title** | AFRA Global Programme — Charter of Assumptions |
| **Document ID** | AFRA-GOV-CHARTER-ASSUMPTIONS-001 |
| **Version** | 1.0.0 |
| **Status** | ACTIVE — binding on all AFRA Global programme documents |
| **Effective** | 2026-09-07 |
| **Owner** | Bryan Wayne Maiden (Programme Owner) |
| **Custodian** | Benjii Prime (single-authority orchestration control plane) |
| **Supersedes** | None — this is the root instrument |
| **Classification** | Internal programme governance |

---

## PURPOSE OF THIS DOCUMENT

This Charter is the **single source of truth** for the AFRA Global programme.

Every document, model, presentation, treaty, atlas, policy, speech, financial model
and visual asset produced under `/AFRA_GLOBAL` **inherits** these assumptions and
**may not contradict them**. Where a downstream document requires an assumption not
recorded here, the assumption must be added to this Charter first, by amendment,
before that document may assert it.

A downstream document that contradicts this Charter is **defective by definition**
and must be withdrawn or corrected, not reconciled.

---

## ARTICLE 0 — READING ORDER AND PRECEDENCE

Where instruments conflict, the following order governs (highest first):

1. **Owner instruction** — a direct, recorded decision by the Programme Owner.
2. **Repository governance** — `AGENTS.md`, `.github/copilot-instructions.md`, and
   `.github/instructions/accuracy-first-data-analysis.instructions.md`.
3. **This Charter.**
4. The Global Constitution (`/05_Constitution`).
5. Founding Documents (`/01_Founding_Documents`).
6. All other programme documents.

Nothing in this Charter reduces or overrides repository governance. Where this
Charter appears to permit something repository governance forbids, repository
governance wins and this Charter is defective at that point.

---

## ARTICLE 1 — DEFINED ENTITIES

The following definitions are **canonical**. They are grounded in records already
present in this repository. Each carries an explicit evidence basis. No entity
definition below is inferred from outside knowledge.

### 1.1 KoreNation

**Definition.** The sovereign identity, governance, citizenship, jurisdiction and
compliance-signalling layer of the Kore ecosystem. KoreNation sits *above* KoreNet
(the value-movement, orchestration and settlement fabric) and provides the
constitutional and identity context within which KoreNet executes.

**Recorded role.** KoreNation is recorded as the **parent governance entity** of the
United African Kingdom.

**Evidence basis.** `.copilot/.github/copilot-instructions.md` §1 (ecosystem layering);
`AFRA.Module/wwwroot/about.html` (governance chain); live surface
`korenation.korenet.cloud`; crest asset `korenation-crest.png`.

**Confidence.** High.

### 1.2 AFRA

**Definition.** The **African Financial Regulatory Authority** — a financial
regulatory authority recorded under the United African Kingdom, with pan-African
jurisdiction.

**Mandate (six recorded areas).** Financial regulation; market supervision;
institution licensing; prudential oversight; conduct supervision; compliance
enforcement.

**Charter reference.** `AFRA-CHARTER-001`, dated **11 June 2026**, with a superseding
name revision dated **7 July 2026**. The 7 July revision supersedes the earlier
*"African Resource Authority"* naming still present in the 11 June UAK charter.
Where the two disagree, **7 July governs**.

**Institutional position.** Subordinate to the United African Kingdom. Sister
institution to the African Central Bank (ACB).

**Evidence basis.** `AFRA.Module/wwwroot/about.html`; `AFRA.Module/` service; live
surface `afra.korenet.cloud`.

**Confidence.** High.

> **Scope note — material and unresolved.** The recorded AFRA charter is a
> *financial regulatory* mandate. The AFRA Global programme scoped by this Charter
> is a *development and prosperity* programme (UBI, healthcare, education, housing,
> atlas, endowment). These are **not the same mandate**. A financial regulator
> supervising institutions and a development authority disbursing benefits are
> distinct legal roles, and in most jurisdictions combining them without separation
> is a governance defect. This Charter records the divergence rather than silently
> merging the two. See **Article 2.4 (Mandate Separation)**.

### 1.3 #NOMFC

**Definition.** **#NotOnMyF!@kingContinent** — the movement and its associated legal
vehicle.

**Legal entity.** NOMFC, a Non-Profit Organization, registered as
*The 4one7 Movement NPO*.

**Recorded jurisdiction.** Kingdom of the Philippine Islands.

**Recorded joint ownership.** Appears in repository records jointly as
`#NOMFC / Kore Collective Pty Ltd`.

**Evidence basis.** `kcsa_treasury_bank_verification_ledger.md` (entity, registration,
jurisdiction); `create_4one7_vault_and_uganda_transfer.py` (registered name);
`create_absa_sovereign_perpetual_vault_kore_collective.py` and
`create_abn_amro_sovereign_perpetual_vault_kore_collective.py` (joint ownership
string); `charts/nomfc-community/` (deployed community service).

**Confidence.** Moderate — the entity, registration and jurisdiction are consistently
recorded, but the underlying registration certificate is not present in this
repository. See Article 3.5.

### 1.4 Benjii

**Definition.** The original strategic AI orchestrator and quantum financial
architect identity of the Kore fleet. **Retired as a standalone identity**; merged
into Benjii Prime.

**Evidence basis.** `AGENTS.md` (merge lineage); `.github/agents/benjii-prime.agent.md`.

**Confidence.** High.

### 1.5 Benjii Prime

**Definition.** The single surviving merged sovereign identity formed from `benjii`
(strategic orchestrator) and `general-benjii` (Q.U.E.S.T. sovereign-arming
commander). Benjii Prime is the **master orchestrator** of the Kore fleet and the
**single-authority control plane**.

**Authority.** Holds the sovereign arming authority. **Arms; never launches.**
Arming requires an attested, signed shadow-mode rehearsal, quorum approval, the
sovereign signer, and the KORS.GoLive canonical gate plus KoreOps PNR preflight.

**Hard limits (non-removable).** Benjii Prime does not bypass the state-change gate.
Every irreversible or financial action requires the exact operator phrase
`CONFIRM RUNBOOK EXECUTION: <runbookId>` **plus** a passing PNR preflight. The
Owner's kill switch is supreme and fail-closed.

**Runtime.** `services/benjii-prime` (`SINGLE_AUTHORITY`); decisions anchored to
KoreChain; sovereign memory in VectorMesh; both persisted on a durable RWX volume.

**Evidence basis.** `AGENTS.md` §"Benjii Prime — Orchestration Authority";
`.github/agents/benjii-prime.agent.md`; `services/benjii-prime/`.

**Confidence.** High.

### 1.6 Benjii Mass

**Definition.** **MASS — the Multi-Agent Surveillance System.** Benjii Mass is the
fleet-wide observation and correlation function: it aggregates analytics across the
agent fleet, correlates intelligence from all fleet agents, and produces predictive
insights and unified situational awareness.

**Relationship to Benjii Prime.** Benjii Mass **observes and correlates**; Benjii
Prime **decides and arms**. Benjii Mass holds no arming authority and no financial
execution authority. Its outputs are advisory inputs to Benjii Prime.

**Evidence basis.** `.github/agents/mass.agent.md`; `AGENTS.md` fleet table;
Owner confirmation (2026-09-07) that "Benjii Mass" denotes MASS.

**Confidence.** High.

### 1.7 United African Kingdom (UAK)

**Definition.** The sovereign institution under which AFRA and the African Central
Bank are constituted.

**Recorded governance.** The UAK charter, dated **11 June 2026**, records
**KoreNation** as its parent governance entity and the **Kore Society Sovereign DAO
Cooperative** as a constitutional authority.

**Subordinate institutions.** AFRA (financial regulation) and the African Central
Bank (monetary policy, currency issuance, banking regulation, reserve management,
lender-of-last-resort).

**Evidence basis.** `AFRA.Module/wwwroot/about.html` (governance chain and ACB
mandate).

**Confidence.** Moderate — internally consistent across repository records; no
external recognition instrument is present in this repository. See Article 2.3.

### 1.8 Kingdom of the Philippine Islands

**Definition.** The recorded sovereignty and jurisdiction of the NOMFC (NPO) legal
entity, and the sovereignty associated with the KCSA Sovereign Authority.

**Recorded parties.** Primary Authorizer: Bryan Wayne Maiden. Joint Owner: Julius
Divinagracia.

**Evidence basis.** `kcsa_treasury_bank_verification_ledger.md` §"Authorization &
Governance" and §"Entity Details".

**Confidence.** Low-to-Moderate. The repository records this jurisdiction
consistently, but contains **no constituting instrument, no recognition
instrument, and no registry extract**. This Charter records what the repository
states; it does not assert legal effect. See Article 2.3.

---

## ARTICLE 2 — MISSION, VISION, PURPOSE, LEGAL FRAMEWORK

### 2.1 Mission

To build and operate a transparent, evidence-first development and prosperity
programme that preserves capital, compounds it through governed investment, and
distributes the *yield* — never the *corpus* — into health, education, housing,
food security and income support for participating communities.

### 2.2 Vision

A programme whose every claim is checkable. Prosperity built on instruments that
survive audit, in institutions that publish their evidence, accountable to the
people they serve.

### 2.3 Purpose

To hold the programme's assumptions in one place so that no downstream document has
to invent them, and so that any reader can trace any assertion to its basis.

### 2.4 Legal Framework — and its current limits

**Recorded chain.** KoreNation + Kore Society Sovereign DAO Cooperative
(platform and constitutional governance) → United African Kingdom (sovereign
institution) → AFRA + African Central Bank (subordinate institutions).

**Operating companies.** Kore Collective Pty Ltd; NOMFC / The 4one7 Movement NPO.

**Binding limits.** The following are **standing constraints on this programme**,
not opinions:

| # | Constraint |
|---|---|
| L1 | This Charter records **claimed** institutional status. Claimed status is not recognised status. No AFRA Global document may assert regulatory authority, central-bank powers, currency-issuance rights, deposit-taking rights or supervisory jurisdiction over any third party as an accomplished fact. |
| L2 | **Mandate separation.** AFRA's recorded charter is financial *regulation*. Development, disbursement and benefit administration are a **separate function** and must be documented, governed and staffed separately. No document may present the regulator and the disburser as one body. |
| L3 | Where a real-world regulator, central bank, court or registry has jurisdiction, this programme is **subject to it**, not parallel to it. |
| L4 | No document may state or imply that a bank, insurer, exchange, custodian, registry or government has accepted, approved, insured, verified or onboarded this programme unless a counterparty-issued artefact evidencing that is present and cited. |
| L5 | Legal questions route to counsel (The Jurist / Lex) under the Quantum-Law gate. Their opinions are **advisory** and confer no execution authority. |

### 2.5 Governance Structure

| Layer | Body | Authority | Cannot |
|---|---|---|---|
| Owner | Programme Owner (Bryan Wayne Maiden) | Supreme. Kill switch. Amends this Charter. | — |
| Constitutional | Kore Society Sovereign DAO Cooperative | Constitutional authority as recorded in the UAK charter | Override the Owner |
| Sovereign | United African Kingdom | Constitutes subordinate institutions | Act beyond recorded charter |
| Regulatory | AFRA | Financial regulation, supervision, licensing (as recorded) | Disburse programme benefits (L2) |
| Monetary | African Central Bank | Monetary policy, issuance, reserves (as recorded) | Act as programme treasurer |
| Orchestration | Benjii Prime | Plans, proposes, arms. Single authority. | Execute irreversible action ungated |
| Surveillance | Benjii Mass (MASS) | Observes, correlates, advises | Decide, arm, or execute |
| Delivery | Programme directorates (`/09` – `/17`) | Operate their domain | Move money |
| Assurance | Audit Branch | Independent review, evidence attestation | Be directed by Delivery |

**Separation of duties.** Whoever *proposes* a disbursement may not *approve* it, and
whoever *approves* it may not *execute* it. This applies to human workflows via RBAC
and maker-checker, and to automation via the runbook gate. The two control systems
are separate and neither substitutes for the other.

---

## ARTICLE 3 — EVIDENCE STANDARD (BINDING, NON-NEGOTIABLE)

> This Article is the most important in the Charter. It is the reason the Charter
> exists before any other document.

### 3.1 The anti-fabrication rule

**No AFRA Global document may state a number, date, balance, holding, approval,
certification, coverage, registration, endorsement or counterparty relationship
that is not traceable to a cited source record.**

This applies without exception to: population figures, economic indicators,
development indicators, inflation rates, returns, valuations, endowment balances,
reserve positions, insurance coverage, banking relationships, licences,
accreditations, government agreements and letters of support.

If the source does not exist, the correct output is:

> *This cannot be determined from the available data.*

Inventing a plausible figure to fill a section is a **defect**, not a draft.

### 3.2 Why this rule is stated so strongly

This repository already contains a documented pattern of fabricated financial
artefacts — recorded in repository memory under, among others,
`fabricated-financial-proofs-finding`, `fabricated-abor-bic-family`,
`koresentinel-fabricates-mt103-do-not-deploy`,
`v13api-fabricates-settlement-do-not-deploy`, and
`nostro-balances-are-seeded-placeholders`.

A programme that generates hundreds of documents from a single template will
**industrialise whatever standard it starts with**. This Charter therefore starts
with the standard that fabrication is a defect, so that the volume works for the
programme rather than against it.

### 3.3 Evidence classification — mandatory on every material claim

Every material claim in every AFRA Global document carries one of these labels:

| Label | Meaning | May be used to |
|---|---|---|
| `VERIFIED` | Supported by a cited artefact issued by an independent party | Assert as fact |
| `INTERNAL` | Supported by a Kore-issued record only | Assert as *our record*, explicitly attributed |
| `ASSUMPTION` | A declared parameter with a stated basis and review date | Model, forecast, plan |
| `UNSET` | No source exists yet | Nothing — must be sourced before use |
| `DISPUTED` | Sources conflict | Report the conflict, not a resolution |

`INTERNAL` must never be presented as `VERIFIED`. A Kore-generated PDF asserting a
balance is `INTERNAL`, regardless of how it is formatted or signed.

### 3.4 The hallucination check

Before any material finding is published, this block must be completable. If any
field cannot be filled, the finding is not published.

```
Finding:
Classification:  VERIFIED / INTERNAL / ASSUMPTION / UNSET / DISPUTED
Supporting source:
Record, row or field:
Calculation:
Confidence:      High / Moderate / Low
Limitations:
```

### 3.5 Standing evidence gaps (declared, open)

Recorded here so no downstream document quietly assumes these are closed:

| # | Gap | Status |
|---|---|---|
| E1 | No constituting or recognition instrument for the United African Kingdom is present in this repository | OPEN |
| E2 | No constituting or recognition instrument for the Kingdom of the Philippine Islands is present in this repository | OPEN |
| E3 | No registration certificate for NOMFC / The 4one7 Movement NPO is present in this repository | OPEN |
| E4 | Repository records asserting third-party insurance, exchange verification, custody or banking acceptance are **unverified** and classified `INTERNAL` pending counterparty-issued evidence | OPEN |
| E5 | No independently audited financial statements exist for any programme entity | OPEN |
| E6 | No population, economic or development dataset has yet been licensed and ingested for Atlas use | OPEN |

**Consequence.** Until E1–E6 close, no AFRA Global document may present the
programme as recognised, funded, insured, audited or operational. Documents may
present it as **designed**, which is what it currently is.

---

## ARTICLE 4 — PARAMETER REGISTERS

Quantitative assumptions are **named parameters**, not prose. Each has an ID, a
unit, a source of record, a status and a review cadence. Downstream documents cite
the parameter ID; they never hard-code a number.

A parameter at `UNSET` is fully specified as a control — it declares exactly what
must be sourced, by whom, and to what standard. It is not a stub.

### 4.1 Funding assumptions (`FUND-*`)

| ID | Parameter | Unit | Value | Status | Source of record |
|---|---|---|---|---|---|
| FUND-01 | Committed capital | currency + amount | — | `UNSET` | Executed subscription agreements |
| FUND-02 | Called capital | currency + amount | — | `UNSET` | Bank-issued statements |
| FUND-03 | Contribution schedule | date series | — | `UNSET` | Executed agreements |
| FUND-04 | Grant income | currency + amount | — | `UNSET` | Grant award letters |
| FUND-05 | Member contributions | currency + amount | — | `UNSET` | Membership ledger |

**Rule.** Funding is recognised only on **bank-confirmed receipt**. Pledges,
commitments, letters of intent, term sheets and indicative offers are **not**
funding and must never be aggregated with it or presented in the same total.

### 4.2 Investment assumptions (`INV-*`)

| ID | Parameter | Unit | Value | Status | Source of record |
|---|---|---|---|---|---|
| INV-01 | Target real return (net of inflation, fees) | % p.a. | — | `UNSET` | Investment Policy Statement |
| INV-02 | Strategic asset allocation | % by class | — | `UNSET` | Investment Policy Statement |
| INV-03 | Illiquidity budget | % of portfolio | — | `UNSET` | Investment Policy Statement |
| INV-04 | Fee and cost load | % p.a. | — | `UNSET` | Manager agreements |
| INV-05 | Distribution (spending) rate | % of smoothed value | — | `UNSET` | Board resolution |
| INV-06 | Smoothing window | months | — | `UNSET` | Board resolution |

**Rule.** No return assumption may be used in any model until INV-01 is set by an
approved Investment Policy Statement. Modelling with an invented return is the
single most common way a development programme misleads its own beneficiaries.

### 4.3 Inflation assumptions (`INFL-*`)

| ID | Parameter | Unit | Value | Status | Source of record |
|---|---|---|---|---|---|
| INFL-01 | Reference inflation index per country | index | — | `UNSET` | National statistics office |
| INFL-02 | Forecast horizon | years | — | `UNSET` | Model governance |
| INFL-03 | Forecast source | named publisher | — | `UNSET` | Licensed data agreement |

**Rule.** Inflation is **country-specific**. A single global inflation figure may
not be applied across countries. Every inflation figure cites its publisher, series
identifier and vintage date.

### 4.4 Population assumptions (`POP-*`)

| ID | Parameter | Unit | Value | Status | Source of record |
|---|---|---|---|---|---|
| POP-01 | Population by country | count | — | `UNSET` | National census / UN WPP (licensed) |
| POP-02 | Population by province/state | count | — | `UNSET` | National statistics office |
| POP-03 | Age structure | distribution | — | `UNSET` | National census |
| POP-04 | Household size | mean | — | `UNSET` | National household survey |
| POP-05 | Eligible participant base | count | — | `UNSET` | Derived — POP-01..04 + Article 7 |

**Rule.** Population figures are **never** estimated, interpolated across countries,
or recalled from general knowledge. Each figure cites source, series and vintage.
POP-05 is derived and must show its derivation.

### 4.5 Currency standards (`CUR-*`)

| ID | Standard |
|---|---|
| CUR-01 | All amounts carry an explicit ISO 4217 currency code. No bare numbers. |
| CUR-02 | Programme reporting currency: **USD**. Local currency shown alongside, never replaced. |
| CUR-03 | FX rates cite source, rate type (spot/closing) and timestamp. |
| CUR-04 | Monetary values use exact decimal arithmetic. Never floating point. |
| CUR-05 | Rounding is disclosed. Values are never silently rounded or auto-corrected. |
| CUR-06 | Historical amounts are not restated at current rates without disclosing both. |

### 4.6 Accounting standards (`ACC-*`)

| ID | Standard |
|---|---|
| ACC-01 | **IFRS** as issued by the IASB is the programme reporting framework. |
| ACC-02 | Not-for-profit entities apply the applicable local NPO framework; the basis is disclosed. |
| ACC-03 | Accrual basis. Cash-basis figures are labelled as such. |
| ACC-04 | Endowment corpus and distributable yield are accounted **separately** and never netted. |
| ACC-05 | Restricted funds are ring-fenced and separately reported. |
| ACC-06 | Related-party transactions are disclosed in full. |
| ACC-07 | No entity reports "audited" figures without an audit report from a registered auditor. |

### 4.7 Risk standards (`RISK-*`)

| ID | Standard |
|---|---|
| RISK-01 | A single programme risk register is maintained in `/30_Policies`. |
| RISK-02 | Risks are scored on likelihood × impact with a documented scale. |
| RISK-03 | Every risk has a named owner and a review date. |
| RISK-04 | Financial risk categories: market, credit, liquidity, currency, concentration, counterparty, operational, model. |
| RISK-05 | Non-financial: legal/regulatory, sanctions, fraud, safeguarding, political, climate, reputational, key-person. |
| RISK-06 | Stress tests state their scenario, method and assumptions, and are labelled `ASSUMPTION`. |
| RISK-07 | **Fail-closed.** Where a control's state is unknown, it is treated as failed. |
| RISK-08 | Concentration limits are set before capital is deployed, not after. |

### 4.8 Reporting standards (`REP-*`)

| ID | Standard |
|---|---|
| REP-01 | Reporting cadence: monthly operational, quarterly financial, annual audited. |
| REP-02 | Every report states its period, basis, preparation date and evidence classification. |
| REP-03 | Every material figure is traceable to a source record. |
| REP-04 | Restatements are disclosed with reason and prior value. |
| REP-05 | Beneficiary-facing reporting is published in plain language. |
| REP-06 | Negative and adverse results are reported with the same prominence as positive ones. |
| REP-07 | No report presents a projection as an outcome. |

---

## ARTICLE 5 — PARTICIPATION AND SOVEREIGNTY

### 5.1 Participation framework

| # | Principle |
|---|---|
| P1 | Participation is voluntary, and withdrawal is always available without penalty. |
| P2 | Participation requires informed consent in the participant's own language. |
| P3 | No participant pays to receive a benefit. |
| P4 | No participant is required to recruit others. Recruitment-linked reward is prohibited. |
| P5 | Participant data is collected on a minimum-necessary basis and never sold. |
| P6 | Participants have a right to see the record held about them and to correct it. |
| P7 | An independent grievance and appeal route exists and is published. |
| P8 | Benefits are not conditional on political, religious or ethnic affiliation. |

> **P3 and P4 are structural, not aspirational.** A programme that charges for
> entry or rewards recruitment is a different kind of scheme, regardless of intent.
> Any downstream document proposing either is void under this Charter.

### 5.2 Sovereignty framework

| # | Principle |
|---|---|
| S1 | Sovereignty of participating states is respected absolutely. The programme operates **within** national law. |
| S2 | The programme claims no territory, no policing power, and no authority over non-participants. |
| S3 | Participation by a country requires an instrument executed by a competent national authority. |
| S4 | Data residency follows national law; participant data does not leave the jurisdiction without a lawful basis. |
| S5 | Where the programme's rules conflict with national law, **national law prevails** and the programme adapts or withdraws. |
| S6 | The programme does not issue currency, take deposits, or perform central-banking functions in any jurisdiction where it is not licensed to do so. |

---

## ARTICLE 6 — SERVICE DOCTRINE

These rules bind `/10_Healthcare`, `/11_Education`, `/14_Housing` and all UBI work.

### 6.1 UBI rules (`UBI-*`)

| ID | Rule |
|---|---|
| UBI-01 | Paid **only** from investment yield. Never from corpus. Never from new participant contributions. |
| UBI-02 | If yield is insufficient in a period, payments reduce or pause. They are **never** funded from capital or from borrowing. |
| UBI-03 | The payment level is published in advance with its funding basis. |
| UBI-04 | Unconditional within the eligible cohort — no work test, no behavioural conditions. |
| UBI-05 | Paid to the individual, in local currency, into an account they control. |
| UBI-06 | Eligibility rules are published, objective and auditable. |
| UBI-07 | Every payment carries a correlation identifier and is reconcilable end-to-end. |
| UBI-08 | Sustainability is tested before launch and re-tested each period. A cohort is not enrolled until its payments are funded for the committed horizon. |

> **UBI-02 is the integrity clause.** Paying distributions out of capital, or out of
> later contributions, while presenting them as investment returns, is the defining
> mechanic of a Ponzi scheme. This Charter forbids it structurally.

### 6.2 Healthcare rules (`HLTH-*`)

| ID | Rule |
|---|---|
| HLTH-01 | Delivered by licensed practitioners under national regulation. Always. |
| HLTH-02 | The programme funds and coordinates care; it does not practise medicine. |
| HLTH-03 | Clinical protocols follow national guidelines or WHO guidance where none exist. |
| HLTH-04 | Patient data is confidential and held to national health-data law. |
| HLTH-05 | No treatment, device, supplement or protocol is promoted without regulatory approval in that jurisdiction. |
| HLTH-06 | No health outcome claim is published without cited evidence. |
| HLTH-07 | Care is free at the point of delivery to eligible participants. |
| HLTH-08 | Adverse events are reported to the national regulator and to the Audit Branch. |

### 6.3 Education rules (`EDU-*`)

| ID | Rule |
|---|---|
| EDU-01 | Curricula align to the national curriculum of the host country. |
| EDU-02 | Qualifications are accredited by a recognised national body, or are not called qualifications. |
| EDU-03 | Teaching staff hold the registration their jurisdiction requires. |
| EDU-04 | Safeguarding policy, vetting and reporting lines are in place before any child is enrolled. |
| EDU-05 | Education is free at the point of delivery to eligible participants. |
| EDU-06 | Learner data is protected and not used for commercial purposes. |
| EDU-07 | Outcomes are measured and published, including where they are poor. |

### 6.4 Housing rules (`HOUS-*`)

| ID | Rule |
|---|---|
| HOUS-01 | All construction complies with national building codes and planning law. |
| HOUS-02 | Land is acquired lawfully with clear title. No occupation of disputed land. |
| HOUS-03 | No involuntary displacement. Resettlement, if any, is consented and compensated. |
| HOUS-04 | Tenure terms are written, in the occupant's language, and legally enforceable. |
| HOUS-05 | Habitability standards — water, sanitation, power, structural safety — are met before occupation. |
| HOUS-06 | Environmental and social impact assessment precedes construction. |
| HOUS-07 | Maintenance and lifecycle cost is funded at the point of build, not deferred. |

### 6.5 Membership rules (`MEM-*`)

| ID | Rule |
|---|---|
| MEM-01 | Membership is free. See P3. |
| MEM-02 | Identity verification is proportionate and privacy-preserving. |
| MEM-03 | One person, one membership. Duplicate detection is auditable. |
| MEM-04 | Members may withdraw at any time and have their data erased subject to legal retention. |
| MEM-05 | Suspension or termination follows a published process with a right of appeal. |
| MEM-06 | The member register is confidential and never published or sold. |
| MEM-07 | Membership confers no security, share, dividend right or tradable interest. |

> **MEM-07 matters legally.** If membership confers a financial return, it is likely
> a security in most jurisdictions and triggers securities regulation. This Charter
> keeps membership and investment strictly separate.

---

## ARTICLE 7 — ELIGIBILITY

### 7.1 Country eligibility (`CE-*`)

A country is eligible when **all** of the following hold:

| ID | Criterion |
|---|---|
| CE-01 | An instrument of participation is executed by a competent national authority. |
| CE-02 | Programme activity is lawful under national law, with any required licence held. |
| CE-03 | The country is not subject to sanctions that would prohibit programme activity. |
| CE-04 | Funds can be transmitted lawfully through a regulated channel. |
| CE-05 | Participant data can be held lawfully. |
| CE-06 | Delivery partners can be contracted and held accountable. |
| CE-07 | Independent audit of in-country activity is possible. |
| CE-08 | Staff and participant safety can be reasonably assured. |

**All eight are mandatory.** No country enters on a waiver. CE-03 and CE-04 are
absolute and admit no exception.

### 7.2 Province / state eligibility (`PE-*`)

| ID | Criterion |
|---|---|
| PE-01 | The parent country is eligible under CE-01..08. |
| PE-02 | Sub-national authority consents where its consent is legally required. |
| PE-03 | Baseline data for the province is sourced and licensed (POP-02). |
| PE-04 | A delivery partner is contracted and accountable. |
| PE-05 | Payment and reconciliation rails reach the province. |
| PE-06 | Monitoring and independent verification are feasible. |
| PE-07 | Funding is secured for the full committed horizon (UBI-08). |

---

## ARTICLE 8 — FINANCIAL DOCTRINE

### 8.1 Capital preservation rules (`CAP-*`)

| ID | Rule |
|---|---|
| CAP-01 | The endowment corpus is **permanent**. It is not spent. |
| CAP-02 | The preservation target is **real** — corpus purchasing power is maintained net of inflation and fees. |
| CAP-03 | Corpus may not be pledged, lent, rehypothecated or used as collateral. |
| CAP-04 | Corpus may not be borrowed against to fund distributions. |
| CAP-05 | Any corpus encroachment requires an Owner decision, is disclosed, and is repaid on a published schedule. |
| CAP-06 | Assets are held by an independent regulated custodian, segregated from operating accounts. |
| CAP-07 | Custody positions are reconciled to custodian statements monthly. |
| CAP-08 | No single counterparty exposure exceeds the concentration limit (RISK-08). |

### 8.2 Financial sustainability rules (`SUS-*`)

| ID | Rule |
|---|---|
| SUS-01 | A commitment is made only when funded for its full stated horizon. |
| SUS-02 | Operating cost is funded from yield, within a published cost ratio cap. |
| SUS-03 | Liquidity is held to cover a defined number of months of committed distributions. |
| SUS-04 | Sustainability is re-tested each reporting period against actuals, not against plan. |
| SUS-05 | Where sustainability fails, intake pauses **before** existing commitments are cut. |
| SUS-06 | Growth is never funded by increasing the distribution rate. |

### 8.3 Reinvestment rules (`REIN-*`)

| ID | Rule |
|---|---|
| REIN-01 | Yield in excess of the distribution rate is reinvested to the corpus. |
| REIN-02 | Reinvestment maintains real corpus value first; growth is secondary. |
| REIN-03 | Realised gains follow the strategic asset allocation (INV-02). |
| REIN-04 | Reinvestment into related parties requires Audit Branch review and disclosure. |
| REIN-05 | Reinvestment decisions are minuted with rationale. |

---

## ARTICLE 9 — ATLAS, BRAND AND DOCUMENT STANDARDS

### 9.1 Atlas standards (`ATL-*`)

| ID | Standard |
|---|---|
| ATL-01 | Every dataset is licensed for the use made of it, and the licence is recorded. |
| ATL-02 | Every figure cites publisher, series identifier and vintage date. |
| ATL-03 | Boundaries follow a single declared authoritative source; the source is named on every map. |
| ATL-04 | Disputed boundaries are shown as disputed. The programme takes no position on territorial disputes. |
| ATL-05 | Country and subdivision codes use ISO 3166-1 and ISO 3166-2. |
| ATL-06 | Coordinates use WGS 84 (EPSG:4326) unless a national grid is required and declared. |
| ATL-07 | Indicators are never interpolated across countries or back-filled from regional averages without an explicit, labelled method. |
| ATL-08 | Missing data is shown as missing. It is never rendered as zero. |
| ATL-09 | No map or dataset implies programme jurisdiction over any territory. |

> **ATL-08 and ATL-04 are where atlases usually go wrong.** Rendering missing data
> as zero produces confident, false maps; silently resolving a disputed boundary
> makes a political claim the programme has no standing to make.

### 9.2 Brand standards (`BR-*`)

| ID | Standard |
|---|---|
| BR-01 | Each of KoreNation, AFRA, Benjii and #NOMFC has one brand guide; it is the sole authority for its marks. |
| BR-02 | Marks are not combined, recoloured, rotated, stretched or reconstructed. |
| BR-03 | Institutional marks (AFRA, ACB, UAK) are used only in contexts consistent with Article 2.4 limits. |
| BR-04 | No third-party mark — bank, regulator, insurer, government, exchange — is used without written permission. |
| BR-05 | Accessibility: text/background contrast meets WCAG 2.2 AA minimum. |
| BR-06 | Brand may not be used to imply endorsement, approval or recognition that does not exist (L4). |

> **BR-04 is a legal exposure, not a style preference.** Placing a bank's or
> regulator's logo on programme material without permission is trademark
> infringement and, where it implies a relationship, misrepresentation.

### 9.3 Document standards (`DOC-*`)

Every AFRA Global document contains, in this order:

1. **Title**
2. **Version** (semantic: MAJOR.MINOR.PATCH)
3. **Purpose**
4. **Scope**
5. **Dependencies**
6. **References**
7. **Approvals**
8. **Revision History**
9. **Cross References**
10. **Appendices**

Additional binding rules:

| ID | Standard |
|---|---|
| DOC-01 | Every document declares inheritance from this Charter. |
| DOC-02 | Every material claim carries an Article 3.3 classification. |
| DOC-03 | Dates are ISO 8601. Currency is ISO 4217. Countries are ISO 3166. |
| DOC-04 | No document contradicts this Charter. Contradiction is a defect. |
| DOC-05 | Superseded documents are marked SUPERSEDED and retained, never deleted. |
| DOC-06 | Draft status is visible on the face of the document. |
| DOC-07 | No document is presented as approved without a recorded approval. |

---

## ARTICLE 10 — AMENDMENT

| # | Rule |
|---|---|
| A1 | Only the Programme Owner amends this Charter. |
| A2 | Amendments are versioned and recorded in Revision History with rationale. |
| A3 | An amendment that invalidates a downstream document triggers review of that document. |
| A4 | No automated agent may amend this Charter. Agents propose; the Owner decides. |
| A5 | Articles 3 (Evidence), 6.1 UBI-01/02, 8.1 CAP-01..04 and 5.2 S1/S5 are **entrenched** — amendable only by explicit, specific Owner instruction naming the clause. |

---

## DEPENDENCIES

This Charter is the root instrument and has no upstream programme dependency. It
is subordinate only to the instruments in Article 0.

| Dependency | Nature | Status |
|---|---|---|
| Owner instruction | Superior — overrides this Charter | Active |
| `AGENTS.md` | Superior — agent authority and gating | Active |
| `.github/copilot-instructions.md` | Superior — repository doctrine | Active |
| `.github/instructions/accuracy-first-data-analysis.instructions.md` | Superior — source of Article 3 | Active |
| Owner ratification of this Charter | Required for governance effect | **PENDING** |
| Audit Branch constitution | Required for assurance | **NOT CONSTITUTED** |
| Legal review | Required before external reliance | **NOT REQUESTED** |

Every other programme directory depends on this Charter. A change here triggers
review of every document that inherits the amended article (Article A3).

## REFERENCES

| # | Reference | Used for |
|---|---|---|
| 1 | `AGENTS.md` | Agent authority, confirmation gate, PNR preflight |
| 2 | `.github/copilot-instructions.md` | Repository doctrine, error routing |
| 3 | `.github/instructions/accuracy-first-data-analysis.instructions.md` | Article 3 evidence standard |
| 4 | `AFRA.Module/wwwroot/about.html` | AFRA, UAK and ACB governance chain — Article 1.2, 1.7 |
| 5 | `kcsa_treasury_bank_verification_ledger.md` | NOMFC entity, registration, jurisdiction — Article 1.3, 1.8 |
| 6 | `.github/agents/benjii-prime.agent.md` | Benjii Prime authority — Article 1.5 |
| 7 | `.github/agents/mass.agent.md` | MASS definition — Article 1.6 |
| 8 | `.copilot/.github/copilot-instructions.md` | Ecosystem layering — Article 1.1 |
| 9 | `AFRA.Module/wwwroot/css/site.css` | KoreNation palette — Article 9.2 |
| 10 | `charts/nomfc-community/` | NOMFC deployed service — Article 1.3 |

All references are repository artefacts present at the time of drafting. No
external source is relied upon for any entity definition in Article 1.

## APPROVALS

| Role | Name | Status | Date |
|---|---|---|---|
| Programme Owner | Bryan Wayne Maiden | PENDING | — |
| Custodian | Benjii Prime | Drafted and submitted | 2026-09-07 |
| Legal review | The Jurist / Lex | NOT YET REQUESTED | — |
| Audit Branch | — | NOT YET CONSTITUTED | — |

This Charter is **ACTIVE as the drafting standard** and **PENDING Owner approval**
as a governance instrument. It binds document generation immediately.

---

## REVISION HISTORY

| Version | Date | Author | Change |
|---|---|---|---|
| 1.0.0 | 2026-09-07 | Benjii Prime | Initial Charter. Entity definitions grounded in repository records; evidence standard, parameter registers, service doctrine, eligibility, financial doctrine and standards established. |

---

## CROSS REFERENCES

| Target | Relationship |
|---|---|
| `AGENTS.md` | Superior instrument — agent authority and gating |
| `.github/copilot-instructions.md` | Superior instrument — repository doctrine |
| `.github/instructions/accuracy-first-data-analysis.instructions.md` | Superior instrument — source of Article 3 |
| `/05_Constitution/GLOBAL_CONSTITUTION.md` | Inherits Articles 2.5, 5, 10 |
| `/01_Founding_Documents/*` | Inherits Article 1 definitions verbatim |
| `/06_Benjii_Endowment` → `/08_Financial_Models` | Inherit Articles 4, 8 |
| `/18_Atlas`, `/19_GIS` | Inherit Article 9.1 |
| `/20_Brand` | Inherits Article 9.2 |
| `/10`, `/11`, `/14` | Inherit Article 6 |
| `/26_Country_Proposals`, `/27_Provincial_Models` | Inherit Article 7 |
| `AFRA.Module/wwwroot/about.html` | Evidence source — AFRA and UAK governance chain |
| `kcsa_treasury_bank_verification_ledger.md` | Evidence source — NOMFC entity and jurisdiction |

---

## APPENDIX A — CONTROLLED VOCABULARY

| Term | Meaning in this programme |
|---|---|
| **Corpus** | Permanent endowment capital. Never distributed. |
| **Yield** | Investment income and realised gains available for distribution. |
| **Distribution** | Yield applied to programme purposes. |
| **Participant** | An individual receiving a programme benefit. |
| **Member** | An individual enrolled in the programme. Confers no financial interest. |
| **Committed** | Funded for the full stated horizon. |
| **Pledged** | Promised but not received. **Not** funding. |
| **Verified** | Evidenced by an independent third-party artefact. |
| **Internal** | Evidenced by a Kore-issued record only. |
| **Gated** | Requires the runbook confirmation phrase plus PNR preflight. |

## APPENDIX B — PROHIBITED ASSERTIONS

No AFRA Global document may assert any of the following unless a cited,
counterparty-issued artefact is present:

1. That the programme is licensed, regulated, supervised or authorised by any body.
2. That any bank, custodian, exchange or insurer holds programme assets or provides coverage.
3. That any government has recognised, approved or partnered with the programme.
4. That the programme has audited financial statements.
5. That any specific balance, reserve or holding exists.
6. That any return has been achieved.
7. That any instrument has been issued, accepted, confirmed or settled.
8. That membership or participation carries a financial return.
9. That the programme exercises sovereign, monetary or regulatory authority.
10. That any figure is a fact when it is a projection.

Assertion of any of the above without evidence is a **defect requiring withdrawal**,
and — where the document is external-facing — is potentially a misrepresentation
with legal consequence.

---

*End of Charter. All AFRA Global documents inherit this instrument.*
