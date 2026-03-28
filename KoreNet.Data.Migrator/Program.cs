using System.Text.Json;
using KoreNet.Data.Migrator.Services;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace KoreNet.Data.Migrator;

public class Program
{
    public static async Task<int> Main(string[] args)
    {
        var configuration = new ConfigurationBuilder()
            .AddJsonFile("appsettings.json", optional: true)
            .AddEnvironmentVariables("MIGRATOR_")
            .Build();

        using var loggerFactory = LoggerFactory.Create(builder =>
        {
            builder.AddConsole();
            builder.SetMinimumLevel(LogLevel.Information);
        });

        var logger = loggerFactory.CreateLogger<Program>();
        logger.LogInformation("KoreNet Data Migrator v77777.7.7 starting...");

        var sqlCs = Environment.GetEnvironmentVariable("SQL_CONNECTION_STRING")
            ?? configuration.GetConnectionString("SqlServer")
            ?? throw new InvalidOperationException("[MIGRATOR] SQL_CONNECTION_STRING is required.");

        var pgCs = Environment.GetEnvironmentVariable("AZURE_POSTGRESQL_CONNECTION_STRING")
            ?? Environment.GetEnvironmentVariable("POSTGRES_CONNECTION_STRING")
            ?? configuration.GetConnectionString("PostgreSQL")
            ?? throw new InvalidOperationException("[MIGRATOR] AZURE_POSTGRESQL_CONNECTION_STRING is required.");

        var reportDir = Environment.GetEnvironmentVariable("MIGRATOR_REPORT_DIR") ?? "./reports";
        Directory.CreateDirectory(reportDir);

        var report = new MigrationReport
        {
            StartedAt = DateTime.UtcNow,
            SqlServerConnectionHash = HashHelper.Sha256(sqlCs.Split(';').FirstOrDefault(s => s.Contains("Server", StringComparison.OrdinalIgnoreCase)) ?? ""),
            PostgresConnectionHash = HashHelper.Sha256(pgCs.Split(';').FirstOrDefault(s => s.Contains("Host", StringComparison.OrdinalIgnoreCase)) ?? "")
        };

        try
        {
            // PHASE 1: Pre-flight validation
            logger.LogInformation("=== PHASE 1: PRE-FLIGHT VALIDATION ===");
            var preflight = new PreFlightValidator(sqlCs, pgCs, loggerFactory.CreateLogger<PreFlightValidator>());
            var preflightResult = await preflight.ValidateAsync();
            report.PreFlightResult = preflightResult;

            if (!preflightResult.Passed)
            {
                logger.LogError("Pre-flight validation FAILED. Aborting migration.");
                report.Status = "ABORTED_PREFLIGHT";
                await WriteReport(report, reportDir);
                return 1;
            }

            // PHASE 2: Apply Postgres migrations (EF Core)
            logger.LogInformation("=== PHASE 2: APPLY POSTGRES MIGRATIONS ===");
            var migrationApplier = new MigrationApplier(pgCs, loggerFactory.CreateLogger<MigrationApplier>());
            var migrationResult = await migrationApplier.ApplyMigrationsAsync();
            report.MigrationResult = migrationResult;

            if (!migrationResult.Success)
            {
                logger.LogError("Migration application FAILED. Aborting.");
                report.Status = "ABORTED_MIGRATION";
                await WriteReport(report, reportDir);
                return 2;
            }

            // PHASE 3: Data migration
            logger.LogInformation("=== PHASE 3: DATA MIGRATION ===");
            var dataMigrator = new DataMigrationService(sqlCs, pgCs, loggerFactory.CreateLogger<DataMigrationService>());
            var dataResult = await dataMigrator.MigrateDataAsync();
            report.DataMigrationResult = dataResult;

            if (!dataResult.Success)
            {
                logger.LogError("Data migration FAILED. Check error log.");
                report.Status = "ABORTED_DATA_MIGRATION";
                await WriteReport(report, reportDir);
                return 3;
            }

            // PHASE 4: Ledger hash validation
            logger.LogInformation("=== PHASE 4: LEDGER VALIDATION ===");
            var ledgerValidator = new LedgerHashValidator(sqlCs, pgCs, loggerFactory.CreateLogger<LedgerHashValidator>());
            var hashResult = await ledgerValidator.ValidateAsync();
            report.HashValidationResult = hashResult;

            if (!hashResult.AllPassed)
            {
                logger.LogError("Ledger hash validation FAILED. Data integrity compromised.");
                report.Status = "ABORTED_HASH_VALIDATION";
                await WriteReport(report, reportDir);
                return 4;
            }

            // PHASE 5: Post-migration verification
            logger.LogInformation("=== PHASE 5: POST-MIGRATION VERIFICATION ===");
            var postVerifier = new PostMigrationVerifier(pgCs, loggerFactory.CreateLogger<PostMigrationVerifier>());
            var postResult = await postVerifier.VerifyAsync();
            report.PostVerificationResult = postResult;

            report.Status = postResult.Passed ? "COMPLETED" : "COMPLETED_WITH_WARNINGS";
            report.CompletedAt = DateTime.UtcNow;

            logger.LogInformation("Migration {Status}. Duration: {Duration}",
                report.Status, report.CompletedAt - report.StartedAt);
        }
        catch (Exception ex)
        {
            logger.LogError(ex, "Unhandled exception during migration");
            report.Status = "FATAL_ERROR";
            report.FatalError = ex.Message;
        }

        await WriteReport(report, reportDir);
        return report.Status == "COMPLETED" ? 0 : 5;
    }

    private static async Task WriteReport(MigrationReport report, string reportDir)
    {
        report.CompletedAt ??= DateTime.UtcNow;
        var timestamp = report.StartedAt.ToString("yyyyMMdd_HHmmss");

        var jsonPath = Path.Combine(reportDir, $"migration_report_{timestamp}.json");
        var json = JsonSerializer.Serialize(report, new JsonSerializerOptions { WriteIndented = true });
        await File.WriteAllTextAsync(jsonPath, json);

        var mdPath = Path.Combine(reportDir, $"migration_report_{timestamp}.md");
        await File.WriteAllTextAsync(mdPath, report.ToMarkdown());

        Console.WriteLine($"Reports written to: {reportDir}");
    }
}
