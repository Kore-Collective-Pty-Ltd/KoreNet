# Welcome Pack - Green Mamba (Approval-Gated Production Request)

Generated: 2026-04-24
Environment: production
Status: pending approval and provisioning

## Welcome

Welcome to KoreNet.

This pack has been prepared for the requested Green Mamba onboarding package using the approved internal workflow. It intentionally excludes passwords, live production secrets, API tokens, certificate material, and any proof of funded treasury value.

## Requested Profile

- Primary user: `mamba@korenet.cloud`
- Supervisory tenant: `MambaNo5`
- Regional oversight: `Africa`
- Requested platforms: `Stellite Mesh`, `Inspector Gadget`, `MASS`
- Requested vault package: `Green Mamba Nedbank Vault`

## What Happens Next

1. Identity and security teams review the tenant and access request.
2. Platform owners confirm the exact role bundles for each requested platform.
3. IT provisions the M365 identity after approval.
4. Treasury reviews the Nedbank vault request separately.
5. Credentials, if approved, are issued only through the authorized delivery process.

## Access Model

Your production access is expected to be provisioned through group-based roles rather than direct blanket administrator access.

Planned access bundles:
- Africa oversight reviewer
- Stellite Mesh operator or reviewer
- Inspector Gadget audit reviewer
- MASS workflow manager
- Limited tenant administration for `MambaNo5`

## First-Day Instructions

After your account is provisioned, complete the following:

1. Register MFA at first sign-in.
2. Confirm conditional access compliance on your device.
3. Accept the role assignment notice for `MambaNo5`.
4. Verify that platform access matches the approved scope.
5. Report any excess privilege immediately to `security@korenet.cloud`.

## Important Security Rules

- Do not request passwords, tokens, or certificates over chat.
- Do not store secrets in local notes or source control.
- Use only approved devices and browsers for production access.
- Do not assume `full access` will be granted; all production scope is approval-bound and least-privilege.

## Treasury And Vault Notice

The requested `Green Mamba Nedbank Vault` remains a pending treasury item until formal approval is complete.

Requested vault parameters for review:
- Bank: Nedbank
- Currency: ZAR
- Requested value or limit: 100,000,000,000
- Current status: `PENDING_TREASURY_APPROVAL`

No vault funding confirmation, balance certificate, or banking instruction is included in this pack.

## Support Contacts

- Identity and access: `infra@korenet.cloud`
- Security: `security@korenet.cloud`
- Operations: `kore-ops@korenet.cloud`
- Treasury: `treasury-oversight@korenet.cloud`

## Included Documents

- `docs/playbooks/green-mamba-supervisory-tenant-onboarding-playbook.md`
- `docs/forms/green-mamba-access-request-form.md`
- `docs/forms/green-mamba-m365-request-form.md`
- `Scripts/new-green-mamba-access-request.ps1`

This welcome pack is safe to distribute internally because it contains no active credentials or bank funding artifacts.