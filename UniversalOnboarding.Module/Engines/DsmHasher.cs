using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Text.Json.Nodes;

namespace UniversalOnboarding.Module.Engines;

/// <summary>
/// Canonical JSON serialisation + SHA-256 hashing for manifests, plans and
/// audit events (§26, §47). Canonicalisation sorts object keys recursively so
/// the hash is stable regardless of property emission order.
/// </summary>
public class DsmHasher
{
    private static readonly JsonSerializerOptions Options = new()
    {
        DefaultIgnoreCondition = System.Text.Json.Serialization.JsonIgnoreCondition.WhenWritingNull
    };

    public string HashObject<T>(T value)
    {
        var node = JsonSerializer.SerializeToNode(value, Options);
        return HashCanonical(Canonicalize(node));
    }

    public string HashJson(string json)
    {
        var node = JsonNode.Parse(json);
        return HashCanonical(Canonicalize(node));
    }

    /// <summary>Hash a manifest while excluding volatile hash/signature fields.</summary>
    public string HashManifest(JsonNode manifest)
    {
        var clone = manifest.DeepClone();
        if (clone is JsonObject obj && obj["metadata"] is JsonObject meta)
        {
            meta.Remove("hash");
            meta.Remove("previousHash");
        }
        return HashCanonical(Canonicalize(clone));
    }

    public static string HashCanonical(string canonical)
        => Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(canonical))).ToLowerInvariant();

    /// <summary>Produce canonical JSON: sorted object keys, minimal whitespace.</summary>
    public static string Canonicalize(JsonNode? node)
    {
        var sb = new StringBuilder();
        Write(node, sb);
        return sb.ToString();
    }

    private static void Write(JsonNode? node, StringBuilder sb)
    {
        switch (node)
        {
            case null:
                sb.Append("null");
                break;
            case JsonObject obj:
                sb.Append('{');
                var first = true;
                foreach (var kv in obj.OrderBy(p => p.Key, StringComparer.Ordinal))
                {
                    if (!first) sb.Append(',');
                    first = false;
                    sb.Append(JsonSerializer.Serialize(kv.Key));
                    sb.Append(':');
                    Write(kv.Value, sb);
                }
                sb.Append('}');
                break;
            case JsonArray arr:
                sb.Append('[');
                for (var i = 0; i < arr.Count; i++)
                {
                    if (i > 0) sb.Append(',');
                    Write(arr[i], sb);
                }
                sb.Append(']');
                break;
            default:
                sb.Append(node.ToJsonString());
                break;
        }
    }
}
