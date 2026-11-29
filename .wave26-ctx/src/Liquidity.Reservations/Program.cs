using KoreNet.Common.Eventing;
using KoreNet.Liquidity.Reservations.Models;
using KoreNet.Liquidity.Reservations.Services;
using OpenTelemetry.Resources;
using OpenTelemetry.Trace;
using Serilog;
using StackExchange.Redis;

var builder = WebApplication.CreateBuilder(args);

Log.Logger = new LoggerConfiguration()
    .ReadFrom.Configuration(builder.Configuration)
    .Enrich.WithProperty("Service", "Liquidity.Reservations")
    .WriteTo.Console()
    .CreateLogger();
builder.Host.UseSerilog();

builder.Services.AddOpenTelemetry()
    .WithTracing(t => t
        .SetResourceBuilder(ResourceBuilder.CreateDefault().AddService("Liquidity.Reservations"))
        .AddAspNetCoreInstrumentation()
        .AddOtlpExporter());

var sbConn = builder.Configuration["ServiceBus:ConnectionString"]
    ?? throw new InvalidOperationException("ServiceBus:ConnectionString is required");
builder.Services.AddKoreNetEventing(sbConn);
builder.Services.AddTeamsNotifier(o => builder.Configuration.GetSection("TeamsNotifier").Bind(o));

var redisConn = builder.Configuration["Redis:ConnectionString"]
    ?? "korenet-redis.redis.cache.windows.net:6380,ssl=True,abortConnect=False";
builder.Services.AddSingleton<IConnectionMultiplexer>(_ =>
    ConnectionMultiplexer.Connect(redisConn));
builder.Services.AddSingleton<ReservationService>();

builder.Services.AddEndpointsApiExplorer();
builder.Services.AddOpenApi();

var app = builder.Build();

app.Use(async (ctx, next) =>
{
    var pub = ctx.RequestServices.GetRequiredService<IEventPublisher>();
    var log = (Microsoft.Extensions.Logging.ILogger)ctx.RequestServices.GetRequiredService<Microsoft.Extensions.Logging.ILogger<Program>>();
    var mw  = new ErrorEventMiddleware(next, pub, log, "Liquidity.Reservations", ServiceBusTopics.SettlementErrors);
    await mw.InvokeAsync(ctx);
});

app.MapOpenApi();

// POST /reserve
app.MapPost("/reserve", async (
    ReserveRequest req,
    ReservationService svc,
    CancellationToken ct) =>
{
    if (req.Amount <= 0) return Results.BadRequest("Amount must be > 0");
    if (req.TtlSeconds is < 1 or > 86400) return Results.BadRequest("TtlSeconds must be 1-86400");

    var (res, created) = await svc.ReserveAsync(req, ct);
    return created ? Results.Created($"/reservations/{res.Id}", res) : Results.Ok(res);
})
.WithName("Reserve")
.Produces<Reservation>(201)
.Produces<Reservation>(200)
.Produces(400);

// POST /release
app.MapPost("/release", async (
    ReleaseRequest req,
    ReservationService svc,
    CancellationToken ct) =>
{
    var res = await svc.ReleaseAsync(req, ct);
    return Results.Ok(res);
})
.WithName("Release")
.Produces<Reservation>(200)
.Produces(404);

// POST /extend
app.MapPost("/extend", async (
    ExtendRequest req,
    ReservationService svc,
    CancellationToken ct) =>
{
    var res = await svc.ExtendAsync(req, ct);
    return Results.Ok(res);
})
.WithName("Extend")
.Produces<Reservation>(200)
.Produces(404);

app.Run();
