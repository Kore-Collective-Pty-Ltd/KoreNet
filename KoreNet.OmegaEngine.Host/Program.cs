using Common.Fabric;
using KoreNet.OmegaEngine.Capabilities;
using KoreNet.OmegaEngine.Cascades;
using KoreNet.OmegaEngine.DesiredState;
using KoreNet.OmegaEngine.Extensions;
using KoreNet.OmegaEngine.Harmonic;
using KoreNet.OmegaEngine.Mqsga;
using Microsoft.AspNetCore.Mvc;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen();
builder.Services.AddHealthChecks();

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
}
else if (builder.Environment.IsDevelopment())
{
    builder.Services.AddSingleton<ICascadeStore, InMemoryCascadeStore>();
}
else
{
    // Non-development hosts must not run cascades on volatile storage —
    // a crash would silently lose runs, dead-letters and the audit trail.
    throw new InvalidOperationException(
        "[OMEGA-STORE] No durable cascade store configured. Set Omega:SqlServer and " +
        "Omega:SqlDatabase (Workload Identity) for SqlCascadeStore, or run in Development.");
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

// Cascade stage handling is wired by AddOmegaSubsystems above:
// FinancialTruthCascadeHandler delegates money-claim stages to the scoped
// FinancialTruthEnforcement services and falls through to
// DomainCascadeHandler, which fails closed on unimplemented stages rather
// than fabricate success. AuditOnlyStageHandler remains for plumbing tests.
// The FTE services themselves come from AddCommonFabric (scoped); without
// them the owned stages dead-letter instead of attesting unverified truth.
builder.Services.AddCommonFabric(builder.Configuration);
builder.Services.AddSingleton<MqsgaAuditEngine>();

// Desired State Manifests: file-backed store bound to
// Omega:DesiredState:ManifestDirectory (default config/desired-state under
// the content root; a relative configured path resolves against the content
// root too). A missing directory surfaces as a load warning on the store,
// never a startup failure — manifests can be dropped in later and Reload()
// makes them evaluable without a restart.
var dsmDirConfig = builder.Configuration["Omega:DesiredState:ManifestDirectory"];
var dsmDirectory = dsmDirConfig;
if (string.IsNullOrWhiteSpace(dsmDirectory))
{
    dsmDirectory = Path.Combine(
        builder.Environment.ContentRootPath, "config", "desired-state");
}
else
{
    // An unresolvable configured path is not a startup failure — the store
    // reports it as a load warning (fail-closed), so keep it verbatim.
    try
    {
        dsmDirectory = Path.GetFullPath(dsmDirectory, builder.Environment.ContentRootPath);
    }
    catch (Exception ex) when (ex is ArgumentException or NotSupportedException
        or System.Security.SecurityException)
    {
        // fall through with the configured value; the store accounts for it.
    }
}
builder.Services.AddSingleton<IDesiredStateManifestStore>(
    new FileDesiredStateManifestStore(dsmDirectory));

// Live DSM feed: periodic kubectl snapshot → evaluate → cached report.
// Disabled unless Omega:DesiredState:LiveFeedEnabled — a host without
// cluster access must not shell out to kubectl unexpectedly, and a disabled
// feed yields no reports rather than fabricated ones.
builder.Services.AddSingleton<DesiredStateReportCache>();
builder.Services.AddSingleton<IActualStateSnapshotSource, KubectlActualStateSnapshotSource>();
if (builder.Configuration.GetValue("Omega:DesiredState:LiveFeedEnabled", false))
{
    builder.Services.AddSingleton(sp =>
    {
        var seconds = builder.Configuration.GetValue(
            "Omega:DesiredState:EvaluationIntervalSeconds", 300);
        return new DesiredStateEvaluationWorker(
            sp.GetRequiredService<IDesiredStateManifestStore>(),
            sp.GetRequiredService<IActualStateSnapshotSource>(),
            sp.GetRequiredService<DesiredStateEvaluator>(),
            sp.GetRequiredService<DesiredStateReportCache>(),
            sp.GetRequiredService<ILogger<DesiredStateEvaluationWorker>>())
        {
            Interval = TimeSpan.FromSeconds(Math.Clamp(seconds, 15, 86400)),
        };
    });
    builder.Services.AddHostedService(sp =>
        sp.GetRequiredService<DesiredStateEvaluationWorker>());
}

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

app.UseSwagger();
app.UseSwaggerUI();
app.MapHealthChecks("/health");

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
app.MapPost("/omega/seals", (SealRequest req, HarmonicSealService seals) =>
{
    if (!Enum.TryParse<SealTier>(req.Tier, ignoreCase: true, out var tier))
        return Results.BadRequest(new { error = $"unknown tier {req.Tier}" });
    try
    {
        return Results.Ok(seals.Create(tier, req.Evidence, req.LedgerEntries, req.Dependencies,
            req.PolicyCommitment, req.AuthorityCommitment, req.Signatures, req.Scope,
            req.Limitations, req.PreviousSealId, DateTimeOffset.UtcNow));
    }
    catch (InvalidOperationException ex)
    {
        return Results.BadRequest(new { error = ex.Message });
    }
});

app.MapPost("/omega/seals/verify", (HarmonicSeal seal, HarmonicSealService seals) =>
    Results.Ok(new { valid = seals.Verify(seal) }));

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

// ---- Desired state manifests (Ω07 convergence inputs) ---------------------
app.MapGet("/omega/desired-state/manifests", (IDesiredStateManifestStore store) =>
    Results.Ok(new
    {
        manifests = store.List()
            .Select(m => new
            {
                manifestId = m.ManifestId,
                scope = m.Scope.ToString(),
                scopeKey = m.ScopeKey,
                version = m.Version,
                componentCount = m.Components.Count,
                contentHash = m.ComputeContentHash(),
            })
            .OrderBy(m => m.manifestId, StringComparer.Ordinal),
        loadWarnings = store.LoadWarnings,
    }));

app.MapPost("/omega/desired-state/manifests/reload", (IDesiredStateManifestStore store) =>
{
    store.Reload();
    return Results.Ok(new
    {
        manifests = store.List().Count,
        loadWarnings = store.LoadWarnings,
    });
});

app.MapPost("/omega/desired-state/evaluate",
    (DesiredStateEvaluateRequest req, IDesiredStateManifestStore store,
     DesiredStateEvaluator evaluator) =>
    {
        if (string.IsNullOrWhiteSpace(req.ManifestId))
            return Results.BadRequest(new { error = "manifestId is required" });
        if (string.IsNullOrWhiteSpace(req.KubectlDeploymentsJson))
            return Results.BadRequest(new { error = "kubectlDeploymentsJson is required" });
        if (store.Get(req.ManifestId) is not { } manifest)
            return Results.NotFound(new { error = $"unknown manifest {req.ManifestId}" });

        // Fail-closed by construction: unparseable kubectl output yields an
        // empty snapshot with counted warnings and an Incomplete verdict —
        // never a fabricated convergence.
        var snapshot = ActualStateSnapshot.FromKubectlDeploymentsJson(
            req.KubectlDeploymentsJson, req.ClusterContext ?? "unknown");
        return Results.Ok(evaluator.Evaluate(manifest, snapshot, req.Strict));
    });

// ---- Live feed reports ----------------------------------------------------
// Last live evaluation per manifest. A manifest never evaluated answers 404;
// an unavailable snapshot is reported as SNAPSHOT_UNAVAILABLE, not folded
// into a verdict.
app.MapGet("/omega/desired-state/reports", (DesiredStateReportCache cache) =>
    Results.Ok(new { reports = cache.All().OrderBy(r => r.ManifestId, StringComparer.Ordinal) }));

app.MapGet("/omega/desired-state/report/{manifestId}",
    (string manifestId, DesiredStateReportCache cache) =>
        cache.Get(manifestId) is { } evaluation
            ? Results.Ok(evaluation)
            : Results.NotFound(new
            {
                error = "NO_LIVE_EVALUATION",
                detail = $"manifest {manifestId} has no live evaluation yet — " +
                    "the feed is disabled or its first cycle has not completed",
            }));

app.MapPost("/omega/desired-state/evaluate-now",
    async (DesiredStateEvaluationWorker? worker, CancellationToken ct) =>
        worker is null
            ? Results.Json(
                new
                {
                    error = "LIVE_FEED_DISABLED",
                    detail = "Omega:DesiredState:LiveFeedEnabled is not set",
                },
                statusCode: StatusCodes.Status503ServiceUnavailable)
            : Results.Ok(new { evaluations = await worker.EvaluateOnceAsync(ct) }));

app.MapGet("/omega/desired-state/evaluate/{manifestId}",
    async (string manifestId, IDesiredStateManifestStore store,
           DesiredStateEvaluator evaluator, IConfiguration config,
           IWebHostEnvironment env, CancellationToken ct, bool strict = false) =>
    {
        if (store.Get(manifestId) is not { } manifest)
            return Results.NotFound(new { error = $"unknown manifest {manifestId}" });

        // The observed half comes from a captured `kubectl get deploy -o json`
        // file on disk — the same feed the POST endpoint accepts inline. No
        // configured path means UNCONFIGURED; an unreadable file means
        // SNAPSHOT_UNAVAILABLE. The host never fabricates observed state.
        var configured = config["Omega:DesiredState:SnapshotFile"];
        if (string.IsNullOrWhiteSpace(configured))
        {
            return Results.Json(
                new
                {
                    error = "UNCONFIGURED",
                    detail = "Omega:DesiredState:SnapshotFile is not set — no on-disk snapshot feed is configured",
                },
                statusCode: StatusCodes.Status503ServiceUnavailable);
        }

        string json;
        string path;
        try
        {
            path = Path.GetFullPath(configured, env.ContentRootPath);
            json = await File.ReadAllTextAsync(path, ct);
        }
        catch (Exception ex) when (ex is IOException or UnauthorizedAccessException
            or ArgumentException or System.Security.SecurityException
            or NotSupportedException)
        {
            return Results.Json(
                new
                {
                    error = "SNAPSHOT_UNAVAILABLE",
                    detail = $"snapshot file could not be read: {ex.Message}",
                },
                statusCode: StatusCodes.Status503ServiceUnavailable);
        }

        var snapshot = ActualStateSnapshot.FromKubectlDeploymentsJson(json);
        return Results.Ok(evaluator.Evaluate(manifest, snapshot, strict));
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

/// <summary>
/// Body for POST /omega/desired-state/evaluate — the manifest to evaluate
/// against plus the raw `kubectl get deploy -o json` output that becomes the
/// observed snapshot. <see cref="Strict"/> promotes undeclared observed
/// components from informational extras to divergence.
/// </summary>
public sealed record DesiredStateEvaluateRequest(
    string ManifestId,
    string KubectlDeploymentsJson,
    bool Strict)
{
    /// <summary>
    /// Optional kube-context recorded on the snapshot for evidence; defaults
    /// to "unknown" when the caller does not name the source cluster.
    /// </summary>
    public string? ClusterContext { get; init; }
}
