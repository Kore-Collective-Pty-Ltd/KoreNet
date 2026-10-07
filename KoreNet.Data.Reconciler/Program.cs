using System.Text.Json;
using KoreNet.Data.Reconciler.Services;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace KoreNet.Data.Reconciler;

public class Program
{
    public static async Task<int> Main(string[] args)
    {
        var configuration = new ConfigurationBuilder()
            .AddJsonFile("appsettings.json", optional: true)
            .AddEnvironmentVariables("RECONCILER_")
            .Build();

        using var loggerFactory = LoggerFactory.Create(builder =>
        {
            builder.AddConsole();
            builder.SetMinimumLevel(LogLevel.Information);
        });

        var logger = loggerFactory.CreateLogger<Program>();
        logger.LogInformation("KoreNet Data Reconciler v7.7.7 starting...");

        var pgCs = Environment.GetEnvironmentVariable("KORENET_SQL_CONNECTION_STRING")
            ?? Environment.GetEnvironmentVariable("AZURE_SQL_CONNECTION_STRING")
            ?? Environment.GetEnvironmentVariable("KORENET_SQL_SERVER_CONNECTION_STRING")
            ?? configuration.GetConnectionString("FabricSqlDb")
            ?? configuration.GetConnectionString("PostgreSQL")
            ?? Environment.GetEnvironmentVariable("AZURE_POSTGRESQL_CONNECTION_STRING")
            ?? Environment.GetEnvironmentVariable("POSTGRES_CONNECTION_STRING")
            ?? throw new InvalidOperationException("[RECONCILER] KORENET_SQL_CONNECTION_STRING (or legacy AZURE_POSTGRESQL_CONNECTION_STRING) is required.");

        var reportDir = Environment.GetEnvironmentVariable("RECONCILER_REPORT_DIR") ?? "./reports";
        Directory.CreateDirectory(reportDir);

        var reconciler = new ReconciliationService(pgCs, loggerFactory.CreateLogger<ReconciliationService>());
        var report = await reconciler.ReconcileAsync();

        var timestamp = DateTime.UtcNow.ToString("yyyyMMdd_HHmmss");

        var jsonPath = Path.Combine(reportDir, $"reconciliation_report_{timestamp}.json");
        var json = JsonSerializer.Serialize(report, new JsonSerializerOptions { WriteIndented = true });
        await File.WriteAllTextAsync(jsonPath, json);

        var mdPath = Path.Combine(reportDir, $"reconciliation_report_{timestamp}.md");
        await File.WriteAllTextAsync(mdPath, report.ToMarkdown());

        logger.LogInformation("Reconciliation {Status}. Reports: {Dir}", report.OverallStatus, reportDir);
        return report.OverallStatus == "PARITY_CONFIRMED" ? 0 : 1;
    }
}
