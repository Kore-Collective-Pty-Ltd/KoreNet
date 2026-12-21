using KoreNet.Config.Options;
using KoreNet.Config.Services;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;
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
    
    /// <summary>
    /// Adds bank profile loader services to the service collection.
    /// Loads bank profiles from /config/banks/*.yaml files.
    /// </summary>
    public static IServiceCollection AddBankProfileLoader(
        this IServiceCollection services,
        string? configPath = null)
    {
        services.AddSingleton<IBankProfileLoader>(sp =>
        {
            var logger = sp.GetService<ILogger<BankProfileLoader>>();
            return new BankProfileLoader(configPath, logger);
        });
        
        return services;
    }
    
    /// <summary>
    /// Adds bank profile loader and initializes it at startup.
    /// </summary>
    public static IServiceCollection AddBankProfileLoaderWithStartup(
        this IServiceCollection services,
        string? configPath = null)
    {
        services.AddBankProfileLoader(configPath);
        
        services.AddHostedService<BankProfileLoaderHostedService>();
        
        return services;
    }
}

/// <summary>
/// Hosted service that loads bank profiles at application startup.
/// </summary>
public class BankProfileLoaderHostedService : Microsoft.Extensions.Hosting.IHostedService
{
    private readonly IBankProfileLoader _loader;
    private readonly ILogger<BankProfileLoaderHostedService>? _logger;

    public BankProfileLoaderHostedService(
        IBankProfileLoader loader,
        ILogger<BankProfileLoaderHostedService>? logger = null)
    {
        _loader = loader;
        _logger = logger;
    }

    public async Task StartAsync(CancellationToken cancellationToken)
    {
        _logger?.LogInformation("Loading bank profiles at startup...");
        var registry = await _loader.LoadAllProfilesAsync(cancellationToken);
        
        if (registry.LoadErrors.Count > 0)
        {
            _logger?.LogWarning("Bank profile loading completed with {ErrorCount} errors", 
                registry.LoadErrors.Count);
        }
        else
        {
            _logger?.LogInformation("Successfully loaded {Count} bank profiles", 
                registry.Profiles.Count);
        }
    }

    public Task StopAsync(CancellationToken cancellationToken) => Task.CompletedTask;
}
