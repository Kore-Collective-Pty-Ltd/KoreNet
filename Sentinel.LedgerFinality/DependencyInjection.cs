using KoreNet.Common.Persistence;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Sentinel.LedgerFinality.Data;
using Sentinel.LedgerFinality.Models;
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
        services.AddSentinelLedgerFinalityDatabase(configuration);
        return services.AddLedgerFinalityEnforcement(configuration);
    }

    public static IServiceCollection AddSentinelLedgerFinalityDatabase(
        this IServiceCollection services,
        IConfiguration configuration)
    {
        // Register database context - SQL Server via KoreDb provider-neutral resolution.
        // PostgreSQL is no longer an application persistence provider; the legacy
        // pgConnectionString arguments are ignored by UseKoreDb.
        var connectionString = KoreDb.ResolveConnectionString(configuration, "LedgerFinalityDb");

        services.AddDbContext<LedgerFinalityDbContext>(options =>
        {
            options.UseKoreDb(connectionString, configuration, "LedgerFinalityDb",
                sqlserver =>
                {
                    sqlserver.MigrationsHistoryTable("__EFMigrationsHistory", "ledger_finality");
                    sqlserver.EnableRetryOnFailure(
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
    public static Task EnsureLedgerFinalityDatabaseAsync(this IServiceProvider serviceProvider) =>
        RetryStartupAsync(async () =>
        {
            using var scope = serviceProvider.CreateScope();
            var dbContext = scope.ServiceProvider.GetRequiredService<LedgerFinalityDbContext>();

            await BaselinePreSqlServerMigrationsAsync(dbContext);

            // Apply any pending migrations
            // Startup migrations serialize fleet-wide on the __EFMigrationsLock
            // the queue wait during mass rollouts, which crashloops every pod
            // and prolongs the convoy — give the lock wait a generous timeout.
            dbContext.Database.SetCommandTimeout(TimeSpan.FromMinutes(10));

            await dbContext.Database.MigrateAsync();
        });

    /// <summary>
    /// Retries a startup database step on connection-level failures (for example an
    /// Entra token request timing out while the pod's network comes up). Still
    /// fail-closed: the last failure is rethrown once the attempts are exhausted.
    /// </summary>
    public static async Task RetryStartupAsync(
        Func<Task> step,
        int maxAttempts = 6,
        Func<int, TimeSpan>? delay = null)
    {
        delay ??= attempt => TimeSpan.FromSeconds(Math.Min(30, Math.Pow(2, attempt)));
        for (var attempt = 1; ; attempt++)
        {
            try
            {
                await step();
                return;
            }
            catch (Exception ex) when (attempt < maxAttempts && IsTransientStartupFailure(ex))
            {
                var wait = delay(attempt);
                Console.Error.WriteLine(
                    $"[LEDGER-FINALITY-DB] startup attempt {attempt}/{maxAttempts} failed ({ex.GetType().Name}: {ex.Message}); retrying in {wait.TotalSeconds:0}s");
                await Task.Delay(wait);
            }
        }
    }

    private static bool IsTransientStartupFailure(Exception ex) =>
        ex is System.Data.Common.DbException or TimeoutException or TaskCanceledException
        || (ex.InnerException is not null && IsTransientStartupFailure(ex.InnerException));

    /// <summary>
    /// The pre-2026-10-06 migrations used the retired database dialect (jsonb column
    /// types, Postgres DDL) and cannot execute on SQL Server. The
    /// 20261006005919_SqlServerBaseline migration recreates the full schema, so
    /// the legacy migrations are recorded as applied without running them.
    /// </summary>
    private static async Task BaselinePreSqlServerMigrationsAsync(LedgerFinalityDbContext dbContext)
    {
        const string baselineId = "20261006005919_SqlServerBaseline";
        var historyTable = "[ledger_finality].[__EFMigrationsHistory]";
        var connection = dbContext.Database.GetDbConnection();
        await connection.OpenAsync();
        try
        {
            await using (var create = connection.CreateCommand())
            {
                create.CommandText =
                    $"IF OBJECT_ID('{historyTable}', 'U') IS NULL " +
                    $"CREATE TABLE {historyTable} ([MigrationId] nvarchar(150) NOT NULL CONSTRAINT [PK___EFMigrationsHistory] PRIMARY KEY, [ProductVersion] nvarchar(32) NOT NULL)";
                await create.ExecuteNonQueryAsync();
            }

            var applied = new HashSet<string>(StringComparer.Ordinal);
            await using (var read = connection.CreateCommand())
            {
                read.CommandText = $"SELECT [MigrationId] FROM {historyTable}";
                await using var reader = await read.ExecuteReaderAsync();
                while (await reader.ReadAsync())
                    applied.Add(reader.GetString(0));
            }

            foreach (var migrationId in dbContext.Database.GetMigrations()
                         .Where(id => string.CompareOrdinal(id, baselineId) < 0)
                         .OrderBy(id => id, StringComparer.Ordinal))
            {
                if (applied.Contains(migrationId))
                    continue;
                await using var insert = connection.CreateCommand();
                insert.CommandText =
                    $"INSERT INTO {historyTable} ([MigrationId], [ProductVersion]) VALUES (@id, @version)";
                var p = insert.CreateParameter();
                p.ParameterName = "@id";
                p.Value = migrationId;
                insert.Parameters.Add(p);
                var v = insert.CreateParameter();
                v.ParameterName = "@version";
                v.Value = "8.0.0-baselined";
                insert.Parameters.Add(v);
                await insert.ExecuteNonQueryAsync();
            }
        }
        finally
        {
            await connection.CloseAsync();
        }
    }
}
