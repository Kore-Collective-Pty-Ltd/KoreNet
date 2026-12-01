namespace UniversalOnboarding.Module.Engines;

/// <summary>
/// Safe decommissioning state machine (§44):
/// REQUEST OFFBOARD → IMPACT ANALYSIS → RETENTION CHECK → REGULATORY CHECK →
/// MSSQL BACKUP → APPROVAL → REVOKE ACCESS → DEACTIVATE → ARCHIVE → DECOMMISSION.
/// REJECTED is reachable only from AWAITING_APPROVAL.
/// </summary>
public class DecommissioningStateMachine
{
    private static readonly Dictionary<string, HashSet<string>> Transitions = new()
    {
        ["REQUESTED"] = new() { "IMPACT_ANALYSIS" },
        ["IMPACT_ANALYSIS"] = new() { "RETENTION_CHECK" },
        ["RETENTION_CHECK"] = new() { "REGULATORY_CHECK" },
        ["REGULATORY_CHECK"] = new() { "BACKUP_COMPLETE" },
        ["BACKUP_COMPLETE"] = new() { "AWAITING_APPROVAL" },
        ["AWAITING_APPROVAL"] = new() { "APPROVED", "REJECTED" },
        ["APPROVED"] = new() { "REVOKING" },
        ["REVOKING"] = new() { "DEACTIVATED" },
        ["DEACTIVATED"] = new() { "ARCHIVED" },
        ["ARCHIVED"] = new() { "DECOMMISSIONED" },
        ["DECOMMISSIONED"] = new(),
        ["REJECTED"] = new()
    };

    public bool CanTransition(string from, string to)
        => Transitions.TryGetValue(from, out var set) && set.Contains(to);

    public void Guard(string from, string to)
    {
        if (!CanTransition(from, to))
            throw new InvalidOperationException($"Illegal decommissioning transition {from} → {to}.");
    }

    public IReadOnlyCollection<string> Next(string from)
        => Transitions.TryGetValue(from, out var set) ? set : Array.Empty<string>();
}
