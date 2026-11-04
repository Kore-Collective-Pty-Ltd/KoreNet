using System.Text.Json;
using System.Text.Json.Nodes;
using System.Text.Json.Serialization;
using Microsoft.EntityFrameworkCore;
using UniversalOnboarding.Module.Data;
using UniversalOnboarding.Module.Engines;
using UniversalOnboarding.Module.Entities;
using UniversalOnboarding.Module.Models;

namespace UniversalOnboarding.Module.Services;

/// <summary>
/// Template certification pipeline (§38) + template upgrade preview (§39).
/// Certification: DRAFT|VALIDATING → VALIDATING → checks → CERTIFIED
/// (→ PUBLISHED when publishOnCertify) or back to DRAFT on failure.
/// Upgrade: diffs the current DSM against the module/capability closure a new
/// template would produce — an impact report, never a mutation.
/// </summary>
public class TemplateCertificationService : IScopedService
{
    private static readonly JsonSerializerOptions JsonOpts = new(JsonSerializerDefaults.Web);

    private readonly OnboardingDbContext _db;
    private readonly RegistryQueryService _registry;
    private readonly OnboardingService _onboarding;
    private readonly DsmService _dsm;
    private readonly TemplateResolver _templates;
    private readonly CapabilityResolver _capabilities;
    private readonly DsmEngine _engine;
    private readonly AuditFabric _audit;
    private readonly TemplateCertificationEngine _cert;
    private readonly TemplateStatusMachine _fsm = new();

    public TemplateCertificationService(
        OnboardingDbContext db,
        RegistryQueryService registry,
        OnboardingService onboarding,
        DsmService dsm,
        TemplateResolver templates,
        CapabilityResolver capabilities,
        DsmEngine engine,
        AuditFabric audit)
    {
        _db = db; _registry = registry; _onboarding = onboarding; _dsm = dsm;
        _templates = templates; _capabilities = capabilities; _engine = engine;
        _audit = audit;
        _cert = new TemplateCertificationEngine(capabilities);
    }

    // ---------- §38 Certification ----------

    public class CertificationOutcome
    {
        [JsonPropertyName("templateKey")] public string TemplateKey { get; set; } = string.Empty;
        [JsonPropertyName("status")] public string Status { get; set; } = string.Empty;
        [JsonPropertyName("passed")] public bool Passed { get; set; }
        [JsonPropertyName("runId")] public Guid RunId { get; set; }
        [JsonPropertyName("correlationId")] public string CorrelationId { get; set; } = string.Empty;
        [JsonPropertyName("checks")] public List<TemplateCertificationEngine.CertificationCheck> Checks { get; set; } = new();
    }

    /// <summary>
    /// Run the certification pipeline. Template must exist and be DRAFT or
    /// VALIDATING; a run row is always persisted. All checks pass → CERTIFIED
    /// (→ PUBLISHED when payload.publishOnCertify or the resolved definition
    /// sets publishOnCertify). Any fail → back to DRAFT with the check report.
    /// </summary>
    public async Task<CertificationOutcome> CertifyAsync(
        string templateKey, string actor, JsonObject? payload = null, CancellationToken ct = default)
    {
        var template = await _registry.GetTemplateAsync(templateKey, ct)
            ?? throw new KeyNotFoundException($"Template '{templateKey}' not found.");
        if (template.Status is not ("DRAFT" or "VALIDATING"))
            throw new InvalidOperationException(
                $"Template '{templateKey}' status {template.Status} cannot enter certification — DRAFT|VALIDATING only.");

        var correlationId = $"COR-{Guid.NewGuid():N}";
        var resolved = _templates.Resolve(template, await _registry.TemplateMapAsync(ct));
        var caps = await _registry.CapabilityMapAsync(ct);
        var mods = await _registry.ModuleMapAsync(ct);
        var jurisdictions = (await _registry.ListJurisdictionsAsync(ct))
            .Select(j => j.JurisdictionKey).ToHashSet(StringComparer.OrdinalIgnoreCase);

        if (template.Status == "DRAFT")
            Transition(template, "VALIDATING"); // VALIDATING → VALIDATING is a re-run, not a transition

        var checks = _cert.RunChecks(resolved, caps, mods, jurisdictions);
        var passed = checks.All(c => c.Result != "fail");

        var run = new TemplateCertificationRunEntity
        {
            TemplateKey = templateKey,
            RunAt = DateTime.UtcNow,
            ChecksJson = JsonSerializer.Serialize(checks, JsonOpts),
            Passed = passed,
            Status = passed ? "PASSED" : "FAILED",
            RunBy = actor
        };
        _db.Set<TemplateCertificationRunEntity>().Add(run);

        if (passed)
        {
            Transition(template, "CERTIFIED");
            var publish = BoolFlag(payload?["publishOnCertify"])
                          || BoolFlag(resolved.Definition["publishOnCertify"]);
            if (publish) Transition(template, "PUBLISHED");
            await _audit.LogAsync("TemplateCertified", actor, correlationId,
                entityRef: templateKey, previousState: "VALIDATING", newState: template.Status,
                detailJson: JsonSerializer.Serialize(new
                {
                    run.RunId, checksRun = checks.Count,
                    warnings = checks.Where(c => c.Result == "warn").Select(c => c.Check),
                    published = publish
                }, JsonOpts));
        }
        else
        {
            Transition(template, "DRAFT");
            await _audit.LogAsync("TemplateCertificationFailed", actor, correlationId,
                entityRef: templateKey, previousState: "VALIDATING", newState: "DRAFT",
                detailJson: JsonSerializer.Serialize(new
                {
                    run.RunId,
                    failures = checks.Where(c => c.Result == "fail")
                }, JsonOpts));
        }

        template.UpdatedAt = DateTime.UtcNow;
        await _db.SaveChangesAsync(ct);
        return new CertificationOutcome
        {
            TemplateKey = templateKey, Status = template.Status, Passed = passed,
            RunId = run.RunId, CorrelationId = correlationId, Checks = checks
        };
    }

    /// <summary>Certification run history for a template, newest first.</summary>
    public Task<List<TemplateCertificationRunEntity>> RunsAsync(
        string templateKey, CancellationToken ct = default)
        => _db.Set<TemplateCertificationRunEntity>()
            .Where(r => r.TemplateKey == templateKey)
            .OrderByDescending(r => r.RunAt)
            .ToListAsync(ct);

    /// <summary>PUBLISHED → DEPRECATED (FSM-guarded). Deprecated templates still resolve.</summary>
    public async Task<TemplateEntity> DeprecateAsync(
        string templateKey, string actor, CancellationToken ct = default)
    {
        var template = await _registry.GetTemplateAsync(templateKey, ct)
            ?? throw new KeyNotFoundException($"Template '{templateKey}' not found.");
        Transition(template, "DEPRECATED");
        template.UpdatedAt = DateTime.UtcNow;
        await _audit.LogAsync("TemplateDeprecated", actor, $"COR-{Guid.NewGuid():N}",
            entityRef: templateKey, previousState: "PUBLISHED", newState: "DEPRECATED");
        await _db.SaveChangesAsync(ct);
        return template;
    }

    /// <summary>DEPRECATED → RETIRED (FSM-guarded). Retired templates are blocked
    /// from selection — Recommend() already filters to CERTIFIED|PUBLISHED, and
    /// SelectTemplateAsync rejects non-CERTIFIED/PUBLISHED statuses.</summary>
    public async Task<TemplateEntity> RetireAsync(
        string templateKey, string actor, CancellationToken ct = default)
    {
        var template = await _registry.GetTemplateAsync(templateKey, ct)
            ?? throw new KeyNotFoundException($"Template '{templateKey}' not found.");
        Transition(template, "RETIRED");
        template.UpdatedAt = DateTime.UtcNow;
        await _audit.LogAsync("TemplateRetired", actor, $"COR-{Guid.NewGuid():N}",
            entityRef: templateKey, previousState: "DEPRECATED", newState: "RETIRED");
        await _db.SaveChangesAsync(ct);
        return template;
    }

    // ---------- §39 Upgrade preview ----------

    public class SetDiff
    {
        [JsonPropertyName("added")] public List<string> Added { get; set; } = new();
        [JsonPropertyName("removed")] public List<string> Removed { get; set; } = new();
    }

    public class ModuleVersionChange
    {
        [JsonPropertyName("moduleKey")] public string ModuleKey { get; set; } = string.Empty;
        [JsonPropertyName("fromVersion")] public string FromVersion { get; set; } = string.Empty;
        [JsonPropertyName("toVersion")] public string ToVersion { get; set; } = string.Empty;
    }

    public class ModuleDiff : SetDiff
    {
        [JsonPropertyName("versionChanges")] public List<ModuleVersionChange> VersionChanges { get; set; } = new();
    }

    public class MssqlChanges
    {
        [JsonPropertyName("engineFrom")] public string EngineFrom { get; set; } = string.Empty;
        [JsonPropertyName("engineTo")] public string EngineTo { get; set; } = "MSSQL";
        [JsonPropertyName("topologyFrom")] public string TopologyFrom { get; set; } = string.Empty;
        [JsonPropertyName("topologyTo")] public string TopologyTo { get; set; } = string.Empty;
        [JsonPropertyName("isolationFrom")] public string IsolationFrom { get; set; } = string.Empty;
        [JsonPropertyName("isolationTo")] public string IsolationTo { get; set; } = string.Empty;
        [JsonPropertyName("topologyChanged")] public bool TopologyChanged { get; set; }
        /// <summary>up | down | none — direction on the isolation ladder.</summary>
        [JsonPropertyName("isolationShift")] public string IsolationShift { get; set; } = "none";
    }

    public class UpgradeImpact
    {
        [JsonPropertyName("downtimeEstimateMinutes")] public int DowntimeEstimateMinutes { get; set; }
        [JsonPropertyName("costClassFrom")] public string CostClassFrom { get; set; } = string.Empty;
        [JsonPropertyName("costClassTo")] public string CostClassTo { get; set; } = string.Empty;
        /// <summary>e.g. "S→M", or "none" when unchanged.</summary>
        [JsonPropertyName("costClassShift")] public string CostClassShift { get; set; } = "none";
        [JsonPropertyName("modulesAdded")] public int ModulesAdded { get; set; }
        [JsonPropertyName("modulesRemoved")] public int ModulesRemoved { get; set; }
        /// <summary>True when the preview removes modules or drops isolation — needs a governed change window.</summary>
        [JsonPropertyName("breaking")] public bool Breaking { get; set; }
    }

    public class TemplateUpgradeReport
    {
        [JsonPropertyName("onboardingId")] public string OnboardingId { get; set; } = string.Empty;
        [JsonPropertyName("currentDsmId")] public Guid CurrentDsmId { get; set; }
        [JsonPropertyName("currentTemplateKey")] public string CurrentTemplateKey { get; set; } = string.Empty;
        [JsonPropertyName("newTemplateKey")] public string NewTemplateKey { get; set; } = string.Empty;
        [JsonPropertyName("newTemplateStatus")] public string NewTemplateStatus { get; set; } = string.Empty;
        [JsonPropertyName("capabilityDiff")] public SetDiff CapabilityDiff { get; set; } = new();
        [JsonPropertyName("moduleDiff")] public ModuleDiff ModuleDiff { get; set; } = new();
        [JsonPropertyName("mssqlChanges")] public MssqlChanges MssqlChanges { get; set; } = new();
        [JsonPropertyName("policyChanges")] public SetDiff PolicyChanges { get; set; } = new();
        [JsonPropertyName("securityChanges")] public SetDiff SecurityChanges { get; set; } = new();
        [JsonPropertyName("trainingDiff")] public SetDiff TrainingDiff { get; set; } = new();
        [JsonPropertyName("integrationDiff")] public SetDiff IntegrationDiff { get; set; } = new();
        [JsonPropertyName("impact")] public UpgradeImpact Impact { get; set; } = new();
        [JsonPropertyName("migrationNotes")] public List<string> MigrationNotes { get; set; } = new();
        [JsonPropertyName("warnings")] public List<string> Warnings { get; set; } = new();
    }

    /// <summary>
    /// §39 preview — diff the CURRENT manifest's capabilities/modules against the
    /// RESOLVED new template's capability/module closure. Read-only: produces an
    /// impact report + migration notes; the actual upgrade runs through the
    /// change-management path (§40 DSM vNext).
    /// </summary>
    public async Task<TemplateUpgradeReport> UpgradePreviewAsync(
        string onboardingId, string newTemplateKey, string actor, CancellationToken ct = default)
    {
        var app = await _onboarding.RequireAsync(onboardingId, ct);
        var current = await _dsm.CurrentAsync(app.OnboardingId, ct)
            ?? throw new InvalidOperationException(
                $"Onboarding '{onboardingId}' has no DSM — generate one before requesting an upgrade preview.");
        var manifest = _engine.Deserialize(current.ManifestJson);

        var newTemplate = await _registry.GetTemplateAsync(newTemplateKey, ct)
            ?? throw new KeyNotFoundException($"Template '{newTemplateKey}' not found.");
        var resolved = _templates.Resolve(newTemplate, await _registry.TemplateMapAsync(ct));
        var caps = await _registry.CapabilityMapAsync(ct);
        var mods = await _registry.ModuleMapAsync(ct);
        var resolution = _capabilities.Resolve(
            resolved.Capabilities, caps, mods,
            TemplateCertificationEngine.ExplicitModules(resolved, mods));

        var currentModules = manifest.Modules.ToDictionary(m => m.ModuleKey, m => m, StringComparer.OrdinalIgnoreCase);
        var newModules = resolution.OrderedModules.ToDictionary(m => m.ModuleKey, m => m, StringComparer.OrdinalIgnoreCase);

        var report = new TemplateUpgradeReport
        {
            OnboardingId = app.OnboardingId,
            CurrentDsmId = current.DsmId,
            CurrentTemplateKey = current.TemplateKey,
            NewTemplateKey = newTemplateKey,
            NewTemplateStatus = newTemplate.Status,
            CapabilityDiff = Diff(manifest.Capabilities, resolved.Capabilities),
            ModuleDiff = new ModuleDiff
            {
                Added = newModules.Keys.Except(currentModules.Keys, StringComparer.OrdinalIgnoreCase).ToList(),
                Removed = currentModules.Keys.Except(newModules.Keys, StringComparer.OrdinalIgnoreCase).ToList(),
                VersionChanges = newModules.Keys
                    .Intersect(currentModules.Keys, StringComparer.OrdinalIgnoreCase)
                    .Where(k => currentModules[k].Version != newModules[k].Version)
                    .Select(k => new ModuleVersionChange
                    {
                        ModuleKey = k,
                        FromVersion = currentModules[k].Version,
                        ToVersion = newModules[k].Version
                    }).ToList()
            },
            MssqlChanges = new MssqlChanges
            {
                EngineFrom = manifest.Databases.Engine,
                TopologyFrom = manifest.Databases.Topology,
                TopologyTo = resolved.DatabaseTopology,
                IsolationFrom = DsmEngine.TopologyToIsolation(manifest.Databases.Topology),
                IsolationTo = DsmEngine.TopologyToIsolation(resolved.DatabaseTopology),
                TopologyChanged = !string.Equals(manifest.Databases.Topology, resolved.DatabaseTopology,
                    StringComparison.OrdinalIgnoreCase),
                IsolationShift = IsolationShift(manifest.Databases.Topology, resolved.DatabaseTopology)
            },
            PolicyChanges = Diff(
                manifest.Approvals.Select(a => a.Name), resolved.ApprovalChain),
            SecurityChanges = Diff(
                manifest.Security.Select(s => s.Name), Names(resolved.Definition["security"])),
            TrainingDiff = Diff(
                manifest.Training.Select(t => t.Name), resolved.Training.Select(kv => kv.Key)),
            IntegrationDiff = Diff(
                manifest.Connectors.Select(c => c.Name), Names(resolved.Definition["connectors"]))
        };

        // --- impact heuristics ---
        var topoChanged = report.MssqlChanges.TopologyChanged;
        var removed = report.ModuleDiff.Removed.Count;
        var added = report.ModuleDiff.Added.Count;
        var versionChanges = report.ModuleDiff.VersionChanges.Count;

        report.Impact = new UpgradeImpact
        {
            // Heuristic: each module removal carries a decommission window,
            // each version change a rolling restart, a topology change a
            // migration window; additive modules provision online (blue/green).
            DowntimeEstimateMinutes = removed * 15 + versionChanges * 5 + (topoChanged ? 60 : 0),
            CostClassFrom = CostClass(manifest.Databases, manifest.Modules.Count),
            CostClassTo = CostClassEstimate(resolved.DatabaseTopology, resolution.OrderedModules),
            ModulesAdded = added,
            ModulesRemoved = removed,
            Breaking = removed > 0 || report.MssqlChanges.IsolationShift == "down"
        };
        report.Impact.CostClassShift = report.Impact.CostClassFrom == report.Impact.CostClassTo
            ? "none" : $"{report.Impact.CostClassFrom}→{report.Impact.CostClassTo}";

        // --- migration notes ---
        if (topoChanged)
            report.MigrationNotes.Add(
                $"MSSQL topology {report.MssqlChanges.TopologyFrom} → {report.MssqlChanges.TopologyTo}: " +
                "a data migration window and backup/verify step are required before cutover.");
        if (report.MssqlChanges.IsolationShift == "down")
            report.MigrationNotes.Add(
                "Isolation downgrade reduces tenant separation — requires a sovereign risk sign-off.");
        foreach (var m in report.ModuleDiff.Removed)
            report.MigrationNotes.Add($"module '{m}' removed — decommission runbook + data retention check required.");
        foreach (var m in report.ModuleDiff.VersionChanges)
            report.MigrationNotes.Add($"module '{m.ModuleKey}' {m.FromVersion} → {m.ToVersion} — verify schema migrations.");
        foreach (var s in report.PolicyChanges.Added)
            report.MigrationNotes.Add($"new approval stage '{s}' — approval chain must be re-negotiated.");
        if (!resolution.Ok)
            report.MigrationNotes.Add(
                $"new template resolution is incomplete — missing modules: {string.Join(", ", resolution.MissingModules)}.");

        // --- warnings ---
        if (newTemplate.Status == "RETIRED")
            report.Warnings.Add(
                $"template '{newTemplateKey}' is RETIRED — it is blocked from selection; this preview is informational only.");
        else if (newTemplate.Status is "DRAFT" or "VALIDATING")
            report.Warnings.Add(
                $"template '{newTemplateKey}' is {newTemplate.Status} — it must be CERTIFIED/PUBLISHED before selection.");
        else if (newTemplate.Status == "DEPRECATED")
            report.Warnings.Add(
                $"template '{newTemplateKey}' is DEPRECATED — still resolvable, but plan succession.");
        if (resolution.EnrichmentQueue.Count > 0)
            report.Warnings.Add(
                $"enrichment-queue modules in target: {string.Join(", ", resolution.EnrichmentQueue)}.");

        await _audit.LogAsync("TemplateUpgradePreviewed", actor, app.CorrelationId,
            app.OnboardingId, app.CandidateTenantId,
            detailJson: JsonSerializer.Serialize(new
            {
                currentTemplate = current.TemplateKey, newTemplateKey,
                capabilitiesAdded = report.CapabilityDiff.Added,
                capabilitiesRemoved = report.CapabilityDiff.Removed,
                report.Impact.DowntimeEstimateMinutes, report.Impact.CostClassShift,
                report.Impact.Breaking
            }, JsonOpts));
        await _db.SaveChangesAsync(ct);
        return report;
    }

    // ---------- helpers ----------

    private void Transition(TemplateEntity template, string to)
    {
        _fsm.Guard(template.Status, to);
        template.Status = to;
    }

    private static SetDiff Diff(IEnumerable<string> before, IEnumerable<string> after)
    {
        var b = before.ToHashSet(StringComparer.OrdinalIgnoreCase);
        var a = after.ToHashSet(StringComparer.OrdinalIgnoreCase);
        return new SetDiff
        {
            Added = a.Except(b, StringComparer.OrdinalIgnoreCase).OrderBy(x => x).ToList(),
            Removed = b.Except(a, StringComparer.OrdinalIgnoreCase).OrderBy(x => x).ToList()
        };
    }

    /// <summary>Extract the names of named entries in a definition array (objects with "name" or bare strings).</summary>
    private static IEnumerable<string> Names(JsonNode? node)
    {
        if (node is not JsonArray arr) yield break;
        foreach (var item in arr)
        {
            var name = item is JsonObject o
                ? (o["name"] is JsonValue v && v.TryGetValue<string>(out var s) ? s : null)
                : (item is JsonValue sv && sv.TryGetValue<string>(out var t) ? t : null);
            if (!string.IsNullOrEmpty(name)) yield return name;
        }
    }

    /// <summary>Isolation ladder position — higher = more isolated.</summary>
    private static int TopologyRank(string topology) => topology switch
    {
        "dedicated" => 3,
        "database_per_tenant" => 2,
        "tenant_schema" => 1,
        _ => 0
    };

    private static string IsolationShift(string from, string to)
        => TopologyRank(to) > TopologyRank(from) ? "up"
            : TopologyRank(to) < TopologyRank(from) ? "down" : "none";

    /// <summary>Cost class for the CURRENT manifest — same coarse model as ProvisioningPlanner (§45).</summary>
    private static string CostClass(DsmDatabases databases, int moduleCount)
    {
        var dedicated = databases.Resources.Count(r => r.Isolation == "dedicated");
        return Classify(dedicated * 3 + databases.Resources.Count + moduleCount);
    }

    /// <summary>Estimated cost class for the hypothetical target topology + module set.</summary>
    private static string CostClassEstimate(string topology, List<ModuleCatalogEntity> orderedModules)
    {
        var dedicatedDbCount = DsmEngine.Dedicated(topology)
            ? orderedModules.Count(m => m.RequiresMssql) : 0;
        var dbCount = 1 + dedicatedDbCount; // shared operational store + per-module dedicated dbs
        return Classify(dedicatedDbCount * 3 + dbCount + orderedModules.Count);
    }

    private static string Classify(int score) => score switch
    {
        <= 4 => "S", <= 10 => "M", <= 20 => "L", _ => "XL"
    };

    private static bool BoolFlag(JsonNode? node)
        => node is JsonValue v
           && ((v.TryGetValue<bool>(out var b) && b)
               || (v.TryGetValue<string>(out var s) && bool.TryParse(s, out var sb) && sb));
}
