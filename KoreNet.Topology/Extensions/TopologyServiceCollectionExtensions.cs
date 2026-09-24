using KoreNet.Topology.Services;
using Microsoft.Extensions.DependencyInjection;

namespace KoreNet.Topology.Extensions;

/// <summary>
/// DI registration for topology discovery services.
/// </summary>
public static class TopologyServiceCollectionExtensions
{
    public static IServiceCollection AddTopologyDiscovery(this IServiceCollection services, string postgresConnectionString)
    {
        services.AddSingleton(sp =>
            new TopologyDiscoveryService(
                postgresConnectionString,
                sp.GetRequiredService<Microsoft.Extensions.Logging.ILogger<TopologyDiscoveryService>>()));

        return services;
    }
}
