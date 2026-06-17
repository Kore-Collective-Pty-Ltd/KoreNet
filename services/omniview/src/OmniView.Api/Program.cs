using OmniView.Core.Connectors;
using OmniView.Core.Models;
using OmniView.Core.Services;
using OmniView.Krpt.Models;
using OmniView.Krpt.Services;
using OmniView.Reports;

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
    // Use production Sentinel HTTP notifier (connects to sentinelapi.korenet.cloud)
    builder.Services.AddSingleton<IKrptSentinelNotifier, SentinelHttpNotifier>();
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
var omniviewProduction = string.Equals(
    Environment.GetEnvironmentVariable("ASPNETCORE_ENVIRONMENT"),
    "Production",
    StringComparison.OrdinalIgnoreCase);
if (!omniviewProduction)
{
    builder.Services.AddSingleton<IVisibilityConnector, NoOpVisibilityConnector>();
}
builder.Services.AddSingleton<IVisibilityConnectorRegistry, VisibilityConnectorRegistry>();
builder.Services.AddSingleton<IVisibilityExecutionEngine, VisibilityExecutionEngine>();

// Register KRPT Event Publisher based on configuration
// Priority: ServiceBus > LogOnly > NoOp (dev only)
var serviceBusConnection = Environment.GetEnvironmentVariable("KRPT_SERVICEBUS_CONNECTION")
    ?? builder.Configuration.GetValue<string>("KRPT:ServiceBusConnection")
    ?? Environment.GetEnvironmentVariable("AZURE_SERVICEBUS_CONNECTION_STRING")
    ?? Environment.GetEnvironmentVariable("SERVICEBUS_CONNECTION_STRING");
var serviceBusEntity = Environment.GetEnvironmentVariable("KRPT_SERVICEBUS_ENTITY")
    ?? builder.Configuration.GetValue<string>("KRPT:ServiceBusEntity");

if (!string.IsNullOrWhiteSpace(serviceBusConnection))
{
    builder.Services.AddSingleton<IKrptEventPublisher, ServiceBusKrptEventPublisher>();
}
else if (string.Equals(serviceBusEntity, "LOG_ONLY", StringComparison.OrdinalIgnoreCase) || omniviewProduction)
{
    builder.Services.AddSingleton<IKrptEventPublisher, LogOnlyKrptEventPublisher>();
}
else
{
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
    // Use production KoreChain anchor service (connects to korechain.korenet.cloud)
    builder.Services.AddSingleton<IKrptKoreChainAnchor, KoreChainAnchorService>();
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

// Register Universal LICK Service for military-grade authentication
// Supports: Standard, Sovereign, Universal, Omniversal, Passport, Symbolic, Infinity,
// Omega, Omega Infinity, Omega Omega, Omega Ultra, Omega Prime Infinity++, OmniView
builder.Services.AddSingleton<IUniversalLickService, UniversalLickService>();

// Register KoreLedger Anchor based on configuration
var koreLedgerUrl = Environment.GetEnvironmentVariable("KORELEDGER_URL")
    ?? builder.Configuration.GetValue<string>("KoreLedger:Url");

if (!string.IsNullOrWhiteSpace(koreLedgerUrl))
{
    builder.Services.AddHttpClient<IKrptLedgerAnchor, KoreLedgerKrptAnchor>(client =>
    {
        client.BaseAddress = new Uri(koreLedgerUrl);
        client.Timeout = TimeSpan.FromSeconds(30);
    });
}
else
{
    // Use production KoreLedger anchor service (connects to koreledger.korenet.cloud)
    builder.Services.AddSingleton<IKrptLedgerAnchor, KoreLedgerAnchorService>();
}

// Register Universal Transaction Visibility Services
builder.Services.Configure<UniversalVisibilityOptions>(
    builder.Configuration.GetSection("UniversalVisibility"));

// Register transaction data source (HTTP-based for production, In-Memory for dev)
var koreNetApiUrl = Environment.GetEnvironmentVariable("KORENET_API_URL")
    ?? builder.Configuration.GetValue<string>("KoreNet:ApiUrl")
    ?? "https://api.korenet.cloud";

if (!string.IsNullOrWhiteSpace(koreNetApiUrl) && !koreNetApiUrl.Contains("localhost"))
{
    builder.Services.AddHttpClient<IKoreTransactionDataSource, HttpKoreTransactionDataSource>(client =>
    {
        client.BaseAddress = new Uri(koreNetApiUrl);
        client.Timeout = TimeSpan.FromSeconds(60);
    });
}
else
{
    // Use PostgreSQL data source (connects to Azure PostgreSQL)
    builder.Services.AddSingleton<IKoreTransactionDataSource, PostgresKoreTransactionDataSource>();
}

// Register mapper and visibility service
builder.Services.AddSingleton<IKoreTransactionToVisibilityMapper, KoreTransactionToVisibilityMapper>();

// Register KRPT publisher delegates (adapters to existing services)
builder.Services.AddSingleton<IKrptEventPublisherDelegate>(sp =>
{
    var publisher = sp.GetService<IKrptEventPublisher>();
    return new KrptEventPublisherDelegateAdapter(publisher);
});

builder.Services.AddSingleton<IKrptSentinelNotifierDelegate>(sp =>
{
    var notifier = sp.GetService<IKrptSentinelNotifier>();
    return new KrptSentinelNotifierDelegateAdapter(notifier);
});

builder.Services.AddSingleton<IKrptLedgerAnchorDelegate>(sp =>
{
    var anchor = sp.GetService<IKrptLedgerAnchor>();
    return new KrptLedgerAnchorDelegateAdapter(anchor);
});

builder.Services.AddSingleton<IKrptKoreChainAnchorDelegate>(sp =>
{
    var anchor = sp.GetService<IKrptKoreChainAnchor>();
    return new KrptKoreChainAnchorDelegateAdapter(anchor);
});

builder.Services.AddSingleton<IUniversalVisibilityKrptPublisher, UniversalVisibilityKrptPublisher>();
builder.Services.AddSingleton<IUniversalTransactionVisibilityService, UniversalTransactionVisibilityService>();

// Register PDF Report Generator
builder.Services.AddSingleton<ITransactionReportGenerator, TransactionReportGenerator>();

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


var app = builder.Build();

if (app.Environment.IsDevelopment())
{
    app.UseSwagger();
    app.UseSwaggerUI();
}

var healthPayload = new { status = "ok", service = "OmniView.Api", version = "v2" };

app.MapGet("/health", () => Results.Ok(healthPayload));
app.MapGet("/health/live", () => Results.Ok(healthPayload));
app.MapGet("/health/ready", () => Results.Ok(healthPayload));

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

// ============================================================================
// Universal Transaction Visibility API Endpoints
// ============================================================================

// POST /api/universal-visibility/ingest-all - Ingest ALL KoreNet transactions (admin only)
app.MapPost("/api/universal-visibility/ingest-all", async (
    IUniversalTransactionVisibilityService svc,
    CancellationToken ct) =>
{
    var summary = await svc.IngestAllTransactionsAsync(ct);
    return Results.Ok(new
    {
        message = "Universal visibility ingestion completed",
        totalProcessed = summary.TotalProcessed,
        newRecords = summary.NewRecords,
        updatedRecords = summary.UpdatedRecords,
        krptEventsRaised = summary.KrptEventsRaised,
        ledgerAnchors = summary.LedgerAnchors,
        koreChainAnchors = summary.KoreChainAnchors,
        errors = summary.Errors
    });
}).WithTags("Universal Visibility");

// POST /api/universal-visibility/ingest - Ingest specific transactions
app.MapPost("/api/universal-visibility/ingest", async (
    IngestTransactionsRequest request,
    IUniversalTransactionVisibilityService svc,
    CancellationToken ct) =>
{
    if (request.TransactionIds == null || request.TransactionIds.Count == 0)
    {
        return Results.BadRequest(new { message = "TransactionIds is required" });
    }

    var summary = await svc.IngestTransactionsAsync(request.TransactionIds, ct);
    return Results.Ok(new
    {
        message = "Transaction ingestion completed",
        totalProcessed = summary.TotalProcessed,
        newRecords = summary.NewRecords,
        updatedRecords = summary.UpdatedRecords,
        krptEventsRaised = summary.KrptEventsRaised,
        results = summary.Results
    });
}).WithTags("Universal Visibility");

// POST /api/universal-visibility/ingest/{transactionId} - Ingest single transaction
app.MapPost("/api/universal-visibility/ingest/{transactionId:guid}", async (
    Guid transactionId,
    IUniversalTransactionVisibilityService svc,
    CancellationToken ct) =>
{
    var result = await svc.IngestTransactionAsync(transactionId, ct);
    return Results.Ok(new
    {
        transactionId = result.TransactionId,
        success = result.Error == null,
        isNew = result.IsNew,
        visibilityRecordId = result.VisibilityRecordId,
        krptPublished = result.KrptPublished,
        ledgerAnchorRef = result.LedgerAnchorRef,
        koreChainAnchored = result.KoreChainAnchored,
        error = result.Error
    });
}).WithTags("Universal Visibility");

// GET /api/universal-visibility/transactions - Get transactions (paginated)
app.MapGet("/api/universal-visibility/transactions", async (
    IUniversalTransactionVisibilityService svc,
    int skip,
    int take,
    CancellationToken ct) =>
{
    var transactions = await svc.GetTransactionsAsync(skip, take <= 0 ? 100 : take, ct);
    var count = await svc.GetTransactionCountAsync(ct);
    return Results.Ok(new
    {
        total = count,
        skip,
        take = transactions.Count,
        transactions
    });
}).WithTags("Universal Visibility");

// GET /api/universal-visibility/transactions/{transactionId} - Get single transaction
app.MapGet("/api/universal-visibility/transactions/{transactionId:guid}", async (
    Guid transactionId,
    IUniversalTransactionVisibilityService svc,
    CancellationToken ct) =>
{
    var transaction = await svc.GetTransactionAsync(transactionId, ct);
    return transaction is null ? Results.NotFound() : Results.Ok(transaction);
}).WithTags("Universal Visibility");

// ============================================================================
// PDF Transaction Report API Endpoints
// ============================================================================

// GET /api/reports/transaction/{transactionId}/pdf - Generate PDF report for single transaction
app.MapGet("/api/reports/transaction/{transactionId:guid}/pdf", async (
    Guid transactionId,
    ITransactionReportGenerator reportGenerator,
    CancellationToken ct) =>
{
    try
    {
        var pdfBytes = await reportGenerator.GeneratePdfAsync(transactionId, ct);
        return Results.File(
            pdfBytes,
            "application/pdf",
            $"TransactionReport-{transactionId}.pdf");
    }
    catch (InvalidOperationException ex)
    {
        return Results.NotFound(new { message = ex.Message });
    }
}).WithTags("Reports");

// GET /api/reports/transaction/{transactionId}/data - Get report data (JSON)
app.MapGet("/api/reports/transaction/{transactionId:guid}/data", async (
    Guid transactionId,
    ITransactionReportGenerator reportGenerator,
    CancellationToken ct) =>
{
    var reportData = await reportGenerator.LoadReportDataAsync(transactionId, ct);
    return reportData is null ? Results.NotFound() : Results.Ok(reportData);
}).WithTags("Reports");

// POST /api/reports/transactions/pdf-batch - Generate batch PDF reports as ZIP
app.MapPost("/api/reports/transactions/pdf-batch", async (
    BatchPdfRequest request,
    ITransactionReportGenerator reportGenerator,
    IUniversalTransactionVisibilityService visibilityService,
    CancellationToken ct) =>
{
    List<Guid> transactionIds;

    if (request.TransactionIds != null && request.TransactionIds.Count > 0)
    {
        transactionIds = request.TransactionIds;
    }
    else if (request.FromDate.HasValue || request.ToDate.HasValue)
    {
        // Get transactions within date range
        var allTransactions = await visibilityService.GetTransactionsAsync(0, 10000, ct);
        transactionIds = allTransactions
            .Where(t =>
                (!request.FromDate.HasValue || t.CreatedAtUtc >= request.FromDate.Value) &&
                (!request.ToDate.HasValue || t.CreatedAtUtc <= request.ToDate.Value))
            .Select(t => t.Id)
            .ToList();
    }
    else
    {
        return Results.BadRequest(new { message = "Either TransactionIds or date range (FromDate/ToDate) is required" });
    }

    if (transactionIds.Count == 0)
    {
        return Results.BadRequest(new { message = "No transactions found matching criteria" });
    }

    var zipBytes = await reportGenerator.GenerateBatchPdfZipAsync(transactionIds, ct);
    return Results.File(
        zipBytes,
        "application/zip",
        $"TransactionReports-{DateTime.UtcNow:yyyyMMddHHmmss}.zip");
}).WithTags("Reports");

// ============================================================================
// LICK Service API Endpoints
// ============================================================================

// GET /api/lick/levels - Get all LICK levels
app.MapGet("/api/lick/levels", (IUniversalLickService lickService) =>
{
    var levels = Enum.GetValues<LickLevel>()
        .Select(level => new
        {
            value = (int)level,
            name = level.ToString(),
            displayName = lickService.GetLevelDisplayName(level)
        });
    return Results.Ok(levels);
}).WithTags("LICK");

// POST /api/lick/determine-level - Determine LICK level for transaction
app.MapPost("/api/lick/determine-level", (
    decimal amount,
    string currency,
    string transactionType,
    IUniversalLickService lickService) =>
{
    var level = lickService.DetermineLickLevel(amount, currency, transactionType);
    return Results.Ok(new
    {
        level = (int)level,
        name = level.ToString(),
        displayName = lickService.GetLevelDisplayName(level)
    });
}).WithTags("LICK");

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

// Request DTOs for Universal Visibility
public record IngestTransactionsRequest(List<Guid>? TransactionIds);
public record BatchPdfRequest(List<Guid>? TransactionIds, DateTime? FromDate, DateTime? ToDate);

// Delegate Adapter Classes for KRPT Publisher Integration

/// <summary>
/// Adapter for IKrptEventPublisher to IKrptEventPublisherDelegate.
/// </summary>
public sealed class KrptEventPublisherDelegateAdapter : IKrptEventPublisherDelegate
{
    private readonly IKrptEventPublisher? _publisher;

    public KrptEventPublisherDelegateAdapter(IKrptEventPublisher? publisher)
    {
        _publisher = publisher;
    }

    public async Task PublishAsync(object trigger, CancellationToken ct = default)
    {
        if (_publisher != null && trigger is KrptTrigger krptTrigger)
        {
            await _publisher.PublishAsync(krptTrigger, ct);
        }
    }
}

/// <summary>
/// Adapter for IKrptSentinelNotifier to IKrptSentinelNotifierDelegate.
/// </summary>
public sealed class KrptSentinelNotifierDelegateAdapter : IKrptSentinelNotifierDelegate
{
    private readonly IKrptSentinelNotifier? _notifier;

    public KrptSentinelNotifierDelegateAdapter(IKrptSentinelNotifier? notifier)
    {
        _notifier = notifier;
    }

    public async Task NotifyAsync(object trigger, CancellationToken ct = default)
    {
        if (_notifier != null && trigger is KrptTrigger krptTrigger)
        {
            await _notifier.NotifyAsync(krptTrigger, ct);
        }
    }
}

/// <summary>
/// Adapter for IKrptLedgerAnchor to IKrptLedgerAnchorDelegate.
/// </summary>
public sealed class KrptLedgerAnchorDelegateAdapter : IKrptLedgerAnchorDelegate
{
    private readonly IKrptLedgerAnchor? _anchor;

    public KrptLedgerAnchorDelegateAdapter(IKrptLedgerAnchor? anchor)
    {
        _anchor = anchor;
    }

    public async Task<string?> AnchorAsync(object trigger, CancellationToken ct = default)
    {
        if (_anchor != null && trigger is KrptTrigger krptTrigger)
        {
            return await _anchor.AnchorAsync(krptTrigger, ct);
        }
        return null;
    }
}

/// <summary>
/// Adapter for IKrptKoreChainAnchor to IKrptKoreChainAnchorDelegate.
/// </summary>
public sealed class KrptKoreChainAnchorDelegateAdapter : IKrptKoreChainAnchorDelegate
{
    private readonly IKrptKoreChainAnchor? _anchor;

    public KrptKoreChainAnchorDelegateAdapter(IKrptKoreChainAnchor? anchor)
    {
        _anchor = anchor;
    }

    public async Task AnchorAsync(object trigger, string? ledgerRefId, CancellationToken ct = default)
    {
        if (_anchor != null && trigger is KrptTrigger krptTrigger)
        {
            await _anchor.AnchorAsync(krptTrigger, ledgerRefId, ct);
        }
    }
}
