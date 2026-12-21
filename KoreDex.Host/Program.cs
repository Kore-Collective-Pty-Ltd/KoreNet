using Common.Fabric.Audit;
using Common.Fabric.Logging;
using KoreDex.Module.Services;
using KoreNet.Messaging.Extensions;
using KoreNet.Shared.Extensions;

var builder = WebApplication.CreateBuilder(args);

const string ServiceName = "koredex";
const string ServiceVersion = "77.7.9";

builder.Services.AddKoreNetSovereign(builder.Configuration, ServiceName, ServiceVersion);
builder.Services.AddHttpClient();

builder.Services.AddScoped<IStructuredLogger, StructuredLogger>();
builder.Services.AddScoped<IAuditTrail, AuditTrail>();
builder.Services.AddKoreNetServiceBusOnly(builder.Configuration);

builder.Services.AddScoped<IKoreDexUetrSearchService, KoreDexUetrSearchService>();

var app = builder.Build();

app.UseKoreNetSovereign(ServiceName);
app.MapKoreNetHealth(ServiceVersion);

app.MapPost("/api/v1/koredex/uetr/search", async (UetrSearchRequest request, IKoreDexUetrSearchService search, CancellationToken ct) =>
{
    if (string.IsNullOrWhiteSpace(request.Uetr))
        return Results.BadRequest(new { error = "uetr is required" });

    var result = await search.SearchByUetrAsync(request.Uetr.Trim(), ct);
    return result is null
        ? Results.NotFound(new { error = "no transaction found for uetr", uetr = request.Uetr })
        : Results.Ok(result);
});

app.Run();

public sealed record UetrSearchRequest(string Uetr);
