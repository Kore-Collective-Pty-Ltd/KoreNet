using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;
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
            services.AddDbContext<SentinelInboundDbContext>(options =>
            {
                options.UseKoreDb(connectionString, configuration, "SentinelDb", sqlserver: sqlServerOptions =>
                {
                    sqlServerOptions.EnableRetryOnFailure(
                        maxRetryCount: 5,
                        maxRetryDelay: TimeSpan.FromSeconds(30),
                        errorNumbersToAdd: null);
                    sqlServerOptions.CommandTimeout(60);
                });

                // Legacy PostgreSQL-era store types remapped by KoreDb's
                // PgLegacyTypeMapModelCustomizer trigger PendingModelChangesWarning;
                // SqlServerBaseline is the authoritative schema.
                options.ConfigureWarnings(w => w.Ignore(
                    Microsoft.EntityFrameworkCore.Diagnostics.RelationalEventId.PendingModelChangesWarning));
            });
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

    /// <summary>
    /// Ensures the Sentinel Inbound schema exists and EF Core migrations are applied.
    /// Call during application startup. Mirrors the Sentinel.LedgerFinality pattern:
    /// pre-SqlServerBaseline migrations were scaffolded against PostgreSQL and cannot
    /// execute on SQL Server, so they are recorded as applied without running them.
    /// </summary>
    public static async Task EnsureSentinelInboundDatabaseAsync(this IServiceProvider serviceProvider)
    {
        using var scope = serviceProvider.CreateScope();
        var dbContext = scope.ServiceProvider.GetRequiredService<SentinelInboundDbContext>();
        var logger = scope.ServiceProvider.GetRequiredService<ILoggerFactory>()
            .CreateLogger("Sentinel.Inbound.DbMigrate");

        await BaselinePreSqlServerMigrationsAsync(dbContext, logger);

        logger.LogInformation("Applying Sentinel Inbound database migrations...");
        await dbContext.Database.MigrateAsync();
        logger.LogInformation("Sentinel Inbound database migrations applied successfully.");
    }

    /// <summary>
    /// The pre-2026-10-06 migrations were scaffolded against PostgreSQL (Postgres DDL)
    /// and cannot execute on SQL Server. The 20261006005907_SqlServerBaseline
    /// migration recreates the full schema, so the legacy migrations are recorded
    /// as applied without running them.
    /// </summary>
    private static async Task BaselinePreSqlServerMigrationsAsync(
        SentinelInboundDbContext dbContext, ILogger logger)
    {
        const string baselineId = "20261006005907_SqlServerBaseline";
        const string historyTable = "[dbo].[__EFMigrationsHistory]";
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

            async Task InsertAppliedAsync(string migrationId)
            {
                await using var insert = connection.CreateCommand();
                insert.CommandText =
                    $"INSERT INTO {historyTable} ([MigrationId], [ProductVersion]) VALUES (@id, @version)";
                var p = insert.CreateParameter();
                p.ParameterName = "@id";
                p.Value = migrationId;
                insert.Parameters.Add(p);
                var v = insert.CreateParameter();
                v.ParameterName = "@version";
                v.Value = "10.0.3-baselined";
                insert.Parameters.Add(v);
                await insert.ExecuteNonQueryAsync();
                logger.LogInformation("Recorded migration {MigrationId} as applied (baselined).", migrationId);
            }

            foreach (var migrationId in dbContext.Database.GetMigrations()
                         .Where(id => string.CompareOrdinal(id, baselineId) < 0)
                         .OrderBy(id => id, StringComparer.Ordinal))
            {
                if (applied.Contains(migrationId))
                    continue;
                await InsertAppliedAsync(migrationId);
            }

            // If the sentinel_inbound schema already exists (created out-of-band),
            // the SqlServerBaseline CREATE TABLEs would conflict. Record the
            // baseline as applied so MigrateAsync is a clean no-op; a genuinely
            // missing table still lets the baseline run.
            var schemaExists = true;
            foreach (var table in new[] { "sentinel_inbound_incidents", "sentinel_inbound_evidence", "sentinel_submissions" })
            {
                await using var check = connection.CreateCommand();
                check.CommandText = $"SELECT OBJECT_ID('dbo.{table}', 'U')";
                if (await check.ExecuteScalarAsync() is null)
                {
                    schemaExists = false;
                    break;
                }
            }
            if (schemaExists && !applied.Contains(baselineId))
                await InsertAppliedAsync(baselineId);
        }
        finally
        {
            await connection.CloseAsync();
        }
    }
}
