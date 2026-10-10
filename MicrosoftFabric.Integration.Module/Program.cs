using Azure.Core;
using Azure.Identity;
using MicrosoftFabric.Integration.Module.Hubs;
using MicrosoftFabric.Integration.Module.Services;
using OpenTelemetry.Trace;
using Common.Fabric.Messaging;
using Common.Fabric;
using KoreNet.Messaging.Extensions;
using Microsoft.Extensions.Options;

using Common.Fabric.Security;
using Common.Fabric.Audit;
using Microsoft.AspNetCore.Mvc;
var builder = WebApplication.CreateBuilder(args);

// Add Common Fabric services
builder.Services.AddCommonFabric(builder.Configuration);
builder.Services.AddKoreNetMessaging(builder.Configuration);
builder.Services.AddSingleton<IMilitaryGradeSecurity, MilitaryGradeSecurity>();
builder.Services.AddSingleton<IIntrusionDetectionSystem, IntrusionDetectionSystem>();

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


// Add module services
builder.Services.AddOptions<MicrosoftFabricOptions>()
    .Bind(builder.Configuration.GetSection(MicrosoftFabricOptions.SectionName))
    .ValidateDataAnnotations()
    .Validate(
        options => Guid.TryParse(options.WorkspaceId, out _)
            && Guid.TryParse(options.CapacityId, out _)
            && Guid.TryParse(options.LakehouseId, out _)
            && Guid.TryParse(options.SqlEndpointId, out _),
        "MicrosoftFabric workspace, capacity, Lakehouse, and SQL endpoint IDs must be valid GUIDs")
    .ValidateOnStart();
builder.Services.AddOptions<MicrosoftFabricLedgerOptions>()
    .Bind(builder.Configuration.GetSection(MicrosoftFabricLedgerOptions.SectionName))
    .ValidateDataAnnotations()
    .Validate(
        options => MicrosoftFabricLedgerOptions.IsValidConnectionString(options.ConnectionString),
        "MicrosoftFabricLedger must target the authoritative ledger store (Azure SQL; legacy Azure PostgreSQL database korenet_fabric)")
    .ValidateOnStart();
builder.Services.AddSingleton<TokenCredential>(_ => new DefaultAzureCredential());
builder.Services.AddHttpClient("MicrosoftFabric", (services, client) =>
{
    var options = services.GetRequiredService<IOptions<MicrosoftFabricOptions>>().Value;
    client.BaseAddress = new Uri(options.ApiBaseUrl, UriKind.Absolute);
    client.Timeout = TimeSpan.FromSeconds(30);
});
builder.Services.AddScoped<IMicrosoftFabricApiClient, MicrosoftFabricApiClient>();
builder.Services.AddScoped<IMicrosoftFabricIntegrationService, MicrosoftFabricIntegrationService>();
builder.Services.AddScoped<IFabricLedgerConnectionFactory, FabricLedgerConnectionFactory>();
builder.Services.AddScoped<IFabricLedgerReader, FabricLedgerReader>();
builder.Services.AddScoped<IMicrosoftFabricLedgerService, MicrosoftFabricLedgerService>();
builder.Services.AddSignalR();
builder.Services.AddSingleton<IFabricNotificationPublisher, FabricNotificationPublisher>();
builder.Services.Configure<IntegrationDependencyOptions>(
    builder.Configuration.GetSection("IntegrationDependencies"));
builder.Services.AddHttpClient("IntegrationDiagnostics", client =>
{
    client.Timeout = TimeSpan.FromSeconds(5);
});
builder.Services.AddScoped<IIntegrationDiagnosticsService, IntegrationDiagnosticsService>();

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

// Configure HTTP pipeline
// Swagger enabled in all environments for API documentation
app.UseSwagger();
app.UseSwaggerUI();

app.UseRouting();
app.UseMiddleware<ZeroTrustMiddleware>();
app.UseAuthorization();
app.MapControllers();
app.MapGrpcReflectionService();
app.MapGrpcService<MicrosoftFabricIntegrationGrpcService>();

app.MapGet("/health/live", () => Results.Ok(new
{
    status = "live",
    service = "MicrosoftFabric.Integration.Module",
    timestampUtc = DateTime.UtcNow
})).AllowAnonymous();

app.MapGet("/health", async ([FromServices] IMicrosoftFabricIntegrationService service) =>
{
    var health = await service.GetHealthAsync();
    return health.IsHealthy
        ? Results.Ok(health)
        : Results.Json(health, statusCode: StatusCodes.Status503ServiceUnavailable);
}).AllowAnonymous();

app.MapGet("/health/ready", async ([FromServices] IMicrosoftFabricIntegrationService service) =>
{
    var health = await service.GetHealthAsync();
    return health.IsHealthy
        ? Results.Ok(health)
        : Results.Json(health, statusCode: StatusCodes.Status503ServiceUnavailable);
}).AllowAnonymous();

app.MapGet("/health/ledger", async (
    [FromServices] IMicrosoftFabricLedgerService ledgerService,
    [FromServices] IFabricNotificationPublisher notificationPublisher,
    CancellationToken cancellationToken) =>
{
    var result = await ledgerService.VerifyLedgerAsync(cancellationToken);
    await notificationPublisher.PublishLedgerVerifiedAsync(
        new LedgerVerifiedNotification(
            result.Verified,
            result.EntryCount,
            result.AccountCount,
            result.CurrencyMismatchCount,
            result.LatestBalanceMismatchCount,
            result.LastEntryUtc,
            result.VerifiedAtUtc,
            result.ErrorMessage),
        cancellationToken);
    return result.Verified
        ? Results.Ok(result)
        : Results.Json(result, statusCode: StatusCodes.Status503ServiceUnavailable);
}).AllowAnonymous();

app.MapHub<FabricNotificationHub>("/hubs/fabric-notifications");

app.MapPost("/api/v1/fabric/operations", async (
    [FromBody] ServiceRequest request,
    [FromServices] IMicrosoftFabricIntegrationService service,
    CancellationToken cancellationToken) =>
{
    var result = await service.ProcessAsync(request, cancellationToken);
    return result.Success ? Results.Ok(result) : Results.BadRequest(result);
});

app.MapGet("/api/v1/fabric/workspace", async (
    [FromServices] IMicrosoftFabricIntegrationService service,
    CancellationToken cancellationToken) =>
{
    var result = await service.ProcessAsync(
        new ServiceRequest("workspace.get", new Dictionary<string, object>()),
        cancellationToken);
    return result.Success ? Results.Ok(result) : Results.Json(result, statusCode: 503);
});

app.MapGet("/api/v1/fabric/items", async (
    string? type,
    [FromServices] IMicrosoftFabricIntegrationService service,
    CancellationToken cancellationToken) =>
{
    var parameters = string.IsNullOrWhiteSpace(type)
        ? new Dictionary<string, object>()
        : new Dictionary<string, object> { ["type"] = type };
    var result = await service.ProcessAsync(new ServiceRequest("items.list", parameters), cancellationToken);
    return result.Success ? Results.Ok(result) : Results.Json(result, statusCode: 503);
});

app.MapGet("/api/v1/fabric/items/{itemId:guid}", async (
    Guid itemId,
    [FromServices] IMicrosoftFabricIntegrationService service,
    CancellationToken cancellationToken) =>
{
    var result = await service.ProcessAsync(
        new ServiceRequest("item.get", new Dictionary<string, object> { ["itemId"] = itemId }),
        cancellationToken);
    return result.Success ? Results.Ok(result) : Results.Json(result, statusCode: 503);
});

app.MapGet("/api/v1/fabric/items/{itemId:guid}/jobs", async (
    Guid itemId,
    [FromServices] IMicrosoftFabricIntegrationService service,
    CancellationToken cancellationToken) =>
{
    var result = await service.ProcessAsync(
        new ServiceRequest("jobs.list", new Dictionary<string, object> { ["itemId"] = itemId }),
        cancellationToken);
    return result.Success ? Results.Ok(result) : Results.Json(result, statusCode: 503);
});

foreach (var route in new[] { "omniversal", "quantum", "grandmaster", "dlt", "payments" })
{
    app.MapGet($"/health/{route}", async (
        [FromServices] IIntegrationDiagnosticsService diagnostics,
        CancellationToken cancellationToken) =>
    {
        var result = await diagnostics.DiagnoseAsync(route, cancellationToken);
        return result.Ready
            ? Results.Ok(result)
            : Results.Json(result, statusCode: StatusCodes.Status503ServiceUnavailable);
    }).AllowAnonymous();
}

app.MapGet("/health/lick", async (
    HttpContext context,
    [FromServices] ILickSigner signer,
    [FromServices] IAuditTrail auditTrail) =>
{
    var timestamp = context.Request.Headers["x-lick-ts"].FirstOrDefault();
    var signature = context.Request.Headers["x-lick-sig"].FirstOrDefault();
    if (!long.TryParse(timestamp, out var unixTimestamp) || string.IsNullOrWhiteSpace(signature))
    {
        return Results.Json(new
        {
            authenticated = false,
            status = "MISSING_SIGNATURE",
            timestampUtc = DateTime.UtcNow
        }, statusCode: StatusCodes.Status401Unauthorized);
    }
    var authenticated = signer.Verify(string.Empty, unixTimestamp, signature);
    await auditTrail.LogAsync(
        authenticated ? "MicrosoftFabric.LickAuthSuccess" : "MicrosoftFabric.LickAuthFailed",
        new { timestamp = unixTimestamp, traceId = context.TraceIdentifier });
    return authenticated
        ? Results.Ok(new { authenticated = true, status = "VERIFIED", timestampUtc = DateTime.UtcNow })
        : Results.Json(new { authenticated = false, status = "INVALID_SIGNATURE", timestampUtc = DateTime.UtcNow },
            statusCode: StatusCodes.Status401Unauthorized);
}).AllowAnonymous();

app.Run();
