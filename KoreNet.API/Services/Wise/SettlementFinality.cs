namespace KoreNet.API.Services.Wise;

/// <summary>
/// The evidence the go-live pack requires before anything is FINAL:
/// <c>FINAL = externalFinalityVerified AND ledgerPostingVerified AND reconciliationVariance == 0.00</c>.
/// </summary>
public sealed record SettlementFinalityEvidence(
    bool ExternalFinalityVerified,
    bool LedgerPostingVerified,
    decimal? ReconciliationVariance)
{
    public static SettlementFinalityEvidence None { get; } = new(false, false, null);

    public bool IsFinal => ExternalFinalityVerified && LedgerPostingVerified && ReconciliationVariance == 0.00m;
}

/// <summary>APO state for a Wise balance view. A balance alone is VISIBLE, never SPENDABLE.</summary>
public static class WiseFundsVisibility
{
    public static string ApoState(bool balanceRead, decimal balance, SettlementFinalityEvidence evidence)
    {
        if (!balanceRead) return "PENDING";
        if (evidence.IsFinal) return "SPENDABLE";
        return balance > 0 ? "VISIBLE" : "PENDING";
    }
}
