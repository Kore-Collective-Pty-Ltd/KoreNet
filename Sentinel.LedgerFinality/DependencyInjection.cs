using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Sentinel.LedgerFinality.Data;
using Sentinel.LedgerFinality.Services;
using Sentinel.LedgerFinality.Workers;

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
        // Register database context - Always use Azure PostgreSQL
        var connectionString = configuration.GetConnectionString("LedgerFinalityDb")
            ?? configuration.GetConnectionString("DefaultConnection")
            ?? Environment.GetEnvironmentVariable("LEDGER_FINALITY_CONNECTION_STRING")
            ?? $"Host={Environment.GetEnvironmentVariable("POSTGRES_HOST") ?? "korenetprog.postgres.database.azure.com"};Database=korenet_ledger_finality;Username={Environment.GetEnvironmentVariable("POSTGRES_USER") ?? "bryanadmin"};Password={Environment.GetEnvironmentVariable("POSTGRES_PASSWORD") ?? "S!exy!@#12345"};SSL Mode=Require;Trust Server Certificate=true";

        services.AddDbContext<LedgerFinalityDbContext>(options =>
        {
            options.UseNpgsql(connectionString, npgsqlOptions =>
            {
                npgsqlOptions.MigrationsHistoryTable("__EFMigrationsHistory", "ledger_finality");
                npgsqlOptions.EnableRetryOnFailure(
                    maxRetryCount: 5,
                    maxRetryDelay: TimeSpan.FromSeconds(30),
                    errorCodesToAdd: null);
            });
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
