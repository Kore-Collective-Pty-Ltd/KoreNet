namespace Common.Fabric.PaymentConfirmation.Models;

/// <summary>
/// Correlation identifiers for one payment across rails and banks.
/// Correlation is by exact identifier equality — never by fuzzy or
/// partial match, and never a silent merge of differing references.
/// </summary>
public sealed record PaymentReference(
    string? Uetr,
    string? EndToEndId,
    string? TransactionRef,
    string? BankReference,
    string? SenderBic,
    string? ReceiverBic,
    string? RailIdentifier)
{
    /// <summary>UETR is a UUID (RFC 4122) when present; invalid when not.</summary>
    public bool IsValid =>
        (Uetr is null || Guid.TryParse(Uetr, out _))
        && !(Uetr is null && EndToEndId is null && TransactionRef is null && BankReference is null);

    /// <summary>
    /// True when the two references point at the same payment: equal UETR,
    /// or equal EndToEndId on the same rail. Differing references never
    /// silently correlate.
    /// </summary>
    public bool Correlates(PaymentReference other)
    {
        if (other is null) return false;
        if (Uetr is not null && other.Uetr is not null)
            return string.Equals(Uetr, other.Uetr, StringComparison.OrdinalIgnoreCase);
        return EndToEndId is not null && other.EndToEndId is not null
            && string.Equals(EndToEndId, other.EndToEndId, StringComparison.Ordinal)
            && string.Equals(RailIdentifier ?? "", other.RailIdentifier ?? "", StringComparison.OrdinalIgnoreCase);
    }
}
