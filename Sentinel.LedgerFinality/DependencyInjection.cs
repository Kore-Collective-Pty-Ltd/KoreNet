using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Sentinel.LedgerFinality.Data;
using Sentinel.LedgerFinality.Models;
using Sentinel.LedgerFinality.Services;
using Sentinel.LedgerFinality.Workers;
using KoreNet.Common.Persistence;

namespace Sentinel.LedgerFinality;

/// <summary>
/// Dependency injection registration for Sentinel Ledger Finality Enforcement System.
/// Registers all services, workers, and database context for the 10-phase system.
/// </summary>
public static class DependencyInjection
{
    /// <summary>
    /// Adds all Sentinel Ledger Finality services to the service collection.
    /// </summary>
    public static IServiceCollection AddSentinelLedgerFinality(
        this IServiceCollection services,
        IConfiguration configuration)
    {
        services.AddSentinelLedgerFinalityDatabase(configuration);
        return services.AddLedgerFinalityEnforcement(configuration);
    }

    public static IServiceCollection AddSentinelLedgerFinalityDatabase(
        this IServiceCollection services,
        IConfiguration configuration)
    {
        // Register database context - Always use Azure PostgreSQL
        var connectionString = configuration.GetConnectionString("LedgerFinalityDb")
            ?? configuration.GetConnectionString("DefaultConnection")
            ?? Environment.GetEnvironmentVariable("LEDGER_FINALITY_CONNECTION_STRING")
            ?? KoreNet.Common.Persistence.KoreDb.ResolveConnectionString(configuration, "FabricSqlDb")
            ?? Environment.GetEnvironmentVariable("POSTGRES_CONNECTION_STRING")
            ?? throw new InvalidOperationException("LedgerFinalityDb connection string is not configured.");

        services.AddDbContext<LedgerFinalityDbContext>(options =>
        {
            options.UseKoreDb(connectionString, configuration, npgsql: npgsqlOptions =>
            {
                npgsqlOptions.MigrationsHistoryTable("__EFMigrationsHistory", "ledger_finality");
                npgsqlOptions.EnableRetryOnFailure(
                    maxRetryCount: 5,
                    maxRetryDelay: TimeSpan.FromSeconds(30),
                    errorCodesToAdd: null);
            }, sqlserver: npgsqlOptions =>
            {
                npgsqlOptions.MigrationsHistoryTable("__EFMigrationsHistory", "ledger_finality");
                npgsqlOptions.EnableRetryOnFailure(
                    maxRetryCount: 5,
                    maxRetryDelay: TimeSpan.FromSeconds(30),
                    errorNumbersToAdd: null);
            });
        });

        return services;
    }

    private static IServiceCollection AddLedgerFinalityEnforcement(
        this IServiceCollection services,
        IConfiguration configuration)
    {
        // Bind enforcement switch options from configuration section WITH change-token source
        // so IOptionsMonitor<T> fires reload notifications when config changes at runtime
        services.Configure<EnforcementSwitchOptions>(configuration.GetSection(EnforcementSwitchOptions.SectionName));

        // Env-var fallback applied after section bind (screaming-snake convention for legacy compat)
        services.PostConfigure<EnforcementSwitchOptions>(opts =>
        {
            var pnsMode = Environment.GetEnvironmentVariable("ENFORCEMENT_POSTED_NOT_SPENDABLE_MODE");
            if (!string.IsNullOrEmpty(pnsMode) && Enum.TryParse<EnforcementMode>(pnsMode, true, out var parsedPns))
                opts.PostedNotSpendableNoHoldMode = parsedPns;

            var dncMode = Environment.GetEnvironmentVariable("ENFORCEMENT_DESTINATION_NOT_CREDITED_MODE");
            if (!string.IsNullOrEmpty(dncMode) && Enum.TryParse<EnforcementMode>(dncMode, true, out var parsedDnc))
                opts.DestinationNotCreditedMode = parsedDnc;
        });

        // Register core services
        services.AddScoped<ILickSignatureService, LickSignatureService>();
        services.AddScoped<ILedgerStateMachineService, LedgerStateMachineService>();
        services.AddScoped<IPostingAttestationService, PostingAttestationService>();
        services.AddScoped<IHardSlaClockService, HardSlaClockService>();
        services.AddScoped<IRegulatorBundleService, RegulatorBundleService>();
        services.AddScoped<INarrativeLockService, NarrativeLockService>();
        services.AddScoped<IReplaySettlementService, ReplaySettlementService>();
        services.AddScoped<ISpendabilityAssertionService, SpendabilityAssertionService>();
        services.AddScoped<IPatternCorrelationService, PatternCorrelationService>();
        services.AddScoped<ISentinelAutoExecutionService, SentinelAutoExecutionService>();
        services.AddScoped<IEnforcementSwitchService, EnforcementSwitchService>();

        return services;
    }

    /// <summary>
    /// Adds background workers for Sentinel Ledger Finality.
    /// Call this separately if you want to enable background processing.
    /// </summary>
    public static IServiceCollection AddSentinelLedgerFinalityWorkers(this IServiceCollection services)
    {
        services.AddHostedService<SlaEvaluatorWorker>();
        services.AddHostedService<ViolationProcessorWorker>();
        services.AddHostedService<PatternAnalysisWorker>();

        return services;
    }

    /// <summary>
    /// Ensures the database is created and migrations are applied.
    /// Call this during application startup.
    /// </summary>
    public static async Task EnsureLedgerFinalityDatabaseAsync(this IServiceProvider serviceProvider)
    {
        using var scope = serviceProvider.CreateScope();
        var dbContext = scope.ServiceProvider.GetRequiredService<LedgerFinalityDbContext>();
        
        // Apply any pending migrations
        await dbContext.Database.MigrateAsync();
    }
}
