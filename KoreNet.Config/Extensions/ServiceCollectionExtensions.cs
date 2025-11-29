using KoreNet.Config.Options;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Options;

namespace KoreNet.Config.Extensions;

/// <summary>
/// Extension methods for IServiceCollection
/// </summary>
public static class ServiceCollectionExtensions
{
    /// <summary>
    /// Adds KoreNet configuration services to the service collection
    /// </summary>
    public static IServiceCollection AddKoreNetConfig(this IServiceCollection services, IConfiguration configuration)
    {
        // Bind KoreNet options
        services.Configure<KoreNetOptions>(options => 
            configuration.GetSection(KoreNetOptions.SectionName).Bind(options));
        
        // Bind Omega Portal options
        services.Configure<OmegaPortalOptions>(options => 
            configuration.GetSection(OmegaPortalOptions.SectionName).Bind(options));
        
        return services;
    }
    
    /// <summary>
    /// Adds KoreNet configuration with custom options
    /// </summary>
    public static IServiceCollection AddKoreNetConfig(
        this IServiceCollection services, 
        IConfiguration configuration,
        Action<KoreNetOptions>? configureKoreNet = null,
        Action<OmegaPortalOptions>? configureOmegaPortal = null)
    {
        // Bind and configure KoreNet options
        var koreNetSection = configuration.GetSection(KoreNetOptions.SectionName);
        services.Configure<KoreNetOptions>(options =>
        {
            koreNetSection.Bind(options);
            configureKoreNet?.Invoke(options);
        });
        
        // Bind and configure Omega Portal options
        var omegaPortalSection = configuration.GetSection(OmegaPortalOptions.SectionName);
        services.Configure<OmegaPortalOptions>(options =>
        {
            omegaPortalSection.Bind(options);
            configureOmegaPortal?.Invoke(options);
        });
        
        return services;
    }
}
