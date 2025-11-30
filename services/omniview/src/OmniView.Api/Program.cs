using OmniView.Core.Models;
using OmniView.Core.Services;
using OmniView.Krpt.Services;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddSingleton<IVisibilityService, VisibilityService>();
builder.Services.AddSingleton<ISsiMappingService, SsiMappingService>();
builder.Services.AddSingleton<IKoreIdTranslator, KoreIdTranslator>();
builder.Services.AddSingleton<IVisibilityRepairEngine, VisibilityRepairEngine>();

// Register KRPT Event Publisher based on configuration
// Priority: ServiceBus > LogOnly > NoOp
var serviceBusConnection = Environment.GetEnvironmentVariable("KRPT_SERVICEBUS_CONNECTION")
    ?? builder.Configuration.GetValue<string>("KRPT:ServiceBusConnection");
var serviceBusEntity = Environment.GetEnvironmentVariable("KRPT_SERVICEBUS_ENTITY")
    ?? builder.Configuration.GetValue<string>("KRPT:ServiceBusEntity");

if (!string.IsNullOrWhiteSpace(serviceBusConnection))
{
    // Service Bus connection configured - use real publisher
    builder.Services.AddSingleton<IKrptEventPublisher, ServiceBusKrptEventPublisher>();
}
else if (string.Equals(serviceBusEntity, "LOG_ONLY", StringComparison.OrdinalIgnoreCase))
{
    // LOG_ONLY mode - log triggers without sending to Service Bus
    builder.Services.AddSingleton<IKrptEventPublisher, LogOnlyKrptEventPublisher>();
}
else
{
    // No configuration - use no-op publisher (default for local dev)
    builder.Services.AddSingleton<IKrptEventPublisher, NoOpKrptEventPublisher>();
}

// Register KRPT KoreChain Anchor based on configuration
var koreChainGatewayUrl = Environment.GetEnvironmentVariable("KORECHAIN_GATEWAY_URL")
    ?? builder.Configuration.GetValue<string>("KoreChain:GatewayUrl");

if (!string.IsNullOrWhiteSpace(koreChainGatewayUrl))
{
    // KoreChain gateway configured - use real anchor with HttpClient
    builder.Services.AddHttpClient<IKrptKoreChainAnchor, KoreChainKrptAnchor>(client =>
    {
        client.BaseAddress = new Uri(koreChainGatewayUrl);
        client.Timeout = TimeSpan.FromSeconds(30);
    });
}
else
{
    // No configuration - use no-op anchor (default for local dev)
    builder.Services.AddSingleton<IKrptKoreChainAnchor, NoOpKoreChainAnchor>();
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
