using KoreNet.Common.Eventing;
using KoreNet.Liquidity.Oracle.Adapters;
using KoreNet.Liquidity.Oracle.Services;
using OpenTelemetry.Resources;
using OpenTelemetry.Trace;
using Serilog;

var builder = WebApplication.CreateBuilder(args);

Log.Logger = new LoggerConfiguration()
    .ReadFrom.Configuration(builder.Configuration)
    .Enrich.WithProperty("Service", "Liquidity.Oracle")
    .WriteTo.Console()
    .CreateLogger();
builder.Host.UseSerilog();

builder.Services.AddOpenTelemetry()
    .WithTracing(t => t
        .SetResourceBuilder(ResourceBuilder.CreateDefault().AddService("Liquidity.Oracle"))
        .AddAspNetCoreInstrumentation()
        .AddOtlpExporter());

var sbConn = builder.Configuration["ServiceBus:ConnectionString"]
    ?? throw new InvalidOperationException("ServiceBus:ConnectionString is required");
builder.Services.AddKoreNetEventing(sbConn);
builder.Services.AddTeamsNotifier(o => builder.Configuration.GetSection("TeamsNotifier").Bind(o));

// Adapters
builder.Services.AddHttpClient<NostroAdapter>();
builder.Services.AddSingleton<ILiquidityAdapter, NostroAdapter>();
builder.Services.AddSingleton<ILiquidityAdapter, EvmWalletAdapter>();
builder.Services.AddSingleton<ILiquidityAdapter, BridgeContractAdapter>();
builder.Services.AddSingleton<ILiquidityAdapter, MintCapAdapter>();
builder.Services.AddSingleton<ILiquidityAdapter, KbtcReserveAdapter>();

builder.Services.AddSingleton<LiquidityOracleService>();
builder.Services.AddHostedService(sp => sp.GetRequiredService<LiquidityOracleService>());
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddOpenApi();

var app = builder.Build();

// Global error middleware
app.Use(async (ctx, next) =>
{
    var pub = ctx.RequestServices.GetRequiredService<IEventPublisher>();
    var log = (Microsoft.Extensions.Logging.ILogger)ctx.RequestServices.GetRequiredService<Microsoft.Extensions.Logging.ILogger<Program>>();
    var mw  = new ErrorEventMiddleware(next, pub, log, "Liquidity.Oracle", ServiceBusTopics.InfrastructureErrors);
    await mw.InvokeAsync(ctx);
});

app.MapOpenApi();

// GET /liquidity?net=...&asset=...
app.MapGet("/liquidity", async (
    string net,
    string asset,
    LiquidityOracleService svc,
    CancellationToken ct) =>
{
    var snap = await svc.GetSnapshotAsync(ct);
    var pos  = snap.Positions.Where(p => p.Net == net && p.Asset == asset);
    return Results.Ok(new { net, asset, positions = pos, snapshotVersion = snap.Version });
})
.WithName("GetLiquidity")
.Produces(200);

// GET /liquidity/snapshot
app.MapGet("/liquidity/snapshot", async (
    LiquidityOracleService svc,
    CancellationToken ct) =>
{
    var snap = await svc.GetSnapshotAsync(ct);
    return Results.Ok(snap);
})
.WithName("GetLiquiditySnapshot")
.Produces(200);

app.Run();
