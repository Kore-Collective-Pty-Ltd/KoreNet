using Common.Fabric.Messaging;
using Common.Fabric;
using FleetToolsClient;
using ControlPlaneEvents;
using SovereignEnvelope;
using Block07.Module;
using Microsoft.EntityFrameworkCore;
using Serilog;

var builder = WebApplication.CreateBuilder(args);

Log.Logger = new LoggerConfiguration()
    .WriteTo.Console(outputTemplate: "[{Timestamp:HH:mm:ss} {Level:u3}] {CorrelationId} {Message:lj}{NewLine}{Exception}")
    .WriteTo.File("logs/block07-.log", rollingInterval: RollingInterval.Day)
    .CreateLogger();

builder.Host.UseSerilog();

builder.Services.AddSovereignEnvelope();
builder.Services.AddCommonFabric(builder.Configuration);
builder.Services.AddControlPlaneEvents();
builder.Services.AddFleetToolsClient(builder.Configuration);
builder.Services.AddBlock07Services(builder.Configuration);

builder.Services.AddControllers();
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen(c =>
{
    c.SwaggerDoc("v1", new() { Title = "Block07 — Final Extinguishment Ledger", Version = "v1" });
});

builder.Services.AddHealthChecks();

// Fail fast if the canonical mesh IMessageBus wiring got shadowed by a later registration.
// KoreID-enforcement rollout Stage 1 - Warn (non-breaking): logs any publish lacking a
// KoreID or sender/predecessor KoreID but still emits. Guarantees every event-bus message
// carries its own KoreID + the sender's KoreID (lineage predecessor). Advance to Enforce
// per docs/runbooks/koreid-enforcement-rollout.md once coverage is 100%.
builder.Services.AddKoreIdEnforcement(Common.Fabric.Messaging.KoreIdEnforcementMode.Warn, requirePredecessor: true);
builder.Services.ValidateCommonFabricMessaging();

var app = builder.Build();
app.UseSovereignEnvelope();

// Ensure the block07 schema exists on startup (mirrors the GSSC/Escrow module pattern).
using (var scope = app.Services.CreateScope())
{
    var dbFactory = scope.ServiceProvider.GetRequiredService<Microsoft.EntityFrameworkCore.IDbContextFactory<Block07.Module.Data.Block07DbContext>>();
    await using var db = await dbFactory.CreateDbContextAsync();
    await db.Database.EnsureCreatedAsync();
}

if (app.Environment.IsDevelopment())
{
    app.UseSwagger();
    app.UseSwaggerUI();
}

app.UseRouting();
app.MapControllers();
app.MapHealthChecks("/health");

// Readiness: truthful — only ready when the durable PostgreSQL store is reachable.
app.MapGet("/health/ready", async (Microsoft.EntityFrameworkCore.IDbContextFactory<Block07.Module.Data.Block07DbContext> dbFactory) =>
{
    await using var db = await dbFactory.CreateDbContextAsync();
    var dbOk = await db.Database.CanConnectAsync();
    return dbOk
        ? Results.Ok(new { status = "ready", module = "Block07", database = "connected" })
        : Results.Json(new { status = "not-ready", module = "Block07", database = "unreachable" }, statusCode: 503);
});

app.Run();
