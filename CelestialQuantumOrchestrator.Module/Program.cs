using Common.Fabric;
using Common.Fabric.Auth;
using Common.Fabric.Banking;
using Common.Fabric.CBDC;
using Common.Fabric.Clients;
using Common.Fabric.Compliance;
using Common.Fabric.Messaging;
using Common.Fabric.Services;
using Common.Fabric.ULL;
using Common.Fabric.Validators;
using OpenTelemetry.Trace;
using Rails.Module.Services;

var builder = WebApplication.CreateBuilder(args);

// Brings in ICelestialQuantumOrchestrator and its full dependency graph
// (Rails, audit, KoreID, LICK, cross-module, celestial, omega).
builder.Services.AddCommonFabric(builder.Configuration);
builder.Services.AddKoreNetJwtAuthentication(builder.Configuration);

// CelestialLayerService (an orchestrator dependency) needs the ULL graph, which
// AddCommonFabric does not register. This mirrors ULLExtensions.AddUniversalLiquidityLedger
// minus its PerpetualAccountSyncWorker — this pod must not run a second account syncer.
builder.Services.AddScoped<IUniversalLiquidityLedgerService, UniversalLiquidityLedgerService>();
builder.Services.AddScoped<IGlobalBankingIntegrationService, GlobalBankingIntegrationService>();
builder.Services.AddScoped<IRegulatoryComplianceEngine, RegulatoryComplianceEngine>();
builder.Services.AddScoped<IBaselCalculationService, BaselCalculationService>();
builder.Services.AddScoped<IFatfValidationService, FatfValidationService>();
builder.Services.AddScoped<IOfacScreeningService, OfacScreeningService>();
builder.Services.AddScoped<IAzureGlobalValidatorNetwork, AzureGlobalValidatorNetwork>();
builder.Services.AddScoped<ICBDCIntegrationService, CBDCIntegrationService>();

// FabricGrpcClient takes its address as a ctor string, so it needs a factory registration.
// FABRIC_DATA_GRPC_ENDPOINT is set in-cluster as bare "host:port" (no scheme), but
// GrpcChannel.ForAddress requires one — prepend plaintext http:// when it's missing.
builder.Services.AddScoped<IFabricClient>(sp =>
{
    var raw = Environment.GetEnvironmentVariable("FABRIC_DATA_GRPC_ENDPOINT")
        ?? Environment.GetEnvironmentVariable("FABRIC_DATA_ENDPOINT")
        ?? "https://api.korenet.cloud";
    var address = raw.Contains("://", StringComparison.Ordinal) ? raw : $"http://{raw}";
    return new FabricGrpcClient(address, sp.GetService<ILogger<FabricGrpcClient>>());
});

builder.Services.AddScoped<IRailsService, RailsService>();
builder.Services.AddScoped<IElectronicSovereignCloudsService, ElectronicSovereignCloudsService>();

builder.Services.AddControllers();
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen(c =>
{
    var xmlFile = $"{System.Reflection.Assembly.GetExecutingAssembly().GetName().Name}.xml";
    var xmlPath = Path.Combine(AppContext.BaseDirectory, xmlFile);
    if (File.Exists(xmlPath))
    {
        c.IncludeXmlComments(xmlPath, includeControllerXmlComments: true);
    }
});

builder.Services.AddHttpClient("celestial-quantum-orchestrator");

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
});

builder.Services.AddKoreIdEnforcement(KoreIdEnforcementMode.Warn, requirePredecessor: true);
builder.Services.ValidateCommonFabricMessaging();

var app = builder.Build();

app.UseSwagger();
app.UseSwaggerUI();

// In-cluster callers use plain HTTP on :8080; HTTPS redirect breaks .NET HttpClient.
if (string.IsNullOrEmpty(Environment.GetEnvironmentVariable("KUBERNETES_SERVICE_HOST")))
    app.UseHttpsRedirection();

app.UseAuthentication();
app.UseAuthorization();
app.MapControllers();

static string CorrelationId(HttpContext ctx) =>
    ctx.Request.Headers["x-correlation-id"].FirstOrDefault() ?? Guid.NewGuid().ToString();

// Liveness. Both spellings so the k8s probe path can't drift from the app.
app.MapGet("/health", () => Results.Ok(new
{
    status = "healthy",
    module = "CelestialQuantumOrchestrator",
    version = "7.7.7"
}));
app.MapGet("/healthz", () => Results.Ok(new
{
    status = "healthy",
    module = "CelestialQuantumOrchestrator",
    version = "7.7.7"
}));

// Readiness proves the orchestrator resolves and the host can serve; it deliberately does
// NOT call GetEcosystemStatusAsync, because that fails closed on any unconfigured downstream
// and would hold the pod permanently unready. Downstream health is reported by
// /api/celestial/status and /api/celestial/health-aggregate instead.
static IResult Ready(ICelestialQuantumOrchestrator orchestrator, HttpContext ctx) =>
    Results.Ok(new
    {
        status = "ready",
        correlationId = CorrelationId(ctx),
        orchestrator = orchestrator.GetType().Name
    });

app.MapGet("/readyz", Ready);
app.MapGet("/health/ready", Ready);

// ---- Read surface (observability) ----
app.MapGet("/api/celestial/status", async (ICelestialQuantumOrchestrator o, HttpContext ctx, CancellationToken ct) =>
    Results.Ok(new { correlationId = CorrelationId(ctx), result = await o.GetEcosystemStatusAsync(ct) }));

app.MapGet("/api/celestial/registry", async (ICelestialQuantumOrchestrator o, HttpContext ctx, CancellationToken ct) =>
    Results.Ok(new { correlationId = CorrelationId(ctx), result = await o.GetServiceRegistryAsync(ct) }));

app.MapGet("/api/celestial/health-aggregate", async (ICelestialQuantumOrchestrator o, HttpContext ctx, CancellationToken ct) =>
    Results.Ok(new { correlationId = CorrelationId(ctx), result = await o.AggregateHealthAsync(ct) }));

// ---- State-changing surface (authenticated) ----
app.MapPost("/api/celestial/genesis/initialize", async (
    GenesisStateRequest request, ICelestialQuantumOrchestrator o, HttpContext ctx, CancellationToken ct) =>
    Results.Ok(new { correlationId = CorrelationId(ctx), result = await o.InitializeGenesisStateAsync(request, ct) }))
    .RequireAuthorization();

app.MapPost("/api/celestial/cross-integration", async (
    CrossIntegrationRequest request, ICelestialQuantumOrchestrator o, HttpContext ctx, CancellationToken ct) =>
    Results.Ok(new { correlationId = CorrelationId(ctx), result = await o.ExecuteCrossIntegrationAsync(request, ct) }))
    .RequireAuthorization();

app.MapPost("/api/celestial/state/transition", async (
    StateTransitionRequest request, ICelestialQuantumOrchestrator o, HttpContext ctx, CancellationToken ct) =>
    Results.Ok(new { correlationId = CorrelationId(ctx), result = await o.TransitionStateAsync(request, ct) }))
    .RequireAuthorization();

app.MapPost("/api/celestial/koreid/propagate", async (
    KoreIdPropagationRequest request, ICelestialQuantumOrchestrator o, HttpContext ctx, CancellationToken ct) =>
    Results.Ok(new
    {
        correlationId = CorrelationId(ctx),
        result = await o.PropagateKoreIdCorrelationAsync(request.KoreId, request.TargetServices, ct)
    }))
    .RequireAuthorization();

await app.RunAsync();

/// <summary>Body for the KoreID correlation-propagation endpoint.</summary>
public sealed class KoreIdPropagationRequest
{
    /// <summary>KoreID to propagate.</summary>
    public string KoreId { get; set; } = string.Empty;

    /// <summary>Services to propagate the correlation to.</summary>
    public List<string> TargetServices { get; set; } = new();
}
