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
                Account: e.BeneficiaryAccountNumber.Trim(),
                Routing: (e.BeneficiaryRoutingNumber ?? string.Empty).Trim()));

        foreach (var group in groups)
        {
            var ordered = group.OrderBy(e => e.InitiatedAt).ToArray();
            for (var i = 0; i < ordered.Length; i++)
            {
                for (var j = i + 1; j < ordered.Length; j++)
                {
                    if (ordered[j].InitiatedAt - ordered[i].InitiatedAt > ReviewWindow)
                        break;
                    if (string.Equals(ordered[i].EscrowId, ordered[j].EscrowId, StringComparison.Ordinal))
                        continue;
                    candidates.Add(ordered[i].EscrowId);
                    candidates.Add(ordered[j].EscrowId);
                }
            }
        }

        return candidates;
    }
}
