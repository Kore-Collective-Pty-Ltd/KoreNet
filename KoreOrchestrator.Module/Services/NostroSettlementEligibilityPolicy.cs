namespace KoreOrchestrator.Module.Services;

public sealed record NostroSettlementEligibilityDecision(
    bool IsReconciled,
    string Status,
    string? Reason);

public static class NostroSettlementEligibilityPolicy
{
    public static NostroSettlementEligibilityDecision Evaluate(
        bool accountFound,
        bool reconciliationSucceeded,
        int unmatchedTransactions,
        int exceptions,
        string? nostroAccountId)
    {
        if (!accountFound)
        {
            return new(false, "NoNostroAccount", "No applicable nostro account was available for reconciliation.");
        }

        if (!reconciliationSucceeded)
        {
            return new(false, "ReconciliationFailed", $"Nostro reconciliation failed for {nostroAccountId}.");
        }

        if (unmatchedTransactions > 0 || exceptions > 0)
        {
            return new(
                false,
                "Mismatched",
                $"Nostro {nostroAccountId} has {unmatchedTransactions} unmatched transactions and {exceptions} exceptions.");
        }

        return new(true, "Reconciled", null);
    }
}