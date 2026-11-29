# BankservAfrica PayShap — Egress Allowlist Request

**Date:** 2026-11-04
**From:** Kore Collective Pty Ltd — KoreNet Platform Operations (Bryan Maiden, bryan@korenet.cloud)
**To:** BankservAfrica PayShap switch operations / integration team
**Re:** HTTPS egress allowlisting for `payshap.bankservafrica.com` (CloudFront distribution `d7llgsykxbt7s`)

## Request

Please allowlist the following dedicated static egress IP for API access to the
PayShap switch endpoint `https://payshap.bankservafrica.com/api/v1/*`:

| IP | Purpose | Region |
|---|---|---|
| **102.37.126.157** | Dedicated PayShap egress relay (static public IP, source-locked to KoreNet production only) | Azure South Africa North |

Supplementary (transitional) egress IPs used by the KoreNet production API
cluster, if your policy requires covering all outbound nodes:

| IP |
|---|
| 135.237.67.215 |
| 4.156.232.176 |
| 128.203.68.11 |
| 48.216.145.180 |
| 48.216.137.226 |
| 13.92.69.153 |

## Problem observed

Every request from KoreNet to `payshap.bankservafrica.com` — including
`GET /` — is rejected at the CloudFront edge with:

```
403 ERROR — The request could not be satisfied. Request blocked.
```

Observed CloudFront request IDs (for your WAF logs):

- `LnI1h1LrNV25Z9r_t8LDlHwmfGRZgyobPQco1lAehyQzrQx4OgTc3Q==` (2026-11-04 ~15:10 UTC, from KoreNet production)
- `xv0nViPXuM9jYb5EbaE3Y0vA1MfYPfebk1bDxq6gphrL1JUhWZtlPA==` (2026-11-04 ~15:20 UTC)
- `Jhd-NNonqYYexRk9PFgC23KehabSnOi-e-MWArdXewoQqemVRay4pg==` (2026-11-04 ~15:40 UTC, via ZA relay 102.37.126.157)

The block occurs identically from South African (102.37.x.x, 102.133.x.x) and
non-ZA source IPs, so it is a WAF allowlist rule rather than geo-restriction.

## Questions for your integration team

1. Is `payshap.bankservafrica.com` the correct endpoint for our integration
   profile? If the channel has moved (e.g., participant-bank-mediated),
   please advise the current endpoint and onboarding requirements.
2. Is the CloudFront distribution for this hostname currently active?
   A blanket edge 403 can also indicate a disabled or misconfigured
   distribution — please confirm the origin is serving.
3. Beyond the source-IP allowlist, are there required request headers,
   client-certificate (mTLS) constraints, or a WAF managed-rule group we
   should be aware of?

## Traffic profile we will send

- `POST /api/v1/payment` — ISO-20022-style PayShap credit transfers (ZAR)
- Signed per our integration contract: `X-PayShap-ApiKey`,
  `X-PayShap-Timestamp`, `X-PayShap-Nonce`, `X-PayShap-Signature`,
  `X-Sender-BIC`
- Volume: low-volume, on-demand treasury payments
