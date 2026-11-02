# T Touch Telecoms KoreNet Welcome Pack

## Tenant identity

| Field | Value |
|---|---|
| Tenant slug | `ttouch` |
| Application ID | `TENANT-TTOUCH` |
| Subject claim | `tenant:ttouch` |
| Primary host | `https://ttouch.korenet.cloud` |
| Admin host | `https://ttouch-admin.korenet.cloud` |
| Authentication | mTLS TLS 1.3 + Entra RS256 JWT |
| Deployment runbook | `RB-TTOUCH-TENANT-ONBOARD-001` |

T Touch Telecoms is configured as an institutional rails tenant modeled on the verified Vector Zulu integration surface. Configuration does not establish live availability. Legal entity, BIC, jurisdiction, operator identity, account, corridor, currency, and limit records remain unset until approved source records are supplied.

## Included rails

- Banking connector: `/api/banking/`
- Messaging rails: `/api/rails/`
- Settlement: `/api/settlement/`
- Vector Zulu-compatible proposal surface: `/api/vector-zulu/`
- PayShap payments (disabled until activation): `/api/payments/payshap/`
- Tenant platform: `/api/tenant/`
- KoreID bank settlement control: `/api/settlement-control/`

All protected routes require a client certificate accepted by the T Touch Telecoms mTLS CA and an `Authorization: Bearer` token. Backends remain responsible for JWT signature, issuer, audience, role, and business-policy validation.

## Credential handling

No credentials, private keys, certificates, bearer tokens, account identifiers, or financial limits are stored in this pack. Required Key Vault objects are listed in `CREDENTIALS.template.txt`. The runbook fails closed until the dedicated managed identity and all objects exist.

## Provisioning sequence

1. Approve T Touch Telecoms legal identity, BIC, jurisdiction, operator email, accounts, corridors, currencies, and limits.
2. Create a dedicated user-assigned managed identity and federated credential for `default/ttouch-gateway`.
3. Grant that identity read access only to the three T Touch Telecoms mTLS objects in `koreconfigsa`.
4. Place the certificate, private key, and approved client CA in Key Vault. Never commit them.
5. Obtain an RS256 access token from `https://auth.korenet.cloud` for scope `api://korenet-production/.default`.
6. Execute the registered runbook with its RS256 approval envelope, exact confirmation phrase, and passing PNR preflight.
7. Verify `/health`, mTLS rejection without a certificate, JWT rejection without a bearer, upstream health, and receipt correlation.

## Governed execution

Exact phrase:

`CONFIRM RUNBOOK EXECUTION: RB-TTOUCH-TENANT-ONBOARD-001`

The runbook is dry-run by default, idempotent, customer-visible, non-financial, and fail closed. It provisions tenant metadata and the gateway only. It cannot create accounts, set limits, move money, execute payments, settle transactions, or mutate a ledger.
