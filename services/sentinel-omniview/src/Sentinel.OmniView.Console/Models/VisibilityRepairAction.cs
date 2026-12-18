namespace Sentinel.OmniView.Console.Models;

public sealed class VisibilityRepairAction
{
    public Guid Id { get; set; }
    public Guid VisibilityRecordId { get; set; }
    public string ActionType { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public string Severity { get; set; } = "info";
}
