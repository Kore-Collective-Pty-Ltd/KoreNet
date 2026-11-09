using System.Text.Json;
using System.Text.Json.Nodes;
using UniversalOnboarding.Module.Data;
using UniversalOnboarding.Module.Engines;
using UniversalOnboarding.Module.Entities;

namespace UniversalOnboarding.Module.Services;

/// <summary>
/// Template Discovery Wizard (§14) — answers in, RECOMMENDED CONFIGURATION out.
/// Scores every CERTIFIED|PUBLISHED template via <see cref="DiscoveryWizardEngine"/>,
/// resolves the winner through TemplateResolver + CapabilityResolver, and emits
/// a full recommended configuration (template, capabilities, modules, MSSQL
/// topology, integrations, compliance, training). Modes: Accept | Compare |
/// Customise | Minimal | Advanced | CloneExisting | ImportConfiguration.
/// Read-only w.r.t. the registries — the only writes are audit events and
/// onboarding applications created by Clone/Import.
/// </summary>
public class DiscoveryWizardService : IScopedService
{
    private static readonly JsonSerializerOptions JsonOpts = new(JsonSerializerDefaults.Web);
    private static readonly StringComparer CI = StringComparer.OrdinalIgnoreCase;

    private static readonly string[] BaseIntegrations =
    {
        "KoreID", "KoreCRM", "Kore Academy", "Sovereign Control Plane", "Service Bus"
    };

    private static readonly string[] BaseCompliance =
    {
        "KYC/KYB/KYV", "AML", "sanctions", "jurisdiction pack", "Master Audit"
    };

    private readonly OnboardingDbContext _db;
    private readonly OnboardingService _onboarding;
    private readonly RegistryQueryService _registry;
    private readonly TemplateResolver _templates;
    private readonly CapabilityResolver _capabilities;
    private readonly AuditFabric _audit;
    private readonly DiscoveryWizardEngine _engine = new();

    public DiscoveryWizardService(
        OnboardingDbContext db,
        OnboardingService onboarding,
        RegistryQueryService registry,
        TemplateResolver templates,
        CapabilityResolver capabilities,
        AuditFabric audit)
    {
        _db = db; _onboarding = onboarding; _registry = registry;
        _templates = templates; _capabilities = capabilities; _audit = audit;
    }

    // ---------- DTOs ----------

    /// <summary>Fully resolved recommended configuration for the winning template.</summary>
    public record RecommendedConfig(
        string TemplateKey, string TemplateName, string Category, string Layer,
        bool IsGolden, double Score, List<string> Reasons,
        List<string> Capabilities, List<string> Modules,
        List<string> ImplicitDependencies, List<string> EnrichmentQueue,
        JsonObject MssqlTopology, List<string> Integrations,
        List<string> Compliance, JsonObject Training, List<string> ApprovalChain);

    /// <summary>Ranked candidate summary (the recommendation is Alternatives[0]).</summary>
    public record TemplateScoreSummary(
        string TemplateKey, string Name, string Category, string Layer,
        bool IsGolden, double Score, List<string> Reasons,
        int CapabilityCount, string Topology, string SecurityTier,
        List<string> MissingCapabilities);

    public record DiscoveryResult(
        RecommendedConfig Recommendation,
        List<TemplateScoreSummary> Alternatives,
        List<DiscoveryWizardEngine.WizardQuestion> Questions);

    public record CustomiseResult(DiscoveryResult Result, JsonObject CustomisationHooks);

    public record AdvancedResult(
        RecommendedConfig Recommendation,
        List<TemplateScoreSummary> Alternatives,
        JsonObject CustomisationHooks,
        List<DiscoveryWizardEngine.WizardQuestion> Questions);

    /// <summary>One column of the side-by-side comparison.</summary>
    public record CompareColumn(
        string TemplateKey, string Name, string Category,
        List<string> Capabilities, List<string> Modules, string Topology,
        string SecurityTier, List<string> Approvals, List<string> Compliance,
        JsonObject Training, List<string> Infrastructure);

    /// <summary>Side-by-side columns plus per-field diff flags.</summary>
    public record CompareResult(List<CompareColumn> Templates, Dictionary<string, bool> Diffs);

    // ---------- questions ----------

    /// <summary>The §14 question schema, optionally scoped to a kind.</summary>
    public List<DiscoveryWizardEngine.WizardQuestion> QuestionsFor(string? kind)
        => _engine.QuestionsFor(kind);

    // ---------- discover (Accept) ----------

    public async Task<DiscoveryResult> DiscoverAsync(
        JsonObject answers, string actor, CancellationToken ct = default)
    {
        var correlationId = $"DIS-{Guid.NewGuid():N}";
        var scored = await ScoreAllAsync(answers, ct);
        if (scored.Count == 0)
            throw new InvalidOperationException("No CERTIFIED or PUBLISHED templates in the catalogue.");

        var top = scored.Take(5).ToList();
        var caps = await _registry.CapabilityMapAsync(ct);
        var mods = await _registry.ModuleMapAsync(ct);
        var recommendation = BuildRecommendation(top[0], caps, mods);

        await _audit.LogAsync("DiscoveryWizardRun", actor, correlationId,
            detailJson: JsonSerializer.Serialize(new
            {
                mode = "accept",
                answers,
                recommended = recommendation.TemplateKey,
                score = recommendation.Score,
                alternatives = top.Select(s => new { s.Template.TemplateKey, s.Score.Score })
            }, JsonOpts));
        await _db.SaveChangesAsync(ct);

        return new DiscoveryResult(recommendation, top.Select(ToSummary).ToList(), QuestionsFor(Kind(answers)));
    }

    /// <summary>Customise mode — discovery result plus the customisation hook surface.</summary>
    public async Task<CustomiseResult> CustomiseAsync(
        JsonObject answers, string actor, CancellationToken ct = default)
        => new(await DiscoverAsync(answers, actor, ct), await CustomisationHooksAsync(ct));

    /// <summary>Advanced mode — full ranked field plus all customisation hooks.</summary>
    public async Task<AdvancedResult> AdvancedAsync(
        JsonObject answers, string actor, CancellationToken ct = default)
    {
        var correlationId = $"DIS-{Guid.NewGuid():N}";
        var scored = await ScoreAllAsync(answers, ct);
        if (scored.Count == 0)
            throw new InvalidOperationException("No CERTIFIED or PUBLISHED templates in the catalogue.");

        var caps = await _registry.CapabilityMapAsync(ct);
        var mods = await _registry.ModuleMapAsync(ct);
        var recommendation = BuildRecommendation(scored[0], caps, mods);
        var hooks = await CustomisationHooksAsync(ct);

        await _audit.LogAsync("DiscoveryWizardRun", actor, correlationId,
            detailJson: JsonSerializer.Serialize(new
            {
                mode = "advanced",
                answers,
                recommended = recommendation.TemplateKey,
                score = recommendation.Score,
                candidateCount = scored.Count
            }, JsonOpts));
        await _db.SaveChangesAsync(ct);

        return new AdvancedResult(recommendation, scored.Select(ToSummary).ToList(), hooks, QuestionsFor(Kind(answers)));
    }

    /// <summary>
    /// Minimal mode — the concrete (entity_type/tenant/custom) template matching
    /// kind + jurisdiction with the FEWEST resolved capabilities.
    /// </summary>
    public async Task<RecommendedConfig> MinimalAsync(
        JsonObject answers, string actor, CancellationToken ct = default)
    {
        var correlationId = $"DIS-{Guid.NewGuid():N}";
        var kind = Kind(answers);
        var jurisdiction = DiscoveryWizardEngine.Str(answers, "jurisdiction");

        var scored = (await ScoreAllAsync(answers, ct))
            .Where(s => s.Template.Layer is "entity_type" or "tenant" or "custom")
            .Where(s => kind is null || ChainKinds(s.Resolved).Contains(kind))
            .Where(s => jurisdiction is null || s.Template.JurisdictionKey is null
                        || string.Equals(s.Template.JurisdictionKey, jurisdiction, StringComparison.OrdinalIgnoreCase))
            .OrderBy(s => s.Resolved.Capabilities.Count)
            .ThenByDescending(s => s.Template.IsGolden)
            .ThenByDescending(s => s.Score.Score)
            .ThenBy(s => s.Template.TemplateKey, CI)
            .ToList();
        if (scored.Count == 0)
            throw new InvalidOperationException(
                $"No minimal template matches kind '{kind ?? "any"}' / jurisdiction '{jurisdiction ?? "any"}'.");

        var caps = await _registry.CapabilityMapAsync(ct);
        var mods = await _registry.ModuleMapAsync(ct);
        var recommendation = BuildRecommendation(scored[0], caps, mods);

        await _audit.LogAsync("DiscoveryWizardRun", actor, correlationId,
            detailJson: JsonSerializer.Serialize(new
            {
                mode = "minimal", answers,
                recommended = recommendation.TemplateKey,
                capabilityCount = recommendation.Capabilities.Count
            }, JsonOpts));
        await _db.SaveChangesAsync(ct);
        return recommendation;
    }

    // ---------- compare ----------

    /// <summary>Side-by-side comparison of templates with field-level diff flags.</summary>
    public async Task<CompareResult> CompareAsync(
        IEnumerable<string> templateKeys, string actor, CancellationToken ct = default)
    {
        var keys = templateKeys.Where(k => !string.IsNullOrWhiteSpace(k)).Distinct(CI).ToList();
        if (keys.Count < 2)
            throw new ArgumentException("Compare requires at least two template keys.");

        var byKey = await _registry.TemplateMapAsync(ct);
        var caps = await _registry.CapabilityMapAsync(ct);
        var mods = await _registry.ModuleMapAsync(ct);

        var columns = new List<CompareColumn>();
        foreach (var key in keys)
        {
            if (!byKey.TryGetValue(key, out var template))
                throw new KeyNotFoundException($"Template '{key}' not found.");
            var resolved = _templates.Resolve(template, byKey);
            var explicitModules = resolved.ModuleOverrides
                .Select(kv => kv.Key).Where(mods.ContainsKey).ToList();
            var resolution = _capabilities.Resolve(resolved.Capabilities, caps, mods, explicitModules);
            columns.Add(new CompareColumn(
                template.TemplateKey, template.Name, template.Category,
                resolved.Capabilities,
                resolution.OrderedModules.Select(m => m.ModuleKey).ToList(),
                resolved.DatabaseTopology, resolved.SecurityTier,
                resolved.ApprovalChain,
                ComplianceFor(resolved, resolution.OrderedModules),
                resolved.Training,
                InfrastructureFor(resolution.OrderedModules)));
        }

        var diffs = new Dictionary<string, bool>(CI)
        {
            ["capabilities"] = columns.Select(c => string.Join("|", c.Capabilities.OrderBy(x => x, CI))).Distinct().Count() > 1,
            ["modules"] = columns.Select(c => string.Join("|", c.Modules.OrderBy(x => x, CI))).Distinct().Count() > 1,
            ["topology"] = columns.Select(c => c.Topology).Distinct(CI).Count() > 1,
            ["securityTier"] = columns.Select(c => c.SecurityTier).Distinct(CI).Count() > 1,
            ["approvals"] = columns.Select(c => string.Join("|", c.Approvals)).Distinct().Count() > 1,
            ["compliance"] = columns.Select(c => string.Join("|", c.Compliance.OrderBy(x => x, CI))).Distinct().Count() > 1,
            ["training"] = columns.Select(c => c.Training.ToJsonString()).Distinct().Count() > 1,
            ["infrastructure"] = columns.Select(c => string.Join("|", c.Infrastructure.OrderBy(x => x, CI))).Distinct().Count() > 1
        };

        await _audit.LogAsync("DiscoveryWizardRun", actor, $"DIS-{Guid.NewGuid():N}",
            detailJson: JsonSerializer.Serialize(new { mode = "compare", templateKeys = keys, diffs }, JsonOpts));
        await _db.SaveChangesAsync(ct);
        return new CompareResult(columns, diffs);
    }

    // ---------- clone ----------

    /// <summary>
    /// Clone an existing onboarding (CloneExisting mode): copies kind, subtype,
    /// jurisdiction, selected template and payload into a new application with
    /// payload.cloneSource pointing at the source.
    /// </summary>
    public async Task<OnboardingApplicationEntity> CloneAsync(
        string sourceOnboardingId, string entityName, string actor, CancellationToken ct = default)
    {
        var source = await _onboarding.RequireAsync(sourceOnboardingId, ct);
        var payload = TemplateResolver.ParseObject(source.PayloadJson);
        payload["cloneSource"] = source.OnboardingId;
        payload["mode"] = "CloneExisting";

        var app = await _onboarding.InitiateAsync(new OnboardingService.InitiateRequest(
            source.Kind, source.Subtype, entityName, source.Jurisdiction,
            "clone", source.SelectedTemplateKey, payload,
            source.OnboardingId, null, actor), ct);

        await _audit.LogAsync("DiscoveryWizardClone", actor, app.CorrelationId,
            app.OnboardingId, app.CandidateTenantId,
            detailJson: JsonSerializer.Serialize(new
            {
                cloneSource = source.OnboardingId,
                templateKey = source.SelectedTemplateKey, entityName
            }, JsonOpts));
        await _db.SaveChangesAsync(ct);
        return app;
    }

    // ---------- import ----------

    /// <summary>
    /// ImportConfiguration mode — validate a supplied configuration (template
    /// must be selectable, capabilities/modules must exist in the catalogue)
    /// and initiate a pre-configured onboarding.
    /// </summary>
    public async Task<OnboardingApplicationEntity> ImportAsync(
        JsonObject config, string actor, CancellationToken ct = default)
    {
        var templateKey = DiscoveryWizardEngine.Str(config, "templateKey", "template_key")
            ?? throw new ArgumentException("Import configuration requires 'templateKey'.");
        var entityName = DiscoveryWizardEngine.Str(config, "entityName", "entity_name")
            ?? throw new ArgumentException("Import configuration requires 'entityName'.");

        var template = await _registry.GetTemplateAsync(templateKey, ct)
            ?? throw new KeyNotFoundException($"Template '{templateKey}' not found.");
        if (template.Status is not ("CERTIFIED" or "PUBLISHED"))
            throw new InvalidOperationException(
                $"Template '{templateKey}' status {template.Status} is not selectable.");

        var capKeys = DiscoveryWizardEngine.StrList(config, "capabilities");
        var modKeys = DiscoveryWizardEngine.StrList(config, "modules");
        var caps = await _registry.CapabilityMapAsync(ct);
        var mods = await _registry.ModuleMapAsync(ct);
        var missingCaps = capKeys.Where(c => !caps.ContainsKey(c)).ToList();
        var missingMods = modKeys.Where(m => !mods.ContainsKey(m)).ToList();
        if (missingCaps.Count > 0 || missingMods.Count > 0)
            throw new ArgumentException(
                $"Import references unknown capabilities [{string.Join(", ", missingCaps)}] " +
                $"or modules [{string.Join(", ", missingMods)}].");

        // Kind defaults to the first recognised entity kind on the template.
        var kind = DiscoveryWizardEngine.Str(config, "kind")?.ToUpperInvariant()
            ?? TemplateResolver.ParseStringList(template.EntityKindsJson)
                .FirstOrDefault(k => Enum.TryParse<OnboardingKind>(k, out _))
            ?? "ENTITY";

        var payload = new JsonObject
        {
            ["mode"] = "ImportConfiguration",
            ["importedConfiguration"] = config.DeepClone(),
            ["capabilities"] = new JsonArray(capKeys.Select(c => (JsonNode)JsonValue.Create(c)!).ToArray()),
            ["modules"] = new JsonArray(modKeys.Select(m => (JsonNode)JsonValue.Create(m)!).ToArray())
        };

        var app = await _onboarding.InitiateAsync(new OnboardingService.InitiateRequest(
            kind,
            DiscoveryWizardEngine.Str(config, "subtype"),
            entityName,
            DiscoveryWizardEngine.Str(config, "jurisdiction"),
            "import", templateKey, payload, null, null, actor), ct);

        await _audit.LogAsync("DiscoveryWizardImport", actor, app.CorrelationId,
            app.OnboardingId, app.CandidateTenantId,
            detailJson: JsonSerializer.Serialize(new { templateKey, capKeys, modKeys, entityName }, JsonOpts));
        await _db.SaveChangesAsync(ct);
        return app;
    }

    // ---------- internals ----------

    private sealed record Scored(
        TemplateEntity Template,
        TemplateResolver.ResolvedTemplate Resolved,
        DiscoveryWizardEngine.ScoreResult Score);

    private async Task<List<Scored>> ScoreAllAsync(JsonObject answers, CancellationToken ct)
    {
        var candidates = (await _registry.ListTemplatesAsync(ct: ct))
            .Where(t => t.Status is "CERTIFIED" or "PUBLISHED").ToList();
        var byKey = await _registry.TemplateMapAsync(ct);
        return candidates
            .Select(t =>
            {
                var resolved = _templates.Resolve(t, byKey);
                return new Scored(t, resolved, _engine.ScoreTemplate(answers, t, resolved));
            })
            .OrderByDescending(s => s.Score.Score)
            .ThenByDescending(s => s.Template.IsGolden)
            .ThenBy(s => s.Template.TemplateKey, CI)
            .ToList();
    }

    private RecommendedConfig BuildRecommendation(
        Scored scored,
        IReadOnlyDictionary<string, CapabilityEntity> caps,
        IReadOnlyDictionary<string, ModuleCatalogEntity> mods)
    {
        var resolved = scored.Resolved;
        var explicitModules = resolved.ModuleOverrides
            .Select(kv => kv.Key).Where(mods.ContainsKey).ToList();
        var resolution = _capabilities.Resolve(resolved.Capabilities, caps, mods, explicitModules);
        var modules = resolution.OrderedModules;
        var topology = resolved.DatabaseTopology;

        var integrations = BaseIntegrations
            .Concat(modules.Where(m => !m.RequiresMssql).Select(m => m.Name))
            .Distinct(CI).ToList();

        var mssql = new JsonObject
        {
            ["engine"] = "MSSQL",
            ["topology"] = topology,
            ["isolation"] = DsmEngine.TopologyToIsolation(topology),
            ["requiresDedicatedIsolation"] = topology is "dedicated" or "database_per_tenant",
            ["schemas"] = new JsonArray("onboarding", "registry", "policy", "dsm", "audit")
        };

        return new RecommendedConfig(
            scored.Template.TemplateKey, scored.Template.Name, scored.Template.Category,
            scored.Template.Layer, scored.Template.IsGolden,
            scored.Score.Score, scored.Score.Reasons,
            resolved.Capabilities,
            modules.Select(m => m.ModuleKey).ToList(),
            resolution.ImplicitDependencies, resolution.EnrichmentQueue,
            mssql, integrations,
            ComplianceFor(resolved, modules), resolved.Training, resolved.ApprovalChain);
    }

    private static List<string> ComplianceFor(
        TemplateResolver.ResolvedTemplate resolved, List<ModuleCatalogEntity> modules)
    {
        var set = new HashSet<string>(CI);
        foreach (var c in BaseCompliance) set.Add(c);
        if (resolved.Definition["compliance"] is JsonArray arr)
            foreach (var item in arr)
                if (item is JsonObject o && o["name"] is JsonValue v
                    && v.TryGetValue<string>(out var name) && !string.IsNullOrWhiteSpace(name))
                    set.Add(name);
        foreach (var m in modules)
            foreach (var c in TemplateResolver.ParseStringList(m.ComplianceJson))
                set.Add(c);
        return set.OrderBy(x => x, CI).ToList();
    }

    private static List<string> InfrastructureFor(List<ModuleCatalogEntity> modules)
    {
        var set = new HashSet<string>(CI) { "AKS", "Azure SQL", "Service Bus", "Key Vault", "OpenTelemetry" };
        foreach (var m in modules)
            foreach (var i in TemplateResolver.ParseStringList(m.InfrastructureJson))
                set.Add(i);
        return set.OrderBy(x => x, CI).ToList();
    }

    private static HashSet<string> ChainKinds(TemplateResolver.ResolvedTemplate resolved)
        => resolved.Chain
            .SelectMany(t => TemplateResolver.ParseStringList(t.EntityKindsJson))
            .ToHashSet(CI);

    private static TemplateScoreSummary ToSummary(Scored s)
        => new(s.Template.TemplateKey, s.Template.Name, s.Template.Category, s.Template.Layer,
               s.Template.IsGolden, s.Score.Score, s.Score.Reasons,
               s.Resolved.Capabilities.Count, s.Resolved.DatabaseTopology, s.Resolved.SecurityTier,
               s.Score.MissingCapabilities);

    private static string? Kind(JsonObject answers)
        => DiscoveryWizardEngine.Str(answers, "kind", "entityKind", "entity_kind")?.ToUpperInvariant();

    /// <summary>The customisation hook surface echoed by Customise/Advanced modes.</summary>
    public async Task<JsonObject> CustomisationHooksAsync(CancellationToken ct = default)
    {
        var caps = await _registry.ListCapabilitiesAsync(ct);
        var mods = await _registry.ModuleMapAsync(ct);
        return new JsonObject
        {
            ["capabilityKeys"] = new JsonArray(caps.Select(c => (JsonNode)JsonValue.Create(c.CapabilityKey)!).ToArray()),
            ["moduleKeys"] = new JsonArray(mods.Keys.OrderBy(k => k, CI).Select(k => (JsonNode)JsonValue.Create(k)!).ToArray()),
            ["topologyOptions"] = new JsonArray("shared", "tenant_schema", "database_per_tenant", "dedicated"),
            ["securityTiers"] = new JsonArray("standard", "high", "sovereign"),
            ["approvalChainEditable"] = true,
            ["moduleOverridesSupported"] = true,
            ["explicitCapabilitySelection"] = "answers.capabilities",
            ["entryChannels"] = new JsonArray(
                "public_portal", "invitation", "sovereign_invitation", "relationship_manager",
                "assisted", "partner_referral", "admin", "superadmin", "tenant_admin", "crm", "bulk")
        };
    }
}
