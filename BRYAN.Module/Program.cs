using Common.Fabric;
using Common.Fabric.Messaging;
using Microsoft.EntityFrameworkCore;
using FleetToolsClient;
using ControlPlaneEvents;
using SovereignEnvelope;
using BRYAN.Module;
using Serilog;

var builder = WebApplication.CreateBuilder(args);

Log.Logger = new LoggerConfiguration()
    .WriteTo.Console(outputTemplate: "[{Timestamp:HH:mm:ss} {Level:u3}] {CorrelationId} {Message:lj}{NewLine}{Exception}")
    .WriteTo.File("logs/bryan-.log", rollingInterval: RollingInterval.Day)
    .CreateLogger();

builder.Host.UseSerilog();

builder.Services.AddSovereignEnvelope();
builder.Services.AddCommonFabric(builder.Configuration);
// KoreID-enforcement Stage 1 - Warn (non-breaking): logs any event-bus publish lacking its own
// KoreID or a sender/predecessor KoreID but still emits. Advance to Enforce per
// docs/runbooks/koreid-enforcement-rollout.md once lineage coverage is 100%.
builder.Services.AddKoreIdEnforcement(Common.Fabric.Messaging.KoreIdEnforcementMode.Warn, requirePredecessor: true);
builder.Services.AddControlPlaneEvents();
builder.Services.AddFleetToolsClient(builder.Configuration);
builder.Services.AddBryanServices(builder.Configuration);

builder.Services.AddControllers();
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen(c =>
{
    c.SwaggerDoc("v1", new() { Title = "B.R.Y.A.N. — Decision & Risk AI Orchestration Engine", Version = "v1" });
});

builder.Services.AddHealthChecks()
    .AddDbContextCheck<Fabric.Data.Data.FabricDbContext>("bryan-db");

var app = builder.Build();
app.UseSovereignEnvelope();

// Startup migration convoy fix (mirrors KoreNet.API): schema application is
// owned out-of-band by the additive, idempotent SQL runner. Startup does NOT
// migrate by default; the gate exists only for deliberately controlled,
// one-instance migration runs (e.g. a fresh database).
var startupMigrationsEnabled = string.Equals(
    Environment.GetEnvironmentVariable("KORENET_STARTUP_MIGRATIONS"),
    "true",
    StringComparison.OrdinalIgnoreCase);
if (startupMigrationsEnabled)
{
    try
    {
        using var scope = app.Services.CreateScope();
        var db = scope.ServiceProvider.GetRequiredService<Fabric.Data.Data.FabricDbContext>();
        await db.Database.MigrateAsync();
        app.Logger.LogInformation("Startup EF migrations applied (KORENET_STARTUP_MIGRATIONS=true).");
    }
    catch (Exception migrationEx)
    {
        app.Logger.LogError(migrationEx,
            "Startup EF migration failed; schema is owned out-of-band by the idempotent SQL runner.");
    }
}
else
{
    app.Logger.LogInformation(
        "Startup EF migrations skipped. Set KORENET_STARTUP_MIGRATIONS=true on one controlled instance to run them.");
}

if (app.Environment.IsDevelopment())
{
    app.UseSwagger();
    app.UseSwaggerUI();
}

app.UseRouting();
app.MapControllers();
app.MapHealthChecks("/health");
app.MapHealthChecks("/health/ready");
app.MapHealthChecks("/health/live");

app.Run();
