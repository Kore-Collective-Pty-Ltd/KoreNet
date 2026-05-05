using KoreNet.Common.Eventing;
using KoreNet.Explorer.ApiGateway.Models;
using OpenTelemetry.Resources;
using OpenTelemetry.Trace;
using Serilog;
using System.Net;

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
    var log = (ILogger)ctx.RequestServices.GetRequiredService<ILogger<Program>>();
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

// ---- Etherscan-compatible proxy endpoints ----

// GET /api?module=account&action=txlist&address={address}
app.MapGet("/api", async (
    HttpContext ctx,
    IHttpClientFactory factory,
    CancellationToken ct) =>
{
    var module  = ctx.Request.Query["module"].ToString();
    var action  = ctx.Request.Query["action"].ToString();
    var address = ctx.Request.Query["address"].ToString();

    return (module, action) switch
    {
        ("account", "txlist") => Results.Ok(new AddressTransactionsResponse
        {
            Result = []  // TODO: proxy to upstream node / internal indexer
        }),
        ("account", "tokenbalance") => Results.Ok(new TokenBalanceResponse
        {
            Result = "0"  // TODO: proxy to upstream node
        }),
        ("proxy", "eth_blockNumber") => Results.Ok(new BlockNumberResponse
        {
            Result = "0x0"  // TODO: proxy to upstream node
        }),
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
