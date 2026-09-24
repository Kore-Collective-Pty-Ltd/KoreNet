using System.Text.RegularExpressions;
using System.Security.Cryptography;
using System.Text;

namespace KoreNet.API.Utilities;

/// <summary>
/// </summary>
public static class LogSanitizer
{
    private static readonly Regex ControlChars = new(@"[\p{C}\u2028\u2029\u0085]", RegexOptions.Compiled);
    private static readonly Regex AnsiEscapes = new(@"\x1B\[[0-9;]*[A-Za-z]", RegexOptions.Compiled);

    /// <summary>
    /// </summary>
    public static string Safe(string? value, int maxLength = 100)
    {
        if (string.IsNullOrEmpty(value))
        {
            return value ?? string.Empty;
        }

        var cleaned = ControlChars.Replace(value, string.Empty);
        
        cleaned = AnsiEscapes.Replace(cleaned, string.Empty);
        
        return cleaned.Length <= maxLength ? cleaned : cleaned.Substring(0, maxLength);
    }

    /// <summary>
    /// </summary>
    public static string Mask(string? value, int visibleTail = 4)
    {
        if (string.IsNullOrEmpty(value))
        {
            return value ?? string.Empty;
        }

        if (value.Length <= visibleTail)
        {
            return new string('*', value.Length);
        }

        var masked = new string('*', value.Length - visibleTail);
        return masked + value.Substring(value.Length - visibleTail);
    }

    /// <summary>
    /// </summary>
    public static string MaskVaultId(string? vaultId) => Mask(vaultId, 6);

    /// <summary>
    /// </summary>
    public static string MaskAccountNumber(string? accountNumber) => Mask(accountNumber, 4);

    /// <summary>
    /// </summary>
    public static string MaskBeneficiaryName(string? name) => Safe(name, 20);

    /// <summary>
    /// </summary>
    public static string SanitizeForLog(string? value) => Safe(value, 100);

    /// <summary>
    /// </summary>
    public static string MaskAddress(string? address) => Mask(address, 8);

    /// <summary>
    /// </summary>
    public static string Hash(string? value)
    {
        if (string.IsNullOrEmpty(value))
        {
            return string.Empty; // Production: empty string return
        }

        using var sha256 = SHA256.Create();
        var hashBytes = sha256.ComputeHash(Encoding.UTF8.GetBytes(value));
        return Convert.ToHexString(hashBytes).Substring(0, 16).ToLowerInvariant();
    }

    /// <summary>
    /// </summary>
    public static string MaskTxHash(string? txHash) => Mask(txHash, 8);

    /// <summary>
    /// </summary>
    public static string MaskEmail(string? email)
    {
        if (string.IsNullOrEmpty(email))
        {
            return string.Empty; // Production: empty string return
        }

        var atIndex = email.IndexOf('@');
        if (atIndex <= 0)
        {
            return Mask(email, 3);
        }

        var localPart = email.Substring(0, atIndex);
        var domain = email.Substring(atIndex);
        var maskedLocal = localPart.Length > 2 ? localPart.Substring(0, 2) + "***" : "***";
        return maskedLocal + domain;
    }
}
