using System.Text.Json.Nodes;
using KoreNet.Platform.Contracts;

namespace KoreNet.Platform.Hosting;

/// <summary>Tool registration payload for <c>POST /api/toolhub/register</c>.</summary>
public sealed record ToolRegistrationDto
{
    public required string Tool { get; init; }
    public required string Name { get; init; }
    public string? Description { get; init; }
    public required string Version { get; init; }
    public string? Category { get; init; }
    public required string Endpoint { get; init; }
    public string[]? Permissions { get; init; }
    public decimal Cost { get; init; }
    public int TimeoutSeconds { get; init; } = 30;
    public bool Orchestratable { get; init; } = true;
    public bool RequiresApproval { get; init; }
    public bool SupportsBatch { get; init; }
    public bool SupportsStreaming { get; init; }
    public bool McpEnabled { get; init; } = true;
    public string? HealthEndpoint { get; init; }
    public string? SchemaEndpoint { get; init; }
    public string? InputSchemaJson { get; init; }
    public string[]? Tags { get; init; }
    public Dictionary<string, string>? Attributes { get; init; }
    public string[]? DependsOn { get; init; }
    public string[]? Tenants { get; init; }
    public string[]? Agents { get; init; }
    public string? Channel { get; init; }
    public string? Lifecycle { get; init; }
    public string? FeatureFlag { get; init; }

    /// <summary>Maps the DTO onto a validated <see cref="ToolDescriptor"/>.</summary>
    public ToolDescriptor ToDescriptor()
    {
        if (!Uri.TryCreate(Endpoint, UriKind.Absolute, out var endpointUri))
            throw new ArgumentException($"endpoint '{Endpoint}' is not an absolute URI.");

        var metadata = new ToolMetadata
        {
            Tool = Tool,
            Name = Name,
            Description = Description ?? string.Empty,
            Version = Version,
            Category = string.IsNullOrWhiteSpace(Category) ? "general" : Category,
            Permissions = Permissions ?? Array.Empty<string>(),
            Cost = Cost,
            TimeoutSeconds = TimeoutSeconds,
            Orchestratable = Orchestratable,
            RequiresApproval = RequiresApproval,
            SupportsBatch = SupportsBatch,
            SupportsStreaming = SupportsStreaming,
            McpEnabled = McpEnabled,
            Endpoint = endpointUri,
            HealthEndpoint = HealthEndpoint ?? "/health",
            SchemaEndpoint = SchemaEndpoint ?? "/schema",
            InputSchemaJson = InputSchemaJson,
            Tags = Tags ?? Array.Empty<string>(),
            Attributes = Attributes is null
                ? new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase)
                : new Dictionary<string, string>(Attributes, StringComparer.OrdinalIgnoreCase),
            DependsOn = DependsOn ?? Array.Empty<string>(),
        };

        return new ToolDescriptor
        {
            Metadata = metadata,
            Lifecycle = Enum.TryParse<ToolLifecycle>(Lifecycle, ignoreCase: true, out var lc) ? lc : ToolLifecycle.Enabled,
            Channel = Enum.TryParse<ReleaseChannel>(Channel, ignoreCase: true, out var ch) ? ch : ReleaseChannel.Stable,
            Tenants = new HashSet<string>(Tenants ?? Array.Empty<string>(), StringComparer.OrdinalIgnoreCase),
            Agents = new HashSet<string>(Agents ?? Array.Empty<string>(), StringComparer.OrdinalIgnoreCase),
            FeatureFlag = FeatureFlag,
        };
    }
}

/// <summary>A step within an orchestration plan request.</summary>
public sealed record OrchestrationStepDto
{
    public required string Tool { get; init; }
    public JsonObject? Parameters { get; init; }
    public decimal? EstimatedCost { get; init; }
    public int MaxRetries { get; init; }
    public string? FallbackTool { get; init; }
}

/// <summary>A stage of steps within an orchestration plan request.</summary>
public sealed record OrchestrationStageDto
{
    public string? Name { get; init; }
    public required OrchestrationStepDto[] Steps { get; init; }
}

/// <summary>Orchestration plan payload for <c>POST /api/orchestrations/run|simulate</c>.</summary>
public sealed record OrchestrationPlanDto
{
    public required string Name { get; init; }
    public required OrchestrationStageDto[] Stages { get; init; }
}

/// <summary>Manual approval request payload.</summary>
public sealed record ApprovalRequestDto
{
    public required string Tool { get; init; }
    public required string Reason { get; init; }
    public string[]? Stages { get; init; }
    public double RiskScore { get; init; }
}

/// <summary>Approve/reject action payload.</summary>
public sealed record ApprovalActionDto
{
    public required string Actor { get; init; }
    public string? Reason { get; init; }
}

/// <summary>Agent registration payload.</summary>
public sealed record AgentRegistrationDto
{
    public required string AgentId { get; init; }
    public required string DisplayName { get; init; }
    public string? Description { get; init; }
    public string? TenantId { get; init; }
    public string[]? AllowedCategories { get; init; }
    public string[]? Permissions { get; init; }
}

/// <summary>Tool health report payload.</summary>
public sealed record ToolHealthDto
{
    public required string Health { get; init; }
    public string? Detail { get; init; }
}
