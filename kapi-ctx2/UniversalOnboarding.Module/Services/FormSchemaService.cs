using System.Text.Json.Nodes;
using System.Text.RegularExpressions;
using UniversalOnboarding.Module.Engines;
using UniversalOnboarding.Module.Entities;

namespace UniversalOnboarding.Module.Services;

/// <summary>
/// Form-schema API service (§54 — Configuration-as-Data). Serves the in-code
/// FormSchemaEngine catalogue as JSON-Schema + UI hints, and validates
/// onboarding payloads against the SAME model — the portal, the backend and
/// the tests all read one schema.
/// </summary>
public class FormSchemaService : IScopedService
{
    private readonly DsmHasher _hasher;

    public FormSchemaService(DsmHasher hasher) => _hasher = hasher;

    public sealed record FieldError(string Field, string Code, string Message);
    public sealed record PayloadValidation(string Kind, bool Valid, IReadOnlyList<FieldError> Errors);

    /// <summary>GET schema for a kind — JSON-Schema field model + UI hints, content-hashed.</summary>
    public Task<JsonObject?> GetSchemaAsync(string kind, CancellationToken ct = default)
    {
        if (!FormSchemaEngine.TryGet(kind, out var schema)) return Task.FromResult<JsonObject?>(null);

        var sections = new JsonArray();
        var fieldCount = 0;
        foreach (var sec in schema.Sections.OrderBy(x => x.Order))
        {
            var fields = new JsonArray();
            foreach (var f in sec.Fields) { fields.Add(FieldJson(f)); fieldCount++; }
            sections.Add(new JsonObject
            {
                ["key"] = sec.Key, ["title"] = sec.Title,
                ["order"] = sec.Order, ["fields"] = fields
            });
        }

        var groups = new JsonArray();
        foreach (var g in schema.RequiredGroups)
            groups.Add(new JsonArray(g.Select(x => (JsonNode)JsonValue.Create(x)!).ToArray()));

        // Checksum covers the content only — canonical JSON + SHA-256 (DsmHasher).
        var content = new JsonObject { ["kind"] = schema.Kind.ToString(), ["sections"] = sections, ["requiredGroups"] = groups };
        var checksum = DsmHasher.HashCanonical(DsmHasher.Canonicalize(content));

        var result = new JsonObject
        {
            ["kind"] = schema.Kind.ToString(),
            ["version"] = FormSchemaEngine.Version,
            ["checksum"] = checksum,
            ["fieldCount"] = fieldCount,
            ["requiredGroups"] = groups.DeepClone(),
            ["sections"] = sections.DeepClone() // already parented to `content` — JsonNode allows one parent
        };
        return Task.FromResult<JsonObject?>(result);
    }

    /// <summary>List all onboardable kinds with section/field counts.</summary>
    public Task<JsonArray> ListKindsAsync(CancellationToken ct = default)
    {
        var kinds = new JsonArray();
        foreach (var (kind, schema) in FormSchemaEngine.Schemas.OrderBy(kv => (int)kv.Key))
        {
            var fields = schema.Sections.SelectMany(s => s.Fields).ToList();
            kinds.Add(new JsonObject
            {
                ["kind"] = kind.ToString(),
                ["sections"] = schema.Sections.Count,
                ["fieldCount"] = fields.Count,
                ["requiredFieldCount"] = fields.Count(f => f.Required),
                ["requiredGroups"] = schema.RequiredGroups.Count
            });
        }
        return Task.FromResult(kinds);
    }

    /// <summary>
    /// Validate a draft/submission payload against the same schema the portal
    /// renders: required fields, required groups, types, enums, patterns,
    /// min/max and visibleWhen conditional requirements.
    /// </summary>
    public Task<PayloadValidation?> ValidatePayloadAsync(
        string kind, JsonObject? payload, CancellationToken ct = default)
    {
        if (!FormSchemaEngine.TryParseKind(kind, out var k)) return Task.FromResult<PayloadValidation?>(null);
        var schema = FormSchemaEngine.Schemas[k];
        var fields = FormSchemaEngine.ValidationFromSchema(k);
        var doc = payload ?? new JsonObject();
        var errors = new List<FieldError>();

        foreach (var group in schema.RequiredGroups)
            if (!group.Any(g => Present(doc[g])))
                errors.Add(new FieldError(string.Join("|", group), "required_group",
                    $"At least one of [{string.Join(", ", group)}] is required."));

        foreach (var f in fields.Values.OrderBy(f => f.Key, StringComparer.Ordinal))
        {
            var value = doc[f.Key];
            var present = Present(value);
            var visible = IsVisible(f, doc);
            if (!visible) continue; // hidden fields impose nothing and their content is ignored

            if (!present)
            {
                if (f.Required)
                    errors.Add(new FieldError(f.Key, "required", $"{f.Key} is required."));
                continue;
            }

            // A non-repeatable scalar must be a single value — an array is a type error.
            if (value is JsonArray && !f.Repeatable && f.Type != FormSchemaEngine.FieldTypes.Multiselect)
            {
                errors.Add(new FieldError(f.Key, "type",
                    $"{f.Key} must be a single {ElementType(f)} value."));
                continue;
            }

            var elements = Elements(f, value!, out var typeError);
            if (typeError)
            {
                errors.Add(new FieldError(f.Key, "type",
                    $"{f.Key} must be an array of {ElementType(f)} values."));
                continue;
            }

            foreach (var el in elements)
            {
                if (!ScalarTypeOk(ElementType(f), el))
                {
                    errors.Add(new FieldError(f.Key, "type",
                        $"{f.Key} must be of type {ElementType(f)}."));
                    continue;
                }
                if (f.Options is { Count: > 0 } && AsString(el) is { } sval
                    && !f.Options.Any(o => string.Equals(o, sval, StringComparison.OrdinalIgnoreCase)))
                    errors.Add(new FieldError(f.Key, "enum",
                        $"{f.Key} must be one of [{string.Join(", ", f.Options)}]."));
                if (f.Validation is { } v)
                {
                    if (v.Pattern is { } pattern && AsString(el) is { } pval
                        && !Regex.IsMatch(pval, pattern, RegexOptions.IgnoreCase))
                        errors.Add(new FieldError(f.Key, "pattern",
                            $"{f.Key} does not match the required format."));
                    // min/max are numeric bounds for number/currency fields but
                    // length bounds for textual types — a numeric string in an
                    // identifier field is still a string (JSON-Schema semantics).
                    var numericBounds = ElementType(f) is FormSchemaEngine.FieldTypes.Number
                        or FormSchemaEngine.FieldTypes.Currency;
                    if (numericBounds && AsDouble(el) is { } num)
                    {
                        if (v.Min is { } min && num < min)
                            errors.Add(new FieldError(f.Key, "min", $"{f.Key} must be >= {min}."));
                        if (v.Max is { } max && num > max)
                            errors.Add(new FieldError(f.Key, "max", $"{f.Key} must be <= {max}."));
                    }
                    else if (!numericBounds && AsString(el) is { } str)
                    {
                        if (v.Min is { } smin && str.Length < smin)
                            errors.Add(new FieldError(f.Key, "min", $"{f.Key} must be at least {smin} characters."));
                        if (v.Max is { } smax && str.Length > smax)
                            errors.Add(new FieldError(f.Key, "max", $"{f.Key} must be at most {smax} characters."));
                    }
                }
            }
        }

        return Task.FromResult<PayloadValidation?>(
            new PayloadValidation(k.ToString(), errors.Count == 0, errors));
    }

    /// <summary>Condensed layout hints for the portal renderer — same model, lighter shape.</summary>
    public Task<JsonObject?> UiHintsAsync(string kind, CancellationToken ct = default)
    {
        if (!FormSchemaEngine.TryGet(kind, out var schema)) return Task.FromResult<JsonObject?>(null);

        var sections = new JsonArray();
        var fieldOrder = 0;
        foreach (var sec in schema.Sections.OrderBy(x => x.Order))
        {
            var fields = new JsonArray();
            foreach (var f in sec.Fields)
            {
                var hint = new JsonObject
                {
                    ["key"] = f.Key, ["label"] = f.Label, ["type"] = f.Type,
                    ["required"] = f.Required, ["order"] = fieldOrder++,
                    ["repeatable"] = f.Repeatable
                };
                if (!string.IsNullOrEmpty(f.Help)) hint["placeholder"] = f.Help;
                if (f.Options is not null)
                    hint["options"] = new JsonArray(f.Options.Select(x => (JsonNode)JsonValue.Create(x)!).ToArray());
                if (f.VisibleWhen is { } w)
                    hint["visibleWhen"] = new JsonObject { ["field"] = w.Field, ["equals"] = w.EqualsValue?.DeepClone() };
                fields.Add(hint);
            }
            sections.Add(new JsonObject
            {
                ["key"] = sec.Key, ["title"] = sec.Title, ["order"] = sec.Order,
                ["layout"] = sec.Fields.Count > 4 ? "two-column" : "single-column",
                ["fields"] = fields
            });
        }

        return Task.FromResult<JsonObject?>(new JsonObject
        {
            ["kind"] = schema.Kind.ToString(),
            ["version"] = FormSchemaEngine.Version,
            ["sections"] = sections
        });
    }

    // ---------- internals ----------
    private static JsonObject FieldJson(FormSchemaEngine.FormField f)
    {
        var o = new JsonObject
        {
            ["key"] = f.Key, ["label"] = f.Label, ["type"] = f.Type,
            ["required"] = f.Required, ["help"] = f.Help, ["repeatable"] = f.Repeatable
        };
        if (f.Options is not null)
            o["options"] = new JsonArray(f.Options.Select(x => (JsonNode)JsonValue.Create(x)!).ToArray());
        if (f.Validation is { } v)
        {
            var vo = new JsonObject();
            if (v.Min is not null) vo["min"] = v.Min;
            if (v.Max is not null) vo["max"] = v.Max;
            if (v.Pattern is not null) vo["pattern"] = v.Pattern;
            o["validation"] = vo;
        }
        if (f.VisibleWhen is { } w)
            o["visibleWhen"] = new JsonObject { ["field"] = w.Field, ["equals"] = w.EqualsValue?.DeepClone() };
        return o;
    }

    private static bool Present(JsonNode? n) => n switch
    {
        null => false,
        JsonArray a => a.Count > 0,
        JsonValue v when v.TryGetValue<string>(out var s) => !string.IsNullOrWhiteSpace(s),
        _ => true
    };

    private static bool IsVisible(FormSchemaEngine.FormField f, JsonObject doc)
        => f.VisibleWhen is not { } w || JsonEquals(doc[w.Field], w.EqualsValue);

    private static bool JsonEquals(JsonNode? a, JsonNode? b)
    {
        if (a is null || b is null) return a is null && b is null;
        if (a is JsonValue va && b is JsonValue vb
            && va.TryGetValue<string>(out var sa) && vb.TryGetValue<string>(out var sb))
            return string.Equals(sa, sb, StringComparison.OrdinalIgnoreCase);
        return JsonNode.DeepEquals(a, b);
    }

    /// <summary>Element-level scalar type: array wrappers are handled by Elements().</summary>
    private static string ElementType(FormSchemaEngine.FormField f)
        => f.Type == FieldTypesMultiselect ? "string" : f.Type;
    private const string FieldTypesMultiselect = FormSchemaEngine.FieldTypes.Multiselect;

    /// <summary>Repeats/multiselects accept arrays; repeatable scalars also accept a single value.</summary>
    private static List<JsonNode> Elements(FormSchemaEngine.FormField f, JsonNode value, out bool typeError)
    {
        typeError = false;
        var expectsArray = f.Repeatable || f.Type == FormSchemaEngine.FieldTypes.Multiselect;
        if (value is JsonArray arr) return arr.Where(x => x is not null).Cast<JsonNode>().ToList();
        if (expectsArray && f.Type == FormSchemaEngine.FieldTypes.Multiselect) typeError = true;
        return typeError ? new List<JsonNode>() : new List<JsonNode> { value };
    }

    private static bool ScalarTypeOk(string type, JsonNode v) => type switch
    {
        FormSchemaEngine.FieldTypes.Boolean
            => v is JsonValue jv && jv.TryGetValue<bool>(out _),
        FormSchemaEngine.FieldTypes.Number or FormSchemaEngine.FieldTypes.Currency
            => AsDouble(v) is not null,
        FormSchemaEngine.FieldTypes.Date
            => AsString(v) is { } s && (DateOnly.TryParse(s, out _) || DateTime.TryParse(s, out _)),
        _ => AsString(v) is not null // string | text | select | identifier
    };

    private static string? AsString(JsonNode? n)
        => n is JsonValue v && v.TryGetValue<string>(out var s) ? s : null;

    private static double? AsDouble(JsonNode? n) => n switch
    {
        JsonValue v when v.TryGetValue<double>(out var d) => d,
        JsonValue v when v.TryGetValue<int>(out var i) => i,
        JsonValue v when v.TryGetValue<string>(out var s) && double.TryParse(s, out var d2) => d2,
        _ => null
    };
}
