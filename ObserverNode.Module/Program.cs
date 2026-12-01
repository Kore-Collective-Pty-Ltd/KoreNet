using System.Text.Json.Serialization;
using Common.Fabric.ObserverNode.Interfaces;
using Common.Fabric.ObserverNode.Models;
using Common.Fabric.ObserverNode.Services;

var builder = WebApplication.CreateBuilder(args);

builder.Services.ConfigureHttpJsonOptions(o =>
    o.SerializerOptions.Converters.Add(new JsonStringEnumConverter()));

// Evidence store selection. The durable SQL registry is the production
// contract; in-memory is a dev/test fallback only — it loses all evidence on
// restart and is not shared across replicas, so it must never be the silent
// default when a connection string is configured.
var storeMode = (builder.Configuration["OBS_STORE"]
    ?? Environment.GetEnvironmentVariable("OBS_STORE"))?.Trim();
var connectionString =
    builder.Configuration.GetConnectionString("FabricSqlDb")
    ?? builder.Configuration["OBS_SQL_CONNECTION_STRING"]
    ?? Environment.GetEnvironmentVariable("FABRIC_SQL_CONNECTION_STRING");

var useSql = storeMode?.Equals("sql", StringComparison.OrdinalIgnoreCase) == true
    || (storeMode is null && !string.IsNullOrWhiteSpace(connectionString));

if (useSql)
{
    if (string.IsNullOrWhiteSpace(connectionString))
        throw new InvalidOperationException(
            "OBS_STORE=sql requires a SQL connection string " +
            "(ConnectionStrings:FabricSqlDb, OBS_SQL_CONNECTION_STRING or FABRIC_SQL_CONNECTION_STRING)");

    builder.Services.AddSingleton<IObservedEvidenceStore>(sp =>
        new SqlObservedEvidenceStore(
            connectionString,
            sp.GetRequiredService<ILogger<SqlObservedEvidenceStore>>()));
}
else
{
    builder.Services.AddSingleton<IObservedEvidenceStore, InMemoryObservedEvidenceStore>();
}

builder.Services.AddHealthChecks()
    .AddCheck<EvidenceStoreHealthCheck>("evidence-store");
builder.Services.AddSingleton<ICorroborationService, CorroborationService>();

// Endpoint-attestation collector: emits real observed evidence for configured
// probe targets (OBS_PROBE_TARGETS "subject|url,..."). With no targets it logs
// and collects nothing — never fabricates observations.
builder.Services.AddHttpClient();
builder.Services.AddHostedService<ObserverNode.Module.ProbeObserverWorker>();

var app = builder.Build();

// Fail closed: a configured durable store that cannot create its tables must
// not be silently replaced by memory — that would lose the evidence registry.
if (useSql)
{
    var store = app.Services.GetRequiredService<IObservedEvidenceStore>();
    if (store is SqlObservedEvidenceStore sqlStore)
    {
        await sqlStore.EnsureTablesExistAsync();
        app.Logger.LogInformation("Observer evidence store: durable SQL registry");
    }
}
else
{
    app.Logger.LogWarning(
        "Observer evidence store: IN-MEMORY fallback active — evidence is lost on " +
        "restart and not shared across replicas. Configure a SQL connection string " +
        "for production.");
}

// Liveness answers "is the process up"; readiness answers "can it serve".
// Readiness is gated on the evidence store answering a real query — a pod
// whose store is unreachable must drop out of rotation, not return a literal 200.
app.MapHealthChecks("/healthz");
app.MapHealthChecks("/readyz");
app.MapHealthChecks("/health/live", new Microsoft.AspNetCore.Diagnostics.HealthChecks.HealthCheckOptions
{
    Predicate = _ => false,
});
app.MapHealthChecks("/health/ready");

// ---- Evidence ingest ------------------------------------------------------
// The store validates the record (required fields, hash shape) and enforces
// the idempotent-append contract: identical replays return the stored record,
// conflicting content under the same id fails closed.
app.MapPost("/observations",
    async (ObservedEvidence evidence, IObservedEvidenceStore store, CancellationToken ct) =>
    {
        if (evidence.Validate() is { Count: > 0 } errors)
            return Results.BadRequest(new { error = "INVALID_OBSERVATION", details = errors });

        try
        {
            var stored = await store.AppendAsync(evidence, ct);
            return Results.Created($"/observations/{stored.ObservationId}", stored);
        }
        catch (InvalidOperationException ex)
        {
            return Results.Conflict(new { error = "CONFLICTING_OBSERVATION", detail = ex.Message });
        }
    });

app.MapGet("/observations",
    async (IObservedEvidenceStore store,
        string? subjectRef, string? observerId,
        EvidenceKind? kind, ProvenanceClass? provenanceClass,
        DateTimeOffset? fromCapturedUtc, DateTimeOffset? toCapturedUtc,
        CancellationToken ct) =>
        Results.Ok(await store.QueryAsync(
            new ObservationQuery(
                subjectRef, observerId, kind, provenanceClass,
                fromCapturedUtc, toCapturedUtc), ct)));

// ---- Corroboration ---------------------------------------------------------
// Read-only verdict over the held evidence for a subject — provenance classes
// present, corroborating pairs, normative-fact conflicts. Never mutates state.
app.MapGet("/corroboration/{subjectRef}",
    async (string subjectRef, ICorroborationService corroboration, CancellationToken ct) =>
        Results.Ok(await corroboration.FindCorroborationAsync(subjectRef, ct)));

app.Run();


/// <summary>
/// Readiness probe backed by the evidence store: executes a real query so a
/// pod whose backing store is unreachable reports unready instead of a
/// literal 200.
/// </summary>
internal sealed class EvidenceStoreHealthCheck : Microsoft.Extensions.Diagnostics.HealthChecks.IHealthCheck
{
    private readonly IObservedEvidenceStore _store;

    public EvidenceStoreHealthCheck(IObservedEvidenceStore store) => _store = store;

    public async Task<Microsoft.Extensions.Diagnostics.HealthChecks.HealthCheckResult> CheckHealthAsync(
        Microsoft.Extensions.Diagnostics.HealthChecks.HealthCheckContext context,
        CancellationToken cancellationToken = default)
    {
        try
        {
            await _store.QueryAsync(new ObservationQuery(), cancellationToken);
            return Microsoft.Extensions.Diagnostics.HealthChecks.HealthCheckResult.Healthy();
        }
        catch (Exception ex)
        {
            return Microsoft.Extensions.Diagnostics.HealthChecks.HealthCheckResult.Unhealthy(exception: ex);
        }
    }
}
