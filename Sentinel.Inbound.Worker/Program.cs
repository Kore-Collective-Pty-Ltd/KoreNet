using Microsoft.EntityFrameworkCore;
using Sentinel.Inbound.Module.Data;
using Sentinel.Inbound.Module.Extensions;
using Sentinel.Inbound.Worker;

using KoreNet.Common.Persistence;
var builder = Host.CreateApplicationBuilder(args);

builder.Services.AddApplicationInsightsTelemetryWorkerService();

builder.Services.AddSentinelInboundServices(builder.Configuration);

var sqlConnectionString = KoreDb.ResolveConnectionString(builder.Configuration, "SentinelInboundDb")
    ?? throw new InvalidOperationException("[DB-CONNECTION] SQL Server connection string is required for Sentinel Inbound Worker.");

builder.Services.AddDbContext<SentinelInboundDbContext>(options =>
{
    options.UseKoreDb(sqlConnectionString, builder.Configuration, "SentinelInboundDb", sqlserver: sqlServerOptions =>
    {
        sqlServerOptions.EnableRetryOnFailure(
            maxRetryCount: 5,
            maxRetryDelay: TimeSpan.FromSeconds(30),
            errorNumbersToAdd: null);
        sqlServerOptions.CommandTimeout(60);
    });

    // The legacy PostgreSQL-era store types remapped by KoreDb's
    // PgLegacyTypeMapModelCustomizer make EF report PendingModelChangesWarning;
    // SqlServerBaseline is the authoritative schema, so suppress the noise.
    options.ConfigureWarnings(w => w.Ignore(
        Microsoft.EntityFrameworkCore.Diagnostics.RelationalEventId.PendingModelChangesWarning));
});

builder.Services.AddHostedService<SentinelInboundWorker>();
builder.Services.AddHostedService<SlaMonitorWorker>();
builder.Services.AddHostedService<NarrativeMonitorWorker>();

var host = builder.Build();

// Startup migration convoy fix (mirrors KoreNet.API): schema application is
// owned out-of-band by the additive, idempotent SQL runner. Startup does NOT
// migrate by default; the gate exists only for deliberately controlled,
// one-instance migration runs (e.g. a fresh database).
var startupMigrationsEnabled = string.Equals(
    Environment.GetEnvironmentVariable("KORENET_STARTUP_MIGRATIONS"),
    "true",
    StringComparison.OrdinalIgnoreCase);
var migrationLogger = host.Services.GetRequiredService<ILoggerFactory>()
    .CreateLogger("Sentinel.Inbound.DbMigrate");
if (startupMigrationsEnabled)
{
    using var scope = host.Services.CreateScope();
    var sp = scope.ServiceProvider;
    try
    {
        await sp.EnsureSentinelInboundDatabaseAsync();
        migrationLogger.LogInformation("Startup EF migrations applied (KORENET_STARTUP_MIGRATIONS=true).");
    }
    catch (Exception ex)
    {
        migrationLogger.LogError(ex, "Sentinel Inbound MigrateAsync failed; attempting EnsureCreatedAsync fallback.");
        try
        {
            var dbContext = sp.GetRequiredService<SentinelInboundDbContext>();
            await dbContext.Database.EnsureCreatedAsync();
        }
        catch (Exception createEx)
        {
            migrationLogger.LogError(createEx, "Sentinel Inbound database ensure failed; workers will error until schema exists.");
        }
    }
}
else
{
    migrationLogger.LogInformation(
        "Startup EF migrations skipped. Set KORENET_STARTUP_MIGRATIONS=true on one controlled instance to run them.");
}

host.Run();
// Trigger deployment workflow - 2026-01-08T22:48:46Z
