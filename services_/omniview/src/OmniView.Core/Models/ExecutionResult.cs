namespace OmniView.Core.Models;

/// <summary>
/// Result of executing a visibility repair for a single record.
/// </summary>
public sealed class RecordExecutionResult
{
    public Guid RecordId { get; set; }
    public string? BankName { get; set; }
    public bool Success { get; set; }
    public string? Message { get; set; }
    public string? ExternalRef { get; set; }
    public string? ConnectorUsed { get; set; }
    public string? NewStatus { get; set; }
}

/// <summary>
/// Summary result of executing visibility repairs across multiple records.
/// </summary>
public sealed class ExecutionSummary
{
    public int TotalAttempted { get; set; }
    public int Succeeded { get; set; }
    public int Failed { get; set; }
    public int Skipped { get; set; }
    public DateTime ExecutedAtUtc { get; set; } = DateTime.UtcNow;
    public List<RecordExecutionResult> Results { get; set; } = new();
}
