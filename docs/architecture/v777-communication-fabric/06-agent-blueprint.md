# 06 — Agent Blueprint

The blueprint every V777 agent conforms to. Existing fleet agents (see `AGENTS.md`) are
already generated from `infra/agent-registry/agents.yaml`; this blueprint defines the
full package + catalogue contract each one satisfies and how new agents are onboarded.

## Agent package surfaces (all 15 required)

| Surface | Artifact / binding | Notes |
|---|---|---|
| Copilot agent | `TeamsAppPackages/<agent>-copilot-manifest-*.zip` | RAI-compliant manifest |
| Teams agent | `teams_app_manifests/<agent>/` | Two-way messaging + cards |
| Bot Service bot | Bot Framework registration | App ID in Key Vault |
| Foundry assistant | `config/fleet/orchestration-agents.option3.yaml` | Model + tool binding |
| Entra app registration | Key Vault app-id reference | Never inline |
| Managed identity | Workload Identity federated credential | No secrets |
| MCP surface | `.vscode/mcp.json` entry | Declared tools only |
| REST API | OpenAPI operation set | `operationId` + error schema |
| gRPC endpoint | `.proto` service | mTLS required |
| OpenAPI spec | `openapi.yaml` per service | Spec-first |
| Event definition catalogue | Emitted `eventType`s + topics | correlationId mandatory |
| Audit trail | KoreChain-anchored records | Immutable |
| Dashboard | Teams + Grafana + Fabric tiles | Health + metrics |
| Forms | Adaptive Card forms | Approval inputs |
| Approval workflows | runbook-executor bindings | Gated (Tier-2) |

## Catalogue contract (registered in all 8 registries)

Each agent MUST appear in: copilot-catalogue, teams-catalogue, fleet-registry,
mcp-registry, foundry-registry, tool-registry, service-registry, api-registry — and
publish: description, skills, tools, mcpServers, apis, permissions, ownership, status,
health, correlationInformation.

`Scripts/v777/verify-fabric.ps1` fails CI if an agent is missing any required registry
or published field (the no-silos + no-orphan invariant).

## Agent identity + authority

```mermaid
flowchart LR
  A[Agent] --> KID[KoreID issued]
  KID --> PP[Passport for cross-entity]
  A --> MI[Managed Identity]
  MI --> KV[Key Vault: LICK key, mTLS cert]
  A --> JWT[JWT aud korenet-fleet]
  A --> TIER{Authority tier}
  TIER -->|Tier-0/1| AUTO[Autonomous]
  TIER -->|Tier-2| GATE[Confirmation phrase + PNR preflight]
```

## Onboarding a new agent (deterministic, idempotent)

1. Add the entry to `infra/agent-registry/agents.yaml` (single source of truth).
2. Run `python Scripts/generate_agent_registry.py` → regenerates `FleetRegistry.cs`,
   `MSTeamsNotification.Module/fleet-registry.json`, and Bot agent appsettings.
3. Issue identity: `python Scripts/issue_fleet_koreids.py` (KoreID + passport, idempotent).
4. Declare MCP tools in the agent `.agent.md` and `.vscode/mcp.json`.
5. Publish Copilot/Teams manifests (RAI wording verified).
6. Run `Scripts/v777/verify-fabric.ps1` → confirms all surfaces + registries present.

## Communication capability matrix (per agent)

Every agent supports patterns 1–20 through the shared Common.Fabric messaging layer;
domain agents additionally bind the transports relevant to their role (e.g. settlement
agents bind gRPC + Service Bus; Teams-facing agents bind Graph + SignalR). No agent is
single-transport — the fallback transport is always wired.
