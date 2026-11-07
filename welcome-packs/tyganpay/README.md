# TyganPay KoreNet Welcome Pack

## Tenant identity

| Field | Value |
|---|---|
| Tenant slug | `tyganpay` |
| Application ID | `TENANT-TYGANPAY` |
| Subject claim | `tenant:tyganpay` |
| Primary host | `https://tyganpay.korenet.cloud` |
| Admin host | `https://tyganpay-admin.korenet.cloud` |
| Authentication | mTLS TLS 1.3 + Entra RS256 JWT |
| Deployment runbook | `RB-TYGANPAY-TENANT-ONBOARD-001` |

TyganPay is configured as an institutional rails tenant modeled on the verified Vector Zulu integration surface. Configuration does not establish live availability. Legal entity, BIC, jurisdiction, operator identity, account, corridor, currency, and limit records remain unset until approved source records are supplied.

## Included rails

- Banking connector: `/api/banking/`
- Messaging rails: `/api/rails/`
- Settlement: `/api/settlement/`
- Vector Zulu-compatible proposal surface: `/api/vector-zulu/`
- Tenant platform: `/api/tenant/`
- KoreID bank settlement control: `/api/settlement-control/`

All protected routes require a client certificate accepted by the TyganPay mTLS CA and an `Authorization: Bearer` token. Backends remain responsible for JWT signature, issuer, audience, role, and business-policy validation.

## Module, discovery, and health paths

- `GET /` — gateway identification response
- `GET /health` — gateway health (`{"status":"healthy","service":"tyganpay-gateway","tenant":"tyganpay","version":"1.0.0","movesMoney":false}`)
- `/status` — onboarding status (bank-onboarding module)
- `/verify` — onboarding verification (bank-onboarding module)
- `/upload` — onboarding document upload, max 50 MB (bank-onboarding module)
- `/apply` — onboarding application (bank-onboarding module)
- `/api/onboard` — onboarding API (bank-onboarding module)
- `/api/bankconnector` — banking connector, upstream-equivalent path of `/api/banking/`
- `/.well-known/openid-configuration` — redirects to the Entra ID discovery document for the issuer tenant; key discovery and rotation remain authoritative at `https://login.microsoftonline.com/c44685be-fd01-4433-a3b6-c46d3e11b82c/v2.0/.well-known/openid-configuration`

Module routes require the same client certificate and bearer token as the rails; unauthenticated requests return `401` rather than `404`. Client-certificate enforcement applies to the whole host, including `/health`.

## Credential handling

No credentials, private keys, certificates, bearer tokens, account identifiers, or financial limits are stored in this pack. Required Key Vault objects are listed in `CREDENTIALS.template.txt`. The runbook fails closed until the dedicated managed identity and all objects exist.

## Provisioning sequence

1. Approve TyganPay legal identity, BIC, jurisdiction, operator email, accounts, corridors, currencies, and limits.
2. Create a dedicated user-assigned managed identity and federated credential for `default/tyganpay-gateway`.
3. Grant that identity read access only to the three TyganPay mTLS objects in `koreconfigsa`.
4. Place the certificate, private key, and approved client CA in Key Vault. Never commit them.
5. Obtain an RS256 access token from `https://auth.korenet.cloud` for scope `api://korenet-production/.default`.
6. Execute the registered runbook with its RS256 approval envelope, exact confirmation phrase, and passing PNR preflight.
7. Verify `/health`, mTLS rejection without a certificate, JWT rejection without a bearer, upstream health, and receipt correlation.

## Governed execution

Exact phrase:

`CONFIRM RUNBOOK EXECUTION: RB-TYGANPAY-TENANT-ONBOARD-001`

The runbook is dry-run by default, idempotent, customer-visible, non-financial, and fail closed. It provisions tenant metadata and the gateway only. It cannot create accounts, set limits, move money, execute payments, settle transactions, or mutate a ledger.
