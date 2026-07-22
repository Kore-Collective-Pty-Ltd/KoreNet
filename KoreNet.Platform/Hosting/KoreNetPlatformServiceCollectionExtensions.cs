using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.DependencyInjection.Extensions;
using KoreNet.Platform.Approvals;
using KoreNet.Platform.Audit;
using KoreNet.Platform.Events;
using KoreNet.Platform.Governance;
using KoreNet.Platform.Mcp;
using KoreNet.Platform.Orchestration;
using KoreNet.Platform.ToolHub;

namespace KoreNet.Platform.Hosting;

/// <summary>
/// Dependency-injection wiring for the KoreNet platform control plane. Registers the Tool
/// Hub, governance, approvals, audit, event bus, MCP generator, and orchestration engine with
/// production-ready in-process defaults. Every dependency is an interface, so a host can swap
/// any subsystem (persistence, event bus, invoker) without changing platform code.
/// </summary>
public static class KoreNetPlatformServiceCollectionExtensions
{
    /// <summary>Registers all platform services. HTTP tool invocation is the default invoker.</summary>
    public static IServiceCollection AddKoreNetPlatform(
        this IServiceCollection services,
        Action<GovernanceOptions>? configureGovernance = null)
    {
        ArgumentNullException.ThrowIfNull(services);

        services.AddOptions<GovernanceOptions>();
        if (configureGovernance is not null)
            services.Configure(configureGovernance);

        services.AddOptions<PlatformSecurityOptions>();

        services.TryAddSingleton(TimeProvider.System);

        // Event bus (in-process default; replace with a Service Bus / Event Grid adapter in prod).
        services.TryAddSingleton<InMemoryEventPublisher>();
        services.TryAddSingleton<IEventPublisher>(sp => sp.GetRequiredService<InMemoryEventPublisher>());
        services.TryAddSingleton<IEventSubscriber>(sp => sp.GetRequiredService<InMemoryEventPublisher>());

        // Tool Hub + agents.
        services.TryAddSingleton<IToolRegistry, InMemoryToolRegistry>();
        services.TryAddSingleton<IAgentRegistry, InMemoryAgentRegistry>();

        // Governance.
        services.TryAddSingleton<RateLimiter>();
        services.TryAddSingleton<IGovernanceEngine, PolicyGovernanceEngine>();

        // Approvals + audit.
        services.TryAddSingleton<IApprovalEngine, InMemoryApprovalEngine>();
        services.TryAddSingleton<IAuditSink, InMemoryAuditSink>();

        // MCP generation.
        services.TryAddSingleton<IMcpCatalogGenerator, McpCatalogGenerator>();

        // Orchestration + tool invocation.
        services.AddHttpClient(HttpToolInvoker.HttpClientName);
        services.TryAddSingleton<IToolInvoker, HttpToolInvoker>();
        services.TryAddSingleton<IOrchestrationEngine, OrchestrationEngine>();

        return services;
    }

    /// <summary>Replaces the tool invoker (e.g. an in-process <see cref="DelegateToolInvoker"/> for co-located tools).</summary>
    public static IServiceCollection UsePlatformToolInvoker<TInvoker>(this IServiceCollection services)
        where TInvoker : class, IToolInvoker
    {
        services.RemoveAll<IToolInvoker>();
        services.AddSingleton<IToolInvoker, TInvoker>();
        return services;
    }

    /// <summary>
    /// Registers the Tool Hub seeder so the initial tool set — including the built-in
    /// <c>verification</c> tool as a first-class initial tool — is registered at startup.
    /// The seed itself is configuration-bound; nothing is hardcoded.
    /// </summary>
    public static IServiceCollection AddKoreNetPlatformToolSeed(
        this IServiceCollection services,
        Action<ToolSeedOptions>? configureSeed = null)
    {
        ArgumentNullException.ThrowIfNull(services);

        var optionsBuilder = services.AddOptions<ToolSeedOptions>();
        if (configureSeed is not null)
            optionsBuilder.Configure(configureSeed);

        services.AddHostedService<ToolHubSeeder>();
        return services;
    }
}
