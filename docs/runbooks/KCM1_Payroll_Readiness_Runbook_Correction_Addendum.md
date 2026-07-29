# KCM1 Payroll Readiness — Runbook Correction (Addendum)

**Classification correction, readiness dependencies, and site-owner action card**

| | |
|---|---|
| **Prepared for** | Guy Vandal / KoreNet operational review |
<<<<<<< HEAD
| **Prepared by** | Benjii Prime (KoreNet sovereign strategic orchestrator) |
| **Generated** | 2026-07-22 04:56 UTC |
=======
| **Prepared by** | Copilot Prime (KoreNet sovereign engineering) |
| **Generated** | 2026-07-23 UTC |
>>>>>>> origin/main
| **Companion runbook** | `RB-KCM1-PAYROLL-READINESS-001` (status `GOVERNANCE_REVIEW`) |
| **Purpose** | Correct KCM1 classification and give the site owner a concrete runbook-action view **without** creating payroll or money-movement authority. |

> This is a corrective addendum generated from available records. It does not patch
> the live site and confers no execution authority. Payroll execution remains solely
> under the existing approved payroll workflow.

---

## 1. Immediate correction to the runbook

- **KCM1** must be represented as `kcm1.korenet.cloud` and treated as an **internal
  operational platform**. It must **not** be conflated with `trading.korenet.cloud`
  or any KoreTradeX / trading surface.
- **Payroll is ready only when** the payroll package, taxes-calculated/pending
  boundary, benefits verification, insurance verification, audit/receipt readiness,
  mailer readiness, and KCM1 health/dependency checks are **all** satisfied under the
  approved payroll workflow.
- The runbook set for KCM1/payroll verification is: **KCM1 Health, Payroll Dependency,
  Payroll Readiness, Employee Record Checker, Benefits Link Checker, Mailer Readiness,
  and Payroll Receipt/Audit**.
- If KCM1 is unavailable or returns **503**, payroll readiness is **BLOCKED** until KCM1
  is restored or an approved contingency exists. This is a **readiness stop condition**,
  not a command to move money.
- All site propagation, runbook registration, search, launch-word checks, readiness
  checks, and Kore ID lookup are **non-money-movement** operations. Actual payroll
  execution remains under approved payroll workflow controls only.

---

## 2. Payroll readiness dependencies

| Dependency | Ready condition | Owner/site display need | Boundary |
|---|---|---|---|
| KCM1 health | KCM1 reachable and not returning 503 | green/yellow/red health tile for `kcm1.korenet.cloud` | Readiness only; no execution |
| Payroll dependency | KCM1 payroll dependency check passes or approved contingency exists | dependency result + latest correlation/audit ID | Approved workflow controls actual execution |
| Payroll package | Payroll package/paperwork prepared and validated | package readiness + receipt/audit status | No money moves from package validation |
| Employee records | Employee record checker passes for the payroll set | record-check status + exceptions count | Do not expose private payroll details |
| Benefits links | Benefits link checker passes; benefits verified before payroll | benefits-check status + exceptions | Privacy boundaries apply |
| Insurance verification | Insurance verified before payroll where applicable | insurance-readiness status only | No sensitive health details |
| Mailer readiness | Mailer readiness validated before payroll communication | mailer status + delivery readiness | No credentials or secret data in mailers |
| Audit/receipt chain | Audit, receipts, and correlation IDs generated for test/validation and payroll workflow records | audit/receipt readiness + correlation ID links | No receipt = no controlled record |
| Fabric/reporting backend | Workspace, OneLake, Lakehouse/Warehouse, pipelines/dataflows, semantic models, dashboards, and search integration verified when used as reporting backbone | Fabric health, data freshness, broken-widget status | Reporting only unless approved write path exists |

---

## 3. Owner action card for `kcm1.korenet.cloud`

| What the owner must see | What to do if action is required |
|---|---|
| **Classification banner** | Display: KCM1 = internal operational platform at `kcm1.korenet.cloud`. Trading belongs on `trading.korenet.cloud`. |
| **Payroll readiness dashboard** | Expose KCM1 Health, Payroll Dependency, Payroll Readiness, Employee Record, Benefits Link, Mailer Readiness, and Receipt/Audit status. |
| **503 or unavailable state** | Show stop condition: payroll readiness BLOCKED until restore or approved contingency. Route to KCM1 Health + 503 Diagnostic; do not initiate payroll execution from the site. |
| **Sensitive card/payroll data** | Display only safe status and masked/last-four references. Do not expose full card number, CVV/CVC/CCV, PIN, magnetic-stripe data, chip data, or sensitive authentication data. |
| **Fabric status** | Show whether workspace, owner/admin, permissions, recent activity, OneLake paths, Lakehouse/Warehouse visibility, pipelines/dataflows, semantic models, dashboards, and search integration are healthy. |
| **Audit readiness** | Show correlation ID, receipt ID, audit ID, and verification outcome for every repair, deployment, render, verification, and agent action. |
| **Trading separation** | Remove KCM1 language from the trading surface unless it is explicitly a cross-link. Route trading users to `trading.korenet.cloud` and KCM1 users to `kcm1.korenet.cloud`. |

---

## 4. Suggested runbook replacement block

> **KCM1 Payroll Readiness Control Block**
>
> KCM1 is the internal operational platform at `kcm1.korenet.cloud`. It is not the
> trading application. Payroll readiness depends on KCM1 Health, Payroll Dependency,
> Payroll Readiness, Employee Record Checker, Benefits Link Checker, Mailer Readiness,
> and Payroll Receipt/Audit. Before payroll, the payroll package must be prepared,
> taxes must be calculated/pending rather than marked paid, benefits and insurance must
> be verified, and audit/receipt/mailer readiness must be confirmed. If KCM1 is
> unavailable or returns 503, readiness is blocked until KCM1 is restored or an approved
> contingency exists. The agent may search, verify, diagnose, audit, render, report, and
> repair approved configuration issues, but may not move money, execute payroll, issue
> new Kore IDs, bypass gates, or override accountable human authority. All repairs and
> site changes must preserve original records, receipts, audit trails, chain continuity,
> build metadata, and correlation IDs.

This control block is formalized as the inert governance runbook
`docs/runbooks/RB-KCM1-PAYROLL-READINESS-001.yaml`
(`armed: false`, `moneyMovement: false`, `payrollExecution: false`, `blastRadius: read-only`).

---

## 5. Source basis captured from retrieved records

- `BRYAN_Launch_Runbook_Update_Register.docx` / variants — runbook, payroll/KCM1 control
  rules, payroll readiness boundaries, site function checklist, tool registry, signature
  block.
- `BRYAN_Launch_Runbook_Update_Register_Fleet_Architecture.docx` / variants — KCM1/payroll,
  site/production boundaries, metadata/audit requirements, priority mapping, fleet tool
  governance.
- `KoreNet_Pipeline_Spec.pdf` / UCC variant — user input → agent routing → EventBus → data
  → response, security controls, JWT/HMAC/Fabric governance, accuracy clause.
- Browser page `kcm1.korenet.cloud` — currently shows a VIP vault-management surface rather
  than the payroll-readiness dashboard required above.

---

## 6. Limitations

- This document is a corrective addendum generated from available search/browser evidence.
  It does not directly patch the live site because no site-administration/write tool was
  exposed in this session.
- It deliberately avoids exposing sensitive payroll, bank account, or card credentials. It
  is intended for internal runbook correction and owner visibility only.
