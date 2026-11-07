using System.Security.Cryptography;
using System.Text;
using System.Text.Json.Nodes;

namespace KoreWorkflow.Fabric.Services;

public static class Digest
{
    /// <summary>SHA-256 over a key-sorted canonical JSON rendering, so equivalent requests hash identically.</summary>
    public static string Of(JsonNode? node) =>
        Convert.ToHexStringLower(SHA256.HashData(Encoding.UTF8.GetBytes(Canonical(node))));

    public static string Canonical(JsonNode? node) => node switch
    {
        null => "null",
        JsonObject o => "{" + string.Join(',', o.OrderBy(p => p.Key, StringComparer.Ordinal)
            .Select(p => JsonValue.Create(p.Key)!.ToJsonString() + ":" + Canonical(p.Value))) + "}",
        JsonArray a => "[" + string.Join(',', a.Select(Canonical)) + "]",
        _ => node.ToJsonString(),
    };
}
