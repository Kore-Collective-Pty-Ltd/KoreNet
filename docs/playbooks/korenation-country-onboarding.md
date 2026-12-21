# KoreNation Country Onboarding Playbook

**Version**: 7.7.7
**Entity Type**: Country (Republics, Federations, States)
**Last Updated**: 2026-02-14

---

## 1. Overview

This playbook covers the end-to-end onboarding process for **Country** entities (republics, federations, states with elected government structures) into the KoreNation sovereign platform.

### Approval Chain
- **Government only**: Ministry of Finance + Central Bank + National Regulator

### Identity & Signing Authority
- National PKI / Government CA / Central Bank CA

### RBAC Model
- Ministerial RBAC (MoF, Central Bank, Regulator, GovOps, TreasuryOps)

---

## 2. System Context Diagram

```mermaid
graph TB
    subgraph External
        A[nations.korenet.cloud] -->|Public Intake| B[Application Portal]
        C[Applicant Nation] -->|Submit| A
    end
    subgraph KoreNation Control Plane
        B --> D[Verification Engine]
        D --> E[Admin Review Console]
        E --> F[Provisioning Orchestrator]
        F --> G[Nation Tenant]
    end
    subgraph Nation Tenant
        G --> H[nation.korenet.cloud/country]
        G --> I[admin.country.korenet.cloud]
        G --> J[IAM / RBAC]
        G --> K[Modules & Capabilities]
    end
    subgraph Data Plane
        L[(country_applications DB)]
        M[(nation_tenants DB)]
        N[(sovereign_audit_log)]
    end
    D --> L
    F --> M
    E --> N
```

## 3. Control Plane / Data Plane

```mermaid
graph LR
    subgraph Control Plane
        CP1[API Gateway - KoreNet.API]
        CP2[Verification Engine]
        CP3[Provisioning Orchestrator]
        CP4[IAM Service]
        CP5[Policy Engine - SSP/SGCP]
        CP6[Workflow Orchestrator]
    end
    subgraph Data Plane
        DP1[(country_applications)]
        DP2[(country_application_documents)]
        DP3[(nation_tenants)]
        DP4[(nation_tenant_roles)]
        DP5[(nation_tenant_credentials)]
        DP6[(nation_sovereign_audit_log)]
    end
    CP1 --> CP2
    CP1 --> CP3
    CP3 --> CP4
    CP5 --> CP6
    CP2 --> DP1
    CP2 --> DP2
    CP3 --> DP3
    CP4 --> DP4
    CP4 --> DP5
    CP5 --> DP6
```

## 4. Approval Flow (Country)

```mermaid
sequenceDiagram
    participant Applicant
    participant Portal as nations.korenet.cloud
    participant VE as Verification Engine
    participant Admin as Admin Console
    participant GovReviewer as GovOps Reviewer
    participant PO as Provisioning Orchestrator

    Applicant->>Portal: POST /api/nation/apply/country
    Portal->>VE: Verify (DNS, email, sanctions, certs)
    VE-->>Portal: Risk Score + Validation Result
    Portal-->>Applicant: Tracking Token

    Admin->>Admin: Review Country Queue
    GovReviewer->>Admin: Assign Reviewer
    GovReviewer->>Admin: Approve (Government Chain)
    Admin->>PO: Trigger Provisioning

    PO->>PO: Create Tenant
    PO->>PO: Provision RBAC (Ministerial)
    PO->>PO: Issue Credentials (JWT, mTLS, Signing Key)
    PO-->>Admin: Tenant Ready
    Admin-->>Applicant: Activation Notification
```

## 5. Trust Roots (Country)

```mermaid
graph TD
    A[Government CA Root] --> B[National PKI]
    A --> C[Central Bank CA]
    B --> D[Ministry of Finance Cert]
    B --> E[Regulator Cert]
    C --> F[Central Bank Operations Cert]

    style A fill:#1a5276,color:#fff
    style B fill:#2874a6,color:#fff
    style C fill:#2874a6,color:#fff
```

---

## 6. External Intake

### Application Portal
- **URL**: `https://nations.korenet.cloud/apply`
- **Entity Selection**: Country
- **Required Fields**:
  - Legal name, short name, jurisdiction, capital
  - Official domains (gov, finance, central bank)
  - Contact matrix (ops, treasury ops, escalation, management)
  - Ministry list (MoF, Central Bank, Regulator)
  - Constitutional model (federal/unitary)
  - Elections authority (optional)
  - Requested capabilities/modules
  - IP ranges for allowlisting

### API Intake
- **Endpoint**: `POST /api/nation/api/onboard`
- **Security**: mTLS + signed payload (HMAC-SHA256)
- **Idempotency**: Via `IdempotencyKey` header

---

## 7. Verification

The verification engine performs the following checks:

| Check | Description | Output |
|-------|------------|--------|
| DNS TXT | `_korenation-verify.{domain}` TXT record | pass/pending |
| Email Domain | Contact email matches official domain | pass/warning |
| Certificate Chain | Gov CA / National PKI chain validation | pass/fail |
| Sanctions Screening | OFAC/UN/EU sanctions list check | pass/fail |
| Duplicate Detection | Existing application check | pass/warning |
| Authority Documents | Upload verification | pass/warning |
| Risk Scoring | Aggregate risk score (0-100) | score |

### Verification Outcomes
- **pass**: Proceed to review
- **manual_review**: Requires human review
- **reject**: Application blocked

---

## 8. Provisioning

On validation, the provisioning orchestrator creates:

1. **Nation Tenant**
   - Portal: `{nation}.korenet.cloud`
   - Admin Portal: `admin.{nation}.korenet.cloud`
   - Registry entry in `nation.korenet.cloud` directory

2. **Onboarding Sites**
   - Nation onboarding: `nation.korenet.cloud/{nation}/onboarding`
   - User onboarding: `nation.korenet.cloud/{nation}/users/onboarding`

---

## 9. IAM Templates (Country)

| Role | Category | Permissions |
|------|----------|------------|
| MoF Admin | Ministerial | treasury.admin, budget.approve, fiscal.manage, reporting.full |
| MoF Operator | Ministerial | treasury.operate, budget.view, fiscal.view, reporting.view |
| Central Bank Admin | Ministerial | monetary.admin, reserves.manage, rates.set, interbank.admin |
| Central Bank Operator | Ministerial | monetary.view, reserves.view, rates.view, interbank.operate |
| Regulator Admin | Ministerial | compliance.admin, sanctions.manage, licensing.admin |
| Regulator Auditor | Ministerial | compliance.audit, sanctions.view, licensing.view |
| GovOps | Operations | operations.manage, incident.manage, monitoring.full |
| TreasuryOps | Operations | treasury.operate, liquidity.manage, settlement.manage |
| Read-Only | Audit | all.view |
| Audit | Audit | all.view, audit.export, compliance.report |

---

## 10. Credential Policies

| Credential | Validity | Trust Root |
|-----------|----------|------------|
| JWT | 7 days (configurable) | Government |
| mTLS Certificate | 1 year | Government |
| Sovereign Signing Key | 2 years | Government CA |

---

## 11. Reporting

- Operational reports
- Treasury/liquidity reports
- Compliance/regulatory exports (parliamentary/regulatory pack)
- Subscriptions: scheduled email, dashboard, API, threshold alerts

---

## 12. Optional Modules

- National Liquidity Sentinel
- Treasury Orchestration
- National Reporting Hub
- Identity Federation (eID / national ID)
- National Sanctions/Risk Engine
- Cross-Border Routing Connectors
- Reconciliation & Ledger Sync

Each module: self-registers, exposes metrics, has kill-switch + rollback, emits audit logs.

---

## 13. Monitoring

- SLOs: availability (99.95%), latency (99%), error rate (99.9%)
- Identity anomaly metrics
- Config drift detection
- Integration health scoring

---

## 14. Go-Live Gates

1. All verification checks pass or manually approved *(mandatory: manual
   approval on a failed check is an explicit risk-acceptance decision —
   role: GovOps lead; resume automation: never for the approval itself;
   the verification checks remain fully automated)*
2. Government approval chain complete *(mandatory: external sovereign
   counterparty authority — role: government counterpart signatories;
   resume automation: none)*
3. RBAC roles provisioned and validated
4. Credentials issued and tested
5. Monitoring active
6. SSP and SGCP policies enforced
7. Immutable audit trail operational (7+ year retention)

---

## 15. Escalation Matrix

| Level | Team | Response Time |
|-------|------|--------------|
| L1 | GovOps | 4 hours |
| L2 | SecOps | 2 hours |
| L3 | Compliance | 1 hour |
| L4 | Executive | 30 minutes |
