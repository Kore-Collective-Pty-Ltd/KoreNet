using KoreAudit.Core.Interfaces;
using KoreAudit.Core.Models;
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
builder.Services.AddSingleton<InMemoryWindowRegistry>(sp =>
    new InMemoryWindowRegistry(sp.GetRequiredService<HashChainService>()));

// PRODUCTION ENFORCEMENT: IAuditStore requires a managed database — no in-memory fallback.
// SqlServer-first; PostgreSQL arm retained until WO-2026-1005 WS-07.
var auditDbCs = builder.Configuration.GetConnectionString("FabricSqlDb")
    ?? builder.Configuration.GetConnectionString("SqlServer")
    ?? builder.Configuration.GetConnectionString("PostgresConnection")
    ?? builder.Configuration.GetConnectionString("AuditDb")
    ?? Environment.GetEnvironmentVariable("KORENET_SQL_CONNECTION_STRING")
    ?? Environment.GetEnvironmentVariable("AZURE_SQL_CONNECTION_STRING")
    ?? Environment.GetEnvironmentVariable("ConnectionStrings__FabricSqlDb")
    ?? Environment.GetEnvironmentVariable("ConnectionStrings__PostgresConnection")
    ?? throw new InvalidOperationException(
        "[PRODUCTION ENFORCEMENT] A database connection string is required for KoreAudit. No in-memory fallback allowed.");

builder.Services.AddSingleton<IAuditStore>(sp =>
    new PostgresAuditStore(auditDbCs,
        sp.GetRequiredService<HashChainService>(),
        sp.GetRequiredService<ILogger<PostgresAuditStore>>()));

var app = builder.Build();
if (app.Environment.IsDevelopment()) { app.UseSwagger(); app.UseSwaggerUI(); }
app.MapHealthChecks("/health");

app.MapPost("/append", async (AppendRequest req, IAuditStore store, InMemoryWindowRegistry windows, CancellationToken ct) =>
{
    if (string.IsNullOrEmpty(req.LickSignature))
        return Results.BadRequest(new { Error = "LICK signature required" });
    var entry = await store.AppendAsync(req.StreamId, req.EventType, req.Payload,
        req.PayloadHash, req.LickSignature, req.LickKeyId, req.CorrelationId, ct);
    windows.Track(entry);
    return Results.Ok(new { entry.EventId, entry.SequenceNumber, entry.EntryHash });
});

app.MapGet("/proof/{eventId}", async (string eventId, IAuditStore store, CancellationToken ct) =>
{
    var entry = await store.GetEntryAsync(eventId, ct);
    return entry is null ? Results.NotFound() : Results.Ok(entry);
});

app.MapGet("/merkle/{windowId}", (string windowId, InMemoryWindowRegistry windows) =>
{
    MerkleNode? node;
    try { node = windows.GetWindow(windowId); }
    catch (FormatException ex) { return Results.BadRequest(new { Error = ex.Message }); }
    return node is null
        ? Results.NotFound(new { Error = $"No entries tracked in window '{windowId}'." })
        : Results.Ok(node);
});

app.MapPost("/merkle/{windowId}/anchor", (string windowId, InMemoryWindowRegistry windows) =>
{
    AnchorStatus status;
    try { status = windows.AnchorWindow(windowId); }
    catch (FormatException ex) { return Results.BadRequest(new { Error = ex.Message }); }
    catch (InvalidOperationException ex) { return Results.UnprocessableEntity(new { Error = ex.Message }); }
    return Results.Ok(status);
});

app.MapGet("/anchor/status", (InMemoryWindowRegistry windows) =>
{
    AnchorStatus status;
    try { status = windows.GetAnchorStatus(); }
    catch (InvalidOperationException ex) { return Results.NotFound(new { Error = ex.Message }); }
    return Results.Ok(status);
});

app.MapGet("/merkle/windows", (InMemoryWindowRegistry windows) =>
    Results.Ok(new { windows = windows.ListWindowIds() }));

app.MapGet("/", () => new { Service = "KoreAudit", Version = "1.0.0" });
app.Run();

record AppendRequest(string StreamId, string EventType, string Payload, string PayloadHash,
    string LickSignature, string LickKeyId, string? CorrelationId);
