# Citizens Financial — KoreNet US Bank Pack · Overview

> KoreNet Sovereign Rails · Kore Collective (Pty) Ltd · Reg 2020/118214/07
Classification: SOVEREIGN · INSTITUTIONAL GRADE · LICK-SIGNED · FAIL-CLOSED
SECURITY / INFRASTRUCTURE — no secrets in this pack; all credentials are Key Vault pulls.
> Generated: 2026-07-09 07:17 UTC

| Field | Value |
|---|---|
| Tenant | Citizens Financial |
| Subdomain | `https://citizens-financial.korenet.cloud` |
| SWIFT / BIC | `CTZIUS33` |
| Head office | Providence, USA |
| RTGS | Fedwire (Federal Reserve) |
| Settlement currency | USD |
| Corridor vault | `CTZIUS33_CORRIDOR` |
| Regulatory tier | TIER_1_INSTITUTIONAL |
| Status | LIVE |

## Pack contents
1. `00-OVERVIEW.md` — this file
2. `01-RAILS-TOPOLOGY.md` — Fedwire / ACH / CHIPS / SWIFT GPI / FedNow rails
3. `02-VAULT-TOPOLOGY.md` — corridor vault, pairing, pool, treasury account, edge node, Key Vault refs
4. `03-HANDBOOK.md` — operational handbook (onboarding, LICK signing, deal & settlement process, tokens, support)
5. `04-TECHNICAL-MANUAL.md` — API, OAuth2/mTLS, rail dispatch, KIP, reconciliation, code references
6. `05-TENANT.md` — tenant.korenet.cloud aggregator + branded tenant site

## Key endpoints
- Tenant hub (all tenants): `https://tenant.korenet.cloud`
- Branded site: `https://citizens-financial.korenet.cloud`
- KoreNet API: `https://api.korenet.cloud`
- OAuth 2.0: `https://auth.korenet.cloud`
- Sandbox: `https://sandbox.citizens-financial.korenet.cloud`
