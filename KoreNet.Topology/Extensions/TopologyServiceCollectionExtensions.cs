using KoreNet.Topology.Services;
using Microsoft.Extensions.DependencyInjection;

namespace KoreNet.Topology.Extensions;

/// <summary>
/// DI registration for topology discovery services.
/// </summary>
public static class TopologyServiceCollectionExtensions
{
    public static IServiceCollection AddTopologyDiscovery(this IServiceCollection services, string sqlConnectionString)
    {
        services.AddSingleton(sp =>
            new TopologyDiscoveryService(
                sqlConnectionString,
                sp.GetRequiredService<Microsoft.Extensions.Logging.ILogger<TopologyDiscoveryService>>()));

        return services;
    }
}
