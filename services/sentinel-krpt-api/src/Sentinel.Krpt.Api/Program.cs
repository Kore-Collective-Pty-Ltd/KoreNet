using System.Text.Json;
using Sentinel.Krpt.Api.Models;
using Sentinel.Krpt.Api.Services;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddSingleton<IKrptIngestStore, PostgresKrptIngestStore>();

builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen();

// Configure JSON to use camelCase to match OmniView's output
builder.Services.ConfigureHttpJsonOptions(options =>
{
    options.SerializerOptions.PropertyNamingPolicy = JsonNamingPolicy.CamelCase;
});

var app = builder.Build();

if (app.Environment.IsDevelopment())
{
    app.UseSwagger();
    app.UseSwaggerUI();
}

app.MapGet("/health", () => Results.Ok(new { status = "ok", service = "Sentinel.Krpt.Api", version = "v1" }));

app.MapPost("/api/krpt/ingest", async (KrptTriggerDto trigger, IKrptIngestStore store, ILogger<Program> logger, CancellationToken ct) =>
{
    var evt = new KrptEvent
    {
        Id = Guid.NewGuid(),
        Name = trigger.Name,
        Severity = trigger.Severity,
        RaisedAtUtc = trigger.RaisedAtUtc == default ? DateTime.UtcNow : trigger.RaisedAtUtc,
        SourceSystem = trigger.SourceSystem,
        PayloadJson = trigger.PayloadJson,
        IngestedAtUtc = DateTime.UtcNow
    };

    await store.AddAsync(evt, ct);
    
    logger.LogInformation("Ingested KRPT event {EventId} - {Name} with severity {Severity}", 
        evt.Id, evt.Name, evt.Severity);

    return Results.Ok(new { id = evt.Id, status = "ingested" });
});

app.MapGet("/api/krpt/recent", async (IKrptIngestStore store, int? take, CancellationToken ct) =>
{
    var events = await store.GetRecentAsync(take ?? 100, ct);
    return Results.Ok(events);
});

app.Run();
