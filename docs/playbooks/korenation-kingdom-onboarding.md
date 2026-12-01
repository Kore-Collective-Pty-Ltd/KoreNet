# KoreNation Kingdom Onboarding Playbook

**Version**: 7.7.7
**Entity Type**: Kingdom (Monarchies - Constitutional or Absolute)
**Last Updated**: 2026-02-14

---

## 1. Overview

This playbook covers the end-to-end onboarding process for **Kingdom** entities (constitutional or absolute monarchies with royal authority structures) into the KoreNation sovereign platform.

### Approval Chain
- **Government + Royal**: Ministry of Finance + Central Bank + National Regulator + Royal Treasury / Royal Court Office

### Identity & Signing Authority
- National PKI + **Royal CA option** (separate trust root)
- Dual-signing optional for privileged operations

### RBAC Model
- Ministerial RBAC + **Royal RBAC** (Royal Treasury, CourtOps, Royal Audit, Dual-Control Approver)

### Key Differences from Country
- Dual-control defaults for privileged actions (crown + government)
- Optional dual trust roots (Government CA + Royal CA)
- Separate audit stream for royal actions
- Royal reporting pack in addition to regulatory pack

---

## 2. System Context Diagram

```mermaid
graph TB
    subgraph External
        A[nations.korenet.cloud] -->|Public Intake| B[Application Portal]
        C[Applicant Kingdom] -->|Submit| A
    end
    subgraph KoreNation Control Plane
        B --> D[Verification Engine]
        D --> E[Admin Review Console]
        E --> F{Dual Control Gate}
        F -->|Gov Approved| G[Government Approval]
        F -->|Royal Approved| H[Royal Approval]
        G --> I[Both Approved?]
        H --> I
        I -->|Yes| J[Provisioning Orchestrator]
        J --> K[Kingdom Tenant]
    end
    subgraph Kingdom Tenant
        K --> L[kingdom.korenet.cloud]
        K --> M[admin.kingdom.korenet.cloud]
        K --> N[Ministerial RBAC]
        K --> O[Royal RBAC]
        K --> P[Dual Trust Roots]
    end
    subgraph Data Plane
        Q[(kingdom_applications DB)]
        R[(nation_tenants DB)]
        S[(sovereign_audit_log)]
        T[(royal_audit_stream)]
    end
    D --> Q
    J --> R
    E --> S
    O --> T
```

## 3. Control Plane / Data Plane

```mermaid
graph LR
    subgraph Control Plane
        CP1[API Gateway]
        CP2[Verification Engine]
        CP3[Provisioning Orchestrator]
        CP4[IAM Service - Ministerial + Royal]
        CP5[Policy Engine - SSP/SGCP + Dual Control]
        CP6[Workflow Orchestrator]
    end
    subgraph Data Plane
        DP1[(kingdom_applications)]
        DP2[(kingdom_application_documents)]
        DP3[(nation_tenants)]
        DP4[(nation_tenant_roles - Ministerial + Royal)]
        DP5[(nation_tenant_credentials - Gov CA + Royal CA)]
        DP6[(sovereign_audit_log - with royal chain)]
        DP7[(compliance_evidence - dual control)]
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
    CP5 --> DP7
```

## 4. Approval Flow (Kingdom - Dual Control)

```mermaid
sequenceDiagram
    participant Applicant
    participant Portal as nations.korenet.cloud
    participant VE as Verification Engine
    participant Admin as Admin Console
    participant GovReviewer as Government Reviewer
    participant RoyalReviewer as Royal Reviewer
    participant PO as Provisioning Orchestrator

    Applicant->>Portal: POST /api/nation/apply/kingdom
    Portal->>VE: Verify (DNS, email, sanctions, certs, monarchy, royal offices)
    VE-->>Portal: Risk Score + Validation Result
    Portal-->>Applicant: Tracking Token

    Admin->>Admin: Review Kingdom Queue

    Note over GovReviewer,RoyalReviewer: DUAL CONTROL REQUIRED

    GovReviewer->>Admin: POST review (action: approve_gov)
    Admin-->>Admin: Record Government Approval

    RoyalReviewer->>Admin: POST review (action: approve_royal)
    Admin-->>Admin: Record Royal Approval

    Admin->>Admin: Validate Both Chains Approved
    Admin->>PO: Trigger Provisioning (dual-control verified)

    PO->>PO: Create Kingdom Tenant
    PO->>PO: Provision RBAC (Ministerial + Royal)
    PO->>PO: Issue Credentials (Gov CA + Royal CA)
    PO->>PO: Configure Dual Trust Roots
    PO-->>Admin: Kingdom Tenant Ready
    Admin-->>Applicant: Activation Notification
```

## 5. Trust Roots (Kingdom - Dual Trust)

```mermaid
graph TD
    subgraph Government Trust Root
        A[Government CA Root] --> B[National PKI]
        A --> C[Central Bank CA]
        B --> D[Ministry of Finance Cert]
        B --> E[Regulator Cert]
        C --> F[Central Bank Operations Cert]
    end

    subgraph Royal Trust Root
        G[Royal CA Root] --> H[Royal Treasury CA]
        G --> I[Court Operations CA]
        H --> J[Royal Treasury Signing Cert]
        I --> K[CourtOps Signing Cert]
        G --> L[Royal Audit Cert]
    end

    M{Dual Signature Gate} --> A
    M --> G

    style A fill:#1a5276,color:#fff
    style G fill:#7d3c98,color:#fff
    style M fill:#c0392b,color:#fff
```

---

## 6. External Intake

### Application Portal
- **URL**: `https://nations.korenet.cloud/apply`
- **Entity Selection**: Kingdom
- **Required Fields (in addition to Country fields)**:
  - Monarchy type (constitutional/absolute)
  - Royal offices (Royal Treasury, CourtOps, Royal Audit)
  - Royal signing authority requirements (single/dual)
  - Royal Treasury contact
  - Court Operations contact
  - Royal Audit contact
  - Dual-control requirement (default: enabled)
  - Royal CA requirement (optional)

### API Intake
- **Endpoint**: `POST /api/nation/api/onboard` with `entityType: "kingdom"`
- **Security**: mTLS + signed payload (HMAC-SHA256)

---

## 7. Verification

Kingdom verification includes all Country checks plus:

| Check | Description | Output |
|-------|------------|--------|
| Monarchy Type | Valid monarchy type declared | pass/fail |
| Royal Offices | Royal offices configuration present | pass/warning |
| Dual Control | Dual-control enabled (crown + government) | pass/warning |
| All Country checks | DNS, email, sanctions, certs, duplicates | pass/fail/warning |

### Important
If dual-control is disabled, constitutional configuration justification is required.

---

## 8. Provisioning

On dual-control validation, the provisioning orchestrator creates:

1. **Kingdom Tenant** (same as Country, plus):
   - Dual trust roots enabled (if Royal CA required)
   - Dual-control governance enabled by default

2. **Additional Credentials**:
   - Royal JWT (separate trust chain)
   - Royal CA sovereign signing key

---

## 9. IAM Templates (Kingdom)

### Ministerial Roles (same as Country)

| Role | Category | Permissions |
|------|----------|------------|
| MoF Admin | Ministerial | treasury.admin, budget.approve, fiscal.manage |
| MoF Operator | Ministerial | treasury.operate, budget.view, fiscal.view |
| Central Bank Admin | Ministerial | monetary.admin, reserves.manage, rates.set |
| Central Bank Operator | Ministerial | monetary.view, reserves.view, rates.view |
| Regulator Admin | Ministerial | compliance.admin, sanctions.manage |
| Regulator Auditor | Ministerial | compliance.audit, sanctions.view |
| GovOps | Operations | operations.manage, incident.manage |
| TreasuryOps | Operations | treasury.operate, liquidity.manage |
| Read-Only | Audit | all.view |
| Audit | Audit | all.view, audit.export |

### Royal Roles (Kingdom-Specific)

| Role | Category | Dual Control | Permissions |
|------|----------|-------------|------------|
| Royal Treasury Admin | Royal | YES | royal.treasury.admin, crown.budget.approve |
| Royal Treasury Operator | Royal | No | royal.treasury.operate, crown.budget.view |
| CourtOps Admin | Royal | YES | court.admin, royal.operations.manage |
| CourtOps Operator | Royal | No | court.operate, royal.operations.view |
| Royal Audit | Royal | No | royal.all.view, royal.audit.export |
| Dual-Control Approver | Royal | YES | dual.control.approve, crown.approve |

---

## 10. Credential Policies

| Credential | Validity | Trust Root |
|-----------|----------|------------|
| Government JWT | 7 days | Government CA |
| Royal JWT | 7 days | Royal CA |
| mTLS Certificate | 1 year | Government CA |
| Government Signing Key | 2 years | Government CA |
| Royal Signing Key | 2 years | Royal CA |

---

## 11. Dual-Control Governance

### Default Requirements for Kingdoms
- All privileged actions require **both** government and royal approval
- Government and royal approvers must be **different individuals**
- Same person cannot approve both chains (SoD enforcement)
- Evidence generated for all dual-control approvals (who/what/why)

### Actions Requiring Dual Control
- Application approval (final validation)
- Tenant provisioning
- Tenant activation/deactivation
- Credential rotation/revocation
- Royal role assignment
- Module enable/kill-switch

---

## 12. Reporting

- All Country reporting capabilities, plus:
- **Royal Reporting Pack**: separate audit stream for royal actions
- Dual-control evidence reports
- Royal compliance exports

---

## 13. Optional Modules

Same as Country modules, with dual-control governance applied to enable/disable operations.

---

## 14. Monitoring

Same as Country monitoring, plus:
- Royal action anomaly detection
- Dual-control compliance metrics
- Royal audit stream monitoring

---

## 15. Go-Live Gates

1. All verification checks pass or manually approved *(mandatory: manual
   approval on a failed check is explicit risk acceptance — role: GovOps lead;
   resume automation: never for the approval itself)*
2. **Government approval chain complete** *(mandatory: external sovereign
   counterparty authority; role: government signatories; resume automation: none)*
3. **Royal approval chain complete** (dual-control) *(mandatory: dual-control
   sovereign signoff — two distinct signatories, never collapsible; role:
   royal/ministerial signatories; resume automation: never)*
4. Both Ministerial and Royal RBAC roles provisioned
5. Government CA and Royal CA credentials issued
6. Dual-control governance active and tested
7. Monitoring active (including royal audit stream)
8. SSP and SGCP policies enforced
9. Immutable audit trail operational (7+ year retention)
10. Royal reporting pack configured

---

## 16. Escalation Matrix

| Level | Team | Response Time |
|-------|------|--------------|
| L1 | GovOps | 4 hours |
| L2 | CourtOps | 3 hours |
| L3 | SecOps | 2 hours |
| L4 | Compliance | 1 hour |
| L5 | Royal Audit | 30 minutes |
| L6 | Executive + Crown | 15 minutes |
