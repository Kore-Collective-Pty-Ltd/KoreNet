using System.Text.Json.Serialization;
using Common.Fabric.ObserverNode.Models;
using Common.Fabric.PaymentConfirmation.Interfaces;
using Common.Fabric.PaymentConfirmation.Models;
using Common.Fabric.PaymentConfirmation.Services;

var builder = WebApplication.CreateBuilder(args);

builder.Services.ConfigureHttpJsonOptions(o =>
    o.SerializerOptions.Converters.Add(new JsonStringEnumConverter()));

// Evidence store selection. The durable SQL registry is the production
// contract; in-memory is a dev/test fallback only — it loses all evidence on
// restart and is not shared across the 2 replicas, so it must never be the
// silent default when a connection string is configured.
var storeMode = (builder.Configuration["PCF_EVIDENCE_STORE"]
    ?? Environment.GetEnvironmentVariable("PCF_EVIDENCE_STORE"))?.Trim();
var connectionString =
    builder.Configuration.GetConnectionString("FabricSqlDb")
    ?? builder.Configuration["PCF_SQL_CONNECTION_STRING"]
    ?? Environment.GetEnvironmentVariable("FABRIC_SQL_CONNECTION_STRING");

var useSql = storeMode?.Equals("sql", StringComparison.OrdinalIgnoreCase) == true
    || (storeMode is null && !string.IsNullOrWhiteSpace(connectionString));

if (useSql)
{
    if (string.IsNullOrWhiteSpace(connectionString))
        throw new InvalidOperationException(
            "PCF_EVIDENCE_STORE=sql requires a SQL connection string " +
            "(ConnectionStrings:FabricSqlDb, PCF_SQL_CONNECTION_STRING or FABRIC_SQL_CONNECTION_STRING)");

    builder.Services.AddSingleton<IPaymentEvidenceStore>(sp =>
        new SqlPaymentEvidenceStore(
            connectionString,
            sp.GetRequiredService<ILogger<SqlPaymentEvidenceStore>>()));
}
else
{
    builder.Services.AddSingleton<IPaymentEvidenceStore, InMemoryPaymentEvidenceStore>();
}

builder.Services.AddSingleton<IFinalityEvaluator, RailFinalityEvaluator>();
builder.Services.AddSingleton<IPaymentConfirmationEngine, PaymentConfirmationEngine>();

// Optional observer-tier mirror: accepted evidence is forwarded to the shared
// observer registry for cross-source corroboration, provenance preserved.
// Forward failures never block ingest — PCF's own store is the record of
// truth; the mirror is corroboration tier. OBS_EVIDENCE_URL unset = no mirror.
builder.Services.AddHttpClient();

var app = builder.Build();

// Fail closed: a configured durable store that cannot create its tables must
// not be silently replaced by memory — that would lose the ACK registry.
if (useSql)
{
    var store = app.Services.GetRequiredService<IPaymentEvidenceStore>();
    if (store is SqlPaymentEvidenceStore sqlStore)
    {
        await sqlStore.EnsureTablesExistAsync();
        app.Logger.LogInformation("PCF evidence store: durable SQL registry");
    }
}
else
{
    app.Logger.LogWarning(
        "PCF evidence store: IN-MEMORY fallback active — evidence is lost on restart " +
        "and not shared across replicas. Configure a SQL connection string for production.");
}

// Liveness: the process is up AND its critical object graph still resolves.
// The engine parameter IS the check — minimal-API injection means this handler
// only executes when DI can construct the confirmation engine; a host whose
// object graph is broken fails the probe instead of answering healthy.
// Readiness goes further and round-trips the evidence store.
static IResult Liveness(IPaymentConfirmationEngine engine)
{
    _ = engine;
    return Results.Ok(new { status = "healthy" });
}

// Readiness: a real round-trip through the registered evidence store using its
// production code path (SELECT against the durable SQL registry in sql mode).
// The probe reference is deliberately absent — GetAsync is read-only, so the
// probe writes nothing and never collides with a real payment. 5s bound so a
// wedged connection reads as not-ready instead of hanging the probe.
static async Task<IResult> Readiness(IPaymentEvidenceStore store, CancellationToken ct)
{
    try
    {
        using var timeout = CancellationTokenSource.CreateLinkedTokenSource(ct);
        timeout.CancelAfter(TimeSpan.FromSeconds(5));
        var probe = new PaymentReference(
            null, "HEALTHCHECK-PROBE-NONEXISTENT", null, null, null, null, "healthcheck");
        await store.GetAsync(probe, timeout.Token);
<<<<<<< origin/main
        return Results.Ok(new { status = "ready", store = store is SqlPaymentEvidenceStore ? "sql" : "memory" });
=======
        return Results.Ok(new { status = "ready" });
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
    }
    catch (Exception)
    {
        return Results.Json(new { status = "not-ready" }, statusCode: 503);
    }
}

app.MapGet("/healthz", Liveness);
app.MapGet("/readyz", Readiness);
// Repo-standard probe paths.
app.MapGet("/health/live", Liveness);
app.MapGet("/health/ready", Readiness);

// ---- Evidence ingest ------------------------------------------------------
// One observation at a time. The engine decides whether it advances the
// chain, stalls for provenance, or is rejected outright — the host never
// interprets evidence itself.
app.MapPost("/payments/evidence",
    async (EvidenceIngestRequest req, IPaymentConfirmationEngine engine, CancellationToken ct) =>
    {
        if (req.Reference is null || req.Observation is null)
            return Results.BadRequest(new { error = "REFERENCE_AND_OBSERVATION_REQUIRED" });

        var reference = new PaymentReference(
            req.Reference.Uetr, req.Reference.EndToEndId, req.Reference.TransactionRef,
            req.Reference.BankReference, req.Reference.SenderBic, req.Reference.ReceiverBic,
            req.Reference.RailIdentifier);

        var observation = new ObservedEvidence(
            req.Observation.ObservationId, req.Observation.ObserverId,
            req.Observation.SubjectRef, req.Observation.Kind,
            req.Observation.Source, req.Observation.ProvenanceClass,
            req.Observation.PayloadHash, req.Observation.CapturedAtUtc,
            req.Observation.ReceivedAtUtc, req.Observation.Channel,
            req.Observation.RawRef);

        var result = await engine.RecordEvidenceAsync(
            new PaymentEvidenceSubmission(reference, req.EvidenceType, observation), ct);

        if (!result.Accepted)
            return Results.BadRequest(new
            {
                error = result.RejectionReason,
                state = result.Confirmation?.CurrentState.ToString(),
            });

        // Mirror accepted evidence into the shared observer registry when
        // configured. Fire-and-forget on a background task — the HTTP POST is
        // off the ingest path, and a registry outage must never fail an
        // already-accepted observation. The record keeps its original
        // provenance class; the observer stores it as-received.
        var obsUrl = builder.Configuration["OBS_EVIDENCE_URL"]
            ?? Environment.GetEnvironmentVariable("OBS_EVIDENCE_URL");
        if (!string.IsNullOrWhiteSpace(obsUrl))
        {
            var http = app.Services.GetRequiredService<IHttpClientFactory>().CreateClient();
            var logger = app.Services.GetRequiredService<ILogger<Program>>();
            _ = Task.Run(async () =>
            {
                try
                {
                    using var req = new HttpRequestMessage(HttpMethod.Post, obsUrl)
                    {
                        Content = JsonContent.Create(observation),
                    };
                    using var resp = await http.SendAsync(req);
                    if (!resp.IsSuccessStatusCode)
                        logger.LogWarning(
                            "Observer mirror returned {Status} for {Id}",
                            (int)resp.StatusCode, observation.ObservationId);
                }
                catch (Exception ex)
                {
                    logger.LogWarning(ex,
                        "Observer mirror failed for {Id}", observation.ObservationId);
                }
            });
        }

        return Results.Ok(new
        {
            state = result.Confirmation!.CurrentState.ToString(),
            terminal = result.Confirmation.Terminal.ToString(),
            advancements = result.Confirmation.Advancements.Count,
        });
    });

// ---- Finality vector (consumer contract: payment-finality-vector.v1) ------
// The ONLY read path KoreOracle/ULL use. Unknown payments answer 404 — the
// vector client treats any non-OK as unavailable, which fails closed.
app.MapGet("/payments/{paymentId}/finality-vector",
    async (string paymentId, IPaymentConfirmationEngine engine,
        IPaymentEvidenceStore store, CancellationToken ct) =>
    {
        var record = await FindByPaymentIdAsync(store, paymentId, ct);
        if (record is null)
            return Results.NotFound(new { error = "UNKNOWN_PAYMENT" });

        return Results.Ok(FinalityVectorProjection.Project(record, DateTimeOffset.UtcNow));
    });

app.Run();

static async Task<PaymentConfirmationRecord?> FindByPaymentIdAsync(
    IPaymentEvidenceStore store, string paymentId, CancellationToken ct)
{
    // paymentId resolves as a UETR first, then as an EndToEndId — the same
    // correlation keys the store uses. No fuzzy matching.
    var byUetr = await store.GetAsync(
        new PaymentReference(paymentId, null, null, null, null, null, null), ct);
    if (byUetr is not null) return byUetr;

    var byEndToEnd = await store.GetAsync(
        new PaymentReference(null, paymentId, null, null, null, null, null), ct);
    if (byEndToEnd is not null) return byEndToEnd;

    // Try each known rail — EndToEndId keys are rail-scoped.
    foreach (var rail in new[] { "iso20022-pacs", "swift", "rtgs", "ach", "sepa-instant", "internal" })
    {
        var hit = await store.GetAsync(
            new PaymentReference(null, paymentId, null, null, null, null, rail), ct);
        if (hit is not null) return hit;
    }
    return null;
}

public sealed record EvidenceIngestRequest(
    ReferenceDto? Reference,
    PaymentEvidenceType EvidenceType,
    ObservationDto? Observation);

public sealed record ReferenceDto(
    string? Uetr, string? EndToEndId, string? TransactionRef,
    string? BankReference, string? SenderBic, string? ReceiverBic, string? RailIdentifier);

public sealed record ObservationDto(
    string ObservationId, string ObserverId, string SubjectRef,
    EvidenceKind Kind, string Source, ProvenanceClass ProvenanceClass,
    string PayloadHash, DateTimeOffset CapturedAtUtc, DateTimeOffset ReceivedAtUtc,
    string Channel, string RawRef);
