using KoreNet.Governance.Enums;

namespace KoreNet.Governance.Models;

/// <summary>
/// A structured reason attached to a governance decision.
/// </summary>
public sealed class GovernanceReason
{
    /// <summary>Machine-readable reason code.</summary>
    public string Code { get; set; } = string.Empty;

    /// <summary>Human-readable description.</summary>
    public string Description { get; set; } = string.Empty;

    /// <summary>Layer that produced this reason.</summary>
    public string SourceLayer { get; set; } = string.Empty;

    /// <summary>Severity level.</summary>
    public GovernanceSeverity Severity { get; set; }

    /// <summary>Additional context data.</summary>
    public Dictionary<string, string> Context { get; set; } = new();
}
