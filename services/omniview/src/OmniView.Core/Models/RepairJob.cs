namespace OmniView.Core.Models;

/// <summary>
/// Represents a repair job that can be approved and executed.
/// Jobs are created in Pending status and require human approval before execution.
/// </summary>
public sealed class RepairJob
{
    public string Id { get; set; } = string.Empty;
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public RepairJobStatus Status { get; set; } = RepairJobStatus.Pending;
    public string? ApprovedBy { get; set; }
    public DateTime? ApprovedAtUtc { get; set; }
    public DateTime? ExecutedAtUtc { get; set; }
    public string? ExecutionError { get; set; }
    public List<Guid> RepairActionIds { get; set; } = new();
    public string? BatchId { get; set; }
}

/// <summary>
/// Status of a repair job in the approval workflow.
/// </summary>
public enum RepairJobStatus
{
    Pending,
    Approved,
    Executed,
    Failed
}
