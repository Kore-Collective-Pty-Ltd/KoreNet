# Secretless Entra OAuth and dynamic Tool Hub

Status: opt-in implementation; Entra provisioning, deployment and ChatGPT acceptance remain unverified.

The gateway remains the Entra-protected API. Interactive users still sign in to the existing tenant and app, with MFA/Conditional Access and gateway scopes unchanged. ChatGPT supplies its public client ID and S256 PKCE, with token endpoint authentication method `none` **to the gateway proxy**. The gateway adds the rotated AKS projected token as `client_assertion` when redeeming the authorization code or refresh token with Entra. The Entra app remains a confidential client. No OAuth client secret is exported, loaded or used by this code. This is not reuse of Teams/Work IQ credentials, and does not grant production execution.

## Provision and activate

1. Verify the deployed AKS OIDC issuer and service account `korenet-copilot/mcp-korenet-sa`. The existing service-account managed identity is separate from the Entra app registration. Its existing federation alone does **not** authorize the app `b145aae8-d696-45db-b2f3-edb06cf75c32`; add a federated credential directly to that app trusting the same issuer, subject and audience `api://AzureADTokenExchange`.
2. Obtain the exact ChatGPT callback from the existing registered gateway connection. No wildcard or user-submitted runtime Graph patching. Preserve the existing app registration and scopes. `scripts/configure-secretless-oauth.py` discovers the issuer, checks the tenant, prepares the credential and callback ConfigMap; default is read-only. Review its output, then use `--apply` through the authorized operator workflow. It merges approved web callbacks and creates the named credential idempotently; it grants no Graph/API/RBAC roles.
3. Build/pin the reviewed gateway image using the existing release workflow; apply its approved ConfigMap and deployment changes. Set `SOVEREIGN_SECRETLESS_OAUTH_ENABLED=true` only after verifying prerequisites; the default retains the existing routes. `AZURE_FEDERATED_TOKEN_FILE` must be injected by the AKS webhook. Both authorization-code and refresh exchanges fail closed if federation is unavailable. Remove the OAuth/Graph-SP secret env references in the changed deployment; existing fleet signing/API credentials are outside this OAuth migration.
4. Verify metadata advertises gateway `/oauth/authorize`, `/oauth/token`, S256 and client auth `none`. Check resource/issuer metadata against the intended ChatGPT host; this gateway proxies the Entra authorization server, whose issuer remains Entra. Host discovery compatibility must be tested rather than assumed from unit tests.
5. Apply the packaged `connections/secretless-mcp.json` candidate to the main plugin's effective MCP configuration **only after** the backend is live and federation is verified. Update the registered Gateway App's OAuth setup too: same client ID, gateway authorization/token endpoints, `none`, no stored OAuth secret. A package update does not modify App-owned credentials.
6. Finish user Connect, verify tenant/object ID, discover authenticated tools and exercise a harmless read. Verify refresh after expiry without any OAuth secret configured. Preserve Entra, tool entitlement and execution gates. Do not revoke the prior Entra secret until acceptance succeeds and rollback is reviewed; not loading it in the new deployment is sufficient for this migration.

Example planning command (resource identifiers/callback must come from the actual deployment and ChatGPT setup):

```bash
python scripts/configure-secretless-oauth.py --subscription SUBSCRIPTION_ID --aks-resource-group RESOURCE_GROUP --aks-name CLUSTER_NAME --redirect-uri EXACT_CHATGPT_CALLBACK --output-config oauth-configmap.json
```

No authenticated Azure CLI or cluster execution tool was available in the implementation session. These production steps have not been executed.

## Session Tool Hub

Enable `MCP_HUB_DYNAMIC_ENABLED=true` only when the ingress routes a session consistently to its gateway pod (cookie affinity supported by the actual ingress). The default remains the existing stateless full-tool transport. Dynamic mode uses authenticated, principal-bound MCP sessions with bounded capacity and idle expiry. Session loss returns 404 and requires reinitialization; it never replays a pending operation or shares a palette across users. Palette state is ephemeral; this is not durable mission storage.

Pinned tools: `hub_search_tools`, `hub_discover_server`, `hub_swap_tools`, `hub_active_tools`, existing discovery/dispatch and executor readiness. Search covers every registered gateway tool plus all upstream tools actually discovered in this session. To reach the entire registered fleet catalogue, discover relevant servers, follow every `nextCursor`, then search; undiscovered/unreachable tools are not represented as connected. Discovered tools retain upstream schemas in their catalogue entries and use an `args` wrapper for invocation. Only the current selection is exposed as immediate native MCP tools. Selection never invokes a tool, and downstream calls use the existing governed fleet transport unchanged.

The SDK emits `notifications/tools/list_changed` when registrations change. Clients must re-list tools. A host that caches its list can continue using the pinned discovery/dispatch tools; hot swapping that host's native UI is not guaranteed. REST/Custom GPT Actions keep their existing fixed OpenAPI catalogue.

## Validation

```bash
npm ci --ignore-scripts
npm run build
node --test tests/secretlessOAuth.test.cjs tests/hubToolPalette.test.cjs
```

Local tests use synthetic tokens and mocked Entra responses. They prove code behavior, not live federation, deployment, authorization or ChatGPT connection success.
