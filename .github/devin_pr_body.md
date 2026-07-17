# feat(api): serve OpenAPI 3.1 spec and add docs page

This PR integrates the comprehensive OpenAPI 3.1 specification into the KoreNet API as static assets and provides a dedicated docs page rendered via Swagger UI. Changes are additive-only and do not modify existing controllers, routes, or SwaggerGen configuration.

What’s included:
- Added KoreNet.API/wwwroot/openapi.yaml with the full OpenAPI 3.1 spec (KoreNet + KoreVault)
- Added KoreNet.API/wwwroot/docs/openapi/index.html (loads /openapi.yaml via Swagger UI CDN)
- Added minimal redirects in Program.cs:
  - /docs/openapi -> /docs/openapi/index.html
  - /docs31 -> /docs/openapi/index.html
- Kept existing SwaggerGen docs intact at /swagger

How to access:
- Raw spec: /openapi.yaml
- 3.1 Docs UI: /docs/openapi/ (or /docs31)
- Existing docs remain at /swagger

Notes:
- JWT audience remains "api.korenet.cloud" as requested; no auth settings were changed.
- No controller routes were altered in this PR.

Link to Devin run:
https://app.devin.ai/sessions/6cf5bf7174854624a3c7bbb395ea75fc

Requested by:
Bryan (@Bryankore)

Follow-up (Phase 2):
- Map and implement /customers, /accounts, /payments, /ledger/{accountId}/entries, /wallets, /wallets/{walletId}/onchain/transfer, and /events/webhook as per the 3.1 spec (with pagination, validation, idempotency, and error schema alignment).
- Add application-level rate-limiting headers and idempotency middleware where required.
