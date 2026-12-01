using Azure.Storage.Blobs;
using FluentValidation;
using KoreNet.Common.Persistence;
using KoreNet.Sentinel.Contracts.DTOs;
using KoreNet.Sentinel.Contracts.Validation;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;
using Sentinel.Escalation.Module.Config;
using Sentinel.Escalation.Module.Dashboard;
using Sentinel.Escalation.Module.Data;
using Sentinel.Escalation.Module.KRPT;
using Sentinel.Escalation.Module.Services;
using Sentinel.Escalation.Module.StateMachine;

namespace Sentinel.Escalation.Module;

/// <summary>
/// Sentinel Escalation Module registration and configuration.
/// </summary>
public static class SentinelEscalationModule
{
    /// <summary>
    /// Add Sentinel Escalation services to the service collection.
    /// </summary>
    public static IServiceCollection AddSentinelEscalation(
        this IServiceCollection services,
        IConfiguration configuration)
    {
        // Load and validate config bundle (fail-fast)
        var configBasePath = configuration["Sentinel:ConfigBasePath"] ?? "config";
        var loggerFactory = LoggerFactory.Create(builder => builder.AddConsole());
        var configLoader = new SentinelConfigLoader(
            loggerFactory.CreateLogger<SentinelConfigLoader>(),
            configBasePath);
        var configBundle = configLoader.LoadAndValidate();
        services.AddSingleton(configBundle);

        // Register DbContext - SQL Server via KoreDb provider-neutral resolution.
        // PostgreSQL is no longer an application persistence provider; the legacy
        // pgConnectionString argument is ignored by UseKoreDb.
        var connectionString = configuration.GetConnectionString("SentinelDb")
            ?? configuration.GetConnectionString("FabricDb");

        services.AddDbContext<SentinelDbContext>(options =>
        {
            options.UseKoreDb(connectionString, configuration, "SentinelDb",
                sqlserver =>
                {
                    sqlserver.EnableRetryOnFailure(3);
                    sqlserver.CommandTimeout(30);
                });

            // Entities still carry Npgsql store-type annotations (jsonb/uuid/text)
            // that KoreDb's PgLegacyTypeMapModelCustomizer remaps to SQL Server types
            // at runtime, while the migration snapshot predates the remap — EF Core
            // reports PendingModelChangesWarning and MigrateAsync refuses to run.
            // The SqlServerBaseline migration is the authoritative schema, so the
            // warning is expected noise here and is suppressed.
            options.ConfigureWarnings(w => w.Ignore(
                Microsoft.EntityFrameworkCore.Diagnostics.RelationalEventId.PendingModelChangesWarning));
        });

        // Register state machine
        services.AddSingleton<SentinelStateMachine>();

        // Register validators
        services.AddScoped<IValidator<SentinelCaseActionRequestDto>, SentinelCaseActionRequestValidator>();
        services.AddScoped<IValidator<ExportRequestDto>, ExportRequestValidator>();

        // Register storage service
        var storageConnectionString = configuration.GetConnectionString("AzureBlob")
            ?? configuration["Azure:Storage:ConnectionString"];

        if (string.IsNullOrEmpty(storageConnectionString))
            throw new InvalidOperationException("[PRODUCTION-ENFORCEMENT] Azure:Storage:ConnectionString is required. In-memory artifact storage is not permitted in production.");

        // Fail fast at startup — validate the connection string is parseable before registering
        BlobServiceClient blobServiceClient;
        try
        {
            blobServiceClient = new BlobServiceClient(storageConnectionString);
        }
        catch (Exception ex)
        {
            throw new InvalidOperationException(
                "[PRODUCTION-ENFORCEMENT] Azure Storage connection string is not a valid format. " +
                "Verify 'ConnectionStrings:AzureBlob' or 'Azure:Storage:ConnectionString' contains a full connection string " +
                "(DefaultEndpointsProtocol=https;AccountName=...;AccountKey=...;EndpointSuffix=core.windows.net).", ex);
        }
        services.AddSingleton(blobServiceClient);
        services.AddSingleton<IArtifactStorageService, AzureBlobStorageService>();

        // Register services
        services.AddScoped<SlaResolutionService>();
        services.AddScoped<SentinelDocumentService>();
        services.AddScoped<SentinelWorkflowService>();
        services.AddScoped<SentinelDashboardService>();
        services.AddScoped<KrptTriggerAdapter>();

        // Register background timer service
        services.AddHostedService<SentinelTimerService>();

        return services;
    }

    /// <summary>
    /// Apply database migrations for Sentinel.
    /// </summary>
    public static async Task ApplySentinelMigrationsAsync(this IServiceProvider services)
    {
        using var scope = services.CreateScope();
        var dbContext = scope.ServiceProvider.GetRequiredService<SentinelDbContext>();
        var logger = scope.ServiceProvider.GetRequiredService<ILogger<SentinelDbContext>>();

        try
        {
            await BaselinePreSqlServerMigrationsAsync(dbContext, logger);

            logger.LogInformation("Applying Sentinel database migrations...");
            await dbContext.Database.MigrateAsync();
            logger.LogInformation("Sentinel database migrations applied successfully");
        }
        catch (Exception ex)
        {
            logger.LogError(ex, "Failed to apply Sentinel database migrations");
            throw;
        }
    }

    /// <summary>
    /// The pre-2026-10-06 migrations were scaffolded against Npgsql (Postgres DDL,
    /// including a jsonb ALTER that cannot run on SQL Server) and cannot execute on
    /// SQL Server. The 20261006005858_SqlServerBaseline migration recreates the full
    /// schema, so the legacy migrations are recorded as applied without running them.
    /// Mirrors Sentinel.LedgerFinality.DependencyInjection.BaselinePreSqlServerMigrationsAsync.
    /// </summary>
    private static async Task BaselinePreSqlServerMigrationsAsync(
        SentinelDbContext dbContext, ILogger logger)
    {
        const string baselineId = "20261006005858_SqlServerBaseline";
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

            // If the Sentinel schema already exists (created out-of-band, e.g. by
            // provisioning scripts), the SqlServerBaseline CREATE TABLEs would
            // conflict. Record the baseline as applied so MigrateAsync is a clean
            // no-op; a genuinely missing table still lets the baseline run.
            var schemaExists = true;
            foreach (var table in new[] { "SentinelCases", "SentinelEscalationEvents", "SentinelTimers" })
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

    /// <summary>
    /// Ensure Sentinel database is created (for development).
    /// </summary>
    public static async Task EnsureSentinelDatabaseAsync(this IServiceProvider services)
    {
        using var scope = services.CreateScope();
        var dbContext = scope.ServiceProvider.GetRequiredService<SentinelDbContext>();
        var logger = scope.ServiceProvider.GetRequiredService<ILogger<SentinelDbContext>>();

        try
        {
            logger.LogInformation("Ensuring Sentinel database exists...");
            await dbContext.Database.EnsureCreatedAsync();
            logger.LogInformation("Sentinel database ready");
        }
        catch (Exception ex)
        {
            logger.LogError(ex, "Failed to ensure Sentinel database");
            throw;
        }
    }
}
