# Workload-identity activation

The active host App is restored and the package points to its verified ID. Its explicit setup uses the existing Entra client, canonical api:// scopes, Entra authorization URL and gateway token URL with client authentication none. No client secret is entered into ChatGPT. Current gateway redemption still uses the deployed server-side credential; do not describe it as secretless.

Keep connections/secretless-mcp.json as the gateway-authorization candidate. After the digest-pinned image, projected AKS token, app federation and exact callback allowlist are verified live, switch the host authorization URL and package authorization URL to https://mcp-sovereign.korenet.cloud/oauth/authorize. Preserve the current verified App ID, account and scopes. Test login, authenticated discovery, a harmless read and refresh. Never recreate the App just to refresh tools.

Dynamic hub selection additionally requires sessionful transport and verified ingress affinity.
