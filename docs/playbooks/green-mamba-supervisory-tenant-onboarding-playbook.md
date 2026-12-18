# Green Mamba Supervisory Tenant Onboarding Playbook

**Version**: 7.7.7
**Last Updated**: 2026-04-24
**Classification**: Internal - Identity, Access, and Treasury Request Workflow

---

## 1. Objective

This playbook defines the approval-gated onboarding workflow for the requested Green Mamba production onboarding package.

Requested onboarding package:
- Primary user: `mamba@korenet.cloud`
- Supervisory tenant: `MambaNo5`
- Regional oversight scope: `Africa`
- Requested platforms: `Stellite Mesh`, `Inspector Gadget`, `MASS`
- Requested vault descriptor: `Green Mamba Nedbank Vault`
- Requested vault target value: `ZAR 100,000,000,000`

This playbook does not issue credentials, create privileged accounts, or fund vaults directly. It defines the approved path to request, review, authorize, provision, validate, and audit those actions.

---

## 2. Control Principles

- No production credentials are generated inside documentation, source control, or chat.
- No direct `full access` grant is allowed without role decomposition, approver evidence, and audit capture.
- Supervisory access must be separated from operator access.
- Africa-wide oversight must be explicitly bounded to approved legal entities, business units, and data domains.
- New vault creation and any treasury value assignment require finance, legal, risk, and banking counterparty approval.
- M365 account creation must follow Entra ID, conditional access, MFA, and lifecycle controls.

---

## 3. Required Approval Chain

*(Every row below is `mandatory: separation of duties + privileged-access
grant — approver pairs cannot be collapsed to one, and an agent may not grant
the access being scoped; role: the named approver pair per row; resume
automation: never — the approvals ARE the control.)*

| Request Area | Minimum Approvers | Blocking Evidence |
|-------------|-------------------|-------------------|
| Tenant creation (`MambaNo5`) | Identity Lead + Security Officer | Approved access request form |
| Africa oversight scope | Regional Operations Lead + Compliance Officer | Scope matrix and legal basis |
| `Stellite Mesh` access | Service Owner + Security Officer | Role mapping and data boundary review |
| `Inspector Gadget` access | Service Owner + Security Officer | Role mapping and audit retention review |
| `MASS` access | Platform Owner + Compliance Officer | Business justification and data classification |
| Production credential issuance | Identity Lead + Security Officer | Secret delivery plan and MFA enforcement |
| M365 user creation | IT Admin + Identity Lead | M365 request form |
| Nedbank vault request | Treasury Lead + Legal Counsel + Risk Officer + Nedbank relationship owner | Executed mandate and treasury approval memo |

---

## 4. Role Decomposition

The original request for `full access` must be decomposed into bounded role bundles.

### 4.1 Primary User Role Bundle

User: `mamba@korenet.cloud`

Requested effective role profile:
- `AFRICA_OVERSIGHT_READER`
- `MESH_OPERATIONS_OPERATOR`
- `INSPECTOR_AUDIT_REVIEWER`
- `MASS_CASE_MANAGER`
- `TENANT_ADMIN_LIMITED`

Explicit exclusions unless separately approved:
- Break-glass global admin
- Secret export rights
- Vault funding approval rights
- Cross-region unrestricted data export
- Permanent standing admin on all production systems

### 4.2 Supervisory Tenant Role Bundle

Supervisory tenant: `MambaNo5`

Recommended baseline permissions:
- Tenant policy visibility
- User and group review
- Audit and compliance dashboard access
- Approval workflow participation
- Read access to Africa regional telemetry

Separate approval required for:
- User write operations
- Credential reset authority
- Privileged role assignment
- Vault administration
- Cross-tenant impersonation

---

## 5. Platform Scope Matrix

| Platform | Requested Scope | Default Approval Outcome | Notes |
|----------|-----------------|--------------------------|-------|
| `Stellite Mesh` | Full access | Convert to scoped admin + operator roles | Service catalog identifier must be verified before grant |
| `Inspector Gadget` | Full access | Convert to audit + operational review roles | Logging and investigative access must be reviewed |
| `MASS` | Full access | Convert to workflow and case-management roles | Confirm production instance and data retention rules |

---

## 6. Nedbank Vault Request Controls

Requested vault package:
- Vault name: `Green Mamba Nedbank Vault`
- Bank: `Nedbank`
- Jurisdiction: `South Africa`
- Requested limit/value: `ZAR 100,000,000,000`

This request must remain in `PENDING_TREASURY_APPROVAL` until all of the following exist:
- Approved treasury mandate
- Signed legal authority for the requesting entity
- Counterparty confirmation from Nedbank
- Source-of-funds and purpose review
- Limit approval and risk sign-off
- Dual-control operating model for vault administrators

No funding, balance declaration, or proof artifact may be generated before those approvals are complete.

---

## 7. M365 Provisioning Requirements

Requested user:
- UPN: `mamba@korenet.cloud`
- Display name: `Green Mamba`

Required baseline controls:
- Entra ID account created in standard production identity boundary
- MFA enforced at first sign-in
- Conditional access applied
- Password delivered through approved secret channel only
- Manager and owner attributes populated
- Account lifecycle owner assigned
- Exchange Online, Teams, and licensing reviewed before enablement

---

## 8. Execution Sequence

1. Register the request package using the tenant access request form and the M365 request form.
2. Validate service names and production instances for `Stellite Mesh`, `Inspector Gadget`, and `MASS`.
3. Build the final scope matrix for Africa oversight.
4. Obtain all required approvals.
5. Create the supervisory tenant record for `MambaNo5`.
6. Create the M365 user record for `mamba@korenet.cloud`.
7. Assign least-privilege groups instead of direct blanket admin roles.
8. Issue credentials through the approved identity workflow.
9. Validate MFA, conditional access, and audit logging.
10. Open the vault request as `pending` only if treasury approvals exist.
11. Run post-provision access review within 24 hours.

---

## 9. Validation Checklist

- [ ] Tenant `MambaNo5` exists in approved state
- [ ] `mamba@korenet.cloud` exists with approved identity attributes
- [ ] MFA is enforced
- [ ] Conditional access is enforced
- [ ] Group-based access assigned for all approved platforms
- [ ] Africa scope boundaries documented
- [ ] Audit logs verified for tenant and role changes
- [ ] Vault request remains pending unless treasury approvals are attached
- [ ] Welcome pack delivered without secrets

---

## 10. Deliverables

This onboarding package should produce:
- A completed tenant access request form
- A completed M365 user request form
- A sanitized welcome pack
- Approval evidence attached to the ticket or case record
- Post-provision validation report

---

## 11. Escalation

- Identity escalation: `infra@korenet.cloud`
- Security escalation: `security@korenet.cloud`
- Treasury escalation: `treasury-oversight@korenet.cloud`
- Operations escalation: `kore-ops@korenet.cloud`

---

## 12. Status Model

```
requested -> under_review -> approved -> provisioned -> validated -> active
                  |              |
                  v              v
              rejected      pending_treasury
```

`pending_treasury` is mandatory for any vault or funding request not backed by signed approvals.