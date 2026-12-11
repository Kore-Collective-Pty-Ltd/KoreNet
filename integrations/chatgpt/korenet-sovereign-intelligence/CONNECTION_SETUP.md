# Connection setup — 0.20.4

Use the KoreNet Sovereign Gateway App linked by .app.json. Its host settings now resolve under the readable gateway name. The unavailable predecessor App is no longer referenced.

MCP endpoint: https://mcp-sovereign.korenet.cloud/mcp
Entra client: b145aae8-d696-45db-b2f3-edb06cf75c32
Tenant: c44685be-fd01-4433-a3b6-c46d3e11b82c
Authorization endpoint: https://login.microsoftonline.com/c44685be-fd01-4433-a3b6-c46d3e11b82c/oauth2/v2.0/authorize
Token endpoint: https://mcp-sovereign.korenet.cloud/oauth/token
Client setup: provided client ID; token endpoint authentication none; no client secret in ChatGPT.
Callback: https://chatgpt.com/connector/oauth/6Uow2pAvDS6F
KoreNet scopes: api://b145aae8-d696-45db-b2f3-edb06cf75c32/KoreNet.Read and api://b145aae8-d696-45db-b2f3-edb06cf75c32/KoreNet.Write. Request openid/profile/offline_access as well.

Do not select automatic dynamic registration or the legacy HTTPS scope aliases. Live metadata remains stale until the prepared gateway image is activated; the current host connection explicitly overrides those defaults. Do not call registration as a diagnostic: the legacy server implementation can expose credentials and change redirects.

The host reports a primary connected account and records the KoreNet scope grants. Check authenticated tool access separately. A package upload or a healthy HTTP endpoint proves neither execution nor backend federation.

All 13 MCP declarations and 50 skills are retained. Node Desk, Payroll, Sovereign Bridge and Hub remain gateway module aliases. Direct services and Work IQ keep their separate resource authentication. No universal token forwarding or access-control bypass is authorized.
