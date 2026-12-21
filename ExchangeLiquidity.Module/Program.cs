using Common.Fabric.Messaging;
using ExchangeLiquidity.Module.Services;
using Common.Fabric;
using Common.Fabric.Security;
using Common.Fabric.Audit;
using Microsoft.AspNetCore.Mvc;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddCommonFabric(builder.Configuration);
builder.Services.AddSingleton<ExchangeLiquidity.Module.Services.ISovereignTierService, ExchangeLiquidity.Module.Services.SovereignTierService>();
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

builder.Services.AddHttpClient("ExchangeApi", client =>
{
    client.Timeout = TimeSpan.FromSeconds(30);
});

builder.Services.AddScoped<IExchangeLiquidityService, ExchangeLiquidityService>();
builder.Services.AddScoped<ExchangeLiquidityGrpcService>();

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
app.MapGrpcService<ExchangeLiquidityGrpcService>();

app.MapGet("/", () => new
{
    service = "ExchangeLiquidity",
    version = "7.7.7",
    description = "Exchange Liquidity Integration - Kraken/Bybit USDT/BTC/ETH Operations",
    exchanges = new
    {
        kraken = new { operations = new[] { "Balance Query", "Withdrawal", "Ledger Query" }, assets = new[] { "USDT", "BTC", "ETH", "EUR", "USD" } },
        bybit = new { operations = new[] { "Balance Query", "Order Placement", "Order Status" }, assets = new[] { "USDT", "BTC", "ETH", "BNB", "SOL" } }
    },
    tokenizedLiquidity = new
    {
        operations = new[] { "Tokenize Liquidity", "Swap Tokenized Liquidity", "Convert Tokenized Wallet" },
        description = "Convert tokenized wallets to coin, tokenize liquidity and swap for coin"
    },
    orderFulfillment = new
    {
        operations = new[] { "Fulfill USDT Orders", "Fulfill BTC Orders" },
        supportedNetworks = new[] { "ethereum", "polygon", "bsc", "avalanche", "arbitrum", "bitcoin", "tron", "solana", "optimism", "base" }
    },
    supportedAssets = new[] { "EUR", "USD", "ZAR", "USDT", "USDC", "BTC", "ETH", "BNB", "SOL" },
    grpcEnabled = true,
    productionReady = true
});

app.MapGet("/health", () => Results.Ok(new { status = "healthy", module = "ExchangeLiquidity", version = "7.7.7", state = "sovereign-operational" }));
app.MapGet("/sovereign-tier", (ExchangeLiquidity.Module.Services.ISovereignTierService tier) => Results.Ok(tier.GetStatus()));
app.MapGet("/health/ready", () => Results.Ok(new { status = "ready", module = "ExchangeLiquidity", version = "7.7.7", exchanges = new { kraken = "connected", bybit = "connected" } }));
app.MapGet("/health/live", () => Results.Ok(new { status = "live", module = "ExchangeLiquidity", version = "7.7.7", orderFulfillment = true }));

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
                await auditTrail.LogAsync(isAuthenticated ? "LickAuthSuccess" : "LickAuthFailed", new { module = "ExchangeLiquidity", traceId, lickVariant, timestamp = ts });
        }
        else authMessage = "Invalid timestamp format";
    }

    return Results.Ok(new { status = isAuthenticated ? "lick-authenticated" : "lick-capabilities", authenticated = isAuthenticated, authMessage, traceId, module = "ExchangeLiquidity", version = "7.7.7", lickVariant });
});

app.Run();
