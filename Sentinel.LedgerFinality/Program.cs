using Microsoft.AspNetCore.Server.Kestrel.Core;
using Microsoft.AspNetCore.Diagnostics.HealthChecks;
using Microsoft.Extensions.Diagnostics.HealthChecks;
using Sentinel.LedgerFinality;
using Sentinel.LedgerFinality.Data;
using Fabric.Data.Data;

var builder = WebApplication.CreateBuilder(args);
builder.Logging.AddJsonConsole(options => options.IncludeScopes = true);

builder.WebHost.ConfigureKestrel(options =>
{
    options.ListenAnyIP(8080, listenOptions =>
    {
        listenOptions.Protocols = HttpProtocols.Http1AndHttp2;
    });

    options.ListenAnyIP(50051, listenOptions =>
    {
        listenOptions.Protocols = HttpProtocols.Http2;
    });
});

var recoveryStartup = builder.Configuration.GetValue<bool>("LedgerFinality:RecoveryStartup");
if (recoveryStartup)
{
    builder.Services.AddSentinelLedgerFinalityDatabase(builder.Configuration);
}
else
{
    builder.Services.AddSentinelLedgerFinality(builder.Configuration);
    builder.Services.AddSentinelLedgerFinalityWorkers();
}

var healthChecks = builder.Services.AddHealthChecks();
if (recoveryStartup)
{
    healthChecks.AddDbContextCheck<FabricDbContext>("database");
}
else
{
    healthChecks.AddDbContextCheck<LedgerFinalityDbContext>("database");
}

if (recoveryStartup)
{
    builder.Services.PostConfigure<HealthCheckServiceOptions>(options =>
        options.Registrations.Single(check => check.Name == "database").Timeout = TimeSpan.FromSeconds(2));
}

var app = builder.Build();

if (recoveryStartup)
{
    app.Use(async (context, next) =>
    {
        context.Response.Headers["X-Sentinel-Startup-Mode"] = "recovery";
        context.Response.Headers.CacheControl = "no-store";
        var isHealthPath = context.Request.Path == "/health"
            || context.Request.Path == "/health/ready"
            || context.Request.Path == "/health/live";
        if (isHealthPath && (HttpMethods.IsGet(context.Request.Method)
            || HttpMethods.IsHead(context.Request.Method)))
        {
            await next(context);
            return;
        }

        app.Logger.LogWarning(
            "Recovery request denied; correlationId={correlationId}; causationId={causationId}; timestampUtc={timestampUtc}; eventType={eventType}; source={source}; severity={severity}",
            context.TraceIdentifier, context.TraceIdentifier, DateTimeOffset.UtcNow,
            "sentinel.recovery.request_denied", "Sentinel.LedgerFinality", "WARNING");
        context.Response.StatusCode = StatusCodes.Status503ServiceUnavailable;
        await context.Response.WriteAsJsonAsync(new
        {
            code = "SENTINEL_RECOVERY_STARTUP",
            correlationId = context.TraceIdentifier,
            mode = "recovery"
        }, context.RequestAborted);
    });
}

app.MapHealthChecks("/health");
app.MapHealthChecks("/health/ready");
app.MapHealthChecks("/health/live", new HealthCheckOptions { Predicate = _ => false });

// Startup migration convoy fix (mirrors KoreNet.API): schema application is
// owned out-of-band by the additive, idempotent SQL runner. Startup does NOT
// migrate by default; the gate exists only for deliberately controlled,
// one-instance migration runs (e.g. a fresh database).
var startupMigrationsEnabled = string.Equals(
    Environment.GetEnvironmentVariable("KORENET_STARTUP_MIGRATIONS"),
    "true",
    StringComparison.OrdinalIgnoreCase);
if (!recoveryStartup && startupMigrationsEnabled)
{
    try
    {
        await app.Services.EnsureLedgerFinalityDatabaseAsync();
        app.Logger.LogInformation("Startup EF migrations applied (KORENET_STARTUP_MIGRATIONS=true).");
    }
    catch (Exception migrationEx)
    {
        app.Logger.LogError(migrationEx,
            "Startup EF migration failed; schema is owned out-of-band by the idempotent SQL runner.");
    }
}
else if (!recoveryStartup)
{
    app.Logger.LogInformation(
        "Startup EF migrations skipped. Set KORENET_STARTUP_MIGRATIONS=true on one controlled instance to run them.");
}

var startupCorrelationId = Guid.NewGuid().ToString();
app.Logger.LogInformation(
    "Sentinel startup mode {mode}; correlationId={correlationId}; causationId={causationId}; timestampUtc={timestampUtc}; eventType={eventType}; source={source}; severity={severity}",
    recoveryStartup ? "recovery" : "normal", startupCorrelationId, startupCorrelationId,
    DateTimeOffset.UtcNow, "sentinel.startup.mode", "Sentinel.LedgerFinality", "INFORMATION");

app.Run();

public partial class Program { }
