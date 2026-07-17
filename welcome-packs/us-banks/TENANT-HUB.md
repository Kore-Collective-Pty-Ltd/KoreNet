# tenant.korenet.cloud — Tenant Hub Topology

> KoreNet Sovereign Rails · Kore Collective (Pty) Ltd · Reg 2020/118214/07
Classification: SOVEREIGN · INSTITUTIONAL GRADE · LICK-SIGNED · FAIL-CLOSED
SECURITY / INFRASTRUCTURE — no secrets in this pack; all credentials are Key Vault pulls.
> Generated: 2026-07-09 07:17 UTC

## What it is
`tenant.korenet.cloud` (and `tenants.korenet.cloud`, apex `korenet.cloud`, `www.korenet.cloud`) is the
**multi-tenant aggregator** served by the `korenet-portal` service on cluster `akskoreneet`.
Each institutional tenant additionally gets a branded subdomain `https://<slug>.korenet.cloud`.

## Routing
| Layer | Reference |
|---|---|
| Portal ingress | `Infrastructure/k8s/korenet-portal/ingress.yaml` |
| Tenant API routes | `Infrastructure/k8s/ingress/tenants-portal-api-routes.yaml` |
| Portal service | `korenet-portal` (ns `korenet`) |
| Tenants API | `korenet-tenants-api`, `korenet-tenants-portal-api` |

## Per-tenant model
- Each tenant has: branded subdomain, OAuth client, mTLS client cert, JWT (HS256), corridor vault + pairing.
- mTLS is **optional-verify** at ingress; the effective access gate is the **zero-trust IP allowlist**
  (`ZeroTrustController` / `ZeroTrustMiddleware`), authorized by superadmin JWT or LICK headers.
- Secrets are Key Vault pulls (Workload Identity); nothing inline.

## Tenants in this bundle
- JPMorgan Chase Bank, N.A. — `https://jpmorgan.korenet.cloud` (BIC `CHASUS33`)
- Bank of America, N.A. — `https://bank-of-america.korenet.cloud` (BIC `BOFAUS3N`)
- Citibank, N.A. — `https://citibank.korenet.cloud` (BIC `CITIUS33`)
- Wells Fargo Bank, N.A. — `https://wells-fargo.korenet.cloud` (BIC `WFBIUS6S`)
- Goldman Sachs Bank USA — `https://goldman-sachs.korenet.cloud` (BIC `GSCMUS33`)
- Morgan Stanley Bank, N.A. — `https://morgan-stanley.korenet.cloud` (BIC `MSTCUS33`)
- U.S. Bank National Association — `https://us-bancorp.korenet.cloud` (BIC `USBKUS44`)
- PNC Financial Services — `https://pnc-financial.korenet.cloud` (BIC `PNCCUS33`)
- Truist Financial — `https://truist.korenet.cloud` (BIC `SNTRUS3A`)
- Capital One, N.A. — `https://capital-one.korenet.cloud` (BIC `HIBKUS3E`)
- TD Bank US — `https://td-bank-us.korenet.cloud` (BIC `TDOMUS33`)
- HSBC Bank USA, N.A. — `https://hsbc-us.korenet.cloud` (BIC `MRMDUS33`)
- BNY Mellon — `https://bny-mellon.korenet.cloud` (BIC `IRVTUS3N`)
- State Street Bank & Trust — `https://state-street.korenet.cloud` (BIC `SBOSUS33`)
- Northern Trust — `https://northern-trust.korenet.cloud` (BIC `CNORUS44`)
- Ally Financial — `https://ally-financial.korenet.cloud` (BIC `ALLYNK21`)
- Discover Financial — `https://discover-financial.korenet.cloud` (BIC `DCRDUS31`)
- Synchrony Financial — `https://synchrony.korenet.cloud` (BIC `SYCFUS33`)
- Citizens Financial — `https://citizens-financial.korenet.cloud` (BIC `CTZIUS33`)
- Fifth Third Bank — `https://fifth-third.korenet.cloud` (BIC `FTBCUS3C`)
- KeyBank, N.A. — `https://keybank.korenet.cloud` (BIC `KEYBUS33`)
- Regions Financial — `https://regions-financial.korenet.cloud` (BIC `UPNBUS44`)
- M&T Bank — `https://m-and-t-bank.korenet.cloud` (BIC `MANTUS33`)
- Huntington Bancshares — `https://huntington.korenet.cloud` (BIC `HUNTUS33`)
- Zions Bancorporation — `https://zions-bancorp.korenet.cloud` (BIC `ZFNBUS55`)
- Comerica Bank — `https://comerica.korenet.cloud` (BIC `MNBDUS33`)
- First Citizens Bank — `https://first-citizens.korenet.cloud` (BIC `FCNBUS33`)
- Charles Schwab Bank — `https://charles-schwab.korenet.cloud` (BIC `CSCHUS6S`)
- SVB Financial Successor — `https://svb-successor.korenet.cloud` (BIC `SVBKUS6S`)
- First Republic Successor — `https://first-republic-successor.korenet.cloud` (BIC `FRBKUS6S`)
