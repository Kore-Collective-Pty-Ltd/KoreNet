using KoreNet.PreGenesisReadiness.Application;
using KoreNet.PreGenesisReadiness.Host.Workers;
using KoreNet.PreGenesisReadiness.Infrastructure;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;

namespace KoreNet.PreGenesisReadiness.Host;

public static class DependencyInjection
{
    /// <summary>
    /// Registers all Pre-Genesis Readiness services: Core, Application, Infrastructure, and Host layers.
    /// </summary>
    public static IServiceCollection AddPreGenesisReadiness(
        this IServiceCollection services, IConfiguration configuration)
    {
        // Application layer: validators, scoring, remediation, orchestrator, reporting
        services.AddPreGenesisReadinessApplication();

        // Infrastructure layer: DbContext, repositories
        services.AddPreGenesisReadinessInfrastructure(configuration);

        // Host layer: background workers
        services.AddHostedService<ReadinessMonitorWorker>();

        return services;
    }
}
