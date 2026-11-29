using Common.Fabric.Messaging;
using KoreNet.PostGenesisVerification.Host;
using KoreNet.Activation;
using KoreNet.Activation.Services;
using Common.Fabric;
using Common.Fabric.Security;
using Common.Fabric.Audit;
using Common.Fabric.Genesis;
using KoreNet.Common.Persistence;
using Microsoft.EntityFrameworkCore;
using KoreNet.PreGenesisReadiness.Host;
using KoreNet.GenesisFinalization.Host;
using OpenTelemetry.Trace;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddCommonFabric(builder.Configuration);

builder.Services.AddGrpc();
builder.Services.AddGrpcReflection();

builder.Services.AddControllers();
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen(c =>
{
    c.SwaggerDoc("v1", new Microsoft.OpenApi.OpenApiInfo
    {
        Title = "KoreNet Activation API",
        Version = "7.7.7",
        Description = "Phase 2: Activation State Machine and Posting Enforcement API"
    });

    var xmlFile = $"{System.Reflection.Assembly.GetExecutingAssembly().GetName().Name}.xml";
    var xmlPath = Path.Combine(AppContext.BaseDirectory, xmlFile);
    if (File.Exists(xmlPath))
    {
        c.IncludeXmlComments(xmlPath, includeControllerXmlComments: true);
    }
});

builder.Services.AddScoped<KoreNet.Activation.Services.IActivationService, KoreNet.Activation.Services.ActivationService>();
builder.Services.AddSingleton<KoreNet.Activation.Services.IActivationEventPublisher, KoreNet.Activation.Services.ActivationEventPublisher>();

builder.Services.AddActivationServices(builder.Configuration);

// Activation persistence — fixes InvalidOperationException (HTTP 500) on every
// /api/Activation/* endpoint: Common.Fabric.Genesis repositories inject a bare
// DbContext that this host never registered. Register a posting_core-scoped
// context (the same store korenet-posting reads for its epoch gate) and alias
// it for every activated repository. Mirrors the Posting service fix.
var activationConnectionString = builder.Configuration.GetConnectionString("PostingDb")
    ?? builder.Configuration.GetConnectionString("GenesisDb")
    ?? builder.Configuration.GetConnectionString("DefaultConnection")
    ?? builder.Configuration.GetConnectionString("FabricSqlDb")
    ?? builder.Configuration["DATABASE_CONNECTION_STRING"]
    ?? builder.Configuration["KORENET_SQL_CONNECTION_STRING"]
    ?? throw new InvalidOperationException("A connection string named 'PostingDb', 'GenesisDb', 'DefaultConnection', 'FabricSqlDb', DATABASE_CONNECTION_STRING or KORENET_SQL_CONNECTION_STRING is required for the Activation service.");
builder.Services.AddDbContext<KoreNet.Activation.Data.ActivationDbContext>(options =>
{
    options.UseKoreDb(activationConnectionString, builder.Configuration, sqlserver: sqlOptions =>
    {
        sqlOptions.EnableRetryOnFailure(maxRetryCount: 5, maxRetryDelay: TimeSpan.FromSeconds(30), errorNumbersToAdd: null);
    });
});
// Common.Fabric.Genesis repositories inject a bare DbContext - resolve it to
// the activation context so every activated repository gets a working store.
builder.Services.AddScoped<Microsoft.EntityFrameworkCore.DbContext>(sp =>
    sp.GetRequiredService<KoreNet.Activation.Data.ActivationDbContext>());

// Pre-Genesis Readiness Assessment
builder.Services.AddPreGenesisReadiness(builder.Configuration);
// Genesis Global Finalization
builder.Services.AddGenesisFinalization(builder.Configuration);
// Post-Genesis Verification
builder.Services.AddPostGenesisVerification(builder.Configuration);

builder.Services.AddHealthChecks()
    .AddCheck("activation-service", () =>
    {
        return Microsoft.Extensions.Diagnostics.HealthChecks.HealthCheckResult.Healthy("Activation service is running");
    });

builder.WebHost.ConfigureKestrel(options =>
{
    options.ListenAnyIP(8080, listenOptions =>
    {
        listenOptions.Protocols = Microsoft.AspNetCore.Server.Kestrel.Core.HttpProtocols.Http1AndHttp2;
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

app.UseSwagger();
app.UseSwaggerUI(c =>
{
    c.SwaggerEndpoint("/swagger/v1/swagger.json", "KoreNet Activation API v7.7.7");
    c.RoutePrefix = "swagger";
});

app.UseRouting();
app.UseAuthentication();
app.UseAuthorization();

app.MapControllers();
app.MapGrpcReflectionService();
app.MapHealthChecks("/health");
app.MapHealthChecks("/healthz");

app.MapGet("/", (HttpContext ctx) =>
{
    var wantsJson = ctx.Request.Query.ContainsKey("format")
        && string.Equals(ctx.Request.Query["format"], "json", StringComparison.OrdinalIgnoreCase);
    if (!wantsJson)
    {
        var accept = ctx.Request.Headers.Accept.ToString();
        wantsJson = accept.Contains("application/json", StringComparison.OrdinalIgnoreCase)
            && !accept.Contains("text/html", StringComparison.OrdinalIgnoreCase);
    }

    if (wantsJson)
    {
        return Results.Json(new
        {
            service = "KoreNet.Activation",
            version = "7.7.7",
            phase = "Phase 2 - Activation + Posting Engine",
            status = "operational",
            endpoints = new[]
            {
                "POST /api/activation/start",
                "POST /api/activation/complete",
                "GET /api/activation/status/{epochId}",
                "GET /api/activation/history/{epochId}",
                "GET /api/activation/posting-allowed/{epochId}",
                "POST /api/activation/suspend",
                "POST /api/activation/resume",
                "POST /api/activation/deactivate"
            }
        });
    }

    return Results.Content(ActivationPortalHtml.Page, "text/html; charset=utf-8");
});

Console.WriteLine("===========================================");
Console.WriteLine("  KoreNet Activation Module v7.7.7");
Console.WriteLine("  Phase 2: Activation + Posting Engine");
Console.WriteLine("===========================================");
Console.WriteLine("  HTTP/REST: http://0.0.0.0:8080");
Console.WriteLine("  gRPC:      http://0.0.0.0:50051");
Console.WriteLine("  Health:    http://0.0.0.0:8080/health");
Console.WriteLine("===========================================");

app.Run();
