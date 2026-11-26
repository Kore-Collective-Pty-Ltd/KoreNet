using System.Text.Json;
using System.Text.Json.Nodes;
using UniversalOnboarding.Module.Models;

namespace UniversalOnboarding.Module.Engines;

/// <summary>
/// Drift Detection + Reconciliation (§29, DSM ↔ OSM). Compares desired vs
/// observed manifests across modules, databases, services, agents, nodes,
/// connectors, eventing, policies, credentials, endpoints.
/// </summary>
public class DriftEngine
{
    public List<DriftFinding> Compare(DesiredStateManifest desired, ObservedStateManifest observed)
    {
        var findings = new List<DriftFinding>();

        CompareModules(desired.Modules, observed.Modules, findings);
        CompareDatabases(desired.Databases, observed.Databases, findings);
        CompareNamed("services", ToNode(desired.Services), ToNode(observed.Services), findings);
        CompareNamed("agents", ToNode(desired.Agents), ToNode(observed.Agents), findings);
        CompareNamed("nodes", ToNode(desired.Nodes), ToNode(observed.Nodes), findings);
        CompareNamed("apis", ToNode(desired.Apis), ToNode(observed.Apis), findings,
            missingType: "missing_resource", extraType: "unexpected_endpoint");
        CompareNamed("connectors", ToNode(desired.Connectors), ToNode(observed.Connectors), findings,
            missingType: "integration_drift", extraType: "integration_drift");
        CompareEventing(desired.Eventing, observed.Eventing, findings);
        CompareNamed("policies", ToNode(desired.Policies), ToNode(observed.Policies), findings,
            missingType: "missing_control", extraType: "policy_drift");
        CheckCredentialExpiry(desired, observed, findings);

        return findings;
    }

    /// <summary>Report state per §29.</summary>
    public static string ReportState(List<DriftFinding> findings)
    {
        if (findings.Count == 0) return "IN_SYNC";
        return findings.Any(f => f.Severity is "critical" or "high")
            ? "REQUIRES_APPROVAL" : "DRIFT_DETECTED";
    }

    private void CompareModules(List<DsmModule> desired, List<DsmModule> observed,
        List<DriftFinding> findings)
    {
        var obs = observed.ToDictionary(m => m.ModuleKey, StringComparer.OrdinalIgnoreCase);
        var des = desired.ToDictionary(m => m.ModuleKey, StringComparer.OrdinalIgnoreCase);
        foreach (var m in desired)
        {
            if (!obs.TryGetValue(m.ModuleKey, out var o))
                findings.Add(Find("missing_resource", "high", "modules", m.ModuleKey,
                    ToNode(m), null, $"desired module {m.ModuleKey} not deployed"));
            else if (!string.Equals(m.Version, o.Version, StringComparison.OrdinalIgnoreCase))
                findings.Add(Find("version_mismatch", "high", "modules", m.ModuleKey,
                    JsonValue.Create(m.Version), JsonValue.Create(o.Version),
                    $"module {m.ModuleKey} desired {m.Version} observed {o.Version}"));
        }
        foreach (var m in observed.Where(m => !des.ContainsKey(m.ModuleKey)))
            findings.Add(Find("unexpected_resource", "medium", "modules", m.ModuleKey,
                null, ToNode(m), $"module {m.ModuleKey} deployed but not in DSM"));
    }

    private void CompareDatabases(DsmDatabases desired, DsmDatabases observed,
        List<DriftFinding> findings)
    {
        if (!string.Equals(desired.Engine, observed.Engine, StringComparison.OrdinalIgnoreCase))
            findings.Add(Find("config_drift", "critical", "databases", "engine",
                JsonValue.Create(desired.Engine), JsonValue.Create(observed.Engine),
                "database engine drift — MSSQL standard violated"));

        var obs = observed.Resources.ToDictionary(r => r.Name, StringComparer.OrdinalIgnoreCase);
        var des = desired.Resources.ToDictionary(r => r.Name, StringComparer.OrdinalIgnoreCase);
        foreach (var r in desired.Resources)
        {
            if (!obs.TryGetValue(r.Name, out var o))
            {
                findings.Add(Find("missing_resource", "critical", "databases", r.Name,
                    ToNode(r), null, $"desired MSSQL database {r.Name} missing"));
                continue;
            }
            var desiredSchemas = new HashSet<string>(r.Schemas, StringComparer.OrdinalIgnoreCase);
            var observedSchemas = new HashSet<string>(o.Schemas, StringComparer.OrdinalIgnoreCase);
            if (!desiredSchemas.SetEquals(observedSchemas))
                findings.Add(Find("schema_drift", "high", "databases", r.Name,
                    JsonValue.Create(r.Schemas), JsonValue.Create(o.Schemas),
                    $"schema drift on {r.Name}"));
            if (!string.Equals(r.Isolation, o.Isolation, StringComparison.OrdinalIgnoreCase))
                findings.Add(Find("config_drift", "high", "databases", r.Name,
                    JsonValue.Create(r.Isolation), JsonValue.Create(o.Isolation),
                    $"isolation drift on {r.Name}"));
        }
        foreach (var r in observed.Resources.Where(r => !des.ContainsKey(r.Name)))
            findings.Add(Find("unexpected_resource", "medium", "databases", r.Name,
                null, ToNode(r), $"database {r.Name} exists outside the DSM"));
    }

    private void CompareEventing(DsmEventing desired, DsmEventing observed,
        List<DriftFinding> findings)
    {
        CompareNamed("eventing.serviceBus", ToNode(desired.ServiceBus), ToNode(observed.ServiceBus),
            findings, missingType: "missing_resource", extraType: "unexpected_resource");
        CompareNamed("eventing.eventGrid", ToNode(desired.EventGrid), ToNode(observed.EventGrid),
            findings, missingType: "missing_resource", extraType: "unexpected_resource");
        CompareNamed("eventing.eventHubs", ToNode(desired.EventHubs), ToNode(observed.EventHubs),
            findings, missingType: "missing_resource", extraType: "unexpected_resource");
    }

    private void CompareNamed(string section, JsonArray? desired, JsonArray? observed,
        List<DriftFinding> findings,
        string missingType = "missing_resource", string extraType = "unexpected_resource")
    {
        var des = Keyed(desired);
        var obs = Keyed(observed);
        foreach (var kv in des)
        {
            if (!obs.TryGetValue(kv.Key, out var o))
            {
                findings.Add(Find(missingType, missingType == "missing_control" ? "critical" : "high",
                    section, kv.Key, kv.Value, null, $"{section}:{kv.Key} missing from observed state"));
            }
            else if (!JsonNode.DeepEquals(Normalise(kv.Value), Normalise(o)))
            {
                findings.Add(Find("config_drift", "medium", section, kv.Key, kv.Value, o,
                    $"{section}:{kv.Key} configuration drift"));
            }
        }
        foreach (var kv in obs.Where(kv => !des.ContainsKey(kv.Key)))
            findings.Add(Find(extraType, "medium", section, kv.Key, null, kv.Value,
                $"{section}:{kv.Key} present but not desired"));
    }

    private void CheckCredentialExpiry(DesiredStateManifest desired,
        ObservedStateManifest observed, List<DriftFinding> findings)
    {
        var desiredCreds = new HashSet<string>(desired.Credentials.Select(c => c.Name),
            StringComparer.OrdinalIgnoreCase);
        foreach (var cred in observed.Credentials)
        {
            var expires = cred.Properties["expiresAt"]?.GetValue<string>();
            if (expires is null) continue;
            if (DateTimeOffset.TryParse(expires, out var exp) && exp < DateTimeOffset.UtcNow)
                findings.Add(Find("expired_certificate", "critical", "credentials", cred.Name,
                    null, JsonValue.Create(expires), $"credential {cred.Name} expired {expires}"));
        }
        var observedCreds = new HashSet<string>(observed.Credentials.Select(c => c.Name),
            StringComparer.OrdinalIgnoreCase);
        foreach (var missing in desiredCreds.Except(observedCreds))
            findings.Add(Find("missing_resource", "high", "credentials", missing,
                null, null, $"credential {missing} not observed"));
    }

    private static DriftFinding Find(string type, string severity, string section, string name,
        JsonNode? desired, JsonNode? observed, string impact)
        => new() { Type = type, Severity = severity, Section = section, Name = name,
                   Desired = desired, Observed = observed, Impact = impact };

    private static JsonArray? ToNode<T>(List<T> list) where T : class
        => JsonSerializer.SerializeToNode(list) as JsonArray;

    private static JsonNode? ToNode<T>(T item) where T : class
        => JsonSerializer.SerializeToNode(item);

    private static Dictionary<string, JsonNode> Keyed(JsonArray? arr)
    {
        var map = new Dictionary<string, JsonNode>(StringComparer.OrdinalIgnoreCase);
        if (arr is null) return map;
        foreach (var item in arr)
        {
            var key = item?["name"]?.GetValue<string>();
            if (key is not null && item is not null) map[key] = item;
        }
        return map;
    }

    /// <summary>Observed resources may carry extra runtime fields — compare on name/type only.</summary>
    private static JsonNode? Normalise(JsonNode? node)
    {
        if (node is not JsonObject o) return node;
        return new JsonObject
        {
            ["name"] = o["name"]?.DeepClone(),
            ["type"] = o["type"]?.DeepClone()
        };
    }
}
