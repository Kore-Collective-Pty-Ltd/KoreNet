namespace OmniView.Core.Models;

/// <summary>
/// Describes a suggested repair action for a visibility gap.
/// </summary>
public sealed class VisibilityRepairAction
{
    public string Id { get; set; } = string.Empty;
    public Guid VisibilityRecordId { get; set; }
    public string ActionType { get; set; } = string.Empty; // e.g. "Reconcile", "RaiseInvestigation", "AnchorToKoreChain"
    public string Description { get; set; } = string.Empty;
    public string Severity { get; set; } = "info"; // info/warn/critical
}
