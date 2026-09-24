# Zions Bancorporation — Tenant (tenant.korenet.cloud)

> KoreNet Sovereign Rails · Kore Collective (Pty) Ltd · Reg 2020/118214/07
Classification: SOVEREIGN · INSTITUTIONAL GRADE · LICK-SIGNED · FAIL-CLOSED
SECURITY / INFRASTRUCTURE — no secrets in this pack; all credentials are Key Vault pulls.

## Multi-tenant aggregator
`Zions Bancorporation` is a tenant on the KoreNet multi-tenant platform. The aggregator hub lists every tenant:

- **Hub:** `https://tenant.korenet.cloud` (served by `korenet-portal`; also `tenants.korenet.cloud`, apex `korenet.cloud`)
- **Branded tenant site:** `https://zions-bancorp.korenet.cloud`
- **Tenant API:** `https://zions-bancorp.korenet.cloud/api`

## Tenant identity
| Field | Value |
|---|---|
| Tenant slug | `zions-bancorp` |
| Display name | Zions Bancorporation |
| BIC | `ZFNBUS55` |
| Subject claim | `tenant:zions-bancorp` |
| Tenant type | Commercial Bank |
| Regulatory tier | TIER_1_INSTITUTIONAL |
| Corridor vault | `ZFNBUS55_CORRIDOR` |

## Provisioning
- Tenant provisioning + routing: `Infrastructure/k8s/ingress/tenants-portal-api-routes.yaml`,
  `Infrastructure/k8s/korenet-portal/ingress.yaml`.
- Per-tenant mTLS identity (self-signed, trust-pinned / IP-allowlisted at the zero-trust layer).
- Welcome pack (onboarding + credentials) generated under `korenet_portal/packs_meta/zions-bancorp/`.

## Portal login
- Username: `zions-bancorp-ops@korenet.cloud` · M365 SSO (Entra ID).
- Portal: `https://korenet.cloud` · Settlements: `https://zions-bancorp.korenet.cloud/settlements`
- Proof of Reserves: `https://zions-bancorp.korenet.cloud/proof-of-reserves`
