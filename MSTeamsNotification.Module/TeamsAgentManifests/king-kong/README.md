# King Kong — KoreNet Foundry Agent Manifest

**Version**: 79.0.0
**Bot ID / App ID**: `2d8aff90-9a6d-4392-96d9-64a1a1a90f5e`
**Folder**: `king-kong`
**Generated**: 20260507_051517

## Endpoints

| Endpoint | URL |
|----------|-----|
| Bot Framework / Activity | `https://teams-bot.korenet.cloud/api/messages` |
| KoreNet Orchestrator | `https://api.korenet.cloud/api/v1/orchestrate` |
| EventBus Publisher | `https://api.korenet.cloud/api/v1/events/publish` |
| Error Publisher | `https://api.korenet.cloud/api/v1/events/error` |
| Graph Messages | `https://api.korenet.cloud/api/v1/graph/messages` |
| Graph Adaptive Cards | `https://api.korenet.cloud/api/v1/graph/adaptive-cards` |
| EventHub Callback | `https://api.korenet.cloud/api/v1/callbacks/events` |

## Graph API Permissions

- `Chat.ReadWrite` (Delegated)
- `ChannelMessage.Send` (Delegated)
- `User.Read` (Delegated)
- `TeamMember.Read.Group` (RSC Application)
- `ChannelMessage.Read.Group` (RSC Application)
- `ChannelMessage.Send.Group` (RSC Application)
- `TeamsActivity.Send.Group` (RSC Application)

## EventBus Topics

### Error Routing (outbound — all failures)
- `korenet-payment-errors`
- `korenet-settlement-errors`

### Domain Events (outbound — normal operations)
- `settlement.state.changed`
- `liquidity.reservation.created`

## Governance

- Any change to this manifest requires regenerating the ZIP via `Build-AgentManifests.ps1`
- All tool errors MUST call `publishError` before returning
- EventHub is a downstream telemetry/event bus — NOT an agent discovery mechanism
- Copilot <-> Agent binding is via published Foundry agent + this manifest only

## Files in this ZIP

| File | Purpose |
|------|---------|
| `manifest.json` | Microsoft 365 / Teams app manifest (schema v1.19) |
| `declarative-agent-manifest.json` | Copilot declarative agent configuration |
| `korenet-tools-plugin.json` | API plugin manifest for standard tool contracts |
| `korenet-tools-openapi.json` | OpenAPI 3.0.1 spec for all tool endpoints |
| `color.png` | 192×192 color icon |
| `outline.png` | 32×32 outline icon |
| `README.md` | This file |