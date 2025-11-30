using Microsoft.AspNetCore.Components;
using Microsoft.AspNetCore.Components.Web;
using Microsoft.AspNetCore.Mvc;
using Sentinel.OmniView.Console.Models;
using Sentinel.OmniView.Console.Services;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddRazorPages();
builder.Services.AddServerSideBlazor();

builder.Services.AddSingleton<IKrptEventStore, InMemoryKrptEventStore>();

builder.Services.AddHttpClient<OmniViewClient>(client =>
{
    var baseUrl = builder.Configuration["OmniView:BaseUrl"] ?? "https://omniview.korenet.cloud";
    client.BaseAddress = new Uri(baseUrl);
});

builder.Services.AddHttpClient<KrptEventsClient>(client =>
{
    var baseUrl = builder.Configuration["SentinelKrpt:BaseUrl"] ?? "https://sentinel-krpt.korenet.cloud";
    client.BaseAddress = new Uri(baseUrl);
    client.Timeout = TimeSpan.FromSeconds(10);
});

var app = builder.Build();

if (!app.Environment.IsDevelopment())
{
    app.UseExceptionHandler("/Error");
    app.UseHsts();
}

app.UseHttpsRedirection();
app.UseStaticFiles();
app.UseRouting();

var krptIngestKey = Environment.GetEnvironmentVariable("SENTINEL_KRPT_INGEST_KEY")
    ?? builder.Configuration["Sentinel:KrptIngestKey"];

var krptApi = app.MapGroup("/api/krpt");

krptApi.MapPost("/ingest", async (
    HttpContext context,
    IKrptEventStore store,
    [FromBody] KrptEvent evt,
    CancellationToken ct) =>
{
    if (!string.IsNullOrWhiteSpace(krptIngestKey))
    {
        var providedKey = context.Request.Headers["X-KRPT-INGEST-KEY"].FirstOrDefault();
        if (string.IsNullOrWhiteSpace(providedKey) || providedKey != krptIngestKey)
        {
            return Results.Unauthorized();
        }
    }

    if (string.IsNullOrWhiteSpace(evt.Name))
    {
        return Results.BadRequest(new { error = "Name is required" });
    }

    if (string.IsNullOrWhiteSpace(evt.Severity))
    {
        evt.Severity = "info";
    }

    if (evt.RaisedAtUtc == default)
    {
        evt.RaisedAtUtc = DateTime.UtcNow;
    }

    var stored = await store.AddAsync(evt, ct);
    return Results.Accepted(value: new { id = stored.Id, ingestedAtUtc = stored.IngestedAtUtc });
})
.WithName("IngestKrptEvent");

krptApi.MapGet("/recent", async (
    IKrptEventStore store,
    [FromQuery] int take = 100,
    CancellationToken ct = default) =>
{
    take = Math.Clamp(take, 1, 1000);
    var events = await store.GetRecentAsync(take, ct);
    return Results.Ok(events);
})
.WithName("GetRecentKrptEvents");

krptApi.MapGet("/count", async (
    IKrptEventStore store,
    CancellationToken ct = default) =>
{
    var count = await store.GetCountAsync(ct);
    return Results.Ok(new { count });
})
.WithName("GetKrptEventCount");

app.MapBlazorHub();
app.MapFallbackToPage("/_Host");

app.Run();
