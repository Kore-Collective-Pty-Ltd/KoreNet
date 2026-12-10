using Common.Fabric.Messaging;
using Microsoft.AspNetCore.Authentication.JwtBearer;
using Microsoft.IdentityModel.Tokens;
using Microsoft.EntityFrameworkCore;
using Fabric.Data;
using Escrow.Module.Services;
using Common.Fabric;
using Common.Fabric.Audit;
using Common.Fabric.Clients;
using Common.Fabric.Logging;
using Common.Fabric.Auth;

using Common.Fabric.Security;
var builder = WebApplication.CreateBuilder(args);

// Wire this module to the KoreNet mesh (canonical IMessageBus + Event Hub fan-out)
// so it participates in the control-plane event bus and never reaches other modules
// directly — inter-module comms go via Fabric/mesh only.
builder.Services.AddCommonFabric(builder.Configuration);

// Add services
builder.Services.AddControllers();
builder.Services.AddGrpc();
builder.Services.AddGrpcReflection();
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

builder.Services.AddHttpClient();

// JWT Authentication with centralized HMAC validation
builder.Services.Configure<JwtValidationOptions>(builder.Configuration.GetSection("JwtValidation"));
builder.Services.AddAuthentication(JwtBearerDefaults.AuthenticationScheme)
    .AddJwtBearer(options =>
    {
        var jwtSection = builder.Configuration.GetSection("JwtValidation");
        var jwtOpts = jwtSection.Get<JwtValidationOptions>() ?? new JwtValidationOptions();
        options.RequireHttpsMetadata = false;
        options.SaveToken = true;
        options.TokenValidationParameters = JwtValidationOptions.CreateTokenValidationParameters(jwtOpts);
    });

// Military-Grade Security
builder.Services.AddSingleton<Common.Fabric.Security.IMilitaryGradeSecurity, Common.Fabric.Security.MilitaryGradeSecurity>();
builder.Services.AddSingleton<Common.Fabric.Security.IIntrusionDetectionSystem, Common.Fabric.Security.IntrusionDetectionSystem>();
builder.Services.AddSingleton<ILickSigner, LickSigner>();

builder.Services.AddSingleton<IAuditTrail, Common.Fabric.Audit.AuditTrail>();

// SqlAuditPersistence throws without ConnectionStrings:FabricDb, so register it only
// when configured; AuditTrail falls back to logging when no persistence is present.
if (!string.IsNullOrWhiteSpace(builder.Configuration.GetConnectionString("FabricDb")))
{
    builder.Services.AddSingleton<Common.Fabric.Audit.IAuditPersistence,
                                  Common.Fabric.Audit.SqlAuditPersistence>();
}
builder.Services.AddSingleton<IStructuredLogger, Common.Fabric.Logging.StructuredLogger>();

// Escrow persistence — all data access via the Fabric data layer (SQL Server).
builder.Services.AddFabricData(builder.Configuration);

builder.Services.AddScoped<IEscrowService, EscrowService>();

// Register IFabricClient — gRPC client to Fabric.Data. The escrow money-movement path
// (release) routes its ledger credit + anchor through Fabric so the module never talks
// directly to other microservices (isolation via Fabric/mesh only).
builder.Services.AddScoped<IFabricClient>(provider =>
{
    var grpcEndpoint = builder.Configuration["GrpcServices:FabricData"]
        ?? Environment.GetEnvironmentVariable("FABRIC_GRPC_ENDPOINT")
        ?? "http://fabric-grpc.korenet-prod.svc.cluster.local:50051";
    return new FabricGrpcClient(grpcEndpoint);
});

builder.Services.AddScoped<IEnhancedEscrowOrchestrationService, EnhancedEscrowOrchestrationService>();
builder.Services.AddScoped<IKoreIDIntegration, KoreIDIntegrationService>();
builder.Services.AddScoped<IKorePulseIntegration, KorePulseIntegrationService>();
builder.Services.AddScoped<IKoreRouterIntegration, KoreRouterIntegrationService>();
builder.Services.AddScoped<INvidiaAIFoundryIntegration, NvidiaAIFoundryIntegrationService>();
builder.Services.AddScoped<IKoreAIIntegration, KoreAIIntegrationService>();
builder.Services.AddScoped<ISymbolicAIIntegration, SymbolicAIIntegrationService>();
builder.Services.AddScoped<IUniversalModuleOrchestrator, UniversalModuleOrchestratorService>();
builder.Services.AddScoped<IPersonaManager, PersonaManagerService>();
builder.Services.AddScoped<ISmartContractOrchestrator, SmartContractOrchestratorService>();

builder.Services.AddHttpClient("KoreID", client =>
{
    client.BaseAddress = new Uri(builder.Configuration["KoreID:BaseUrl"] ?? "https://koreid.korenet.cloud");
    client.Timeout = TimeSpan.FromSeconds(30);
});

builder.Services.AddHttpClient("KorePulse", client =>
{
    client.BaseAddress = new Uri(builder.Configuration["KorePulse:BaseUrl"] ?? "https://pulse.korenet.cloud");
    client.Timeout = TimeSpan.FromSeconds(30);
});

builder.Services.AddHttpClient("KoreRouter", client =>
{
    client.BaseAddress = new Uri(builder.Configuration["KoreRouter:BaseUrl"] ?? "https://router.korenet.cloud");
    client.Timeout = TimeSpan.FromSeconds(30);
});

builder.Services.AddHttpClient("NvidiaAIFoundry", client =>
{
    client.BaseAddress = new Uri(builder.Configuration["NvidiaAI:BaseUrl"] ?? "https://ai.nvidia.com");
    client.Timeout = TimeSpan.FromSeconds(60);
});

builder.Services.AddHttpClient("KoreAI", client =>
{
    client.BaseAddress = new Uri(builder.Configuration["KoreAI:BaseUrl"] ?? "https://ai.korenet.cloud");
    client.Timeout = TimeSpan.FromSeconds(45);
});

builder.Services.AddHttpClient("UniversalOrchestrator", client =>
{
    client.BaseAddress = new Uri(builder.Configuration["UniversalOrchestrator:BaseUrl"] ?? "https://orchestrator.korenet.cloud");
    client.Timeout = TimeSpan.FromSeconds(60);
});

builder.Services.AddHttpClient("SmartContract", client =>
{
    client.BaseAddress = new Uri(builder.Configuration["SmartContract:BaseUrl"] ?? "https://contracts.korenet.cloud");
    client.Timeout = TimeSpan.FromSeconds(45);
});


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

// Fail fast if the canonical mesh IMessageBus wiring got shadowed by a later registration.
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

// Swagger enabled in all environments for API documentation
app.UseSwagger();
app.UseSwaggerUI();

app.UseMiddleware<Common.Fabric.Security.ZeroTrustMiddleware>();

app.UseAuthentication();
app.UseAuthorization();
app.MapControllers();
app.MapGrpcReflectionService();
app.MapGrpcService<EscrowGrpcService>();

// Liveness: process is up.
app.MapGet("/health", () => Results.Ok(new { status = "healthy", module = "Escrow", version = "7.7.7" }));
app.MapGet("/health/live", () => Results.Ok(new { status = "live", module = "Escrow", version = "7.7.7" }));
// Readiness: truthful — only ready when the durable SQL Server store is reachable.
app.MapGet("/health/ready", async (Fabric.Data.Data.FabricDbContext db) =>
{
    var dbOk = await db.Database.CanConnectAsync();
    return dbOk
        ? Results.Ok(new { status = "ready", module = "Escrow", version = "7.7.7", database = "connected" })
        : Results.Json(new { status = "not-ready", module = "Escrow", version = "7.7.7", database = "unreachable" }, statusCode: 503);
});

app.Run();
