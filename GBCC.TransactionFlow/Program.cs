using Common.Fabric.Messaging;
using GBCC.TransactionFlow.Services;
using OpenTelemetry.Trace;
using Common.Fabric;
using Common.Fabric.Security;
using Common.Fabric.Audit;

var builder = WebApplication.CreateBuilder(args);

// Add Common Fabric services
builder.Services.AddCommonFabric(builder.Configuration);

// Add gRPC
builder.Services.AddGrpc();
builder.Services.AddGrpcReflection();

// Add controllers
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


// Add HttpClient factory for Fabric Data API
builder.Services.AddHttpClient("FabricData", client =>
{
    var endpoint = builder.Configuration["FabricData:Endpoint"]
        ?? Environment.GetEnvironmentVariable("FABRIC_DATA_ENDPOINT")
        ?? "https://fabric-data.korenet.cloud/api/v1";
    client.BaseAddress = new Uri(endpoint);
    client.Timeout = TimeSpan.FromSeconds(30);
});

// Register GBCC Transaction Flow services - 7-Layer Pipeline
builder.Services.AddSingleton<IL1IngestionService, L1IngestionService>();
builder.Services.AddSingleton<IL2OrchestrationService, L2OrchestrationService>();
builder.Services.AddSingleton<IL3IntelligenceService, L3IntelligenceService>();
builder.Services.AddScoped<IL4ReconciliationService, L4ReconciliationService>();
builder.Services.AddSingleton<IL5LedgerAuthorityService, L5LedgerAuthorityService>();
builder.Services.AddSingleton<IL6AuditService, L6AuditService>();
builder.Services.AddScoped<IL7SovereignService, L7SovereignService>();
builder.Services.AddSingleton<IGbccAuthorityService, GbccAuthorityService>();
builder.Services.AddScoped<IGbccPipelineOrchestrator, GbccPipelineOrchestrator>();

// Add OpenTelemetry
builder.Services.AddOpenTelemetry()
    .WithTracing(tracing => tracing
        .AddAspNetCoreInstrumentation()
        .AddHttpClientInstrumentation()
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

// Configure middleware
if (app.Environment.IsDevelopment())
{
    app.UseSwagger();
    app.UseSwaggerUI();
}

app.UseRouting();
app.UseAuthentication();
app.UseAuthorization();

// Map gRPC services
app.MapGrpcService<GbccGrpcService>();
app.MapGrpcReflectionService();

// Map REST controllers
app.MapControllers();

// Health check endpoints
app.MapGet("/health", () => Results.Ok(new
{
    status = "healthy",
    service = "gbcc-transactionflow",
    version = "7.7.7",
    timestamp = DateTime.UtcNow,
    layers = new[] { "L1-Ingestion", "L2-Orchestration", "L3-Intelligence", "L4-Reconciliation", "L5-LedgerAuthority", "L6-Audit", "L7-Sovereign" }
}));

app.MapGet("/health/ready", () => Results.Ok(new
{
    status = "ready",
    service = "gbcc-transactionflow",
    timestamp = DateTime.UtcNow
}));

app.MapGet("/health/live", () => Results.Ok(new
{
    status = "live",
    service = "gbcc-transactionflow",
    timestamp = DateTime.UtcNow
}));

app.MapGet("/health/omniversal", () => Results.Ok(new
{
    status = "omniversal",
    service = "gbcc-transactionflow",
    version = "7.7.7",
    orchestrationLevel = "Military",
    category = "transaction-flow-monitor",
    layers = new
    {
        L1_Ingestion = "active",
        L2_Orchestration = "active",
        L3_Intelligence = "active",
        L4_Reconciliation = "active",
        L5_LedgerAuthority = "active",
        L6_Audit = "active",
        L7_Sovereign = "active"
    },
    gbccAuthority = new
    {
        enabled = true,
        monitoredBanks = new[] { "FNB", "ABSA", "CAPITEC", "DEUTSCHE", "ABNAMRO", "JPM", "CITI" },
        slaEnforcement = "active",
        decisions = "binding"
    },
    timestamp = DateTime.UtcNow
}));

app.Run();
