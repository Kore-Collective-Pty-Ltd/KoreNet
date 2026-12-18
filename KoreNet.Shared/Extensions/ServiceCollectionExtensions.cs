using Microsoft.Extensions.DependencyInjection;

namespace KoreNet.Shared.Extensions;

/// <summary>
/// Extension methods for IServiceCollection
/// </summary>
public static class ServiceCollectionExtensions
{
    /// <summary>
    /// Adds KoreNet.Shared services to the service collection
    /// </summary>
    public static IServiceCollection AddKoreNetShared(this IServiceCollection services)
    {
        // Register shared services here
        return services;
    }
}
