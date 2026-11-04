namespace UniversalOnboarding.Module.Engines;

public sealed class UniversalBankerMissionEngine
{
    private static readonly IReadOnlyDictionary<string, string[]> Transitions =
        new Dictionary<string, string[]>(StringComparer.Ordinal)
        {
            ["Requested"] = ["Assessed", "Closed"], ["Assessed"] = ["Approved", "Closed"],
            ["Approved"] = ["Mobilising", "Closed"], ["Mobilising"] = ["Active", "Closed"],
            ["Active"] = ["Contained", "Closed"], ["Contained"] = ["Recovery", "Closed"],
            ["Recovery"] = ["Monitoring", "Contained", "Closed"], ["Monitoring"] = ["Recovery", "Closed"],
            ["Closed"] = ["Post-Incident Review"], ["Post-Incident Review"] = []
        };

    public static readonly IReadOnlyList<string> Templates =
    [
        "Missing Beneficiary Credit", "Settlement Failure", "Universal Settlement Failure", "Payment Backlog",
        "Nostro Break", "Ledger Divergence", "Liquidity Incident", "Core Banking Posting Failure",
        "Bank Node Failure", "Edge Failure", "Agent Failure", "SWIFT Investigation", "ISO Message Failure",
        "Reconciliation Failure", "Destination Suspense Investigation", "Multi-Bank Incident",
        "Settlement Integrity Review", "Credential Failure", "Certificate Failure", "Service Bus Failure", "Dead-Letter Recovery"
    ];

    public string Transition(string current, string next, bool approvalVerified, DateTime expiresAt, DateTime now)
    {
        if (!Transitions.TryGetValue(current, out var permitted) || !permitted.Contains(next))
            throw new InvalidOperationException($"Mission cannot transition from {current} to {next}.");
        if (next is not ("Closed" or "Post-Incident Review") &&
            (now.Kind != DateTimeKind.Utc || expiresAt.Kind != DateTimeKind.Utc || expiresAt <= now))
            throw new InvalidOperationException("Expired or time-ambiguous mission cannot advance.");
        if (next is "Approved" or "Mobilising" or "Active" && !approvalVerified)
            throw new InvalidOperationException("Verified mission approval is required.");
        return next;
    }
}