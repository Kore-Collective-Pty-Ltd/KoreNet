namespace KoreNet.Common.Core.Extensions;

/// <summary>Guard clause extensions for fail-closed validation.</summary>
public static class GuardExtensions
{
    public static string NotNullOrEmpty(string? value, string paramName)
    {
        if (string.IsNullOrWhiteSpace(value))
            throw new ArgumentException($"{paramName} must not be null or empty.", paramName);
        return value;
    }

    public static T NotNull<T>(T? value, string paramName) where T : class
    {
        if (value is null)
            throw new ArgumentNullException(paramName, $"{paramName} must not be null.");
        return value;
    }

    public static decimal MustBePositive(decimal value, string paramName)
    {
        if (value <= 0)
            throw new ArgumentOutOfRangeException(paramName, $"{paramName} must be positive. Got {value}.");
        return value;
    }

    public static string MustMatchPattern(string value, string pattern, string paramName)
    {
        if (!System.Text.RegularExpressions.Regex.IsMatch(value, pattern))
            throw new ArgumentException($"{paramName} does not match expected pattern '{pattern}'.", paramName);
        return value;
    }
}
