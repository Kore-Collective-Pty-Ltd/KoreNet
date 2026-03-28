using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Text.Json.Nodes;

namespace KoreNet.Genesis;

/// <summary>
/// Canonical JSON Serializer for Genesis Anchoring.
/// Provides deterministic JSON serialization with stable key ordering for cryptographic hashing.
/// Version: 7777.7.7 - Phase 1 Genesis Anchoring
/// </summary>
public static class CanonicalJsonSerializer
{
    private static readonly JsonSerializerOptions DefaultOptions = new()
    {
        WriteIndented = false,
        PropertyNamingPolicy = JsonNamingPolicy.SnakeCaseLower,
        DefaultIgnoreCondition = System.Text.Json.Serialization.JsonIgnoreCondition.WhenWritingNull,
        Encoder = System.Text.Encodings.Web.JavaScriptEncoder.UnsafeRelaxedJsonEscaping
    };

    /// <summary>
    /// Serializes an object to canonical JSON with sorted keys.
    /// Keys are sorted alphabetically at all levels of nesting.
    /// </summary>
    public static string Serialize<T>(T obj)
    {
        var json = JsonSerializer.Serialize(obj, DefaultOptions);
        var node = JsonNode.Parse(json);
        var sorted = SortJsonNode(node);
        return sorted?.ToJsonString(new JsonSerializerOptions { WriteIndented = false }) ?? "null";
    }

    /// <summary>
    /// Serializes an object to canonical JSON with pretty printing for human readability.
    /// </summary>
    public static string SerializePretty<T>(T obj)
    {
        var json = JsonSerializer.Serialize(obj, DefaultOptions);
        var node = JsonNode.Parse(json);
        var sorted = SortJsonNode(node);
        return sorted?.ToJsonString(new JsonSerializerOptions { WriteIndented = true }) ?? "null";
    }

    /// <summary>
    /// Deserializes canonical JSON to an object.
    /// </summary>
    public static T? Deserialize<T>(string json)
    {
        return JsonSerializer.Deserialize<T>(json, DefaultOptions);
    }

    /// <summary>
    /// Computes SHA-256 hash of canonical JSON representation.
    /// </summary>
    public static string ComputeHash<T>(T obj)
    {
        var canonicalJson = Serialize(obj);
        return ComputeSha256Hash(canonicalJson);
    }

    /// <summary>
    /// Computes SHA-256 hash of a string.
    /// </summary>
    public static string ComputeSha256Hash(string input)
    {
        var bytes = Encoding.UTF8.GetBytes(input);
        var hash = SHA256.HashData(bytes);
        return Convert.ToHexString(hash).ToLowerInvariant();
    }

    /// <summary>
    /// Verifies that two objects produce the same canonical JSON hash.
    /// </summary>
    public static bool VerifyHash<T>(T obj, string expectedHash)
    {
        var computedHash = ComputeHash(obj);
        return string.Equals(computedHash, expectedHash, StringComparison.OrdinalIgnoreCase);
    }

    /// <summary>
    /// Recursively sorts JSON nodes by key.
    /// </summary>
    private static JsonNode? SortJsonNode(JsonNode? node)
    {
        if (node is null)
            return null;

        if (node is JsonObject obj)
        {
            var sortedObj = new JsonObject();
            var sortedKeys = obj.Select(kvp => kvp.Key).OrderBy(k => k, StringComparer.Ordinal);
            
            foreach (var key in sortedKeys)
            {
                var value = obj[key];
                sortedObj[key] = SortJsonNode(value?.DeepClone());
            }
            
            return sortedObj;
        }

        if (node is JsonArray arr)
        {
            var sortedArr = new JsonArray();
            foreach (var item in arr)
            {
                sortedArr.Add(SortJsonNode(item?.DeepClone()));
            }
            return sortedArr;
        }

        return node.DeepClone();
    }

    /// <summary>
    /// Creates a canonical JSON representation suitable for signing.
    /// Excludes specified fields (like signatures) from the output.
    /// </summary>
    public static string SerializeForSigning<T>(T obj, params string[] excludeFields)
    {
        var json = JsonSerializer.Serialize(obj, DefaultOptions);
        var node = JsonNode.Parse(json);
        
        if (node is JsonObject jsonObj)
        {
            foreach (var field in excludeFields)
            {
                jsonObj.Remove(field);
            }
        }
        
        var sorted = SortJsonNode(node);
        return sorted?.ToJsonString(new JsonSerializerOptions { WriteIndented = false }) ?? "null";
    }
}
