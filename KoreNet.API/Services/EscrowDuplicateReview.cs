using EscrowSettlementEntity = global::Fabric.Data.Data.Models.EscrowSettlementEntity;

namespace KoreNet.API.Services;

/// <summary>
/// Read-only candidate detection within the active sign-off queue. Never decides
/// that two escrows are duplicates, blocks an authorized signature, or mutates a hold.
/// </summary>
public static class EscrowDuplicateReview
{
    private static readonly TimeSpan ReviewWindow = TimeSpan.FromMinutes(5);

    public static IReadOnlySet<string> FindCandidates(IEnumerable<EscrowSettlementEntity> active)
    {
        var candidates = new HashSet<string>(StringComparer.Ordinal);
        var groups = active.Where(e =>
                e.Amount > 0 && e.InitiatedAt != default &&
                !string.IsNullOrWhiteSpace(e.EscrowId) &&
                !string.IsNullOrWhiteSpace(e.Uetr) &&
                !string.IsNullOrWhiteSpace(e.Currency) &&
                !string.IsNullOrWhiteSpace(e.BeneficiaryBankName) &&
                !string.IsNullOrWhiteSpace(e.BeneficiaryAccountNumber))
            .GroupBy(e => (
                e.Amount,
                Currency: e.Currency.Trim().ToUpperInvariant(),
                Bank: e.BeneficiaryBankName.Trim().ToUpperInvariant(),
                Account: NormalizeIdentifier(e.BeneficiaryAccountNumber),
                Routing: NormalizeIdentifier(e.BeneficiaryRoutingNumber)));

        foreach (var group in groups)
        {
            var ordered = group.OrderBy(e => e.InitiatedAt).ToArray();
            // A qualifying pair of distinct IDs implies a transition between
            // adjacent distinct IDs in the sorted interval. Each endpoint ID
            // must encounter such a transition within the same review window.
            // This preserves the candidate ID set without enumerating pairs.
            for (var i = 1; i < ordered.Length; i++)
            {
                var previous = ordered[i - 1];
                var current = ordered[i];
                if (current.InitiatedAt - previous.InitiatedAt <= ReviewWindow &&
                    !string.Equals(previous.EscrowId, current.EscrowId, StringComparison.Ordinal))
                {
                    candidates.Add(previous.EscrowId);
                    candidates.Add(current.EscrowId);
                }
            }
        }

        return candidates;
    }

    // Normalize case and whitespace for alphanumeric bank identifiers such
    // as IBAN/BIC; preserve leading zeroes and punctuation in other formats.
    private static string NormalizeIdentifier(string? value)
    {
        var trimmed = value?.Trim() ?? string.Empty;
        if (trimmed.All(c => char.IsAsciiLetterOrDigit(c) || char.IsWhiteSpace(c)))
            return string.Concat(trimmed.Where(c => !char.IsWhiteSpace(c))).ToUpperInvariant();
        return trimmed;
    }
}
