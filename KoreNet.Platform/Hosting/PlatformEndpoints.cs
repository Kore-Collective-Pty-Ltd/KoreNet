using System.Text.Json.Nodes;
using Microsoft.AspNetCore.Builder;
using Microsoft.AspNetCore.Http;
using Microsoft.AspNetCore.Routing;
using KoreNet.Platform.Approvals;
using KoreNet.Platform.Audit;
using KoreNet.Platform.Contracts;
using KoreNet.Platform.Governance;
using KoreNet.Platform.Mcp;
using KoreNet.Platform.Orchestration;
using KoreNet.Platform.ToolHub;

namespace KoreNet.Platform.Hosting;

/// <summary>
/// Maps the platform control-plane HTTP surface: Tool Hub registry/discovery, auto-generated
/// MCP catalog, centralized orchestration, approvals, audit, and agent registry. All routes
/// are API-first and carry the correlation standard via <see cref="CorrelationMiddleware"/>.
/// </summary>
public static class PlatformEndpoints
{
    /// <summary>Adds the correlation middleware that establishes the ambient context per request.</summary>
    public static IApplicationBuilder UseKoreNetPlatform(this IApplicationBuilder app)
    {
        ArgumentNullException.ThrowIfNull(app);
        return app.UseMiddleware<CorrelationMiddleware>();
    }

    /// <summary>Maps every platform endpoint into the host's routing table.</summary>
    public static IEndpointRouteBuilder MapKoreNetPlatform(this IEndpointRouteBuilder endpoints)
    {
        ArgumentNullException.ThrowIfNull(endpoints);

        MapToolHub(endpoints);
        MapMcp(endpoints);
        MapOrchestration(endpoints);
        MapApprovals(endpoints);
        MapAudit(endpoints);
        MapAgents(endpoints);
        return endpoints;
    }

    private static void MapToolHub(IEndpointRouteBuilder endpoints)
    {
        var group = endpoints.MapGroup("/api/toolhub").WithTags("ToolHub");

        group.MapPost("/register", async (ToolRegistrationDto dto, HttpContext http, IToolRegistry registry) =>
        {
            var ctx = GetContext(http);
            ToolDescriptor descriptor;
            try { descriptor = dto.ToDescriptor(); }
            catch (ArgumentException ex) { return Results.BadRequest(new { error = ex.Message }); }

            var problems = descriptor.Metadata.Validate();
            if (problems.Count > 0) return Results.BadRequest(new { errors = problems });

            var reg = await registry.RegisterAsync(descriptor, ctx, http.RequestAborted);
            return Results.Ok(Summarize(reg));
        });

        group.MapGet("/tools", (HttpContext http, IToolRegistry registry,
            string? category, string? channel, bool? mcpOnly, bool? orchestratableOnly, bool? includeDisabled,
            string? tenant, string? agent) =>
        {
            var ctx = GetContext(http);
            var query = new ToolQuery
            {
                TenantId = tenant ?? ctx.TenantId,
                AgentId = agent ?? ctx.Principal.AgentId,
                Category = category,
                Channel = ParseChannel(channel),
                McpOnly = mcpOnly ?? false,
                OrchestratableOnly = orchestratableOnly ?? false,
                IncludeDisabled = includeDisabled ?? false,
            };
            return Results.Ok(registry.Discover(query).Select(Summarize));
        });

        group.MapGet("/tools/{tool}", (string tool, IToolRegistry registry) =>
        {
            var d = registry.Get(tool);
            return d is null ? Results.NotFound() : Results.Ok(Summarize(d));
        });

        group.MapGet("/tools/{tool}/versions", (string tool, IToolRegistry registry) =>
            Results.Ok(registry.GetVersions(tool).Select(Summarize)));

        group.MapGet("/categories", (IToolRegistry registry) => Results.Ok(registry.Categories()));

        group.MapGet("/capabilities", (IToolRegistry registry) =>
        {
            var all = registry.Discover(new ToolQuery { IncludeDisabled = true });
            return Results.Ok(new
            {
                totalTools = all.Count,
                enabled = all.Count(d => d.Lifecycle == ToolLifecycle.Enabled),
                mcpEnabled = all.Count(d => d.Metadata.McpEnabled),
                orchestratable = all.Count(d => d.Metadata.Orchestratable),
                requiresApproval = all.Count(d => d.Metadata.RequiresApproval),
                categories = registry.Categories(),
            });
        });

        group.MapPost("/tools/{tool}/enable", async (string tool, HttpContext http, IToolRegistry registry) =>
            Result(await registry.EnableAsync(tool, GetContext(http), http.RequestAborted)));

        group.MapPost("/tools/{tool}/disable", async (string tool, HttpContext http, IToolRegistry registry) =>
            Result(await registry.DisableAsync(tool, GetContext(http), http.RequestAborted)));

        group.MapPost("/tools/{tool}/rollback", async (string tool, HttpContext http, IToolRegistry registry) =>
            Result(await registry.RollbackAsync(tool, GetContext(http), http.RequestAborted)));

        group.MapPost("/tools/{tool}/promote", async (string tool, string version, string channel, HttpContext http, IToolRegistry registry) =>
        {
            var ch = ParseChannel(channel);
            if (ch is null) return Results.BadRequest(new { error = $"invalid channel '{channel}'" });
            return Result(await registry.PromoteAsync(tool, version, ch.Value, GetContext(http), http.RequestAborted));
        });

        group.MapPost("/tools/{tool}/feature", async (string tool, bool enabled, HttpContext http, IToolRegistry registry) =>
            Result(await registry.SetFeatureFlagAsync(tool, enabled, GetContext(http), http.RequestAborted)));

        group.MapPost("/tools/{tool}/health", (string tool, ToolHealthDto dto, IToolRegistry registry) =>
        {
            if (!Enum.TryParse<ToolHealth>(dto.Health, ignoreCase: true, out var health))
                return Results.BadRequest(new { error = $"invalid health '{dto.Health}'" });
            registry.ReportHealth(new ToolHealthStatus(tool, health, dto.Detail, DateTimeOffset.UtcNow));
            return Results.Ok(new { tool, health = health.ToString() });
        });

        group.MapGet("/tools/{tool}/health", (string tool, IToolRegistry registry) => Results.Ok(registry.GetHealth(tool)));

        group.MapDelete("/tools/{tool}", async (string tool, HttpContext http, IToolRegistry registry) =>
            await registry.RemoveAsync(tool, GetContext(http), http.RequestAborted) ? Results.NoContent() : Results.NotFound());
    }

    private static void MapMcp(IEndpointRouteBuilder endpoints)
    {
        // GET /mcp — the auto-generated MCP catalog, filtered by tenant/agent/governance.
        endpoints.MapGet("/mcp", (HttpContext http, IMcpCatalogGenerator generator, string? tenant, string? agent, string? category) =>
        {
            var ctx = GetContext(http);
            var query = new ToolQuery
            {
                TenantId = tenant ?? ctx.TenantId,
                AgentId = agent ?? ctx.Principal.AgentId,
                Category = category,
            };
            return Results.Ok(generator.Generate(query));
        }).WithTags("MCP");
    }

    private static void MapOrchestration(IEndpointRouteBuilder endpoints)
    {
        var group = endpoints.MapGroup("/api/orchestrations").WithTags("Orchestration");

        group.MapPost("/run", async (OrchestrationPlanDto dto, HttpContext http, IOrchestrationEngine engine) =>
            Results.Ok(await engine.RunAsync(ToPlan(dto), GetContext(http), http.RequestAborted)));

        group.MapPost("/simulate", async (OrchestrationPlanDto dto, HttpContext http, IOrchestrationEngine engine) =>
            Results.Ok(await engine.SimulateAsync(ToPlan(dto), GetContext(http), http.RequestAborted)));

        group.MapGet("/{id}", (string id, IOrchestrationEngine engine) =>
        {
            var run = engine.Get(id);
            return run is null ? Results.NotFound() : Results.Ok(run);
        });

        group.MapGet("/history", (IOrchestrationEngine engine, int? limit) => Results.Ok(engine.History(limit is null or <= 0 ? 100 : limit.Value)));
    }

    private static void MapApprovals(IEndpointRouteBuilder endpoints)
    {
        var group = endpoints.MapGroup("/api/approvals").WithTags("Approvals");

        group.MapPost("/request", async (ApprovalRequestDto dto, HttpContext http, IApprovalEngine approvals) =>
        {
            var ctx = GetContext(http);
            var req = new ApprovalRequest
            {
                Tool = dto.Tool,
                CorrelationId = ctx.CorrelationId,
                CausationId = ctx.CausationId,
                TenantId = ctx.TenantId,
                RequestedBy = ctx.Principal.Id,
                Reason = dto.Reason,
                RiskScore = dto.RiskScore,
                Stages = dto.Stages is { Length: > 0 } ? dto.Stages : new[] { "default" },
            };
            return Results.Ok(await approvals.RequestAsync(req, http.RequestAborted));
        });

        group.MapPost("/approve", async (string id, ApprovalActionDto dto, HttpContext http, IApprovalEngine approvals) =>
        {
            var r = await approvals.ApproveAsync(id, dto.Actor, dto.Reason, http.RequestAborted);
            return r is null ? Results.NotFound() : Results.Ok(r);
        });

        group.MapPost("/reject", async (string id, ApprovalActionDto dto, HttpContext http, IApprovalEngine approvals) =>
        {
            if (string.IsNullOrWhiteSpace(dto.Reason)) return Results.BadRequest(new { error = "reason is required to reject" });
            var r = await approvals.RejectAsync(id, dto.Actor, dto.Reason, http.RequestAborted);
            return r is null ? Results.NotFound() : Results.Ok(r);
        });

        group.MapGet("/{id}", (string id, IApprovalEngine approvals) =>
        {
            var r = approvals.Get(id);
            return r is null ? Results.NotFound() : Results.Ok(r);
        });

        group.MapGet("/", (IApprovalEngine approvals, string? status, int? limit) =>
        {
            ApprovalStatus? s = Enum.TryParse<ApprovalStatus>(status, ignoreCase: true, out var parsed) ? parsed : null;
            return Results.Ok(approvals.List(s, limit is null or <= 0 ? 100 : limit.Value));
        });
    }

    private static void MapAudit(IEndpointRouteBuilder endpoints)
    {
        endpoints.MapGet("/api/audit", (IAuditSink audit, string? correlationId, string? tool, int? limit) =>
            Results.Ok(audit.Query(correlationId, tool, limit is null or <= 0 ? 100 : limit.Value))).WithTags("Audit");
    }

    private static void MapAgents(IEndpointRouteBuilder endpoints)
    {
        var group = endpoints.MapGroup("/api/agents").WithTags("Agents");

        group.MapPost("/register", (AgentRegistrationDto dto, IAgentRegistry agents) =>
        {
            var agent = agents.Register(new AgentDescriptor
            {
                AgentId = dto.AgentId,
                DisplayName = dto.DisplayName,
                Description = dto.Description ?? string.Empty,
                TenantId = dto.TenantId,
                AllowedCategories = dto.AllowedCategories ?? Array.Empty<string>(),
                Permissions = new HashSet<string>(dto.Permissions ?? Array.Empty<string>(), StringComparer.OrdinalIgnoreCase),
            });
            return Results.Ok(agent);
        });

        group.MapGet("/", (IAgentRegistry agents) => Results.Ok(agents.List()));
        group.MapGet("/{id}", (string id, IAgentRegistry agents) =>
        {
            var a = agents.Get(id);
            return a is null ? Results.NotFound() : Results.Ok(a);
        });
        group.MapDelete("/{id}", (string id, IAgentRegistry agents) => agents.Remove(id) ? Results.NoContent() : Results.NotFound());
    }

    private static CorrelationContext GetContext(HttpContext http) =>
        http.Items.TryGetValue(CorrelationMiddleware.ItemsKey, out var v) && v is CorrelationContext ctx
            ? ctx
            : CorrelationContext.Create();

    private static ReleaseChannel? ParseChannel(string? channel) =>
        Enum.TryParse<ReleaseChannel>(channel, ignoreCase: true, out var ch) ? ch : null;

    private static IResult Result(ToolDescriptor? d) => d is null ? Results.NotFound() : Results.Ok(Summarize(d));

    private static object Summarize(ToolDescriptor d) => new
    {
        tool = d.Tool,
        name = d.Metadata.Name,
        description = d.Metadata.Description,
        version = d.Version,
        category = d.Metadata.Category,
        lifecycle = d.Lifecycle.ToString(),
        channel = d.Channel.ToString(),
        mcpEnabled = d.Metadata.McpEnabled,
        orchestratable = d.Metadata.Orchestratable,
        requiresApproval = d.Metadata.RequiresApproval,
        supportsBatch = d.Metadata.SupportsBatch,
        supportsStreaming = d.Metadata.SupportsStreaming,
        cost = d.Metadata.Cost,
        timeoutSeconds = d.Metadata.TimeoutSeconds,
        permissions = d.Metadata.Permissions,
        endpoint = d.Metadata.Endpoint.ToString(),
        tenants = d.Tenants,
        agents = d.Agents,
        featureFlag = d.FeatureFlag,
        featureEnabled = d.FeatureEnabled,
        registeredUtc = d.RegisteredUtc,
        updatedUtc = d.UpdatedUtc,
    };

    private static OrchestrationPlan ToPlan(OrchestrationPlanDto dto) => new()
    {
        Name = dto.Name,
        Stages = dto.Stages.Select(s => new OrchestrationStage
        {
            Name = s.Name ?? "stage",
            Steps = s.Steps.Select(st => new OrchestrationStep
            {
                Tool = st.Tool,
                Parameters = st.Parameters ?? new JsonObject(),
                EstimatedCost = st.EstimatedCost,
                MaxRetries = st.MaxRetries,
                FallbackTool = st.FallbackTool,
            }).ToList(),
        }).ToList(),
    };
}
