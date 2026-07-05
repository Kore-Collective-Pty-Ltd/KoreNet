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
    /// Adds KoreNet account configuration services to the service collection.
    /// </summary>
    /// <param name="services">The service collection.</param>
    /// <param name="accountConfigPath">Optional path to account config directory. Defaults to /config/accounts or ACCOUNT_CONFIG_PATH env var.</param>
    public static IServiceCollection AddKoreNetAccountConfig(this IServiceCollection services, string? accountConfigPath = null)
    {
        services.AddSingleton<IBankAccountRegistry>(sp =>
        {
            var logger = sp.GetService<ILogger<BankAccountRegistry>>();
            return new BankAccountRegistry(accountConfigPath, logger);
        });

        services.AddSingleton<AccountProfileValidator>();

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

    /// <summary>
    /// Validates all loaded bank account profiles at startup.
    /// </summary>
    public static IServiceCollection AddAccountProfileValidation(this IServiceCollection services)
    {
        services.AddHostedService<AccountProfileValidationService>();
        return services;
    }
}

/// <summary>
/// Hosted service that validates bank account profiles at startup.
/// </summary>
public class AccountProfileValidationService : Microsoft.Extensions.Hosting.BackgroundService
{
    private readonly IBankAccountRegistry _accountRegistry;
    private readonly AccountProfileValidator _accountValidator;
    private readonly ILogger<AccountProfileValidationService>? _logger;

    public AccountProfileValidationService(
        IBankAccountRegistry accountRegistry,
        AccountProfileValidator accountValidator,
        ILogger<AccountProfileValidationService>? logger = null)
    {
        _accountRegistry = accountRegistry;
        _accountValidator = accountValidator;
        _logger = logger;
    }

    protected override Task ExecuteAsync(CancellationToken stoppingToken)
    {
        var profiles = _accountRegistry.GetAllProfiles();
        var hasErrors = false;

        _logger?.LogInformation("Validating {Count} bank account profiles at startup", profiles.Count);

        foreach (var profile in profiles)
        {
            var result = _accountValidator.Validate(profile);

            if (!result.IsValid)
            {
                hasErrors = true;
                _logger?.LogError(
                    "Bank account profile {BankCode} validation failed: {Errors}",
                    profile.BankCode,
                    string.Join("; ", result.Errors));
            }
            else
            {
                _logger?.LogDebug("Bank account profile {BankCode} validated successfully ({Count} accounts)",
                    profile.BankCode, profile.Accounts.Count);
            }
        }

        if (hasErrors)
        {
            _logger?.LogWarning("Some bank account profiles have validation errors. Check logs for details.");
        }
        else
        {
            _logger?.LogInformation("All bank account profiles validated successfully");
        }

        return Task.CompletedTask;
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
