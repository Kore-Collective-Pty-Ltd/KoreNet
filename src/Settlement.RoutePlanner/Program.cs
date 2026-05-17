using KoreNet.Common.Eventing;
using KoreNet.Settlement.RoutePlanner.Policies;
using KoreNet.Settlement.RoutePlanner.Services;
using OpenTelemetry.Resources;
using OpenTelemetry.Trace;
using Serilog;

var builder = WebApplication.CreateBuilder(args);

Log.Logger = new LoggerConfiguration()
    .ReadFrom.Configuration(builder.Configuration)
    .Enrich.WithProperty("Service", "Settlement.RoutePlanner")
    .WriteTo.Console()
    .CreateLogger();

builder.Host.UseSerilog();

// OpenTelemetry tracing
builder.Services.AddOpenTelemetry()
    .WithTracing(tracing => tracing
        .SetResourceBuilder(ResourceBuilder.CreateDefault().AddService("Settlement.RoutePlanner"))
        .AddAspNetCoreInstrumentation()
        .AddOtlpExporter());

// Eventing
var sbConn = builder.Configuration["ServiceBus:ConnectionString"]
    ?? throw new InvalidOperationException("ServiceBus:ConnectionString is required");
builder.Services.AddKoreNetEventing(sbConn);
builder.Services.AddTeamsNotifier(opts =>
    builder.Configuration.GetSection("TeamsNotifier").Bind(opts));

// Routing policies (registered in order)
builder.Services.AddSingleton<IRoutingPolicy, SanctionsRiskTierPolicy>();
builder.Services.AddSingleton<IRoutingPolicy, ProviderHealthPolicy>();
builder.Services.AddSingleton<IRoutingPolicy, CutoffWindowPolicy>();

// Services
builder.Services.AddSingleton<ILiquiditySnapshotProvider, HttpLiquiditySnapshotProvider>();
builder.Services.AddSingleton<RoutePlannerService>();
builder.Services.AddHttpClient();

builder.Services.AddEndpointsApiExplorer();
builder.Services.AddOpenApi();

var app = builder.Build();

// Global error event middleware — catches anything that slips past handlers
app.Use(async (ctx, next) =>
{
    var publisher = ctx.RequestServices.GetRequiredService<IEventPublisher>();
    var log       = (Microsoft.Extensions.Logging.ILogger)ctx.RequestServices.GetRequiredService<Microsoft.Extensions.Logging.ILogger<Program>>();
    var mw = new ErrorEventMiddleware(
        next, publisher, log, "Settlement.RoutePlanner", ServiceBusTopics.SettlementErrors);
    await mw.InvokeAsync(ctx);
});

app.MapOpenApi();

// POST /route
app.MapPost("/route", async (
    KoreNet.Settlement.RoutePlanner.Models.TxIntent intent,
    RoutePlannerService planner,
    CancellationToken ct) =>
{
    var decision = await planner.PlanAsync(intent, ct);
    return Results.Ok(decision);
})
.WithName("PlanRoute")
.Produces<KoreNet.Settlement.RoutePlanner.Models.RouteDecision>(200)
.Produces(400);

app.Run();
