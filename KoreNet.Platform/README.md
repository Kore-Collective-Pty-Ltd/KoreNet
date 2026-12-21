# KoreNet.Platform — Unified Agent Platform Control Plane

`KoreNet.Platform` is the ASP.NET Core control plane that turns KoreNet from a collection of
APIs into a **dynamic capability platform**. It provides the Tool Hub, auto-generated MCP
catalog, centralized governance / approval / audit / orchestration, an event-driven backbone,
multi-tenancy, and full versioning — so a new tool can be **deployed, registered, governed,
discovered, audited, orchestrated, versioned, MCP-exposed, feature-flagged, tenant-scoped, and
made immediately available to agents with no code change or redeploy of the orchestrator, MCP
server, or API gateway**.

It ships as a self-contained library plus a minimal-API surface any host can mount:

```csharp
builder.Services.AddKoreNetPlatform(gov =>
{
    gov.ApprovalRiskThreshold = 75;
    gov.HardCostCap = 10_000m;
});

var app = builder.Build();
app.UseKoreNetPlatform();   // correlation middleware (correlationId + causationId)
app.MapKoreNetPlatform();   // Tool Hub, /mcp, orchestrations, approvals, audit, agents
```

## Architecture → implementation map

| Requirement | Type(s) |
|---|---|
| Tool Hub registry (single source of truth, dynamic register/discover/version/health/hot-swap) | `IToolRegistry` / `InMemoryToolRegistry` |
| Unified tool contract & metadata (versioned, API-first) | `ToolMetadata`, `ToolDescriptor`, `ToolExecutionRequest/Result` |
| Hot-swap (enable/disable/upgrade/rollback/promote/canary/blue-green/feature-flag) | `IToolRegistry` mutators, `ToolLifecycle`, `ReleaseChannel`, `DeploymentStrategy` |
| MCP auto-generation from Tool Hub (no hardcoded catalog, tenant/permission/approval filtering) | `IMcpCatalogGenerator` / `McpCatalogGenerator`, `GET /mcp` |
| Central orchestration (sequential + parallel, retries, fallbacks, HITL, simulate) | `IOrchestrationEngine` / `OrchestrationEngine` |
| Central governance (RBAC, ABAC, cost, rate-limit, risk, approval routing, tenant/lifecycle) | `IGovernanceEngine` / `PolicyGovernanceEngine`, `RateLimiter` |
| Approval engine (pre/post, human, multi-stage, risk-based, conditional) | `IApprovalEngine` / `InMemoryApprovalEngine` |
| Central audit (every governed action) | `IAuditSink` / `InMemoryAuditSink`, `AuditRecord` |
| Event-driven backbone + standard domain events | `IEventPublisher`, `PlatformEvent` hierarchy |
| Correlation standard on every request/event/log/tool call | `CorrelationContext`, `CorrelationMiddleware` |
| Agent framework (discover via hub, never hold tool URLs) | `IAgentRegistry`, `AgentDescriptor` |
| Multi-tenancy & versioning | tenant/agent scoping on `ToolDescriptor` + `ToolQuery`, `SemanticVersion` |
| Pluggable tool invocation (ASP.NET, FastAPI, external, in-proc) | `IToolInvoker` → `HttpToolInvoker` / `DelegateToolInvoker` |

## Pluggability (zero-downtime, swap without redesign)

Every subsystem is an interface registered with `TryAdd`, so a production host swaps any of them
without touching platform code:

- **Event bus** — replace `InMemoryEventPublisher` with a Service Bus / Event Grid / Event Hub adapter.
- **Audit** — replace `InMemoryAuditSink` with Postgres / Cosmos / Elastic.
- **Tool Hub / approvals** — back with durable storage (CQRS read/write) behind the same interfaces.
- **Invoker** — `UsePlatformToolInvoker<T>()` for in-process, containerized, or signed transports.

FastAPI AI services (embeddings, vector search, RAG, memory, LangGraph, etc.) self-register into
the Tool Hub via `POST /api/toolhub/register` and are governed/orchestrated identically to
ASP.NET Core tools — FastAPI is optional and used only for AI-specific workloads.

## Control-plane endpoints

```
POST   /api/toolhub/register
GET    /api/toolhub/tools            GET /api/toolhub/tools/{tool}
GET    /api/toolhub/tools/{tool}/versions
GET    /api/toolhub/categories       GET /api/toolhub/capabilities
POST   /api/toolhub/tools/{tool}/{enable|disable|rollback|promote|feature|health}
DELETE /api/toolhub/tools/{tool}
GET    /mcp                          (auto-generated, filtered MCP catalog)
POST   /api/orchestrations/run       POST /api/orchestrations/simulate
GET    /api/orchestrations/{id}      GET /api/orchestrations/history
POST   /api/approvals/request        POST /api/approvals/approve   POST /api/approvals/reject
GET    /api/audit
POST   /api/agents/register          GET /api/agents ...
```

## Safety posture

The platform decides work; **tools only perform work** and contain no orchestration or governance
logic. Governance is **fail-closed**: any unmet hard policy denies execution, and denied executions
publish a `PolicyViolation` event and an audit record. Nothing here executes payments or
settlements — it is the governance/observability/orchestration control plane.

## Build & test

```bash
dotnet test KoreNet.Platform.Tests/KoreNet.Platform.Tests.csproj -c Release
```

41 tests cover Tool Hub hot-swap/versioning/rollback, governance (RBAC/ABAC/tenant/cost/risk/
rate-limit), MCP dynamic regeneration + filtering, orchestration (sequential/parallel/retry/
fallback/deny/approval-pause/simulate), approvals (multi-stage/reject), and audit/event correlation.
