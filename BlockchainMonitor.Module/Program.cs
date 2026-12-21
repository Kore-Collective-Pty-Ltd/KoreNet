using Common.Fabric.Messaging;
using BlockchainMonitor.Module.Services;
using Fabric.Data;
using Fabric.Data.Data;
using Microsoft.EntityFrameworkCore;
using OpenTelemetry.Trace;
using Common.Fabric;
using Common.Fabric.Auth;

using Common.Fabric.Security;
using Common.Fabric.Audit;
using Microsoft.AspNetCore.Mvc;
var builder = WebApplication.CreateBuilder(args);

// Add Common Fabric services
builder.Services.AddCommonFabric(builder.Configuration);
builder.Services.AddKoreNetJwtAuthentication(builder.Configuration);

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


// HttpClientFactory required by BlockchainMonitorService RPC calls
builder.Services.AddHttpClient("blockchain-monitor");

// BlockchainMonitor persistence — all data access via the Fabric data layer (SQL Server).
// Connection resolves via ConnectionStrings:FabricDb / FABRIC_DB_CONNECTION_STRING /
// AZURE_SQL_CONNECTION_STRING inside AddFabricData (fail-closed if absent).
builder.Services.AddFabricData(builder.Configuration);

// Add module services (scoped: consumes the scoped DbContext; only the gRPC service depends on it).
builder.Services.AddScoped<IBlockchainMonitorService, BlockchainMonitorService>();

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
        var db = scope.ServiceProvider.GetRequiredService<FabricDbContext>();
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

// Configure HTTP pipeline
// Swagger enabled in all environments for API documentation
app.UseSwagger();
app.UseSwaggerUI();

// In-cluster callers use plain HTTP on :8080; HTTPS redirect breaks .NET HttpClient (curl OK).
if (string.IsNullOrEmpty(Environment.GetEnvironmentVariable("KUBERNETES_SERVICE_HOST")))
    app.UseHttpsRedirection();
app.UseAuthentication();
app.UseAuthorization();
app.MapControllers();
app.MapGrpcReflectionService();
app.MapGrpcService<BlockchainMonitorGrpcService>();


// Health/diagnostic endpoints.
//
// Every status field below must be derived from something this process can actually
// read: a live probe, a database round-trip, a DI registration, or the presence of a
// configuration value. A field that cannot be derived is reported as null and the
// `evidence_basis` field states exactly what does (and does not) back the response.
// Purely static declarations are prefixed `declared_` so a consumer cannot mistake
// them for measurements.

// Returns the trimmed value of the first populated variable, else null.
static string? ConfiguredEnv(params string[] keys)
{
    foreach (var key in keys)
    {
        var value = Environment.GetEnvironmentVariable(key);
        if (!string.IsNullOrWhiteSpace(value)) return value.Trim();
    }
    return null;
}

static string StateFromConfig(bool configured) => configured ? "CONFIGURED" : "UNCONFIGURED";

app.MapGet("/health", () => Results.Ok(new {
    status = "healthy",
    module = "BlockchainMonitor",
    version = "7.7.7",
    declared_state = "omega-celestial-sovereign",
    evidence_basis = "process liveness only: the HTTP listener answered this request. No chain RPC, database, or downstream dependency was probed. Use /health/ready for a measured database check."
}));
app.MapGet("/health/ready", async (FabricDbContext db) =>
{
    var dbOk = await db.Database.CanConnectAsync();
    const string evidence = "measured: EF Core CanConnectAsync() round-trip against the shared Fabric SQL Server database at request time. Chain RPC reachability is not covered by this endpoint.";
    return dbOk
        ? Results.Ok(new { status = "ready", module = "BlockchainMonitor", version = "7.7.7", database = "connected", evidence_basis = evidence })
        : Results.Json(new { status = "not-ready", module = "BlockchainMonitor", version = "7.7.7", database = "unreachable", evidence_basis = evidence }, statusCode: 503);
});
app.MapGet("/health/live", () => Results.Ok(new {
    status = "live",
    module = "BlockchainMonitor",
    version = "7.7.7",
    declared_orchestration_level = ConfiguredEnv("ORCHESTRATION_LEVEL"),
    evidence_basis = "process liveness only: the HTTP listener answered this request. declared_orchestration_level is the ORCHESTRATION_LEVEL environment value verbatim, not a capability assessment."
}));

// Ledger sync hook invoked by KoreNet.API BlockchainOrchestrator (ULL blockchain-bridge).
app.MapPost("/api/ledgers/{ledgerId}/sync", async (
    string ledgerId,
    HttpContext context,
    [FromServices] IAuditTrail? auditTrail) =>
{
    var correlationId = context.Request.Headers["x-correlation-id"].FirstOrDefault()
        ?? $"BM-SYNC-{DateTime.UtcNow:yyyyMMddHHmmss}";
    if (auditTrail != null)
    {
        await auditTrail.LogAsync("BlockchainMonitor.LedgerSync", new
        {
            ledgerId,
            correlationId,
            timestamp = DateTime.UtcNow
        });
    }
    // This module implements no ledger synchronisation. The handler previously returned
    // success=true / recordsSynced=1000 without performing any sync, and that fabricated
    // count propagated into the ULL bridge audit trail. Fail closed rather than emit it.
    return Results.Json(new
    {
        ledgerId,
        synced = false,
        recordsSynced = (long?)null,
        message = "BlockchainMonitor does not implement ledger synchronisation.",
        correlationId,
        timestamp = DateTime.UtcNow,
        evidence_basis = "no synchronisation is performed by this endpoint; the request was written to the audit trail only"
    }, statusCode: StatusCodes.Status501NotImplemented);
});
app.MapGet("/health/omniversal", () => Results.Ok(new {
    status = "diagnostic",
    module = "BlockchainMonitor",
    version = "7.7.7",
    // Configuration presence only — each value below is derived from an environment
    // variable this process can read, not from a capability test.
    configuration = new {
        database = StateFromConfig(ConfiguredEnv("FABRIC_DB_CONNECTION_STRING", "AZURE_SQL_CONNECTION_STRING", "KORENET_SQL_CONNECTION_STRING", "DATABASE_CONNECTION_STRING") is not null),
        ethereumRpc = StateFromConfig(ConfiguredEnv("ETHEREUM_INFURA_URL") is not null),
        bscRpc = StateFromConfig(ConfiguredEnv("BSC_NODE_URL") is not null),
        bitcoinNode = StateFromConfig(ConfiguredEnv("BITCOIN_NODE_URL") is not null),
        tronApiKey = StateFromConfig(ConfiguredEnv("TRON_API_KEY") is not null),
        serviceBus = StateFromConfig(ConfiguredEnv("AZURE_SERVICEBUS_CONNECTION") is not null),
        otlpExporter = StateFromConfig(ConfiguredEnv("OTEL_EXPORTER_OTLP_ENDPOINT") is not null)
    },
    // Named capabilities this module is intended to expose. Declarations, not assessments.
    declared_features = new[] {
        "chain-status", "block-lookup", "transaction-lookup", "address-balance",
        "address-watch", "token-introspection", "alerting", "grpc-health"
    },
    // This module contains no ULL/UBL/UAL/UV client and no payment-provider client.
    // Reporting them as enabled would be fabrication; they are null by construction.
    dltIntegration = (object?)null,
    paymentProviders = (object?)null,
    evidence_basis = "environment-variable presence only. No chain RPC, ledger, or payment-provider endpoint is contacted by this route. dltIntegration and paymentProviders are null because no such integration code exists in this module."
}));
app.MapGet("/health/quantum", ([FromServices] ILickSigner? lickSigner) => Results.Ok(new {
    status = "diagnostic",
    module = "BlockchainMonitor",
    version = "7.7.7",
    // Only the LICK signer is verifiable here: it is either resolvable from DI or not.
    // Post-quantum cryptography, QKD and entanglement claims were asserted with no
    // implementation behind them and have been removed rather than softened.
    lickSigner = lickSigner is null ? "UNREGISTERED" : "REGISTERED",
    lickHmacKey = StateFromConfig(ConfiguredEnv("KORE_LICK_HMAC_KEY", "LICK_HMAC_KEY") is not null),
    evidence_basis = "DI resolution of ILickSigner plus LICK HMAC key configuration presence. This module implements no post-quantum, QKD, or entanglement primitive."
}));
app.MapGet("/health/grandmaster", () => Results.Ok(new {
    status = "diagnostic",
    module = "BlockchainMonitor",
    version = "7.7.7",
    declared_orchestration_level = ConfiguredEnv("ORCHESTRATION_LEVEL"),
    declared_category = ConfiguredEnv("CATEGORY"),
    evidence_basis = "environment-variable echo only. No orchestration, audit, or passport subsystem is probed by this route."
}));
app.MapGet("/health/dlt", () => Results.Ok(new {
    status = "diagnostic",
    module = "BlockchainMonitor",
    version = "7.7.7",
    // Previously claimed syncStatus="active" for four ledgers this module never contacts.
    universalLiquidityLedger = (object?)null,
    universalBankingLedger = (object?)null,
    universalAssetLedger = (object?)null,
    universalVisibility = (object?)null,
    evidence_basis = "no DLT integration exists in this module: it contains no ULL, UBL, UAL, or UV client and performs no ledger sync. POST /api/ledgers/{ledgerId}/sync returns 501."
}));
app.MapGet("/health/payments", () => Results.Ok(new {
    status = "diagnostic",
    module = "BlockchainMonitor",
    version = "7.7.7",
    // Each provider is reported from credential presence alone. This module contains no
    // client for any of them, so CONFIGURED means "a credential is present in the
    // environment", never "the integration works".
    providerCredentials = new {
        stripe = StateFromConfig(ConfiguredEnv("STRIPE_API_KEY", "STRIPE_SECRET_KEY") is not null),
        wise = StateFromConfig(ConfiguredEnv("WISE_API_KEY", "WISE_API_TOKEN") is not null),
        okx = StateFromConfig(ConfiguredEnv("OKX_API_KEY") is not null),
        binance = StateFromConfig(ConfiguredEnv("BINANCE_API_KEY") is not null),
        coinbase = StateFromConfig(ConfiguredEnv("COINBASE_API_KEY") is not null),
        kraken = StateFromConfig(ConfiguredEnv("KRAKEN_API_KEY") is not null),
        ovex = StateFromConfig(ConfiguredEnv("OVEX_API_KEY") is not null),
        vertofx = StateFromConfig(ConfiguredEnv("VERTOFX_API_KEY") is not null)
    },
    integrationCode = "NONE",
    evidence_basis = "credential environment-variable presence only. BlockchainMonitor implements no payment-provider client; no provider endpoint is contacted by this route."
}));


// LICK Authentication Endpoint with Real Verification and Total Visibility
app.MapGet("/health/lick", async (HttpContext context, [FromServices] ILickSigner? lickSigner, [FromServices] IAuditTrail? auditTrail) => {
    var traceId = $"TRACE-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
    var timestamp = context.Request.Headers["x-lick-ts"].FirstOrDefault();
    var signature = context.Request.Headers["x-lick-sig"].FirstOrDefault();
    var lickVariant = context.Request.Headers["x-lick-variant"].FirstOrDefault() ?? "standard";

    context.Response.Headers["x-sentinel-trace"] = traceId;

    var isAuthenticated = false;
    var authMessage = "LICK authentication required";

    // Verify LICK signature if provided
    if (!string.IsNullOrEmpty(signature) && !string.IsNullOrEmpty(timestamp) && lickSigner != null)
    {
        if (long.TryParse(timestamp, out var ts))
        {
            isAuthenticated = lickSigner.Verify(string.Empty, ts, signature);
            authMessage = isAuthenticated ? "LICK signature verified" : "Invalid LICK signature";

            if (auditTrail != null)
            {
                await auditTrail.LogAsync(isAuthenticated ? "LickAuthSuccess" : "LickAuthFailed", new
                {
                    module = "BlockchainMonitor",
                    traceId,
                    lickVariant,
                    timestamp = ts
                });
            }
        }
        else
        {
            authMessage = "Invalid timestamp format";
        }
    }

    return Results.Ok(new {
        status = isAuthenticated ? "lick-authenticated" : "lick-capabilities",
        authenticated = isAuthenticated,
        authMessage,
        traceId,
        module = "BlockchainMonitor",
        version = "7.7.7-omega-celestial-sovereign",
        lickVariant,
        lickSigner = lickSigner is null ? "UNREGISTERED" : "REGISTERED",
        // Variant names this service recognises on the x-lick-variant header. Naming a
        // variant is not evidence that its tier-specific guarantees are implemented here,
        // so they are listed as declarations rather than enabled=true capability flags.
        declared_lick_variants = new[] {
            "standardLick", "uvLick", "omniViewLick", "omegaCelestialLick",
            "omegaUltraPrimeInfinityLick", "sovereignLick", "liquidityLick", "settlementLick"
        },
        authentication = new {
            required = !isAuthenticated,
            algorithm = "HMAC-SHA256",
            hmacSecret = "azure-key-vault://koreconfigsa/KORE-LICK-HMAC-KEY",
            timestampHeader = "x-lick-ts",
            signatureHeader = "x-lick-sig",
            traceHeader = "x-sentinel-trace",
            variantHeader = "x-lick-variant",
            routeHeader = "x-krpt-route",
            signatureFormat = "hex",
            messageFormat = "body + newline + timestamp"
        },
        declared_apo_states = new[] { "VISIBLE", "DEPENDABLE", "AVAILABLE", "SPENDABLE" },
        declared_key_domains = new {
            standard = "lick.korenet.cloud",
            uv = "uv.lick.korenet.cloud",
            omniView = "omniview.lick.korenet.cloud",
            omegaCelestial = "omega.lick.korenet.cloud",
            sovereign = "sovereign.lick.korenet.cloud"
        },
        evidence_basis = isAuthenticated
            ? "measured: the supplied x-lick-sig was verified against the configured LICK HMAC key by ILickSigner.Verify at request time. All declared_* fields are static declarations and were not tested."
            : "no signature was verified on this request. 'authenticated' reflects ILickSigner.Verify only; all declared_* fields are static declarations and were not tested."
    });
});

app.Run();
