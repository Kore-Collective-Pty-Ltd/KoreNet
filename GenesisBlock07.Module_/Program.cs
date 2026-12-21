using Common.Fabric.Messaging;
using GenesisBlock07.Module;
using GenesisBlock07.Module.Services;
using Common.Fabric;
using Common.Fabric.Security;
using Common.Fabric.Audit;
using Microsoft.AspNetCore.Mvc;

var builder = WebApplication.CreateBuilder(args);

// Add Common Fabric services
builder.Services.AddCommonFabric(builder.Configuration);

// Add gRPC services
builder.Services.AddGrpc();
builder.Services.AddGrpcReflection();

// Add controllers
builder.Services.AddControllers();
builder.Services.AddHealthChecks();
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

// Add GenesisBlock07 module services
builder.Services.AddScoped<IGenesisBlock07Service, GenesisBlock07Service>();
builder.Services.AddScoped<GenesisBlock07GrpcService>();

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
app.UseSwagger();
app.UseSwaggerUI();
app.UseHttpsRedirection();
app.UseAuthorization();
app.MapControllers();

// Map gRPC services
app.MapGrpcReflectionService();
app.MapGrpcService<GenesisBlock07GrpcService>();

app.MapGet("/", (IConfiguration configuration) =>
{
    bool verified;
    try { verified = GenesisAnchorState(configuration) != null; }
    catch { verified = false; }
    return new
    {
    service = "GenesisBlock07",
    version = "7.7.7",
    description = "Sovereign Genesis Block 07 - Day Zero anchor for unified global ledger",
    features = new[]
    {
        "Genesis Block Creation", "Epoch Sealing", "3-of-3 Multi-Sig Signatory Chain",
        "Ledger Anchoring (M0-M4)", "Money Supply Layer Initialization",
        "LICK-Signed Operations", "KoreChain Tamper-Proof Anchoring"
    },
    roles = new[] { "Commander", "Operator", "Treasurer" },
    moneySupplyLayers = new[] { "M0", "M1", "M2", "M3", "M4" },
    declaration = GenesisDeclaration.Manifest,
    grpcEnabled = true,
    productionReady = verified
    };
});

// The October 31, 2008 Declaration — read-only provenance manifest. Every genesis
// anchor payload carries this lineage (see GenesisBlock07Service.CreateGenesisBlockAsync).
app.MapGet("/genesis/declaration", () => Results.Ok(GenesisDeclaration.Manifest));

// Health Endpoints — state reflects ledger.genesis_anchors, the durable
// evidence registry. An anchor row only exists after a sealed Block07 pack
// has passed canonical verification (B07-01..B07-19), so its presence is the
// authoritative verified signal. Fail-closed: DB unreachable or no row means
// unverified, never guessed.
static object? GenesisAnchorState(IConfiguration configuration)
{
    var connectionString =
        configuration.GetConnectionString("FabricDb")
        ?? configuration.GetConnectionString("KoreNetDb")
        ?? configuration.GetConnectionString("Default");
    if (string.IsNullOrWhiteSpace(connectionString))
    {
        return null;
    }
    using var connection = new Microsoft.Data.SqlClient.SqlConnection(connectionString)
    {
        // Short timeout: health must never hang on a wedged pool.
    };
    connection.Open();
    using var command = connection.CreateCommand();
    command.CommandTimeout = 5;
    command.CommandText =
        "SELECT TOP 1 anchor_hash, blockchain_block_number, blockchain_tx_hash, created_at " +
        "FROM ledger.genesis_anchors " +
        "WHERE anchor_type = 'block07-genesis' AND anchor_hash IS NOT NULL " +
        "ORDER BY created_at DESC";
    using var reader = command.ExecuteReader();
    if (!reader.Read())
    {
        return null;
    }
    return new
    {
        commitment = Convert.ToString(reader["anchor_hash"]),
        blockchainBlock = reader["blockchain_block_number"] is long b ? b : (long?)null,
        blockchainTxHash = Convert.ToString(reader["blockchain_tx_hash"]),
        anchoredAtUtc = reader["created_at"] is DateTime t ? t.ToString("O") : null,
    };
}

app.MapGet("/health", (IConfiguration configuration) =>
{
    object? anchor;
    try
    {
        anchor = GenesisAnchorState(configuration);
    }
    catch
    {
        anchor = null;
    }
    var verified = anchor != null;
    return Results.Ok(new
    {
        status = "healthy",
        module = "GenesisBlock07",
        version = "7.7.7",
        state = verified ? "verified" : "unverified",
        anchor,
        productionReady = verified
    });
});
app.MapGet("/health/ready", (IConfiguration configuration) =>
{
    object? anchor;
    try
    {
        anchor = GenesisAnchorState(configuration);
    }
    catch
    {
        anchor = null;
    }
    if (anchor != null)
    {
        return Results.Ok(new
        {
            status = "ready",
            module = "GenesisBlock07",
            version = "7.7.7",
            state = "verified",
            anchor,
            productionReady = true
        });
    }
    return Results.Problem(
        statusCode: StatusCodes.Status503ServiceUnavailable,
        title: "Genesis readiness unresolved",
        detail: "No verified Block07 anchor found in ledger.genesis_anchors.",
        extensions: new Dictionary<string, object?>
    {
        ["module"] = "GenesisBlock07",
        ["productionReady"] = false,
        ["code"] = "GENESIS_EVIDENCE_UNRESOLVED"
    });
});
app.MapGet("/health/live", () => Results.Ok(new
{
    status = "live",
    module = "GenesisBlock07",
    version = "7.7.7",
    genesisMode = true
}));

// LICK Authentication Endpoint
app.MapGet("/health/lick", async (HttpContext context, [FromServices] ILickSigner? lickSigner, [FromServices] IAuditTrail? auditTrail) =>
{
    var traceId = $"TRACE-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
    var timestamp = context.Request.Headers["x-lick-ts"].FirstOrDefault();
    var signature = context.Request.Headers["x-lick-sig"].FirstOrDefault();
    var lickVariant = context.Request.Headers["x-lick-variant"].FirstOrDefault() ?? "standard";

    context.Response.Headers["x-sentinel-trace"] = traceId;

    var isAuthenticated = false;
    var authMessage = "LICK authentication required";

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
                    module = "GenesisBlock07",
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

    return Results.Ok(new
    {
        status = isAuthenticated ? "lick-authenticated" : "lick-capabilities",
        authenticated = isAuthenticated,
        authMessage,
        traceId,
        module = "GenesisBlock07",
        version = "7.7.7",
        lickVariant
    });
});

app.Run();
