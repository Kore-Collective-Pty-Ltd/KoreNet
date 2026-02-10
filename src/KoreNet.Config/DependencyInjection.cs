using KoreNet.Config.Services;
using KoreNet.Config.Validation;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;

namespace KoreNet.Config;

/// <summary>
/// Dependency injection extensions for KoreNet.Config.
/// </summary>
public static class DependencyInjection
{
    /// <summary>
    /// Adds KoreNet configuration services to the service collection.
    /// </summary>
    /// <param name="services">The service collection.</param>
    /// <param name="configPath">Optional path to bank config directory. Defaults to /config/banks or BANK_CONFIG_PATH env var.</param>
    public static IServiceCollection AddKoreNetConfig(this IServiceCollection services, string? configPath = null)
    {
        services.AddSingleton<IBankProfileRegistry>(sp =>
        {
            var logger = sp.GetService<ILogger<BankProfileRegistry>>();
            return new BankProfileRegistry(configPath, logger);
        });

        services.AddSingleton<BankProfileValidator>();

        return services;
    }

    /// <summary>
    /// Validates all loaded bank profiles at startup.
    /// </summary>
    public static IServiceCollection AddBankProfileValidation(this IServiceCollection services)
    {
        services.AddHostedService<BankProfileValidationService>();
        return services;
    }
}

/// <summary>
/// Hosted service that validates bank profiles at startup.
/// </summary>
public class BankProfileValidationService : Microsoft.Extensions.Hosting.BackgroundService
{
    private readonly IBankProfileRegistry _registry;
    private readonly BankProfileValidator _validator;
    private readonly ILogger<BankProfileValidationService>? _logger;

    public BankProfileValidationService(
        IBankProfileRegistry registry,
        BankProfileValidator validator,
        ILogger<BankProfileValidationService>? logger = null)
    {
        _registry = registry;
        _validator = validator;
        _logger = logger;
    }

    protected override Task ExecuteAsync(CancellationToken stoppingToken)
    {
        var profiles = _registry.GetAllProfiles();
        var hasErrors = false;

        _logger?.LogInformation("Validating {Count} bank profiles at startup", profiles.Count);

        foreach (var profile in profiles)
        {
            var result = _validator.Validate(profile);
            
            if (!result.IsValid)
            {
                hasErrors = true;
                _logger?.LogError(
                    "Bank profile {BankCode} validation failed: {Errors}",
                    profile.BankCode,
                    string.Join("; ", result.Errors));
            }
            else
            {
                _logger?.LogDebug("Bank profile {BankCode} validated successfully", profile.BankCode);
            }
        }

        if (hasErrors)
        {
            _logger?.LogWarning("Some bank profiles have validation errors. Check logs for details.");
        }
        else
        {
            _logger?.LogInformation("All bank profiles validated successfully");
        }

        return Task.CompletedTask;
    }
}
