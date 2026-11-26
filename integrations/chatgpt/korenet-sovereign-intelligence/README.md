# KoreNet Sovereign Intelligence — ChatGPT connector package

Status: **NOT CONNECTED.** No OpenAI workspace, ChatGPT app or connector
registration exists yet (`SN-AI-CHATGPT` is `NOT_FOUND` in
`config/supernodes/supernode-registry.v1.yaml`). Nothing in this package has
been installed in ChatGPT or tested from ChatGPT.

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
   ChatGPT shows when the connector is created, and grant
   `api://40509499-c09d-481f-ba4b-8e514efcad0f/user_impersonation`. Entra ID
   does not support dynamic client registration, so ChatGPT must be given a
   pre-registered client ID. Whether the ChatGPT workspace accepts a manual
   client ID is **NOT VERIFIED**.
3. **Platform engineering:** build and push `mcp/entra-edge:0.3.0` from
   `services/mcp-entra-edge/` and roll out `k8s.yaml` in an owner-approved
   window. Confirm `GET /readyz` reports the policy version.
4. **Workspace administrator:** add a custom MCP connector in ChatGPT with the
   URL in `mcp.json`, OAuth authentication, and the metadata in `plugin.json`.
5. **Evidence:** record a real ChatGPT `tools/list` and one `tools/call`
   through the edge (correlation IDs from the edge's
   `chatgpt.policy.decision` audit log) as `FEDERATION_HANDSHAKE` evidence on
   `SN-AI-CHATGPT`. Until then the node stays `NOT_FOUND` / `NOT_CERTIFIED`.

`mcp.json` and `plugin.json` follow the agent-plugins.org 1.0.0 schemas the
original package used; whether ChatGPT imports them directly is **NOT
VERIFIED** — the URL and auth type may need to be entered by hand.
