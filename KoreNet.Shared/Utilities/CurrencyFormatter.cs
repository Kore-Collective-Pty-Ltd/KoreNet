using System.Globalization;

namespace KoreNet.Shared.Utilities;

/// <summary>
/// Currency formatting utilities
/// </summary>
public static class CurrencyFormatter
{
    private static readonly Dictionary<string, CultureInfo> CurrencyCultures = new()
    {
        { "USD", new CultureInfo("en-US") },
        { "EUR", new CultureInfo("de-DE") },
        { "GBP", new CultureInfo("en-GB") },
        { "ZAR", new CultureInfo("en-ZA") },
        { "AED", new CultureInfo("ar-AE") },
        { "JPY", new CultureInfo("ja-JP") },
        { "CHF", new CultureInfo("de-CH") },
        { "SGD", new CultureInfo("en-SG") },
        { "HKD", new CultureInfo("zh-HK") },
        { "PHP", new CultureInfo("en-PH") }
    };
    
    /// <summary>
    /// Formats an amount with currency symbol
    /// </summary>
    public static string Format(decimal amount, string currency)
    {
        var culture = CurrencyCultures.GetValueOrDefault(currency.ToUpperInvariant(), CultureInfo.InvariantCulture);
        return amount.ToString("C", culture);
    }
    
    /// <summary>
    /// Formats an amount with currency code (e.g., "1,000.00 USD")
    /// </summary>
    public static string FormatWithCode(decimal amount, string currency)
    {
        return $"{amount:N2} {currency.ToUpperInvariant()}";
    }
    
    /// <summary>
    /// Formats a large amount in abbreviated form (e.g., "1.5B USD")
    /// </summary>
    public static string FormatAbbreviated(decimal amount, string currency)
    {
        var absAmount = Math.Abs(amount);
        var sign = amount < 0 ? "-" : "";
        
        return absAmount switch
        {
            >= 1_000_000_000_000 => $"{sign}{absAmount / 1_000_000_000_000:N2}T {currency}",
            >= 1_000_000_000 => $"{sign}{absAmount / 1_000_000_000:N2}B {currency}",
            >= 1_000_000 => $"{sign}{absAmount / 1_000_000:N2}M {currency}",
            >= 1_000 => $"{sign}{absAmount / 1_000:N2}K {currency}",
            _ => $"{sign}{absAmount:N2} {currency}"
        };
    }
}
