using System.Text.Json;
using System.Text.Json.Nodes;
using UniversalOnboarding.Module.Models;

namespace UniversalOnboarding.Module.Engines;

/// <summary>
/// DSM Diff Engine (§27) — ADD | CHANGE | REMOVE with impact dimensions:
/// mssql, data, security, compliance, training, infrastructure, cost,
/// downtime, dependencies.
/// </summary>
public class DsmDiffEngine
{
    private static readonly string[] ResourceSections =
    {
        "services", "ledgers", "vaults", "agents", "nodes", "apis", "connectors",
        "roles", "policies", "compliance", "riskControls", "training", "documents",
        "credentials", "infrastructure", "security", "observability",
        "businessContinuity", "approvals"
    };

    public List<DsmDiffEntry> Diff(JsonNode before, JsonNode after)
    {
        var entries = new List<DsmDiffEntry>();

        DiffCapabilities(before["capabilities"] as JsonArray, after["capabilities"] as JsonArray, entries);
        DiffModules(before["modules"] as JsonArray, after["modules"] as JsonArray, entries);
        DiffDatabases(before["databases"], after["databases"], entries);
        foreach (var section in ResourceSections)
            DiffNamedList(before[section] as JsonArray, after[section] as JsonArray, section, entries);
        DiffEventing(before["eventing"], after["eventing"], entries);
        DiffScalar(before, after, "activationCriteria", entries);

        return entries;
    }

    private void DiffCapabilities(JsonArray? a, JsonArray? b, List<DsmDiffEntry> entries)
    {
        var before = StringSet(a); var after = StringSet(b);
        foreach (var cap in after.Except(before))
            entries.Add(Entry("ADD", "capabilities", cap, null, cap,
                new[] { "modules", "training", "cost" }));
        foreach (var cap in before.Except(after))
            entries.Add(Entry("REMOVE", "capabilities", cap, cap, null,
                new[] { "modules", "mssql", "data", "downtime" }));
    }

    private void DiffModules(JsonArray? a, JsonArray? b, List<DsmDiffEntry> entries)
    {
        var before = Keyed(a, "moduleKey"); var after = Keyed(b, "moduleKey");
        foreach (var kv in after)
        {
            if (!before.TryGetValue(kv.Key, out var prev))
            {
                entries.Add(Entry("ADD", "modules", kv.Key, null, kv.Value?.DeepClone(),
                    ImpactForModule(kv.Value, added: true)));
            }
            else if (!JsonNode.DeepEquals(prev, kv.Value))
            {
                entries.Add(Entry("CHANGE", "modules", kv.Key, prev.DeepClone(), kv.Value?.DeepClone(),
                    ImpactForModule(kv.Value, added: false)));
            }
        }
        foreach (var kv in before.Where(kv => !after.ContainsKey(kv.Key)))
            entries.Add(Entry("REMOVE", "modules", kv.Key, kv.Value.DeepClone(), null,
                new[] { "data", "mssql", "downtime", "dependencies", "cost" }));
    }

    private void DiffDatabases(JsonNode? a, JsonNode? b, List<DsmDiffEntry> entries)
    {
        var engA = a?["engine"]?.GetValue<string>(); var engB = b?["engine"]?.GetValue<string>();
        if (engA != engB)
            entries.Add(Entry("CHANGE", "databases.engine", "engine", engA, engB,
                new[] { "mssql", "data", "downtime", "cost", "security", "compliance" }));

        var topoA = a?["topology"]?.GetValue<string>(); var topoB = b?["topology"]?.GetValue<string>();
        if (topoA != topoB)
            entries.Add(Entry("CHANGE", "databases.topology", "topology", topoA, topoB,
                new[] { "mssql", "data", "downtime", "cost", "compliance" }));

        var before = Keyed(a?["resources"] as JsonArray, "name");
        var after = Keyed(b?["resources"] as JsonArray, "name");
        foreach (var kv in after)
            if (!before.ContainsKey(kv.Key))
                entries.Add(Entry("ADD", "databases.resources", kv.Key, null, kv.Value?.DeepClone(),
                    new[] { "mssql", "cost", "infrastructure" }));
            else if (!JsonNode.DeepEquals(before[kv.Key], kv.Value))
                entries.Add(Entry("CHANGE", "databases.resources", kv.Key,
                    before[kv.Key].DeepClone(), kv.Value?.DeepClone(),
                    new[] { "mssql", "data", "downtime" }));
        foreach (var kv in before.Where(kv => !after.ContainsKey(kv.Key)))
            entries.Add(Entry("REMOVE", "databases.resources", kv.Key, kv.Value.DeepClone(), null,
                new[] { "mssql", "data", "downtime", "cost" }));
    }

    private void DiffNamedList(JsonArray? a, JsonArray? b, string section, List<DsmDiffEntry> entries)
    {
        var before = Keyed(a, "name"); var after = Keyed(b, "name");
        var impact = ImpactForSection(section);
        foreach (var kv in after)
        {
            if (!before.TryGetValue(kv.Key, out var prev))
                entries.Add(Entry("ADD", section, kv.Key, null, kv.Value?.DeepClone(), impact));
            else if (!JsonNode.DeepEquals(prev, kv.Value))
                entries.Add(Entry("CHANGE", section, kv.Key, prev.DeepClone(), kv.Value?.DeepClone(), impact));
        }
        foreach (var kv in before.Where(kv => !after.ContainsKey(kv.Key)))
            entries.Add(Entry("REMOVE", section, kv.Key, kv.Value.DeepClone(), null, impact));
    }

    private void DiffEventing(JsonNode? a, JsonNode? b, List<DsmDiffEntry> entries)
    {
        foreach (var channel in new[] { "serviceBus", "eventGrid", "eventHubs" })
        {
            var before = Keyed(a?[channel] as JsonArray, "name");
            var after = Keyed(b?[channel] as JsonArray, "name");
            foreach (var kv in after)
            {
                if (!before.TryGetValue(kv.Key, out var prev))
                    entries.Add(Entry("ADD", $"eventing.{channel}", kv.Key, null, kv.Value?.DeepClone(),
                        new[] { "infrastructure", "cost", "integrations" }));
                else if (!JsonNode.DeepEquals(prev, kv.Value))
                    entries.Add(Entry("CHANGE", $"eventing.{channel}", kv.Key,
                        prev.DeepClone(), kv.Value?.DeepClone(), new[] { "integrations" }));
            }
            foreach (var kv in before.Where(kv => !after.ContainsKey(kv.Key)))
                entries.Add(Entry("REMOVE", $"eventing.{channel}", kv.Key, kv.Value.DeepClone(), null,
                    new[] { "integrations", "data", "downtime" }));
        }
    }

    private void DiffScalar(JsonNode a, JsonNode b, string field, List<DsmDiffEntry> entries)
    {
        if (!JsonNode.DeepEquals(a[field], b[field]))
            entries.Add(Entry("CHANGE", field, field, a[field]?.DeepClone(), b[field]?.DeepClone(),
                new[] { "activation", "compliance" }));
    }

    private static List<string> ImpactForModule(JsonNode? module, bool added)
    {
        var impact = new List<string> { "infrastructure", "cost", "dependencies" };
        if (module?["requiresMssql"]?.GetValue<bool>() == true)
        {
            impact.Add("mssql");
            impact.Add("data");
        }
        if (!added) impact.Add("downtime");
        return impact;
    }

    private static List<string> ImpactForSection(string section) => section switch
    {
        "roles" or "security" or "credentials" or "policies" => new() { "security", "compliance" },
        "compliance" or "riskControls" => new() { "compliance" },
        "training" => new() { "training" },
        "infrastructure" or "ledgers" or "vaults" or "nodes" => new() { "infrastructure", "cost" },
        "apis" or "connectors" => new() { "integrations", "security" },
        "approvals" => new() { "compliance", "security" },
        _ => new() { "configuration" }
    };

    private static DsmDiffEntry Entry(string op, string section, string name,
        JsonNode? before, JsonNode? after, IEnumerable<string> impact)
        => new()
        {
            Op = op, Section = section, Path = $"{section}.{name}", Name = name,
            Before = before, After = after, Impact = impact.Distinct().ToList()
        };

    private static HashSet<string> StringSet(JsonArray? arr)
    {
        var set = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        if (arr is null) return set;
        foreach (var item in arr)
            if (item is JsonValue v && v.TryGetValue<string>(out var s))
                set.Add(s);
        return set;
    }

    private static Dictionary<string, JsonNode> Keyed(JsonArray? arr, string keyField)
    {
        var map = new Dictionary<string, JsonNode>(StringComparer.OrdinalIgnoreCase);
        if (arr is null) return map;
        foreach (var item in arr)
        {
            var key = item?[keyField]?.GetValue<string>();
            if (key is not null && item is not null)
                map[key] = item;
        }
        return map;
    }
}
