# Eswatini Bank Investment Proposal — SZL Programme, Kingdom and Country Grants, AFRA AID, and National KoreNet Stack

> An evidence-qualified investment and infrastructure proposal for a regulated bank in
> the Kingdom of Eswatini considering a national-scale settlement, payment, and
> grant-distribution relationship with Kore Collective Pty Ltd and the
> KoreNation / KoreNet sovereign platform.

**Document reference:** KRN-ESWATINI-BANK-INVESTMENT-PROPOSAL-20261015-001
**Prepared:** 15 October 2026
**Proponent:** Kore Collective (Pty) Ltd, registration 2020/118214/07
**Brand:** KoreNation / KoreNet
**Prospective bank:** Eswatini Bank (SWIFT: SDSBSZMB) — and the Kingdom's participating
banking group
**Country:** Kingdom of Eswatini (ISO SZ / SWZ) — currency SZL (lilangeni)
**Status:** Confidential proposal; subject to definitive agreements, Central Bank of
Eswatini oversight, and the Kingdom's lawful approval processes

This pack combines the investment case, the SZL payment and grant programmes, the
national KoreNet stack deployment model on Microsoft Azure, and the host-to-host
banking connectivity specification in one review document.

Nothing in this pack opens an account, commits or disburses grant funds, creates a
deposit, proves funds, issues a credential, or authorises a payment, drawdown,
settlement, vault placement, or other movement of value. All financial actions remain
subject to human mandate, Bank controls, regulator approvals, and definitive legal
agreements.

---

## Part I — Executive Investment Proposal

### 1. The proposition

KoreNation proposes that the Bank act as the **settlement and distribution bank for the
Kingdom of Eswatini's KoreNet programme**: a prefunded, evidence-driven financial stack
that carries SZL payments, country and kingdom grant disbursements, and AFRA AID aid
flows on a single governed platform hosted on Microsoft Azure.

The Bank's role, in summary:

- Hold programme liquidity in regulated accounts under the Bank's core ledger, which
  remains the authoritative record of funds held.
- Execute authenticated SZL payment instructions — payroll, beneficiary, supplier,
  grant and aid disbursements — through host-to-host and API channels.
- Originate statements, acknowledgements, and credit advices (MT940/camt.053,
  MT910/camt.054, pain.002) that the KoreNet platform consumes as the only recognised
  evidence of settlement.
- Operate maker-checker execution with KoreNet's fail-closed controls, LICK-signed
  audit events, and correlation-ID traceability on every instruction.

KoreNet's role:

- Provide the full sovereign stack — payment instructions, settlement orchestration,
  UETR-tracked SWIFT gpi cross-border flows, treasury and nostro visibility,
  reconciliation, compliance screening, and grant distribution — as an Azure-hosted
  national deployment.
- Prefund agreed operational liquidity and grant tranches under definitive agreements.
- Deliver audit-grade evidence packs for every programme tranche.

### 2. Why this proposal, and why now

The SZL corridor is already live on KoreNet rails. Two Eswatini payments have been
instructed and settled through the platform:

| Payment | Beneficiary | Bank | Amount | UETR | Status |
|---|---|---|---|---|---|
| `SIBUKO-ACRES` | SIBUKO ACRES (PTY) LTD, acct 77402012822, branch 770001 | Eswatini Bank (SDSBSZMB) | SZL 4,500,000.00 | `1ec87c6e-bb98-55ff-a71d-e79dca389fa3` | POSTED / INTERBANK_SETTLED |
| `DLAMINI-NF` | Mrs. Ndafudha F. Dlamini | Swazi Bank (SDSBSZMB) | SZL 2,500,000.00 | `de97ae67-8fd8-55a3-9344-978fbb8e0776` | POSTED / INTERBANK_SETTLED |

Both legs settled 2026-10-02, carry valid bank UETRs, and are projected in the KoreNet
payment-finality state machine at `INTERBANK_SETTLED`. The corridor works; the proposal
is to formalise and scale it into a national programme.

### 3. What the Bank is asked to consider

1. **Settlement bank mandate** — host the programme's SZL operational and grant
   accounts under definitive prefunded-account agreements.
2. **Grant distribution agency** — act as paying agent for the country grant and
   kingdom grant tranches described in Part II.
3. **AFRA AID channel bank** — act as the regulated distribution channel for AFRA AID
   benefit disbursements to enrolled beneficiaries.
4. **National stack partnership** — host-side participant in the national KoreNet
   deployment (Part III), including host-to-host connectivity (Part IV).

No commitment is created by review, discussion, or acknowledgement of this document.

---

## Part II — The SZL Programme Proposals

### 4. SZL payment and settlement programme

A standing prefunded SZL facility at the Bank carries:

- **Beneficiary and payroll payments** — the corridor already proven by the
  SIBUKO-ACRES and DLAMINI-NF settlements above.
- **Supplier and trade payments** — domestic SZL and cross-border legs into ZAR/USD
  corridors already operated by KoreNet (SAMOS RTGS, SWIFT, RTC, PayShap).
- **Grant and aid disbursement** — bulk credit files originating from the KoreNet
  stack, executed by the Bank under maker-checker, with statement evidence returned
  for reconciliation.

Every instruction is UETR-tracked end to end, screened for fraud/AML before dispatch,
and reported to the finality ledger. No payment is represented as settled on technical
receipt alone — only bank-originated evidence advances a payment in the state machine.

### 5. Country grant programme — Kingdom of Eswatini

A conditional country grant proposal for Eswatini already exists in the KoreNation
programme registry (pack `korenet.country-grant-proposal-pack/v1`, generated
2026-08-13):

| Parameter | Value |
|---|---|
| Country | Eswatini (SZ / SWZ), capital Mbabane |
| Central bank | Central Bank of Eswatini |
| Currency | SZL |
| Proposed grant | USD 50,000,000,000.00 |
| Local equivalent (configured FX 18.5) | SZL 925,000,000,000.00 |
| Status | CONDITIONAL PROPOSAL — no funds committed or disbursed |

Under this proposal the Bank would act as **distribution bank** for tranche releases:
each tranche is prefunded to the programme account, disbursed by bulk credit file, and
evidenced by bank statements the platform reconciles line-by-line. Tranche structure,
conditions precedent, eligible programmes, and reporting cadence are fixed in the
definitive grant agreement — not in this document.

### 6. Kingdom grant programme

A parallel proposal for a **Kingdom grant tranche** addressed to the Crown's designated
instrumentality — funding royal and kingdom-level development priorities (royal
establishments, national ceremonial and cultural programmes, kingdom infrastructure)
through the same governed channel:

- Same evidence discipline: no disbursement without prefunding, mandate, and
  reconciliation.
- Ring-fenced sub-account at the Bank, separately reported.
- Amount, instrument, and conditions precedent to be set by the Kingdom's lawful
  authority in the definitive agreement.

The Kingdom grant is additive to, and separately accounted from, the country grant.

### 7. AFRA AID aid programme

AFRA Global's aid programme (**AFRA AID**) proposes benefit disbursements — income
support, healthcare access, education support — to enrolled Eswatini beneficiaries
through the citizen-package model:

- Enrolment and entitlement live in the AFRA programme registry; the KoreNet stack
  produces the payment files; the Bank executes and returns statement evidence.
- Benefit files carry per-beneficiary UETRs and end-to-end IDs so each disbursement is
  traceable from programme decision to beneficiary credit.
- Participation is free at the point of access; no enrolment promise is made from
  population figures alone. Benefit scale, eligibility and funding source are fixed
  per tranche under the AFRA governance instruments.

### 8. Funding model

Following the KoreNation bank-funding convention, let **F** be the amount required to
remain available for approved operational and programme use:

| Component | Formula | Proposed treatment |
|---|---|---|
| Operational funding | F | Available only for agreed payments, programme costs, fees, and authenticated obligations |
| Bank allocation | 15% × F | Proposed commercial allocation, released only as definitive agreements specify |
| Kore allocation | 15% × F | Proposed KCPL/Kore allocation on the same basis |
| Total initial funding | 130% × F | Operational amount plus both proposed allocations |

Programme tranches (country grant, kingdom grant, AFRA AID) are funded separately from
F, each under its own mandate. No allocation or tranche is represented as available
until statement evidence is issued by the Bank and reconciled.

---

## Part III — National KoreNet Stack on Microsoft Azure

### 9. What "full KoreNet stack for the country" means

A dedicated national deployment of the KoreNet sovereign stack, operated for the
Kingdom of Eswatini and its participating banks:

| Layer | Component | Function |
|---|---|---|
| Identity & authority | KoreID, LICK signing, governance gates | Sovereign identity for agents/instructions; HMAC-signed auditable events; confirmation-phrase + PNR gating on every state-changing financial action |
| Payment orchestration | KoreNet.API + payment interceptor | Instruction intake, immutable paypack artifacts (SHA-256 verified before dispatch), fraud/AML screening, state-machine execution |
| Settlement rails | Universal Settlement, RTN, SAMOS/RTGS bridge, SWIFT, RTC, PayShap | Domestic and cross-border settlement with per-leg UETRs |
| Finality | PaymentFinality state machine | Ordered chain INITIATED → … → ECONOMICALLY_FINAL; advances only on real bank evidence; fail-closed |
| Ledger & reconciliation | Fabric settlement ledger, payment instructions, recon engine | Authoritative programme ledger, per-line statement reconciliation, exception queueing |
| Treasury & nostro | Treasury service, nostro visibility, corridor scoring | Funding accounts, nostro positions, corridor cost/routing decisions |
| Compliance | KYC/AML intelligence, sanctions screening, Sentinel escalation | Screening before dispatch; KRPT escalation tiers; audit-ready evidence packs |
| Aid & grants | AFRA AID disbursement engine, grant tranche manager | Bulk benefit files, tranche conditions, beneficiary traceability |
| Comms & observability | EventBus, Teams/Graph alerts, dashboards | Real-time operational telemetry and governed alerting |
| Agent fleet | 40+ governed agents | Monitoring, recon, corridor, ledger and settlement intelligence under MACHINE LAW caps (kill-switch supreme, arm ≠ launch) |

### 10. Azure hosting model

| Aspect | Proposal |
|---|---|
| Cloud | Microsoft Azure — production landing zone under a KoreNet-operated subscription, optionally a dedicated Eswatini programme subscription |
| Region | South Africa North (Johannesburg) primary for SADC latency and regional data residency; paired-region DR posture subject to Kingdom data-sovereignty direction |
| Compute | Azure Kubernetes Service (AKS) — the same fleet profile running KoreNet production today (the corridor payments in §2 ran on `akskoreneet`) |
| Data | Azure SQL (programme ledger, payment instructions, finality), Azure Storage for artifacts/evidence packs, Key Vault for all secrets (no inline credentials anywhere in the stack) |
| Messaging | Azure Service Bus + Event Grid (EventBus backbone), Redis cache for tracker/session state |
| Edge | Application Gateway/WAF ingress, private endpoints for PaaS, mTLS on service-to-service and bank-facing channels |
| Identity | Entra ID workload identity; per-agent certificates; unified fleet JWT contract (issuer `auth.korenet.cloud`, audience `korenet-fleet`, RS256) |
| Observability | Azure Monitor/Log Analytics + platform dashboards; KRPT-triggered alerting routed to Teams and EventBus |
| Governance | Kill-switch and PNR gates remain absolute; owner controls supreme; every financial action LICK-signed, correlationID-tagged, revokable |

Deployment is infrastructure-as-code (Helm umbrella charts + Azure DevOps pipelines),
with a staging namespace for the Kingdom programme before any production cutover.

---

## Part IV — Host-to-Host Connectivity

### 11. Channels

Two complementary channels are proposed; the Bank may adopt either or both.

**A. Secure file channel (batch) — SFTP/EBICS-style host-to-host**

- KoreNet exposes a dedicated H2H endpoint per environment; the Bank's host uploads and
  collects files over mutually authenticated SFTP (or EBICS where the Bank's H2H server
  prefers it), with pinned host keys and per-environment credentials in Key Vault.
- Outbound (KoreNet → Bank): ISO 20022 `pain.001.001.09` credit-transfer files (or MT101
  where required) — bulk beneficiary/payroll/grant/aid disbursements.
- Inbound (Bank → KoreNet): `pain.002` status reports per file and per item; MT940 or
  `camt.053` statements (intraday `camt.052` optionally); MT910/`camt.054` credit
  advices for grant and aid credits.
- File naming, scheduling windows, and cut-off times fixed in the operating schedule.
- A file is instruction only — settlement is recognised solely from the Bank's status
  reports and statement evidence.

**B. API channel (real-time)**

- `POST /api/v1/samos/submit` and equivalents for single urgent instructions;
  OAuth2/mTLS, bearer JWT, idempotency keys, correlation IDs on every call.
- Webhook/Service-Bus callbacks (or polled status endpoints) for `pain.002`-equivalent
  state changes and credit notifications in near-real-time.

### 12. Message flow (per instruction)

```
KoreNet paypack (SHA-256 sealed)
   → compliance/fraud-AML screen
   → pain.001 file or API instruction → Bank host
   → Bank maker-checker execution
   → pain.002 / status callback        (acceptance evidence)
   → MT940/camt.053 + MT910/camt.054   (settlement evidence)
   → KoreNet finality engine advances: INTERBANK_SETTLED → … → ECONOMICALLY_FINAL
```

Every leg carries its UETR in `end_to_end_id` so SWIFT gpi tracking, statements, and
the finality ledger reconcile on one identifier.

### 13. Security and controls

- mTLS with pinned certificates; IP allow-listing; per-channel service accounts.
- LICK signature on every KoreNet-originated instruction; Bank-side digital signature
  or EBICS order signatures on H2H files.
- Maker-checker at the Bank; confirmation-phrase + PNR gate at KoreNet; kill-switch
  supreme on both sides.
- Full audit trail retained by both parties; evidence packs per tranche and per
  disputed item.

---

## Part V — Governance, Conditions and Next Steps

### 14. Conditions precedent (indicative)

- Definitive agreements: settlement-bank mandate, prefunded-account agreement, grant
  agency agreement, AFRA AID channel agreement, H2H operating schedule.
- Central Bank of Eswatini no-objection/licence confirmations for programme scope.
- Kingdom authority instrument for the kingdom grant tranche.
- KoreNet PNR readiness and kill-switch clear for each tranche activation.
- Bank-side BCP and evidence-format conformance test (one test file each direction
  before go-live).

### 15. Proposed sequencing

1. Bank review and Q&A on this pack.
2. Term sheet — scope, funding basis, allocations, tranche schedule.
3. H2H conformance test on a non-value file.
4. Pilot tranche (beneficiary payments) → statement reconciliation sign-off.
5. Grant/aid tranche activation under definitive agreements.

### 16. Caveats

- All grant figures are conditional proposals; nothing herein commits, reserves, or
  disburses funds.
- The FX figure (18.5) is the registry's configured planning rate, not a dealing rate.
- Corridor evidence in §2 describes completed SZL settlements already executed on
  KoreNet rails — it demonstrates the channel, not any commitment by the Bank.
- This document creates no rights or obligations; binding terms exist only in executed
  agreements.

---

*Prepared for review by the prospective Bank's executive, compliance, and technology
teams. Queries may be routed through the KoreNet operations channel under reference
KRN-ESWATINI-BANK-INVESTMENT-PROPOSAL-20261015-001.*
