# Sylvester KoreNet Welcome Pack

## Tenant identity

| Field | Value |
|---|---|
| Tenant slug | `sylvester` |
| Application ID | `TENANT-SYLVESTER` |
| Tenant type | Fintech |
| Subject claim | `tenant:sylvester` |
| Primary host | `https://sylvester.korenet.cloud` |
| Admin host | `https://sylvester-admin.korenet.cloud` |
| Intra account | `SYLVESTER-INTRA-ZAR-001` (declared, unopened) |
| Onboarding wizard | `https://banks.korenet.cloud/` |
| Authentication | mTLS TLS 1.3 + Entra RS256 JWT |
| Deployment runbook | `RB-SYLVESTER-TENANT-ONBOARD-001` |

Sylvester is configured as a fintech rails tenant modeled on the verified
Vector Zulu integration surface. Configuration does not establish live
availability. Legal entity, BIC, jurisdiction, operator identity, corridor,
currency and limit records remain unset until approved source records are
supplied; the declared intra account opens only at provisioning.

## Included rails

- Intra book transfer (`INTRA_BANK_BOOK_TRANSFER`) settling on the intra
  account `SYLVESTER-INTRA-ZAR-001` — declared, awaiting wizard enrolment
- Banking connector: `/api/banking/`
- Messaging rails: `/api/rails/`
- Settlement: `/api/settlement/`
- Vector Zulu-compatible proposal surface: `/api/vector-zulu/`
- PayShap payments (disabled until activation): `/api/payments/payshap/`
- Tenant platform: `/api/tenant/`
- KoreID bank settlement control: `/api/settlement-control/`

All protected routes require a client certificate accepted by the Sylvester
mTLS CA and an `Authorization: Bearer` token. Backends remain responsible for
JWT signature, issuer, audience, role, and business-policy validation.

## The intra account

`SYLVESTER-INTRA-ZAR-001` is a KoreNet-internal book account (ZAR) held for
`TENANT-SYLVESTER`. It is not an external bank account: book transfers between
Sylvester tenant accounts post to it over the `SYLVESTER-ZA-INTRA` rail. It is
declared unopened in this pack, carries no asserted balance, and is created by
the provisioning runbook.

## Credential handling

No credentials, private keys, certificates, bearer tokens, account identifiers,
or financial limits are stored in this pack. Required Key Vault objects are
listed in `CREDENTIALS.template.txt`. The runbook fails closed until the
dedicated managed identity and all objects exist.

## Provisioning sequence

1. Complete the onboarding wizard at `https://banks.korenet.cloud/` and keep
   your `KN-BANK-` reference.
2. Approve Sylvester legal identity, jurisdiction, operator email, corridors,
   currencies, and limits.
3. Create a dedicated user-assigned managed identity and federated credential
   for `default/sylvester-gateway`.
4. Grant that identity read access only to the three Sylvester mTLS objects in
   `koreconfigsa`.
5. Place the certificate, private key, and approved client CA in Key Vault.
   Never commit them.
6. Obtain an RS256 access token from `https://auth.korenet.cloud` for scope
   `api://korenet-production/.default`.
7. Execute the registered runbook with its RS256 approval envelope, exact
   confirmation phrase, and passing PNR preflight.
8. Verify `/health`, mTLS rejection without a certificate, JWT rejection
   without a bearer, upstream health, and receipt correlation.

## Governed execution

Exact phrase:

`CONFIRM RUNBOOK EXECUTION: RB-SYLVESTER-TENANT-ONBOARD-001`

The runbook is dry-run by default, idempotent, customer-visible,
non-financial, and fail closed. It provisions tenant metadata and the gateway
only. It cannot move money, execute payments, settle transactions, or mutate a
ledger; it cannot open the intra account with any balance.
