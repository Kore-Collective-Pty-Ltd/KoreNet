using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Sentinel.Inbound.Module.Config;
using Sentinel.Inbound.Module.Data;
using Sentinel.Inbound.Module.Services;
using Sentinel.Inbound.Module.Services.LiveFire;
using Sentinel.Inbound.Module.Services.ShadowMode;
using KoreNet.Common.Persistence;

namespace Sentinel.Inbound.Module.Extensions;

/// <summary>
/// Extension methods for registering Sentinel Inbound Non-Posted services.
/// </summary>
public static class SentinelInboundServiceExtensions
{
    /// <summary>
    /// Adds Sentinel Inbound Non-Posted services to the service collection.
    /// </summary>
    public static IServiceCollection AddSentinelInboundServices(
        this IServiceCollection services,
        IConfiguration configuration)
    {
        var connectionString = configuration.GetConnectionString("SentinelDb")
            ?? configuration.GetConnectionString("DefaultConnection")
            ?? configuration["ConnectionString"]
            ?? configuration["SqlConnectionString"];

        if (!string.IsNullOrEmpty(connectionString))
        {
            if (connectionString.Contains("Server=", StringComparison.OrdinalIgnoreCase))
                throw new InvalidOperationException("[DB-CONNECTION] PostgreSQL connection string is required for Sentinel Inbound.");

            services.AddDbContext<SentinelInboundDbContext>(options =>
                options.UseKoreDb(connectionString, configuration, npgsql: npgsqlOptions =>
                {
                    npgsqlOptions.EnableRetryOnFailure(
                        maxRetryCount: 5,
                        maxRetryDelay: TimeSpan.FromSeconds(30),
                        errorCodesToAdd: null);
                    npgsqlOptions.CommandTimeout(60);
                }, sqlserver: npgsqlOptions =>
                {
                    npgsqlOptions.EnableRetryOnFailure(
                        maxRetryCount: 5,
                        maxRetryDelay: TimeSpan.FromSeconds(30),
                        errorNumbersToAdd: null);
                    npgsqlOptions.CommandTimeout(60);
                }));
        }

        services.AddSingleton<ISentinelConfigService, SentinelConfigService>();

        services.AddScoped<ISlaEngine, SlaEngine>();
        services.AddScoped<IInboundSignalProcessor, InboundSignalProcessor>();
        services.AddScoped<IViolationDetector, ViolationDetector>();
        services.AddScoped<INarrativeChangeDetector, NarrativeChangeDetector>();
        services.AddScoped<IBankEscalationRouter, BankEscalationRouter>();
        services.AddScoped<IEvidencePackGenerator, EvidencePackGenerator>();
        services.AddScoped<IRegulatorBriefingGenerator, RegulatorBriefingGenerator>();
        services.AddScoped<IAutoSubmissionHooksService, AutoSubmissionHooksService>();

        services.AddSingleton<IShadowModeService, ShadowModeService>();
        services.AddSingleton<IShadowModeEvidenceLogger, ShadowModeEvidenceLogger>();
        services.AddScoped<IExitCriteriaDetector, ExitCriteriaDetector>();

        services.AddSingleton<ILiveFireEnforcementService, LiveFireEnforcementService>();

        services.AddHttpClient("SentinelWebhook", client =>
        {
            client.Timeout = TimeSpan.FromSeconds(30);
            client.DefaultRequestHeaders.Add("User-Agent", "KoreNet-Sentinel/7.7.7");
        });

        services.AddHttpClient("LickService", client =>
        {
            client.BaseAddress = new Uri("https://lick.korenet.cloud");
            client.Timeout = TimeSpan.FromSeconds(10);
        });

        return services;
    }

    /// <summary>
    /// Adds Sentinel Inbound Non-Posted services with custom DbContext options.
    /// </summary>
    public static IServiceCollection AddSentinelInboundServices(
        this IServiceCollection services,
        IConfiguration configuration,
        Action<DbContextOptionsBuilder> dbContextOptions)
    {
        services.AddDbContext<SentinelInboundDbContext>(dbContextOptions);

        services.AddSingleton<ISentinelConfigService, SentinelConfigService>();

        services.AddScoped<ISlaEngine, SlaEngine>();
        services.AddScoped<IInboundSignalProcessor, InboundSignalProcessor>();
        services.AddScoped<IViolationDetector, ViolationDetector>();
        services.AddScoped<INarrativeChangeDetector, NarrativeChangeDetector>();
        services.AddScoped<IBankEscalationRouter, BankEscalationRouter>();
        services.AddScoped<IEvidencePackGenerator, EvidencePackGenerator>();
        services.AddScoped<IRegulatorBriefingGenerator, RegulatorBriefingGenerator>();
        services.AddScoped<IAutoSubmissionHooksService, AutoSubmissionHooksService>();

        services.AddSingleton<IShadowModeService, ShadowModeService>();
        services.AddSingleton<IShadowModeEvidenceLogger, ShadowModeEvidenceLogger>();
        services.AddScoped<IExitCriteriaDetector, ExitCriteriaDetector>();

        services.AddSingleton<ILiveFireEnforcementService, LiveFireEnforcementService>();

        services.AddHttpClient("SentinelWebhook", client =>
        {
            client.Timeout = TimeSpan.FromSeconds(30);
            client.DefaultRequestHeaders.Add("User-Agent", "KoreNet-Sentinel/7.7.7");
        });

        services.AddHttpClient("LickService", client =>
        {
            client.BaseAddress = new Uri("https://lick.korenet.cloud");
            client.Timeout = TimeSpan.FromSeconds(10);
        });

        return services;
    }
}
