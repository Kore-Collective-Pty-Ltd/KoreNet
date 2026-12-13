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

// Apply EF Core migrations at startup so the sentinel_inbound_* tables exist.
// Mirrors Watchdog.Module: try MigrateAsync (via the module ensure, which
// baselines pre-SqlServer migrations first), fall back to EnsureCreatedAsync,
// and never let a schema failure kill the worker — runtime queries will surface it.
using (var scope = host.Services.CreateScope())
{
    var sp = scope.ServiceProvider;
    var logger = sp.GetRequiredService<ILoggerFactory>()
        .CreateLogger("Sentinel.Inbound.DbMigrate");
    try
    {
        await sp.EnsureSentinelInboundDatabaseAsync();
    }
    catch (Exception ex)
    {
        logger.LogError(ex, "Sentinel Inbound MigrateAsync failed; attempting EnsureCreatedAsync fallback.");
        try
        {
            var dbContext = sp.GetRequiredService<SentinelInboundDbContext>();
            await dbContext.Database.EnsureCreatedAsync();
        }
        catch (Exception createEx)
        {
            logger.LogError(createEx, "Sentinel Inbound database ensure failed; workers will error until schema exists.");
        }
    }
}

host.Run();
// Trigger deployment workflow - 2026-01-08T22:48:46Z
