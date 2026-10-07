using System.Text.Json;
using KoreNet.Data.Migrator.Services;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace KoreNet.Data.Migrator;

public class Program
{
    public static async Task<int> Main(string[] args)
    {
        var verifyOnly = args.Length == 3 && args[0] == "--verify-only" && args[1] == "--mapping-file";
        if (args.Length > 0 && !verifyOnly)
        {
            Console.Error.WriteLine("Usage: KoreNet.Data.Migrator --verify-only --mapping-file <reviewed-mappings.json>");
            return 64;
        }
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
        logger.LogInformation("KoreNet Data Migrator v7.7.7 starting...");

        var pgCs = Environment.GetEnvironmentVariable("KORENET_SQL_CONNECTION_STRING")
            ?? Environment.GetEnvironmentVariable("AZURE_SQL_CONNECTION_STRING")
            ?? Environment.GetEnvironmentVariable("KORENET_SQL_SERVER_CONNECTION_STRING")
            ?? configuration.GetConnectionString("FabricSqlDb")
            ?? configuration.GetConnectionString("PostgreSQL")
            ?? Environment.GetEnvironmentVariable("AZURE_POSTGRESQL_CONNECTION_STRING")
            ?? Environment.GetEnvironmentVariable("POSTGRES_CONNECTION_STRING")
            ?? throw new InvalidOperationException("[MIGRATOR] KORENET_SQL_CONNECTION_STRING (or legacy AZURE_POSTGRESQL_CONNECTION_STRING) is required.");

        var reportDir = Environment.GetEnvironmentVariable("MIGRATOR_REPORT_DIR") ?? "./reports";
        Directory.CreateDirectory(reportDir);

        var report = new MigrationReport
        {
            StartedAt = DateTime.UtcNow,
            PostgresConnectionHash = HashHelper.Sha256(pgCs.Split(';').FirstOrDefault(s => s.Contains("Host", StringComparison.OrdinalIgnoreCase)) ?? "")
        };

        try
        {
            if (verifyOnly)
            {
                var mappings = JsonSerializer.Deserialize<LedgerTableDef[]>(await File.ReadAllTextAsync(args[2]))
                    ?? throw new InvalidOperationException("Mapping file must contain a nonempty JSON array.");
                LedgerHashValidator.ValidateMappings(mappings);
                report.ComparedMappings = mappings;
                report.VerificationScope = "Explicit mapped tables in one PostgreSQL snapshot: row counts, exact values, columns, defaults, constraints and index definitions. "
                    + "Does not certify source-system migration, sequence state, views, triggers, routines, access policies, or estate-wide coverage. "
                    + "Definition differences require review; referenced table and sequence names are not rewritten.";
                var verifier = new LedgerHashValidator(pgCs, loggerFactory.CreateLogger<LedgerHashValidator>(), mappings);
                report.HashValidationResult = await verifier.ValidateAsync();
                report.Status = report.HashValidationResult.AllPassed ? "MAPPED_TABLE_PARITY_PASSED" : "MAPPED_TABLE_PARITY_FAILED";
                await WriteReport(report, reportDir);
                return report.HashValidationResult.AllPassed ? 0 : 4;
            }
            // PHASE 1: Pre-flight validation
            logger.LogInformation("=== PHASE 1: PRE-FLIGHT VALIDATION ===");
            var preflight = new PreFlightValidator(pgCs, loggerFactory.CreateLogger<PreFlightValidator>());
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

            // PHASE 3: Ledger hash validation (intra-PostgreSQL ledger schema consistency check)
            logger.LogInformation("=== PHASE 4: LEDGER VALIDATION ===");
            var ledgerValidator = new LedgerHashValidator(pgCs, loggerFactory.CreateLogger<LedgerHashValidator>());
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
        var timestamp = report.StartedAt.ToString("yyyyMMdd_HHmmss_fffffff") + "_" + Guid.NewGuid().ToString("N");

        var jsonPath = Path.Combine(reportDir, $"migration_report_{timestamp}.json");
        var json = JsonSerializer.Serialize(report, new JsonSerializerOptions { WriteIndented = true });
        await File.WriteAllTextAsync(jsonPath, json);

        var mdPath = Path.Combine(reportDir, $"migration_report_{timestamp}.md");
        await File.WriteAllTextAsync(mdPath, report.ToMarkdown());

        Console.WriteLine($"Reports written to: {reportDir}");
    }
}
