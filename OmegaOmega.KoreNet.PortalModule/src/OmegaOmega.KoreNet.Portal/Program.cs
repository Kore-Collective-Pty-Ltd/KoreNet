using KoreNet.OmegaEngine.EndState;
using KoreNet.OmegaEngine.Extensions;
using KoreNet.OmegaEngine.Mqsga;
using Microsoft.AspNetCore.Builder;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using OmegaOmega.KoreNet.Core.Options;
using OmegaOmega.KoreNet.Core.Services;
using OmegaOmega.KoreNet.Infrastructure.Services;
using OmegaOmega.KoreNet.Infrastructure.Extensions;
using OmegaOmega.KoreNet.Infrastructure.Hubs;
using KoreNet.Common.Extensions;
using KoreNet.Shared.Extensions;
using KoreNet.Config.Extensions;
using KoreNet.Auth.Extensions;
using KoreNet.Auth.Services;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddRazorPages();
builder.Services.AddServerSideBlazor();

builder.Services.Configure<OmegaOmegaPortalOptions>(
    builder.Configuration.GetSection("OmegaOmegaPortal"));

// Add KoreNet shared library services
builder.Services.AddKoreNetCommon(builder.Configuration);
builder.Services.AddKoreNetShared();
builder.Services.AddKoreNetConfig(builder.Configuration);
builder.Services.AddKoreNetAuth(builder.Configuration);

// Add KoreNet integration services (REST clients for all KoreNet modules)
builder.Services.AddKoreNetIntegration(builder.Configuration);
builder.Services.AddKoreNetSignalR();

// Register OmegaOmega portal-specific services (API implementations)
builder.Services.AddSingleton<IVisibilityService, ApiVisibilityService>();
builder.Services.AddSingleton<IVaultSummaryService, ApiVaultSummaryService>();
builder.Services.AddSingleton<IRailSummaryService, ApiRailSummaryService>();
builder.Services.AddSingleton<IQuestHyperledgerQuantumService, ApiQuestHyperledgerQuantumService>();

// OMEGAOMEGA end-state (§3/§5): capability services back the measured probe
// feed; the evidence store is MSSQL when Omega:SqlServer + Omega:SqlDatabase
// are configured (Workload Identity) or Omega:SqlConnectionString is supplied
// (SAS fallback for environments without managed identity), otherwise explicit
// session memory — the surface always reports which mode it is in.
builder.Services.AddOmegaCapabilities();
var omegaSqlServer = builder.Configuration["Omega:SqlServer"];
var omegaSqlDb = builder.Configuration["Omega:SqlDatabase"];
var omegaSqlCs = builder.Configuration["Omega:SqlConnectionString"]
    ?? builder.Configuration.GetConnectionString("Omega");
if (!string.IsNullOrWhiteSpace(omegaSqlCs))
{
    builder.Services.AddSingleton<System.Data.Common.DbConnection>(_ =>
        new Microsoft.Data.SqlClient.SqlConnection(omegaSqlCs));
}
else if (!string.IsNullOrWhiteSpace(omegaSqlServer) && !string.IsNullOrWhiteSpace(omegaSqlDb))
{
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
}
if (!string.IsNullOrWhiteSpace(omegaSqlCs)
    || (!string.IsNullOrWhiteSpace(omegaSqlServer) && !string.IsNullOrWhiteSpace(omegaSqlDb)))
{
    builder.Services.AddSingleton<IEndStateEvidenceStore>(sp =>
        new SqlEndStateEvidenceStore(sp.GetRequiredService<System.Data.Common.DbConnection>()));
    builder.Services.AddSingleton<IMqsgaAuditStore>(sp =>
        new SqlMqsgaAuditStore(sp.GetRequiredService<System.Data.Common.DbConnection>()));
    builder.Services.AddSingleton<IRemediationActionStore>(sp =>
        new SqlRemediationActionStore(sp.GetRequiredService<System.Data.Common.DbConnection>()));
}
else
{
    builder.Services.AddSingleton<IEndStateEvidenceStore, InMemoryEndStateEvidenceStore>();
    builder.Services.AddSingleton<IMqsgaAuditStore, InMemoryMqsgaAuditStore>();
    builder.Services.AddSingleton<IRemediationActionStore, InMemoryRemediationActionStore>();
}
builder.Services.AddSingleton<IReadOnlyDictionary<string, string>>(_ =>
    builder.Configuration.GetSection("Omega:HealthProbes").Get<Dictionary<string, string>>()
    ?? new Dictionary<string, string>());
// Event-propagation channel for the integration probe — durable MSSQL when a
// connection is registered, in-memory otherwise (the probe reports which).
builder.Services.AddSingleton<KoreNet.OmegaEngine.Cascades.ICascadeStore>(sp =>
    sp.GetService<System.Data.Common.DbConnection>() is { } conn
        ? new KoreNet.OmegaEngine.Cascades.SqlCascadeStore(conn)
        : new KoreNet.OmegaEngine.Cascades.InMemoryCascadeStore());
var omegaRepoRoot = builder.Configuration["Omega:RepoRoot"] ?? ".";
var omegaSelfUrl = builder.Configuration["Omega:SelfUrl"] ?? "http://localhost:8080";
builder.Services.AddSingleton<IEndStateService>(sp => new EndStateService(
    sp.GetRequiredService<IEndStateEvidenceStore>(),
    sp.GetRequiredService<IMqsgaAuditStore>(),
    sp.GetRequiredService<IRemediationActionStore>(),
    sp.GetServices<KoreNet.OmegaEngine.Capabilities.IOmegaCapabilityService>(),
    sp.GetRequiredService<IReadOnlyDictionary<string, string>>(),
    repoRoot: omegaRepoRoot,
    cascadeStore: sp.GetRequiredService<KoreNet.OmegaEngine.Cascades.ICascadeStore>(),
    selfBaseUrl: omegaSelfUrl,
    publicBaseUrl: builder.Configuration["Omega:PublicUrl"]));
builder.Services.AddSingleton<IMqsgaService, MqsgaAuditService>();

// §9 identity: Entra JWT bearer when Entra:TenantId + Entra:Audience are
// configured — OperatorContext then resolves claims instead of dev headers.
var entraTenant = builder.Configuration["Entra:TenantId"];
var entraAudience = builder.Configuration["Entra:Audience"];
var entraConfigured = !string.IsNullOrWhiteSpace(entraTenant) && !string.IsNullOrWhiteSpace(entraAudience);
if (entraConfigured)
{
    builder.Services.AddAuthentication(Microsoft.AspNetCore.Authentication.JwtBearer.JwtBearerDefaults.AuthenticationScheme)
        .AddJwtBearer(o =>
        {
            o.Authority = $"https://login.microsoftonline.com/{entraTenant}/v2.0";
            o.Audience = entraAudience;
        });
    builder.Services.AddAuthorization();
}

// Use KoreNet.Auth RoleContextService as the primary role context
// The OmegaOmega portal's IRoleContextService interface is compatible
builder.Services.AddSingleton<OmegaOmega.KoreNet.Core.Services.IRoleContextService>(_ =>
{
    // Default role is Admin, can be changed at runtime through UI.
    return new OmegaOmega.KoreNet.Infrastructure.Services.RoleContextService();
});

var app = builder.Build();

if (!app.Environment.IsDevelopment())
{
    app.UseExceptionHandler("/Error");
    app.UseHsts();
}

app.UseHttpsRedirection();
app.Use(async (context, next) =>
{
    context.Response.OnStarting(() =>
    {
        var headers = context.Response.Headers;
        headers["X-Content-Type-Options"] = "nosniff";
        headers["X-Frame-Options"] = "SAMEORIGIN";
        headers["X-XSS-Protection"] = "1; mode=block";
        headers["Referrer-Policy"] = "strict-origin-when-cross-origin";
        var ct = context.Response.ContentType;
        if (ct != null && ct.StartsWith("text/html", StringComparison.OrdinalIgnoreCase))
            headers["Cache-Control"] = "no-cache, no-store, must-revalidate";
        return Task.CompletedTask;
    });
    await next();
});
app.UseStaticFiles();
app.UseRouting();
if (entraConfigured)
{
    app.UseAuthentication();
    app.UseAuthorization();
}

app.MapBlazorHub();
app.MapHub<KoreNetHub>("/korenet-hub");
app.MapFallbackToPage("/_Host");
app.MapGet("/health", () => Results.Ok(new { status = "Healthy" }));

// OMEGAOMEGA end-state surface (§3/§5). The catalogue is the canonical §1
// registry; convergence merges recorded evidence with the live probe feed —
// entries without evidence report Discovered, never assumed states.
app.MapGet("/omega/catalogue", (IEndStateService svc) => Results.Ok(svc.GetCatalogue()));

// Per-capability API surface: invokes the registered IOmegaCapabilityService
// and returns its real self-verification probe — the endpoint the integration
// probe measures for apis_functional / workflows_execute.
app.MapGet("/omega/capabilities/{id}/probe", async (string id, IEnumerable<KoreNet.OmegaEngine.Capabilities.IOmegaCapabilityService> caps, CancellationToken ct) =>
{
    var cap = caps.FirstOrDefault(c => string.Equals(
        c.Descriptor.CapabilityId, id, StringComparison.OrdinalIgnoreCase));
    if (cap is null) return Results.NotFound(new { error = $"unknown capability '{id}'" });
    var probe = await cap.ProbeAsync(ct);
    return Results.Ok(probe);
});
app.MapGet("/omega/endstate", async (IEndStateService svc, CancellationToken ct) =>
    Results.Ok(await svc.GetConvergenceAsync(ct)));

// Optional spec surface: per-capability certification dossier — the evaluated
// report entry joined with its stored evidence record (verification posture,
// provenance source, MQSGA audit binding). Literal /omega/endstate/meta keeps
// precedence over this parameterised route.
app.MapGet("/omega/endstate/{id}", async (string id, IEndStateService svc, CancellationToken ct) =>
{
    var report = await svc.GetConvergenceAsync(ct);
    var entry = report.Entries.FirstOrDefault(e =>
        string.Equals(e.CatalogueId, id, StringComparison.OrdinalIgnoreCase));
    if (entry is null)
        return Results.NotFound(new { error = $"unknown catalogue entry '{id}'" });
    var evidence = (await svc.GetEvidenceRecordsAsync(ct)).FirstOrDefault(e =>
        string.Equals(e.CatalogueId, id, StringComparison.OrdinalIgnoreCase));
    return Results.Ok(new OmegaEntryDossier(entry, evidence));
});
app.MapGet("/omega/endstate/meta", (IEndStateService svc) =>
    Results.Ok(new
    {
        persistenceMode = svc.PersistenceMode,
        catalogueCount = svc.GetCatalogue().Count,
        integration = svc.LastIntegrationSources,
    }));
app.MapGet("/omega/remediation", async (IEndStateService svc, CancellationToken ct) =>
    Results.Ok(await svc.GetRemediationQueueAsync(ct)));
app.MapGet("/omega/evidence", async (string? catalogueId, string? verification, IEndStateService svc, CancellationToken ct) =>
{
    var records = await svc.GetEvidenceRecordsAsync(ct);
    if (!string.IsNullOrWhiteSpace(catalogueId))
        records = records.Where(r => string.Equals(
            r.CatalogueId, catalogueId, StringComparison.OrdinalIgnoreCase)).ToList();
    if (!string.IsNullOrWhiteSpace(verification) &&
        Enum.TryParse<OmegaEvidenceVerification>(verification, ignoreCase: true, out var v))
        records = records.Where(r => r.Verification == v).ToList();
    return Results.Ok(records);
});

// Optional spec surface: the integration/dependency graph — catalogue edges
// joined with evaluated states. Read-only projection; feeds nothing.
app.MapGet("/omega/graph", async (IEndStateService svc, CancellationToken ct) =>
    Results.Ok(OmegaGraphProjection.Build(
        svc.GetCatalogue(), await svc.GetConvergenceAsync(ct))));

// Optional spec surface: external dependency tracking — deduplicated blockers
// attributed to every entry they hold back (/omega/lights lists them flat).
app.MapGet("/omega/blockers", async (IEndStateService svc, CancellationToken ct) =>
    Results.Ok(OmegaGraphProjection.BuildBlockers(await svc.GetConvergenceAsync(ct))));

// §7 Lights-On: a green indicator means verified readiness — every count here
// derives from evaluated evidence, never from "the container is running".
app.MapGet("/omega/lights", async (IEndStateService svc, CancellationToken ct) =>
{
    var report = await svc.GetConvergenceAsync(ct);
    return Results.Ok(new
    {
        persistenceMode = svc.PersistenceMode,
        report.Converged,
        certified = report.CertifiedCount,
        total = report.TotalCount,
        byState = report.Entries.GroupBy(e => e.State.ToString())
            .ToDictionary(g => g.Key, g => g.Count()),
        report.OpenBlockers,
        report.OpenFailures,
    });
});

var evidencePost = app.MapPost("/omega/endstate/evidence", async (HttpContext ctx, EndStateEvidenceRequest req, IEndStateService svc, CancellationToken ct) =>
{
    var identity = OperatorContext.IdentityOf(ctx);
    if (identity is null)
        return Results.Json(new { error = "operator identity required" }, statusCode: 401);
    var result = await svc.SubmitEvidenceAsync(req.Evidence, identity, ct);
    if (result.Ok) return Results.Ok(result.Value);
    return result.Error!.StartsWith("unknown catalogue", StringComparison.Ordinal)
        ? Results.NotFound(new { error = result.Error })
        : Results.BadRequest(new { error = result.Error });
});
var verifyPost = app.MapPost("/omega/endstate/verify", async (HttpContext ctx, EndStateVerifyRequest req, IEndStateService svc, CancellationToken ct) =>
{
    var identity = OperatorContext.IdentityOf(ctx);
    if (identity is null)
        return Results.Json(new { error = "verifier identity required" }, statusCode: 401);
    var result = await svc.VerifyEvidenceAsync(
        req.CatalogueId, identity, OperatorContext.PermissionsOf(ctx), req.Approve, req.Reason, ct);
    if (result.Ok) return Results.Ok(result.Value);
    return result.Error!.StartsWith("no evidence recorded", StringComparison.Ordinal)
        || result.Error!.StartsWith("unknown catalogue", StringComparison.Ordinal)
        ? Results.NotFound(new { error = result.Error })
        : Results.BadRequest(new { error = result.Error });
});
var refreshPost = app.MapPost("/omega/endstate/refresh", async (HttpContext ctx, IEndStateService svc, CancellationToken ct) =>
{
    if (OperatorContext.IdentityOf(ctx) is null)
        return Results.Json(new { error = "operator identity required" }, statusCode: 401);
    return Results.Ok(new { refreshed = await svc.RefreshEvidenceAsync(ct) });
});
var remediatePost = app.MapPost("/omega/remediation/action", async (HttpContext ctx, RemediationActionRequest req, IEndStateService svc, CancellationToken ct) =>
{
    var identity = OperatorContext.IdentityOf(ctx);
    if (identity is null)
        return Results.Json(new { error = "operator identity required" }, statusCode: 401);
    var result = await svc.RecordRemediationActionAsync(
        req.CatalogueId, req.Action, identity, req.Outcome, req.Detail, ct);
    if (result.Ok) return Results.Ok(result.Value);
    return result.Error!.StartsWith("unknown catalogue", StringComparison.Ordinal)
        ? Results.NotFound(new { error = result.Error })
        : Results.BadRequest(new { error = result.Error });
});
// When Entra is configured the JWT itself is the gate; the dev-header path is
// only for environments where no issuer exists yet.
if (entraConfigured)
{
    evidencePost.RequireAuthorization();
    verifyPost.RequireAuthorization();
    refreshPost.RequireAuthorization();
    remediatePost.RequireAuthorization();
}
app.MapGet("/omega/remediation/history/{catalogueId}", async (string catalogueId, IEndStateService svc, CancellationToken ct) =>
    Results.Ok(await svc.GetRemediationHistoryAsync(catalogueId, ct)));

// §24 MQSGA audit surface — the engine enforces auditor independence and the
// sixteen-gate set; produced reports are seal-verified then stored immutably.
app.MapPost("/omega/mqsga/audit", async (MqsgaAuditSubmission req, IMqsgaService svc, CancellationToken ct) =>
{
    var result = await svc.RunAuditAsync(req, ct);
    return result.Ok ? Results.Ok(result.Value) : Results.BadRequest(new { error = result.Error });
});
app.MapGet("/omega/mqsga/audit/{auditId}", async (string auditId, IMqsgaService svc, CancellationToken ct) =>
    await svc.GetAuditAsync(auditId, ct) is { } report ? Results.Ok(report) : Results.NotFound());
app.MapGet("/omega/mqsga/audits", async (IMqsgaService svc, CancellationToken ct) =>
    Results.Ok(await svc.GetAuditSummariesAsync(ct)));
app.MapGet("/omega/mqsga/audit/{auditId}/verify", async (string auditId, IMqsgaService svc, CancellationToken ct) =>
    await svc.VerifyAuditSealAsync(auditId, ct) is { } valid
        ? Results.Ok(new { auditId, sealValid = valid })
        : Results.NotFound());
app.MapGet("/omega/mqsga/subject/{subjectId}", async (string subjectId, IMqsgaService svc, CancellationToken ct) =>
    Results.Ok(await svc.GetSubjectAuditsAsync(subjectId, ct)));

// QUEST Hyperledger Quantum — spec-backed registry surface. Read endpoints
// proxy KoreNet.API /api/v1/quest-hyperledger/*; an unreachable backend
// returns the service's UNAVAILABLE state rather than fabricated panels.
app.MapGet("/quest-hyperledger/state", async (IQuestHyperledgerQuantumService svc, CancellationToken ct) =>
{
    var state = await svc.GetStateAsync(ct);
    return state.Available ? Results.Ok(state) : Results.Json(state, statusCode: 503);
});
app.MapGet("/quest-hyperledger/diagnostics", async (IQuestHyperledgerQuantumService svc, CancellationToken ct) =>
{
    var diag = await svc.GetDiagnosticsAsync(ct);
    return diag is null ? Results.StatusCode(503) : Results.Ok(diag);
});
app.MapPost("/quest-hyperledger/convert", async (QuestConvertRequest req, IQuestHyperledgerQuantumService svc, CancellationToken ct) =>
{
    var quote = await svc.ConvertAsync(req.Amount, req.From, req.To, ct);
    return quote is null ? Results.StatusCode(503) : Results.Ok(quote);
});

app.Run();

internal sealed record QuestConvertRequest(decimal Amount, string From, string To);
internal sealed record EndStateEvidenceRequest(OmegaEndStateEvidence Evidence);
internal sealed record EndStateVerifyRequest(string CatalogueId, bool Approve, string? Reason);
internal sealed record RemediationActionRequest(
    string CatalogueId, string Action, string Outcome, string? Detail);
internal sealed record OmegaEntryDossier(OmegaEndStateReport Report, OmegaEndStateEvidence? Evidence);

/// <summary>
/// Operator identity resolution for write endpoints. Authenticated principals
/// (Entra/M365 OIDC when configured) supply identity and "permissions" claims;
/// in development the X-Operator-Id / X-Operator-Permissions headers stand in.
/// No identity means the write is refused — endpoints never trust
/// client-supplied identity fields.
/// </summary>
internal static class OperatorContext
{
    public static string? IdentityOf(HttpContext ctx) =>
        ctx.User.Identity?.IsAuthenticated == true
            ? ctx.User.Identity.Name
            : ctx.Request.Headers["X-Operator-Id"].FirstOrDefault();

    public static IReadOnlyList<string> PermissionsOf(HttpContext ctx) =>
        ctx.User.Identity?.IsAuthenticated == true
            ? ctx.User.FindAll("permissions").Select(c => c.Value).ToList()
            : (IReadOnlyList<string>)(ctx.Request.Headers["X-Operator-Permissions"].FirstOrDefault()
                ?.Split(',', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries) ?? []);
}
