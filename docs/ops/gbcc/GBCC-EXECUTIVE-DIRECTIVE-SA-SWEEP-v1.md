# GBCC EXECUTIVE DIRECTIVE

## South Africa Global Remediation Sweep v1

**Directive Reference:** GBCC-SA-SWEEP-2026-001
**Classification:** SOVEREIGN OPERATIONS — BINDING
**Effective Date:** Immediate
**Issued By:** KoreNet Sovereign Operations Authority
**Registration:** Kore Collective (Pty) Ltd — 2020/118214/07

---

## 1. SCOPE

This directive applies to **ALL South Africa payments ever processed** via KoreNet rails:

- **EFT** (BankservAfrica batch clearing)
- **RTC** (Real-Time Clearing)
- **SAMOS** (South African Multiple Option Settlement)
- **SWIFT** (MT103/MT202/MT910)
- **ISO 20022** (PACS.008/PACS.002)
- **PAYSHAP** (instant payments)
- **SASWITCH** (debit order/card)

Across all tenants, all banks, all value dates, all corridors.

---

## 2. MANDATE

### 2.1 Universal Reconciliation
Every SA transaction processed through KoreNet MUST be reconciled and classified into **exactly one** terminal state:

| Terminal State | Description |
|---|---|
| **SPENDABLE** | All blockers cleared, visibility enforced to customer |
| **VALID_COMPLIANCE_HOLD** | Lawful basis recorded, owner assigned, SLA active |
| **REVERSED** | Bankserv return with proof and reason code |
| **REJECTED / BANK_RETURN** | Bank rejection with official reason code |
| **UNDER_DOCUMENTED_REGULATORY_REVIEW** | Active regulatory review with evidence pack |
| **DATA_INTEGRITY_ERROR** | Explicit remediation tasks assigned |

### 2.2 No UNKNOWN States
No transaction may remain in an UNKNOWN or unclassified state. If a transaction cannot be deterministically classified, it MUST be classified as **DATA_INTEGRITY_ERROR** with explicit remediation steps documented.

### 2.3 Enforcement Actions
For any settled transaction not in SPENDABLE state:
1. **If lawfully completable:** Enforce visibility transitions to SPENDABLE with full audit trail
2. **If compliance-held:** Document lawful basis, assign owner, set SLA, generate evidence pack
3. **If bank-blocked:** Escalate with bank-grade evidence pack per GBCC bank profiles
4. **If data integrity issue:** Open case, assign remediation tasks, track to resolution

---

## 3. DETERMINISTIC REMEDIATION PIPELINE

All remediation MUST follow the 8-step deterministic pipeline in exact order:

1. **Settlement Proof Check** — Confirm settlement confirmation exists
2. **Bankserv Return Check** — Check for bank returns with reason codes
3. **GL Suspense Check** — Check for active GL suspense entries
4. **Compliance Hold Check** — Check for compliance flags with lawful basis
5. **Treasury Limit Check** — Check for unresolved treasury limits
6. **Posting Confirmation Check** — Verify posting against settlement
7. **Channel Sync Check** — Validate customer channel visibility
8. **Visibility Enforcement** — Promote to SPENDABLE if all clear

---

## 4. BLOCKER CLASSIFICATION (MANDATORY)

When a transaction is not SPENDABLE, it MUST carry exactly one blocker classification:

| Blocker | Description |
|---|---|
| VALID_COMPLIANCE_HOLD | Lawful compliance hold with documented basis |
| GL_SUSPENSE | Funds parked in suspense/holding account |
| BANK_RETURN | Bankserv/bank rejection with reason code |
| VALUE_DATE_WINDOW | Value date not yet reached |
| CHANNEL_SYNC_FAILURE | Posting confirmed but channel not updated |
| TREASURY_LIMIT | Treasury/prefunding limit exceeded |
| POSTING_DELAY_BANK | Settlement confirmed, posting not confirmed |
| DATA_INTEGRITY_ERROR | Missing data requiring manual remediation |

---

## 5. GBCC BANK PROFILES (ENFORCEMENT)

Per-bank risk classifications and escalation timings:

| Bank | Risk Class | SLA Posting Max | Early Escalation |
|---|---|---|---|
| FNB (ZA) | HIGH | 6h | ENABLED |
| ABSA (ZA) | MEDIUM | 24h | — |
| CAPITEC (ZA) | VERY_HIGH | 2h | IMMEDIATE |
| DEUTSCHE BANK (DE) | MEDIUM_LOW | 24h | — |
| ABN AMRO (NL) | LOW | 36h | — |
| JPMORGAN (US) | MEDIUM | 6h | ENABLED |
| CITIBANK (US) | HIGH | 24h | — |

---

## 6. REQUIRED DELIVERABLES

1. **Portfolio Reconciliation Report** — Full state of all SA transactions
2. **Blocker Classification Table (CSV)** — Every non-SPENDABLE transaction classified
3. **Escalation Matrix** — Bank + owner + SLA + escalation stage
4. **Evidence Packs** — PDF/ZIP per case with raw payloads, logs, timestamps
5. **Final SA Portfolio Health Score** — Dashboard metric
6. **Ongoing Daily/Weekly Sweeps** — Automated via Logic Apps

---

## 7. OPERATIONAL OWNERS AND SLA

| Role | Owner | SLA |
|---|---|---|
| Sweep Execution | KoreNet SA Operations | Daily at 06:00 SAST |
| Backlog Sweep | KoreNet SA Operations | Weekly (Saturday 02:00 SAST) |
| Case Escalation | SA Treasury + Ops | Per GBCC bank profile SLA |
| Compliance Review | KoreNet Compliance | Per flag SLA (default 72h) |
| Regulatory Readiness | GBCC Authority | Human-gated (bryan@korenet.cloud) |
| Evidence Pack Generation | Automated (Logic App) | On case creation/status change |

---

## 8. ESCALATION CADENCE

Sentinel 6-tier escalation applies to all SA transactions:
- **Tier 0:** Observation (24h)
- **Tier 1:** Technical Nudge (48h)
- **Tier 2:** Operations Escalation (72h)
- **Tier 3:** Compliance Notice (120h)
- **Tier 4:** Executive Notice (168h)
- **Tier 5:** Regulatory Readiness (human gate required)

---

## 9. GOVERNANCE

- GBCC decisions are **binding instructions**, not recommendations
- Automation executes first; explanations come later
- Banks adapt — or they are routed around
- All actions are append-only, auditable, and correlation-ID tracked
- No silent failures permitted

---

## 10. SIGNATURE

**KoreNet Sovereign Operations Authority**
Kore Collective (Pty) Ltd
Registration: 2020/118214/07

_This directive is effective immediately and remains in force until superseded._

---

*Generated by KoreNet GBCC Authority System*
*Document Version: 1.0*
