using Microsoft.Extensions.DependencyInjection;
using KoreNet.Shared.Contracts.Tracing;

namespace KoreNet.Shared.Contracts;

/// <summary>
/// Dependency injection extensions for KoreNet.Shared.Contracts.
/// </summary>
public static class DependencyInjection
{
    /// <summary>
    /// Adds shared contracts services to the service collection.
    /// </summary>
    public static IServiceCollection AddSharedContracts(this IServiceCollection services)
    {
        services.AddScoped<CorrelationContext>();
        
        return services;
    }
}
