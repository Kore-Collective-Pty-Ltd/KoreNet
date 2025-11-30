using OmniView.Core.Models;
using OmniView.Core.Services;
using OmniView.Krpt.Services;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddSingleton<IVisibilityService, VisibilityService>();
builder.Services.AddSingleton<ISsiMappingService, SsiMappingService>();
builder.Services.AddSingleton<IKoreIdTranslator, KoreIdTranslator>();
builder.Services.AddSingleton<IVisibilityRepairEngine, VisibilityRepairEngine>();

var sentinelEndpoint = Environment.GetEnvironmentVariable("SENTINEL_KRPT_ENDPOINT")
    ?? builder.Configuration["Sentinel:KrptEndpoint"];
var sentinelIngestKey = Environment.GetEnvironmentVariable("SENTINEL_KRPT_INGEST_KEY")
    ?? builder.Configuration["Sentinel:KrptIngestKey"];

if (!string.IsNullOrWhiteSpace(sentinelEndpoint))
{
    var forwarderOptions = new KrptSentinelForwarderOptions
    {
        Endpoint = sentinelEndpoint,
        IngestKey = sentinelIngestKey
    };

    builder.Services.AddHttpClient<IKrptSentinelForwarder, HttpKrptSentinelForwarder>(client =>
    {
        client.Timeout = TimeSpan.FromSeconds(30);
    })
    .ConfigureHttpClient((sp, client) => { })
    .AddTypedClient((httpClient, sp) =>
    {
        var logger = sp.GetService<Microsoft.Extensions.Logging.ILogger<HttpKrptSentinelForwarder>>();
        return new HttpKrptSentinelForwarder(httpClient, forwarderOptions, logger);
    });
}
else
{
    builder.Services.AddSingleton<IKrptSentinelForwarder, NullKrptSentinelForwarder>();
}

builder.Services.AddSingleton<IKrptPublisher, KrptPublisher>();

builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen();

var app = builder.Build();

if (app.Environment.IsDevelopment())
{
    app.UseSwagger();
    app.UseSwaggerUI();
}

app.MapGet("/health", () => Results.Ok(new { status = "ok", service = "OmniView.Api", version = "v2" }));

app.MapGet("/api/visibility", async (IVisibilityService svc, int take) =>
{
    var result = await svc.GetRecentAsync(take <= 0 ? 100 : take);
    return Results.Ok(result);
});

app.MapPost("/api/visibility", async (IVisibilityService svc, VisibilityRecord record) =>
{
    record.TimestampUtc = record.TimestampUtc == default ? DateTime.UtcNow : record.TimestampUtc;
    var saved = await svc.AddOrUpdateAsync(record);
    return Results.Ok(saved);
});

app.MapGet("/api/visibility/repair-plan", async (IVisibilityRepairEngine engine, CancellationToken ct) =>
{
    var plan = await engine.BuildRepairPlanAsync(ct);
    return Results.Ok(plan);
});

app.MapPost("/api/krpt/visibility-repair", async (IKrptPublisher publisher, CancellationToken ct) =>
{
    var triggers = await publisher.RaiseVisibilityRepairAsync(ct);
    return Results.Ok(triggers);
});

app.MapGet("/api/ssi", (ISsiMappingService svc) =>
{
    var all = svc.GetAll();
    return Results.Ok(all);
});

app.MapGet("/api/ssi/from-koreid", (string koreId, IKoreIdTranslator translator) =>
{
    var ssi = translator.TranslateKoreIdToSsi(koreId);
    return ssi is null ? Results.NotFound() : Results.Ok(ssi);
});

app.Run();
