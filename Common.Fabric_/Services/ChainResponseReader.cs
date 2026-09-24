using System.Text.Json;

namespace Common.Fabric.Services;

/// <summary>
/// Reads chain-supplied identifiers out of backend responses.
/// </summary>
/// <remarks>
/// A transaction hash, block hash, contract address or state root is EVIDENCE of
/// an on-chain event. It must come from the chain. Synthesising one locally (e.g.
/// <c>$"0x{Guid.NewGuid():N}"</c>) produces a value indistinguishable from a real
/// identifier that can be pasted into a block explorer, and is therefore
/// fabricated financial proof. These helpers return null rather than a value so
/// callers are forced to fail closed.
/// </remarks>
internal static class ChainResponseReader
{
    /// <summary>
    /// Returns the first non-empty string property matching <paramref name="names"/>,
    /// or null when the response carries none.
    /// </summary>
    public static string? ReadIdentifier(JsonElement root, params string[] names)
    {
        if (root.ValueKind != JsonValueKind.Object) return null;

        foreach (var name in names)
        {
            if (root.TryGetProperty(name, out var element)
                && element.ValueKind == JsonValueKind.String)
            {
                var value = element.GetString();
                if (!string.IsNullOrWhiteSpace(value)) return value;
            }
        }

        return null;
    }

    /// <summary>Returns a numeric property, or null when absent or non-numeric.</summary>
    public static long? ReadInt64(JsonElement root, params string[] names)
    {
        if (root.ValueKind != JsonValueKind.Object) return null;

        foreach (var name in names)
        {
            if (root.TryGetProperty(name, out var element)
                && element.ValueKind == JsonValueKind.Number
                && element.TryGetInt64(out var value))
            {
                return value;
            }
        }

        return null;
    }

    /// <summary>
    /// Parses a response body, returning null when the payload is not JSON.
    /// Callers must treat null as "no chain evidence" and fail closed.
    /// </summary>
    public static JsonDocument? TryParse(string? body)
    {
        if (string.IsNullOrWhiteSpace(body)) return null;
        try
        {
            return JsonDocument.Parse(body);
        }
        catch (JsonException)
        {
            return null;
        }
    }
}
