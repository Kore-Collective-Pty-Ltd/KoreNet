# Huntington Bancshares — Tenant (tenant.korenet.cloud)

> KoreNet Sovereign Rails · Kore Collective (Pty) Ltd · Reg 2020/118214/07
Classification: SOVEREIGN · INSTITUTIONAL GRADE · LICK-SIGNED · FAIL-CLOSED
SECURITY / INFRASTRUCTURE — no secrets in this pack; all credentials are Key Vault pulls.

## Multi-tenant aggregator
`Huntington Bancshares` is a tenant on the KoreNet multi-tenant platform. The aggregator hub lists every tenant:

- **Hub:** `https://tenant.korenet.cloud` (served by `korenet-portal`; also `tenants.korenet.cloud`, apex `korenet.cloud`)
- **Branded tenant site:** `https://huntington.korenet.cloud`
- **Tenant API:** `https://huntington.korenet.cloud/api`

## Tenant identity
| Field | Value |
|---|---|
| Tenant slug | `huntington` |
| Display name | Huntington Bancshares |
| BIC | `HUNTUS33` |
| Subject claim | `tenant:huntington` |
| Tenant type | Commercial Bank |
| Regulatory tier | TIER_1_INSTITUTIONAL |
| Corridor vault | `HUNTUS33_CORRIDOR` |

## Provisioning
- Tenant provisioning + routing: `Infrastructure/k8s/ingress/tenants-portal-api-routes.yaml`,
  `Infrastructure/k8s/korenet-portal/ingress.yaml`.
- Per-tenant mTLS identity (self-signed, trust-pinned / IP-allowlisted at the zero-trust layer).
- Welcome pack (onboarding + credentials) generated under `korenet_portal/packs_meta/huntington/`.

## Portal login
- Username: `huntington-ops@korenet.cloud` · M365 SSO (Entra ID).
- Portal: `https://korenet.cloud` · Settlements: `https://huntington.korenet.cloud/settlements`
- Proof of Reserves: `https://huntington.korenet.cloud/proof-of-reserves`
