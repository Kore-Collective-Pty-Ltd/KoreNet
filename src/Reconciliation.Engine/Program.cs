using KoreNet.Common.Eventing;
using KoreNet.Reconciliation.Engine;
using KoreNet.Reconciliation.Engine.Models;
using KoreNet.Reconciliation.Engine.Services;
using OpenTelemetry.Resources;
using OpenTelemetry.Trace;
using Serilog;

var builder = WebApplication.CreateBuilder(args);

Log.Logger = new LoggerConfiguration()
    .ReadFrom.Configuration(builder.Configuration)
    .Enrich.WithProperty("Service", "Reconciliation.Engine")
    .WriteTo.Console()
    .CreateLogger();
builder.Host.UseSerilog();

builder.Services.AddOpenTelemetry()
    .WithTracing(t => t
        .SetResourceBuilder(ResourceBuilder.CreateDefault().AddService("Reconciliation.Engine"))
        .AddAspNetCoreInstrumentation()
        .AddOtlpExporter());

var sbConn = builder.Configuration["ServiceBus:ConnectionString"]
    ?? throw new InvalidOperationException("ServiceBus:ConnectionString is required");
builder.Services.AddKoreNetEventing(sbConn);
builder.Services.AddTeamsNotifier(o => builder.Configuration.GetSection("TeamsNotifier").Bind(o));

builder.Services.AddSingleton<IReconciliationRepository, PostgresReconciliationRepository>();
builder.Services.AddSingleton<ReconciliationEngineService>();

// Background sweep for stale unmatched entries
builder.Services.AddHostedService<ReconciliationSweepWorker>();

builder.Services.AddEndpointsApiExplorer();
builder.Services.AddOpenApi();

var app = builder.Build();

app.Use(async (ctx, next) =>
{
    var pub = ctx.RequestServices.GetRequiredService<IEventPublisher>();
    var log = (Microsoft.Extensions.Logging.ILogger)ctx.RequestServices.GetRequiredService<Microsoft.Extensions.Logging.ILogger<Program>>();
    var mw  = new ErrorEventMiddleware(next, pub, log, "Reconciliation.Engine", ServiceBusTopics.SettlementErrors);
    await mw.InvokeAsync(ctx);
});

app.MapOpenApi();

// POST /entries — ingest a ledger entry
app.MapPost("/entries", async (
    IngestLedgerEntryRequest req,
    ReconciliationEngineService svc,
    CancellationToken ct) =>
{
    var entry = await svc.IngestAsync(req, ct);
    return Results.Created($"/entries/{entry.Id}", entry);
})
.WithName("IngestEntry")
.Produces<LedgerEntry>(201);

// GET /entries/{id}
app.MapGet("/entries/{id}", async (
    string id, IReconciliationRepository repo, CancellationToken ct) =>
{
    var entry = await repo.GetEntryAsync(id, ct);
    return entry is null ? Results.NotFound() : Results.Ok(entry);
})
.WithName("GetEntry")
.Produces<LedgerEntry>(200)
.Produces(404);

// GET /exceptions — list unresolved reconciliation exceptions
app.MapGet("/exceptions", async (
    IReconciliationRepository repo, CancellationToken ct) =>
{
    var excs = await repo.GetUnresolvedExceptionsAsync(ct);
    return Results.Ok(excs);
})
.WithName("GetExceptions")
.Produces<IReadOnlyList<ReconciliationException>>(200);

app.Run();
