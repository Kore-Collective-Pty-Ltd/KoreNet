# FNB Corporate Banking Integration
## Board Presentation — Approval Request

**Kore Collective (Pty) Ltd**  
**Date:** March 2026  
**Presenter:** CTO / Chief Technology Officer  
**Classification:** BOARD CONFIDENTIAL  
**Version:** 7.7.7  

---

## Slide 1: Executive Summary

### FNB Corporate Banking Integration — Board Approval Request

**Objective:** Obtain Board approval to proceed with FNB Open Banking API integration for KoreNet payment processing.

**Current State:**
- KoreNet processes payments via multiple banking rails (SWIFT, PASA, Wise, Correspondent Banking)
- FNB integration will add direct corporate banking connectivity for ZAR domestic payments
- Current production readiness: **38%** — significant compliance and infrastructure gaps identified

**Request:**
- **Budget:** R11.2M (~$700K USD) across 4 phases over 12-14 weeks
- **Board Resolution:** Authorize CEO to execute FNB outsourcing agreement and allocate funds
- **DPO Appointment:** Designate Data Protection Officer for POPIA compliance

**Strategic Alignment:** Direct FNB integration reduces settlement times from T+2 to T+0 for domestic ZAR payments, eliminates intermediary costs, and positions KoreNet as a licensed Open Banking participant.

---

## Slide 2: Why FNB Integration

### Strategic Rationale

| Benefit | Current State | With FNB Integration | Impact |
|---------|--------------|---------------------|--------|
| **Settlement Speed** | T+1 to T+2 (via intermediaries) | T+0 (real-time via PASA) | 95% faster |
| **Transaction Cost** | R45-R120 per payment | R8-R25 per payment | 75% reduction |
| **Payment Visibility** | Limited (no direct bank connection) | Full UETR tracking + real-time status | Complete visibility |
| **Compliance** | Manual reconciliation | Automated daily reconciliation + SARB compliance | Regulatory alignment |
| **Operational Risk** | Multiple intermediary dependencies | Direct bank API integration | Single point of integration |

### Projected Annual Savings

| Cost Category | Current Annual Cost | Projected Annual Cost | Savings |
|--------------|--------------------|--------------------|---------|
| Payment processing fees | R3.6M | R900K | R2.7M |
| Manual reconciliation labour | R1.2M | R200K (automated) | R1.0M |
| Settlement delays (opportunity cost) | R2.4M | R400K | R2.0M |
| Intermediary platform fees | R1.8M | R0 | R1.8M |
| **Total Annual Savings** | | | **R7.5M** |

---

## Slide 3: Current Compliance Assessment

### 7-Layer Architecture Gap Analysis

```
LAYER  AREA                    SCORE    STATUS
─────  ──────────────────────  ───────  ──────────────
  L1   Infrastructure          45%      ⚠️  PARTIAL
  L2   Data & Audit            55%      ⚠️  PARTIAL
  L3   Bank Integration        25%      🔴 CRITICAL
  L4   Technical Architecture  50%      ⚠️  PARTIAL
  L5   Security                35%      ⚠️  PARTIAL
  L6   Compliance (FICA/POPIA) 15%      🔴 CRITICAL
  L7   Business Approval        0%      🔴 CRITICAL
─────  ──────────────────────  ───────  ──────────────
       OVERALL                 38%      🚫 NOT READY
```

### Critical Blockers (Must Resolve Before Production)

1. **No mTLS Certificate** — FNB requires mutual TLS for API authentication
2. **No FICA Implementation** — Beneficiary verification not implemented (criminal liability)
3. **No POPIA Registration** — Not registered with Information Regulator (R10M+ fine risk)
4. **No Board Approval** — This presentation addresses this gap
5. **No FNB Outsourcing Agreement** — Required under Banks Act 94 of 1990

---

## Slide 4: Risk Analysis

### Current Risk Profile

| Risk ID | Risk Description | Likelihood | Impact | Risk Score | Mitigation |
|---------|-----------------|-----------|--------|-----------|-----------|
| R-001 | **FICA non-compliance** — Processing payments without beneficiary verification | HIGH (90%) | CRITICAL — Criminal liability | **9.0/10** | Implement FICA pipeline before any FNB payment |
| R-002 | **FNB rejection** — Missing mTLS = no API access | HIGH (80%) | HIGH — Project failure | **8.0/10** | Priority P0 — mTLS implementation in Week 1 |
| R-003 | **SARB audit finding** — Non-compliant audit trail | MEDIUM (50%) | HIGH — R5M+ fine | **5.0/10** | Deploy WORM storage (Layer 1 remediation) |
| R-004 | **Data breach** — Unencrypted PII in transit | MEDIUM (40%) | CRITICAL — R10M fine + reputation | **4.0/10** | TLS 1.3 + field-level encryption |
| R-005 | **Operational outage** — No DR plan tested | MEDIUM (30%) | HIGH — SLA breach | **3.0/10** | BCP test within 6 months |

### Risk Trajectory

| Metric | Current | After Phase 1 | After Phase 4 |
|--------|---------|--------------|--------------|
| **Overall Risk Score** | 9.2/10 | 5.5/10 | 2.8/10 |
| **Compliance Rating** | 15% | 60% | 95% |
| **Production Readiness** | 38% | 65% | 95% |

---

## Slide 5: 4-Phase Remediation Roadmap

### Phase 1: Critical Blockers (Weeks 1-4) — R3.5M

**Goal:** Unblock FNB integration process

| # | Task | Owner | Duration | Budget |
|---|------|-------|----------|--------|
| 1 | Implement mTLS for FNB integration | Engineering Lead | 3 weeks | R960K |
| 2 | Execute FNB outsourcing agreement | Legal Counsel | 2 weeks | R640K |
| 3 | Complete FICA compliance implementation | Compliance Officer | 4 weeks | R1.3M |
| 4 | Obtain penetration test from approved vendor | CISO | 2 weeks | R640K |

### Phase 2: Infrastructure Hardening (Weeks 3-7) — R2.2M

**Goal:** Meet infrastructure security requirements

| # | Task | Owner | Duration | Budget |
|---|------|-------|----------|--------|
| 5 | Configure private endpoints (disable public access) | Infrastructure Engineer | 2 weeks | R640K |
| 6 | Deploy ExpressRoute to FNB | Infrastructure Engineer | 4 weeks | R960K |
| 7 | Configure 7-year immutable audit storage (SARB) | Data Architect | 2 weeks | R640K |

### Phase 3: Compliance & Governance (Weeks 5-10) — R3.2M

**Goal:** Achieve full regulatory compliance

| # | Task | Owner | Duration | Budget |
|---|------|-------|----------|--------|
| 8 | POPIA registration & DPO appointment | Compliance Officer | 4 weeks | R960K |
| 9 | SARB Circular 9 compliance attestation | Compliance Officer | 3 weeks | R640K |
| 10 | Prepare business case (ROI/TCO analysis) | CFO/Business Analyst | 3 weeks | R640K |
| 11 | Obtain Board approval for go-live | CFO | 2 weeks | R960K |

### Phase 4: Production Readiness (Weeks 8-12) — R2.2M

**Goal:** Pass FNB production readiness review

| # | Task | Owner | Duration | Budget |
|---|------|-------|----------|--------|
| 12 | FNB sandbox validation (10 test payments) | Engineering Lead | 3 weeks | R640K |
| 13 | Deploy API Gateway (Azure APIM) with rate limiting | DevOps Engineer | 2 weeks | R480K |
| 14 | Implement SAST/DAST in CI/CD pipeline | DevOps Engineer | 2 weeks | R480K |
| 15 | FNB UAT sign-off & production credentials | FNB Relationship Manager | 2 weeks | R320K |
| 16 | Final Board go-live sign-off | Board | 1 week | R320K |

---

## Slide 6: Financial Impact Analysis

### 3-Year Cost-Benefit Analysis

| Year | Investment | Operational Savings | Net Benefit | Cumulative |
|------|-----------|-------------------|------------|-----------|
| **Year 1** | R11.2M (implementation) + R2.4M (ops) | R7.5M | -R6.1M | -R6.1M |
| **Year 2** | R2.4M (ops) | R8.2M (10% growth) | +R5.8M | -R0.3M |
| **Year 3** | R2.4M (ops) | R9.0M (10% growth) | +R6.6M | +R6.3M |
| **Total** | **R18.4M** | **R24.7M** | **+R6.3M** | |

### Key Financial Metrics

| Metric | Value |
|--------|-------|
| **Net Present Value (NPV)** | R5.2M (at 12% discount rate) |
| **Internal Rate of Return (IRR)** | 42% |
| **Payback Period** | 25 months |
| **3-Year TCO** | R18.4M |
| **3-Year ROI** | 34% |

### Monthly Operational Costs (Post Go-Live)

| Cost Item | Monthly Cost |
|-----------|-------------|
| Azure infrastructure (private endpoints, ExpressRoute, WORM storage) | R85K |
| LexisNexis/Refinitiv screening licences | R42K |
| Compliance staff (1x DPO, 0.5x Compliance Analyst) | R55K |
| Penetration testing (annual, amortized) | R18K |
| **Total Monthly** | **R200K** |

---

## Slide 7: Governance Structure

### Approval Tracking Matrix

| Layer | Approval Area | Approver | Status | Target Date |
|-------|-------------|----------|--------|-------------|
| L1 | Infrastructure Security | CTO | ⚪ PENDING | Week 7 |
| L2 | Data Protection & Audit | DPO | ⚪ PENDING | Week 7 |
| L3 | FNB Integration (mTLS) | FNB Integration Team | 🔴 BLOCKED | Week 10 |
| L4 | Technical Architecture | CTO | ⚪ PENDING | Week 9 |
| L5 | Security (Pentest) | CISO | 🔴 BLOCKED | Week 8 |
| L6 | Compliance (FICA/POPIA) | CCO | 🔴 BLOCKED | Week 10 |
| L7 | Business Approval | **Board** | 🔴 **THIS MEETING** | **Today** |

### Steering Committee

**Proposed Meeting Cadence:** Weekly (60 minutes)

| Role | Name | Responsibility |
|------|------|---------------|
| Executive Sponsor | CEO | Strategic direction, budget authority |
| Technical Lead | CTO | Layers 1, 4 — infrastructure & architecture |
| Security Lead | CISO | Layer 5 — security controls |
| Compliance Lead | CCO | Layers 6 — FICA, POPIA, SARB |
| Finance Lead | CFO | Layer 7 — business case, ROI |
| FNB Liaison | FNB RM (TBD) | Layer 3 — bank integration |
| Project Manager | PM (TBD) | Timeline, deliverables, risk |

---

## Slide 8: Regulatory Landscape

### South African Regulatory Requirements

| Regulation | Obligation | Penalty for Non-Compliance | KoreNet Status |
|-----------|-----------|---------------------------|---------------|
| **FICA** (Act 38 of 2001) | Customer due diligence, beneficiary verification, STR filing | Criminal prosecution + R100M fine | 🔴 NOT IMPLEMENTED |
| **POPIA** (Act 4 of 2013) | Data protection, consent management, breach notification | R10M fine or imprisonment | 🔴 NOT REGISTERED |
| **SARB Circular 9/2020** | Immutable audit trail, daily reconciliation, settlement finality | Operating licence revocation | ⚠️ PARTIAL |
| **Banks Act** (Act 94 of 1990) | Outsourcing agreement, BCP, system availability | Project cancellation | 🔴 NO AGREEMENT |

### International Standards (FNB-Required)

| Standard | Requirement |
|---------|------------|
| **PCI-DSS** | Payment card data protection (if card payments involved) |
| **ISO 27001** | Information security management system |
| **ISO 20022** | Financial messaging standard (SWIFT/PACS) |
| **FATF Recommendations** | Anti-money laundering and counter-terrorist financing |

---

## Slide 9: Alternative Approach — Sandbox Pilot

### If Full Production Timeline (12-14 Weeks) Is Too Aggressive

**Sandbox-Only Pilot:** 4-6 weeks, R2.4M

| Phase | Task | Duration | Budget |
|-------|------|----------|--------|
| A | Implement mTLS + FNB sandbox integration | 3 weeks | R1.3M |
| B | Minimal FICA implementation (basic verification) | 2 weeks | R640K |
| C | Run 30-day pilot with < R100K test transactions | 4 weeks | R320K |
| D | Compile pilot results for Board + FNB production approval | 1 week | R160K |

**Pilot Success Criteria:**
- 10 successful sandbox payments with full audit trail
- Zero mTLS connection failures over 7 consecutive days
- Beneficiary verification response time < 3 seconds
- Daily reconciliation accuracy ≥ 99.99%
- FNB sandbox team sign-off

**Pilot Outcome:**
- If successful: Proceed to full production (remaining R8.8M, 8-10 weeks)
- If issues found: Address findings before committing full budget

---

## Slide 10: Board Resolution — Requested Actions

### Proposed Board Resolution

The Board of Directors of Kore Collective (Pty) Ltd **RESOLVES THAT:**

**1. Budget Approval**
- Approve R11.2M capital expenditure for FNB Corporate Banking integration
- Approve R2.4M annual operational budget for ongoing compliance
- [ALTERNATIVE: Approve R2.4M for Sandbox Pilot phase only]

**2. FNB Outsourcing Agreement**
- Authorize the CEO to negotiate and execute the FNB Corporate Banking outsourcing agreement under Banks Act 94 of 1990
- Legal counsel to review all terms before execution

**3. Data Protection Officer**
- Appoint [NAME] as Data Protection Officer (DPO) per POPIA requirements
- DPO to complete POPIA registration with Information Regulator within 21 days

**4. Compliance Framework**
- Direct the CCO to achieve FICA compliance certification within 7 weeks
- Direct the CISO to commission penetration test from CREST-approved vendor within 2 weeks
- Establish weekly steering committee with CTO, CISO, CCO, CFO

**5. Risk Acceptance**
- Acknowledge current risk score of 9.2/10 and remediation plan to reduce to 2.8/10
- Accept residual risk of medium (2.8/10) upon completion of all 4 phases
- Require quarterly compliance status report to the Board

**6. Go-Live Authority**
- Authorize go-live ONLY after all Layer 1-6 approvals are documented and signed
- Require final Board confirmation before production traffic is enabled
- FNB production credentials to be activated only after Board sign-off

---

## Appendix A: Detailed Risk Register

| Risk ID | Category | Description | Likelihood | Impact | Inherent Score | Mitigation | Residual Score |
|---------|----------|-------------|-----------|--------|---------------|-----------|---------------|
| R-001 | Compliance | FICA non-compliance — criminal liability | 90% | Critical | 9.0 | FICA pipeline implementation | 2.0 |
| R-002 | Technical | FNB rejects integration (no mTLS) | 80% | High | 8.0 | P0 mTLS implementation | 1.5 |
| R-003 | Compliance | SARB audit — non-compliant audit trail | 50% | High | 5.0 | WORM audit storage | 1.0 |
| R-004 | Security | Data breach — unencrypted PII | 40% | Critical | 4.0 | TLS 1.3 + field encryption | 1.0 |
| R-005 | Operational | No DR plan — SLA breach | 30% | High | 3.0 | BCP test within 6 months | 1.5 |
| R-006 | Financial | Budget overrun > 20% | 25% | Medium | 2.5 | Phase-gated budget release | 1.5 |
| R-007 | Schedule | ExpressRoute provisioning delay | 40% | Medium | 2.0 | VPN fallback plan | 1.0 |
| R-008 | Vendor | LexisNexis integration delay | 20% | Medium | 1.5 | Alternative: Refinitiv | 0.5 |

---

## Appendix B: Competitive Landscape

| Feature | KoreNet (Today) | KoreNet (Post-FNB) | Competitors |
|---------|----------------|--------------------|-----------| 
| Direct FNB API | No | Yes | Stitch, Ozow |
| mTLS Security | No | Yes | Standard |
| T+0 Settlement | No | Yes (PayShap) | Stitch (PayShap) |
| FICA Automated | No | Yes | Ozow (partial) |
| 7-Year Audit Trail | No | Yes (WORM) | None (market first) |
| Multi-Rail (SWIFT+PASA+Crypto) | Yes | Yes | No competitor |
| Vault + Payment Integration | Yes | Yes | No competitor |

**KoreNet Differentiator:** Only platform combining FNB Open Banking + SWIFT MT103 + Blockchain rails + Vault management in a single sovereign platform with military-grade security (LICK authentication).

---

## Appendix C: Key Contacts

| Role | Responsibility | Status |
|------|---------------|--------|
| FNB Relationship Manager | Sandbox access, production approval, ExpressRoute coordination | TBD — Engage immediately |
| External Legal Counsel | FNB outsourcing agreement, POPIA compliance review | TBD — RFP this week |
| FICA/POPIA Consultant | Beneficiary verification design, DPO advisory | TBD — Engage Week 1 |
| Penetration Test Vendor (CREST) | Security assessment, vulnerability remediation | TBD — RFP this week |
| Azure Solutions Architect | ExpressRoute, private endpoints, DR testing | Microsoft account team |

---

**END OF BOARD PRESENTATION**

**Requested Board Action:** Vote on Resolution (Slide 10)

**Next Meeting:** Steering Committee — Week 1 after Board approval
