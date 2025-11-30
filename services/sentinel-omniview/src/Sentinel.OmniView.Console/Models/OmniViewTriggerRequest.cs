namespace Sentinel.OmniView.Console.Models;

public sealed class OmniViewTriggerRequest
{
    public OmniViewJobMode Mode { get; set; } = OmniViewJobMode.STANDARD;
    public DateTime? DateFrom { get; set; }
    public DateTime? DateTo { get; set; }
    public List<string>? AccountFilter { get; set; }
    public bool DryRun { get; set; } = true;
    public bool EnforceVisibility { get; set; } = false;
    public string Profile { get; set; } = "default";
    public string LickLevel { get; set; } = "standard";
    public bool AnchorToBlockchain { get; set; } = false;
    public bool BroadcastToUll { get; set; } = true;
    public bool GenerateReports { get; set; } = true;
    public List<string>? ReportFormats { get; set; }
    public GodModeAuthorizationRequest? GodModeAuthorization { get; set; }
}

public sealed class GodModeAuthorizationRequest
{
    public string AuthorizedBy { get; set; } = string.Empty;
    public string AuthorizationReason { get; set; } = string.Empty;
    public string LickSignature { get; set; } = string.Empty;
    public string ConfirmationCode { get; set; } = string.Empty;
}

public sealed class OmniViewTriggerResponse
{
    public bool Success { get; set; }
    public string JobRunId { get; set; } = string.Empty;
    public string KrptId { get; set; } = string.Empty;
    public string Message { get; set; } = string.Empty;
    public DateTime TriggeredAt { get; set; } = DateTime.UtcNow;
}
