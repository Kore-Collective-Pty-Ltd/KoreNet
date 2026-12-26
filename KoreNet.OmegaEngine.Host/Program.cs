using Common.Fabric;
using KoreNet.OmegaEngine.Capabilities;
using KoreNet.OmegaEngine.Cascades;
using KoreNet.OmegaEngine.DesiredState;
using KoreNet.OmegaEngine.Extensions;
using KoreNet.OmegaEngine.Harmonic;
using KoreNet.OmegaEngine.Host;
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

// Scale-control instruction store: the durable human scale-down corpus the
// reconciler honours (config/scale-control/instructions; see the corpus
// README). Bound to Omega:ScaleControl:InstructionDirectory. A missing
// directory surfaces as a load warning, never a startup failure — an empty
// instruction set means the approved floor is the only answer automation
// may produce.
var sdiDirConfig = builder.Configuration["Omega:ScaleControl:InstructionDirectory"];
var sdiDirectory = sdiDirConfig;
if (string.IsNullOrWhiteSpace(sdiDirectory))
{
    sdiDirectory = Path.Combine(
        builder.Environment.ContentRootPath, "config", "scale-control", "instructions");
}
else
{
    try
    {
        sdiDirectory = Path.GetFullPath(sdiDirConfig, builder.Environment.ContentRootPath);
    }
    catch (Exception ex) when (ex is ArgumentException or NotSupportedException
        or System.Security.SecurityException)
    {
        // fall through with the configured value; the store accounts for it.
    }
}
builder.Services.AddSingleton<IScaleInstructionStore>(
    new FileScaleInstructionStore(sdiDirectory));
builder.Services.AddSingleton<ScaleReconcileReportCache>();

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
            sp.GetRequiredService<ILogger<DesiredStateEvaluationWorker>>(),
            scaleInstructions: sp.GetRequiredService<IScaleInstructionStore>(),
            scaleReports: sp.GetRequiredService<ScaleReconcileReportCache>())
        {
            Interval = TimeSpan.FromSeconds(Math.Clamp(seconds, 15, 86400)),
        };
    });
    builder.Services.AddHostedService(sp =>
        sp.GetRequiredService<DesiredStateEvaluationWorker>());
}

// Capability certification probe loop: runs every registered capability's
// self-verification probe on a cadence and submits evidence to the
// OmegaCertificationService boundary (directive section 7 intake). Without a
// configured endpoint the worker still executes probes and reports them as
// unsubmitted — it never fabricates certification evidence.
builder.Services.AddHostedService<CapabilityProbeWorker>();

// Closed loop (cascade -> seal -> anchor). The anchor submitter is wired
// only when an anchor gateway endpoint is configured — without one the loop
// endpoint reports UNANCHORED, never a synthesised receipt.
var anchorEndpoint = builder.Configuration["Omega:AnchorEndpoint"];
builder.Services.AddHttpClient();
var korechainRpc = builder.Configuration["Omega:KoreChainRpc"];
var anchorContract = builder.Configuration["Omega:AnchorContract"];
var anchorSignerKey = builder.Configuration["Omega:AnchorSignerKey"];
var anchorChainId = long.TryParse(builder.Configuration["Omega:AnchorChainId"], out var cid) ? cid : 7777L;
// Anchor rail selection: Omega:AnchorRail = fabric | korechain | auto.
// "fabric" requires Omega:FabricGatewayUrl (the fabgw REST shim). "auto"
// preserves the historical precedence: KoreChain EVM config first, then the
// Fabric gateway when present, then the generic HTTP endpoint, then null.
var anchorRail = builder.Configuration["Omega:AnchorRail"] ?? "auto";
var fabricGatewayUrl = builder.Configuration["Omega:FabricGatewayUrl"];
var useFabric = anchorRail.Equals("fabric", StringComparison.OrdinalIgnoreCase)
    || (anchorRail.Equals("auto", StringComparison.OrdinalIgnoreCase)
        && !string.IsNullOrWhiteSpace(fabricGatewayUrl)
        && (string.IsNullOrWhiteSpace(korechainRpc) || string.IsNullOrWhiteSpace(anchorContract) || string.IsNullOrWhiteSpace(anchorSignerKey)));
builder.Services.AddSingleton<Common.Fabric.FinancialTruthEnforcement.Interfaces.IChainAnchorSubmitter>(sp =>
    useFabric && !string.IsNullOrWhiteSpace(fabricGatewayUrl)
        ? new KoreNet.OmegaEngine.Orchestration.FabricAnchorSubmitter(
            sp.GetRequiredService<IHttpClientFactory>().CreateClient(), fabricGatewayUrl)
        : !string.IsNullOrWhiteSpace(korechainRpc) && !string.IsNullOrWhiteSpace(anchorContract) && !string.IsNullOrWhiteSpace(anchorSignerKey)
        ? new KoreNet.OmegaEngine.Orchestration.KoreChainRpcAnchorSubmitter(
            korechainRpc, anchorSignerKey, anchorContract, anchorChainId, "korechain-7777")
        : string.IsNullOrWhiteSpace(anchorEndpoint)
        ? new KoreNet.OmegaEngine.Orchestration.NullChainAnchorSubmitter()
        : new KoreNet.OmegaEngine.Orchestration.HttpChainAnchorSubmitter(
            sp.GetRequiredService<IHttpClientFactory>().CreateClient(), anchorEndpoint));
builder.Services.AddSingleton<KoreNet.OmegaEngine.Orchestration.ClosedLoopOrchestrator>();

// Digital twins (§30-32): domain definitions are code-fixed
// (TwinDomains.All — ledger/institution/vault/corridor, each with a scenario
// library). Snapshots come from a file-backed store bound to
// Omega:Twins:SnapshotDirectory (default config/twins under the content
// root; a relative configured path resolves against the content root too).
// A missing directory surfaces as a load warning and SNAPSHOT_UNAVAILABLE
// on the endpoints — the twin never fabricates positions, and callers may
// alternately supply their own positions inline (labelled caller-supplied).
builder.Services.AddSingleton(
    new KoreNet.OmegaEngine.Twins.TwinDomainRegistry(KoreNet.OmegaEngine.Twins.TwinDomains.All()));
var twinDirConfig = builder.Configuration["Omega:Twins:SnapshotDirectory"];
var twinDirectory = twinDirConfig;
if (string.IsNullOrWhiteSpace(twinDirectory))
{
    twinDirectory = Path.Combine(
        builder.Environment.ContentRootPath, "config", "twins");
}
else
{
    try
    {
        twinDirectory = Path.GetFullPath(twinDirectory, builder.Environment.ContentRootPath);
    }
    catch (Exception ex) when (ex is ArgumentException or NotSupportedException
        or System.Security.SecurityException)
    {
        // fall through with the configured value; the store accounts for it.
    }
}
builder.Services.AddSingleton<KoreNet.OmegaEngine.Twins.ITwinSnapshotStore>(
    new KoreNet.OmegaEngine.Twins.FileTwinSnapshotStore(twinDirectory));

builder.Services.AddSingleton<SelfMetrics>();

var app = builder.Build();

// Request-observation middleware: feeds real latency/rate samples into
// SelfMetrics so the Ω03 live feed reports measured values, not baselines.
app.Use(async (ctx, next) =>
{
    var sw = System.Diagnostics.Stopwatch.StartNew();
    try { await next(); }
    finally { ctx.RequestServices.GetService<SelfMetrics>()?.RecordRequest(sw.Elapsed); }
});

app.UseSwagger();
app.UseSwaggerUI();
app.MapHealthChecks("/health");

// Ω03 self-feed: GET /omega/ultra/feed/{metric} → {"value": n} or 404 when the
// metric has no real sample — consumed by HttpMetricsFeed via
// Omega:Ultra:MetricsEndpoint and by any other assessor.
app.MapGet("/omega/ultra/feed/{metric}", (string metric, SelfMetrics metrics) =>
    metrics.Measure(metric) is { } v
        ? Results.Ok(new { value = v })
        : Results.NotFound(new { error = $"no live measurement for {metric}" }));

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

// ---- OMEGA-03 live runtime: measured metrics, scheduling, chaos resilience ---
// Declared baselines; live measurements come from the configured feed —
// unconfigured or unreachable metrics report Unmeasured, never a guess.
app.MapGet("/omega/ultra/metrics", async (
    KoreNet.OmegaEngine.Engines.LiveMetricsAssessor assessor, CancellationToken ct) =>
{
    IReadOnlyList<OmegaUltraService.Metric> declared =
    [
        new("req_latency_p95_ms", 50, null, LowerIsBetter: true),
        new("request_rate", 1, null, LowerIsBetter: false),
        new("gc_heap_mb", 500, null, LowerIsBetter: true),
        new("pod_cpu_pct", 70, null, LowerIsBetter: true),
        new("pod_mem_pct", 80, null, LowerIsBetter: true),
        new("db_p99", 50, null, LowerIsBetter: true),   // no DB sampler — stays Unmeasured
    ];
    var assessment = await assessor.AssessAsync(declared, ct);
    return Results.Ok(assessment);
});

// Chaos resilience: scores recorded experiments in the configured evidence
// directory against the SLA bound. No evidence files → score 0 + zero
// violations is reported as absent evidence, not as resilience.
app.MapGet("/omega/ultra/resilience", async (
    double? maxRecoverySeconds,
    KoreNet.OmegaEngine.Engines.ChaosResilienceAssessor assessor, CancellationToken ct) =>
{
    var sla = TimeSpan.FromSeconds(maxRecoverySeconds is > 0 ? maxRecoverySeconds.Value : 300);
    var (score, violations) = await assessor.AssessAsync(sla, ct);
    return Results.Ok(new { slaSeconds = sla.TotalSeconds, score, violations });
});

// Dependency-aware scheduling: the request supplies item -> dependencies;
// the engine waves them topologically (cyclic workloads rejected) and each
// item executes real work — it resolves as a cascade payload ref through the
// registered resolver, so a wave only succeeds on resolvable work.
app.MapPost("/omega/ultra/schedule", async (
    Dictionary<string, string[]> req,
    KoreNet.OmegaEngine.Engines.WorkloadScheduler scheduler,
    KoreNet.OmegaEngine.Cascades.ICascadePayloadResolver resolver,
    CancellationToken ct) =>
{
    var svc = new OmegaUltraService();
    var work = (req ?? new()).ToDictionary(
        kv => kv.Key, kv => (IReadOnlyList<string>)(kv.Value ?? []).ToList());
    var waves = svc.Schedule(work);
    if (waves is null)
        return Results.BadRequest(new { error = "cyclic or unresolvable workload — refused, not half-run" });
    var run = await scheduler.RunAsync(
        waves, async (item, c) => await resolver.ResolveAsync(item, c) is not null, ct);
    return Results.Ok(run);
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
        return Results.Ok(evaluator.Evaluate(manifest, req.ToSnapshot(), req.Strict));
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

// ---- Scale control ---------------------------------------------------------
// The durable human scale-down corpus and the latest reconcile reports.
// Read-only: instructions are authored as files under the instruction
// directory by an authenticated human — the host never mints them, and
// there is deliberately no endpoint that issues, amends or revokes an
// instruction. Agents hold no scale-down authority.
app.MapGet("/omega/scale-control/instructions", (IScaleInstructionStore store) =>
    Results.Ok(new
    {
        instructions = store.List()
            .Select(i => new
            {
                instructionId = i.InstructionId,
                issuedBy = new { i.IssuedBy.HumanIdentity, i.IssuedBy.Authority },
                i.AuthenticatedBy,
                scope = new
                {
                    kind = i.Scope.Kind.ToString(),
                    i.Scope.Namespace,
                    i.Scope.Selector,
                },
                i.RequestedReplicas,
                i.IssuedAt,
                i.ExpiresAt,
                i.RestorationCondition,
                status = i.Status.ToString(),
                reason = i.Reason,
            })
            .OrderBy(i => i.instructionId, StringComparer.Ordinal),
        loadWarnings = store.LoadWarnings,
    }));

app.MapPost("/omega/scale-control/instructions/reload", (IScaleInstructionStore store) =>
{
    store.Reload();
    return Results.Ok(new
    {
        instructions = store.List().Count,
        loadWarnings = store.LoadWarnings,
    });
});

app.MapGet("/omega/scale-control/reports", (ScaleReconcileReportCache cache) =>
    Results.Ok(new
    {
        reports = cache.All()
            .OrderBy(r => r.ManifestId, StringComparer.Ordinal),
    }));

app.MapGet("/omega/scale-control/report/{manifestId}",
    (string manifestId, ScaleReconcileReportCache cache) =>
        cache.Get(manifestId) is { } evaluation
            ? Results.Ok(evaluation)
            : Results.NotFound(new
            {
                error = "NO_SCALE_EVALUATION",
                detail = $"manifest {manifestId} has no live scale reconcile yet — " +
                    "the feed is disabled or its first cycle has not completed",
            }));

// On-demand reconcile: manifest targets + a supplied kubectl snapshot → the
// same report the live worker produces. The instruction corpus is re-read
// so a just-issued instruction binds this call, not the next cycle.
app.MapPost("/omega/scale-control/evaluate",
    (DesiredStateEvaluateRequest req, IDesiredStateManifestStore store,
     IScaleInstructionStore instructions) =>
    {
        if (string.IsNullOrWhiteSpace(req.ManifestId))
            return Results.BadRequest(new { error = "manifestId is required" });
        if (string.IsNullOrWhiteSpace(req.KubectlDeploymentsJson))
            return Results.BadRequest(new { error = "kubectlDeploymentsJson is required" });
        if (store.Get(req.ManifestId) is not { } manifest)
            return Results.NotFound(new { error = $"unknown manifest {req.ManifestId}" });

        var snapshot = req.ToSnapshot();
        instructions.Reload();
        var report = ScaleInstructionReconciler.Reconcile(
            DesiredStateEvaluationWorker.ToScaleTargets(manifest, snapshot),
            instructions.List(), DateTimeOffset.UtcNow);
        return Results.Ok(report);
    });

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

        // Optional CronJob half of the observed state. Configured but
        // unreadable fails closed the same way the Deployment feed does;
        // unconfigured simply means no CronJob observations this cycle.
        var cronJobsPath = config["Omega:DesiredState:CronJobsSnapshotFile"];
        if (!string.IsNullOrWhiteSpace(cronJobsPath))
        {
            try
            {
                var full = Path.GetFullPath(cronJobsPath, env.ContentRootPath);
                var cronJobsJson = await File.ReadAllTextAsync(full, ct);
                snapshot = ActualStateSnapshot.Merge(snapshot,
                    ActualStateSnapshot.FromKubectlCronJobsJson(cronJobsJson));
            }
            catch (Exception ex) when (ex is IOException or UnauthorizedAccessException
                or ArgumentException or System.Security.SecurityException
                or NotSupportedException)
            {
                return Results.Json(
                    new
                    {
                        error = "SNAPSHOT_UNAVAILABLE",
                        detail = $"cronjob snapshot file could not be read: {ex.Message}",
                    },
                    statusCode: StatusCodes.Status503ServiceUnavailable);
            }
        }

        return Results.Ok(evaluator.Evaluate(manifest, snapshot, strict));
    });

// ---- Digital twins (§30-32) ------------------------------------------------
// Read-only projection surface. Every response is non-authoritative by
// construction — the twin holds a defensive copy and stamps IsAuthoritative
// = false; there is no code path from a projection back to the source data.
app.MapGet("/omega/twins",
    (KoreNet.OmegaEngine.Twins.TwinDomainRegistry domains,
     KoreNet.OmegaEngine.Twins.ITwinSnapshotStore snaps) =>
    Results.Ok(new
    {
        domains = domains.All.OrderBy(d => d.DomainId, StringComparer.Ordinal).Select(d => new
        {
            domainId = d.DomainId,
            displayName = d.DisplayName,
            description = d.Description,
            floor = d.Floor,
            positionKeys = d.PositionKeys,
            scenarios = d.ScenarioLibrary.Select(s => s.Name),
            snapshotLoaded = snaps.Get(d.DomainId) is not null,
        }),
        loadWarnings = snaps.LoadWarnings,
    }));

app.MapPost("/omega/twins/snapshots/reload",
    (KoreNet.OmegaEngine.Twins.ITwinSnapshotStore snaps) =>
    {
        snaps.Reload();
        return Results.Ok(new
        {
            snapshots = snaps.List().Count,
            loadWarnings = snaps.LoadWarnings,
        });
    });

app.MapGet("/omega/twins/{domainId}/snapshot",
    (string domainId, KoreNet.OmegaEngine.Twins.TwinDomainRegistry domains,
     KoreNet.OmegaEngine.Twins.ITwinSnapshotStore snaps) =>
    {
        if (domains.Get(domainId) is not { } domain)
            return Results.NotFound(new { error = $"unknown twin domain {domainId}" });
        if (snaps.Get(domain.DomainId) is not { } stored)
        {
            return Results.Json(
                new
                {
                    error = "SNAPSHOT_UNAVAILABLE",
                    detail = $"domain {domain.DomainId} has no loaded snapshot — " +
                        "drop a snapshot file into the configured twin snapshot " +
                        "directory and POST /omega/twins/snapshots/reload, or pass " +
                        "positions inline on project/stress",
                },
                statusCode: StatusCodes.Status503ServiceUnavailable);
        }

        // Coverage is advisory: which declared keys the snapshot lacks and
        // which it carries beyond the declaration. Reported, never enforced.
        var missing = domain.PositionKeys
            .Where(k => !stored.Snapshot.Positions.ContainsKey(k))
            .OrderBy(k => k, StringComparer.Ordinal).ToList();
        var extra = stored.Snapshot.Positions.Keys
            .Where(k => !domain.PositionKeys.Contains(k, StringComparer.Ordinal))
            .OrderBy(k => k, StringComparer.Ordinal).ToList();

        return Results.Ok(new
        {
            domainId = domain.DomainId,
            snapshotId = stored.Snapshot.SnapshotId,
            asOf = stored.Snapshot.AsOf,
            source = stored.Source,
            positions = stored.Snapshot.Positions,
            missingPositionKeys = missing,
            extraPositionKeys = extra,
            isAuthoritative = false,
        });
    });

app.MapGet("/omega/twins/{domainId}/scenarios",
    (string domainId, KoreNet.OmegaEngine.Twins.TwinDomainRegistry domains) =>
        domains.Get(domainId) is not { } domain
            ? Results.NotFound(new { error = $"unknown twin domain {domainId}" })
            : Results.Ok(new
            {
                domainId = domain.DomainId,
                scenarios = domain.ScenarioLibrary.Select(s => new
                {
                    name = s.Name,
                    description = s.Description,
                    steps = s.Steps,
                }),
            }));

app.MapPost("/omega/twins/{domainId}/project",
    (string domainId, TwinProjectRequest req,
     KoreNet.OmegaEngine.Twins.TwinDomainRegistry domains,
     KoreNet.OmegaEngine.Twins.ITwinSnapshotStore snaps) =>
    {
        if (domains.Get(domainId) is not { } domain)
            return Results.NotFound(new { error = $"unknown twin domain {domainId}" });
        var (snap, snapSource, snapError) =
            ResolveTwinSnapshot(req.Positions, domain.DomainId, snaps);
        if (snap is null)
            return snapError!;

        // Exactly one scenario source: a library template by name, or a
        // concrete caller scenario. Templates materialise to absolute
        // amounts against this snapshot before they run — the materialised
        // steps are echoed back so the run is fully inspectable.
        KoreNet.OmegaEngine.Twins.Scenario concrete;
        if (!string.IsNullOrWhiteSpace(req.ScenarioName))
        {
            var template = domain.ScenarioLibrary.FirstOrDefault(s =>
                string.Equals(s.Name, req.ScenarioName, StringComparison.Ordinal));
            if (template is null)
                return Results.BadRequest(new
                {
                    error = $"unknown scenario '{req.ScenarioName}' for domain {domain.DomainId}",
                    available = domain.ScenarioLibrary.Select(s => s.Name),
                });
            concrete = KoreNet.OmegaEngine.Twins.TwinScenarioMaterialiser.Materialise(
                template, snap);
        }
        else if (req.Scenario is { } supplied)
        {
            if (ValidateScenario(supplied) is { } invalid)
                return invalid;
            concrete = supplied;
        }
        else
        {
            return Results.BadRequest(new
            {
                error = "supply scenarioName (a library template) or scenario (concrete steps)",
            });
        }

        var twin = new KoreNet.OmegaEngine.Twins.DigitalTwin(snap, domain.Floor);
        var projection = twin.Project(concrete);
        return Results.Ok(new
        {
            domainId = domain.DomainId,
            snapshotId = snap.SnapshotId,
            snapshotSource = snapSource,
            scenario = concrete,
            projection,
            isAuthoritative = false,
        });
    });

app.MapPost("/omega/twins/{domainId}/stress",
    (string domainId, TwinStressRequest req,
     KoreNet.OmegaEngine.Twins.TwinDomainRegistry domains,
     KoreNet.OmegaEngine.Twins.ITwinSnapshotStore snaps) =>
    {
        if (domains.Get(domainId) is not { } domain)
            return Results.NotFound(new { error = $"unknown twin domain {domainId}" });
        var (snap, snapSource, snapError) =
            ResolveTwinSnapshot(req.Positions, domain.DomainId, snaps);
        if (snap is null)
            return snapError!;

        // Scenario selection: named templates, or caller-supplied concrete
        // scenarios, or — when neither is given — the entire domain library.
        List<KoreNet.OmegaEngine.Twins.Scenario> scenarios;
        if (req.ScenarioNames is { Count: > 0 } names)
        {
            scenarios = [];
            foreach (var name in names)
            {
                var template = domain.ScenarioLibrary.FirstOrDefault(s =>
                    string.Equals(s.Name, name, StringComparison.Ordinal));
                if (template is null)
                    return Results.BadRequest(new
                    {
                        error = $"unknown scenario '{name}' for domain {domain.DomainId}",
                        available = domain.ScenarioLibrary.Select(s => s.Name),
                    });
                scenarios.Add(KoreNet.OmegaEngine.Twins.TwinScenarioMaterialiser
                    .Materialise(template, snap));
            }
        }
        else if (req.Scenarios is { Count: > 0 } supplied)
        {
            foreach (var s in supplied)
                if (ValidateScenario(s) is { } invalid)
                    return invalid;
            scenarios = [.. supplied];
        }
        else
        {
            scenarios = domain.ScenarioLibrary
                .Select(t => KoreNet.OmegaEngine.Twins.TwinScenarioMaterialiser
                    .Materialise(t, snap))
                .ToList();
        }

        if (scenarios.Count == 0)
            return Results.BadRequest(new { error = "no scenarios to run" });

        var twin = new KoreNet.OmegaEngine.Twins.DigitalTwin(snap, domain.Floor);
        var report = twin.Stress(scenarios);
        return Results.Ok(new
        {
            domainId = domain.DomainId,
            snapshotId = snap.SnapshotId,
            snapshotSource = snapSource,
            scenarios,
            stress = report,
            isAuthoritative = false,
        });
    });

// ---- Unified Omega Command Centre (§40 read surface) ----------------------
// Read-only aggregate console: one payload carrying the full capability
// register, live probe postures, cascade run counts, twin domains and the
// desired-state report index. Consoles read this; nothing here mutates state.
app.MapGet("/omega/command-centre",
    async (IEnumerable<IOmegaCapabilityService> caps,
           KoreNet.OmegaEngine.Twins.TwinDomainRegistry twinDomains,
           IDesiredStateManifestStore manifestStore,
           CancellationToken ct) =>
    {
        var descriptors = caps.Select(c => c.Descriptor).OrderBy(d => d.CapabilityId).ToList();
        var probes = new Dictionary<string, object?>(StringComparer.Ordinal);
        foreach (var cap in caps)
        {
            try
            {
                var probe = await cap.ProbeAsync(ct);
                probes[cap.Descriptor.CapabilityId] = new
                {
                    operational = probe.Operational,
                    findings = probe.Findings,
                    evidenceDigest = probe.EvidenceDigest,
                };
            }
            catch (OperationCanceledException) { throw; }
            catch (Exception ex)
            {
                probes[cap.Descriptor.CapabilityId] = new
                {
                    operational = (bool?)null,
                    posture = "probe-failed",
                    error = ex.Message,
                };
            }
        }

        return Results.Ok(new
        {
            generatedAt = DateTimeOffset.UtcNow,
            capabilityCount = descriptors.Count,
            capabilities = descriptors.Select(d => new
            {
                d.CapabilityId, d.Name, d.CertificationScope, d.Dependencies,
            }),
            probePostures = probes,
            twinDomains = twinDomains.All.Select(d => new { d.DomainId }),
            desiredStateManifests = manifestStore.List().Select(m => new { m.ManifestId }),
            desks = new[]
            {
                "capabilities", "seals", "cascades", "closed-loop", "mqsga",
                "desired-state", "scale-control", "twins",
            },
        });
    });

app.Run();

/// <summary>
/// Resolve the positions half of a twin run. Caller-supplied positions win
/// and are honestly labelled caller-supplied — the host did not verify them.
/// Otherwise the store's snapshot for the domain; if the domain has no
/// loaded snapshot the run fails closed with SNAPSHOT_UNAVAILABLE rather
/// than projecting fabricated positions.
/// </summary>
static (KoreNet.OmegaEngine.Twins.TwinSnapshot? Snapshot, string? Source, IResult? Error)
    ResolveTwinSnapshot(
        IReadOnlyDictionary<string, decimal>? positions,
        string domainId,
        KoreNet.OmegaEngine.Twins.ITwinSnapshotStore snaps)
{
    if (positions is { Count: > 0 })
    {
        if (positions.Count > 1000)
        {
            return (null, null, Results.BadRequest(new
            {
                error = $"positions dictionary too large ({positions.Count} > 1000)",
            }));
        }
        if (positions.Keys.Any(string.IsNullOrWhiteSpace))
        {
            return (null, null, Results.BadRequest(new
            {
                error = "positions may not carry blank position ids",
            }));
        }
        return (new KoreNet.OmegaEngine.Twins.TwinSnapshot(
            $"caller-supplied:{domainId}",
            DateTimeOffset.UtcNow,
            positions), "caller-supplied", null);
    }

    if (snaps.Get(domainId) is { } stored)
        return (stored.Snapshot, stored.Source ?? "store", null);

    return (null, null, Results.Json(
        new
        {
            error = "SNAPSHOT_UNAVAILABLE",
            detail = $"domain {domainId} has no loaded snapshot and no positions " +
                "were supplied — drop a snapshot file into the configured twin " +
                "snapshot directory and POST /omega/twins/snapshots/reload, or " +
                "pass positions inline",
        },
        statusCode: StatusCodes.Status503ServiceUnavailable));
}

/// <summary>
/// Bound a caller-supplied scenario: at most 500 steps, recognised actions,
/// non-blank position ids. (The engine already refuses unknown actions by
/// recording a breach; validating here turns a malformed request into a 400
/// instead of a misleading projection.)
/// </summary>
static IResult? ValidateScenario(KoreNet.OmegaEngine.Twins.Scenario scenario)
{
    if (string.IsNullOrWhiteSpace(scenario.Name))
        return Results.BadRequest(new { error = "scenario name is required" });
    if (scenario.Steps.Count > 500)
        return Results.BadRequest(new
        {
            error = $"scenario too large ({scenario.Steps.Count} steps > 500)",
        });
    foreach (var step in scenario.Steps)
    {
        if (step.Action is not ("transfer" or "adjust"))
            return Results.BadRequest(new { error = $"unknown action '{step.Action}'" });
        if (string.IsNullOrWhiteSpace(step.PositionId))
            return Results.BadRequest(new { error = "step positionId is required" });
    }
    return null;
}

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

    /// <summary>
    /// Optional raw <c>kubectl get cronjobs -o json</c> output. When supplied
    /// it is merged into the observed snapshot so CronJob-kind desired
    /// components (e.g. scheduled snapshotters) are evaluated rather than
    /// reported missing.
    /// </summary>
    public string? KubectlCronJobsJson { get; init; }

    /// <summary>Merge supplied kubectl outputs into one observed snapshot.</summary>
    public ActualStateSnapshot ToSnapshot()
    {
        var snapshot = ActualStateSnapshot.FromKubectlDeploymentsJson(
            KubectlDeploymentsJson, ClusterContext ?? "unknown");
        return string.IsNullOrWhiteSpace(KubectlCronJobsJson)
            ? snapshot
            : ActualStateSnapshot.Merge(snapshot, ActualStateSnapshot.FromKubectlCronJobsJson(
                KubectlCronJobsJson, ClusterContext ?? "unknown"));
    }
}

/// <summary>
/// Body for POST /omega/twins/{domainId}/project — either a library
/// <see cref="ScenarioName"/> (materialised against the resolved snapshot)
/// or a concrete caller <see cref="Scenario"/>. <see cref="Positions"/>
/// supplies ad-hoc positions; omit it to run against the store's snapshot.
/// </summary>
public sealed record TwinProjectRequest(
    string? ScenarioName,
    KoreNet.OmegaEngine.Twins.Scenario? Scenario,
    IReadOnlyDictionary<string, decimal>? Positions);

/// <summary>
/// Body for POST /omega/twins/{domainId}/stress — named library templates,
/// or concrete caller scenarios, or neither (the whole domain library).
/// </summary>
public sealed record TwinStressRequest(
    IReadOnlyList<string>? ScenarioNames,
    IReadOnlyList<KoreNet.OmegaEngine.Twins.Scenario>? Scenarios,
    IReadOnlyDictionary<string, decimal>? Positions);
