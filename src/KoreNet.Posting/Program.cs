using Common.Fabric.Messaging;
using KoreNet.PostGenesisVerification.Host;
using KoreNet.Posting.Services;
using Common.Fabric;
using Common.Fabric.Genesis.Persistence;
using Microsoft.EntityFrameworkCore;
using Common.Fabric.Security;
using Common.Fabric.Audit;
using Common.Fabric.Genesis;
using Common.Fabric.Genesis.Activation;
using KoreNet.Common.Persistence;
using KoreNet.PreGenesisReadiness.Host;
using KoreNet.GenesisFinalization.Host;
using OpenTelemetry.Resources;
using OpenTelemetry.Trace;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddCommonFabric(builder.Configuration);

builder.Services.AddApplicationInsightsTelemetry();
builder.Services.AddOpenTelemetry()
    .ConfigureResource(resource => resource
        .AddService("korenet-posting", serviceVersion: "7.7.7"))
    .WithTracing(tracing => tracing
        .AddSource("KoreNet.Posting")
        .AddAspNetCoreInstrumentation());

builder.Services.AddGrpc();
builder.Services.AddGrpcReflection();

builder.Services.AddControllers();
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen(c =>
{
    c.SwaggerDoc("v1", new Microsoft.OpenApi.OpenApiInfo
    {
        Title = "KoreNet Posting API",
        Version = "7.7.7",
        Description = "Phase 2: Posting Engine - Debit/Credit Admissibility and Balance Reconciliation"
    });

    // Include XML documentation comments for Swagger
    var xmlFile = $"{System.Reflection.Assembly.GetExecutingAssembly().GetName().Name}.xml";
    var xmlPath = Path.Combine(AppContext.BaseDirectory, xmlFile);
    if (File.Exists(xmlPath))
    {
        c.IncludeXmlComments(xmlPath, includeControllerXmlComments: true);
    }
});

builder.Services.AddScoped<IPostingEngine, PostingEngine>();
builder.Services.AddSingleton<IPostingEventPublisher, PostingEventPublisher>();

// PostingEngine -> IActivationRepository / IVaultPostingRepository
// (Common.Fabric.Genesis) resolve a base DbContext; back it with the Genesis
// activation context (activation_records / vault_postings / vault_balance_snapshots)
var genesisDbCs = builder.Configuration.GetConnectionString("GenesisDb")
    ?? builder.Configuration.GetConnectionString("DefaultConnection")
    ?? builder.Configuration.GetConnectionString("FabricSqlDb")
    ?? throw new InvalidOperationException("[DB-CONNECTION] GenesisDb/DefaultConnection/FabricSqlDb connection string required for posting persistence");
builder.Services.AddDbContext<GenesisActivationDbContext>(o => o.UseSqlServer(genesisDbCs,
    sql => sql.MigrationsHistoryTable("__EFMigrationsHistory", "posting_core")));
builder.Services.AddScoped<Microsoft.EntityFrameworkCore.DbContext>(sp =>
    sp.GetRequiredService<GenesisActivationDbContext>());

builder.Services.AddActivationServices(builder.Configuration);

// Posting persistence — fixes InvalidOperationException (HTTP 500) on every
// /api/posting/* endpoint: Common.Fabric.Genesis repositories inject a bare
// DbContext that no host registers, and vault_postings/vault_balance_snapshots
// were unmapped in every context. Register a dedicated context and override
// IVaultPostingRepository with the SqlServer-backed implementation.
var postingConnectionString = builder.Configuration.GetConnectionString("PostingDb")
    ?? builder.Configuration.GetConnectionString("GenesisDb")
    ?? builder.Configuration.GetConnectionString("DefaultConnection")
    ?? builder.Configuration.GetConnectionString("FabricSqlDb")
    ?? builder.Configuration["DATABASE_CONNECTION_STRING"]
    ?? throw new InvalidOperationException("A connection string named 'PostingDb', 'GenesisDb', 'DefaultConnection', 'FabricSqlDb', or DATABASE_CONNECTION_STRING is required for the Posting service.");
builder.Services.AddDbContext<KoreNet.Posting.Data.PostingDbContext>(options =>
{
    options.UseKoreDb(postingConnectionString, builder.Configuration, sqlserver: sqlOptions =>
    {
        sqlOptions.MigrationsHistoryTable("__EFMigrationsHistory", "posting_core");
        sqlOptions.EnableRetryOnFailure(maxRetryCount: 5, maxRetryDelay: TimeSpan.FromSeconds(30), errorNumbersToAdd: null);
    });
});
builder.Services.AddScoped<IVaultPostingRepository, KoreNet.Posting.Services.PostingVaultRepository>();
// Common.Fabric.Genesis repositories inject a bare DbContext - resolve it to
// the posting context so every activated repository gets a working store.
builder.Services.AddScoped<Microsoft.EntityFrameworkCore.DbContext>(sp =>
    sp.GetRequiredService<KoreNet.Posting.Data.PostingDbContext>());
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
    builder.Services.AddHostedService<KoreNet.Persistence.SqlServer.DbMigratorHostedService<KoreNet.Posting.Data.PostingDbContext>>();
}

// Pre-Genesis Readiness Assessment
builder.Services.AddPreGenesisReadiness(builder.Configuration);
// Genesis Global Finalization
builder.Services.AddGenesisFinalization(builder.Configuration);
// Post-Genesis Verification
builder.Services.AddPostGenesisVerification(builder.Configuration);

builder.Services.AddHealthChecks()
    .AddCheck("posting-engine", () =>
    {
        return Microsoft.Extensions.Diagnostics.HealthChecks.HealthCheckResult.Healthy("Posting engine is running");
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

if (startupMigrationsEnabled)
{
    try
    {
        await Common.Fabric.Genesis.Persistence.GenesisSchemaBootstrapper
            .EnsureSchemaAsync(app.Services, app.Logger);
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
    app.UseSwaggerUI(c =>
    {
        c.SwaggerEndpoint("/swagger/v1/swagger.json", "KoreNet Posting API v7.7.7");
    });
}

app.UseRouting();
app.UseAuthentication();
app.UseAuthorization();

app.MapControllers();
app.MapGrpcReflectionService();
app.MapHealthChecks("/health");
app.MapHealthChecks("/healthz");

app.MapGet("/", () => Results.Json(new
{
    service = "KoreNet.Posting",
    version = "7.7.7",
    phase = "Phase 2 - Posting Engine",
    status = "operational",
    supportedCurrencies = new[] { "EUR", "USD", "ZAR", "CAD", "USDT", "USDC", "BTC", "ETH", "BNB", "SOL" },
    endpoints = new[]
    {
        "POST /api/posting/apply",
        "POST /api/posting/check-admissibility",
        "GET /api/posting/balance/{vaultId}/{epochId}",
        "POST /api/posting/reconcile",
        "GET /api/posting/history",
        "GET /api/posting/{postingId}",
        "GET /api/posting/verify-chain/{vaultId}/{epochId}"
    }
}));

Console.WriteLine("===========================================");
Console.WriteLine("  KoreNet Posting Module v7.7.7");
Console.WriteLine("  Phase 2: Posting Engine");
Console.WriteLine("===========================================");
Console.WriteLine("  HTTP/REST: http://0.0.0.0:8080");
Console.WriteLine("  gRPC:      http://0.0.0.0:50051");
Console.WriteLine("  Health:    http://0.0.0.0:8080/health");
Console.WriteLine("===========================================");
Console.WriteLine("  Supported Currencies:");
Console.WriteLine("  EUR, USD, ZAR, CAD, USDT, USDC, BTC, ETH, BNB, SOL");
Console.WriteLine("===========================================");

app.Run();
