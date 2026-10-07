using System.Text.Json;
using Sentinel.Krpt.Api.Config;
using Sentinel.Krpt.Api.Models;
using Sentinel.Krpt.Api.Services;

var builder = WebApplication.CreateBuilder(args);

// Load Sentinel configuration
using var loggerFactory = LoggerFactory.Create(loggingBuilder => loggingBuilder.AddConsole());
var configLogger = loggerFactory.CreateLogger<SentinelConfigLoader>();
var configLoader = new SentinelConfigLoader(configLogger);
MergedSentinelConfig sentinelConfig;
try
{
    sentinelConfig = configLoader.Load();
}
catch (ConfigValidationException ex)
{
    Console.Error.WriteLine($"Configuration validation failed: {ex.Message}");
    sentinelConfig = new MergedSentinelConfig();
}

// Register services
builder.Services.AddSingleton(sentinelConfig);
builder.Services.AddSingleton<ISentinelConfigLoader, SentinelConfigLoader>();
builder.Services.AddSingleton<IKrptIngestStore, PostgresKrptIngestStore>();
builder.Services.AddSingleton<IEscalationCaseStore, PostgresEscalationCaseStore>();
builder.Services.AddSingleton<IPdfGenerator, PdfGenerator>();
builder.Services.AddSingleton<IEscalationStateMachine, EscalationStateMachine>();
builder.Services.AddSingleton<IKrptTriggerAdapter, KrptTriggerAdapter>();
builder.Services.AddSingleton<IDashboardService, DashboardService>();

builder.Services.AddHttpClient();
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


// Configure JSON to use camelCase to match OmniView's output
builder.Services.ConfigureHttpJsonOptions(options =>
{
    options.SerializerOptions.PropertyNamingPolicy = JsonNamingPolicy.CamelCase;
});

var app = builder.Build();

if (app.Environment.IsDevelopment())
{
    app.UseSwagger();
    app.UseSwaggerUI();
}

// Health endpoint
app.MapGet("/health", () => Results.Ok(new { status = "ok", service = "Sentinel.Krpt.Api", version = "v1" }));
app.MapGet("/health/live", () => Results.Ok(new { status = "ok", service = "Sentinel.Krpt.Api", version = "v1" }));
app.MapGet("/health/ready", () => Results.Ok(new { status = "ok", service = "Sentinel.Krpt.Api", version = "v1" }));

// KRPT Ingest endpoints (legacy)
app.MapPost("/api/krpt/ingest", async (KrptTriggerDto trigger, IKrptIngestStore store, ILogger<Program> logger, CancellationToken ct) =>
{
    var evt = new KrptEvent
    {
        Id = Guid.Empty,
        Name = trigger.Name,
        Severity = trigger.Severity,
        RaisedAtUtc = trigger.RaisedAtUtc == default ? DateTime.UtcNow : trigger.RaisedAtUtc,
        SourceSystem = trigger.SourceSystem,
        PayloadJson = trigger.PayloadJson,
        IngestedAtUtc = DateTime.UtcNow
    };

    await store.AddAsync(evt, ct);
    
    logger.LogInformation("Ingested KRPT event {EventId} - {Name} with severity {Severity}", 
        evt.Id, evt.Name, evt.Severity);

    return Results.Ok(new { id = evt.Id, status = "ingested" });
});

app.MapGet("/api/krpt/recent", async (IKrptIngestStore store, int? take, CancellationToken ct) =>
{
    var events = await store.GetRecentAsync(take ?? 100, ct);
    return Results.Ok(events);
});

// Sentinel Escalation API v1 - Case Action endpoint
app.MapPost("/sentinel/escalation/v1/case/action", async (
    KrptTriggerEvent triggerEvent,
    IKrptTriggerAdapter adapter,
    ILogger<Program> logger,
    CancellationToken ct) =>
{
    logger.LogInformation("Received escalation action: {Event} from {Source} for KoreId {KoreId}",
        triggerEvent.Event, triggerEvent.Source, triggerEvent.KoreId);

    var response = await adapter.ProcessTriggerAsync(triggerEvent, ct);

    if (response.Success)
        return Results.Ok(response);
    else
        return Results.BadRequest(response);
});

// Human ACK endpoint for Tier 5 authorization
app.MapPost("/sentinel/escalation/v1/case/human-ack", async (
    HumanAckRequest request,
    IEscalationCaseStore caseStore,
    IEscalationStateMachine stateMachine,
    ILogger<Program> logger,
    CancellationToken ct) =>
{
    logger.LogInformation("Received human ACK request for KoreId {KoreId} from actor {Actor}",
        request.KoreId, request.Actor);

    var escalationCase = await caseStore.GetByKoreIdAsync(request.KoreId, ct);
    if (escalationCase == null)
    {
        return Results.NotFound(new HumanAckResponse
        {
            Success = false,
            KoreId = request.KoreId,
            Error = $"Case not found: {request.KoreId}"
        });
    }

    var response = stateMachine.ProcessHumanAck(escalationCase, request);

    if (response.Success)
    {
        await caseStore.SaveAsync(escalationCase, ct);
        return Results.Ok(response);
    }
    else
    {
        return Results.BadRequest(response);
    }
});

// Genesis trigger ingress (korenet-genesis-execute Logic App)
GenesisTriggerEndpoint.Map(app);
KrptEventsEndpoint.Map(app);

// Dashboard endpoints
app.MapGet("/sentinel/dashboard/v1/board-view", async (IDashboardService dashboard, CancellationToken ct) =>
{
    var response = await dashboard.GetBoardViewAsync(ct);
    return Results.Ok(response);
});

app.MapGet("/sentinel/dashboard/v1/regulator-view", async (IDashboardService dashboard, CancellationToken ct) =>
{
    var response = await dashboard.GetRegulatorViewAsync(ct);
    return Results.Ok(response);
});

app.MapGet("/sentinel/dashboard/v1/ops-cockpit", async (IDashboardService dashboard, CancellationToken ct) =>
{
    var response = await dashboard.GetOpsCockpitAsync(ct);
    return Results.Ok(response);
});

app.MapGet("/sentinel/dashboard/v1/case/{koreId}", async (string koreId, IDashboardService dashboard, CancellationToken ct) =>
{
    var response = await dashboard.GetCaseDetailAsync(koreId, ct);
    if (response == null)
        return Results.NotFound(new { error = $"Case not found: {koreId}" });
    return Results.Ok(response);
});

app.MapGet("/sentinel/dashboard/v1/case/{koreId}/events", async (string koreId, IDashboardService dashboard, CancellationToken ct) =>
{
    var events = await dashboard.GetCaseEventsAsync(koreId, ct);
    return Results.Ok(events);
});

// Case management endpoints
app.MapGet("/sentinel/escalation/v1/cases", async (IEscalationCaseStore caseStore, int? take, CancellationToken ct) =>
{
    var cases = await caseStore.GetAllAsync(take ?? 100, ct);
    return Results.Ok(cases);
});

app.MapGet("/sentinel/escalation/v1/cases/tier/{tier:int}", async (int tier, IEscalationCaseStore caseStore, CancellationToken ct) =>
{
    var cases = await caseStore.GetByTierAsync(tier, ct);
    return Results.Ok(cases);
});

// Config endpoint
app.MapGet("/sentinel/config/v1/status", (MergedSentinelConfig config) =>
{
    return Results.Ok(new
    {
        version = config.Core.Version,
        mode = config.Core.Mode,
        environment = config.Core.Environment,
        tiersConfigured = config.EscalationPolicy.Sentinel.Tiers.Count,
        triggersConfigured = config.KrptTriggers.Krpt.Triggers.Count,
        humanGateActor = config.Core.Authority.HumanGate.RequiredActor,
        invariants = new
        {
            config.Core.Invariants.MonotonicEscalation,
            config.Core.Invariants.Tier5IsPrepOnly,
            config.Core.Invariants.NoSilentFailures,
            config.Core.Invariants.EvidenceRequiredForEscalation,
            config.Core.Invariants.ImmutableAudit
        }
    });
});

app.Run();
