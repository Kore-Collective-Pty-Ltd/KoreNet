using System.Text.Json.Serialization;
using Common.Fabric.BankAcceptance.Interfaces;
using Common.Fabric.BankAcceptance.Models;
using Common.Fabric.BankAcceptance.Services;

var builder = WebApplication.CreateBuilder(args);

builder.Services.ConfigureHttpJsonOptions(o =>
    o.SerializerOptions.Converters.Add(new JsonStringEnumConverter()));

// Engagement store selection. The durable SQL registry is the production
// contract; in-memory is a dev/test fallback only — it loses all engagement
// state on restart and is not shared across replicas, so it must never be the
// silent default when a connection string is configured.
var storeMode = (builder.Configuration["GBAAF_STORE"]
    ?? Environment.GetEnvironmentVariable("GBAAF_STORE"))?.Trim();
var connectionString =
    builder.Configuration.GetConnectionString("FabricSqlDb")
    ?? builder.Configuration["GBAAF_SQL_CONNECTION_STRING"]
    ?? Environment.GetEnvironmentVariable("FABRIC_SQL_CONNECTION_STRING");

var useSql = storeMode?.Equals("sql", StringComparison.OrdinalIgnoreCase) == true
    || (storeMode is null && !string.IsNullOrWhiteSpace(connectionString));

if (useSql)
{
    if (string.IsNullOrWhiteSpace(connectionString))
        throw new InvalidOperationException(
            "GBAAF_STORE=sql requires a SQL connection string " +
            "(ConnectionStrings:FabricSqlDb, GBAAF_SQL_CONNECTION_STRING or FABRIC_SQL_CONNECTION_STRING)");

    builder.Services.AddSingleton<IBankEngagementStore>(sp =>
        new SqlBankEngagementStore(
            connectionString,
            sp.GetRequiredService<ILogger<SqlBankEngagementStore>>()));
}
else
{
    builder.Services.AddSingleton<IBankEngagementStore, InMemoryBankEngagementStore>();
}
builder.Services.AddHealthChecks()
    .AddCheck<EngagementStoreHealthCheck>("engagement-store");
builder.Services.AddSingleton<IBankAcceptanceEngine, BankAcceptanceEngine>();
builder.Services.AddSingleton<IAcceptanceWorkflow, AcceptanceWorkflow>();
builder.Services.AddSingleton<IAcceptancePackageSectionProvider, NoOpSectionProvider>();
builder.Services.AddSingleton<IAcceptancePackageBuilder, AcceptancePackageBuilder>();

var app = builder.Build();

// Fail closed: a configured durable store that cannot create its tables must
// not be silently replaced by memory — that would lose engagement history.
if (useSql)
{
    var store = app.Services.GetRequiredService<IBankEngagementStore>();
    if (store is SqlBankEngagementStore sqlStore)
    {
        await sqlStore.EnsureTablesExistAsync();
        app.Logger.LogInformation("GBAAF engagement store: durable SQL registry");
    }
}
else
{
    app.Logger.LogWarning(
        "GBAAF engagement store: IN-MEMORY fallback active — engagement state is " +
        "lost on restart and not shared across replicas. Configure a SQL " +
        "connection string for production.");
}

// Liveness answers "is the process up"; readiness answers "can it serve".
// Readiness is gated on the engagement store answering a real query — a pod
// whose store is unreachable must drop out of rotation, not return a literal 200.
app.MapHealthChecks("/healthz");
app.MapHealthChecks("/readyz");
app.MapHealthChecks("/health/live", new Microsoft.AspNetCore.Diagnostics.HealthChecks.HealthCheckOptions
{
    Predicate = _ => false,
});
app.MapHealthChecks("/health/ready");

app.MapPost("/engagements",
    async (CreateEngagementRequest req, IBankAcceptanceEngine engine, CancellationToken ct) =>
    {
        if (string.IsNullOrWhiteSpace(req.InstitutionId) ||
            string.IsNullOrWhiteSpace(req.Jurisdiction) ||
            string.IsNullOrWhiteSpace(req.Actor))
            return Results.BadRequest(new { error = "INSTITUTION_JURISDICTION_ACTOR_REQUIRED" });

        var engagement = await engine.CreateAsync(
            req.InstitutionId, req.Jurisdiction, req.Actor,
            req.BankProfileRef, req.AssignedOwner, req.EngagementId,
            req.EvidenceRef, req.Note, ct);
        return Results.Created($"/engagements/{engagement.EngagementId}", engagement);
    });

app.MapGet("/engagements/{engagementId}",
    async (string engagementId, IBankAcceptanceEngine engine, CancellationToken ct) =>
        await engine.GetAsync(engagementId, ct) is { } e
            ? Results.Ok(e)
            : Results.NotFound(new { error = "UNKNOWN_ENGAGEMENT" }));

app.MapPost("/engagements/{engagementId}/transition",
    async (string engagementId, TransitionRequest req, IBankAcceptanceEngine engine, CancellationToken ct) =>
    {
        if (string.IsNullOrWhiteSpace(req.Actor))
            return Results.BadRequest(new { error = "ACTOR_REQUIRED" });
        var result = await engine.TransitionAsync(engagementId, req.Target, req.Actor, req.EvidenceRef, req.Note, ct);
        return ToResult(result);
    });

app.MapPost("/engagements/{engagementId}/decline",
    async (string engagementId, DeclineRequest req, IBankAcceptanceEngine engine, CancellationToken ct) =>
    {
        if (string.IsNullOrWhiteSpace(req.Actor) || string.IsNullOrWhiteSpace(req.DeclineReason))
            return Results.BadRequest(new { error = "ACTOR_AND_REASON_REQUIRED" });
        var result = await engine.DeclineAsync(engagementId, req.Actor, req.DeclineReason, req.EvidenceRef, req.Note, ct);
        return ToResult(result);
    });

app.MapPost("/engagements/{engagementId}/suspend",
    async (string engagementId, ActorNoteRequest req, IBankAcceptanceEngine engine, CancellationToken ct) =>
    {
        if (string.IsNullOrWhiteSpace(req.Actor))
            return Results.BadRequest(new { error = "ACTOR_REQUIRED" });
        return ToResult(await engine.SuspendAsync(engagementId, req.Actor, req.Note, ct));
    });

app.MapPost("/engagements/{engagementId}/resume",
    async (string engagementId, ResumeRequest req, IBankAcceptanceEngine engine, CancellationToken ct) =>
    {
        if (string.IsNullOrWhiteSpace(req.Actor))
            return Results.BadRequest(new { error = "ACTOR_REQUIRED" });
        return ToResult(await engine.ResumeAsync(engagementId, req.Actor, req.EvidenceRef, req.Note, ct));
    });

app.MapGet("/engagements",
    async (IBankEngagementStore store, string? institutionId, AcceptanceLifecycleState? state, CancellationToken ct) =>
    {
        if (!string.IsNullOrWhiteSpace(institutionId))
            return Results.Ok(await store.ListByInstitutionAsync(institutionId, ct));
        if (state.HasValue)
            return Results.Ok(await store.ListByStateAsync(state.Value, ct));
        return Results.BadRequest(new { error = "STATE_OR_INSTITUTION_REQUIRED" });
    });

app.MapGet("/engagements/{engagementId}/workflow",
    async (string engagementId, IBankAcceptanceEngine engine, IAcceptanceWorkflow workflow, CancellationToken ct) =>
        await engine.GetAsync(engagementId, ct) is { } e
            ? Results.Ok(new
            {
                e.EngagementId,
                outstanding = workflow.GetOutstandingActions(e),
                overdue = workflow.GetOverdueItems(e),
                nextAction = workflow.RecommendNextAction(e),
            })
            : Results.NotFound(new { error = "UNKNOWN_ENGAGEMENT" }));

app.MapGet("/acceptance-packages/{institutionId}",
    async (string institutionId, IAcceptancePackageBuilder packages, CancellationToken ct) =>
        Results.Ok(await packages.BuildAsync(institutionId, ct)));

static IResult ToResult(AcceptanceTransitionResult r) =>
    r.Accepted ? Results.Ok(r) : Results.UnprocessableEntity(r);

app.Run();

public sealed record CreateEngagementRequest(
    string? InstitutionId, string? Jurisdiction, string? Actor,
    string? BankProfileRef = null, string? AssignedOwner = null,
    string? EngagementId = null, string? EvidenceRef = null, string? Note = null);

public sealed record TransitionRequest(
    AcceptanceLifecycleState Target, string? Actor,
    string? EvidenceRef = null, string? Note = null);

public sealed record DeclineRequest(
    string? Actor, string? DeclineReason,
    string? EvidenceRef = null, string? Note = null);

public sealed record ActorNoteRequest(string? Actor, string? Note = null);

public sealed record ResumeRequest(
    string? Actor, string? EvidenceRef = null, string? Note = null);

internal sealed class NoOpSectionProvider : IAcceptancePackageSectionProvider
{
    public Task<IReadOnlyList<AcceptancePackageSection>> GetSectionsAsync(
        string institutionId, CancellationToken ct = default) =>
        Task.FromResult<IReadOnlyList<AcceptancePackageSection>>(Array.Empty<AcceptancePackageSection>());
}


/// <summary>
/// Readiness probe backed by the engagement store: executes a real list query
/// so a pod whose backing store is unreachable reports unready instead of a
/// literal 200.
/// </summary>
internal sealed class EngagementStoreHealthCheck : Microsoft.Extensions.Diagnostics.HealthChecks.IHealthCheck
{
    private readonly IBankEngagementStore _store;

    public EngagementStoreHealthCheck(IBankEngagementStore store) => _store = store;

    public async Task<Microsoft.Extensions.Diagnostics.HealthChecks.HealthCheckResult> CheckHealthAsync(
        Microsoft.Extensions.Diagnostics.HealthChecks.HealthCheckContext context,
        CancellationToken cancellationToken = default)
    {
        try
        {
            await _store.ListByStateAsync(AcceptanceLifecycleState.BankDiscovered, cancellationToken);
            return Microsoft.Extensions.Diagnostics.HealthChecks.HealthCheckResult.Healthy();
        }
        catch (Exception ex)
        {
            return Microsoft.Extensions.Diagnostics.HealthChecks.HealthCheckResult.Unhealthy(exception: ex);
        }
    }
}
