using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Text.Json.Nodes;

namespace LICK.KoreNet.Core.Canonicalization;

/// <summary>
/// LICK-specific canonicalization. Must produce identical output to KoreNet.Shared.Core.Canonicalization.
/// </summary>
public static class LickCanonicalizer
{
    public static string Canonicalize(string json)
    {
        var node = JsonNode.Parse(json) ?? throw new ArgumentException("Invalid JSON", nameof(json));
        var sorted = SortNode(node);
        return sorted.ToJsonString(new JsonSerializerOptions
        {
            WriteIndented = false,
            Encoder = System.Text.Encodings.Web.JavaScriptEncoder.UnsafeRelaxedJsonEscaping
        });
    }

    public static byte[] CanonicalHash(string json)
    {
        var canonical = Canonicalize(json);
        return SHA256.HashData(Encoding.UTF8.GetBytes(canonical));
    }

    public static string CanonicalHashHex(string json) => Convert.ToHexStringLower(CanonicalHash(json));

    private static JsonNode SortNode(JsonNode node)
    {
        if (node is JsonObject obj)
        {
            var sorted = new JsonObject();
            foreach (var kvp in obj.OrderBy(k => k.Key, StringComparer.Ordinal))
                sorted[kvp.Key] = kvp.Value is null ? null : SortNode(kvp.Value.DeepClone());
            return sorted;
        }
        if (node is JsonArray arr)
        {
            var sortedArr = new JsonArray();
            foreach (var item in arr)
                sortedArr.Add(item is null ? null : SortNode(item.DeepClone()));
            return sortedArr;
        }
        return node.DeepClone();
    }
}
