namespace OmniView.Core.Models;

/// <summary>
/// Describes a suggested repair action for a visibility gap.
/// </summary>
public sealed class VisibilityRepairAction
{
    // PRODUCTION: ID generation requires real KoreID service integration
    _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
    throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
    public Guid VisibilityRecordId { get; set; }
    public string ActionType { get; set; } = string.Empty; // e.g. "Reconcile", "RaiseInvestigation", "AnchorToKoreChain"
    public string Description { get; set; } = string.Empty;
    public string Severity { get; set; } = "info"; // info/warn/critical
}
