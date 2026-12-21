using System.Text.Json.Nodes;

namespace UniversalOnboarding.Module.Engines;

/// <summary>
/// Schema Registry engine (§52) — pure, deterministic validation and
/// compatibility checks over versioned JSON Schema documents.
///
/// SUPPORTED SUBSET (documented scope — this is deliberately NOT full JSON Schema):
///   document markers : "$schema" (dialect hint, never dereferenced), "type"
///   object nodes     : "type":"object", "required" (string array), "properties" (recursed)
///   scalar nodes     : "type" ∈ string | number | integer | boolean | object | array | null
///   value constraint : "enum" (literal array; strings compared case-insensitively)
/// NOT supported: $ref, allOf/anyOf/oneOf/not, items, additionalProperties,
///   patternProperties, format, pattern, min*/max*, dependentRequired, type unions.
/// Compatibility modes: backward | forward | full | none (see CheckCompatibility).
/// </summary>
public static class SchemaRegistryEngine
{
    public record CompatibilityResult(bool Compatible, List<string> Breaks);

    private static readonly HashSet<string> KnownTypes = new(StringComparer.OrdinalIgnoreCase)
        { "object", "array", "string", "number", "integer", "boolean", "null" };

    /// <summary>
    /// Structural sanity of a schema document: must be a JSON object declaring
    /// "$schema" or "type"; every node typed "object" must declare "properties";
    /// "required"/"enum" must be arrays; "type" must be a known primitive.
    /// </summary>
    public static List<string> ValidateSchemaDocument(string schemaJson)
    {
        JsonObject? schema;
        try { schema = JsonNode.Parse(schemaJson) as JsonObject; }
        catch (Exception ex) { return new List<string> { $"schema document unparseable: {ex.Message}" }; }
        if (schema is null)
            return new List<string> { "schema document must be a JSON object" };

        var errors = new List<string>();
        if (schema["$schema"] is null && schema["type"] is null)
            errors.Add("schema must declare \"$schema\" or \"type\"");
        ValidateSchemaNode(schema, "$", errors);
        return errors;
    }

    /// <summary>
    /// Compatibility gate between a candidate schema and all previously published
    /// versions of the same key. Deterministic rules over the supported subset:
    ///   backward : every previously declared property still declared, and every
    ///              previously required property still present AND required
    ///              (new readers can still consume old payloads).
    ///   forward  : no required property added
    ///              (old readers can still consume new payloads).
    ///   full     : backward AND forward.
    ///   none     : always compatible.
    /// </summary>
    public static CompatibilityResult CheckCompatibility(
        string newSchemaJson, IReadOnlyList<string> previousSchemas, string mode)
    {
        var m = mode.Trim().ToLowerInvariant();
        if (m == "none") return new CompatibilityResult(true, new List<string>());
        if (m is not ("backward" or "forward" or "full"))
            throw new ArgumentException(
                $"unknown compatibility mode '{mode}' — expected backward|forward|full|none");

        if (!TryParseSchemaObject(newSchemaJson, out var newSchema))
            return new CompatibilityResult(false, new List<string> { "new_schema_unparseable" });
        var (newRequired, newProps) = Shape(newSchema!);

        var breaks = new List<string>();
        for (var i = 0; i < previousSchemas.Count; i++)
        {
            if (!TryParseSchemaObject(previousSchemas[i], out var prev))
            {
                breaks.Add($"previous_schema[{i}]_unparseable");
                continue;
            }
            var (prevRequired, prevProps) = Shape(prev!);

            if (m is "backward" or "full")
            {
                foreach (var p in prevProps)
                    if (!newProps.Contains(p))
                        breaks.Add($"property_removed:{p}");
                foreach (var r in prevRequired)
                    if (!newProps.Contains(r) || !newRequired.Contains(r))
                        breaks.Add($"required_property_not_retained:{r}");
            }
            if (m is "forward" or "full")
            {
                foreach (var r in newRequired)
                    if (!prevRequired.Contains(r))
                        breaks.Add($"required_property_added:{r}");
            }
        }
        return new CompatibilityResult(breaks.Count == 0, breaks.Distinct().ToList());
    }

    /// <summary>
    /// Validate a payload instance against a schema using the supported subset:
    /// root/property "type" checks, "required" presence, "enum" membership, and
    /// recursion into nested "properties" objects. Unknown keywords are ignored.
    /// </summary>
    public static List<string> ValidateInstance(string instanceJson, string schemaJson)
    {
        JsonNode? instance;
        try { instance = JsonNode.Parse(instanceJson); }
        catch (Exception ex) { return new List<string> { $"instance unparseable: {ex.Message}" }; }
        if (!TryParseSchemaObject(schemaJson, out var schema))
            return new List<string> { "schema document must be a JSON object" };

        var errors = new List<string>();
        ValidateInstanceNode(instance, schema!, "$", errors);
        return errors;
    }

    // ---------- internals ----------

    private static bool TryParseSchemaObject(string json, out JsonObject? schema)
    {
        schema = null;
        try { schema = JsonNode.Parse(json) as JsonObject; }
        catch { /* fall through */ }
        return schema is not null;
    }

    private static (HashSet<string> Required, HashSet<string> Properties) Shape(JsonObject schema)
    {
        var required = new HashSet<string>(StringComparer.Ordinal);
        if (schema["required"] is JsonArray req)
            foreach (var r in req)
                if (r is JsonValue v && v.TryGetValue<string>(out var name) && name.Length > 0)
                    required.Add(name);
        var props = new HashSet<string>(StringComparer.Ordinal);
        if (schema["properties"] is JsonObject p)
            foreach (var kv in p)
                props.Add(kv.Key);
        return (required, props);
    }

    private static void ValidateSchemaNode(JsonObject node, string path, List<string> errors)
    {
        switch (node["type"])
        {
            case JsonValue tv when tv.TryGetValue<string>(out var t):
                if (!KnownTypes.Contains(t))
                    errors.Add($"{path}: unknown type '{t}'");
                if (string.Equals(t, "object", StringComparison.OrdinalIgnoreCase)
                    && node["properties"] is null)
                    errors.Add($"{path}: object types must declare \"properties\"");
                break;
            case JsonArray:
                errors.Add($"{path}: type unions are outside the supported subset");
                break;
        }
        if (node["properties"] is { } p && p is not JsonObject)
            errors.Add($"{path}: \"properties\" must be an object");
        var req = node["required"];
        if (req is { } && req is not JsonArray)
            errors.Add($"{path}: \"required\" must be an array");
        else if (req is JsonArray ra && ra.Any(x => x is not JsonValue v || !v.TryGetValue<string>(out _)))
            errors.Add($"{path}: \"required\" entries must be strings");
        if (node["enum"] is { } e && e is not JsonArray)
            errors.Add($"{path}: \"enum\" must be an array");
        if (node["properties"] is JsonObject props)
            foreach (var kv in props)
            {
                if (kv.Value is JsonObject child)
                    ValidateSchemaNode(child, $"{path}.{kv.Key}", errors);
                else
                    errors.Add($"{path}.{kv.Key}: property schema must be an object");
            }
    }

    private static void ValidateInstanceNode(JsonNode? instance, JsonObject schema,
        string path, List<string> errors)
    {
        var type = schema["type"] is JsonValue tv && tv.TryGetValue<string>(out var t) ? t : null;
        if (type is not null && !TypeMatches(instance, type))
        {
            errors.Add($"{path}: expected type '{type}'");
            return; // wrong shape — deeper checks are meaningless
        }

        if (schema["enum"] is JsonArray allowed
            && !allowed.Any(e => ValueEquals(e, instance)))
            errors.Add($"{path}: value not in enum");

        if (instance is not JsonObject obj) return;

        if (schema["required"] is JsonArray req)
            foreach (var r in req)
                if (r is JsonValue rv && rv.TryGetValue<string>(out var name)
                    && !obj.ContainsKey(name))
                    errors.Add($"{path}: required property '{name}' missing");

        if (schema["properties"] is JsonObject props)
            foreach (var kv in props)
                if (kv.Value is JsonObject child
                    && obj.TryGetPropertyValue(kv.Key, out var childValue))
                    ValidateInstanceNode(childValue, child, $"{path}.{kv.Key}", errors);
    }

    private static bool TypeMatches(JsonNode? n, string type) => type.ToLowerInvariant() switch
    {
        "object" => n is JsonObject,
        "array" => n is JsonArray,
        "string" => n is JsonValue v && v.TryGetValue<string>(out _),
        "boolean" => n is JsonValue v && v.TryGetValue<bool>(out _),
        "number" => n is JsonValue v && v.TryGetValue<double>(out _),
        "integer" => n is JsonValue v && v.TryGetValue<long>(out _),
        "null" => n is null,
        _ => true // unknown keyword — not in subset, do not fail
    };

    private static bool ValueEquals(JsonNode? a, JsonNode? b)
    {
        if (a is null || b is null) return a is null && b is null;
        if (a is JsonValue va && b is JsonValue vb
            && va.TryGetValue<string>(out var sa) && vb.TryGetValue<string>(out var sb))
            return string.Equals(sa, sb, StringComparison.OrdinalIgnoreCase);
        return JsonNode.DeepEquals(a, b);
    }
}
