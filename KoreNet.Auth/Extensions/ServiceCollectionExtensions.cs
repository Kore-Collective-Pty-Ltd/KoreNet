using KoreNet.Auth.Services;
using KoreNet.Config.Extensions;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;

namespace KoreNet.Auth.Extensions;

/// <summary>
/// Extension methods for IServiceCollection
/// </summary>
public static class ServiceCollectionExtensions
{
    /// <summary>
    /// Adds KoreNet authentication services to the service collection
    /// </summary>
    public static IServiceCollection AddKoreNetAuth(this IServiceCollection services, IConfiguration configuration)
    {
        // Add configuration
        services.AddKoreNetConfig(configuration);
        
        // Register authentication services
        services.AddScoped<JwtTokenService>();
        services.AddScoped<IRoleContextService, RoleContextService>();
        services.AddScoped<ILickSigningService, LickSigningService>();
        
        return services;
    }
    
    /// <summary>
    /// Adds KoreNet authentication with custom configuration
    /// </summary>
    public static IServiceCollection AddKoreNetAuth(
        this IServiceCollection services, 
        IConfiguration configuration,
        Action<KoreNetAuthOptions>? configure = null)
    {
        var options = new KoreNetAuthOptions();
        configure?.Invoke(options);
        
        // Add configuration
        services.AddKoreNetConfig(configuration);
        
        // Register authentication services
        services.AddScoped<JwtTokenService>();
        
        if (options.UseScoped)
        {
            services.AddScoped<IRoleContextService, RoleContextService>();
        }
        else
        {
            services.AddSingleton<IRoleContextService, RoleContextService>();
        }
        
        services.AddScoped<ILickSigningService, LickSigningService>();
        
        return services;
    }
}

/// <summary>
/// KoreNet authentication options
/// </summary>
public class KoreNetAuthOptions
{
    public bool UseScoped { get; set; } = true;
    public bool EnableLickSigning { get; set; } = true;
    public bool EnableJwtValidation { get; set; } = true;
}
