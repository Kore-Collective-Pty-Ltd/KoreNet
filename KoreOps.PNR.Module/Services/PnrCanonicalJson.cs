using System.Globalization;
using System.Text;
using System.Text.Json;

namespace KoreOps.PNR.Module.Services;

/// <summary>
/// Canonical JSON writer byte-identical to Python's
/// <c>json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True)</c>
/// (the convention used by <c>proof.hash.canonical_json</c>,
/// <c>docs/runbooks/tools/verify_quorum.py</c> and
/// <c>Common.Fabric.Security.LickHmac.Canonicalize</c> callers that sign
/// Python-produced payloads).
///
/// Contract for callers: the document MUST contain only JSON objects,
/// arrays, strings, booleans, null and INTEGER numbers. Non-integer numbers
/// are written as their source literal; Python would normalise them
/// differently, so producers must not rely on float canonicalisation.
/// </summary>
public static class PnrCanonicalJson
{
    /// <summary>
    /// Serializes a parsed <see cref="JsonElement"/> to canonical JSON.
    /// Object keys are sorted by Unicode code point (UTF-8 byte order,
    /// which preserves code-point ordering); duplicate keys collapse
    /// last-wins exactly like <c>json.loads</c> into a dict.
    /// </summary>
    public static string Write(JsonElement element)
    {
        var sb = new StringBuilder(capacity: 4096);
        WriteValue(element, sb);
        return sb.ToString();
    }

    /// <summary>
    /// Convenience overload: canonicalize a JSON document read from text.
    /// </summary>
    public static string Write(string json)
    {
        using var doc = JsonDocument.Parse(json);
        return Write(doc.RootElement);
    }

    private static void WriteValue(JsonElement element, StringBuilder sb)
    {
        switch (element.ValueKind)
        {
            case JsonValueKind.Object:
                WriteObject(element, sb);
                break;
            case JsonValueKind.Array:
                sb.Append('[');
                var first = true;
                foreach (var item in element.EnumerateArray())
                {
                    if (!first) sb.Append(',');
                    first = false;
                    WriteValue(item, sb);
                }
                sb.Append(']');
                break;
            case JsonValueKind.String:
                WriteString(element.GetString() ?? string.Empty, sb);
                break;
            case JsonValueKind.Number:
                // Integer literals pass through verbatim; anything else is a
                // contract violation by the producer — write raw and let the
                // signature simply not match a Python-side recomputation.
                sb.Append(element.GetRawText());
                break;
            case JsonValueKind.True:
                sb.Append("true");
                break;
            case JsonValueKind.False:
                sb.Append("false");
                break;
            case JsonValueKind.Null:
            case JsonValueKind.Undefined:
            default:
                sb.Append("null");
                break;
        }
    }

    private static void WriteObject(JsonElement element, StringBuilder sb)
    {
        // Last-wins dedupe (mirrors json.loads -> dict), then sort by
        // code point via UTF-8 byte order.
        var members = new SortedDictionary<string, JsonElement>(CodePointComparer.Instance);
        foreach (var prop in element.EnumerateObject())
        {
            members[prop.Name] = prop.Value;
        }

        sb.Append('{');
        var first = true;
        foreach (var (key, value) in members)
        {
            if (!first) sb.Append(',');
            first = false;
            WriteString(key, sb);
            sb.Append(':');
            WriteValue(value, sb);
        }
        sb.Append('}');
    }

    /// <summary>
    /// Python <c>json.dumps(ensure_ascii=True)</c> string escaping:
    /// escapes <c>"</c>, <c>\</c>, the five short control escapes, every
    /// other char &lt; 0x20 or &gt; 0x7E as <c>\uXXXX</c> (astral chars as a
    /// UTF-16 surrogate pair, matching Python).
    /// </summary>
    private static void WriteString(string value, StringBuilder sb)
    {
        sb.Append('"');
        foreach (var rune in value.EnumerateRunes())
        {
            switch (rune.Value)
            {
                case '"': sb.Append("\\\""); break;
                case '\\': sb.Append("\\\\"); break;
                case '\b': sb.Append("\\b"); break;
                case '\f': sb.Append("\\f"); break;
                case '\n': sb.Append("\\n"); break;
                case '\r': sb.Append("\\r"); break;
                case '\t': sb.Append("\\t"); break;
                default:
                    if (rune.Value < 0x20 || rune.Value > 0x7E)
                    {
                        if (rune.Value <= 0xFFFF)
                        {
                            sb.Append("\\u")
                              .Append(rune.Value.ToString("x4", CultureInfo.InvariantCulture));
                        }
                        else
                        {
                            // Astral: emit as UTF-16 surrogate pair like Python.
                            var utf16 = char.ConvertFromUtf32(rune.Value);
                            sb.Append("\\u")
                              .Append(((int)utf16[0]).ToString("x4", CultureInfo.InvariantCulture))
                              .Append("\\u")
                              .Append(((int)utf16[1]).ToString("x4", CultureInfo.InvariantCulture));
                        }
                    }
                    else
                    {
                        sb.Append((char)rune.Value);
                    }
                    break;
            }
        }
        sb.Append('"');
    }

    /// <summary>
    /// Orders strings by Unicode code point. UTF-8 byte order is
    /// order-isomorphic to code-point order, so comparing UTF-8 encodings
    /// reproduces Python's <c>sorted(dict)</c> key order exactly.
    /// </summary>
    private sealed class CodePointComparer : IComparer<string>
    {
        public static readonly CodePointComparer Instance = new();

        public int Compare(string? x, string? y)
        {
            if (ReferenceEquals(x, y)) return 0;
            if (x is null) return -1;
            if (y is null) return 1;
            var xb = Encoding.UTF8.GetBytes(x);
            var yb = Encoding.UTF8.GetBytes(y);
            var n = Math.Min(xb.Length, yb.Length);
            for (var i = 0; i < n; i++)
            {
                var d = xb[i].CompareTo(yb[i]);
                if (d != 0) return d;
            }
            return xb.Length.CompareTo(yb.Length);
        }
    }
}
