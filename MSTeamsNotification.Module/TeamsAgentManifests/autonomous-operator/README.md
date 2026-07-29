# Autonomous Operator  -  KoreNet Foundry Toolkit Agent Manifest

<<<<<<< HEAD
**Version**: 111.1.2
**Bot ID / App ID**: `e27d344e-568d-4d2a-bd46-30207143337a`
**Folder**: `operator-guided-operator`
**Generated**: 20260720_030549
=======
**Version**: 113.0.0
**Bot ID / App ID**: `838c2000-0daf-43db-a934-62a84806f0ab`
**Folder**: `operator-guided-operator`
**Generated**: 20260727_165107
>>>>>>> origin/main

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

## Agents 365 / Entra Access Posture

- Declares Copilot/Agents 365 availability through `copilotAgents` and declarative agent manifest v1.6.
- Uses `EntraOnBehalfOf` for plugin calls and requires tenant admin consent before privileged Graph, Agents 365, or directory access is runtime-healthy.
- Global Administrator / Privileged Role Administrator consent is an admin gate, not an automatic privilege grant performed by this ZIP.

## GitHub Repository Access Posture

- Declares repository access for `Kore-Collective-Pty-Ltd/KoreNet` through the `getGitHubRepositoryAccess` tool contract.
- Expected runtime credential is a repository-scoped GitHub App or fine-grained token; no credential is embedded in the ZIP.

## Cluster / Running Environment Access Posture

- Declares AKS/cluster runtime access through `getClusterRuntimeAccess`.
- Platform administrator access is emergency-approved and must be granted through audited RBAC/workload identity outside the manifest.

## Training Completion

- Persona instructions, conversation starters, fleet roster discovery, two-way comms, EventHub callbacks, Graph messaging, GitHub posture, cluster posture, and Agents 365/Entra posture are stamped in schema-valid Copilot instructions and tool contracts.
- Runtime health must be verified through `/api/v1/fleet/manifests/health` and the posture tools before production execution.
- GT training certificate: `GT-L0-AUTONOMOUS-OPERATOR-20260714-E27D344E` (catalog-published package attestation)

## EventBus Topics

### Error Routing (outbound  -  all errors)
- `korenet-infrastructure-errors`
- `korenet-payment-errors`
- `korenet-settlement-errors`
- `korenet-compliance-errors`

### Domain Events (outbound  -  normal operations)
- `korenet-infrastructure-events`

## Governance

- Any change to this manifest requires regenerating the ZIP via `Build-AgentManifests.ps1`
- All tool errors MUST call `publishError` before returning
- EventHub is a downstream telemetry/event bus  -  NOT an agent discovery mechanism
- Copilot <-> Agent binding is via published Foundry Toolkit agent + this manifest only
- Admin consent, Agents 365 assignment, GitHub credentials, and cluster RBAC are runtime gates and must never be hard-coded into the ZIP

## Files in this ZIP

| File | Purpose |
|------|---------|
| `manifest.json` | Microsoft 365 / Teams app manifest (schema v1.24) |
| `declarative-agent-manifest.json` | Copilot declarative agent configuration |
| `korenet-tools-plugin.json` | API plugin manifest for standard tool contracts |
| `korenet-tools-openapi.json` | OpenAPI 3.0.1 spec for all tool endpoints |
| `color.png` | 192×192 color icon |
| `outline.png` | 32×32 outline icon |
| `README.md` | This file |