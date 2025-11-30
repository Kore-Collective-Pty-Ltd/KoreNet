using OmniView.Core.Connectors;
using OmniView.Core.Models;
using OmniView.Core.Services;
using OmniView.Krpt.Services;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddSingleton<IVisibilityService, VisibilityService>();
builder.Services.AddSingleton<ISsiMappingService, SsiMappingService>();
builder.Services.AddSingleton<IKoreIdTranslator, KoreIdTranslator>();
builder.Services.AddSingleton<IVisibilityRepairEngine, VisibilityRepairEngine>();

// Configure KRPT Sentinel notifier based on environment (HTTP path)
var sentinelKrptEndpoint = Environment.GetEnvironmentVariable("SENTINEL_KRPT_ENDPOINT")
    ?? builder.Configuration["Krpt:SentinelEndpoint"];

if (!string.IsNullOrWhiteSpace(sentinelKrptEndpoint))
{
    builder.Services.AddHttpClient<IKrptSentinelNotifier, HttpKrptSentinelNotifier>(client =>
    {
        client.BaseAddress = new Uri(sentinelKrptEndpoint);
        client.Timeout = TimeSpan.FromSeconds(10);
    });
}
else
{
    builder.Services.AddSingleton<IKrptSentinelNotifier, NoOpKrptSentinelNotifier>();
}

// Register KRPT Event Publisher based on configuration (Service Bus path)
// Register Visibility Connectors configuration
builder.Services.Configure<VisibilityConnectorsConfig>(
    builder.Configuration.GetSection(VisibilityConnectorsConfig.SectionName));

// Register Visibility Connectors
builder.Services.AddHttpClient<HttpVisibilityConnector>();
builder.Services.AddSingleton<IVisibilityConnector, HttpVisibilityConnector>(sp =>
{
    var httpClientFactory = sp.GetRequiredService<IHttpClientFactory>();
    var config = sp.GetRequiredService<Microsoft.Extensions.Options.IOptions<VisibilityConnectorsConfig>>();
    var logger = sp.GetRequiredService<Microsoft.Extensions.Logging.ILogger<HttpVisibilityConnector>>();
    return new HttpVisibilityConnector(httpClientFactory.CreateClient(nameof(HttpVisibilityConnector)), config, logger);
});
builder.Services.AddSingleton<IVisibilityConnector, NoOpVisibilityConnector>();
builder.Services.AddSingleton<IVisibilityConnectorRegistry, VisibilityConnectorRegistry>();
builder.Services.AddSingleton<IVisibilityExecutionEngine, VisibilityExecutionEngine>();

// Register KRPT Event Publisher based on configuration
// Priority: ServiceBus > LogOnly > NoOp
var serviceBusConnection = Environment.GetEnvironmentVariable("KRPT_SERVICEBUS_CONNECTION")
    ?? builder.Configuration.GetValue<string>("KRPT:ServiceBusConnection");
var serviceBusEntity = Environment.GetEnvironmentVariable("KRPT_SERVICEBUS_ENTITY")
    ?? builder.Configuration.GetValue<string>("KRPT:ServiceBusEntity");

if (!string.IsNullOrWhiteSpace(serviceBusConnection))
{
    // Service Bus connection configured - use real publisher
    builder.Services.AddSingleton<IKrptEventPublisher, ServiceBusKrptEventPublisher>();
}
else if (string.Equals(serviceBusEntity, "LOG_ONLY", StringComparison.OrdinalIgnoreCase))
{
    // LOG_ONLY mode - log triggers without sending to Service Bus
    builder.Services.AddSingleton<IKrptEventPublisher, LogOnlyKrptEventPublisher>();
}
else
{
    // No configuration - use no-op publisher (default for local dev)
    builder.Services.AddSingleton<IKrptEventPublisher, NoOpKrptEventPublisher>();
}

// Register KRPT KoreChain Anchor based on configuration
var koreChainGatewayUrl = Environment.GetEnvironmentVariable("KORECHAIN_GATEWAY_URL")
    ?? builder.Configuration.GetValue<string>("KoreChain:GatewayUrl");

if (!string.IsNullOrWhiteSpace(koreChainGatewayUrl))
{
    // KoreChain gateway configured - use real anchor with HttpClient
    builder.Services.AddHttpClient<IKrptKoreChainAnchor, KoreChainKrptAnchor>(client =>
    {
        client.BaseAddress = new Uri(koreChainGatewayUrl);
        client.Timeout = TimeSpan.FromSeconds(30);
    });
}
else
{
    // No configuration - use no-op anchor (default for local dev)
    builder.Services.AddSingleton<IKrptKoreChainAnchor, NoOpKoreChainAnchor>();
}

// Register KRPT Sentinel Forwarder based on configuration
var sentinelEndpoint = Environment.GetEnvironmentVariable("SENTINEL_KRPT_ENDPOINT")
    ?? builder.Configuration.GetValue<string>("Sentinel:KrptEndpoint");

if (!string.IsNullOrWhiteSpace(sentinelEndpoint))
{
    var sentinelOptions = new KrptSentinelForwarderOptions
    {
        Endpoint = sentinelEndpoint,
        IngestKey = Environment.GetEnvironmentVariable("SENTINEL_KRPT_INGEST_KEY")
            ?? builder.Configuration.GetValue<string>("Sentinel:IngestKey")
    };
    builder.Services.AddSingleton(sentinelOptions);
    builder.Services.AddHttpClient<IKrptSentinelForwarder, HttpKrptSentinelForwarder>();
}
else
{
    // No configuration - use null forwarder (default for local dev)
    builder.Services.AddSingleton<IKrptSentinelForwarder, NullKrptSentinelForwarder>();
}

builder.Services.AddSingleton<IKrptPublisher, KrptPublisher>();

// Register RepairBot services
builder.Services.Configure<RepairBotOptions>(
    builder.Configuration.GetSection(RepairBotOptions.SectionName));
builder.Services.AddSingleton<IRepairBotService, RepairBotService>();
builder.Services.AddSingleton<IRepairBotKrptPublisher, RepairBotKrptPublisher>();

// Register RepairBot hosted service (conditionally enabled via config)
var repairBotEnabled = Environment.GetEnvironmentVariable("REPAIRBOT_ENABLED")
    ?? builder.Configuration.GetValue<string>("RepairBot:Enabled");
if (string.Equals(repairBotEnabled, "true", StringComparison.OrdinalIgnoreCase))
{
    builder.Services.AddHostedService<RepairBotHostedService>();
}

builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen();

var app = builder.Build();

if (app.Environment.IsDevelopment())
{
    app.UseSwagger();
    app.UseSwaggerUI();
}

app.MapGet("/health", () => Results.Ok(new { status = "ok", service = "OmniView.Api", version = "v2" }));

app.MapGet("/api/visibility", async (IVisibilityService svc, int take) =>
{
    var result = await svc.GetRecentAsync(take <= 0 ? 100 : take);
    return Results.Ok(result);
});

app.MapPost("/api/visibility", async (IVisibilityService svc, VisibilityRecord record) =>
{
    record.TimestampUtc = record.TimestampUtc == default ? DateTime.UtcNow : record.TimestampUtc;
    var saved = await svc.AddOrUpdateAsync(record);
    return Results.Ok(saved);
});

app.MapGet("/api/visibility/repair-plan", async (IVisibilityRepairEngine engine, CancellationToken ct) =>
{
    var plan = await engine.BuildRepairPlanAsync(ct);
    return Results.Ok(plan);
});

app.MapPost("/api/krpt/visibility-repair", async (IKrptPublisher publisher, CancellationToken ct) =>
{
    var triggers = await publisher.RaiseVisibilityRepairAsync(ct);
    return Results.Ok(triggers);
});

app.MapGet("/api/ssi", (ISsiMappingService svc) =>
{
    var all = svc.GetAll();
    return Results.Ok(all);
});

app.MapGet("/api/ssi/from-koreid", (string koreId, IKoreIdTranslator translator) =>
{
    var ssi = translator.TranslateKoreIdToSsi(koreId);
    return ssi is null ? Results.NotFound() : Results.Ok(ssi);
});

// Visibility Connector Endpoints
app.MapGet("/api/visibility/connectors", (IVisibilityConnectorRegistry registry) =>
{
    var connectors = registry.GetAll().Select(c => new { name = c.Name });
    return Results.Ok(connectors);
});

app.MapPost("/api/visibility/execute-repair", async (
    IVisibilityExecutionEngine engine,
    ExecuteRepairRequest? request,
    CancellationToken ct) =>
{
    ExecutionSummary summary;

    if (request?.RecordIds is { Count: > 0 })
    {
        summary = await engine.ExecuteByIdsAsync(request.RecordIds, ct);
    }
    else
    {
        summary = await engine.ExecuteAllAsync(ct);
    }

    return Results.Ok(summary);
});

// RepairBot API endpoints
app.MapGet("/api/repairbot/plan", async (IRepairBotService svc, CancellationToken ct) =>
{
    var batch = await svc.GetLatestBatchAsync(ct);
    return batch is null ? Results.NotFound(new { message = "No repair plan available yet" }) : Results.Ok(batch);
});

app.MapGet("/api/repairbot/jobs", async (IRepairBotService svc, CancellationToken ct) =>
{
    var jobs = await svc.GetJobsAsync(ct);
    return Results.Ok(jobs);
});

app.MapGet("/api/repairbot/jobs/{id:guid}", async (Guid id, IRepairBotService svc, CancellationToken ct) =>
{
    var job = await svc.GetJobAsync(id, ct);
    return job is null ? Results.NotFound() : Results.Ok(job);
});

app.MapPost("/api/repairbot/jobs/{id:guid}/approve", async (Guid id, ApproveJobRequest request, IRepairBotService svc, CancellationToken ct) =>
{
    var job = await svc.ApproveJobAsync(id, request.ApprovedBy, ct);
    if (job is null)
        return Results.NotFound(new { message = "Job not found" });
    if (job.Status != RepairJobStatus.Approved)
        return Results.BadRequest(new { message = "Job is not in Pending status", currentStatus = job.Status.ToString() });
    return Results.Ok(job);
});

app.Run();

/// <summary>
/// Request body for execute-repair endpoint.
/// </summary>
public sealed class ExecuteRepairRequest
{
    /// <summary>
    /// Optional list of specific record IDs to execute repairs for.
    /// If empty or null, executes repairs for all current gaps.
    /// </summary>
    public List<Guid>? RecordIds { get; set; }
}

// Request DTOs
public record ApproveJobRequest(string ApprovedBy);
