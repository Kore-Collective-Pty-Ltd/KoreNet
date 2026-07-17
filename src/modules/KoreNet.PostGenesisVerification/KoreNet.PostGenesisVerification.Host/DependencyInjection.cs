using KoreNet.PostGenesisVerification.Host.Workers;
using KoreNet.PostGenesisVerification.Infrastructure;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;

namespace KoreNet.PostGenesisVerification.Host;

public static class DependencyInjection
{
    /// <summary>
    /// Registers all Post-Genesis Verification services: Core, Application, Infrastructure, and Host layers.
    /// </summary>
    public static IServiceCollection AddPostGenesisVerification(
        this IServiceCollection services, IConfiguration configuration)
    {
        // Infrastructure layer: DbContext, repositories, application layer (verifiers, orchestrator)
        services.AddPostGenesisVerificationInfrastructure(configuration);

        // Host layer: background workers
        services.AddHostedService<VerificationMonitorWorker>();

        return services;
    }
}
