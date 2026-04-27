using KoreAudit.Core.Interfaces;
using KoreAudit.Core.Services;
using KoreAudit.Infrastructure;

var builder = WebApplication.CreateBuilder(args);
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen(c =>
{
// Include XML documentation comments for Swagger
    var xmlFile = $"{System.Reflection.Assembly.GetExecutingAssembly().GetName().Name}.xml";
    var xmlPath = Path.Combine(AppContext.BaseDirectory, xmlFile);
    if (File.Exists(xmlPath))
    {
        c.IncludeXmlComments(xmlPath, includeControllerXmlComments: true);
    }
});

builder.Services.AddHealthChecks();
builder.Services.AddSingleton<HashChainService>();

// PRODUCTION ENFORCEMENT: IAuditStore requires PostgreSQL — no in-memory fallback.
var auditDbCs = builder.Configuration.GetConnectionString("PostgresConnection")
    ?? builder.Configuration.GetConnectionString("AuditDb")
    ?? Environment.GetEnvironmentVariable("ConnectionStrings__PostgresConnection")
    ?? throw new InvalidOperationException(
        "[PRODUCTION ENFORCEMENT] PostgresConnection connection string is required for KoreAudit. No in-memory fallback allowed.");

builder.Services.AddSingleton<IAuditStore>(sp =>
    new PostgresAuditStore(auditDbCs,
        sp.GetRequiredService<HashChainService>(),
        sp.GetRequiredService<ILogger<PostgresAuditStore>>()));

var app = builder.Build();
if (app.Environment.IsDevelopment()) { app.UseSwagger(); app.UseSwaggerUI(); }
app.MapHealthChecks("/health");

app.MapPost("/append", async (AppendRequest req, IAuditStore store, CancellationToken ct) =>
{
    if (string.IsNullOrEmpty(req.LickSignature))
        return Results.BadRequest(new { Error = "LICK signature required" });
    var entry = await store.AppendAsync(req.StreamId, req.EventType, req.Payload,
        req.PayloadHash, req.LickSignature, req.LickKeyId, req.CorrelationId, ct);
    return Results.Ok(new { entry.EventId, entry.SequenceNumber, entry.EntryHash });
});

app.MapGet("/proof/{eventId}", async (string eventId, IAuditStore store, CancellationToken ct) =>
{
    var entry = await store.GetEntryAsync(eventId, ct);
    return entry is null ? Results.NotFound() : Results.Ok(entry);
});

app.MapGet("/merkle/{windowId}", (string windowId) =>
    Results.StatusCode(StatusCodes.Status501NotImplemented));

app.MapGet("/anchor/status", () =>
    Results.StatusCode(StatusCodes.Status501NotImplemented));

app.MapGet("/", () => new { Service = "KoreAudit", Version = "1.0.0" });
app.Run();

record AppendRequest(string StreamId, string EventType, string Payload, string PayloadHash,
    string LickSignature, string LickKeyId, string? CorrelationId);
