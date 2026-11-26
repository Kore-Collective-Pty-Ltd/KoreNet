using KoreNet.OmegaEngine.Capabilities;
using KoreNet.OmegaEngine.Cascades;
using KoreNet.OmegaEngine.Extensions;
using KoreNet.OmegaEngine.Harmonic;
using KoreNet.OmegaEngine.Mqsga;
using KoreNet.OmegaEngine.TruthMesh;
using Microsoft.AspNetCore.Mvc;
using System.Text.Json.Serialization;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen();
builder.Services.AddHealthChecks();
builder.Services.ConfigureHttpJsonOptions(o =>
    o.SerializerOptions.Converters.Add(new JsonStringEnumConverter()));

builder.Services.AddOmegaCapabilities();
builder.Services.AddOmegaSubsystems();

// Cascade durability: the host owns the store choice. InMemory is the
// development default — a SqlCascadeStore is wired here once the host has a
// DbConnection (Key Vault / Workload Identity; never inline credentials).
var omegaSqlServer = builder.Configuration["Omega:SqlServer"];
var omegaSqlDb = builder.Configuration["Omega:SqlDatabase"];
if (!string.IsNullOrWhiteSpace(omegaSqlServer) && !string.IsNullOrWhiteSpace(omegaSqlDb))
{
    // Workload Identity auth: the pod's service account federates to the
    // managed identity; DefaultAzureCredential resolves the token in-cluster.
    var credential = new Azure.Identity.DefaultAzureCredential();
    var scope = new Azure.Core.TokenRequestContext(new[] { "https://database.windows.net/.default" });
    builder.Services.AddSingleton<System.Data.Common.DbConnection>(_ =>
    {
        var conn = new Microsoft.Data.SqlClient.SqlConnection(
            $"Server={omegaSqlServer};Database={omegaSqlDb};Encrypt=True;TrustServerCertificate=False;");
        conn.AccessTokenCallback = async (p, ct) =>
        {
            var tok = await credential.GetTokenAsync(scope, ct);
            return new Microsoft.Data.SqlClient.SqlAuthenticationToken(tok.Token, tok.ExpiresOn);
        };
        return conn;
    });
    builder.Services.AddSingleton<ICascadeStore>(sp => new SqlCascadeStore(sp.GetRequiredService<System.Data.Common.DbConnection>()));
    builder.Services.AddSingleton<SqlSealStore>(sp => new SqlSealStore(sp.GetRequiredService<System.Data.Common.DbConnection>()));
    builder.Services.AddSingleton<SqlTruthStore>(sp => new SqlTruthStore(sp.GetRequiredService<System.Data.Common.DbConnection>()));
}
else
{
    builder.Services.AddSingleton<ICascadeStore, InMemoryCascadeStore>();
}
// Service Bus ingress: hosted only when a real namespace + topic +
// subscription are configured — no listener, no fake consumption.
// Workload Identity is the primary auth — the SAS connection string exists
// only as a fallback for environments without a managed identity.
var sbNamespace = builder.Configuration["ServiceBus:Namespace"];
var sbConn = builder.Configuration.GetConnectionString("ServiceBus");
var sbTopic = builder.Configuration["ServiceBus:TopicName"];
var sbSub = builder.Configuration["ServiceBus:SubscriptionName"];
if ((!string.IsNullOrWhiteSpace(sbNamespace) || !string.IsNullOrWhiteSpace(sbConn))
    && !string.IsNullOrWhiteSpace(sbTopic) && !string.IsNullOrWhiteSpace(sbSub))
{
    builder.Services.AddSingleton(sp => !string.IsNullOrWhiteSpace(sbNamespace)
        ? new Azure.Messaging.ServiceBus.ServiceBusClient(
            sbNamespace, new Azure.Identity.DefaultAzureCredential())
        : new Azure.Messaging.ServiceBus.ServiceBusClient(sbConn!));
    builder.Services.AddHostedService(sp => new KoreNet.OmegaEngine.Cascades.ServiceBusCascadeListener(
        sp.GetRequiredService<Azure.Messaging.ServiceBus.ServiceBusClient>(),
        sbTopic, sbSub,
        sp.GetRequiredService<CascadeEngine>(),
        sp.GetRequiredService<CascadeDefinitionRegistry>(),
        sp.GetRequiredService<Microsoft.Extensions.Logging.ILogger<KoreNet.OmegaEngine.Cascades.ServiceBusCascadeListener>>()));
}

// Domain handler is the default: unimplemented stages fail closed rather
// than fabricate success. AuditOnlyStageHandler remains for plumbing tests.
builder.Services.AddSingleton<ICascadeStageHandler, DomainCascadeHandler>();
builder.Services.AddSingleton(new CascadeDefinitionRegistry(CascadeDefinitions.All()));
builder.Services.AddSingleton<CascadeEngine>();
builder.Services.AddSingleton<MqsgaAuditEngine>();

// Closed loop (cascade -> seal -> anchor). The anchor submitter is wired
// only when an anchor gateway endpoint is configured — without one the loop
// endpoint reports UNANCHORED, never a synthesised receipt.
var anchorEndpoint = builder.Configuration["Omega:AnchorEndpoint"];
builder.Services.AddHttpClient();
var korechainRpc = builder.Configuration["Omega:KoreChainRpc"];
var anchorContract = builder.Configuration["Omega:AnchorContract"];
var anchorSignerKey = builder.Configuration["Omega:AnchorSignerKey"];
var anchorChainId = long.TryParse(builder.Configuration["Omega:AnchorChainId"], out var cid) ? cid : 7777L;
builder.Services.AddSingleton<Common.Fabric.FinancialTruthEnforcement.Interfaces.IChainAnchorSubmitter>(sp =>
    !string.IsNullOrWhiteSpace(korechainRpc) && !string.IsNullOrWhiteSpace(anchorContract) && !string.IsNullOrWhiteSpace(anchorSignerKey)
        ? new KoreNet.OmegaEngine.Orchestration.KoreChainRpcAnchorSubmitter(
            korechainRpc, anchorSignerKey, anchorContract, anchorChainId, "korechain-7777")
        : string.IsNullOrWhiteSpace(anchorEndpoint)
        ? new KoreNet.OmegaEngine.Orchestration.NullChainAnchorSubmitter()
        : new KoreNet.OmegaEngine.Orchestration.HttpChainAnchorSubmitter(
            sp.GetRequiredService<IHttpClientFactory>().CreateClient(), anchorEndpoint));
builder.Services.AddSingleton<KoreNet.OmegaEngine.Orchestration.ClosedLoopOrchestrator>();

var app = builder.Build();

// Rehydrate the truth mesh from durable storage when configured — the
// in-memory TruthGraph is a query projection, never the record of truth.
// A hydration failure fails startup closed rather than serve an empty mesh
// as if it were complete.
var truthStore = app.Services.GetService<SqlTruthStore>();
if (truthStore is not null)
{
    var graph = app.Services.GetRequiredService<TruthGraph>();
    foreach (var obj in await truthStore.LoadAllAsync())
        graph.Add(obj);
}

app.UseSwagger();
app.UseSwaggerUI();
app.MapHealthChecks("/health");

app.MapGet("/omega/store-status", (IServiceProvider sp) => new
{
    sealStore = sp.GetService<SqlSealStore>() is not null,
    truthStore = sp.GetService<SqlTruthStore>() is not null,
    cascadeSql = sp.GetService<ICascadeStore>() is SqlCascadeStore,
});

// ---- Capability probes ----------------------------------------------------
app.MapGet("/omega/capabilities", (IEnumerable<IOmegaCapabilityService> caps) =>
    caps.Select(c => c.Descriptor).OrderBy(d => d.CapabilityId));

app.MapPost("/omega/capabilities/{capabilityId}/probe",
    async (string capabilityId, IEnumerable<IOmegaCapabilityService> caps, CancellationToken ct) =>
    {
        var cap = caps.FirstOrDefault(c =>
            string.Equals(c.Descriptor.CapabilityId, capabilityId, StringComparison.OrdinalIgnoreCase));
        return cap is null
            ? Results.NotFound(new { error = $"unknown capability {capabilityId}" })
            : Results.Ok(await cap.ProbeAsync(ct));
    });

// ---- Harmonic seals --------------------------------------------------------
app.MapPost("/omega/seals", async (SealRequest req, HarmonicSealService seals,
        IServiceProvider services, CancellationToken ct) =>
{
    if (!Enum.TryParse<SealTier>(req.Tier, ignoreCase: true, out var tier))
        return Results.BadRequest(new { error = $"unknown tier {req.Tier}" });
    try
    {
        var seal = seals.Create(tier, req.Evidence, req.LedgerEntries, req.Dependencies,
            req.PolicyCommitment, req.AuthorityCommitment, req.Signatures, req.Scope,
            req.Limitations, req.PreviousSealId, DateTimeOffset.UtcNow);
        var store = services.GetService<SqlSealStore>();
        if (store is not null) await store.SaveAsync(seal);
        return Results.Ok(seal);
    }
    catch (InvalidOperationException ex)
    {
        return Results.BadRequest(new { error = ex.Message });
    }
});

app.MapPost("/omega/seals/compose", async (ComposeSealRequest req, HarmonicSealService seals,
        IServiceProvider services, CancellationToken ct) =>
{
    if (!Enum.TryParse<SealTier>(req.Tier, ignoreCase: true, out var tier))
        return Results.BadRequest(new { error = $"unknown tier {req.Tier}" });
    try
    {
        var seal = seals.Compose(req.Constituents, tier, req.Scope, req.Signatures,
            req.PreviousSealId, DateTimeOffset.UtcNow, req.PolicyCommitment,
            req.AuthorityCommitment);
        var store = services.GetService<SqlSealStore>();
        if (store is not null) await store.SaveAsync(seal);
        return Results.Ok(seal);
    }
    catch (InvalidOperationException ex)
    {
        return Results.BadRequest(new { error = ex.Message });
    }
});

app.MapPost("/omega/seals/verify", (HarmonicSeal seal, HarmonicSealService seals) =>
    Results.Ok(new { valid = seals.Verify(seal) }));

app.MapGet("/omega/seals/{sealId}", async (string sealId, IServiceProvider services) =>
{
    var store = services.GetService<SqlSealStore>();
    if (store is null)
        return Results.Json(new { error = "durable seal store not configured" },
            statusCode: StatusCodes.Status503ServiceUnavailable);
    return await store.GetAsync(sealId) is { } seal ? Results.Ok(seal) : Results.NotFound();
});

// ---- Truth mesh (§10–§12 objects, §11 graph, §31 reconstruction) ------------
// Every write is durable-first: the object is persisted before it enters the
// in-memory graph, so a store failure never produces a graph-only truth that
// would not survive restart.
app.MapPost("/omega/truth/objects", async (TruthObject obj, TruthGraph graph,
        IServiceProvider services, CancellationToken ct) =>
{
    if (string.IsNullOrWhiteSpace(obj.EventId))
        return Results.BadRequest(new { error = "eventId is required" });

    var commitment = TruthObjectCommitment.Of(obj);
    var existing = graph.Objects.FirstOrDefault(o => o.EventId == obj.EventId && o.Version == obj.Version);
    if (existing is not null)
    {
        // Idempotent replay returns the stored object; a same-version object
        // with a different commitment is a forked truth claim — reject it.
        return string.Equals(TruthObjectCommitment.Of(existing), commitment, StringComparison.Ordinal)
            ? Results.Ok(existing)
            : Results.Conflict(new { error = "eventId/version already committed with a different commitment" });
    }

    var store = services.GetService<SqlTruthStore>();
    if (store is not null) await store.SaveAsync(obj);
    graph.Add(obj);
    return Results.Accepted($"/omega/truth/objects/{obj.EventId}",
        new { commitment, versions = graph.Objects.Count(o => o.EventId == obj.EventId) });
});

app.MapGet("/omega/truth/objects/{eventId}", (string eventId, TruthGraph graph) =>
{
    var versions = graph.Objects
        .Where(o => o.EventId == eventId)
        .OrderBy(o => o.Version)
        .ToList();
    return versions.Count == 0 ? Results.NotFound() : Results.Ok(versions);
});

app.MapGet("/omega/truth/dimension/{dimension}/{value}", (string dimension, string value, TruthGraph graph) =>
{
    if (!TruthGraph.Dimensions.Contains(dimension, StringComparer.Ordinal))
        return Results.BadRequest(new { error = $"unknown dimension {dimension}", dimensions = TruthGraph.Dimensions });
    return Results.Ok(graph.ByDimension(dimension, value));
});

app.MapGet("/omega/truth/conflicts", (TruthGraph graph) => Results.Ok(graph.Conflicts()));

app.MapGet("/omega/truth/reconstruct", (string at, TruthGraph graph) =>
{
    if (!DateTimeOffset.TryParse(at, out var instant))
        return Results.BadRequest(new { error = "at must be an ISO-8601 timestamp" });
    return Results.Ok(graph.ReconstructAt(instant));
});

app.MapPost("/omega/truth/objects/{eventId}/promote",
    async (string eventId, PromoteTruthRequest req, TruthGraph graph,
        IServiceProvider services, CancellationToken ct) =>
{
    if (!Enum.TryParse<TruthClass>(req.Next, ignoreCase: true, out var next))
        return Results.BadRequest(new { error = $"unknown truth class {req.Next}" });
    var latest = graph.Objects
        .Where(o => o.EventId == eventId)
        .OrderByDescending(o => o.Version)
        .FirstOrDefault();
    if (latest is null) return Results.NotFound();
    try
    {
        var promoted = latest.Promote(next, req.EvidenceRef);
        if (graph.Objects.Any(o => o.EventId == eventId && o.Version == promoted.Version))
            return Results.Conflict(new { error = $"version {promoted.Version} already committed for {eventId}" });
        var store = services.GetService<SqlTruthStore>();
        if (store is not null) await store.SaveAsync(promoted);
        graph.Add(promoted);
        return Results.Ok(promoted);
    }
    catch (InvalidOperationException ex)
    {
        return Results.BadRequest(new { error = ex.Message });
    }
});

// ---- Cascades ---------------------------------------------------------------
app.MapPost("/omega/cascades/{family}/events",
    async (string family, CascadeEvent evt, CascadeDefinitionRegistry registry,
           CascadeEngine engine, CancellationToken ct) =>
    {
        if (!Enum.TryParse<CascadeFamily>(family, ignoreCase: true, out var fam))
            return Results.BadRequest(new { error = $"unknown family {family}" });
        try
        {
            var run = await engine.ExecuteAsync(registry.For(fam), evt with { Family = fam }, ct: ct);
            return Results.Accepted($"/omega/cascades/runs/{evt.EventId}", run);
        }
        catch (InvalidOperationException ex)
        {
            return Results.BadRequest(new { error = ex.Message });
        }
    });

app.MapGet("/omega/cascades/runs/{eventId}", async (string eventId, ICascadeStore store) =>
    await store.GetRunAsync(eventId) is { } run ? Results.Ok(run) : Results.NotFound());

app.MapGet("/omega/cascades/audit/{eventId}", async (string eventId, ICascadeStore store) =>
    Results.Ok(await store.AuditTrailAsync(eventId)));

// ---- Closed loop: cascade -> seal -> anchor ---------------------------------
app.MapPost("/omega/loop/{family}",
    async (string family, CascadeEvent evt, CascadeDefinitionRegistry registry,
           KoreNet.OmegaEngine.Orchestration.ClosedLoopOrchestrator loop, CancellationToken ct) =>
    {
        if (!Enum.TryParse<CascadeFamily>(family, ignoreCase: true, out var fam))
            return Results.BadRequest(new { error = $"unknown family {family}" });
        if (!registry.All.Any(d => d.Family == fam))
            return Results.BadRequest(new { error = $"no cascade definition for {family}" });
        try
        {
            var report = await loop.RunAsync(fam, evt with { Family = fam }, ct);
            return Results.Ok(report);
        }
        catch (InvalidOperationException ex)
        {
            return Results.BadRequest(new { error = ex.Message });
        }
    });

// ---- MQSGA audits -----------------------------------------------------------
app.MapPost("/omega/mqsga/audits", (AuditRequest req, MqsgaAuditEngine engine) =>
{
    try
    {
        return Results.Ok(engine.RunAudit(req.Kind, req.Subject, req.Auditor, req.Gates,
            req.Exceptions, req.Limitations, DateTimeOffset.UtcNow, DateTimeOffset.UtcNow));
    }
    catch (InvalidOperationException ex)
    {
        return Results.BadRequest(new { error = ex.Message });
    }
});

app.Run();

public sealed record SealRequest(
    string Tier,
    IReadOnlyList<string> Evidence,
    IReadOnlyList<string> LedgerEntries,
    IReadOnlyList<string> Dependencies,
    string PolicyCommitment,
    string AuthorityCommitment,
    IReadOnlyList<string> Signatures,
    string Scope,
    IReadOnlyList<string> Limitations,
    string? PreviousSealId);

public sealed record AuditRequest(
    MqsgaAuditKind Kind,
    MqsgaSubject Subject,
    MqsgaAuditor Auditor,
    IReadOnlyList<MqsgaGateResult> Gates,
    IReadOnlyList<string> Exceptions,
    IReadOnlyList<string> Limitations);

public sealed record ComposeSealRequest(
    IReadOnlyList<HarmonicSeal> Constituents,
    string Tier,
    string Scope,
    IReadOnlyList<string> Signatures,
    string? PreviousSealId,
    string PolicyCommitment = "",
    string AuthorityCommitment = "");

public sealed record PromoteTruthRequest(string Next, string EvidenceRef);
