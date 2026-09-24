# US Bank — Onboarding Runbook (approval-gated workflow)

**Tenant:** `usbank` · **Host:** `usbank.bank.korenet.cloud` · **Version:** v777
**Classification:** Internal — Identity, Access, Rails & Treasury Request Workflow
**Modelled on:** [green-mamba-supervisory-tenant-onboarding-playbook.md](../../playbooks/green-mamba-supervisory-tenant-onboarding-playbook.md)

> This runbook defines the **approved path** to request, review, authorise, provision,
> validate, and audit the US Bank tenant. It does **not** create accounts, issue
> credentials, enable rails, or move money. Every state-changing step is fail-closed
> until approvers + evidence exist.

---

## 1. Objective

Onboard the **US Bank** tenant on `usbank.bank.korenet.cloud` with: portal + API access,
authorised payment rails (doc 02), technical integration (doc 03), operator identities,
and Key-Vault-backed credentials (doc 05) — all under least-privilege and the KoreNet
state-change gate.

## 2. Control principles

- No production credentials are generated in documentation, source control, or chat.
- No blanket/`full access` grant without role decomposition, approver evidence, and audit.
- Bank-issued credentials come from **US Bank**, not KoreNet.
- No external identifier (BIC/ABA/account) is treated as real until operator-verified.
- Rail enablement + any limit/value assignment require finance/legal/risk + counterparty
  approval.
- Entra/M365 identities follow Conditional Access, MFA, and lifecycle controls.
- Never Global Admin; supervisory access is separated from operator access.

## 3. Required approval chain

| Request area | Minimum approvers | Blocking evidence |
|---|---|---|
| Tenant creation (`usbank`) | Identity Lead + Security Officer | Approved access-request form + verified legal entity |
| Portal + API enablement | Service Owner + Security Officer | Role mapping + data-boundary review |
| Operator KoreID + roles | Identity Lead + Security Officer | Per-operator role bundle + MFA enforcement |
| Rail enablement (per rail) | Payments Lead + Compliance Officer + US Bank relationship owner | Verified rail identifiers + sanctions/AML review |
| Credential issuance (Key Vault) | Identity Lead + Security Officer | Secret-delivery plan + Workload Identity scoping |
| Limit / value assignment | Treasury Lead + Legal Counsel + Risk Officer | Executed mandate + treasury approval memo |
| Go-live (production rails) | KORS.GoLive authority + PNR preflight | GO-LIVE `Armed`, kill-switch off, signed rehearsal |

## 4. Role decomposition (no blanket admin)

Decompose any "full access" request into bounded bundles (see
[04-operations-handbook.md](04-operations-handbook.md) §Roles):
`USBANK_TENANT_READER`, `USBANK_OPS_OPERATOR`, `USBANK_APPROVER`,
`USBANK_AUDIT_REVIEWER`. Explicitly excluded unless separately approved: break-glass
global admin, secret-export rights, unilateral payment execution, cross-tenant
impersonation, permanent standing admin.

## 5. Sequenced onboarding steps

1. **Verify entity + KYC.** Confirm the legal entity behind “US Bank”, authorised
   signatories, and sanctions/AML clearance. `PENDING_KYC` until complete.
2. **Create tenant (gated).** Provision `usbank` + host `usbank.bank.korenet.cloud`
   ingress (TLS 1.3 + WAF) via the tenant-provisioning runbook.
3. **Issue identities (gated).** Mint tenant KoreID + per-operator KoreIDs and role
   bundles; issue Passport for cross-entity actions; enforce MFA/Conditional Access.
4. **Provision credentials (gated).** Follow [05-credentials-provisioning.md](05-credentials-provisioning.md):
   bank issues its credentials → operator stores values in Key Vault `koreconfigsa` →
   scope Workload Identity least-privilege.
5. **Verify rails.** Confirm + verify each rail identifier (doc 02); build/wire the
   `usbank` connector (fail-closed, no override fabrication).
6. **Self-test (operator).** `python tools/load_bank_credentials.py --bank usbank --self-test`
   → require `CONNECTED` from a real authenticated call.
7. **Shadow-mode rehearsal.** Run end-to-end in shadow mode (no money moves); capture the
   signed attestation (required for go-live).
8. **Go-live (gated).** With signed rehearsal + approvals, arm via KORS.GoLive; each
   production execution then requires `CONFIRM RUNBOOK EXECUTION: <runbookId>` + PNR
   preflight.

## 6. Runbook IDs (must be registered before use)

The following `RB-USBANK-*` IDs are **documented, not yet registered** in the
runbook-executor. Register each (with reviewer sign-off) before any live use; even then
each runs under confirmation phrase + PNR preflight:

| Runbook ID | Purpose |
|---|---|
| `RB-USBANK-TENANT-PROVISION-001` | Create tenant + ingress |
| `RB-USBANK-IDENTITY-ISSUE-001` | Issue KoreID + role bundles |
| `RB-USBANK-CREDS-PROVISION-001` | Write bank creds to Key Vault (values by operator) |
| `RB-USBANK-RAIL-ENABLE-001` | Enable a verified rail |
| `RB-USBANK-GOLIVE-001` | Production go-live arming |

## 7. Status ladder

`PENDING_KYC` → `PENDING_ONBOARDING_APPROVAL` → `PROVISIONING` → `SHADOW-REHEARSAL` →
`PENDING_GOLIVE_ARMING` → `LIVE`. No step advances without its approvers + evidence;
every transition is LICK-signed, correlationId-tagged, KoreChain-anchored, and auditable.

## 8. Audit

Every request, approval, provisioning action, and validation is recorded with
`correlationId`, anchored to KoreChain (GENESIS-07), and retained by The Scribe. Failures
route to the mapped Service Bus topic — never silent.
