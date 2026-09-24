using KoreNet.Governance.Enums;

namespace KoreNet.Governance.Models;

/// <summary>
/// A condition attached to an AllowWithConditions verdict.
/// </summary>
public sealed class GovernanceCondition
{
    /// <summary>Unique condition identifier.</summary>
    public string ConditionId { get; set; } = Guid.NewGuid().ToString("N");

    /// <summary>Condition code for programmatic handling.</summary>
    public string ConditionCode { get; set; } = string.Empty;

    /// <summary>Human-readable condition description.</summary>
    public string Description { get; set; } = string.Empty;

    /// <summary>Severity of the condition.</summary>
    public GovernanceSeverity Severity { get; set; }

    /// <summary>Layer that imposed this condition.</summary>
    public string ImposedByLayer { get; set; } = string.Empty;

    /// <summary>Whether this condition must be met before proceeding.</summary>
    public bool IsMandatory { get; set; } = true;

    /// <summary>Deadline by which the condition must be met.</summary>
    public DateTimeOffset? Deadline { get; set; }
}
