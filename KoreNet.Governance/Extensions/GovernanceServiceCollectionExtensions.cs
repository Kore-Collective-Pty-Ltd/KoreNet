using KoreNet.Governance.Audit;
using KoreNet.Governance.Contracts;
using KoreNet.Governance.Engines;
using Microsoft.Extensions.DependencyInjection;

namespace KoreNet.Governance.Extensions;

/// <summary>
/// DI registration extensions for governance core services.
/// </summary>
public static class GovernanceServiceCollectionExtensions
{
    /// <summary>
    /// Registers core governance services: composite engine, audit persistence, and context builder.
    /// Banking layers, omega layers, and intervention services are registered by their respective modules.
    /// </summary>
    public static IServiceCollection AddGovernanceCore(this IServiceCollection services, string postgresConnectionString)
    {
        services.AddSingleton<ITransactionGovernanceEngine, CompositeGovernanceEngine>();
        services.AddSingleton<IGovernanceAuditPersistence>(sp =>
            new PostgresGovernanceAuditPersistence(
                postgresConnectionString,
                sp.GetRequiredService<Microsoft.Extensions.Logging.ILogger<PostgresGovernanceAuditPersistence>>()));

        return services;
    }
}
