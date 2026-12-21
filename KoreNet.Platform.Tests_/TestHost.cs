using System.Text.Json.Nodes;
using Microsoft.Extensions.DependencyInjection;
using KoreNet.Platform.Approvals;
using KoreNet.Platform.Contracts;
using KoreNet.Platform.Governance;
using KoreNet.Platform.Hosting;
using KoreNet.Platform.Orchestration;

namespace KoreNet.Platform.Tests;

/// <summary>Shared helpers for building a wired platform under test.</summary>
internal static class TestHost
{
    public static ServiceProvider Build(
        Action<GovernanceOptions>? governance = null,
        IToolInvoker? invoker = null)
    {
        var services = new ServiceCollection();
        services.AddLogging();
        if (invoker is not null)
            services.AddSingleton(invoker); // registered before AddKoreNetPlatform so TryAdd keeps it
        services.AddKoreNetPlatform(governance);
        return services.BuildServiceProvider();
    }

    public static CorrelationContext Context(params string[] permissions) => new()
    {
        CorrelationId = Guid.NewGuid().ToString("D"),
        Principal = new PlatformPrincipal
        {
            Id = "user-1",
            Permissions = new HashSet<string>(permissions, StringComparer.OrdinalIgnoreCase),
        },
    };

    public static ToolDescriptor Tool(
        string id,
        string version = "1.0.0",
        string category = "test",
        bool mcpEnabled = true,
        bool requiresApproval = false,
        decimal cost = 0m,
        string[]? permissions = null,
        ToolLifecycle lifecycle = ToolLifecycle.Enabled,
        ReleaseChannel channel = ReleaseChannel.Stable,
        IReadOnlySet<string>? tenants = null) => new()
    {
        Metadata = new ToolMetadata
        {
            Tool = id,
            Name = id,
            Version = version,
            Category = category,
            McpEnabled = mcpEnabled,
            RequiresApproval = requiresApproval,
            Cost = cost,
            Permissions = permissions ?? Array.Empty<string>(),
            Endpoint = new Uri("https://tools.local/api/tools/" + id + "/execute"),
        },
        Lifecycle = lifecycle,
        Channel = channel,
        Tenants = tenants ?? new HashSet<string>(StringComparer.OrdinalIgnoreCase),
    };

    public static OrchestrationPlan Plan(string name, params OrchestrationStep[] steps) => new()
    {
        Name = name,
        Stages = new[] { new OrchestrationStage { Name = "s1", Steps = steps } },
    };

    public static OrchestrationStep Step(string tool, int retries = 0, string? fallback = null) => new()
    {
        Tool = tool,
        Parameters = new JsonObject { ["k"] = "v" },
        MaxRetries = retries,
        FallbackTool = fallback,
    };
}
