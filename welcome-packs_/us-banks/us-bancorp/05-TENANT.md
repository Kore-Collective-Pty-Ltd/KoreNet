# U.S. Bank National Association — Tenant (tenant.korenet.cloud)

> KoreNet Sovereign Rails · Kore Collective (Pty) Ltd · Reg 2020/118214/07
Classification: SOVEREIGN · INSTITUTIONAL GRADE · LICK-SIGNED · FAIL-CLOSED
SECURITY / INFRASTRUCTURE — no secrets in this pack; all credentials are Key Vault pulls.

## Multi-tenant aggregator
`U.S. Bank National Association` is a tenant on the KoreNet multi-tenant platform. The aggregator hub lists every tenant:

- **Hub:** `https://tenant.korenet.cloud` (served by `korenet-portal`; also `tenants.korenet.cloud`, apex `korenet.cloud`)
- **Branded tenant site:** `https://us-bancorp.korenet.cloud`
- **Tenant API:** `https://us-bancorp.korenet.cloud/api`

## Tenant identity
| Field | Value |
|---|---|
| Tenant slug | `us-bancorp` |
| Display name | U.S. Bank National Association |
| BIC | `USBKUS44` |
| Subject claim | `tenant:us-bancorp` |
| Tenant type | Commercial Bank |
| Regulatory tier | TIER_1_INSTITUTIONAL |
| Corridor vault | `USBKUS44_CORRIDOR` |

## Provisioning
- Tenant provisioning + routing: `Infrastructure/k8s/ingress/tenants-portal-api-routes.yaml`,
  `Infrastructure/k8s/korenet-portal/ingress.yaml`.
- Per-tenant mTLS identity (self-signed, trust-pinned / IP-allowlisted at the zero-trust layer).
- Welcome pack (onboarding + credentials) generated under `korenet_portal/packs_meta/us-bancorp/`.

## Portal login
- Username: `us-bancorp-ops@korenet.cloud` · M365 SSO (Entra ID).
- Portal: `https://korenet.cloud` · Settlements: `https://us-bancorp.korenet.cloud/settlements`
- Proof of Reserves: `https://us-bancorp.korenet.cloud/proof-of-reserves`
