using Common.Fabric.Messaging;
using MoneySupply.Module.Services;
using Common.Fabric;
using Common.Fabric.Security;
using Common.Fabric.Audit;
using Microsoft.AspNetCore.Mvc;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddCommonFabric(builder.Configuration);
builder.Services.AddGrpc();
builder.Services.AddGrpcReflection();
builder.Services.AddControllers();
builder.Services.AddHealthChecks();
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen(c =>
{
    var xmlFile = $"{System.Reflection.Assembly.GetExecutingAssembly().GetName().Name}.xml";
    var xmlPath = Path.Combine(AppContext.BaseDirectory, xmlFile);
    if (File.Exists(xmlPath)) c.IncludeXmlComments(xmlPath, includeControllerXmlComments: true);
});

builder.Services.AddScoped<IMoneySupplyService, MoneySupplyService>();
builder.Services.AddScoped<MoneySupplyGrpcService>();

builder.WebHost.ConfigureKestrel(options =>
{
    options.ListenAnyIP(8080, lo => lo.Protocols = Microsoft.AspNetCore.Server.Kestrel.Core.HttpProtocols.Http1);
    options.ListenAnyIP(50051, lo => lo.Protocols = Microsoft.AspNetCore.Server.Kestrel.Core.HttpProtocols.Http2);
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

app.UseSwagger();
app.UseSwaggerUI();
app.UseHttpsRedirection();
app.UseAuthorization();
app.MapControllers();

app.MapGrpcReflectionService();
app.MapGrpcService<MoneySupplyGrpcService>();

app.MapGet("/", () => new
{
    service = "MoneySupply",
    version = "7.7.7",
    description = "Unified Money Supply (M0-M4) with Great Wall.AI liquidity sculpting",
    layers = new
    {
        M0 = "Physical cash + central bank reserves (Atomic Tokens)",
        M1 = "M0 + demand deposits + checking accounts (high-velocity)",
        M2 = "M1 + savings deposits + money market funds",
        M3 = "M2 + large time deposits + institutional money market",
        M4 = "M3 + broad liquidity (commercial paper, T-bills, repos)"
    },
    supportedCurrencies = new[] { "EUR", "USD", "ZAR", "USDT", "USDC", "BTC", "ETH", "BNB", "SOL" },
    sculptingModes = new[] { "REBALANCE", "EXPAND", "CONTRACT", "VELOCITY_TARGET", "RESERVE_ADJUST" },
    features = new[]
    {
        "Atomic Token Minting/Burning", "Cross-Layer Transfers",
        "Great Wall.AI Real-Time Liquidity Sculpting", "Velocity Metrics",
        "Multiplier Effect Calculations", "Supply Reconciliation"
    },
    grpcEnabled = true,
    productionReady = true
});

app.MapGet("/health", () => Results.Ok(new { status = "healthy", module = "MoneySupply", version = "7.7.7", state = "sovereign-operational" }));
app.MapGet("/health/ready", () => Results.Ok(new { status = "ready", module = "MoneySupply", version = "7.7.7", greatWallAi = "active" }));
app.MapGet("/health/live", () => Results.Ok(new { status = "live", module = "MoneySupply", version = "7.7.7", liquiditySculpting = true }));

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
                await auditTrail.LogAsync(isAuthenticated ? "LickAuthSuccess" : "LickAuthFailed", new { module = "MoneySupply", traceId, lickVariant, timestamp = ts });
        }
        else authMessage = "Invalid timestamp format";
    }

    return Results.Ok(new { status = isAuthenticated ? "lick-authenticated" : "lick-capabilities", authenticated = isAuthenticated, authMessage, traceId, module = "MoneySupply", version = "7.7.7", lickVariant });
});

app.Run();
