using Common.Fabric.Genesis.Reconcile;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Common.Fabric.Gating;
using Fabric.Data;

var builder = WebApplication.CreateBuilder(args);

// Add services
builder.Services.AddControllers();
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddHealthChecks();
builder.Services.AddHttpClient();
builder.Services.AddLogging();

// Configure Genesis Reconcile
builder.Services.Configure<GenesisReconcileConfig>(options =>
{
    options.GenesisMode = Environment.GetEnvironmentVariable("GENESIS_MODE") ?? "RECONCILE";
    options.ResendPolicy = Environment.GetEnvironmentVariable("RESEND_POLICY") ?? "INCOMPLETE_ONLY";
    options.NoRecredit = bool.Parse(Environment.GetEnvironmentVariable("NO_RECREDIT") ?? "true");
    options.PreserveRefs = bool.Parse(Environment.GetEnvironmentVariable("PRESERVE_REFS") ?? "true");
    options.OpsNotify = bool.Parse(Environment.GetEnvironmentVariable("OPS_NOTIFY") ?? "true");
    options.IdempotencyRequired = bool.Parse(Environment.GetEnvironmentVariable("IDEMPOTENCY_REQUIRED") ?? "true");
    options.HumanAckRequired = bool.Parse(Environment.GetEnvironmentVariable("HUMAN_ACK_REQUIRED") ?? "false");
    options.MaxBatchSize = int.Parse(Environment.GetEnvironmentVariable("MAX_BATCH_SIZE") ?? "250");
    options.MaxRetries = int.Parse(Environment.GetEnvironmentVariable("MAX_RETRIES") ?? "5");
    options.InitialBackoffMs = int.Parse(Environment.GetEnvironmentVariable("INITIAL_BACKOFF_MS") ?? "1000");
    options.BackoffMultiplier = double.Parse(Environment.GetEnvironmentVariable("BACKOFF_MULTIPLIER") ?? "2.0", System.Globalization.CultureInfo.InvariantCulture);
    options.ServiceBusTopic = Environment.GetEnvironmentVariable("SERVICE_BUS_TOPIC") ?? "korenet.genesis.reconcile";
    options.ServiceBusSubscription = Environment.GetEnvironmentVariable("SERVICE_BUS_SUBSCRIPTION") ?? "sentinel.genesis.reconcile.worker";
    options.AuditStoragePath = Environment.GetEnvironmentVariable("AUDIT_STORAGE_PATH") ?? "gbcc_audit/genesis_runs";
});

// Register Gating services for defense-in-depth enforcement
builder.Services.AddSingleton<IKeyVaultLickKeyProvider, KeyVaultLickKeyProvider>();
builder.Services.AddSingleton<IGateClient>(sp =>
{
    var httpClient = sp.GetRequiredService<IHttpClientFactory>().CreateClient("GateClient");
    var logger = sp.GetRequiredService<ILogger<GateClient>>();
    return new GateClient(httpClient, logger, callerService: "genesis-reconcile-service");
});
builder.Services.AddSingleton<IModeEnforcer, ModeEnforcer>();

// Register encryption service (required by AuditTrail)
builder.Services.AddSingleton<IEncryptionService, EncryptionService>();

// Register Genesis services
builder.Services.AddSingleton<IGenesisApiClient, GenesisApiClient>();
builder.Services.AddSingleton<IGenesisReconcileJobEnqueuer, ServiceBusGenesisReconcileJobEnqueuer>();
builder.Services.AddSingleton<IGenesisReconcileAuditService, FileBasedGenesisReconcileAuditService>();
builder.Services.AddSingleton<IKillSwitchService, KillSwitchService>();
builder.Services.AddSingleton<IAuditTrail, AuditTrail>();

// Register services required by LogicAppWebhookBridgeController
builder.Services.AddSingleton<ISentinelGenesisReconcileTrigger, SentinelGenesisReconcileTrigger>();
builder.Services.AddSingleton<IGenesisReconcilePlanner, GenesisReconcilePlanner>();
builder.Services.AddSingleton<IGenesisReconcileOpsNotifier, GenesisReconcileOpsNotifier>();
builder.Services.AddSingleton<IUniversalLickService, UniversalLickService>();
builder.Services.AddSingleton<ICoreLedgerDataService, CoreLedgerDataService>();
builder.Services.AddSingleton<IKoreLedgerDataService, KoreLedgerDataService>();
builder.Services.AddSingleton<IWebhookSignatureValidator, HmacWebhookSignatureValidator>();

// Register FabricDbContext for direct DB fallback in ledger data services
builder.Services.AddFabricData(builder.Configuration);
// Forward DbContext resolution to FabricDbContext so Common.Fabric can resolve it without a direct reference
builder.Services.AddScoped<Microsoft.EntityFrameworkCore.DbContext>(sp =>
    sp.GetRequiredService<Fabric.Data.Data.FabricDbContext>());

// Add the worker as a hosted service
builder.Services.AddHostedService<GenesisReconcileWorker>();

var app = builder.Build();

// Health endpoints
app.MapHealthChecks("/health");
app.MapGet("/health/ready", () => Results.Ok(new { status = "ready", service = "genesis-reconcile", version = "7.7.7" }));
app.MapGet("/health/live", () => Results.Ok(new { status = "live" }));

// Status endpoint
app.MapGet("/api/status", () => Results.Ok(new
{
    service = "genesis-reconcile",
    version = "7.7.7",
    mode = Environment.GetEnvironmentVariable("GENESIS_MODE") ?? "RECONCILE",
    runId = Environment.GetEnvironmentVariable("GENESIS_RUN_ID") ?? "unknown",
    environment = Environment.GetEnvironmentVariable("ASPNETCORE_ENVIRONMENT") ?? "Production",
    timestamp = DateTime.UtcNow
}));

// Metrics endpoint
app.MapGet("/metrics", () => Results.Ok("# HELP genesis_reconcile_up Genesis Reconcile service is up\n# TYPE genesis_reconcile_up gauge\ngenesis_reconcile_up 1"));

app.MapControllers();

app.Run();
