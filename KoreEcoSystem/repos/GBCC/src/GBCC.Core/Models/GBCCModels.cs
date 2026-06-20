namespace GBCC.Core.Models;

public sealed record ApprovalRequest
{
    public required string RequestId { get; init; }
    public required string RequestType { get; init; }
    public required string RequestedBy { get; init; }
    public required string Description { get; init; }
    public int RequiredApprovals { get; init; } = 2;
    public int CurrentApprovals { get; init; }
    public IReadOnlyList<string> Approvers { get; init; } = Array.Empty<string>();
    public required string Status { get; init; }
    public DateTimeOffset CreatedAt { get; init; } = DateTimeOffset.UtcNow;
}

public sealed record RunbookExecution
{
    public required string ExecutionId { get; init; }
    public required string RunbookName { get; init; }
    public required string TriggeredBy { get; init; }
    public required IReadOnlyList<RunbookStep> Steps { get; init; }
    public required string Status { get; init; }
    public DateTimeOffset StartedAt { get; init; } = DateTimeOffset.UtcNow;
    public DateTimeOffset? CompletedAt { get; init; }
}

public sealed record RunbookStep
{
    public required string StepName { get; init; }
    public required string Status { get; init; }
    public string? Output { get; init; }
    public DateTimeOffset? ExecutedAt { get; init; }
}

public sealed record EscalationEntry
{
    public required string EscalationId { get; init; }
    public required string Source { get; init; }
    public required string Severity { get; init; }
    public required string Description { get; init; }
    public required string Status { get; init; }
    public required string AssignedTo { get; init; }
    public DateTimeOffset CreatedAt { get; init; } = DateTimeOffset.UtcNow;
}
