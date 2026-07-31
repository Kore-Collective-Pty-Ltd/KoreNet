# US Bank — KoreNet Tenant Onboarding Package (`usbank.bank.korenet.cloud`)

**Tenant:** `usbank` · **Host:** `usbank.bank.korenet.cloud` · **Version:** v777
**Classification:** Internal — Bank Tenant Onboarding (Identity, Rails, Integration)
**Modelled on:** the KoreNet tenant-onboarding pattern
([green-mamba-supervisory-tenant-onboarding-playbook.md](../../playbooks/green-mamba-supervisory-tenant-onboarding-playbook.md))
and the bank credential pattern
([citibank-citiconnect-onboarding.md](../citibank-citiconnect-onboarding.md)).

---

## ⚠️ Accuracy & security guardrails (read first)

This package is **documentation + gated provisioning instructions only**. It does not
create accounts, issue credentials, fund anything, or move money.

1. **No secrets in the repo/chat.** Every credential is an **Azure Key Vault reference**,
   issued through the gated provisioning runbook. No secret value appears here.
2. **No fabricated bank identifiers.** External identifiers (BIC/SWIFT, ABA/routing,
   account numbers, API endpoints) are shown as **placeholders** (`<USBANK_...>`) and
   MUST be supplied and verified by the operator/counterparty. This package asserts none
   of them as real.
3. **Bank-issued credentials come from the bank**, not KoreNet — exactly as in the
   CitiConnect pattern. No KoreNet endpoint can mint a counterparty bank's credentials.
4. **Approval-gated.** Tenant creation, role grants, credential issuance, rail enablement,
   and any value assignment follow the approval chain in
   [06-onboarding-runbook.md](06-onboarding-runbook.md) and remain fail-closed until
   approvers + evidence exist.

---

## Package index

| # | Deliverable | File |
|---|---|---|
| 1 | Welcome Pack | [01-welcome-pack.md](01-welcome-pack.md) |
| 2 | Payment Rails | [02-payment-rails.md](02-payment-rails.md) |
| 3 | Technical Integration | [03-technical-integration.md](03-technical-integration.md) |
| 4 | Operations Handbook | [04-operations-handbook.md](04-operations-handbook.md) |
| 5 | Credentials Provisioning (Key Vault, gated) | [05-credentials-provisioning.md](05-credentials-provisioning.md) |
| 6 | Onboarding Runbook (approval-gated workflow) | [06-onboarding-runbook.md](06-onboarding-runbook.md) |

## Tenant at a glance

| Field | Value |
|---|---|
| Tenant key | `usbank` |
| Display name | US Bank (tenant display name — verify legal entity before go-live) |
| Host | `usbank.bank.korenet.cloud` (sub-tenant of the `bank.korenet.cloud` plane) |
| Ingress pattern | `<tenant>.bank.korenet.cloud` (same as existing bank sub-tenants) |
| Identity | KoreID (tenant) + KoreID (each operator) + Passport for cross-entity |
| Auth | Entra + M365; mTLS (TLS 1.3) service-to-service; JWT `aud korenet-fleet`; LICK-HMAC |
| Key Vault | `koreconfigsa` (secret **names** only in docs; values live in the vault) |
| Error routing | payment→`korenet-payment-errors`, settlement→`korenet-settlement-errors`, compliance→`korenet-compliance-errors`, infra→`korenet-infrastructure-errors`, vault/auth→`korenet-vault-errors` |
| Go-live gate | KORS.GoLive + PNR preflight + `CONFIRM RUNBOOK EXECUTION: <runbookId>` |

## Status

`PENDING_ONBOARDING_APPROVAL` — nothing in this package is provisioned until the
approval chain in [06-onboarding-runbook.md](06-onboarding-runbook.md) is complete.
