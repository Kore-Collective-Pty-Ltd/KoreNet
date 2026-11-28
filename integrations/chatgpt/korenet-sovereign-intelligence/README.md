# KoreNet Sovereign Intelligence — ChatGPT workspace connector package

Status: **NOT CONNECTED.** No OpenAI workspace, ChatGPT app or connector
registration exists yet (`SN-AI-CHATGPT` is `NOT_FOUND` in
`config/supernodes/supernode-registry.v1.yaml`). Nothing in this package has
been installed in ChatGPT or tested from ChatGPT.

This is a **workspace-managed connector**: a workspace admin publishes it once
and grants it to selected roles; each member is then prompted to sign in with
their Microsoft Entra account the first time they use it (`policy.authentication:
ON_USE` in `.agents/plugins/marketplace.json`). There is no shared bearer and no
API key — every call carries the member's own delegated Entra token, verified
at the edge against issuer, audience, tenant and the `user_impersonation`
scope.

## What ChatGPT would connect to

```
ChatGPT ──OAuth (Entra ID)──▶ mcp-sovereign-entra.korenet.cloud/mcp
                              services/mcp-entra-edge
                              • verifies the Entra JWT (issuer, audience, tenant, expiry)
                              • enforces chatgpt-tool-policy.v1.yaml (fail-closed)
                              ▼
                              mcp-sovereign-gateway (Tools/mcp-sovereign-gateway-server)
```

The connector URL is the Entra edge, never the raw gateway
(`mcp-sovereign.korenet.cloud`), because only the edge filters what ChatGPT can
see and call.

## What ChatGPT can do through it

Only tools in the `READ` tier of
`services/mcp-entra-edge/chatgpt-tool-policy.v1.yaml`: fleet discovery,
service status/health, PNR status, identity/status inspection, bank
connectivity overviews and settlement/liquidity observability reads.

Closed until the owner decides otherwise: transaction-level bank data, agent
memory, prompts to external agents (General Benjii's external identity is not
verified), and workflow initiation. Generic MCP pass-through and all financial
execution are prohibited. Unknown or newly added tools are denied until they
are classified. A missing or invalid policy makes the edge return 503.

## Installation (workspace administrator)

Blocked on the items below; do these in order once they are unblocked.

1. **Owner (Bryan):** create or choose the OpenAI workspace that will host the
   connector and approve the read-only scope above.
2. **Entra admin:** on app registration `40509499-c09d-481f-ba4b-8e514efcad0f`
   (tenant `c44685be-fd01-4433-a3b6-c46d3e11b82c`) add the redirect URI that
   ChatGPT shows when the connector is created (the workspace connector flow
   uses `https://chatgpt.com/connector_platform_oauth` and per-install
   `/connector/oauth/<id>` callbacks), and grant
   `api://40509499-c09d-481f-ba4b-8e514efcad0f/user_impersonation` admin consent.
   The `mcp.json` auth block already declares this client (`mode: "provided"`),
   the Entra authorize/token endpoints and the `user_impersonation` scope, so
   the workspace connector prompts each member for the Entra login on first
   use. Enter the client secret in the ChatGPT connection form when prompted —
   it is never stored in the package.
3. **Platform engineering:** build and push `mcp/entra-edge:0.3.0` from
   `services/mcp-entra-edge/` and roll out `k8s.yaml` in an owner-approved
   window. Confirm `GET /readyz` reports the policy version.
4. **Workspace administrator:** publish the plugin to the workspace — in the
   ChatGPT desktop app the repo marketplace at `.agents/plugins/marketplace.json`
   exposes it under **KoreNet Workspace** (`installation: AVAILABLE`,
   `authentication: ON_USE`), then **Publish** it to the workspace and assign
   roles. Members then get the Entra sign-in prompt on first use.
5. **Evidence:** record a real ChatGPT `tools/list` and one `tools/call`
   through the edge (correlation IDs from the edge's
   `chatgpt.policy.decision` audit log) as `FEDERATION_HANDSHAKE` evidence on
   `SN-AI-CHATGPT`. Until then the node stays `NOT_FOUND` / `NOT_CERTIFIED`.

`plugin.json` and `mcp.json` follow the Agent Plugins 1.0.0 schemas with the
`com.openai` extension for OpenAI-specific auth and interface metadata. Whether
ChatGPT imports the package directly versus requiring the connector to be
entered by hand in workspace settings is **NOT VERIFIED** — the URL, OAuth
client and scopes in `mcp.json` are the values to enter either way.
