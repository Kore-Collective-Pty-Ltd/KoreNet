namespace Sentinel.Krpt.Api.Models;

/// <summary>
/// Request body sent by the korenet-genesis-execute Logic App to
/// POST /api/genesis/trigger after its actor and ACK-phrase gates pass.
/// </summary>
public sealed class GenesisTriggerRequest
{
    public string? Actor { get; set; }
    public bool DryRun { get; set; }
    public bool Execute { get; set; }
    public string? Phase { get; set; }
    public string? RunId { get; set; }
    public DateTime? Timestamp { get; set; }
    public string? TriggerId { get; set; }
}
