using ALIE.Module.Hubs;
using ALIE.Module.Services;
using ALIE.Module.Data;
using Common.Fabric.Messaging;
using Common.Fabric;
using Common.Fabric.Security;
using Common.Fabric.Audit;
using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;
using OpenTelemetry.Trace;
using KoreNet.Common.Persistence;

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

// ALIE persistence (PostgreSQL via EF Core) — durable replacement for the former
// in-memory ConcurrentDictionary stores (signals, strategies, decisions, actions,
// reports, subscriptions). A DbContext *factory* is used so the singleton-scoped
// intelligence services (telemetry/strategy/intervention) can create short-lived
// contexts without a captive-dependency lifetime mismatch.
var alieConnectionString = builder.Configuration.GetConnectionString("ALIEDb")
    ?? Environment.GetEnvironmentVariable("ALIE_DB_CONNECTION_STRING")
    ?? Environment.GetEnvironmentVariable("POSTGRES_CONNECTION_STRING")
    ?? $"Host={Environment.GetEnvironmentVariable("POSTGRES_HOST") ?? "korenetprog.postgres.database.azure.com"};Database=korenet_alie;Username={Environment.GetEnvironmentVariable("POSTGRES_USER") ?? "bryanadmin"};Password={Environment.GetEnvironmentVariable("POSTGRES_PASSWORD") ?? ""};SSL Mode=Require;Trust Server Certificate=true";
builder.Services.AddDbContextFactory<AlieDbContext>(options =>
    options.UseKoreDb(alieConnectionString, builder.Configuration, npgsql: npgsqlOptions =>
        npgsqlOptions.MigrationsHistoryTable("__EFMigrationsHistory", "alie"), sqlserver: npgsqlOptions =>
        npgsqlOptions.MigrationsHistoryTable("__EFMigrationsHistory", "alie")));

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

// Ensure the alie schema exists on startup (mirrors the GSSC/Escrow/FX module pattern).
using (var scope = app.Services.CreateScope())
{
    var dbFactory = scope.ServiceProvider.GetRequiredService<IDbContextFactory<AlieDbContext>>();
    await using var db = await dbFactory.CreateDbContextAsync();
    await db.Database.EnsureCreatedAsync();
    // EnsureCreated is a no-op once the database exists, so the objectives table
    // added after the initial schema is created here idempotently.
    await db.Database.ExecuteSqlRawAsync(
        """
        CREATE SCHEMA IF NOT EXISTS alie;
        CREATE TABLE IF NOT EXISTS alie.objectives (
            "ObjectiveId" text PRIMARY KEY,
            "Entity" text NOT NULL DEFAULT '',
            "Currency" text NOT NULL DEFAULT '',
            "IsActive" boolean NOT NULL DEFAULT FALSE,
            "RegisteredAt" timestamp with time zone NOT NULL,
            "UpdatedAt" timestamp with time zone NOT NULL,
            "IdempotencyKey" text NOT NULL DEFAULT '',
            "Document" text NOT NULL DEFAULT ''
        );
        CREATE INDEX IF NOT EXISTS "IX_objectives_IsActive" ON alie.objectives ("IsActive");
        CREATE INDEX IF NOT EXISTS "IX_objectives_Entity" ON alie.objectives ("Entity");
        CREATE INDEX IF NOT EXISTS "IX_objectives_Currency" ON alie.objectives ("Currency");
        """);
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
app.MapGet("/health/ready", async (IDbContextFactory<AlieDbContext> dbFactory) =>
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
