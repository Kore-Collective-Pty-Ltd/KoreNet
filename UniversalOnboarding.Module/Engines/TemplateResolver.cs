using System.Text.Json;
using System.Text.Json.Nodes;
using UniversalOnboarding.Module.Entities;

namespace UniversalOnboarding.Module.Engines;

/// <summary>
/// Template inheritance resolution (§10):
///   GLOBAL BASE → INDUSTRY → JURISDICTION → ENTITY-TYPE → TENANT → CUSTOM OVERRIDES.
/// Resolution walks the parent chain root→leaf and deep-merges definitions;
/// scalar preferences (topology, security tier, approval chain) come from the
/// most specific template that sets them.
/// </summary>
public class TemplateResolver
{
    private static readonly JsonSerializerOptions JsonOpts = new(JsonSerializerDefaults.Web);

    public class ResolvedTemplate
    {
        public TemplateEntity Leaf { get; set; } = new();
        public List<TemplateEntity> Chain { get; set; } = new(); // root → leaf
        public List<string> Capabilities { get; set; } = new();
        public JsonObject ModuleOverrides { get; set; } = new();
        public string DatabaseTopology { get; set; } = "shared";
        public string SecurityTier { get; set; } = "standard";
        public List<string> ApprovalChain { get; set; } = new();
        public JsonObject Training { get; set; } = new();
        public JsonObject Definition { get; set; } = new();
    }

    public ResolvedTemplate Resolve(TemplateEntity leaf, IReadOnlyDictionary<string, TemplateEntity> byKey)
    {
        var chain = new List<TemplateEntity>();
        var seen = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        var cursor = leaf;
        while (true)
        {
            if (!seen.Add(cursor.TemplateKey))
                throw new InvalidOperationException($"Template inheritance cycle detected at '{cursor.TemplateKey}'.");
            chain.Add(cursor);
            if (string.IsNullOrEmpty(cursor.ParentTemplateKey))
                break;
            if (!byKey.TryGetValue(cursor.ParentTemplateKey, out var parent))
                throw new InvalidOperationException(
                    $"Template '{cursor.TemplateKey}' inherits from missing template '{cursor.ParentTemplateKey}'.");
            cursor = parent;
        }
        chain.Reverse(); // root → leaf

        var resolved = new ResolvedTemplate { Leaf = leaf, Chain = chain };
        var definition = new JsonObject();
        var training = new JsonObject();

        foreach (var t in chain)
        {
            foreach (var cap in ParseStringList(t.CapabilitiesJson))
                if (!resolved.Capabilities.Contains(cap))
                    resolved.Capabilities.Add(cap);

            MergeInto(resolved.ModuleOverrides, ParseObject(t.ModuleOverridesJson));
            MergeInto(definition, ParseObject(t.DefinitionJson));
            MergeInto(training, ParseObject(t.TrainingJson));

            // Most-specific-wins scalars: only overwrite when the child sets a
            // non-default value, else keep the inherited one.
            if (!string.Equals(t.DatabaseTopology, "shared", StringComparison.OrdinalIgnoreCase)
                || t == leaf)
                resolved.DatabaseTopology = t.DatabaseTopology;
            if (!string.Equals(t.SecurityTier, "standard", StringComparison.OrdinalIgnoreCase)
                || t == leaf)
                resolved.SecurityTier = t.SecurityTier;

            var chain2 = ParseStringList(t.ApprovalChainJson);
            if (chain2.Count > 0)
                resolved.ApprovalChain = chain2;
        }

        resolved.Definition = definition;
        resolved.Training = training;
        return resolved;
    }

    /// <summary>Template discovery wizard (§14): answers → recommended templates.</summary>
    public List<TemplateEntity> Recommend(
        string kind, string? subtype, string? jurisdiction,
        IEnumerable<TemplateEntity> candidates)
    {
        return candidates
            .Where(t => t.Status is "CERTIFIED" or "PUBLISHED")
            .Where(t => TemplateSupportsKind(t, kind, subtype))
            .Where(t => jurisdiction is null || t.JurisdictionKey is null
                        || string.Equals(t.JurisdictionKey, jurisdiction, StringComparison.OrdinalIgnoreCase))
            .OrderByDescending(t => t.IsGolden)
            .ThenBy(t => t.Layer == "entity_type" ? 0 : 1)
            .ToList();
    }

    private static bool TemplateSupportsKind(TemplateEntity t, string kind, string? subtype)
    {
        var kinds = ParseStringList(t.EntityKindsJson);
        if (!kinds.Any(k => string.Equals(k, kind, StringComparison.OrdinalIgnoreCase)))
            return false;
        return subtype is null
               || string.Equals(t.TemplateKey, subtype, StringComparison.OrdinalIgnoreCase)
               || t.TemplateKey.Contains(subtype, StringComparison.OrdinalIgnoreCase)
               || t.Name.Contains(subtype, StringComparison.OrdinalIgnoreCase);
    }

    public static List<string> ParseStringList(string json)
    {
        try { return JsonSerializer.Deserialize<List<string>>(json, JsonOpts) ?? new(); }
        catch { return new(); }
    }

    public static JsonObject ParseObject(string json)
    {
        try { return JsonNode.Parse(json) as JsonObject ?? new JsonObject(); }
        catch { return new JsonObject(); }
    }

    private static void MergeInto(JsonObject target, JsonObject source)
    {
        foreach (var kv in source)
        {
            if (kv.Value is JsonObject srcObj && target[kv.Key] is JsonObject dstObj)
                MergeInto(dstObj, srcObj);
            else if (kv.Value is JsonArray srcArr && target[kv.Key] is JsonArray dstArr)
                foreach (var item in srcArr)
                    dstArr.Add(item?.DeepClone());
            else
                target[kv.Key] = kv.Value?.DeepClone();
        }
    }
}
