using ALIE.Module.Hubs;
using ALIE.Module.Services;
using Fabric.Data;
using Fabric.Data.Data;
using Common.Fabric.Messaging;
using Common.Fabric;
using Common.Fabric.Security;
using Common.Fabric.Audit;
using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;
using OpenTelemetry.Trace;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddCommonFabric(builder.Configuration);

builder.Services.AddGrpc();
builder.Services.AddGrpcReflection();

builder.Services.AddControllers();
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen(c =>
{
// Include XML documentation comments for Swagger
    var xmlFile = $"{System.Reflection.Assembly.GetExecutingAssembly().GetName().Name}.xml";
    var xmlPath = Path.Combine(AppContext.BaseDirectory, xmlFile);
    if (File.Exists(xmlPath))
    {
        c.IncludeXmlComments(xmlPath, includeControllerXmlComments: true);
    }
});


builder.Services.AddSignalR()
    .AddMessagePackProtocol();

// ALIE persistence — all data access via the Fabric data layer (SQL Server).
// durable replacement for the former in-memory ConcurrentDictionary stores
// (signals, strategies, decisions, actions, reports, subscriptions). A DbContext
// *factory* is registered as well so the singleton-scoped intelligence services
// (telemetry/strategy/intervention) can create short-lived contexts without a
// captive-dependency lifetime mismatch; it reuses the DbContextOptions that
// AddFabricData registers (same FabricDb connection resolution).
builder.Services.AddFabricData(builder.Configuration);
builder.Services.AddDbContextFactory<FabricDbContext>();

builder.Services.AddSingleton<ILiquidityTelemetryService, LiquidityTelemetryService>();
builder.Services.AddScoped<IPredictiveLiquidityService, PredictiveLiquidityService>();
builder.Services.AddScoped<ILiquidityOptimizationService, LiquidityOptimizationService>();
builder.Services.AddScoped<IDecisionSafetyService, DecisionSafetyService>();
builder.Services.AddSingleton<IInterventionEngineService, InterventionEngineService>();
builder.Services.AddScoped<ICrossAssetIntelligenceService, CrossAssetIntelligenceService>();
builder.Services.AddSingleton<IRailIntelligenceService, RailIntelligenceService>();
builder.Services.AddSingleton<ILiquidityStrategyService, LiquidityStrategyService>();
builder.Services.AddScoped<ISovereignAwarenessService, SovereignAwarenessService>();
builder.Services.AddScoped<ILiquidityReportingService, LiquidityReportingService>();
builder.Services.AddScoped<IALIEService, ALIEService>();

builder.Services.AddOpenTelemetry()
    .WithTracing(tracing => tracing
        .AddAspNetCoreInstrumentation()
        .AddOtlpExporter());

builder.WebHost.ConfigureKestrel(options =>
{
    options.ListenAnyIP(8080, listenOptions =>
    {
        listenOptions.Protocols = Microsoft.AspNetCore.Server.Kestrel.Core.HttpProtocols.Http1;
    });

    options.ListenAnyIP(50051, listenOptions =>
    {
        listenOptions.Protocols = Microsoft.AspNetCore.Server.Kestrel.Core.HttpProtocols.Http2;
    });
});

// Fail fast at container-build time if AddCommonFabric's canonical
// IMessageBus or IKoreEventHubPublisher registrations have been shadowed
// by a later AddSingleton/AddScoped, or if a pre-AddCommonFabric
// IMessageBus pre-registration silently no-op'd the EventHub mirroring
// decorator (the class of bug fixed in PR #4431/#4462/#4466). Runs once
// at startup - zero cost in the hot path.
// KoreID-enforcement rollout Stage 1 - Warn (non-breaking): logs any publish lacking a
// KoreID or sender/predecessor KoreID but still emits. Guarantees every event-bus message
// carries its own KoreID + the sender's KoreID (lineage predecessor). Advance to Enforce
// per docs/runbooks/koreid-enforcement-rollout.md once coverage is 100%.
builder.Services.AddKoreIdEnforcement(Common.Fabric.Messaging.KoreIdEnforcementMode.Warn, requirePredecessor: true);
builder.Services.ValidateCommonFabricMessaging();

var app = builder.Build();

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
        var dbFactory = scope.ServiceProvider.GetRequiredService<IDbContextFactory<FabricDbContext>>();
        await using var db = await dbFactory.CreateDbContextAsync();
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

app.UseSwagger();
app.UseSwaggerUI();

app.UseHttpsRedirection();
app.UseAuthorization();
app.MapControllers();
app.MapGrpcService<ALIEGrpcService>();
app.MapGrpcReflectionService();
app.MapHub<ALIEHub>("/hubs/alie");

app.MapGet("/health", () => Results.Ok(new
{
    status = "healthy",
    module = "ALIE",
    version = "7.7.7",
    state = "omega-celestial-sovereign",
    engine = "Autonomous Liquidity Intelligence Engine"
}));
app.MapGet("/health/ready", async (IDbContextFactory<FabricDbContext> dbFactory) =>
{
    await using var db = await dbFactory.CreateDbContextAsync();
    var dbOk = await db.Database.CanConnectAsync();
    return dbOk
        ? Results.Ok(new { status = "ready", module = "ALIE", version = "7.7.7", database = "connected" })
        : Results.Json(new { status = "not-ready", module = "ALIE", version = "7.7.7", database = "unreachable" }, statusCode: 503);
});
app.MapGet("/health/live", () => Results.Ok(new
{
    status = "live",
    module = "ALIE",
    version = "7.7.7",
    grandmasterMode = true
}));
app.MapGet("/health/omniversal", () => Results.Ok(new
{
    status = "omniversal",
    module = "ALIE",
    version = "7.7.7",
    aiMlEnabled = true,
    monitoringEnabled = true,
    orchestrationEnabled = true,
    validationEnabled = true,
    crossModuleIntegration = true,
    liquidityIntelligence = true,
    predictiveAnalytics = true,
    interventionEngine = true,
    railOptimization = true,
    sovereignAwareness = true,
    militaryGradeSecurity = true
}));

app.MapGet("/health/lick", async (HttpContext context, [FromServices] ILickSigner? lickSigner, [FromServices] IAuditTrail? auditTrail) =>
{
    var traceId = $"ALIE-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
    var timestamp = context.Request.Headers["x-lick-ts"].FirstOrDefault();
    var signature = context.Request.Headers["x-lick-sig"].FirstOrDefault();
    var lickVariant = context.Request.Headers["x-lick-variant"].FirstOrDefault() ?? "standard";

    context.Response.Headers["x-sentinel-trace"] = traceId;

    var isAuthenticated = false;
    var authMessage = "LICK authentication required";

    if (!string.IsNullOrEmpty(signature) && !string.IsNullOrEmpty(timestamp) && lickSigner != null)
    {
        if (long.TryParse(timestamp, out var ts))
        {
            isAuthenticated = lickSigner.Verify(string.Empty, ts, signature);
            authMessage = isAuthenticated ? "LICK signature verified" : "Invalid LICK signature";

            if (auditTrail != null)
            {
                await auditTrail.LogAsync(isAuthenticated ? "LickAuthSuccess" : "LickAuthFailed", new
                {
                    module = "ALIE",
                    traceId,
                    lickVariant,
                    timestamp = ts
                });
            }
        }
        else
        {
            authMessage = "Invalid timestamp format";
        }
    }

    return Results.Ok(new
    {
        status = isAuthenticated ? "lick-authenticated" : "lick-capabilities",
        authenticated = isAuthenticated,
        authMessage,
        traceId,
        module = "ALIE",
        version = "7.7.7-omega-celestial-sovereign",
        lickVariant,
        engine = "Autonomous Liquidity Intelligence Engine",
        capabilities = new
        {
            telemetryGrid = true,
            predictiveModel = true,
            optimizationEngine = true,
            interventionEngine = true,
            decisionSafety = true,
            crossAssetIntelligence = true,
            railIntelligence = true,
            strategyEngine = true,
            sovereignAwareness = true,
            reportingDashboards = true
        }
    });
});

app.Run();
