using KoreNet.Common.Eventing;
using KoreNet.Settlement.StateMachine.Models;
using KoreNet.Settlement.StateMachine.Services;
using OpenTelemetry.Resources;
using OpenTelemetry.Trace;
using Serilog;

var builder = WebApplication.CreateBuilder(args);

Log.Logger = new LoggerConfiguration()
    .ReadFrom.Configuration(builder.Configuration)
    .Enrich.WithProperty("Service", "Settlement.StateMachine")
    .WriteTo.Console()
    .CreateLogger();
builder.Host.UseSerilog();

builder.Services.AddOpenTelemetry()
    .WithTracing(t => t
        .SetResourceBuilder(ResourceBuilder.CreateDefault().AddService("Settlement.StateMachine"))
        .AddAspNetCoreInstrumentation()
        .AddOtlpExporter());

var sbConn = builder.Configuration["ServiceBus:ConnectionString"]
    ?? throw new InvalidOperationException("ServiceBus:ConnectionString is required");
builder.Services.AddKoreNetEventing(sbConn);
builder.Services.AddTeamsNotifier(o => builder.Configuration.GetSection("TeamsNotifier").Bind(o));

builder.Services.AddSingleton<ISettlementRepository, PostgresSettlementRepository>();
builder.Services.AddSingleton<SettlementStateMachineService>();

builder.Services.AddEndpointsApiExplorer();
builder.Services.AddOpenApi();

var app = builder.Build();

app.Use(async (ctx, next) =>
{
    var pub = ctx.RequestServices.GetRequiredService<IEventPublisher>();
    var log = (Microsoft.Extensions.Logging.ILogger)ctx.RequestServices.GetRequiredService<Microsoft.Extensions.Logging.ILogger<Program>>();
    var mw  = new ErrorEventMiddleware(next, pub, log, "Settlement.StateMachine", ServiceBusTopics.SettlementErrors);
    await mw.InvokeAsync(ctx);
});

app.MapOpenApi();

// POST /settlements — create a new settlement record
app.MapPost("/settlements", async (
    CreateSettlementRequest req,
    SettlementStateMachineService svc,
    CancellationToken ct) =>
{
    var record = await svc.CreateAsync(req.TxIntentId, req.RouteDecisionId, req.CorrelationId, ct);
    return Results.Created($"/settlements/{record.Id}", record);
})
.WithName("CreateSettlement")
.Produces<SettlementRecord>(201);

// POST /settlements/{id}/transition — drive a state transition
app.MapPost("/settlements/{id}/transition", async (
    string id,
    TransitionRequest req,
    SettlementStateMachineService svc,
    CancellationToken ct) =>
{
    if (!Enum.TryParse<SettlementState>(req.TargetState, true, out var target))
        return Results.BadRequest($"Unknown state: {req.TargetState}");

    var record = await svc.TransitionAsync(id, target, req.Reason, req.FailureCode, ct);
    return Results.Ok(record);
})
.WithName("TransitionSettlement")
.Produces<SettlementRecord>(200)
.Produces(400)
.Produces(404);

// GET /settlements/{id}
app.MapGet("/settlements/{id}", async (
    string id,
    ISettlementRepository repo,
    CancellationToken ct) =>
{
    var record = await repo.GetAsync(id, ct);
    return record is null ? Results.NotFound() : Results.Ok(record);
})
.WithName("GetSettlement")
.Produces<SettlementRecord>(200)
.Produces(404);

// GET /finality-policies
app.MapGet("/finality-policies", () =>
    Results.Ok(DefaultFinalityPolicies.All))
.WithName("GetFinalityPolicies")
.Produces<IReadOnlyList<FinalityPolicy>>(200);

app.Run();

// -------- Request DTOs --------
record CreateSettlementRequest(string TxIntentId, string RouteDecisionId, string? CorrelationId);
record TransitionRequest(string TargetState, string? Reason, string? FailureCode);
