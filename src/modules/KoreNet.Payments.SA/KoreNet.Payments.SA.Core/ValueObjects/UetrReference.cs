namespace KoreNet.Payments.SA.Core.ValueObjects;

public static class UetrReference
{
    public static string RequireCanonical(string? value, string parameterName = "uetr")
    {
        if (string.IsNullOrWhiteSpace(value))
            throw new ArgumentException("UETR is required.", parameterName);

        if (!Guid.TryParse(value.Trim(), out var parsed))
            throw new ArgumentException("UETR must be a valid UUIDv4.", parameterName);

        var canonical = parsed.ToString("D").ToLowerInvariant();
        if (canonical[14] != '4' || "89ab".IndexOf(canonical[19]) < 0)
            throw new ArgumentException("UETR must be an RFC 4122 UUIDv4.", parameterName);

        return canonical;
    }
}