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

Every tool in a non-prohibited tier of
`services/mcp-entra-edge/chatgpt-tool-policy.v1.yaml` — owner decision
2026-11-29 ("all") opened `READ`, `READ_SENSITIVE`, `MEMORY_READ`,
`FEDERATION_QUERY` and `WORKFLOW_INITIATION`. That covers fleet discovery,
service health, PNR status, treasury/bank/Fabric observability, knowledge
graph, agent memory, GitHub development state, USETTL membership and Node
Desk crossings, payroll planning, agent messaging (`agents.ask`/`benjii.ask`/
`global_benjii.ask` + `agents.inbox`/command status), and Teams
notifications (`teams.notify`/`nodedesk.teams_notify`). State-changing tools
still require their own exact confirm phrases.

Still closed: generic MCP pass-through (`korenet.mcp_*`,
`nodedesk.sovereign_call`/`controlplane_call`) and all financial execution —
prohibited tiers that can never be exposed. Unknown or newly added tools are
denied until classified. A missing or invalid policy makes the edge return
503.

The package ships three skills (`skills/`): `sovereign-bridge` (fleet,
treasury, bank, Fabric, knowledge, memory, GitHub, messaging, notifications),
`node-desk` (USETTL + crossings) and `payroll-operations` (gross preview,
statutory draft reconcile, evidence checklist, roster/policy summaries).

## Installation (workspace administrator)

Blocked on the items below; do these in order once they are unblocked.

1. **Owner (Bryan):** create or choose the OpenAI workspace that will host the
   connector and approve the read-only scope above.
2. **Entra admin:** on app registration `40509499-c09d-481f-ba4b-8e514efcad0f`
   (tenant `c44685be-fd01-4433-a3b6-c46d3e11b82c`) add the redirect URI that
   ChatGPT shows when the connector is created (copy the exact callback from the ChatGPT MCP server management page;
   the stable form is `https://chatgpt.com/connector_platform_oauth_redirect`
   and a connection may instead have a callback-specific URI), and grant
   `https://mcp-sovereign-entra.korenet.cloud/mcp/user_impersonation` admin consent (the connector URL is the registered resource indicator — ChatGPT sends it as the Entra `resource` parameter; AADSTS9010010 results if scope and resource disagree).
   The `plugin.json` `extensions.com.openai.mcpServers` block declares this
   client (`mode: "provided"`), the Entra authorize/token endpoints and the
   `user_impersonation` scope (`mcp.json` itself stays minimal — only
   `type`/`url` are schema-legal per server), so
   the workspace connector prompts each member for the Entra login on first
   use. Enter the client secret in the ChatGPT connection form when prompted —
   it is never stored in the package.
3. **Platform engineering:** build and push `mcp/entra-edge` from
   `services/mcp-entra-edge/` (manifest currently references `0.3.6`; use the reviewed new immutable image for this fix) and roll out `k8s.yaml` in
   an owner-approved window. Confirm `GET /readyz` reports the policy version.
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

## v0.7.0 — Microsoft 365 surface

Adds 20 read-only `m365.*` tools to the exposed surface (gateway `77.7.26`,
edge `0.3.4`): Teams (teams/channels/messages/members/search), OneDrive,
SharePoint and M365 Copilot document signals — all proxied through the
gateway to the Work IQ fleet servers (`workiq-teams`, `workiq-onedrive`,
`workiq-sharepoint`, `workiq-copilot`), so they inherit the same Entra
edge, fail-closed policy and provenance envelope as every other tool.
Content-bearing reads are `READ_SENSITIVE`; structural lists are `READ`.
These run under the fleet's app-level Graph permissions — they are NOT the
member's delegated M365 mail/files/teams (no `Mail.*` user scope exists on
this connector). `msgraph.postTeamsMessage` and Graph subscription writers
remain unexposed.

## v0.6.1 — schema-valid connector manifest

`mcp.json` previously carried a `com.openai` auth block inside the server
entry, which violates the Agent Plugins `mcp.schema.json` (`additionalProperties:
false` on server objects) and caused ChatGPT to drop the whole MCP server.
`mcp.json` is now minimal (`type` + `url` only); the Entra `provided`-client
OAuth declaration lives in `plugin.json` under
`extensions.com.openai.mcpServers.korenet-sovereign.auth`, where extension
namespaces are free-form.

## v0.6.0 — Fabric read surface + messaging/notifications coverage

Adds the three read-only Fabric tools (`fabric.query`, `fabric.health`,
`fabric.repair`) to the exposed surface — gateway `77.7.25`, edge `0.3.3`.
`fabric.repair` only diagnoses and proposes; `fabric.execute`,
`fabric.sqlExecute` and `fabric.confirmRoute` remain unregistered/state-changing
and are never exposed (FINANCIAL_EXECUTION posture). `sovereign-bridge` now
documents the full two-way messaging loop (`agents.ask`/`benjii.ask`/
`global_benjii.ask` out, `agents.inbox`/`command_status`/`command_history` back)
and the Teams notification path (`teams.notify`/`nodedesk.teams_notify`) — the
only popup/alert channel available, since ChatGPT cannot raise OS
notifications itself. No stubs: every documented tool is registered in the
gateway and classified in the fail-closed policy.

## v0.5.0 — full exposed surface

Restores the v0.4.0 package (full Entra `provided`-client OAuth, brand assets,
payroll skill) after a merge regression reverted `main` to v0.2.0, and adds
`skills/sovereign-bridge` + `skills/node-desk` so the package covers the whole
non-prohibited tool surface. The edge also serves
`/.well-known/ai-plugin.json` for legacy ChatGPT plugin discovery; OAuth is
the same Entra v2.0 flow on every GPT version.

## v0.4.0 — payroll module and OAuth entrance

This version preserves the existing plugin name, single MCP endpoint and Entra
OAuth client configuration. It adds a payroll operating skill for the gateway's
already registered payroll.gross_preview, payroll.reconcile_statutory_draft and
payroll.evidence_checklist tools. payroll.roster_summary and payroll.policy_summary
were subsequently opened with the rest of the non-prohibited tiers (v0.5.0).
No employee registration or preload is implemented by this package.

Workspace members should connect via the host's Microsoft Entra sign-in flow.
The provided client ID, tenant-specific authorization/token URLs and delegated
scope are registration metadata, not credentials. A client secret, if required,
must be entered through the supported connection setup, never bundled. The edge
publishes OAuth protected-resource and authorization-server metadata in
services/mcp-entra-edge/app.py. Verify the live metadata, PKCE, callback URI,
audience, tenant and delegated scope before changing the client mode. Do not
switch to DCR/CIMD or the unfiltered gateway without a verified compatible
registration flow. No static access token or bearer is required by the package.

Managed workspace update: republish this source into the existing plugin,
retaining its audience and app binding. Verify Entra sign-in and actual tools/list
from the workspace; source merge does not prove deployment or connection.

## OAuth entrance repair and acceptance

The edge now supplies a standards-based HTTP 401 Bearer challenge with a
protected-resource metadata URL and the canonical delegated scope, including
for unauthenticated GET requests. The path-specific metadata endpoint
`/.well-known/oauth-protected-resource/mcp` and root endpoint return identical
metadata. This is a code change, not proof of a live deployment or successful
ChatGPT registration. Preserve the existing app identity and use the Entra edge,
not the unrestricted gateway. Do not put a client secret in a plugin archive.

After approved deployment, verify public TLS, /readyz, the HTTP 401 challenge
and both metadata paths, then complete the host-provided Entra sign-in using the
exact displayed redirect URI. In the real ChatGPT connection perform initialize,
tools/list and korenet.discover; retain the original provenance and correlate
with the edge policy audit. Confirm prohibited tools are absent. If the host
has no tool catalogue or the external federation has no verified endpoint,
report blocked; do not substitute local tools, stub responses or an invented
Global General Benjii identity. The connection can be a one-click user entry
point only after the administrative registration and consent prerequisites.

## V2 candidate 0.8.0 — Benjii presence and explicit federation target

The ChatGPT feature discovery prompts expose the existing classified
`global_benjii.identify`, `global_benjii.status` and `global_benjii.ask` tools.
MCP and REST now share the same signed internal presence checks. All failed
probes report UNAVAILABLE; partial successes report DEGRADED. A configured
credential is not proof of live presence. `global_benjii.ask` defaults to the
internal Command Center for backward compatibility; set `target: external`
only to request the original external identity. This returns UNVERIFIED and
sends no prompt until independent federation enrollment and a reviewed secure
external adapter are implemented. There is no silent fallback. Internal queries
require the JWT signing and LICK credentials and reject redirects. A returned
command result is not proof of downstream agent dispatch.

The marketplace already declares AVAILABLE / ON_USE. That enables discovery
and first-use authentication only after supported publication/registration,
app binding and user/admin consent; it cannot automatically install an app or
force tool availability in a chat. Keep the existing private app identity,
verify the policy-filtered Entra MCP URL in its actual binding, and capture
real ChatGPT initialize, tools/list and presence tool results before claiming
activation. No new permission tier or production release is granted here.

## MCP servers (v0.15.0)

`mcp.json` declares five named servers. All point at the same governed,
Entra-authenticated, policy-filtered edge — they are named entry points,
not separate backends:

| Server | Focus | URL |
|---|---|---|
| `korenet-sovereign` | Full sovereign intelligence surface | `https://mcp-sovereign-entra.korenet.cloud/mcp` |
| `node-desk` | `nodedesk.*` / `usettl.*` crossings and membership | same |
| `payroll` | `payroll.*` planning and evidence | same |
| `sovereign-bridge` | `korenet.*`, `treasury.*`, `bank.*`, `fabric.*`, `benjii.*`, `global_benjii.*` | same |
| `mcp-hub` | All-tools aggregate (every tool the policy exposes) | same |

Each server carries the same Entra OAuth block in `plugin.json` →
`extensions.com.openai.mcpServers.<name>.auth`:

- Client ID: `40509499-c09d-481f-ba4b-8e514efcad0f` (provided client, `client_secret_post`)
- Authorization URL: `https://login.microsoftonline.com/c44685be-fd01-4433-a3b6-c46d3e11b82c/oauth2/v2.0/authorize`
- Token URL: `https://login.microsoftonline.com/c44685be-fd01-4433-a3b6-c46d3e11b82c/oauth2/v2.0/token`
- Scopes: `openid profile email offline_access https://mcp-sovereign-entra.korenet.cloud/mcp/user_impersonation`
- Resource (sent by ChatGPT): `https://mcp-sovereign-entra.korenet.cloud/mcp`

The client secret is entered once in the workspace connector form — never in this package.

Merged from KoreNet plugin v2: `korenet-sovereign`, `node-desk-usettle`,
`iron-sheikh` and `nodedesk-swarm` skills.


## v0.16.0 — unified Sovereign Identity Fabric
The earlier five-server v0.15 layout above is historical. The current package declares only `korenet-sovereign`; Node Desk, payroll, bridge, MCP Hub, Work IQ, Executor, Finality and Ledger Truth remain named tools on the same gateway, not separate OAuth connectors. Reconnect the upgraded package if the host requires consent. Existing browser SSO may reduce prompts; connector tokens cannot be copied from another app. See `skills/sovereign-identity-fabric/SKILL.md` for delegated Graph identity proof and Azure/Dev Box diagnostics. The Entra edge now handles all 20 m365.* routes with caller-delegated OBO, no app-only fallback. Internal fleet workloads retain their separate identities. Production consent and live authorization acceptance remain mandatory. No production entitlement is granted by this package.


### Deployment acceptance
The edge resource app is currently configured as `40509499-c09d-481f-ba4b-8e514efcad0f`. Provision `KORENET-ENTRA-EDGE-OBO-CLIENT-SECRET` in `koreconfigsa` only after verifying that the credential belongs to that resource application. Do not assume the separate ChatGPT OAuth client secret belongs to this app. The CSI provider mounts the secret read-only; grant the existing workload identity secret-specific access through authorized infrastructure governance. Confirm minimum required delegated Graph permissions and consent per operation; do not grant blanket roles. Build and scan the new immutable edge image, pin its digest in the deployment manifest, run canary tests using two different users and denied-access cases, then obtain independent release approval. A successful OBO /me check proves identity only, not all operation permissions or settlement. No legacy app-only fallback is permitted for m365.* through this edge.

### Scoped inward evidence

The settlement-evidence workflow reviews `finality.requirements` and `finality.overview`. Its institutional capture and cursor feed are backend candidates, scoped to tenant and reporting-bank BIC with separate capture/read credentials. Capture does not establish posting or finality. The SQL migration and institutional provisioning require reviewed deployment; this package performs neither.

Build the complete portable package using `python integrations/chatgpt/korenet-sovereign-intelligence/package_plugin.py /tmp/korenet-plugin.zip`. This delegates to the bounded canonical packager and includes App binding, nested skill resources and connection documentation.
