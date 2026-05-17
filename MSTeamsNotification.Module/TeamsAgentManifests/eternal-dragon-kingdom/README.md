# Eternal Dragon Kingdom — KoreNet Fleet Agent Manifest

## Agent Identity

| Field | Value |
|---|---|
| **Agent ID** | `kore_agent_eternal_dragon_kingdom` |
| **Bot ID (GUID)** | `6c72117b-24e4-41ce-b820-c4e571b71ecd` |
| **DA Manifest ID** | `da-6c72117b-24e4-41ce-b820-c4e571b71ecd` |
| **Folder** | `eternal-dragon-kingdom/` |
| **Rank** | `ULTRA_CRITICAL` |
| **GT Code** | `GT-L0-ETERNAL-DRAGON-20260509-E6F7A8B9` |
| **Accent Color** | `#1A0A2E` (royal deep purple) |
| **Manifest Version** | `v80.0.0` |
| **Teams Schema** | `v1.19` |
| **DA Schema** | `v1.6` |
| **Plugin Schema** | `v2.2` |

## API Endpoints

| Endpoint | URL |
|---|---|
| Bot Framework messages | `https://teams-bot.korenet.cloud/api/messages` |
| Agent status | `https://api.korenet.cloud/api/v1/agent/kore_agent_eternal_dragon_kingdom/status` |
| EventHub callback | `https://api.korenet.cloud/api/v1/callbacks/events` |
| Treasury dashboard | `https://api.korenet.cloud/treasury-dashboard.html` |
| Dragon vaults dashboard | `https://api.korenet.cloud/dragon-vaults-dashboard.html` |

## Key Vault Secret References

| Secret | Path |
|---|---|
| Azure Client ID | `agents/kore_agent_eternal_dragon_kingdom/azure-client-id` |
| Azure Client Secret | `agents/kore_agent_eternal_dragon_kingdom/azure-client-secret` |
| LICK HMAC Key | `agents/kore_agent_eternal_dragon_kingdom/lick-hmac-key` |

## EventBus Integration (Two-Way)

### Outbound (publish)
| Topic | Purpose |
|---|---|
| `korenet-settlement-errors` | Settlement failures and conflicts |
| `korenet-vault-errors` | Dragon vault lock conflicts, access failures |
| `settlement.state.changed` | Settlement domain events |
| `royal.treasury.settled` | Treasury settlement confirmations |

### Inbound (receive)
- EventHub callback: `X-KoreNet-AgentId: 6c72117b-24e4-41ce-b820-c4e571b71ecd`
- Callback endpoint registered at: `https://api.korenet.cloud/api/v1/callbacks/events`

## Microsoft Graph API Permissions

| Permission | Type | Purpose |
|---|---|---|
| `Chat.ReadWrite` | Delegated | Read/write Teams chat messages |
| `ChannelMessage.Send` | Delegated | Post to Teams channels |
| `ChannelMessage.Read.Group` | RSC Application | Read group channel messages |
| `ChannelMessage.Send.Group` | RSC Application | Send to group channels |
| `TeamsActivity.Send.Group` | RSC Application | Send activity notifications |
| `TeamMember.Read.Group` | RSC Application | Read team members |
| `ChatMessage.Read.Chat` | RSC Delegated | Read chat messages |
| `ChatMessage.Send.Chat` | RSC Delegated | Send chat messages |
| `OnlineMeeting.ReadWrite.Chat` | RSC Delegated | Manage meeting context |

## Agents 365 / Entra Posture

- Auth runtime: `EntraOnBehalfOf`
- Tenant admin consent required for: Chat.ReadWrite, ChannelMessage.Send, directory access
- Role required: Global Administrator or Privileged Role Administrator for privileged ops
- Never self-elevate; fail closed if consent or RBAC is missing

## GitHub Access Posture

- Repository: `Kore-Collective-Pty-Ltd/KoreNet`
- Token type: repository-scoped GitHub App or fine-grained PAT
- Minimum posture: repository metadata, contents, issues, pull requests, actions (read)
- No credential embedded in manifest — runtime-provided only

## AKS / Cluster Access Posture

- Access via audited workload identity or kubeconfig RBAC
- Cluster-admin operations: break-glass/admin-approved only
- Verified via `getClusterRuntimeAccess` tool before any execution

## LICK Authentication

- HMAC-signed evidence required for sovereign treasury operations
- Key ref: `agents/kore_agent_eternal_dragon_kingdom/lick-hmac-key` (Azure Key Vault)

## Manifest Files

| File | Purpose |
|---|---|
| `manifest.json` | Teams app manifest (v1.19) |
| `declarative-agent-manifest.json` | Copilot declarative agent definition (v1.6) |
| `korenet-tools-plugin.json` | Plugin tool declarations (v2.2) |
| `korenet-tools-openapi.json` | Shared KoreNet Tools OpenAPI spec (3.0.1) |
| `color.png` | 192×192 color icon |
| `outline.png` | 32×32 outline icon |

## Build & Deployment

```powershell
# Build ZIP only for this agent
pwsh -NoProfile -File MSTeamsNotification.Module/Build-AgentManifests.ps1 -Agent eternal-dragon-kingdom

# Output
# MSTeamsNotification.Module/TeamsAgentManifests/production_zips/eternal-dragon-kingdom-copilot-manifest-v80.0.0.zip
```

## Fleet Registration (MASS/Sentinel)

- Registered in `MASSOrchestrationService.cs` as `kore_agent_eternal_dragon_kingdom`
- Live API status: `ACTIVE`, `HEALTHY` at `GET /api/v1/agent/kore_agent_eternal_dragon_kingdom/status`
- EventBus topic subscriptions active in Sentinel registry

## MCP Server Connections

All declared KoreNet MCP tools are available to this agent through the plugin runtime:
- `queryFleet`, `getAgentStatus`, `routeToAgent`, `orchestrate`
- `publishDomainEvent`, `publishError`
- `sendTeamsMessage`, `postAdaptiveCard`, `getChannelContext`
- `handleEventCallback`
- `getGitHubRepositoryAccess`, `getClusterRuntimeAccess`, `getEntraAgents365Access`
