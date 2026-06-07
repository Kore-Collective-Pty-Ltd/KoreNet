using System.Security.Cryptography;
using System.Text;
using System.Text.Json;

namespace KoreNet.Api.Client.Internal;

internal static class LickCanonicalizer
{
    private static readonly JsonSerializerOptions Compact = new()
    {
        WriteIndented = false,
        PropertyNamingPolicy = JsonNamingPolicy.CamelCase
    };

    internal static string CanonicalizeJson(string bodyJson)
    {
        if (string.IsNullOrWhiteSpace(bodyJson))
            return string.Empty;

        try
        {
            using var doc = JsonDocument.Parse(bodyJson);
            return JsonSerializer.Serialize(doc.RootElement, Compact);
        }
        catch (JsonException)
        {
            return bodyJson.Trim();
        }
    }

    internal static string ComputeHexHmac(string canonical, string timestamp, byte[] key)
    {
        var data = Encoding.UTF8.GetBytes($"{canonical}\n{timestamp}");
        using var hmac = new HMACSHA256(key);
        return Convert.ToHexString(hmac.ComputeHash(data)).ToLowerInvariant();
    }

    internal static byte[] DecodeKeyMaterial(string keyMaterial)
    {
        if (string.IsNullOrWhiteSpace(keyMaterial))
            throw new InvalidOperationException("LICK key material is not configured.");

        try
        {
            return Convert.FromBase64String(keyMaterial);
        }
        catch (FormatException)
        {
            return Encoding.UTF8.GetBytes(keyMaterial);
        }
    }
}
