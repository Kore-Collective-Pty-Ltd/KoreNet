using Microsoft.Extensions.DependencyInjection;

namespace KoreNet.API.Handlers.Sentinel;

/// <summary>
/// Extension methods for registering Sentinel services
/// </summary>
public static class SentinelServiceExtensions
{
    /// <summary>
    /// Add Sentinel Force Clear services to the DI container
    /// </summary>
    public static IServiceCollection AddSentinelForceClear(this IServiceCollection services)
    {
        // Register gRPC client
        services.AddSingleton<ISentinelGrpcClient, SentinelGrpcClient>();

        // Register HTTP client for Service Bus
        services.AddHttpClient("ServiceBus", client =>
        {
            client.Timeout = TimeSpan.FromSeconds(30);
        });

        return services;
    }
}
