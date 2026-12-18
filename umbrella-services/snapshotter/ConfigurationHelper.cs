namespace UmbrellaSnapshotter;

public static class ConfigurationHelper
{
    public static string? FirstNonEmpty(IConfiguration configuration, params string[] keys)
    {
        foreach (var key in keys)
        {
            var value = configuration[key];
            if (!string.IsNullOrWhiteSpace(value)) return value.Trim();
        }
        return null;
    }

    public static bool BooleanValue(IConfiguration configuration, string key, bool defaultValue)
    {
        var value = configuration[key];
        if (string.IsNullOrWhiteSpace(value)) return defaultValue;
        return bool.TryParse(value, out var parsed) ? parsed :
            string.Equals(value, "1", StringComparison.Ordinal) ||
            string.Equals(value, "ENABLED", StringComparison.OrdinalIgnoreCase) ||
            string.Equals(value, "YES", StringComparison.OrdinalIgnoreCase);
    }

    public static int PositiveInt(IConfiguration configuration, string key, int defaultValue, int minimum, int maximum)
    {
        if (!int.TryParse(configuration[key], out var parsed)) return defaultValue;
        return Math.Clamp(parsed, minimum, maximum);
    }
}
