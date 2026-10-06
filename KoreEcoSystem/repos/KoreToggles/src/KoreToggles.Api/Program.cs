using KoreToggles.Core.Interfaces;
using KoreToggles.Core.Models;
using KoreToggles.Core.Services;
using KoreToggles.Infrastructure;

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

// PRODUCTION ENFORCEMENT: IToggleStore requires a managed database — no in-memory fallback.
// SqlServer-first; PostgreSQL arm retained until WO-2026-1005 WS-07.
var toggleDbCs = builder.Configuration.GetConnectionString("FabricSqlDb")
    ?? builder.Configuration.GetConnectionString("SqlServer")
    ?? builder.Configuration.GetConnectionString("PostgresConnection")
    ?? builder.Configuration.GetConnectionString("TogglesDb")
    ?? Environment.GetEnvironmentVariable("KORENET_SQL_CONNECTION_STRING")
    ?? Environment.GetEnvironmentVariable("AZURE_SQL_CONNECTION_STRING")
    ?? Environment.GetEnvironmentVariable("ConnectionStrings__FabricSqlDb")
    ?? Environment.GetEnvironmentVariable("ConnectionStrings__PostgresConnection")
    ?? throw new InvalidOperationException(
        "[PRODUCTION ENFORCEMENT] A database connection string is required for KoreToggles. No in-memory fallback allowed.");

builder.Services.AddSingleton<IToggleStore>(new PostgresToggleStore(toggleDbCs));
builder.Services.AddSingleton<ToggleHierarchyResolver>();
builder.Services.AddSingleton<ToggleChangeService>();

var app = builder.Build();
if (app.Environment.IsDevelopment()) { app.UseSwagger(); app.UseSwaggerUI(); }
app.MapHealthChecks("/health");

app.MapGet("/resolve", async (string toggleName, string? institutionId, string? corridorId,
    string? railId, string? koreId, string? currencyCode,
    ToggleHierarchyResolver resolver, CancellationToken ct) =>
{
    var req = new ResolveRequest
    {
        ToggleName = toggleName, InstitutionId = institutionId,
        CorridorId = corridorId, RailId = railId, KoreId = koreId, CurrencyCode = currencyCode
    };
    var result = await resolver.ResolveAsync(req, ct);
    return Results.Ok(result);
}).WithName("Resolve").WithOpenApi();

app.MapPost("/change", async (ToggleChangeRequest request, ToggleChangeService svc, CancellationToken ct) =>
{
    if (string.IsNullOrEmpty(request.LickSignature))
        return Results.BadRequest(new { Error = "LICK signature required for toggle changes" });
    var result = await svc.RequestChangeAsync(request, ct);
    return Results.Ok(result);
}).WithName("RequestChange").WithOpenApi();

app.MapPost("/approve", async (ToggleApproveRequest request, ToggleChangeService svc, CancellationToken ct) =>
{
    if (string.IsNullOrEmpty(request.LickSignature))
        return Results.BadRequest(new { Error = "LICK signature required for toggle approvals" });
    var result = await svc.ApproveChangeAsync(request, ct);
    return Results.Ok(result);
}).WithName("ApproveChange").WithOpenApi();

app.MapGet("/history", async (string toggleName, ToggleChangeService svc, IToggleStore store, CancellationToken ct) =>
{
    var history = await store.GetHistoryAsync(toggleName, ct: ct);
    return Results.Ok(history);
}).WithName("History").WithOpenApi();

app.MapGet("/", () => new { Service = "KoreToggles", Version = "1.0.0", Status = "Running" });
app.Run();
