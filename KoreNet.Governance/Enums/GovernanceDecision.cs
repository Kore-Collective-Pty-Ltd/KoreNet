namespace KoreNet.Governance.Enums;

/// <summary>
/// The authoritative decision outcome from the governance pipeline evaluation.
/// </summary>
public enum GovernanceDecision
{
    /// <summary>Transaction is fully approved with no conditions.</summary>
    Allow = 0,

    /// <summary>Transaction is approved but subject to conditions that must be met.</summary>
    AllowWithConditions = 1,

    /// <summary>Transaction is placed on hold pending manual review or additional data.</summary>
    Hold = 2,

    /// <summary>Transaction is rejected and must not proceed.</summary>
    Reject = 3,

    /// <summary>Transaction requires escalation to Sentinel for investigation.</summary>
    Escalate = 4,

    /// <summary>Emergency halt — transaction pipeline suspended, vault frozen, or corridor paused.</summary>
    KillSwitch = 5
}
