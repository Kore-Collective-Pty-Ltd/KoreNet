namespace CoreBankingAdapters.Core.Configuration;

/// <summary>
/// Skips unresolved deployment placeholders (${...}, #{...}#, literal "placeholder") when reading secrets from configuration.
/// Matches EntraSecretResolver placeholder-skipping behavior in Common.Fabric.
/// </summary>
internal static class ConfigurationValueFilter
{
    public static bool IsResolvedValue(string? value)
    {
        if (string.IsNullOrWhiteSpace(value))
            return false;

        var trimmed = value.Trim();
        return !trimmed.StartsWith("${", StringComparison.Ordinal) &&
               !trimmed.StartsWith("#{", StringComparison.Ordinal) &&
               !trimmed.Equals("placeholder", StringComparison.OrdinalIgnoreCase);
    }

    public static string? FirstResolved(params string?[] values)
    {
        foreach (var value in values)
        {
            if (IsResolvedValue(value))
                return value!.Trim();
        }

        return null;
    }
}
