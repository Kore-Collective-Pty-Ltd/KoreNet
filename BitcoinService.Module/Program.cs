using Grpc.Health.V1;
using BitcoinService.Module.Services;
using Common.Fabric.Messaging;
using Common.Fabric;

using Common.Fabric.Security;
using Common.Fabric.Audit;
using Microsoft.AspNetCore.Mvc;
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


// Add module services
builder.Services.AddScoped<IBitcoinServiceService, BitcoinServiceService>();

// OpenTelemetry configured via Common.Fabric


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

app.UseHttpsRedirection();
app.UseAuthorization();
app.MapControllers();
app.MapGrpcReflectionService();
app.MapGrpcService<BitcoinServiceGrpcService>();


// Health endpoints.
//
// Every field below reports one of exactly three things:
//   (a) state this process can directly observe (its own liveness, uptime, assembly version),
//   (b) whether a dependency's configuration is present in THIS container's environment
//       ("CONFIGURED"/"UNCONFIGURED" - NOT reachability, NOT authentication, NOT sync), or
//   (c) an explicitly labelled static build-time declaration (DECLARED_*).
// Anything this module does not measure is reported as null. No capability, certification,
// conformance or guarantee is asserted as fact.

// Returns the first non-blank value among the given environment keys, else null.
static string? ConfiguredEnv(params string[] keys)
{
    foreach (var key in keys)
    {
        var value = Environment.GetEnvironmentVariable(key);
        if (!string.IsNullOrWhiteSpace(value))
        {
            return value.Trim();
        }
    }

    return null;
}

// Configuration presence only. Never implies the dependency is reachable or working.
static string ConfigState(params string[] keys) =>
    ConfiguredEnv(keys) is null ? "UNCONFIGURED" : "CONFIGURED";

var moduleVersion = typeof(BitcoinServiceGrpcService).Assembly.GetName().Version?.ToString();
var processStartUtc = System.Diagnostics.Process.GetCurrentProcess().StartTime.ToUniversalTime();

app.MapGet("/health", () => Results.Ok(new {
    status = "healthy",
    module = "BitcoinService",
    version = moduleVersion,
    evidence_basis = "process liveness only - this response proves the HTTP pipeline is serving requests; no Bitcoin node, ledger or payment provider was contacted"
}));
app.MapGet("/health/ready", () => Results.Ok(new {
    status = "ready",
    module = "BitcoinService",
    version = moduleVersion,
    bitcoin_rpc_config = ConfigState("BITCOIN_RPC_URL", "Bitcoin__RpcUrl", "BITCOIN_NODE_URL"),
    bitcoin_node_reachable = (bool?)null,
    block_height = (int?)null,
    peer_count = (int?)null,
    chain_synced = (bool?)null,
    evidence_basis = "ASP.NET Core is accepting requests, and bitcoin_rpc_config reports only whether BITCOIN_RPC_URL / Bitcoin__RpcUrl / BITCOIN_NODE_URL are set in this container. bitcoin_node_reachable, block_height, peer_count and chain_synced are null because this endpoint issues no Bitcoin JSON-RPC call"
}));
app.MapGet("/health/live", () => Results.Ok(new {
    status = "live",
    module = "BitcoinService",
    version = moduleVersion,
    uptime_seconds = (long)(DateTime.UtcNow - processStartUtc).TotalSeconds,
    evidence_basis = "process liveness and measured process uptime only; no dependency probe performed"
}));
app.MapGet("/health/omniversal", () => Results.Ok(new {
    status = "declared-capability-manifest",
    module = "BitcoinService",
    version = moduleVersion,
    declared_features = new[] {
        "DECLARED_AI_ML",
        "DECLARED_MONITORING",
        "DECLARED_ORCHESTRATION",
        "DECLARED_VALIDATION",
        "DECLARED_CROSS_MODULE_INTEGRATION",
        "DECLARED_QUEST"
    },
    dlt_integration = new {
        universal_liquidity_ledger = ConfigState("ULL_ENDPOINT", "ULL_BASE_URL"),
        universal_banking_ledger = ConfigState("UBL_ENDPOINT", "UBL_BASE_URL"),
        universal_asset_ledger = ConfigState("UAL_ENDPOINT", "UAL_BASE_URL"),
        universal_visibility = ConfigState("UV_ENDPOINT", "UV_BASE_URL"),
        ledger_sync_state = (string?)null
    },
    payment_providers = new {
        stripe = ConfigState("STRIPE_API_KEY", "STRIPE_SECRET_KEY"),
        wise = ConfigState("WISE_API_KEY"),
        okx = ConfigState("OKX_API_KEY"),
        binance = ConfigState("BINANCE_API_KEY"),
        coinbase = ConfigState("COINBASE_API_KEY"),
        vale = ConfigState("VALE_API_KEY"),
        kraken = ConfigState("KRAKEN_API_KEY"),
        ovex = ConfigState("OVEX_API_KEY"),
        vertofx = ConfigState("VERTOFX_API_KEY"),
        kore_pay = ConfigState("KOREPAY_API_KEY"),
        kore_pay_x = ConfigState("KOREPAYX_API_KEY")
    },
    certification_ref = ConfiguredEnv("BITCOINSERVICE_CERTIFICATION_REF"),
    evidence_basis = "declared_features is a static build-time declaration, NOT a runtime capability probe. dlt_integration and payment_providers report only whether the named credential/endpoint environment keys are present in this container - no connection, authentication, balance or sync check was performed. ledger_sync_state is null because this module measures no ledger sync. certification_ref is null unless an external attestation reference is supplied via BITCOINSERVICE_CERTIFICATION_REF"
}));
app.MapGet("/health/quantum", () => Results.Ok(new {
    status = "declared-cryptography-posture",
    module = "BitcoinService",
    version = moduleVersion,
    declared_posture = "DECLARED_GLOBAL",
    post_quantum_cryptography = (bool?)null,
    quantum_key_distribution = (bool?)null,
    quantum_signature_verification = (bool?)null,
    certification_ref = ConfiguredEnv("QUANTUM_CERTIFICATION_REF"),
    evidence_basis = "this module implements no post-quantum, QKD or quantum-signature primitive and runs no cryptographic conformance test, so all three fields are null. declared_posture is a static label, not a measurement. certification_ref is null unless an external attestation reference is supplied via QUANTUM_CERTIFICATION_REF"
}));
app.MapGet("/health/grandmaster", () => Results.Ok(new {
    status = "declared-orchestration-posture",
    module = "BitcoinService",
    version = moduleVersion,
    declared_capabilities = new[] {
        "DECLARED_AI_ORCHESTRATION",
        "DECLARED_TOTALITY_CONTROL",
        "DECLARED_OMNIVERSAL_INTEGRATION",
        "DECLARED_SYMBOLIC_PASSPORT_VALIDATION",
        "DECLARED_PRIMEVAL_AUDIT_TRAIL"
    },
    evidence_basis = "static build-time declaration only; none of these capabilities is probed, exercised or verified by this endpoint"
}));
app.MapGet("/health/dlt", () => Results.Ok(new {
    status = "declared-dlt-configuration",
    module = "BitcoinService",
    version = moduleVersion,
    universal_liquidity_ledger = new { config = ConfigState("ULL_ENDPOINT", "ULL_BASE_URL"), sync_status = (string?)null, broadcast_ready = (bool?)null },
    universal_banking_ledger = new { config = ConfigState("UBL_ENDPOINT", "UBL_BASE_URL"), sync_status = (string?)null, reconciliation_state = (string?)null },
    universal_asset_ledger = new { config = ConfigState("UAL_ENDPOINT", "UAL_BASE_URL"), sync_status = (string?)null, asset_tracking_state = (string?)null },
    universal_visibility = new { config = ConfigState("UV_ENDPOINT", "UV_BASE_URL"), sync_status = (string?)null, tracking_state = (string?)null },
    evidence_basis = "config reports only whether each ledger's endpoint environment key is set in this container. Every sync/readiness field is null because this endpoint contacts no ledger and reads no ledger state"
}));
app.MapGet("/health/payments", () => Results.Ok(new {
    status = "declared-payment-provider-configuration",
    module = "BitcoinService",
    version = moduleVersion,
    stripe = ConfigState("STRIPE_API_KEY", "STRIPE_SECRET_KEY"),
    wise = ConfigState("WISE_API_KEY"),
    okx = ConfigState("OKX_API_KEY"),
    binance = ConfigState("BINANCE_API_KEY"),
    coinbase = ConfigState("COINBASE_API_KEY"),
    vale = ConfigState("VALE_API_KEY"),
    kraken = ConfigState("KRAKEN_API_KEY"),
    ovex = ConfigState("OVEX_API_KEY"),
    vertofx = ConfigState("VERTOFX_API_KEY"),
    kore_pay = ConfigState("KOREPAY_API_KEY"),
    kore_pay_x = ConfigState("KOREPAYX_API_KEY"),
    evidence_basis = "credential-presence check against this container's environment only. CONFIGURED does NOT mean the credential is valid, the provider is reachable, webhooks are registered, or that settlement/trading/withdrawal is enabled - none of that is probed here"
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
                    module = "BitcoinService",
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
        module = "BitcoinService",
        version = moduleVersion,
        lickVariant,
        signer_available = lickSigner != null,
        audit_trail_available = auditTrail != null,
        declared_lick_variants = new[] {
            "DECLARED_STANDARD_LICK",
            "DECLARED_UV_LICK",
            "DECLARED_OMNIVIEW_LICK",
            "DECLARED_OMEGA_CELESTIAL_LICK",
            "DECLARED_OMEGA_ULTRA_PRIME_INFINITY_LICK",
            "DECLARED_SOVEREIGN_LICK",
            "DECLARED_LIQUIDITY_LICK",
            "DECLARED_SETTLEMENT_LICK"
        },
        authentication = new {
            required = !isAuthenticated,
            algorithm = "HMAC-SHA256",
            timestampHeader = "x-lick-ts",
            signatureHeader = "x-lick-sig",
            traceHeader = "x-sentinel-trace",
            variantHeader = "x-lick-variant",
            routeHeader = "x-krpt-route",
            signatureFormat = "hex",
            messageFormat = "body + newline + timestamp"
        },
        certification_ref = ConfiguredEnv("LICK_CERTIFICATION_REF"),
        evidence_basis = "authenticated is the real result of ILickSigner.Verify over the supplied x-lick-ts/x-lick-sig headers, and signer_available/audit_trail_available are measured DI resolution results. declared_lick_variants is a static build-time declaration - this endpoint does NOT verify that any listed variant is implemented, keyed or operational, and asserts no visibility, zero-trust or settlement guarantee. certification_ref is null unless supplied via LICK_CERTIFICATION_REF"
    });
});

app.Run();
