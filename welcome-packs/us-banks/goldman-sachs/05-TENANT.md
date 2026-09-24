# Goldman Sachs Bank USA — Tenant (tenant.korenet.cloud)

> KoreNet Sovereign Rails · Kore Collective (Pty) Ltd · Reg 2020/118214/07
Classification: SOVEREIGN · INSTITUTIONAL GRADE · LICK-SIGNED · FAIL-CLOSED
SECURITY / INFRASTRUCTURE — no secrets in this pack; all credentials are Key Vault pulls.

## Multi-tenant aggregator
`Goldman Sachs Bank USA` is a tenant on the KoreNet multi-tenant platform. The aggregator hub lists every tenant:

- **Hub:** `https://tenant.korenet.cloud` (served by `korenet-portal`; also `tenants.korenet.cloud`, apex `korenet.cloud`)
- **Branded tenant site:** `https://goldman-sachs.korenet.cloud`
- **Tenant API:** `https://goldman-sachs.korenet.cloud/api`

## Tenant identity
| Field | Value |
|---|---|
| Tenant slug | `goldman-sachs` |
| Display name | Goldman Sachs Bank USA |
| BIC | `GSCMUS33` |
| Subject claim | `tenant:goldman-sachs` |
| Tenant type | Commercial Bank |
| Regulatory tier | TIER_1_INSTITUTIONAL |
| Corridor vault | `GSCMUS33_CORRIDOR` |

## Provisioning
- Tenant provisioning + routing: `Infrastructure/k8s/ingress/tenants-portal-api-routes.yaml`,
  `Infrastructure/k8s/korenet-portal/ingress.yaml`.
- Per-tenant mTLS identity (self-signed, trust-pinned / IP-allowlisted at the zero-trust layer).
- Welcome pack (onboarding + credentials) generated under `korenet_portal/packs_meta/goldman-sachs/`.

## Portal login
- Username: `goldman-sachs-ops@korenet.cloud` · M365 SSO (Entra ID).
- Portal: `https://korenet.cloud` · Settlements: `https://goldman-sachs.korenet.cloud/settlements`
- Proof of Reserves: `https://goldman-sachs.korenet.cloud/proof-of-reserves`
