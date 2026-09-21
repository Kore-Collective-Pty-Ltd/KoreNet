namespace Common.Fabric.Validation;

/// <summary>
/// Enforces the SWIFT gpi UETR contract at non-initiating boundaries.
/// Downstream services must preserve the caller-supplied UUIDv4 and must never
/// generate a replacement when it is absent or invalid.
/// </summary>
public static class UetrContract
{
    public static string RequireCanonical(string? value, string parameterName = "uetr")
    {
        if (string.IsNullOrWhiteSpace(value))
        {
            throw new ArgumentException("UETR is required and must be passed from the initiating boundary.", parameterName);
        }

        if (!Guid.TryParse(value.Trim(), out var parsed))
        {
            throw new ArgumentException("UETR must be a valid UUIDv4.", parameterName);
        }

        var canonical = parsed.ToString("D").ToLowerInvariant();
        if (canonical[14] != '4' || "89ab".IndexOf(canonical[19]) < 0)
        {
            throw new ArgumentException("UETR must be an RFC 4122 UUIDv4.", parameterName);
        }

        return canonical;
    }
}