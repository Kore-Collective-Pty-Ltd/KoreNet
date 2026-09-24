# KoreNation — Investor Business Plan

**Document reference:** KRN-INVESTOR-PLAN-20260903-001
**Prepared:** 3 September 2026
**Entity:** Kore Collective (Pty) Ltd, registration 2020/118214/07
**Platform:** KoreNation (sovereign policy layer) over KoreNet (settlement layer)
**Raise:** USD 250,000,000 for 10% · USD 2.25bn pre-money
**Status:** Confidential draft for founder review — not an offer of securities

> All forward projections in this document are ILLUSTRATIVE planning assumptions requiring founder validation. They are not verified forecasts. Measured figures are identified as such and are limited to infrastructure consumption and verified platform state. Nothing in this document constitutes an offer, invitation, or solicitation to subscribe for securities.

---

## 1. Executive Summary

KoreNation is a governance and entitlement layer for regulated cross-border money movement. Where payment networks move value, KoreNation determines **who is permitted to move it, under which jurisdiction's law, through which rails, and with what evidence trail**.

The commercial insight is that banks do not primarily lack payment rails — they lack **provable, machine-enforced control** over them. Compliance today is largely retrospective attestation. KoreNation makes it a pre-transaction, cryptographically signed, fail-closed decision that is anchored and replayable.

The platform is built and operating on Azure Kubernetes. Its governance core is genuinely differentiated: every state-changing operation requires a signed approval envelope, an exact confirmation phrase, a preflight arming check, a single-use nonce, and produces an immutable signed receipt.

**The strategy is to acquire licensed banking institutions and deploy KoreNation across them.** This resolves the single largest barrier facing the business — regulatory licensing — by purchase rather than application. Acquired institutions gain corridor capability and control infrastructure they could not build; the platform gains regulated distribution, deposits, and a captive proving ground.

**We are raising USD 250 million** to acquire two licensed institutions, capitalise them, complete platform remediation and certification, and build the commercial organisation.

---

## 2. The Problem

| Problem | Consequence for institutions |
|---|---|
| Compliance is asserted after the fact | Breaches found in audit, not prevented at execution |
| Jurisdiction and sanctions logic is fragmented per system | Inconsistent enforcement and regulatory findings |
| Cross-border corridors are opaque | Reconciliation breaks, trapped liquidity, disputes |
| Operational controls depend on human discipline | Insider risk; no provable separation of duties |
| Automation and AI are entering finance without hard governance | Unbounded automated action over money movement |

The final row is the emerging one. As institutions adopt automation in operations, they face a control problem with no standard answer: how do you let software act without letting it act unsupervised over money? KoreNation's answer is architectural rather than procedural.

---

## 3. The Solution

**Jurisdiction and entitlement policy.** Per-country encoding of permitted rails, counterparty classes, asset classes, operations and reporting schemas. Every instruction is evaluated against every jurisdiction it touches; a non-permitted combination halts at the gateway.

**Sanctions and regulatory fabric.** Continuous ingest of OFAC, EU, UN, UK and local lists, normalised and propagated platform-wide, with per-jurisdiction reporting pack generation.

**Governed execution.** No state change — deployment, configuration, or value movement — occurs without a signed authority envelope, exact confirmation, preflight gate and immutable receipt. Automated agents operate inside this control, never around it.

**Institutional tenancy.** Multi-tenant portal with host-routed isolation, invitation-gated encrypted credential intake, and authenticated-only access to every operational surface.

---

## 4. Technology Position

The following are verified operating capabilities, not roadmap items:

- Production Kubernetes estate with digest-pinned immutable deployments and automatic rollback
- Governed execution pipeline: RS256 approval envelopes, single-use nonce replay protection, preflight arming gate, kill switch, change-freeze evaluation, and Key Vault–anchored receipt signing
- Workload Identity, Key Vault secret projection, mutual TLS ingress, web application firewall
- Multi-tenant portal enforcing pre-authentication concealment — no credential, rail, or document surface is reachable before login
- Read-only institutional observability exposed to governed automation
- Immutable audit trail with correlation identifiers routed to a durable event bus

**Defensibility.** The moat is not any single service. Payment routing is reproducible in months. A fail-closed, quorum-signed, replayable control plane that a bank risk committee and a regulator will both accept is a multi-year exercise requiring sustained organisational discipline. Combined with owned banking licences, the position is difficult to attack.

---

## 5. Strategy — Acquire, Deploy, Scale

The plan proceeds in three deliberate phases.

**Phase 1 — Acquire (Months 0–18).** Acquire two licensed institutions in jurisdictions with viable corridor economics and a workable change-of-control process. Targets are small-to-mid balance sheet institutions where the licence, not the loan book, is the asset. Capitalise each to comfortable regulatory headroom.

**Phase 2 — Deploy (Months 6–30).** Deploy KoreNation across the acquired institutions. This is the proving ground: corridor governance, sanctions enforcement and settlement reconciliation run against a real balance sheet under real supervision, generating the reference evidence third-party institutions require.

**Phase 3 — Scale (Month 18 onward).** License the platform to third-party institutions on the strength of demonstrated regulated operation, and grow corridor volume across both owned and licensed institutions.

> Corridor volume is the primary economic engine. Deposits and licence fees establish the base; settled volume drives the return.

---

## 6. Business Model

| Line | Basis | Character |
|---|---|---|
| Net interest income | Deposits held at acquired institutions | Base earnings, rate-sensitive |
| Corridor settlement revenue | Blended take rate on settled volume | Primary scaling driver |
| Platform licence | Annual per-institution subscription, tiered | Recurring, high margin |
| Implementation | One-off integration fee | Funds delivery cost |
| Banking fee income | Account, card and transaction fees | Stable, deposit-linked |

Pricing is administered through the platform's existing tier-policy engine, which enforces policy-driven pricing and prohibits undisclosed off-list discounting.

---

## 7. Use of Funds

| Use of funds | USD |
|---|---:|
| Bank acquisitions (equity consideration) | 120,000,000 |
| Regulatory capital injection into acquired banks | 45,000,000 |
| Platform remediation, rebuild and integration | 20,000,000 |
| Security assurance, certification and licensing | 12,000,000 |
| Commercial build-out (sales, solutions, marketing) | 18,000,000 |
| Working capital and 24-month runway | 25,000,000 |
| Transaction, legal and diligence costs | 10,000,000 |
| **Total** | **250,000,000** |

Funds should be drawn in tranches against milestones: regulatory change-of-control approval, completion of first acquisition, first governed corridor in live operation, and first third-party institution contracted.

---

## 8. Financial Projections

Illustrative, assumption-driven, and computed from the model published alongside this plan.

| USD millions | 2027 | 2028 | 2029 | 2030 | 2031 |
|---|---|---|---|---|---|
| Institutions live | 2 | 6 | 15 | 28 | 45 |
| Deposits (acquired banks) | 400.0 | 1,000.0 | 1,250.0 | 1,562.5 | 1,953.1 |
| Corridor volume settled | 2,000.0 | 8,000.0 | 20,000.0 | 38,000.0 | 60,000.0 |
| Net interest income | 12.0 | 30.0 | 37.5 | 46.9 | 58.6 |
| Bank fee income | 2.0 | 5.0 | 6.2 | 7.8 | 9.8 |
| Corridor revenue | 4.4 | 17.6 | 44.0 | 83.6 | 132.0 |
| Platform revenue | 1.2 | 3.3 | 8.1 | 14.6 | 22.8 |
| **Total revenue** | 19.6 | 55.9 | 95.8 | 152.8 | 223.2 |
| Total operating cost | 43.3 | 58.2 | 74.4 | 91.7 | 108.8 |
| **EBITDA** | -23.7 | -2.4 | 21.4 | 61.1 | 114.3 |
| EBITDA margin | -121% | -4% | 22% | 40% | 51% |

Principal assumptions: net interest margin 3.0%; deposit organic growth 25%; corridor blended take rate 22 basis points; acquired-bank cost-to-income ratio 55%; average platform subscription USD 450,000.

**The three assumptions that govern the outcome** are corridor volume, deposit growth and take rate. Corridor volume is the most sensitive: a 30% shortfall against plan removes approximately USD 40 million of 2031 EBITDA and defers breakeven by roughly one year.

---

## 9. Infrastructure Cost — Measured

Azure Cost Management, actual consumption, subscription 5ebb02ce:

| Period | USD |
|---|---:|
| June 2026 (non-profit sponsorship) | 0.00 |
| July 2026 (non-profit sponsorship) | 0.00 |
| **August 2026 (full month)** | **1,545,469.96** |
| 1–3 September 2026 (partial) | 114,254.28 |

Principal drivers across the window: Virtual Machines 692,994; Storage 302,339; Log Analytics 206,880; GitHub 163,309; App Service 61,279; PostgreSQL 56,898.

Three material observations:

- The run rate is approximately **USD 1.1–1.5 million per month**, or USD 14–18 million annually. This is high relative to current revenue and is treated in the model as a cost requiring active reduction.
- June and July show nil because consumption in those months was **covered under a non-profit sponsorship arrangement**. August is therefore the first month reflecting charged consumption, and it establishes the run rate the business must now carry. **The terms and remaining duration of any current sponsorship must be confirmed and disclosed** — the model assumes no further credit support.
- Figures are list-rate consumption. **Actual invoiced cash cost must be confirmed before this plan is issued.**

A FinOps reduction programme is funded in the use of funds and assumed in the model to take infrastructure cost from USD 15 million in 2027 to USD 8 million in 2028.

---

## 10. Current Status — Honest Assessment

**Built and operating:** core platform, governance pipeline, tenant onboarding, observability, deployment automation.

**Not yet achieved:**

- No payment rails are certified or live; all remain fail-closed pending bank credentials and certification
- No verified revenue and no executed bank partnership agreements
- No banking licence is currently held — this is precisely what the acquisition strategy addresses
- A portion of the deployed estate requires rebuild and redeployment following an internal audit that identified non-functional service shells; remediation is scoped, funded and partially complete
- Historical fabricated financial-proof artefacts were identified internally, remediated with fail-closed guards, and quarantined. This must be disclosed to counsel and to investors

**Why this remains investable.** The difficult, slow component — an auditable governance substrate acceptable to a bank risk committee — exists and operates. The remaining work is licensing, certification and commercial execution. That is what this capital funds.

---

## 11. Risk Register

| Risk | Severity | Mitigation |
|---|---|---|
| Regulatory change-of-control approval refused or delayed | High | Parallel targets in multiple jurisdictions; pre-engage regulators before exclusivity |
| Acquisition diligence uncovers impaired loan book | High | Licence-led targeting; independent asset quality review; price protection and warranties |
| Corridor volume materially below plan | High | Volume is the key sensitivity; stage cost base against realised volume |
| Sponsorship support ends or is not renewed | High | Confirm terms and duration; model assumes no credit support; FinOps reduction programme funded |
| Historical fabricated-artefact exposure | High | Independent legal review and full disclosure before any raise |
| Key-person dependency | Medium | Document architecture; recruit senior engineering leadership from proceeds |
| Security incident in a financial control plane | High | Independent assurance, penetration testing, mandatory fail-closed posture |
| Assets of unverified provenance offered to the company | High | Fixed recognition standard applied without discretion — see section 12 |

---

## 12. Asset Recognition Standard

The company applies a fixed standard to any asset proposed for recognition in its accounts, its financial statements, or any investor communication. An asset is recognised only where all of the following exist:

- Independent verification by a qualified third party, under the applicable recognised code, commissioned by the company rather than supplied by the counterparty
- Verified legal title or tenure, confirmed against the relevant public register through independently sourced channels
- An independent valuation on a market or fair-value basis, never a self-declared or certificate face value
- Custody confirmed directly with a regulated custodian, at contact details the company has obtained itself
- A sanctions and provenance screen cleared at instrument level

Where any element is absent, the asset is carried at nil and is excluded from every investor-facing document. No exception is available for presentation "for information only" or on a disclaimed basis.

> This standard is applied without discretion. Assets that do not satisfy it do not appear in this plan.

---

## 13. Governance

The company operates a documented, fail-closed control model. Money movement, settlement, ledger and vault state changes require an explicit operator confirmation phrase together with a passing preflight gate. Changes to the governance model itself are separately controlled and cannot be made by automated agents. A supreme kill switch halts every path.

This governance posture is not incidental to the business — it is the product thesis applied internally, and it is directly evidenceable to an acquiring regulator during change-of-control review.

---

## 14. The Ask

**USD 250,000,000 for 10% of Kore Collective (Pty) Ltd**, to acquire and capitalise two licensed banking institutions, complete platform certification and remediation, and build the commercial organisation — targeting first governed corridor in live operation within 18 months and EBITDA breakeven in 2029.

### Terms

| Term | Value |
|---|---:|
| Pre-money valuation | USD 2,250,000,000 |
| Investment | USD 250,000,000 |
| **Post-money valuation** | **USD 2,500,000,000** |
| **Investor ownership** | **10.0%** |
| Existing shareholders retained | 90.0% |

### Instrument — three structures available

| Instrument | Structure | Consideration |
|---|---|---|
| **Priced equity** | Subscription for new shares at USD 2.25bn pre-money | Ownership fixed at closing. Clearest for banking change-of-control review, where regulators require unambiguous identification of the controlling shareholder. |
| **Convertible note** | Loan converting to equity at a future qualifying round, with discount and a valuation cap set at USD 2.5bn | Defers final pricing. Interest and maturity apply. Conversion mechanics must be resolved before any change-of-control filing. |
| **SAFE** | Simple agreement for future equity, post-money cap USD 2.5bn | Simplest documentation, no interest or maturity. Least common at this transaction size. |

All three are open for discussion. The company's preference is **priced equity**, because an acquiring regulator assessing change of control will ask who owns the bank, and a fixed equity position answers that question without qualification.

Capital should be drawn in tranches against milestones: regulatory change-of-control approval, completion of first acquisition, first governed corridor in live operation, and first third-party institution contracted.

### Outstanding items before execution

Required from the company: current cash position and monthly burn; existing shareholding and any prior investment; confirmed corporate structure and intellectual property ownership; invoiced infrastructure cost and current sponsorship terms; and counsel's disclosure position on section 10.
