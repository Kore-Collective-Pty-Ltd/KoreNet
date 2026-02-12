using Microsoft.Extensions.DependencyInjection;

namespace KoreNet.Common.Extensions;

/// <summary>
/// Extension methods for IServiceCollection
/// </summary>
public static class ServiceCollectionExtensions
{
    /// <summary>
    /// Adds KoreNet.Common services to the service collection
    /// </summary>
    public static IServiceCollection AddKoreNetCommon(this IServiceCollection services)
    {
        // Register common services here
        return services;
    }
}
