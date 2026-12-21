using System.Security.Cryptography;
using System.Text;
using System.Text.Json;

namespace Sentinel.Core.Security;

internal static class LickMachineAuth
{
    private static readonly string[] KeyEnvironmentNames =
    {
        "LICK__HmacKey",
        "UNIVERSAL_LICK_HMAC_KEY",
        "KORE_LICK_HMAC_KEY",
        "LICK_HMAC_KEY"
    };

    private static readonly JsonSerializerOptions CompactJson = new()
    {
        WriteIndented = false,
        PropertyNamingPolicy = JsonNamingPolicy.CamelCase
    };

    public static string SignerId =>
        Environment.GetEnvironmentVariable("LICK__SignerId")
        ?? Environment.GetEnvironmentVariable("SENTINEL_LICK_SIGNER_ID")
        ?? "sentinel-api";

    public static HttpRequestMessage CreateSignedPost(string url, string jsonBody)
    {
        if (!Uri.TryCreate(url, UriKind.Absolute, out var uri))
            throw new InvalidOperationException($"LICK endpoint is not an absolute URI: {url}");

        var request = new HttpRequestMessage(HttpMethod.Post, uri)
        {
            Content = new StringContent(jsonBody, Encoding.UTF8, "application/json")
        };
        SignRequest(request, jsonBody);
        return request;
    }

    public static void SignRequest(HttpRequestMessage request, string jsonBody)
    {
        var canonical = Canonicalize(jsonBody);
        var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds().ToString();
        var signature = ComputeHexHmac(canonical, timestamp, ResolveKeyBytes());

        request.Headers.Remove("x-lick-ts");
        request.Headers.Remove("x-lick-sig");
        request.Headers.Remove("x-lick-signer");
        request.Headers.TryAddWithoutValidation("x-lick-ts", timestamp);
        request.Headers.TryAddWithoutValidation("x-lick-sig", signature);
        request.Headers.TryAddWithoutValidation("x-lick-signer", SignerId);
    }

    internal static string EncodeSignature(byte[] signature)
    {
        if (signature.Length == 32)
            return Convert.ToHexString(signature).ToLowerInvariant();

        var printableAscii = signature.All(b => b is >= 32 and <= 126);
        return printableAscii
            ? Encoding.UTF8.GetString(signature).Trim()
            : Convert.ToBase64String(signature);
    }

    private static string Canonicalize(string bodyJson)
    {
        if (string.IsNullOrWhiteSpace(bodyJson))
            return string.Empty;

        try
        {
            using var document = JsonDocument.Parse(bodyJson);
            return JsonSerializer.Serialize(document.RootElement, CompactJson);
        }
        catch (JsonException)
        {
            return bodyJson.Trim();
        }
    }

    private static string ComputeHexHmac(string canonical, string timestamp, byte[] key)
    {
        var data = Encoding.UTF8.GetBytes(canonical + "\n" + timestamp);
        using var hmac = new HMACSHA256(key);
        return Convert.ToHexString(hmac.ComputeHash(data)).ToLowerInvariant();
    }

    private static byte[] ResolveKeyBytes()
    {
        foreach (var name in KeyEnvironmentNames)
        {
            var key = Environment.GetEnvironmentVariable(name);
            if (!string.IsNullOrWhiteSpace(key))
                return DecodeKey(key);
        }

        throw new InvalidOperationException("No LICK HMAC key is configured for Sentinel machine authentication");
    }

    private static byte[] DecodeKey(string key)
    {
        try
        {
            return Convert.FromBase64String(key);
        }
        catch (FormatException)
        {
            return Encoding.UTF8.GetBytes(key);
        }
    }
}
