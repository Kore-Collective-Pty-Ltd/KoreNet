using System.Text.Json.Nodes;
using UniversalOnboarding.Module.Entities;

namespace UniversalOnboarding.Module.Engines;

/// <summary>
/// Template certification checks (§38) — pure, deterministic gate executed when a
/// template moves DRAFT → VALIDATING → CERTIFIED. Each check returns
/// pass | fail | warn; any "fail" blocks certification and returns the template
/// to DRAFT. "warn" is recorded but non-blocking.
/// </summary>
public class TemplateCertificationEngine
{
    private static readonly HashSet<string> ValidTopologies = new(StringComparer.OrdinalIgnoreCase)
        { "shared", "tenant_schema", "database_per_tenant", "dedicated" };

    /// <summary>Categories (or security tiers) that demand a non-empty approval chain.</summary>
    private static readonly HashSet<string> ApprovalRequiredCategories = new(StringComparer.OrdinalIgnoreCase)
        { "sovereign", "central_banking" };

    /// <summary>Categories that demand declared compliance frameworks.</summary>
    private static readonly HashSet<string> ComplianceRequiredCategories = new(StringComparer.OrdinalIgnoreCase)
        { "banking", "central_banking", "sovereign" };

    private readonly CapabilityResolver _capabilities;

    public TemplateCertificationEngine(CapabilityResolver capabilities) => _capabilities = capabilities;

    /// <summary>One entry in the certification check matrix.</summary>
    public sealed record CertificationCheck(string Check, string Result, string Detail);

    /// <summary>
    /// Run the full check matrix against a resolved template.
    /// jurisdictionSet = the set of jurisdiction pack keys present in the registry.
    /// </summary>
    public List<CertificationCheck> RunChecks(
        TemplateResolver.ResolvedTemplate resolved,
        IReadOnlyDictionary<string, CapabilityEntity> capabilities,
        IReadOnlyDictionary<string, ModuleCatalogEntity> modules,
        IReadOnlySet<string> jurisdictionSet)
    {
        var leaf = resolved.Leaf;
        var resolution = _capabilities.Resolve(
            resolved.Capabilities, capabilities, modules, ExplicitModules(resolved, modules));
        var ordered = resolution.OrderedModules;

        return new List<CertificationCheck>
        {
            Dependencies(resolved, capabilities, modules, jurisdictionSet, resolution),
            Mssql(resolved),
            Integration(resolved, ordered),
            Security(resolved),
            Policy(resolved, leaf),
            Compliance(resolved, leaf),
            Deployment(resolved, ordered),
            Rollback(resolved)
        };
    }

    /// <summary>Module keys pinned via moduleOverrides that exist in the catalogue.</summary>
    public static List<string> ExplicitModules(
        TemplateResolver.ResolvedTemplate resolved,
        IReadOnlyDictionary<string, ModuleCatalogEntity> modules)
        => resolved.ModuleOverrides.Select(kv => kv.Key).Where(modules.ContainsKey).ToList();

    /// <summary>Every capability resolves to ≥1 existing module and the module closure is complete.</summary>
    private static CertificationCheck Dependencies(
        TemplateResolver.ResolvedTemplate resolved,
        IReadOnlyDictionary<string, CapabilityEntity> capabilities,
        IReadOnlyDictionary<string, ModuleCatalogEntity> modules,
        IReadOnlySet<string> jurisdictionSet,
        CapabilityResolver.ResolutionResult resolution)
    {
        var problems = new List<string>();

        foreach (var cap in resolved.Capabilities)
        {
            if (!capabilities.TryGetValue(cap, out var c))
            {
                problems.Add($"capability '{cap}' is not in the capability registry");
                continue;
            }
            var modKeys = TemplateResolver.ParseStringList(c.ModuleKeysJson);
            if (modKeys.Count == 0)
                problems.Add($"capability '{cap}' resolves to no modules");
            else if (!modKeys.Any(modules.ContainsKey))
                problems.Add($"capability '{cap}' has no module present in the module registry");
        }
        foreach (var m in resolution.MissingModules)
            problems.Add($"module '{m}' required but missing from the module registry");
        foreach (var i in resolution.Incompatibilities)
            problems.Add($"incompatibility: {i}");
        if (resolved.Leaf.JurisdictionKey is { } jk && !jurisdictionSet.Contains(jk))
            problems.Add($"jurisdiction pack '{jk}' is not in the jurisdiction registry");

        return problems.Count > 0
            ? new("dependencies", "fail", string.Join("; ", problems))
            : new("dependencies", "pass",
                $"{resolved.Capabilities.Count} capabilities → {resolution.OrderedModules.Count} modules resolved " +
                $"({resolution.ImplicitDependencies.Count} implicit dependencies)");
    }

    /// <summary>MSSQL contract: topology is a valid enum value and no postgres engine is declared.</summary>
    private static CertificationCheck Mssql(TemplateResolver.ResolvedTemplate resolved)
    {
        if (!ValidTopologies.Contains(resolved.DatabaseTopology))
            return new("mssql", "fail",
                $"database_topology '{resolved.DatabaseTopology}' is not one of " +
                "shared|tenant_schema|database_per_tenant|dedicated");

        var engine = Str(resolved.Definition["databases"]?["engine"]);
        if (engine is not null && engine.Contains("postgres", StringComparison.OrdinalIgnoreCase))
            return new("mssql", "fail",
                $"databases.engine '{engine}' is forbidden — MSSQL/Azure SQL only (§1)");
        if (engine is not null && !string.Equals(engine, "MSSQL", StringComparison.OrdinalIgnoreCase))
            return new("mssql", "warn",
                $"databases.engine '{engine}' is not MSSQL — the DSM engine will emit MSSQL regardless");

        return new("mssql", "pass", $"topology '{resolved.DatabaseTopology}', engine MSSQL");
    }

    /// <summary>Integration surface: declared connectors/apis are well-formed and every module exposes APIs or events.</summary>
    private static CertificationCheck Integration(
        TemplateResolver.ResolvedTemplate resolved, List<ModuleCatalogEntity> orderedModules)
    {
        var problems = new List<string>();
        var declared = 0;
        foreach (var section in new[] { "connectors", "apis" })
        {
            if (resolved.Definition[section] is not JsonArray arr) continue;
            foreach (var item in arr)
            {
                declared++;
                if (item is JsonObject o && Str(o["name"]) is null)
                    problems.Add($"{section} entry missing 'name'");
                else if (item is not JsonObject && Str(item) is null)
                    problems.Add($"{section} entry is malformed");
            }
        }
        if (problems.Count > 0)
            return new("integration", "fail", string.Join("; ", problems.Distinct()));

        var silent = orderedModules
            .Where(m => TemplateResolver.ParseStringList(m.ApisJson).Count == 0
                        && TemplateResolver.ParseStringList(m.EventsJson).Count == 0)
            .Select(m => m.ModuleKey).ToList();
        if (silent.Count > 0)
            return new("integration", "warn",
                $"modules without API/event surface: {string.Join(", ", silent)}");

        return new("integration", "pass",
            $"{declared} declared integration(s); {orderedModules.Count} module(s) expose API/event surface");
    }

    /// <summary>Security level field must be present on the resolved template.</summary>
    private static CertificationCheck Security(TemplateResolver.ResolvedTemplate resolved)
        => string.IsNullOrWhiteSpace(resolved.SecurityTier)
            ? new("security", "fail", "security level field is absent on the resolved template")
            : new("security", "pass", $"security tier '{resolved.SecurityTier}'");

    /// <summary>Sovereign / high categories require a non-empty approval chain.</summary>
    private static CertificationCheck Policy(TemplateResolver.ResolvedTemplate resolved, TemplateEntity leaf)
    {
        var requiresChain = ApprovalRequiredCategories.Contains(leaf.Category)
                            || resolved.SecurityTier is "sovereign" or "high";
        return requiresChain && resolved.ApprovalChain.Count == 0
            ? new("policy", "fail",
                $"category '{leaf.Category}' / tier '{resolved.SecurityTier}' requires a non-empty approval chain")
            : new("policy", "pass",
                requiresChain
                    ? $"approval chain: {string.Join(" > ", resolved.ApprovalChain)}"
                    : "no approval-chain requirement for this category");
    }

    /// <summary>Bank / sovereign categories require declared compliance frameworks.</summary>
    private static CertificationCheck Compliance(TemplateResolver.ResolvedTemplate resolved, TemplateEntity leaf)
    {
        var requires = ComplianceRequiredCategories.Contains(leaf.Category);
        var frameworks = resolved.Definition["compliance"] as JsonArray;
        return requires && (frameworks is null || frameworks.Count == 0)
            ? new("compliance", "fail",
                $"category '{leaf.Category}' requires non-empty compliance fields (definition.compliance)")
            : new("compliance", "pass",
                requires
                    ? $"{frameworks!.Count} compliance framework(s) declared"
                    : "no compliance requirement for this category");
    }

    /// <summary>Infrastructure references must be present — template-level definition or on every resolved module.</summary>
    private static CertificationCheck Deployment(
        TemplateResolver.ResolvedTemplate resolved, List<ModuleCatalogEntity> orderedModules)
    {
        var infra = resolved.Definition["infrastructure"] as JsonArray;
        if (infra is { Count: > 0 })
            return new("deployment", "pass", $"{infra.Count} infrastructure reference(s) declared");

        var missing = orderedModules
            .Where(m => TemplateResolver.ParseStringList(m.InfrastructureJson).Count == 0)
            .Select(m => m.ModuleKey).ToList();

        return missing.Count > 0
            ? new("deployment", "fail",
                $"no template infrastructure refs and modules without infrastructure refs: {string.Join(", ", missing)}")
            : new("deployment", "pass",
                $"infrastructure refs present on all {orderedModules.Count} resolved module(s)");
    }

    /// <summary>Rollback strategy declared → pass; absent → warn (non-blocking).</summary>
    private static CertificationCheck Rollback(TemplateResolver.ResolvedTemplate resolved)
    {
        var rb = resolved.Definition["rollback"] ?? resolved.Definition["rollbackStrategy"];
        var present = rb switch
        {
            JsonObject o => o.Count > 0,
            JsonArray a => a.Count > 0,
            JsonValue v => !string.IsNullOrWhiteSpace(v.ToString()),
            _ => false
        };
        return present
            ? new("rollback", "pass", "rollback strategy declared")
            : new("rollback", "warn",
                "no rollback strategy declared — upgrades must derive rollback from the superseded DSM");
    }

    private static string? Str(JsonNode? n)
        => n is JsonValue v && v.TryGetValue<string>(out var s) ? s : null;
}

/// <summary>
/// Template certification status machine (§38):
/// DRAFT → VALIDATING → CERTIFIED → PUBLISHED → DEPRECATED → RETIRED,
/// with VALIDATING → DRAFT on certification failure.
/// </summary>
public class TemplateStatusMachine
{
    private static readonly Dictionary<string, HashSet<string>> Transitions = new()
    {
        ["DRAFT"] = new() { "VALIDATING" },
        ["VALIDATING"] = new() { "CERTIFIED", "DRAFT" },
        ["CERTIFIED"] = new() { "PUBLISHED" },
        ["PUBLISHED"] = new() { "DEPRECATED" },
        ["DEPRECATED"] = new() { "RETIRED" },
        ["RETIRED"] = new()
    };

    public bool CanTransition(string from, string to)
        => Transitions.TryGetValue(from, out var set) && set.Contains(to);

    public void Guard(string from, string to)
    {
        if (!CanTransition(from, to))
            throw new InvalidOperationException($"Illegal template transition {from} → {to}.");
    }

    public IReadOnlyCollection<string> Next(string from)
        => Transitions.TryGetValue(from, out var set) ? set : Array.Empty<string>();
}
