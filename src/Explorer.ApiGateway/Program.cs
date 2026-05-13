using KoreNet.Common.Eventing;
using KoreNet.Explorer.ApiGateway.Models;
using OpenTelemetry.Resources;
using OpenTelemetry.Trace;
using Serilog;
using System.Collections.Concurrent;
using System.Net;
using System.Text.RegularExpressions;

var builder = WebApplication.CreateBuilder(args);

Log.Logger = new LoggerConfiguration()
    .ReadFrom.Configuration(builder.Configuration)
    .Enrich.WithProperty("Service", "Explorer.ApiGateway")
    .WriteTo.Console()
    .CreateLogger();
builder.Host.UseSerilog();

builder.Services.AddOpenTelemetry()
    .WithTracing(t => t
        .SetResourceBuilder(ResourceBuilder.CreateDefault().AddService("Explorer.ApiGateway"))
        .AddAspNetCoreInstrumentation()
        .AddOtlpExporter());

var sbConn = builder.Configuration["ServiceBus:ConnectionString"]
    ?? throw new InvalidOperationException("ServiceBus:ConnectionString is required");
builder.Services.AddKoreNetEventing(sbConn);
builder.Services.AddTeamsNotifier(o => builder.Configuration.GetSection("TeamsNotifier").Bind(o));

// Upstream EVM node / internal explorer URL
var nodeUrl = builder.Configuration["ExplorerUpstream:NodeUrl"] ?? "http://localhost:8545";
builder.Services.AddHttpClient("upstream", c => c.BaseAddress = new Uri(nodeUrl));

builder.Services.AddEndpointsApiExplorer();
builder.Services.AddOpenApi();

// API key validation
var apiKey = builder.Configuration["Explorer:ApiKey"];

var app = builder.Build();

app.Use(async (ctx, next) =>
{
    var pub = ctx.RequestServices.GetRequiredService<IEventPublisher>();
    var log = (Microsoft.Extensions.Logging.ILogger)ctx.RequestServices.GetRequiredService<Microsoft.Extensions.Logging.ILogger<Program>>();
    var mw  = new ErrorEventMiddleware(next, pub, log, "Explorer.ApiGateway", ServiceBusTopics.InfrastructureErrors);
    await mw.InvokeAsync(ctx);
});

// API key middleware — applied only to /api/ routes
app.Use(async (ctx, next) =>
{
    if (ctx.Request.Path.StartsWithSegments("/api") && apiKey is not null)
    {
        var provided = ctx.Request.Query["apikey"].ToString();
        if (string.IsNullOrEmpty(provided) || !string.Equals(provided, apiKey, StringComparison.Ordinal))
        {
            ctx.Response.StatusCode = (int)HttpStatusCode.Unauthorized;
            await ctx.Response.WriteAsJsonAsync(new { status = "0", message = "Invalid API key", result = "" });
            return;
        }
    }
    await next(ctx);
});

app.MapOpenApi();

// ── In-memory EVM state registries ──────────────────────────────────────────
// address (lower) → ordered list of transactions
var txRegistry     = new ConcurrentDictionary<string, List<EtherscanTx>>(StringComparer.OrdinalIgnoreCase);
// (contractAddress lower, holderAddress lower) → raw token units as string
var tokenBalances  = new ConcurrentDictionary<(string contract, string holder), string>(
    EqualityComparer<(string, string)>.Default);
// monotonically increasing block counter (in-memory, starts at 0)
var blockCounter   = new BlockCounter();

// ── Admin write endpoints (internal use, not Etherscan-compatible) ───────────
// POST /internal/tx — register a transaction into the in-memory index
app.MapPost("/internal/tx", (EtherscanTx tx) =>
{
    if (string.IsNullOrWhiteSpace(tx.From) || string.IsNullOrWhiteSpace(tx.Hash))
        return Results.BadRequest(new { Error = "tx.From and tx.Hash are required." });
    var bucket = txRegistry.GetOrAdd(tx.From.ToLowerInvariant(), _ => new List<EtherscanTx>());
    lock (bucket) { bucket.Add(tx); }
    if (!string.IsNullOrWhiteSpace(tx.To))
    {
        var toBucket = txRegistry.GetOrAdd(tx.To.ToLowerInvariant(), _ => new List<EtherscanTx>());
        lock (toBucket) { toBucket.Add(tx); }
    }
    return Results.Created($"/internal/tx/{tx.Hash}", new { tx.Hash });
});

// POST /internal/tokenbalance — set token balance for a holder
app.MapPost("/internal/tokenbalance", (TokenBalanceWriteRequest req) =>
{
    if (string.IsNullOrWhiteSpace(req.ContractAddress) || string.IsNullOrWhiteSpace(req.HolderAddress))
        return Results.BadRequest(new { Error = "ContractAddress and HolderAddress are required." });
    tokenBalances[(req.ContractAddress.ToLowerInvariant(), req.HolderAddress.ToLowerInvariant())] = req.BalanceRaw;
    return Results.Ok(new { req.ContractAddress, req.HolderAddress, req.BalanceRaw });
});

// POST /internal/block/increment — advance the block counter
app.MapPost("/internal/block/increment", () =>
{
    var n = blockCounter.Increment();
    return Results.Ok(new { blockNumber = n, hex = $"0x{n:X}" });
});

// ---- Etherscan-compatible proxy endpoints ----

// GET /api?module=account&action=txlist&address={address}
app.MapGet("/api", (
    HttpContext ctx) =>
{
    var module   = ctx.Request.Query["module"].ToString();
    var action   = ctx.Request.Query["action"].ToString();
    var address  = ctx.Request.Query["address"].ToString();
    var contract = ctx.Request.Query["contractaddress"].ToString();

    return (module, action) switch
    {
        ("account", "txlist") =>
            HandleTxList(address, txRegistry),

        ("account", "tokenbalance") =>
            HandleTokenBalance(contract, address, tokenBalances),

        ("proxy", "eth_blockNumber") =>
            Results.Ok(new BlockNumberResponse { Result = $"0x{blockCounter.Current:X}" }),

        _ => Results.Ok(new { status = "0", message = $"Unsupported: {module}/{action}", result = "" })
    };
})
.WithName("EtherscanApi")
.Produces(200)
.ExcludeFromDescription(); // listed via OpenAPI /openapi.json only

// GET /health
app.MapGet("/health", () => Results.Ok(new { status = "healthy", service = "Explorer.ApiGateway" }))
.WithName("Health");

app.Run();

// ── Helpers ─────────────────────────────────────────────────────────────────

static IResult HandleTxList(string address, ConcurrentDictionary<string, List<EtherscanTx>> registry)
{
    if (string.IsNullOrWhiteSpace(address))
        return Results.BadRequest(new { status = "0", message = "address parameter required", result = "" });

    if (!Regex.IsMatch(address, @"^0x[0-9a-fA-F]{40}$"))
        return Results.BadRequest(new { status = "0", message = "address must be a valid 20-byte hex address (0x…)", result = "" });

    if (!registry.TryGetValue(address.ToLowerInvariant(), out var bucket))
        return Results.Ok(new AddressTransactionsResponse { Result = [] });

    List<EtherscanTx> snapshot;
    lock (bucket) { snapshot = bucket.ToList(); }
    return Results.Ok(new AddressTransactionsResponse { Result = snapshot });
}

static IResult HandleTokenBalance(string contract, string holder,
    ConcurrentDictionary<(string contract, string holder), string> balances)
{
    if (string.IsNullOrWhiteSpace(contract) || string.IsNullOrWhiteSpace(holder))
        return Results.BadRequest(new { status = "0", message = "contractaddress and address parameters required", result = "" });

    if (!Regex.IsMatch(contract, @"^0x[0-9a-fA-F]{40}$") || !Regex.IsMatch(holder, @"^0x[0-9a-fA-F]{40}$"))
        return Results.BadRequest(new { status = "0", message = "contractaddress and address must be valid 20-byte hex addresses", result = "" });

    var key = (contract.ToLowerInvariant(), holder.ToLowerInvariant());
    var raw = balances.TryGetValue(key, out var v) ? v : "0";
    return Results.Ok(new TokenBalanceResponse { Result = raw });
}

// ── Supporting types ─────────────────────────────────────────────────────────

sealed class BlockCounter
{
    private long _current = 0;
    public long Current => Interlocked.Read(ref _current);
    public long Increment() => Interlocked.Increment(ref _current);
}

record TokenBalanceWriteRequest(string ContractAddress, string HolderAddress, string BalanceRaw);
