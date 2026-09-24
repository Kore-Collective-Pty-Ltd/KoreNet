# Fifth Third Bank — Tenant (tenant.korenet.cloud)

> KoreNet Sovereign Rails · Kore Collective (Pty) Ltd · Reg 2020/118214/07
Classification: SOVEREIGN · INSTITUTIONAL GRADE · LICK-SIGNED · FAIL-CLOSED
SECURITY / INFRASTRUCTURE — no secrets in this pack; all credentials are Key Vault pulls.

## Multi-tenant aggregator
`Fifth Third Bank` is a tenant on the KoreNet multi-tenant platform. The aggregator hub lists every tenant:

- **Hub:** `https://tenant.korenet.cloud` (served by `korenet-portal`; also `tenants.korenet.cloud`, apex `korenet.cloud`)
- **Branded tenant site:** `https://fifth-third.korenet.cloud`
- **Tenant API:** `https://fifth-third.korenet.cloud/api`

## Tenant identity
| Field | Value |
|---|---|
| Tenant slug | `fifth-third` |
| Display name | Fifth Third Bank |
| BIC | `FTBCUS3C` |
| Subject claim | `tenant:fifth-third` |
| Tenant type | Commercial Bank |
| Regulatory tier | TIER_1_INSTITUTIONAL |
| Corridor vault | `FTBCUS3C_CORRIDOR` |

## Provisioning
- Tenant provisioning + routing: `Infrastructure/k8s/ingress/tenants-portal-api-routes.yaml`,
  `Infrastructure/k8s/korenet-portal/ingress.yaml`.
- Per-tenant mTLS identity (self-signed, trust-pinned / IP-allowlisted at the zero-trust layer).
- Welcome pack (onboarding + credentials) generated under `korenet_portal/packs_meta/fifth-third/`.

## Portal login
- Username: `fifth-third-ops@korenet.cloud` · M365 SSO (Entra ID).
- Portal: `https://korenet.cloud` · Settlements: `https://fifth-third.korenet.cloud/settlements`
- Proof of Reserves: `https://fifth-third.korenet.cloud/proof-of-reserves`
