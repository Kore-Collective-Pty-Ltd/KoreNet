using KoreNet.GenesisFinalization.Application;
using KoreNet.GenesisFinalization.Host.Workers;
using KoreNet.GenesisFinalization.Infrastructure;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;

namespace KoreNet.GenesisFinalization.Host;

public static class DependencyInjection
{
    /// <summary>
    /// Registers all Genesis Finalization services: Core, Application, Infrastructure, and Host layers.
    /// </summary>
    public static IServiceCollection AddGenesisFinalization(
        this IServiceCollection services, IConfiguration configuration)
    {
        // Application layer: section executors, orchestrator, report generator
        services.AddGenesisFinalizationApplication();

        // Infrastructure layer: DbContext, repositories
        services.AddGenesisFinalizationInfrastructure(configuration);

        // Host layer: background workers
        services.AddHostedService<GenesisMonitorWorker>();

        return services;
    }
}
