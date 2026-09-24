namespace KoreNet.Governance.Enums;

/// <summary>
/// Severity classification for governance evaluation findings.
/// </summary>
public enum GovernanceSeverity
{
    /// <summary>Informational finding, no impact on decision.</summary>
    Info = 0,

    /// <summary>Low severity — noted but does not block.</summary>
    Low = 1,

    /// <summary>Medium severity — may trigger conditions or holds.</summary>
    Medium = 2,

    /// <summary>High severity — likely triggers hold or reject.</summary>
    High = 3,

    /// <summary>Critical severity — triggers reject or kill switch.</summary>
    Critical = 4,

    /// <summary>Sovereign invariant violation — non-negotiable reject or kill switch.</summary>
    Sovereign = 5
}
