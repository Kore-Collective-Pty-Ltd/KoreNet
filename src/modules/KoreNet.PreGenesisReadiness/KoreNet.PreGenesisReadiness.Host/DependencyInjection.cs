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

        return services;
    }

    /// <summary>
    /// Registers the periodic assessment worker. Exactly ONE deployment may call this.
    /// </summary>
    /// <remarks>
    /// This used to live in <see cref="AddPreGenesisReadiness"/>, so all 16 services that
    /// call it for the readiness types silently became readiness schedulers too. Each pod
    /// of each service ran its own 30-minute assessment against the same shared tables:
    /// ~67 instances producing ~3,200 runs/day against an intended 48, and ~274M rows
    /// across readiness_core and readiness_audit.
    /// </remarks>
    public static IServiceCollection AddPreGenesisReadinessScheduler(
        this IServiceCollection services)
    {
        services.AddHostedService<ReadinessMonitorWorker>();
        return services;
    }
}
