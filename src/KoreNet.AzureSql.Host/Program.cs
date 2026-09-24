using System.Text.Json;
using KoreNet.AzureSql;
using KoreNet.AzureSql.Configuration;
using KoreNet.AzureSql.Services;
using Microsoft.AspNetCore.Diagnostics.HealthChecks;
using Microsoft.EntityFrameworkCore;

var builder = WebApplication.CreateBuilder(args);

builder.Logging.ClearProviders();
builder.Logging.AddJsonConsole(o => o.IncludeScopes = true);

// Fails closed. A missing connection string throws here rather than letting the
// service start and retain nothing - the §0.6 defect this store replaces.
var connectionString = KoreNetSqlConnection.Resolve();

foreach (var key in KoreNetSqlConnection.DetectSupersededKeys(
             k => Environment.GetEnvironmentVariable(k)))
{
    // Loud at startup, not discovered at cutover.
    Console.Error.WriteLine(
        $"{{\"severity\":\"WARNING\",\"source\":\"korenet-azuresql-host\"," +
        $"\"message\":\"superseded connection key {key} is set and is not read\"}}");
}

builder.Services.AddDbContext<KoreNetSqlDbContext>(o =>
    o.UseSqlServer(connectionString, sql =>
    {
        sql.MigrationsHistoryTable(
            KoreNetSqlDbContext.MigrationsHistoryTable,
            KoreNetSqlDbContext.MigrationsHistorySchema);
        sql.EnableRetryOnFailure(3, TimeSpan.FromSeconds(5), null);
    }));

builder.Services.AddGrpc(o => o.EnableDetailedErrors = builder.Environment.IsDevelopment());
builder.Services.AddGrpcReflection();
builder.Services.AddHealthChecks()
    .AddDbContextCheck<KoreNetSqlDbContext>("azure-sql");

var app = builder.Build();

app.MapGrpcService<KoreNetDataGrpcService>();

if (app.Environment.IsDevelopment())
{
    app.MapGrpcReflectionService();
}

app.MapHealthChecks("/healthz", new HealthCheckOptions { Predicate = _ => false });

app.MapGet("/readyz", async (
    KoreNetSqlDbContext db, ILoggerFactory logs, CancellationToken ct) =>
{
    try
    {
        await db.Database.OpenConnectionAsync(ct);
        await db.Database.CloseConnectionAsync();
        return Results.Ok(new { status = "READY", store = "azure-sql" });
    }
    catch (Exception ex)
    {
        // CanConnectAsync swallows the cause, which makes a NOT_READY pod
        // undiagnosable. Name the failure instead.
        logs.CreateLogger("readyz").LogError(ex, "azure-sql not reachable");
        return Results.Json(
            new
            {
                status = "NOT_READY",
                store = "azure-sql",
                reason = ex.GetType().Name,
                detail = ex.Message,
            },
            statusCode: 503);
    }
});

// Names the domains still served elsewhere. Empty means every RPC has a table.
app.MapGet("/api/v1/pending-migrations", () =>
    Results.Json(KoreNetDataGrpcService.PendingMigration,
        new JsonSerializerOptions { WriteIndented = true }));

app.Run();

/// <summary>Exposed so tests can assert the host wiring.</summary>
public partial class Program;
