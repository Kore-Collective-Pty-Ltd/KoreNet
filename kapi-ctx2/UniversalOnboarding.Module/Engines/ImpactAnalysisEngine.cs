using System.Text.Json.Nodes;
using System.Text.Json.Serialization;
using UniversalOnboarding.Module.Models;

namespace UniversalOnboarding.Module.Engines;

/// <summary>
/// Impact Analysis Engine (§27) — pure, deterministic enrichment of DSM diff
/// entries. Every ADD/CHANGE/REMOVE is scored across nine impact dimensions:
/// mssql, data, security, compliance, training, infrastructure, cost,
/// downtime and dependencies. Path-prefix rules drive the classification;
/// module changes additionally resolve the reverse dependency closure
/// (modules depending on the changed module via config.requires).
/// </summary>
public class ImpactAnalysisEngine
{
    /// <summary>Analyse every diff entry against the manifest pair.</summary>
    public List<ImpactEntry> Analyze(
        List<DsmDiffEntry> diffs, DesiredStateManifest before, DesiredStateManifest after)
    {
        var entries = new List<ImpactEntry>(diffs.Count);
        foreach (var d in diffs)
        {
            var impact = Assess(d, before, after);
            entries.Add(new ImpactEntry
            {
                Path = d.Path,
                Section = d.Section,
                Name = d.Name,
                Op = d.Op,
                Action = d.Op switch
                {
                    "ADD" => "create",
                    "REMOVE" => "remove",
                    _ => "change"
                },
                Impact = impact,
                Severity = SeverityFor(d, impact),
                RollbackRisk = RollbackRisk(d),
                Rationale = Rationale(d, impact)
            });
        }
        return entries;
    }

    /// <summary>Per-entry rollback risk: none|low|medium|high|critical.</summary>
    public string RollbackRisk(DsmDiffEntry entry) => entry switch
    {
        { Section: "databases.topology" or "databases.engine" } => "critical",
        { Op: "REMOVE", Section: var s } when s.StartsWith("databases", StringComparison.Ordinal) => "high",
        { Op: "REMOVE", Section: "modules" } =>
            RequiresMssql(entry.Before) ? "high" : "medium",
        { Op: "REMOVE", Section: "ledgers" or "vaults" } => "high",
        { Op: "REMOVE" } => "medium",
        { Op: "CHANGE", Section: var s } when s.StartsWith("databases", StringComparison.Ordinal) => "medium",
        { Op: "CHANGE" } => "medium",
        _ => "low" // ADD — drop the newly created resource
    };

    /// <summary>Deterministic aggregate for reports and audit counts.</summary>
    public static ImpactSummary Summarize(IReadOnlyList<ImpactEntry> entries) => new()
    {
        Total = entries.Count,
        Critical = entries.Count(e => e.Severity == "critical"),
        High = entries.Count(e => e.Severity == "high"),
        Medium = entries.Count(e => e.Severity == "medium"),
        Low = entries.Count(e => e.Severity == "low"),
        RequiresMaintenanceWindow = entries.Any(e =>
            e.Impact.Downtime is "maintenance_window" or "blue_green_required"),
        BlueGreenRecommended = entries.Any(e => e.Impact.Downtime == "blue_green_required"),
        ApprovalRequired = entries.Any(e => e.Severity is "critical" or "high")
    };

    // ---------------- dimension assessment ----------------

    private ImpactDimensions Assess(
        DsmDiffEntry e, DesiredStateManifest before, DesiredStateManifest after)
    {
        var i = new ImpactDimensions();
        var add = e.Op == "ADD";
        var remove = e.Op == "REMOVE";
        var change = e.Op == "CHANGE";

        // Named-resource adds/removes map to infrastructure create/drop + cost.
        void ResourceDelta()
        {
            if (add) { i.Infrastructure = "new_resource"; i.Cost = "increase"; }
            else if (remove) { i.Infrastructure = "removed_resource"; i.Cost = "decrease"; }
            else i.Infrastructure = "config_change";
        }

        switch (e.Section)
        {
            // ---- MSSQL tier ----
            case "databases.topology":
                i.Mssql = "topology_change";
                i.Data = "migration_required";
                i.Downtime = "blue_green_required";
                i.Compliance = "certification_required";
                break;
            case "databases.engine":
                i.Mssql = "topology_change";
                i.Data = "migration_required";
                i.Downtime = "blue_green_required";
                i.Compliance = "certification_required";
                i.Security = "exposure_risk";
                break;
            case "databases.resources":
                i.Mssql = add ? "new_database" : "schema_change";
                i.Data = add ? "none" : remove ? "data_loss_risk" : "migration_required";
                i.Downtime = change || remove ? "maintenance_window" : "none";
                ResourceDelta();
                break;

            // ---- module tier ----
            case "modules":
                ResourceDelta();
                i.Downtime = remove ? "maintenance_window" : change ? "brief" : "none";
                i.Dependencies = Dependents(remove ? before : after, e.Name);
                var mssqlModule = RequiresMssql(remove ? e.Before : e.After)
                                  || ModuleRequiresMssql(remove ? before : after, e.Name);
                if (mssqlModule)
                {
                    i.Mssql = add ? "new_database" : "schema_change";
                    if (remove) i.Data = "data_loss_risk";
                    else if (change) i.Data = "migration_required";
                }
                if (add) i.Training = "new_courses";
                break;
            case "services":
                ResourceDelta();
                i.Downtime = remove ? "maintenance_window" : change ? "brief" : "none";
                i.Dependencies = Dependents(remove ? before : after, e.Name);
                break;

            // ---- security / governance tier ----
            case "roles":
                i.Security = "role_change";
                i.Compliance = "policy_change";
                break;
            case "policies":
            case "approvals":
                i.Security = "permission_change";
                i.Compliance = "policy_change";
                break;
            case "compliance":
            case "riskControls":
                i.Compliance = remove ? "certification_required" : "policy_change";
                break;
            case "credentials":
                i.Security = remove ? "exposure_risk" : "permission_change";
                i.Downtime = remove ? "brief" : "none";
                break;
            case "security":
                i.Security = remove ? "exposure_risk" : "permission_change";
                break;
            case "activationCriteria":
                i.Compliance = "certification_required";
                break;

            // ---- enablement ----
            case "training":
            case "documents":
                i.Training = "new_courses";
                break;

            // ---- integration / data-plane tier ----
            case "ledgers":
            case "vaults":
                ResourceDelta();
                i.Data = remove ? "data_loss_risk" : "retention_impact";
                i.Downtime = remove ? "maintenance_window" : "brief";
                if (e.Section == "vaults" && remove) i.Security = "exposure_risk";
                break;
            case "apis":
            case "connectors":
                ResourceDelta();
                i.Security = add ? "permission_change" : remove ? "exposure_risk" : "none";
                i.Downtime = remove || change ? "brief" : "none";
                i.Dependencies = Dependents(remove ? before : after, e.Name);
                break;
            case "capabilities":
                i.Cost = add ? "increase" : remove ? "decrease" : "none";
                i.Training = add ? "new_courses" : "none";
                i.Dependencies = ModulesForCapability(remove ? before : after, e.Name);
                if (remove)
                {
                    i.Infrastructure = "removed_resource";
                    i.Downtime = "maintenance_window";
                }
                break;

            // ---- platform resources ----
            case "infrastructure":
            case "nodes":
            case "agents":
                ResourceDelta();
                break;
            case "observability":
                i.Infrastructure = "config_change";
                break;
            case "businessContinuity":
                i.Compliance = remove ? "certification_required" : "policy_change";
                ResourceDelta();
                break;

            default:
                // eventing.serviceBus|eventGrid|eventHubs and unknown sections.
                if (e.Section.StartsWith("eventing", StringComparison.Ordinal))
                {
                    ResourceDelta();
                    i.Data = remove ? "retention_impact" : "none";
                    i.Downtime = remove ? "brief" : "none";
                }
                else
                {
                    i.Infrastructure = "config_change";
                }
                break;
        }
        i.Dependencies = i.Dependencies.Distinct(StringComparer.OrdinalIgnoreCase)
            .OrderBy(x => x, StringComparer.OrdinalIgnoreCase).ToList();
        return i;
    }

    private static string SeverityFor(DsmDiffEntry e, ImpactDimensions i)
    {
        if (e.Section is "databases.topology" or "databases.engine") return "critical";
        if (e.Op == "REMOVE" && e.Section is
                "databases.resources" or "modules" or "services" or "credentials" or "security"
                or "roles" or "policies" or "compliance" or "riskControls" or "capabilities"
                or "ledgers" or "vaults" or "apis" or "connectors" or "businessContinuity")
            return "high";
        if (e.Op == "REMOVE" && e.Section.StartsWith("eventing", StringComparison.Ordinal))
            return "high";
        if (e.Section == "databases.resources") return "high"; // CHANGE reaches here
        if (e.Section == "modules" && i.Mssql != "none") return "high";
        if (e.Section is "training" or "documents" or "observability") return "low";
        return "medium";
    }

    private static string Rationale(DsmDiffEntry e, ImpactDimensions i)
    {
        var op = e.Op switch { "ADD" => "Adding", "REMOVE" => "Removing", _ => "Changing" };
        return e.Section switch
        {
            "databases.topology" =>
                $"{op} MSSQL topology '{e.Name}' restructures tenant isolation — blue/green cutover with data migration and re-certification.",
            "databases.engine" =>
                $"{op} database engine breaches the MSSQL-only contract surface — full migration, re-certification and exposure review required.",
            "databases.resources" =>
                $"{op} MSSQL resource '{e.Name}' → {i.Mssql}; data={i.Data}, downtime={i.Downtime}.",
            "modules" =>
                $"{op} module '{e.Name}' → infrastructure={i.Infrastructure}, cost={i.Cost}; " +
                $"{i.Dependencies.Count} dependent module(s) affected via requires-closure.",
            "roles" =>
                $"{op} role '{e.Name}' changes the security and compliance posture of the tenant.",
            "policies" =>
                $"{op} policy '{e.Name}' alters permission evaluation and compliance controls.",
            "credentials" =>
                $"{op} credential '{e.Name}' → security={i.Security}; rotation/revocation must be sequenced.",
            "training" =>
                $"{op} training '{e.Name}' requires new Academy course assignment.",
            _ when e.Section.StartsWith("eventing", StringComparison.Ordinal) =>
                $"{op} eventing resource '{e.Name}' → infrastructure={i.Infrastructure}; " +
                "subscribers and publishers must be re-sequenced.",
            _ => $"{op} '{e.Name}' in section '{e.Section}' → " +
                 $"mssql={i.Mssql}, security={i.Security}, compliance={i.Compliance}, downtime={i.Downtime}."
        };
    }

    // ---------------- dependency closure ----------------

    /// <summary>
    /// Modules depending on <paramref name="moduleKey"/>, directly or
    /// transitively, via config.requires (also accepts config.dependencies).
    /// </summary>
    private static List<string> Dependents(DesiredStateManifest manifest, string moduleKey)
    {
        var requires = manifest.Modules.ToDictionary(
            m => m.ModuleKey, RequiresOf, StringComparer.OrdinalIgnoreCase);
        var affected = new List<string>();
        foreach (var key in requires.Keys)
        {
            if (key.Equals(moduleKey, StringComparison.OrdinalIgnoreCase)) continue;
            if (DependsOn(key, moduleKey, requires, new HashSet<string>(StringComparer.OrdinalIgnoreCase)))
                affected.Add(key);
        }
        return affected;
    }

    private static bool DependsOn(
        string start, string target,
        IReadOnlyDictionary<string, List<string>> requires, HashSet<string> visited)
    {
        if (!visited.Add(start) || !requires.TryGetValue(start, out var deps)) return false;
        foreach (var dep in deps)
        {
            if (dep.Equals(target, StringComparison.OrdinalIgnoreCase)) return true;
            if (DependsOn(dep, target, requires, visited)) return true;
        }
        return false;
    }

    private static List<string> RequiresOf(DsmModule m)
    {
        var list = new List<string>();
        foreach (var field in new[] { "requires", "dependencies" })
            if (m.Config[field] is JsonArray arr)
                foreach (var item in arr)
                    if (item is JsonValue v && v.TryGetValue<string>(out var s) && s.Length > 0)
                        list.Add(s);
        return list;
    }

    private static List<string> ModulesForCapability(DesiredStateManifest manifest, string capability)
        => manifest.Modules
            .Where(m => m.Capability.Equals(capability, StringComparison.OrdinalIgnoreCase))
            .Select(m => m.ModuleKey).ToList();

    private static bool RequiresMssql(JsonNode? moduleNode)
        => moduleNode?["requiresMssql"]?.GetValue<bool>() == true;

    private static bool ModuleRequiresMssql(DesiredStateManifest manifest, string moduleKey)
        => manifest.Modules.Any(m =>
            m.ModuleKey.Equals(moduleKey, StringComparison.OrdinalIgnoreCase) && m.RequiresMssql);
}

/// <summary>Nine-dimension impact assessment for one diff entry (§27).</summary>
public class ImpactDimensions
{
    /// <summary>none | schema_change | new_database | topology_change</summary>
    [JsonPropertyName("mssql")] public string Mssql { get; set; } = "none";
    /// <summary>none | migration_required | retention_impact | data_loss_risk</summary>
    [JsonPropertyName("data")] public string Data { get; set; } = "none";
    /// <summary>none | role_change | permission_change | exposure_risk</summary>
    [JsonPropertyName("security")] public string Security { get; set; } = "none";
    /// <summary>none | policy_change | jurisdiction_impact | certification_required</summary>
    [JsonPropertyName("compliance")] public string Compliance { get; set; } = "none";
    /// <summary>none | new_courses</summary>
    [JsonPropertyName("training")] public string Training { get; set; } = "none";
    /// <summary>none | new_resource | removed_resource | config_change</summary>
    [JsonPropertyName("infrastructure")] public string Infrastructure { get; set; } = "none";
    /// <summary>none | increase | decrease</summary>
    [JsonPropertyName("cost")] public string Cost { get; set; } = "none";
    /// <summary>none | brief | maintenance_window | blue_green_required</summary>
    [JsonPropertyName("downtime")] public string Downtime { get; set; } = "none";
    /// <summary>Affected module/service keys (reverse requires-closure).</summary>
    [JsonPropertyName("dependencies")] public List<string> Dependencies { get; set; } = new();
}

/// <summary>One diff entry enriched with impact analysis (§27).</summary>
public class ImpactEntry
{
    [JsonPropertyName("path")] public string Path { get; set; } = string.Empty;
    [JsonPropertyName("section")] public string Section { get; set; } = string.Empty;
    [JsonPropertyName("name")] public string Name { get; set; } = string.Empty;
    [JsonPropertyName("op")] public string Op { get; set; } = string.Empty;
    /// <summary>create | change | remove</summary>
    [JsonPropertyName("action")] public string Action { get; set; } = string.Empty;
    [JsonPropertyName("impact")] public ImpactDimensions Impact { get; set; } = new();
    /// <summary>low | medium | high | critical</summary>
    [JsonPropertyName("severity")] public string Severity { get; set; } = "low";
    /// <summary>none | low | medium | high | critical</summary>
    [JsonPropertyName("rollbackRisk")] public string RollbackRisk { get; set; } = "low";
    [JsonPropertyName("rationale")] public string Rationale { get; set; } = string.Empty;
}

/// <summary>Deterministic severity/downtime aggregation over a report.</summary>
public class ImpactSummary
{
    [JsonPropertyName("total")] public int Total { get; set; }
    [JsonPropertyName("critical")] public int Critical { get; set; }
    [JsonPropertyName("high")] public int High { get; set; }
    [JsonPropertyName("medium")] public int Medium { get; set; }
    [JsonPropertyName("low")] public int Low { get; set; }
    [JsonPropertyName("requiresMaintenanceWindow")] public bool RequiresMaintenanceWindow { get; set; }
    [JsonPropertyName("blueGreenRecommended")] public bool BlueGreenRecommended { get; set; }
    [JsonPropertyName("approvalRequired")] public bool ApprovalRequired { get; set; }
}

/// <summary>Full impact report returned by the service/API (§27).</summary>
public class ImpactReport
{
    [JsonPropertyName("fromDsmId")] public Guid FromDsmId { get; set; }
    [JsonPropertyName("toDsmId")] public Guid ToDsmId { get; set; }
    [JsonPropertyName("summary")] public ImpactSummary Summary { get; set; } = new();
    [JsonPropertyName("entries")] public List<ImpactEntry> Entries { get; set; } = new();
}
