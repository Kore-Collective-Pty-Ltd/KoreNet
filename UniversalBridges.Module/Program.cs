using Common.Fabric;
using Common.Fabric.Audit;
using Microsoft.AspNetCore.Authentication.JwtBearer;
using KoreBridge.Module.Services;
using UniversalBridges.Module.Services;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddControllers();
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddHttpClient();
builder.Services
    .AddAuthentication(JwtBearerDefaults.AuthenticationScheme)
    .AddJwtBearer(options =>
    {
        options.Authority = builder.Configuration["Authentication:Authority"] ?? "https://auth.korenet.cloud";
        options.Audience = builder.Configuration["Authentication:Audience"] ?? "korenet-fleet";
        options.RequireHttpsMetadata = true;
        options.MapInboundClaims = false;
    });
builder.Services.AddAuthorization();

builder.Services.AddCommonFabric(builder.Configuration);
builder.Services.ValidateCommonFabricMessaging();
builder.Services.AddScoped<IKoreBridgeService, KoreBridgeService>();
builder.Services.AddScoped<IUniversalBridgeTopologyService, UniversalBridgeTopologyService>();
builder.Services.AddSingleton<UniversalNodeFanoutState>();
builder.Services.AddSingleton<MainnetCatalogState>();
builder.Services.AddHostedService<UniversalNodeHeartbeatService>();
builder.Services.AddHostedService<MainnetCatalogMonitorService>();

var app = builder.Build();

app.UseAuthentication();
app.UseAuthorization();
app.MapControllers();

app.MapGet("/health", () => Results.Ok(new
{
    status = "healthy",
    evidence_basis = "this process is running and its HTTP listener produced this response; readiness is reported separately by /readyz",
    service = "universal-bridges",
    timestamp = DateTimeOffset.UtcNow
})).AllowAnonymous();

// Readiness depends on the workflow hand-off target, without which no route can be executed.
app.MapGet("/readyz", async (
    IHttpClientFactory httpClientFactory,
    UniversalNodeFanoutState fanoutState,
    MainnetCatalogState mainnetState,
    CancellationToken cancellationToken) =>
{
    var workflowEndpoint = Environment.GetEnvironmentVariable("WORKFLOW_ENGINE_ENDPOINT");
    var dataPath = Environment.GetEnvironmentVariable("UNIVERSAL_DATA_PATH");
    var cataloguePath = Environment.GetEnvironmentVariable("MAINNET_CATALOG_PATH");
    var koreId = Environment.GetEnvironmentVariable("NODE_KOREID");
    var nodeRole = Environment.GetEnvironmentVariable("NODE_ROLE");
    var supersonicEnabled = Environment.GetEnvironmentVariable("SUPERSONIC_ENABLED");
    var supersonicProfile = Environment.GetEnvironmentVariable("SUPERSONIC_PROFILE");
    var expectedSupersonicProfile = nodeRole switch
    {
        "universal-core" => "CORE_ARCHIVE",
        "universal-node" => "RPC_FINALITY",
        "universal-validator" => "ATTESTATION",
        _ => null
    };
    var missing = new List<string>();
    if (string.IsNullOrWhiteSpace(workflowEndpoint)) missing.Add("WORKFLOW_ENGINE_ENDPOINT");
    if (string.IsNullOrWhiteSpace(koreId)) missing.Add("NODE_KOREID");
    if (string.IsNullOrWhiteSpace(dataPath) || !Directory.Exists(dataPath)) missing.Add("UNIVERSAL_DATA_PATH");
    if (string.IsNullOrWhiteSpace(cataloguePath) || !File.Exists(cataloguePath)) missing.Add("MAINNET_CATALOG_PATH");
    if (expectedSupersonicProfile is null) missing.Add("NODE_ROLE");
    if (!string.Equals(supersonicEnabled, "true", StringComparison.OrdinalIgnoreCase)) missing.Add("SUPERSONIC_ENABLED");
    if (!string.Equals(supersonicProfile, expectedSupersonicProfile, StringComparison.Ordinal)) missing.Add("SUPERSONIC_PROFILE");
    if (!int.TryParse(Environment.GetEnvironmentVariable("SUPERSONIC_PARALLELISM"), out var supersonicParallelism)
        || supersonicParallelism < 1) missing.Add("SUPERSONIC_PARALLELISM");
    if (!int.TryParse(Environment.GetEnvironmentVariable("SUPERSONIC_CACHE_MIB"), out var supersonicCacheMiB)
        || supersonicCacheMiB < 512) missing.Add("SUPERSONIC_CACHE_MIB");

    if (missing.Count > 0)
    {
        return Results.Json(new
        {
            status = "not-ready",
            reason = "Required runtime bindings are unavailable",
            missing
        }, statusCode: StatusCodes.Status503ServiceUnavailable);
    }

    if (!fanoutState.IsCurrent(TimeSpan.FromMinutes(2)))
    {
        return Results.Json(new
        {
            status = "not-ready",
            reason = "Service Bus/Event Hub and Event Grid fan-out has not completed successfully",
            fanoutState.ServiceBusAndEventHubPublishedAt,
            fanoutState.EventGridPublishedAt
        }, statusCode: StatusCodes.Status503ServiceUnavailable);
    }

    if (!mainnetState.IsCurrent(TimeSpan.FromMinutes(10)))
    {
        return Results.Json(new
        {
            status = "not-ready",
            reason = "Mainnet catalogue transport validation is incomplete or stale",
            mainnetState.Declared,
            mainnetState.Reachable,
            mainnetState.Blocked,
            mainnetState.CheckedAt
        }, statusCode: StatusCodes.Status503ServiceUnavailable);
    }

    var dependencyEndpoints = (Environment.GetEnvironmentVariable("DEPENDENCY_HEALTH_ENDPOINTS") ?? "")
        .Split(',', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries);
    var failedDependencies = new List<string>();
    var client = httpClientFactory.CreateClient();
    client.Timeout = TimeSpan.FromSeconds(5);
    foreach (var endpoint in dependencyEndpoints)
    {
        try
        {
            using var response = await client.GetAsync(endpoint, cancellationToken);
            if (!response.IsSuccessStatusCode) failedDependencies.Add(endpoint);
        }
        catch (Exception)
        {
            failedDependencies.Add(endpoint);
        }
    }

    return failedDependencies.Count == 0
        ? Results.Ok(new
        {
            status = "ready",
            evidence_basis = "required runtime bindings present, Service Bus/Event Hub and Event Grid fan-out current, mainnet catalogue transport validated, and every declared dependency health endpoint returned success",
            service = "universal-bridges",
            dependencies = dependencyEndpoints.Length,
            supersonic = new { enabled = true, profile = supersonicProfile, parallelism = supersonicParallelism, cacheMiB = supersonicCacheMiB }
        })
        : Results.Json(new { status = "not-ready", reason = "Dependency health check failed", failedDependencies },
            statusCode: StatusCodes.Status503ServiceUnavailable);
}).AllowAnonymous();

app.Run();
