namespace KoreIdBankSettlement.Module.Util;

/// <summary>
/// Masks bank account identifiers for logs and UI. Reveals at most the last 4 characters;
/// everything else becomes '*'. Never logs or returns a full account number.
/// </summary>
public static class AccountMasking
{
    public static string Mask(string? accountIdentifier)
    {
        if (string.IsNullOrWhiteSpace(accountIdentifier)) return string.Empty;
        var trimmed = accountIdentifier.Trim();
        if (trimmed.Length <= 4) return new string('*', trimmed.Length);
        var visible = trimmed[^4..];
        return new string('*', trimmed.Length - 4) + visible;
    }
}
